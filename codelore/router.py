"""Phase 3 (Rev 2): Hybrid Orchestrator — CodeloreRouter.

Upgrades over Phase-3 v1:
  * Blended ranking: lexical (fast, always) + vector cosine from semantic
    embeddings when a usable embedding model is detected. Falls back cleanly
    to pure lexical if no embedding model is installed.
  * Edit-intent detection: if the query looks like a code change ("add", "fix",
    "refactor", ...), the top-ranked file's *raw source* is embedded in the
    prompt so the decoder can generate precise diffs instead of hallucinating.
  * Streaming answer generation (NDJSON chunks → on_chunk(text)).
  * Optional conversation history inclusion for multi-turn context.
"""
from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .ast_engine import ASTEngine, load_cache
from .config import CodeloreConfig
from .embed import EmbeddingEngine
from .llm_client import DEFAULT_DECODER_MODEL, OllamaClient, OllamaError, create_client
from .patch import PATCH_FORMAT_INSTRUCTION, FilePatch, apply_patch, parse_patch
from .semantic import SemanticEngine

DECODER_TIMEOUT_S = 600
VERIFY_TIMEOUT_S = 300
QUERY_TOKEN_RE = re.compile(r"[a-zA-Z_][a-zA-Z0-9_./\\-]*")
MENTION_RE = re.compile(r"@([A-Za-z0-9_][A-Za-z0-9_./\\-]*\.py)")
EDIT_INTENT_RE = re.compile(
    r"\b(add|fix|refactor|rewrite|modify|implement|remove|delete|update|change|rename|create|write|insert|build|patch)\b",
    re.IGNORECASE,
)
QUESTION_PREFIX_RE = re.compile(
    r"^\s*(what|how|why|where|which|who|when|explain|describe|is|are|does|do|can|could|should|list|show|tell)\b",
    re.IGNORECASE,
)
CODE_REF_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_.]*\([^)]*\)")  # e.g. add(), obj.method(x)
MAX_CONTEXT_FILES = 3
SEMANTIC_SNIPPET_CHARS = 800
RAW_SOURCE_BUDGET_CHARS = 9000
EXPLAIN_SOURCE_CHARS = 3500
MAX_HISTORY_TURNS = 4
PROJECT_MAP_BUDGET_CHARS = 4000

# Non-edit queries that still need to see actual source: mechanism questions
# ("how does routing work?") and defect reports ("is there a bug in throttle?")
# gain precision when the top file's raw source is injected alongside the
# summaries. Pure lookups ("what does add() return?", "where is the cache?")
# stay cheap and summary-only.
EXPLAIN_INTENT_RE = re.compile(
    r"\b(why|how|explain|describe|bug|error|wrong|broken|crash|fails|failing|issue|traceback|mechanism|works|behave|understand|debug|buggy|where|happen|happens|located|location|invoked|triggered)\b",
    re.IGNORECASE,
)

DEFAULT_PROMPT_TEMPLATE = (
    "You are codelore, a precise code-generation & analysis assistant.\n"
    "The project map lists every file's symbols: use it to navigate the whole codebase.\n"
    "Read the semantic summaries FIRST: they tell you which files matter and what they do.\n"
    "Use the AST skeleton for exact names and signatures.\n"
    "Rely on the raw source block only when you must produce precise edits to a file.\n"
    "Ground your answer in the provided context and your own knowledge of the codebase.\n"
    "Always cite the exact file paths and symbols you reference - paths must exist in the map.\n\n"
)

PLANNING_INSTRUCTION = (
    "You are in PLAN mode. Produce a step-by-step implementation plan.\n"
    "For each step, name the exact file to modify and what changes to make,\n"
    "then any verification steps. Do NOT write code or patch hunks yet - plan only.\n"
)

# Graph-ranked context (personalized PageRank over the import graph).
# Damping and blend weight were validated in a toy-graph fixture: graph signal
# must *nudge* structurally-central files upward without silently taking over
# when the lexical/embedding signals both have nothing to say.
GRAPH_DAMPING = 0.85
GRAPH_ITERATIONS = 30
GRAPH_BLEND_WEIGHT = 0.20  # final = (1-w) * base_score + w * graph_normalized

# Tokens that are grammatical glue, not domain signal. Excluding them is the
# difference between "matches the right file" and "matches every test file
# because they all use 'the' in docstrings".
STOP_WORDS = frozenset(
    ["a", "an", "and", "are", "as", "at", "be", "been", "by", "can", "could", "did", "do", "does", "for", "from", "had", "has", "have", "how", "i", "in", "into", "is", "it", "its", "like", "of", "on", "or", "our", "so", "that", "the", "their", "them", "then", "there", "these", "they", "this", "to", "was", "we", "were", "what", "when", "where", "which", "who", "why", "will", "with", "would", "you", "your", "should", "shall", "may", "might", "must"]
)

# Long-tail tokens that are usually question scaffolding, not content.
QUESTION_FILLER = frozenset(
    ["exactly", "actually", "really", "basically", "simply", "just", "essentially", "literally", "way", "thing", "things", "stuff", "something", "anything", "everything", "someone", "anyone"]
)


