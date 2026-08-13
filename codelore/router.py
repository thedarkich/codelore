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

import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .ast_engine import ASTEngine
from .config import CodeloreConfig
from .llm_client import DEFAULT_DECODER_MODEL, OllamaClient, OllamaError
from .patch import PATCH_FORMAT_INSTRUCTION, FilePatch, parse_patch
from .semantic import SemanticEngine

DECODER_TIMEOUT_S = 600
QUERY_TOKEN_RE = re.compile(r"[a-zA-Z_][a-zA-Z0-9_./\\-]*")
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
SEMANTIC_SNIPPET_CHARS = 320
RAW_SOURCE_BUDGET_CHARS = 9000
MAX_HISTORY_TURNS = 4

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


class CodeloreRouter:
    """Orchestrates ast + semantic channels into a single decoder prompt."""

    def __init__(
        self,
        workspace: str | Path,
        decoder_model: str | None = None,
        client: OllamaClient | Any | None = None,
        temperature: float = 0.2,
        config: CodeloreConfig | None = None,
    ):
        import os

        self.config = config
        self.ast = ASTEngine(workspace)
        self.semantic = SemanticEngine(workspace, client=client, config=config)
        self.client = self.semantic.client  # shared session
        self.decoder_model = (
            decoder_model
            or (config.decoder_model if config is not None else None)
            or os.environ.get("CODELORE_DECODER_MODEL", DEFAULT_DECODER_MODEL)
        )
        self.temperature = temperature
        self._embedder: Any = None
        self._embed_checked = False
        self.history: list[tuple[str, str]] = []  # (user_query, answer)
        # Initialize embedding subsystem immediately so ranking_mode is accurate
        # (cheap when disabled: one list_models call + one embed probe).
        self._bootstrap_embeddings()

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
            from .embed import EmbeddingEngine

            engine = EmbeddingEngine(self.ast.workspace, self.client, self.ast, config=self.config)
            engine.detect()
            if engine.enabled:
                engine.ensure_embeddings(verbose=False)
            self._embedder = engine
        except Exception:
            self._embedder = None

    @property
    def embedder(self):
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

    # ------------------------------------------------------------------
    # Relevance ranking
    # ------------------------------------------------------------------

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

    def _build_import_graph(self, skeletons: dict[str, dict]) -> dict[str, set[str]]:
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
        skeletons: dict[str, dict],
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
        skeleton: dict,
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

        semantic = skeleton.get("semantic") if isinstance(skeleton.get("semantic"), dict) else {}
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

    def build_prompt(self, query: str, max_files: int = MAX_CONTEXT_FILES) -> tuple[str, list[str]]:
        """Build the hybrid structured prompt.

        Returns (prompt, ranked_paths_used). When ``has_edit_intent(query)``
        is true, the top-ranked file's raw source is embedded in a
        ``<raw_source>`` block so the decoder can write exact diffs.
        """
        ranked = self.top_relevant(query, max_files=max_files)
        ast_parts = [self._ast_block(r) for r in ranked]
        sem_parts = [self._semantic_block(r) for r in ranked]

        raw_block = ""
        injected: list[str] = []
        if self.has_edit_intent(query) and ranked:
            top = ranked[0]
            try:
                src_path = self.ast.workspace / top.path
                text = src_path.read_text(encoding="utf-8", errors="replace")
                if text:
                    text = text[:RAW_SOURCE_BUDGET_CHARS]
                    raw_block = (
                        "<raw_source>\n"
                        f"# File: {top.path}\n```python\n{text}\n```\n"
                        "</raw_source>\n\n"
                    )
                    injected.append(top.path)
            except OSError:
                raw_block = ""

        prompt = (
            "You are codelore, a precise code-generation & analysis assistant.\n"
            "You work from a deterministic AST skeleton plus an encoder-compressed semantic summary.\n\n"
            + self._history_block()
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
                PATCH_FORMAT_INSTRUCTION
                if self.has_edit_intent(query)
                else "Answer concisely and accurately; reference ast_structure/semantic_logic where relevant."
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
    ) -> DecoderAnswer:
        """Run a routed query.

        If ``on_chunk`` is provided, uses streaming (NDJSON) and invokes the
        callback with each text fragment as it arrives. Otherwise, blocks until
        the full answer is available.
        """
        prompt, ranked_paths = self.build_prompt(query, max_files=max_files)
        edit_intent = self.has_edit_intent(query)
        injected = ranked_paths[:1] if edit_intent and ranked_paths else []
        started = time.perf_counter()

        final_text = ""
        model_used = self.decoder_model
        evaluated = 0
        try:
            if on_chunk is not None:
                chunks: list[str] = []
                for payload in self.client.generate_stream(
                    prompt=prompt,
                    model=self.decoder_model,
                    temperature=self.temperature,
                    num_predict=768,
                    timeout=DECODER_TIMEOUT_S,
                ):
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
                result = self.client.generate(
                    prompt=prompt,
                    model=self.decoder_model,
                    temperature=self.temperature,
                    num_predict=768,
                    timeout=DECODER_TIMEOUT_S,
                )
                final_text = result.text.strip()
                model_used = result.model
                evaluated = result.eval_count
        except OllamaError as exc:
            raise OllamaError(f"decoder call failed: {exc}") from exc

        duration = time.perf_counter() - started
        if record_history and final_text:
            self.history.append((query, final_text))

        patches: list[FilePatch] = []
        no_patch = False
        if edit_intent and final_text:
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
        )

    def clear_history(self) -> None:
        self.history.clear()