@dataclass
class RankedFile:
    """A cache entry plus its relevance score for the current query."""

    path: str
    score: float
    matches: list[str] = field(default_factory=list)
    skeleton: dict[str, Any] = field(default_factory=dict)
    semantic: dict[str, Any] = field(default_factory=dict)
    embed_score: float | None = None
    graph_score: float | None = None


@dataclass
class DecoderAnswer:
    """The final output of a routed query."""

    text: str
    model: str
    prompt: str
    prompt_length: int
    duration_s: float
    evaluated_tokens: int
    ranked_files_used: list[str]
    edit_intent: bool = False
    raw_injected_files: list[str] = field(default_factory=list)
    ranking_mode: str = "lexical"  # "lexical" | "hybrid"
    patches: list[FilePatch] = field(default_factory=list)
    no_patch: bool = False
    cancelled: bool = False


@dataclass
class FixResult:
    """Outcome of a fix_loop: edit -> verify -> iterate until green."""

    success: bool
    iterations: int
    verify_output: str = ""
    applied_files: list[str] = field(default_factory=list)
    answer_texts: list[str] = field(default_factory=list)
    committed: bool = False
    final_error: str = ""


class CodeloreRouter:
    """Orchestrates ast + semantic channels into a single decoder prompt."""

    # Users can override this per instance (e.g. ``router.prompt_template = ...``)
    # to tune reading order or tone for a specific model family.
    prompt_template: str = DEFAULT_PROMPT_TEMPLATE

    def __init__(
        self,
        workspace: str | Path,
        decoder_model: str | None = None,
        client: OllamaClient | Any | None = None,
        temperature: float = 0.2,
        config: CodeloreConfig | None = None,
        num_predict: int | None = None,
    ):
        import os

        self.config = config
        self.ast = ASTEngine(workspace)
        if config is not None:
            # Split roles: the encoder may run on a local backend while the
            # decoder talks to a cloud provider. `client` (if given) is the
            # decoder client.
            self.semantic = SemanticEngine(workspace, client=None, config=config)
            self._decoder_client = client or create_client(config, role="decoder")
            self.client = self._decoder_client
        else:
            self.semantic = SemanticEngine(workspace, client=client)
            self.client = self.semantic.client  # shared session
            self._decoder_client = self.client
        self.decoder_model = (
            decoder_model
            or (config.decoder_model if config is not None else None)
            or os.environ.get("CODELORE_DECODER_MODEL", DEFAULT_DECODER_MODEL)
        )
        self.temperature = temperature
        self.num_predict = (
            num_predict
            or int(os.environ.get("CODELORE_MAX_TOKENS", "768") or 768)
        )
        self._embedder: EmbeddingEngine | None = None
        self._embed_checked = False
        self.history: list[tuple[str, str]] = []  # (user_query, answer)
        # Initialize embedding subsystem immediately so ranking_mode is accurate
        # (cheap when disabled: one list_models call + one embed probe).
        self._bootstrap_embeddings()

    @property
    def decoder_client(self) -> Any:
        """Decoder transport; mirrors ``client`` when roles are shared.

        Mirrors via property so tests (and callers) that swap ``router.client``
        post-construction keep working when there is no split config.
        """
        if self.config is not None:
            return self._decoder_client
        return self.client

    # ------------------------------------------------------------------
    # Embedding support (optional, graceful)
    # ------------------------------------------------------------------

    def _bootstrap_embeddings(self) -> None:
        """Eagerly initialize the embedding engine and run detection.

        This ensures ``ranking_mode`` reflects reality immediately (no lazy
        surprises), and triggers a single cheap probe if an embedding model
        is installed. Failures are swallowed — lexical ranking still works.
        """
        if self._embed_checked:
            return
        self._embed_checked = True
        try:
            embed_client = (
                create_client(self.config, role="embed")
                if self.config is not None
                else self.client
            )
            engine = EmbeddingEngine(self.ast.workspace, embed_client, self.ast, config=self.config)
            engine.detect()
            if engine.enabled:
                engine.ensure_embeddings(verbose=False)
            self._embedder = engine
        except Exception:
            self._embedder = None

    @property
    def embedder(self) -> EmbeddingEngine | None:
        return self._embedder

    @property
    def ranking_mode(self) -> str:
        """"hybrid" when the embedding engine detected a usable model."""
        return "hybrid" if self._embedder and self._embedder.enabled else "lexical"

    # ------------------------------------------------------------------
    # Intent detection
    # ------------------------------------------------------------------

    @staticmethod
    def has_edit_intent(query: str) -> bool:
        """True only if the query looks like a modification request.

        Heuristics:
          * explicit question openers (`what is...`, `where...`) are never edit-intent
          * verb-NOUN code references like "add()" are not edit verbs
          * keyword match against EDIT_INTENT_RE decides the rest
          * very short queries (2 or fewer words) are treated as informational
        """
        q = query.strip()
        if not q:
            return False
        if QUESTION_PREFIX_RE.match(q):
            return False
        # Strip code references so example calls don't trip false positives
        scrubbed = CODE_REF_RE.sub("", q)
        words = max(0, len(scrubbed.split()))
        return bool(EDIT_INTENT_RE.search(scrubbed)) and words >= 3

    @staticmethod
    def needs_source(query: str) -> bool:
        """True when the top-ranked file's raw source should be injected.

        Edit intent always qualifies; explanation/defect queries ("how does X
        work?", "why does validation fail?", "there is a bug in throttle")
        qualify too. Pure lookups ("what does add() return?") do not.
        """
        if CodeloreRouter.has_edit_intent(query):
            return True
        q = query.strip()
        if not q:
            return False
        words = max(0, len(CODE_REF_RE.sub("", q).split()))
        if words < 3:
            return False
        return bool(EXPLAIN_INTENT_RE.search(q))

    # ------------------------------------------------------------------
    # Relevance ranking
    # ------------------------------------------------------------------

    @staticmethod
    def _relevant_chunks(
        text: str,
        tokens: list[str],
        budget_chars: int,
        chunk_lines: int = 40,
    ) -> str:
        """Pick the query-relevant chunks of a file instead of its head.

        File heads routinely miss the answer (e.g. ``resolve_redirects``
        sits ~600 lines into ``sessions.py``). Chunk-level retrieval - the
        trick RAG competitors use - scores every ``chunk_lines``-line
        window by query-token density and keeps the best windows, in file
        order, within ``budget_chars``.
        """
        lines = text.splitlines()
        scored: list[tuple[int, int, str]] = []  # (hits, start_line, body)
        for i in range(0, len(lines), chunk_lines):
            body = "\n".join(lines[i : i + chunk_lines])
            lowered = body.lower()
            # Occurrence-weighted, capped per token so one repeated word
            # can't dominate; ties therefore prefer denser chunks, not
            # the file head.
            hits = sum(min(lowered.count(t), 5) for t in tokens)
            scored.append((hits, i + 1, body))
        # Greedy acceptance by score: the densest chunks win regardless of
        # where they sit in the file, up to the char budget.
        picked: list[tuple[int, int, str]] = []
        total = 0
        for hits, start, body in sorted(scored, key=lambda s: -s[0]):
            if hits <= 0:
                continue
            if total + len(body) > budget_chars:
                continue
            picked.append((hits, start, body))
            total += len(body) + 1
        if not picked:
            picked = scored[:1]
        picked.sort(key=lambda s: s[1])
        out: list[str] = []
        for _hits, start, body in picked:
            out.append(f"# ~line {start}\n{body}")
        return "\n".join(out)

    @staticmethod
    def _query_tokens(query: str, project_name: str | None = None) -> list[str]:
        """Tokenize the query, dropping stop/filler words and short noise.

        Splits compound tokens like "lazy-load" into both whole ("lazy-load")
        and parts ("lazy", "load") — the parts match symbols like `LazyLoader`
        that the whole token never will.
        """
        skip = STOP_WORDS | QUESTION_FILLER
        if project_name:
            skip = skip | {project_name.lower()}
        seen: set[str] = set()
        out: list[str] = []

        def add(tok: str) -> None:
            lowered = tok.lower()
            if len(lowered) < 3 or lowered in skip or lowered.isdigit():
                return
            if lowered not in seen:
                seen.add(lowered)
                out.append(lowered)

        for m in QUERY_TOKEN_RE.finditer(query):
            raw = m.group(0)
            add(raw)
            # Split on hyphens so "lazy-load" also yields "lazy" and "load".
            # Don't split on dots/underscores — "user.posts" is more valuable as whole.
            if "-" in raw:
                for piece in raw.split("-"):
                    add(piece)
        return out

    # ------------------------------------------------------------------
    # Import graph (personalized PageRank)
    # ------------------------------------------------------------------
    # Files are nodes; an edge A -> B exists when A imports B. PageRank with a
    # per-query personalization vector (seeded from the lexical/embedding base
    # score) elevates files that are *structurally central* to whatever the
    # query touches — aider validated this beats flat retrieval on repos where
    # the relevant file shares no vocabulary with the question.

    def _build_import_graph(self, skeletons: dict[str, dict[str, Any]]) -> dict[str, set[str]]:
        """Map each file to the set of *workspace* files it imports.

        Import records look like {"kind": "import"|"from", "module": "x.y",
        "name": "..."}. Resolution rules (stdlib-ish names, e.g. ``os``, are
        simply never found and produce no edge):
          * absolute import of workspace package:  "pkg.mod"      -> "pkg/mod.py"
          * from-import of sibling module:         "mod"          -> "mod.py"
            (anchored at the importing file's package AND at workspace root)
          * from-import of a name *from* a module: module path first; a bare
            class/function name never resolves to a file.
        """
        if not skeletons:
            return {}
        paths = set(skeletons)
        # Index: dotted module path -> file, for every plausible root.
        module_index: dict[str, str] = {}
        for p in paths:
            no_ext = p[:-3] if p.endswith(".py") else p
            dotted = no_ext.replace("/", ".")
            module_index[dotted] = p
            # Also index without leading package segments so "orm.session"
            # resolves inside "lib/sqlalchemy/orm/session.py" workspaces.
            parts = dotted.split(".")
            for i in range(1, len(parts)):
                suffix = ".".join(parts[i:])
                module_index.setdefault(suffix, p)

        def resolve(importer: str, module: str) -> str | None:
            if not module:
                return None
            direct = module_index.get(module)
            if direct is not None:
                return direct
            # Relative resolution: anchor module at importer's package dir.
            prefix = importer.rsplit("/", 1)[0].replace("/", ".") if "/" in importer else ""
            while prefix:
                cand = module_index.get(f"{prefix}.{module}")
                if cand is not None:
                    return cand
                prefix = prefix.rsplit(".", 1)[0] if "." in prefix else ""
            return None

        graph: dict[str, set[str]] = {p: set() for p in paths}
        for p, skel in skeletons.items():
            for imp in skel.get("imports", []):
                module = str(imp.get("module") or "")
                # "from x import name": the edge is to module x, not to name.
                target = resolve(p, module)
                if target is not None and target != p:
                    graph[p].add(target)
        return graph

    @staticmethod
    def _pagerank(
        graph: dict[str, set[str]],
        personalization: dict[str, float],
        damping: float = GRAPH_DAMPING,
        iterations: int = GRAPH_ITERATIONS,
    ) -> dict[str, float]:
        """Personalized PageRank in pure Python (power iteration).

        ``personalization`` need not be normalized; it is L1-normalized here.
        When it is all-zero the teleport distribution is uniform, i.e. plain
        PageRank. Dangling nodes (no out-edges) distribute their mass via the
        personalization vector, which keeps the math honest on real repos
        (most leaf files import nothing in-workspace).
        """
        nodes = list(graph)
        n = len(nodes)
        if n == 0:
            return {}
        total_personalization = sum(max(0.0, v) for v in personalization.values())
        if total_personalization > 0:
            teleport = {
                k: max(0.0, personalization.get(k, 0.0)) / total_personalization
                for k in nodes
            }
        else:
            teleport = dict.fromkeys(nodes, 1.0 / n)

        ranks = dict.fromkeys(nodes, 1.0 / n)
        for _ in range(iterations):
            new = {k: (1.0 - damping) * teleport[k] for k in nodes}
            dangling_mass = damping * sum(ranks[k] for k in nodes if not graph[k])
            for k in nodes:
                new[k] += dangling_mass * teleport[k]
            for src in nodes:
                outs = graph[src]
                if not outs:
                    continue
                share = damping * ranks[src] / len(outs)
                for dst in outs:
                    new[dst] += share
            ranks = new
        return ranks

    def _graph_scores(
        self,
        skeletons: dict[str, dict[str, Any]],
        base_scores: dict[str, float],
    ) -> dict[str, float]:
        """PageRank ranks normalized to [0, 1]; personalization from base scores.

        Generic "hub" modules (``typing.py`` — imported by everyone, importing
        no one) attract disproportionate PageRank without adding
        query-specific signal. We cap any node whose out-degree is 0 and whose
        in-degree exceeds half the graph at half the next-best score: true
        hubs like ``orm/__init__.py`` re-export many modules (high out-degree)
        and are unaffected.
        """
        graph = self._build_import_graph(skeletons)
        if not any(graph.values()):
            return {}
        ranks = self._pagerank(graph, base_scores)
        peak = max(ranks.values(), default=0.0)
        if peak <= 0:
            return {}

        in_degree = dict.fromkeys(graph, 0)
        for outs in graph.values():
            for dst in outs:
                in_degree[dst] += 1
        n = len(graph)
        hub_cap_eligible = sorted(
            (r for p, r in ranks.items() if not (not graph[p] and in_degree[p] > n / 2)),
            reverse=True,
        )
        cap_reference = hub_cap_eligible[0] if hub_cap_eligible else peak

        out: dict[str, float] = {}
        for p, r in ranks.items():
            if not graph[p] and in_degree[p] > n / 2:
                r = min(r, cap_reference * 0.5)
            out[p] = r / peak
        return out

    def _score_file(
        self,
        relpath: str,
        skeleton: dict[str, Any],
        query_tokens: list[str],
        embed_scores: dict[str, float] | None,
        max_lexical: float,
    ) -> RankedFile:
        path_hits = 0
        symbol_hits = 0
        semantic_hits = 0
        matches: list[str] = []

        path_lower = relpath.lower()
        symbols_text_parts: list[str] = []
        for imp in skeleton.get("imports", []):
            symbols_text_parts.append(str(imp.get("name", "") or ""))
            symbols_text_parts.append(str(imp.get("module", "") or ""))
        for fn in skeleton.get("functions", []):
            symbols_text_parts.append(str(fn.get("name", "") or ""))
        for cls in skeleton.get("classes", []):
            symbols_text_parts.append(str(cls.get("name", "") or ""))
            for m in cls.get("methods", []):
                symbols_text_parts.append(str(m.get("name", "") or ""))
        for var in skeleton.get("variables", []):
            symbols_text_parts.append(str(var.get("name", "") or ""))
        symbols_blob = " ".join(symbols_text_parts).lower()

        raw_semantic = skeleton.get("semantic")
        semantic = raw_semantic if isinstance(raw_semantic, dict) else {}
        sem_blob = str(semantic.get("summary", "")).lower()

        for tok in query_tokens:
            # Word-boundary match in path: "pool" should hit "pool.py" but not
            # "pool_cleaner.py" unless the token is the full path segment.
            if re.search(rf"(?<![a-z0-9_]){re.escape(tok)}(?![a-z0-9_])", path_lower):
                path_hits += 1
                matches.append(f"path:{tok}")
            # Symbols use word-boundary too — "connect" shouldn't match "connection"
            # when the token is "connect", otherwise every CRUD method matches.
            if re.search(rf"(?<![a-z0-9_]){re.escape(tok)}(?![a-z0-9_])", symbols_blob):
                symbol_hits += 1
                matches.append(f"symbol:{tok}")
            # Semantic summaries are prose, so substring match is fine here;
            # we accept "lazy"+"lazyload" linking.
            if sem_blob and tok in sem_blob:
                semantic_hits += 1
                matches.append(f"sem:{tok}")

        lexical = path_hits * 3.0 + symbol_hits * 2.0 + semantic_hits * 1.0
        embed_sim = (embed_scores or {}).get(relpath)

        if embed_sim is not None and max_lexical > 0:
            # Normalize lexical into [0, 1] relative to best. Blend varies by
            # signal strength: when lexical is strong, trust it; when lexical
            # is weak (paraphrasey queries), let embeddings dominate.
            lex_normalized = lexical / max_lexical
            # If lexical score is 0 (no word-boundary match), defer almost
            # entirely to the embedding - that's exactly when lexical fails.
            if lexical == 0:
                score = 0.15 * 0 + 0.85 * embed_sim
            else:
                score = 0.45 * lex_normalized + 0.55 * embed_sim
        elif embed_sim is not None:
            score = embed_sim  # no lexical signal
        else:
            score = lexical

        return RankedFile(
            path=relpath,
            score=score,
            matches=matches,
            skeleton=skeleton,
            semantic=semantic,
            embed_score=embed_sim,
        )

    def rank(self, query: str) -> list[RankedFile]:
        """Rank every cached file, descending. Embeddings blended when enabled."""
        # Derive project name from workspace dir so we can suppress its tokens.
        # "sqlalchemy" matching every single file's semantic summary is noise.
        project_name = self.ast.workspace.name.lower() or None
        tokens = self._query_tokens(query, project_name=project_name)
        skeletons = self.ast.all_skeletons()
        if not skeletons:
            return []

        embed_scores: dict[str, float] | None = None
        if self.embedder and self.embedder.enabled:
            embed_scores = self.embedder.rank(query)

        lexical_scores = [
            (self._score_file(p, s, tokens, embed_scores=None, max_lexical=1.0), p, s)
            for p, s in skeletons.items()
        ]
        max_lex = max((rf.score for rf, _, _ in lexical_scores), default=1.0)
        ranked = [
            self._score_file(p, s, tokens, embed_scores, max_lex) for p, s in skeletons.items()
        ]

        # Third signal: personalized PageRank over the import graph. The
        # personalization vector is each file's blended base score, so the
        # graph amplifies files *structurally connected* to the best lexical
        # / embedding hits rather than running off on its own.
        base = {r.path: max(r.score, 0.0) for r in ranked}
        graph_scores = self._graph_scores(skeletons, base)
        if graph_scores:
            w = GRAPH_BLEND_WEIGHT
            by_path = {r.path: r for r in ranked}
            for path, gscore in graph_scores.items():
                rf = by_path.get(path)
                if rf is None:
                    continue
                rf.graph_score = gscore
                rf.score = (1.0 - w) * rf.score + w * gscore

        ranked.sort(key=lambda r: (-r.score, r.path))
        return ranked

    def top_relevant(self, query: str, max_files: int = MAX_CONTEXT_FILES) -> list[RankedFile]:
        """Return the top-<max_files> most relevant files (score > 0 first)."""
        ranked = self.rank(query)
        positive = [r for r in ranked if r.score > 0]
        if not positive:
            return ranked[:max_files]
        return positive[:max_files]

    @staticmethod
    def _mentioned_files(query: str) -> list[str]:
        """Paths the user pinned with @file.py mentions (Cursor/Continue style)."""
        return [m.group(1).replace("\\", "/") for m in MENTION_RE.finditer(query)]

    def _forced_ranked(self, mentions: list[str], skeletons: dict[str, Any]) -> list[RankedFile]:
        """Build RankedFile entries for @-mentioned paths, ignoring relevance."""
        out: list[RankedFile] = []
        for mention in mentions:
            for rel, skel in skeletons.items():
                if rel == mention or rel.endswith("/" + mention):
                    sem = skel.get("semantic")
                    out.append(
                        RankedFile(
                            path=rel,
                            score=10.0,
                            matches=["@mention"],
                            skeleton=skel,
                            semantic=sem if isinstance(sem, dict) else {},
                        )
                    )
                    break
        return out

    # ------------------------------------------------------------------
    # Prompt assembly
    # ------------------------------------------------------------------

    @staticmethod
    def _ast_block(ranked: RankedFile) -> str:
        lines = [f"File: {ranked.path}"]
        imp = ranked.skeleton.get("imports", [])
        if imp:
            lines.append(" imports:")
            for i in imp:
                if i.get("kind") == "from":
                    lines.append(f"   - from {i.get('module','')} import {i.get('name','')}")
                else:
                    nm = i.get("module", "")
                    alias = i.get("name", "")
                    lines.append(f"   - import {nm}" + (f" as {alias}" if alias else ""))
        for cls in ranked.skeleton.get("classes", []):
            doc = (cls.get("doc") or "").replace("\n", " ")
            bases = f"({', '.join(cls.get('bases', []))})" if cls.get("bases") else ""
            lines.append(f" class {cls.get('name','')}{bases}  # docstring: {doc}")
            for m in cls.get("methods", []):
                lines.append(
                    f"   - {m.get('type','method')} {m.get('name','')}{m.get('signature','()')}"
                )
        for fn in ranked.skeleton.get("functions", []):
            doc = (fn.get("doc") or "").replace("\n", " ")
            lines.append(
                f" {fn.get('type','function')} {fn.get('name','')}{fn.get('signature','()')}  # {doc}".rstrip()
            )
        return "\n".join(lines)

    @staticmethod
    def _semantic_block(ranked: RankedFile) -> str:
        if ranked.semantic and ranked.semantic.get("summary"):
            summary = str(ranked.semantic["summary"])
            if len(summary) > SEMANTIC_SNIPPET_CHARS:
                summary = summary[: SEMANTIC_SNIPPET_CHARS - 3] + "..."
            return f"[{ranked.path}]\n{summary}"
        return f"[{ranked.path}]\n(no semantic summary — encoder pass not run or parse error)"

    def _history_block(self) -> str:
        """Last few turns as a compact context block (empty when none)."""
        if not self.history:
            return ""
        parts = []
        for q, a in self.history[-MAX_HISTORY_TURNS:]:
            clipped = a if len(a) <= 280 else a[:280] + "..."
            parts.append(f"USER: {q}\nASSISTANT: {clipped}")
        return "<conversation_history>\n" + "\n---\n".join(parts) + "\n</conversation_history>\n\n"

    def _project_map(self) -> str:
        """Terse symbol outline of every indexed file (zero LLM cost).

        Built deterministically from the AST sidecar - the same repo map
        competitors charge tokens to reconstruct via tree-sitter + an LLM.
        """
        cache = load_cache(self.ast.cache_file)
        files_map: dict[str, Any] = cache.get("files", {})
        if not files_map:
            return ""
        lines: list[str] = []
        total = 0
        shown = 0
        for rel in sorted(files_map):
            skel = files_map[rel]
            if skel.get("parse_error"):
                continue
            names: list[str] = []
            for cls in skel.get("classes") or []:
                names.append(cls.get("name", ""))
            for fn in skel.get("functions") or []:
                names.append(fn.get("name", ""))
            for var in skel.get("variables") or []:
                names.append(var.get("name", ""))
            names = [n for n in names if n]
            if not names:
                continue
            line = f"{rel}: {', '.join(names)}"
            if total + len(line) > PROJECT_MAP_BUDGET_CHARS:
                break
            lines.append(line)
            total += len(line) + 1
            shown += 1
        if shown < len(files_map):
            lines.append(f"... and {len(files_map) - shown} more files")
        return "\n".join(lines)

    def build_prompt(
        self,
        query: str,
        max_files: int = MAX_CONTEXT_FILES,
        plan: bool = False,
    ) -> tuple[str, list[str]]:
        """Build the hybrid structured prompt.

        Returns (prompt, ranked_paths_used). When ``needs_source(query)``
        is true, raw source chunks are embedded in a ``<raw_source>`` block.
        ``@path.py`` mentions force those files into the context slots.
        """
        ranked = self.top_relevant(query, max_files=max_files)
        forced = self._forced_ranked(self._mentioned_files(query), self.ast.all_skeletons())
        if forced:
            seen = {r.path for r in forced}
            ranked = forced + [r for r in ranked if r.path not in seen]
            ranked = ranked[:max_files]
        ast_parts = [self._ast_block(r) for r in ranked]
        sem_parts = [self._semantic_block(r) for r in ranked]
        map_block = self._project_map()

        raw_block = ""
        injected: list[str] = []
        if self.needs_source(query) and ranked:
            edit = self.has_edit_intent(query)
            want = ranked[:1] if edit else ranked[:MAX_CONTEXT_FILES]
            per_file = RAW_SOURCE_BUDGET_CHARS if edit else EXPLAIN_SOURCE_CHARS
            q_tokens = self._query_tokens(query)
            parts: list[str] = []
            for top in want:
                try:
                    src_path = self.ast.workspace / top.path
                    text = src_path.read_text(encoding="utf-8", errors="replace")
                    if text:
                        text = (
                            text[:per_file]
                            if edit
                            else self._relevant_chunks(text, q_tokens, per_file)
                        )
                        parts.append(
                            "<raw_source>\n"
                            f"# File: {top.path}\n```python\n{text}\n```\n"
                            "</raw_source>\n"
                        )
                        injected.append(top.path)
                except OSError:
                    continue
            raw_block = "\n".join(parts) + ("\n" if parts else "")

        prompt = (
            (self.prompt_template or DEFAULT_PROMPT_TEMPLATE)
            + self._history_block()
            + "<project_map>\n"
            + (map_block if map_block else "(no project map - run the index pass first)")
            + "\n</project_map>\n\n"
            + "<ast_structure>\n"
            + ("\n\n".join(ast_parts) if ast_parts else "(no relevant AST data)")
            + "\n</ast_structure>\n\n"
            "<semantic_logic>\n"
            + ("\n\n".join(sem_parts) if sem_parts else "(no semantic data)")
            + "\n</semantic_logic>\n\n"
            + raw_block
            + "<user_query>\n"
            + query.strip()
            + "\n</user_query>\n\n"
            + (
                PLANNING_INSTRUCTION
                if plan
                else (
                    PATCH_FORMAT_INSTRUCTION
                    if self.has_edit_intent(query)
                    else "Answer concisely; cite the exact file paths and symbols you reference."
                )
            )
        )
        return prompt, [r.path for r in ranked]

    # ------------------------------------------------------------------
    # Answer
    # ------------------------------------------------------------------

    def answer(
        self,
        query: str,
        max_files: int = MAX_CONTEXT_FILES,
        on_chunk: Callable[[str], None] | None = None,
        record_history: bool = True,
        num_predict: int | None = None,
        plan: bool = False,
        cancel_event: threading.Event | None = None,
    ) -> DecoderAnswer:
        """Run a routed query.

        If ``on_chunk`` is provided, uses streaming (NDJSON) and invokes the
        callback with each text fragment as it arrives. Otherwise, blocks until
        the full answer is available.

        ``num_predict`` caps generated tokens; falls back to the router default
        (``CODELORE_MAX_TOKENS`` env, else 768). ~120 words ≈ 200 tokens.

        ``plan=True`` swaps the patch instruction for a planning instruction
        (no code is written).

        ``cancel_event``: when set mid-stream, generation stops, the partial
        text is returned with ``cancelled=True`` and history is not touched.
        """
        limit = num_predict if num_predict is not None else self.num_predict
        prompt, ranked_paths = self.build_prompt(query, max_files=max_files, plan=plan)
        edit_intent = self.has_edit_intent(query)
        injected = ranked_paths[:1] if self.needs_source(query) and ranked_paths else []
        started = time.perf_counter()

        final_text = ""
        cancelled = False
        model_used = self.decoder_model
        evaluated = 0
        try:
            if on_chunk is not None:
                chunks: list[str] = []
                for payload in self.decoder_client.generate_stream(
                    prompt=prompt,
                    model=self.decoder_model,
                    temperature=self.temperature,
                    num_predict=limit,
                    timeout=DECODER_TIMEOUT_S,
                ):
                    if cancel_event is not None and cancel_event.is_set():
                        cancelled = True
                        break
                    piece = payload.get("response", "")
                    if piece:
                        chunks.append(piece)
                        on_chunk(piece)
                    model_used = payload.get("model", model_used)
                    if payload.get("done"):
                        evaluated = int(payload.get("eval_count", 0) or 0)
                        break
                final_text = "".join(chunks).strip()
            else:
                result = self.decoder_client.generate(
                    prompt=prompt,
                    model=self.decoder_model,
                    temperature=self.temperature,
                    num_predict=limit,
                    timeout=DECODER_TIMEOUT_S,
                )
                final_text = result.text.strip()
                model_used = result.model
                evaluated = result.eval_count
        except OllamaError as exc:
            raise OllamaError(f"decoder call failed: {exc}") from exc

        if not final_text and not cancelled:
            # Reasoning models can spend an entire cap on hidden reasoning,
            # returning an empty answer (even at larger caps - gpt-5.5 did
            # this at 768). Retry once with room, bounded to cap spend.
            retry_cap = min(max(limit * 2, 768), 2048)
            try:
                retried = self.decoder_client.generate(
                    prompt=prompt,
                    model=self.decoder_model,
                    temperature=self.temperature,
                    num_predict=retry_cap,
                    timeout=DECODER_TIMEOUT_S,
                )
            except OllamaError:
                retried = None
            if retried is not None and retried.text.strip():
                final_text = retried.text.strip()
                model_used = retried.model
                evaluated = retried.eval_count

        duration = time.perf_counter() - started
        if record_history and final_text and not cancelled:
            self.history.append((query, final_text))

        patches: list[FilePatch] = []
        no_patch = False
        if edit_intent and not plan and final_text:
            if final_text.strip() == "NO_PATCH":
                no_patch = True
            else:
                patches = parse_patch(final_text)

        return DecoderAnswer(
            text=final_text,
            model=model_used,
            prompt=prompt,
            prompt_length=len(prompt),
            duration_s=duration,
            evaluated_tokens=evaluated,
            ranked_files_used=ranked_paths,
            edit_intent=edit_intent,
            raw_injected_files=injected,
            ranking_mode=self.ranking_mode,
            patches=patches,
            no_patch=no_patch,
            cancelled=cancelled,
        )

    def clear_history(self) -> None:
        self.history.clear()

    # ------------------------------------------------------------------
    # Fix loop (Aider-style: edit -> verify -> iterate)
    # ------------------------------------------------------------------

    def fix_loop(
        self,
        query: str,
        verify_command: Sequence[str] | None = None,
        max_iters: int = 3,
        auto_commit: bool = False,
        on_event: Callable[[str], None] | None = None,
    ) -> FixResult:
        """Edit the workspace and iterate until ``verify_command`` passes.

        Each iteration: generate a patch, apply it atomically, run the
        verify command in the workspace, and on failure feed the error
        output back to the decoder for another attempt. On success (or when
        no verifier is given, after a clean apply) optionally commits via
        git - the loop competitors (Aider) charge a model call for.
        """
        result = FixResult(success=False, iterations=0)
        prompt_query = query
        last_error = ""
        applied_total: list[str] = []
        if isinstance(verify_command, str):
            quoted = '"' in verify_command or "'" in verify_command
            # Quoted strings follow POSIX quoting; unquoted Windows paths
            # keep their backslashes (posix mode would eat them).
            verify_command = shlex.split(
                verify_command, posix=quoted or os.name != "nt"
            )

        for iteration in range(1, max_iters + 1):
            result.iterations = iteration
            ans = self.answer(prompt_query)
            result.answer_texts.append(ans.text)
            if ans.no_patch or not ans.patches:
                result.final_error = last_error or "decoder produced no patch"
                return result

            applied = apply_patch(self.ast.workspace, ans.patches)
            for f in applied.applied:
                if f not in applied_total:
                    applied_total.append(f)
            result.applied_files = list(applied_total)

            if not applied.ok:
                last_error = "patch apply failed: " + applied.details
                if on_event:
                    on_event(f"apply failed: {last_error}")
                prompt_query = (
                    f"{query}\n\nThe previous patch failed to apply:\n"
                    f"<apply_error>{last_error}</apply_error>\n"
                    "Produce corrected patch hunks."
                )
                continue

            # Refresh the AST sidecar so the next iteration ranks and reads
            # the *current* file contents, not the pre-patch state.
            self.ast.scan(force=True)

            if verify_command is None:
                result.success = True
                break

            proc = None
            try:
                proc = subprocess.run(
                    list(verify_command),
                    cwd=self.ast.workspace,
                    capture_output=True,
                    text=True,
                    timeout=VERIFY_TIMEOUT_S,
                    shell=False,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                last_error = f"verify command failed to run: {exc}"
            else:
                assert proc is not None
                result.verify_output = (proc.stdout or "") + (proc.stderr or "")
                last_error = ""
            if proc is not None and proc.returncode == 0:
                result.success = True
                break

            if proc is None:
                verify_out = last_error
            else:
                verify_out = (result.verify_output or "no output")[:4000]
            if on_event:
                on_event(f"verification failed ({iteration}/{max_iters}) - retrying")
            prompt_query = (
                f"{query}\n\nThe previous patch failed verification. "
                "Test/check output:\n"
                f"<verify_errors>\n{verify_out}\n</verify_errors>\n"
                "Find the cause, fix the code, and produce corrected patch hunks."
            )

        if result.success and auto_commit:
            result.committed = self._git_commit(query, applied_total)

        if not result.success:
            result.final_error = last_error or (
                f"verification still failing after {max_iters} iterations\n"
                f"{result.verify_output[-2000:]}"
            )
        return result

    def _git_commit(self, query: str, files: Sequence[str] | None = None) -> bool:
        """Stage and commit only the loop's edits (or everything if none
        given). Best-effort; never touches unrelated user changes."""
        if shutil.which("git") is None:
            return False
        ws = str(self.ast.workspace)
        try:
            if subprocess.run(
                ["git", "-C", ws, "rev-parse", "--git-dir"],
                capture_output=True,
                timeout=15,
            ).returncode != 0:
                return False
            add_cmd = ["git", "-C", ws, "add", "-A"] if not files else (
                ["git", "-C", ws, "add", "--"] + list(files)
            )
            if subprocess.run(add_cmd, capture_output=True, timeout=60).returncode != 0:
                return False
            message = f"codelore: {query.strip()[:80]}"
            return (
                subprocess.run(
                    ["git", "-C", ws, "commit", "-m", message],
                    capture_output=True,
                    timeout=60,
                ).returncode
                == 0
            )
        except (OSError, subprocess.TimeoutExpired):
            return False
