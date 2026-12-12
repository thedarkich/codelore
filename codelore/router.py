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

import ast
import json
import math
import operator
import os
import re
import shlex
import shutil
import subprocess
import threading
import time
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .ast_engine import LANGUAGE_EXTENSIONS, ASTEngine
from .config import CodeloreConfig
from .embed import EmbeddingEngine
from .llm_client import DEFAULT_DECODER_MODEL, OllamaClient, OllamaError, create_client
from .patch import PATCH_FORMAT_INSTRUCTION, FilePatch, apply_patch, parse_patch
from .semantic import SemanticEngine
from .symbol_index import SymbolIndex

DECODER_TIMEOUT_S = 600
VERIFY_TIMEOUT_S = 300
QUERY_TOKEN_RE = re.compile(r"[a-zA-Z_][a-zA-Z0-9_./\\-]*")
_CAMEL_SPLIT_RE = re.compile(r"[A-Z]+(?=[A-Z][a-z]|\b)|[A-Z]?[a-z]+|[0-9]+")
_MENTION_EXTS = "|".join(re.escape(ext.lstrip(".")) for ext in sorted(LANGUAGE_EXTENSIONS))
MENTION_RE = re.compile(rf"@([A-Za-z0-9_][A-Za-z0-9_./\\-]*\.(?:{_MENTION_EXTS}))", re.IGNORECASE)
_LANG_FENCE: dict[str, str] = {
    "python": "python",
    "javascript": "javascript",
    "typescript": "typescript",
    "go": "go",
    "rust": "rust",
    "java": "java",
    "kotlin": "kotlin",
    "c": "c",
    "cpp": "cpp",
    "csharp": "csharp",
    "ruby": "ruby",
    "lua": "lua",
    "php": "php",
    "swift": "swift",
    "shell": "bash",
    "sql": "sql",
    "json": "json",
}
RRF_K = 40.0
BM25_K1 = 1.5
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


# Field hyperparameters for BM25F: (weight, length-normalization b)
_BM25F_FIELDS: tuple[tuple[str, float, float], ...] = (
    ("path", 3.5, 0.40),
    ("symbols", 3.4, 0.50),
    ("docs", 2.2, 0.60),
    ("semantic", 2.0, 0.50),
    ("literals", 1.9, 0.55),
    ("refs", 0.7, 0.70),
)


_TEST_PATH_RE = re.compile(
    r"(?:^|/)(?:tests?|__tests__|spec|specs)/|(?:^|/)test_[^/]+$|_(?:test|spec)\.[^/]+$|\.(?:test|spec)\.[^/]+$",
    re.IGNORECASE,
)
_TEST_QUERY_TOKENS = frozenset({"test", "tests", "testing", "pytest", "unittest", "spec", "specs", "mock", "fixture"})


def _is_test_path(relpath: str) -> bool:
    return bool(_TEST_PATH_RE.search(relpath))


class _BM25FIndex:
    """In-memory inverted BM25F index with bigram proximity & query coordination."""

    @staticmethod
    def _add_bigrams_from_seq(seq: list[str], dst: set[tuple[str, str]]) -> None:
        stems = [
            CodeloreRouter._stem_token(p)
            for p in seq
            if len(p) >= 3 and p not in STOP_WORDS and not p.isdigit()
        ]
        for i in range(len(stems) - 1):
            if stems[i] != stems[i + 1]:
                dst.add((stems[i], stems[i + 1]))

    @staticmethod
    def _record_sym_parts(
        name: str,
        dst_sets: list[frozenset[str]],
        seen_sets: set[frozenset[str]],
        dst_bigrams: set[tuple[str, str]],
    ) -> None:
        split_parts = CodeloreRouter._split_identifier(name)
        _BM25FIndex._add_bigrams_from_seq(split_parts, dst_bigrams)
        parts = frozenset(
            CodeloreRouter._stem_token(p)
            for p in split_parts
            if len(p) >= 3 and p not in STOP_WORDS and not p.isdigit()
        )
        if len(parts) >= 2 and parts not in seen_sets:
            seen_sets.add(parts)
            dst_sets.append(parts)

    def __init__(self, skeletons: dict[str, dict[str, Any]]):
        self.num_docs = len(skeletons)
        self._docs: dict[str, dict[str, tuple[Counter[str], Counter[str], int]]] = {}
        self._exact_symbols: dict[str, set[str]] = {}
        self._exact_files: dict[str, set[str]] = {}
        self._symbol_parts: dict[str, list[frozenset[str]]] = {}
        self._doc_bigrams: dict[str, frozenset[tuple[str, str]]] = {}
        self._postings: dict[str, set[str]] = {}
        self._df: Counter[str] = Counter()
        self._idf_cache: dict[str, float] = {}
        self._avg_len: dict[str, float] = {}

        field_totals: dict[str, int] = {name: 0 for name, _, _ in _BM25F_FIELDS}

        for relpath, skel in skeletons.items():
            exact_syms: set[str] = set()
            exact_files: set[str] = set()
            sym_part_sets: list[frozenset[str]] = []
            seen_sym_sets: set[frozenset[str]] = set()
            bigrams: set[tuple[str, str]] = set()

            base = relpath.rsplit("/", 1)[-1].lower()
            exact_files.add(base)
            stem_base = os.path.splitext(base)[0]
            if len(stem_base) >= 3:
                exact_files.add(stem_base)
            exact_files.add(relpath.lower())
            self._add_bigrams_from_seq(CodeloreRouter._split_identifier(relpath), bigrams)

            # Collect field raw texts
            path_tokens = self._tokenize_field(relpath, include_whole=True)

            sym_raws: list[str] = []
            doc_raws: list[str] = []
            ref_raws: list[str] = []

            mod_doc = skel.get("module_doc")
            if isinstance(mod_doc, str) and mod_doc:
                doc_raws.append(mod_doc)

            for cls in skel.get("classes") or []:
                cname = str(cls.get("name") or "")
                if cname:
                    sym_raws.append(cname)
                    exact_syms.add(cname.lower())
                    self._record_sym_parts(cname, sym_part_sets, seen_sym_sets, bigrams)
                if cls.get("doc"):
                    doc_raws.append(str(cls["doc"]))
                for base_cls in cls.get("bases") or []:
                    doc_raws.append(str(base_cls))
                for m in cls.get("methods") or []:
                    mname = str(m.get("name") or "")
                    if mname:
                        sym_raws.append(mname)
                        exact_syms.add(mname.lower())
                        self._record_sym_parts(mname, sym_part_sets, seen_sym_sets, bigrams)
                        if cname:
                            exact_syms.add(f"{cname}.{mname}".lower())
                    if m.get("doc"):
                        doc_raws.append(str(m["doc"]))
                    if m.get("signature"):
                        doc_raws.append(str(m["signature"]))
                    for dec in m.get("decorators") or []:
                        doc_raws.append(str(dec))
                    for callee in m.get("calls") or []:
                        ref_raws.append(str(callee))

            for fn in skel.get("functions") or []:
                fname = str(fn.get("name") or "")
                if fname:
                    sym_raws.append(fname)
                    exact_syms.add(fname.lower())
                    self._record_sym_parts(fname, sym_part_sets, seen_sym_sets, bigrams)
                if fn.get("doc"):
                    doc_raws.append(str(fn["doc"]))
                if fn.get("signature"):
                    doc_raws.append(str(fn["signature"]))
                for dec in fn.get("decorators") or []:
                    doc_raws.append(str(dec))
                for callee in fn.get("calls") or []:
                    ref_raws.append(str(callee))

            for var in skel.get("variables") or []:
                vname = str(var.get("name") or "")
                if vname:
                    sym_raws.append(vname)
                    exact_syms.add(vname.lower())
                    self._record_sym_parts(vname, sym_part_sets, seen_sym_sets, bigrams)
                if var.get("annotation"):
                    doc_raws.append(str(var["annotation"]))

            for imp in skel.get("imports") or []:
                if imp.get("module"):
                    ref_raws.append(str(imp["module"]))
                if imp.get("name"):
                    ref_raws.append(str(imp["name"]))

            for r in skel.get("references") or []:
                ref_raws.append(str(r))

            raw_semantic = skel.get("semantic")
            sem_text = str(raw_semantic.get("summary", "")) if isinstance(raw_semantic, dict) else ""
            lit_text = " ".join(str(x) for x in (skel.get("literals") or ()) if x)

            for text_piece in doc_raws:
                self._add_bigrams_from_seq(CodeloreRouter._split_identifier(text_piece), bigrams)
            if sem_text:
                self._add_bigrams_from_seq(CodeloreRouter._split_identifier(sem_text), bigrams)
            if lit_text:
                self._add_bigrams_from_seq(CodeloreRouter._split_identifier(lit_text), bigrams)

            field_map: dict[str, tuple[Counter[str], Counter[str], int]] = {
                "path": path_tokens,
                "symbols": self._tokenize_field(" ".join(sym_raws), include_whole=True),
                "docs": self._tokenize_field(" ".join(doc_raws), include_whole=False),
                "semantic": self._tokenize_field(sem_text, include_whole=False),
                "literals": self._tokenize_field(lit_text, include_whole=True),
                "refs": self._tokenize_field(" ".join(ref_raws), include_whole=True),
            }
            self._docs[relpath] = field_map
            self._exact_symbols[relpath] = exact_syms
            self._exact_files[relpath] = exact_files
            self._symbol_parts[relpath] = sym_part_sets
            self._doc_bigrams[relpath] = frozenset(bigrams)

            doc_stems: set[str] = set()
            for fname_key, (_exact_c, stem_c, flen) in field_map.items():
                field_totals[fname_key] += flen
                doc_stems.update(stem_c.keys())
            for st in doc_stems:
                self._df[st] += 1
                self._postings.setdefault(st, set()).add(relpath)

        denom = max(1, self.num_docs)
        for name, _, _ in _BM25F_FIELDS:
            self._avg_len[name] = max(1.0, field_totals[name] / denom)

    @staticmethod
    def _tokenize_field(text: str, *, include_whole: bool) -> tuple[Counter[str], Counter[str], int]:
        if not text:
            return Counter(), Counter(), 0
        exact_c: Counter[str] = Counter()
        stem_c: Counter[str] = Counter()
        length = 0
        for m in QUERY_TOKEN_RE.finditer(text):
            raw = m.group(0)
            low = raw.lower().strip("._/\\-")
            if include_whole and len(low) >= 3 and low not in STOP_WORDS:
                exact_c[low] += 1
                stem_c[CodeloreRouter._stem_token(low)] += 1
                length += 1
            pieces = CodeloreRouter._split_identifier(raw)
            for p in pieces:
                if len(p) < 3 or p in STOP_WORDS or p.isdigit():
                    continue
                if include_whole and p == low:
                    continue
                exact_c[p] += 1
                stem_c[CodeloreRouter._stem_token(p)] += 1
                length += 1
        return exact_c, stem_c, length

    def _idf(self, stem: str) -> float:
        cached = self._idf_cache.get(stem)
        if cached is not None:
            return cached
        df = self._df.get(stem, 0)
        val = math.log(1.0 + (self.num_docs - df + 0.5) / (df + 0.5))
        self._idf_cache[stem] = val
        return val

    def candidate_paths(self, query_tokens: list[str]) -> set[str]:
        """Return only files sharing at least one query stem via inverted postings."""
        cands: set[str] = set()
        for tok in query_tokens:
            st = CodeloreRouter._stem_token(tok)
            hits = self._postings.get(st)
            if hits:
                cands.update(hits)
        return cands

    def prepare_query(self, query_tokens: list[str]) -> tuple[list[tuple[str, str, float]], set[str]]:
        """Pre-stem and pre-compute IDF once per query (eliminates O(N*Q) stemming)."""
        terms: list[tuple[str, str, float]] = []
        unique_stems: set[str] = set()
        for tok in query_tokens:
            stem = CodeloreRouter._stem_token(tok)
            unique_stems.add(stem)
            terms.append((tok, stem, self._idf(stem)))
        return terms, unique_stems

    def score(
        self,
        relpath: str,
        query_tokens: list[str],
        query_bigrams: tuple[tuple[str, str], ...] = (),
        *,
        prepared_terms: list[tuple[str, str, float]] | None = None,
        unique_q_stems: set[str] | None = None,
    ) -> tuple[float, list[str]]:
        """Compute BM25F + exact bonus + symbol co-occurrence + bigram proximity + coord."""
        if not query_tokens and not prepared_terms:
            return 0.0, []
        doc = self._docs.get(relpath)
        if doc is None:
            return 0.0, []
        exact_syms = self._exact_symbols[relpath]
        exact_files = self._exact_files[relpath]

        if prepared_terms is None or unique_q_stems is None:
            prepared_terms, unique_q_stems = self.prepare_query(query_tokens)

        total = 0.0
        matches: list[str] = []
        seen_matches: set[str] = set()
        matched_stems: set[str] = set()
        avg_len = self._avg_len

        for tok, stem, idf in prepared_terms:
            pseudo_tf = 0.0

            for fname, weight, b in _BM25F_FIELDS:
                exact_c, stem_c, flen = doc[fname]
                if flen == 0:
                    continue
                tf_exact = exact_c.get(tok, 0)
                if tf_exact > 0:
                    eff_tf = float(tf_exact)
                else:
                    tf_stem = stem_c.get(stem, 0)
                    if tf_stem <= 0:
                        continue
                    eff_tf = 0.72 * float(tf_stem)

                norm = 1.0 - b + b * (flen / avg_len[fname])
                pseudo_tf += weight * (eff_tf / norm)
                tag = f"{fname}:{tok}"
                if tag not in seen_matches:
                    seen_matches.add(tag)
                    matches.append(tag)

            if pseudo_tf > 0.0:
                matched_stems.add(stem)
                total += idf * (pseudo_tf * (BM25_K1 + 1.0)) / (pseudo_tf + BM25_K1)

            # Exact-identifier / exact-filename bonus
            if tok in exact_files:
                matched_stems.add(stem)
                total += 2.6 * idf
                tag = f"exact_file:{tok}"
                if tag not in seen_matches:
                    seen_matches.add(tag)
                    matches.append(tag)
            elif tok in exact_syms:
                matched_stems.add(stem)
                total += 2.4 * idf
                tag = f"exact_sym:{tok}"
                if tag not in seen_matches:
                    seen_matches.add(tag)
                    matches.append(tag)

        if total <= 0.0:
            return 0.0, []

        # Single-symbol co-occurrence coverage bonus (Zoekt/Blackbird principle):
        # a single defined symbol matching 2+ distinct query stems is far higher
        # precision than scattered hits across unrelated generic names.
        sym_sets = self._symbol_parts.get(relpath)
        if sym_sets:
            best_cooc = 0.0
            for s_parts in sym_sets:
                overlap = s_parts & unique_q_stems
                if len(overlap) >= 2:
                    coverage = len(overlap) / len(s_parts)
                    multi_scale = 1.0 + 0.35 * (len(overlap) - 1)
                    cooc = 3.2 * coverage * multi_scale * sum(self._idf(st) for st in overlap)
                    if cooc > best_cooc:
                        best_cooc = cooc
            if best_cooc > 0.0:
                total += best_cooc
                matches.append("sym_cooc")

        # Adjacent bigram phrase proximity bonus
        if query_bigrams:
            doc_bg = self._doc_bigrams.get(relpath)
            if doc_bg:
                phrase_bonus = 0.0
                for bg in query_bigrams:
                    if bg in doc_bg:
                        phrase_bonus += 1.6 * 0.5 * (self._idf(bg[0]) + self._idf(bg[1]))
                if phrase_bonus > 0.0:
                    total += phrase_bonus
                    matches.append("phrase")

        # IDF-weighted query-coverage coordination factor (Lucene coord):
        # rewards files covering a larger share of distinct query concepts.
        total_q_idf = sum(self._idf(st) for st in unique_q_stems)
        if total_q_idf > 0.0 and len(unique_q_stems) >= 2:
            matched_idf = sum(self._idf(st) for st in matched_stems)
            coord = 0.65 + 0.35 * (matched_idf / total_q_idf)
            total *= coord

        return total, matches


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
        enable_embeddings: bool = True,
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
        self._embed_checked = not enable_embeddings
        self._bm25_cache_key: tuple[int, int] | None = None
        self._bm25_index: _BM25FIndex | None = None
        self._graph_cache_key: tuple[int, int] | None = None
        self._graph_cache: dict[str, set[str]] | None = None
        self.history: list[tuple[str, str]] = []  # (user_query, answer)
        if enable_embeddings:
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
    def _stem_token(tok: str) -> str:
        """Lightweight, zero-dep suffix normalizer for code-search English words.

        Maps inflected query words ("embeddings", "retries", "dispatches",
        "sealed", "writing", "compaction") to a shared root so lexical search
        matches canonical symbol names without hurting exact-match precedence.
        """
        t = tok.lower()
        if len(t) <= 3:
            return t
        if len(t) > 4 and t.endswith(("ies", "ied")):
            t = t[:-3] + "y"
        else:
            for suffix in ("ation", "ition", "ments", "ment", "ness", "ings", "ing", "ers", "ed", "es"):
                if t.endswith(suffix) and len(t) - len(suffix) >= 3:
                    t = t[: -len(suffix)]
                    if len(t) >= 4 and t[-1] == t[-2] and t[-1] not in ("s", "l"):
                        t = t[:-1]
                    break
            else:
                if t.endswith("s") and not t.endswith("ss") and len(t) > 3:
                    t = t[:-1]
        # Silent trailing 'e' normalization ("write"/"writing" -> "writ", "cache"/"caching" -> "cach")
        if len(t) >= 4 and t.endswith("e") and t[-2] not in "aeiouy":
            t = t[:-1]
        return t

    @staticmethod
    def _split_identifier(raw: str) -> list[str]:
        """Split camelCase, PascalCase, snake_case, kebab-case, and paths into sub-tokens."""
        pieces: list[str] = []
        for seg in re.split(r"[/\\._:\-\s]+", raw):
            if not seg:
                continue
            parts = _CAMEL_SPLIT_RE.findall(seg)
            if parts:
                pieces.extend(p.lower() for p in parts if p)
            else:
                pieces.append(seg.lower())
        return pieces

    @staticmethod
    def _extract_code_units(
        text: str,
        skeleton: dict[str, Any] | None = None,
    ) -> list[tuple[int, int, str]]:
        """Extract AST/block-bounded structural units: (start_line, end_line, body).

        Uses Python's ``ast`` module (or skeleton spans for brace languages) so
        chunks never bisect a function or class definition mid-body.
        """
        lines = text.splitlines()
        if not lines:
            return []

        spans: list[tuple[int, int]] = []
        lang = str(skeleton.get("language") or "") if isinstance(skeleton, dict) else ""

        # 1. Use explicit skeleton spans when available (works for Python + brace langs)
        if isinstance(skeleton, dict) and not skeleton.get("parse_error"):
            for cls in skeleton.get("classes") or []:
                s = int(cls.get("lineno") or cls.get("line") or 0)
                e = int(cls.get("end_lineno") or s)
                if s >= 1 and e >= s:
                    # Include up to 2 decorator lines immediately preceding a Python class
                    while s > 1 and lines[s - 2].lstrip().startswith("@"):
                        s -= 1
                    spans.append((s, min(e, len(lines))))
            for fn in skeleton.get("functions") or []:
                s = int(fn.get("lineno") or fn.get("line") or 0)
                e = int(fn.get("end_lineno") or s)
                if s >= 1 and e >= s:
                    while s > 1 and lines[s - 2].lstrip().startswith("@"):
                        s -= 1
                    spans.append((s, min(e, len(lines))))

        # 2. Direct Python AST parse fallback when no skeleton was passed
        if not spans and (not lang or lang == "python"):
            try:
                tree = ast.parse(text)
                for node in tree.body:
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        s = int(node.lineno)
                        if node.decorator_list:
                            s = min(s, *(int(d.lineno) for d in node.decorator_list))
                        e = int(node.end_lineno or node.lineno)
                        spans.append((s, min(e, len(lines))))
            except (SyntaxError, ValueError):
                pass

        # 3. Direct brace-block scan fallback for TS/JS/Go/Rust/Java/C++ without skeleton
        if not spans and lang != "python":
            from .ast_engine import _BRACE_LANG_FUNC_RE, _BRACE_LANG_KEYWORDS, _find_brace_end_line

            for m in _BRACE_LANG_FUNC_RE.finditer(text):
                name = m.group(1)
                if name in _BRACE_LANG_KEYWORDS:
                    continue
                s = text.count("\n", 0, m.start(0)) + 1
                e = _find_brace_end_line(text, m.end(2), s)
                if e > s:
                    spans.append((s, min(e, len(lines))))

        if not spans:
            return []

        # Remove spans fully contained inside another span (e.g. methods inside a class)
        # unless the outer span is very large (> 90 lines), in which case keep methods instead.
        spans.sort(key=lambda pair: (pair[0], -(pair[1] - pair[0])))
        filtered: list[tuple[int, int]] = []
        for s, e in spans:
            if any(os_ <= s and e <= oe and (oe - os_) <= 90 for os_, oe in filtered):
                continue
            filtered.append((s, e))

        # Prepend compact module header/imports before first definition
        first_def = min(s for s, _ in filtered)
        units: list[tuple[int, int, str]] = []
        if first_def > 1:
            hdr_end = min(first_def - 1, 25)
            hdr_body = "\n".join(lines[:hdr_end]).strip()
            if hdr_body:
                units.append((1, hdr_end, "\n".join(lines[:hdr_end])))

        for s, e in sorted(filtered):
            body = "\n".join(lines[s - 1 : e])
            if body.strip():
                units.append((s, e, body))
        return units

    @staticmethod
    def _relevant_chunks(
        text: str,
        tokens: list[str],
        budget_chars: int,
        chunk_lines: int = 40,
        skeleton: dict[str, Any] | None = None,
    ) -> str:
        """Pick query-relevant AST-boundary chunks of a file instead of fixed slices.

        Uses cAST-style structural units (complete functions/classes + compact
        module header) when available so chunks stay syntactically intact and
        never bisect the target function. Falls back to fixed ``chunk_lines``
        windows when a file has no parseable block structure or a matching
        block exceeds ``budget_chars``.
        """
        lines = text.splitlines()
        if not lines:
            return ""

        norm_tokens = [t.lower() for t in tokens if t]

        def _score_body(body: str) -> float:
            if not norm_tokens:
                return 0.0
            lowered = body.lower()
            first_line = lowered.splitlines()[0] if lowered else ""
            body_pieces = CodeloreRouter._split_identifier(body)
            piece_counts = Counter(body_pieces)
            stem_counts = Counter(CodeloreRouter._stem_token(p) for p in body_pieces)

            score = 0.0
            for t in norm_tokens:
                # Exact substring hits (strongest signal, capped so repetition doesn't dominate)
                exact_hits = min(lowered.count(t), 5)
                if exact_hits:
                    score += exact_hits * 2.5
                    if t in first_line:
                        score += 4.0  # definition header bonus
                else:
                    # Sub-token / stem hit
                    st = CodeloreRouter._stem_token(t)
                    sub_hits = min(piece_counts.get(t, 0) + stem_counts.get(st, 0), 4)
                    if sub_hits:
                        score += sub_hits * 1.2
                        if st in first_line:
                            score += 2.0
            # Mild length normalization so focused functions beat giant blocks on ties
            return score / (1.0 + 0.0002 * len(body))

        units = CodeloreRouter._extract_code_units(text, skeleton=skeleton)
        # Filter to units that actually fit budget; split oversized ones into windows
        candidates: list[tuple[float, int, str]] = []
        if units:
            for s, e, body in units:
                if len(body) <= budget_chars:
                    candidates.append((_score_body(body), s, body))
                else:
                    # Oversized class/function: keep sliding windows within it
                    sub_lines = lines[s - 1 : e]
                    for i in range(0, len(sub_lines), chunk_lines):
                        w_body = "\n".join(sub_lines[i : i + chunk_lines])
                        candidates.append((_score_body(w_body), s + i, w_body))
        else:
            for i in range(0, len(lines), chunk_lines):
                body = "\n".join(lines[i : i + chunk_lines])
                candidates.append((_score_body(body), i + 1, body))

        picked: list[tuple[float, int, str]] = []
        picked_starts: set[int] = set()
        total = 0
        for score, start, body in sorted(candidates, key=lambda item: (-item[0], item[1])):
            if score <= 0:
                continue
            overhead = len(f"# ~line {start}\n") + 2
            if total + len(body) + overhead > budget_chars:
                continue
            picked.append((score, start, body))
            picked_starts.add(start)
            total += len(body) + overhead

        # If we picked late structural units and have room, also include the
        # compact module header (imports/doc) so symbols & types stay grounded.
        if units and picked and 1 not in picked_starts and units[0][0] == 1:
            hdr_body = units[0][2]
            overhead = len("# ~line 1\n") + 2
            if len(hdr_body) <= min(600, budget_chars // 4) and total + len(hdr_body) + overhead <= budget_chars:
                picked.append((0.0, 1, hdr_body))
                total += len(hdr_body) + overhead

        if not picked and candidates:
            # No query hits: return the head units that fit within budget
            for score, start, body in candidates:
                overhead = len(f"# ~line {start}\n") + 2
                if total + len(body) + overhead > budget_chars and picked:
                    break
                picked.append((score, start, body[:budget_chars]))
                total += len(body) + overhead

        picked.sort(key=lambda item: item[1])
        out: list[str] = []
        for _score, start, body in picked:
            out.append(f"# ~line {start}\n{body}")
        return "\n\n".join(out)

    @staticmethod
    def _query_tokens(query: str, project_name: str | None = None) -> list[str]:
        """Tokenize the query, dropping stop/filler words and splitting identifiers.

        Emits both exact compound tokens (e.g. ``CacheInvalidationPolicy``,
        ``verify_webhook_signature``, ``typing.py``) and their camelCase /
        snake_case / hyphenated / dotted sub-tokens so natural-language queries
        hit compound symbols and vice versa.
        """
        skip = STOP_WORDS | QUESTION_FILLER
        if project_name:
            skip = skip | {project_name.lower()}
        seen: set[str] = set()
        out: list[str] = []

        def add(tok: str) -> None:
            lowered = tok.lower().strip("._/\\-")
            if len(lowered) < 3 or lowered in skip or lowered.isdigit():
                return
            if lowered not in seen:
                seen.add(lowered)
                out.append(lowered)

        for m in QUERY_TOKEN_RE.finditer(query):
            raw = m.group(0)
            add(raw)
            for piece in CodeloreRouter._split_identifier(raw):
                add(piece)
        return out

    # ------------------------------------------------------------------
    # Import graph (personalized PageRank)
    # ------------------------------------------------------------------
    # Files are nodes; an edge A -> B exists when A imports B (Python,
    # JS/TS, Go, Rust, Java/Kotlin, C/C++). PageRank with a per-query
    # personalization vector (seeded from BM25F/embedding base score) elevates
    # files structurally central to whatever the query touches.

    def _build_import_graph(self, skeletons: dict[str, dict[str, Any]]) -> dict[str, set[str]]:
        """Map each file to the set of *workspace* files it imports.

        Supports:
          * Python absolute imports (``pkg.mod`` -> ``pkg/mod.py`` or ``pkg/mod/__init__.py``)
          * Python relative imports (``from . import mod``, ``from ..pkg import x``)
          * JS/TS relative imports (``./rateLimiter``, ``../utils/currencyFormat``)
          * Go package imports (``"scheduler/cron"`` -> ``scheduler/cron/*.go``)
          * Rust ``use crate::...`` / ``super::...`` / ``self::...`` / ``mod foo;``
          * Java/Kotlin dotted imports and C/C++ quoted ``#include "..."``
        """
        if not skeletons:
            return {}
        paths = set(skeletons)

        # Index: dotted module path -> file (for Python & Java/Kotlin)
        module_index: dict[str, str] = {}
        # Index: stem path without extension -> file (for JS/TS/Rust/C/C++)
        stem_index: dict[str, str] = {}
        # Index: directory posix path -> list of files in that directory (for Go packages)
        dir_index: dict[str, list[str]] = {}
        # Index: basename -> list of files (for C/C++ headers)
        base_index: dict[str, list[str]] = {}

        for p in sorted(paths):
            dir_part = p.rsplit("/", 1)[0] if "/" in p else ""
            dir_index.setdefault(dir_part, []).append(p)
            base_index.setdefault(p.rsplit("/", 1)[-1], []).append(p)

            stem, ext = os.path.splitext(p)
            stem_index.setdefault(stem, p)
            if stem.endswith("/index"):
                stem_index.setdefault(stem[:-6], p)
            if stem.endswith("/mod"):
                stem_index.setdefault(stem[:-4], p)

            if ext in (".py", ".pyi"):
                dotted = stem.replace("/", ".")
                module_index[dotted] = p
                if stem.endswith("/__init__"):
                    pkg_dotted = stem[:-9].replace("/", ".")
                    if pkg_dotted:
                        module_index.setdefault(pkg_dotted, p)
                parts = dotted.split(".")
                for i in range(1, len(parts)):
                    suffix = ".".join(parts[i:])
                    module_index.setdefault(suffix, p)
            elif ext in (".java", ".kt", ".kts"):
                dotted = stem.replace("/", ".")
                module_index.setdefault(dotted, p)
                parts = dotted.split(".")
                for i in range(1, len(parts)):
                    module_index.setdefault(".".join(parts[i:]), p)

        def _norm_posix(base_dir: str, rel_target: str) -> str:
            parts = [seg for seg in (f"{base_dir}/{rel_target}" if base_dir else rel_target).split("/") if seg and seg != "."]
            stack: list[str] = []
            for seg in parts:
                if seg == "..":
                    if stack:
                        stack.pop()
                else:
                    stack.append(seg)
            return "/".join(stack)

        def _resolve_python(importer: str, imp: dict[str, Any]) -> str | None:
            module = str(imp.get("module") or "")
            name = str(imp.get("name") or "")
            level = int(imp.get("level") or 0)
            if level == 0 and module.startswith("."):
                # Backwards compatibility with v2 caches lacking explicit level
                level = len(module) - len(module.lstrip("."))
                module = module.lstrip(".")
            elif level > 0 and module == "." * level:
                module = ""

            if level > 0:
                pkg_parts = importer.rsplit("/", 1)[0].split("/") if "/" in importer else []
                up = level - 1
                if up > len(pkg_parts):
                    return None
                anchor_parts = pkg_parts[: len(pkg_parts) - up] if up > 0 else pkg_parts
                anchor = ".".join(anchor_parts)
                candidates: list[str] = []
                if module and name and name != "*":
                    candidates.append(f"{anchor}.{module}.{name}" if anchor else f"{module}.{name}")
                if module:
                    candidates.append(f"{anchor}.{module}" if anchor else module)
                if name and name != "*":
                    candidates.append(f"{anchor}.{name}" if anchor else name)
                for cand in candidates:
                    hit = module_index.get(cand)
                    if hit is not None:
                        return hit
                return None

            if not module:
                return None
            # Prefer full "module.name" when importing a submodule (`from pkg import submod`)
            if name and name != "*":
                sub_hit = module_index.get(f"{module}.{name}")
                if sub_hit is not None:
                    return sub_hit
            direct = module_index.get(module)
            if direct is not None:
                return direct
            # Relative fallback for unqualified sibling imports
            prefix = importer.rsplit("/", 1)[0].replace("/", ".") if "/" in importer else ""
            while prefix:
                rel_hit = module_index.get(f"{prefix}.{module}")
                if rel_hit is not None:
                    return rel_hit
                prefix = prefix.rsplit(".", 1)[0] if "." in prefix else ""
            return None

        # Load nested monorepo polyglot configs (nearest-ancestor tsconfig/jsconfig + go.mod)
        ts_configs_by_dir: dict[str, tuple[str, list[tuple[str, list[str]]]]] = {}

        def _parse_ts_cfg(cfg_path: Path) -> tuple[str, list[tuple[str, list[str]]]] | None:
            try:
                raw_cfg = cfg_path.read_text(encoding="utf-8", errors="replace")
                no_blk = re.sub(r"/\*[\s\S]*?\*/", "", raw_cfg)
                no_ln = re.sub(r"(?m)^\s*//.*$", "", no_blk)
                no_trail = re.sub(r",\s*([}\]])", r"\1", no_ln)
                parsed_cfg = json.loads(no_trail)
                if not isinstance(parsed_cfg, dict):
                    return None
                co = parsed_cfg.get("compilerOptions")
                if not isinstance(co, dict):
                    return None
                base_u = str(co.get("baseUrl") or "").strip().strip("./")
                aliases: list[tuple[str, list[str]]] = []
                raw_paths = co.get("paths")
                if isinstance(raw_paths, dict):
                    for pat, targets in raw_paths.items():
                        if isinstance(targets, list):
                            aliases.append(
                                (str(pat), [str(t).strip().lstrip("./") for t in targets if t])
                            )
                return base_u, aliases
            except (OSError, json.JSONDecodeError):
                return None

        ts_cfg_candidates: list[tuple[str, Path]] = []
        for p in sorted(paths):
            base_name = p.rsplit("/", 1)[-1]
            if base_name in ("tsconfig.json", "jsconfig.json"):
                cfg_dir = p.rsplit("/", 1)[0] if "/" in p else ""
                ts_cfg_candidates.append((cfg_dir, self.ast.workspace / p))
        for root_cfg in ("tsconfig.json", "jsconfig.json"):
            rc = self.ast.workspace / root_cfg
            if rc.is_file():
                ts_cfg_candidates.append(("", rc))
        for cfg_dir, cfg_path in ts_cfg_candidates:
            if cfg_dir in ts_configs_by_dir:
                continue
            parsed_ts = _parse_ts_cfg(cfg_path)
            if parsed_ts is not None:
                ts_configs_by_dir[cfg_dir] = parsed_ts

        # Discover root & nested go.mod files along ancestor directories of indexed .go files
        go_mods_by_dir: dict[str, str] = {}
        go_check_dirs: set[str] = {""}
        for p in paths:
            if p.endswith(".go"):
                cur_d = p.rsplit("/", 1)[0] if "/" in p else ""
                while cur_d:
                    go_check_dirs.add(cur_d)
                    cur_d = cur_d.rsplit("/", 1)[0] if "/" in cur_d else ""
        for gdir in sorted(go_check_dirs):
            gm = (self.ast.workspace / gdir / "go.mod") if gdir else (self.ast.workspace / "go.mod")
            if not gm.is_file():
                continue
            try:
                for raw_ln in gm.read_text(encoding="utf-8", errors="replace").splitlines():
                    stripped = raw_ln.strip()
                    if stripped.startswith("module "):
                        go_mods_by_dir[gdir] = stripped.split(None, 1)[1].strip().strip('"')
                        break
            except OSError:
                continue

        def _ancestor_dirs(d: str) -> list[str]:
            out_dirs: list[str] = []
            cur = d
            while cur:
                out_dirs.append(cur)
                cur = cur.rsplit("/", 1)[0] if "/" in cur else ""
            out_dirs.append("")
            return out_dirs

        def _match_ts_target(stem_or_path: str) -> str | None:
            clean = stem_or_path.strip("/")
            if not clean:
                return None
            if clean in paths:
                return clean
            no_ext = (
                os.path.splitext(clean)[0]
                if clean.endswith((".js", ".ts", ".jsx", ".tsx", ".mjs", ".cjs"))
                else clean
            )
            hit = stem_index.get(no_ext)
            if hit is not None:
                return hit
            # Barrel index file fallback (e.g. ./auth -> auth/index.ts)
            return stem_index.get(f"{no_ext}/index")

        def _resolve_polyglot(importer: str, lang: str, imp: dict[str, Any]) -> list[str]:
            module = str(imp.get("module") or "").strip()
            if not module:
                return []
            imp_dir = importer.rsplit("/", 1)[0] if "/" in importer else ""

            if lang in ("javascript", "typescript"):
                if module.startswith("."):
                    norm = _norm_posix(imp_dir, module)
                    hit = _match_ts_target(norm)
                    return [hit] if hit else []
                # 1. Nearest-ancestor tsconfig.json / jsconfig.json compilerOptions.paths & baseUrl
                for anc_dir in _ancestor_dirs(imp_dir):
                    cfg_entry = ts_configs_by_dir.get(anc_dir)
                    if cfg_entry is None:
                        continue
                    ts_base_url, ts_path_aliases = cfg_entry
                    anchor_root = _norm_posix(anc_dir, ts_base_url) if ts_base_url else anc_dir
                    for pat, targets in ts_path_aliases:
                        if "*" in pat:
                            pre, suf = pat.split("*", 1)
                            if module.startswith(pre) and module.endswith(suf):
                                mid = module[len(pre) : len(module) - len(suf) if suf else len(module)]
                                for t in targets:
                                    mapped = _norm_posix(anchor_root, t.replace("*", mid))
                                    hit = _match_ts_target(mapped)
                                    if hit:
                                        return [hit]
                        elif module == pat:
                            for t in targets:
                                mapped = _norm_posix(anchor_root, t)
                                hit = _match_ts_target(mapped)
                                if hit:
                                    return [hit]
                    if ts_base_url:
                        hit = _match_ts_target(_norm_posix(anchor_root, module))
                        if hit:
                            return [hit]
                # 2. Fallback workspace alias / bare subpath + barrel index
                cleaned = module.lstrip("@~/")
                hit = _match_ts_target(cleaned)
                if hit:
                    return [hit]
                for cand_stem, cand_path in stem_index.items():
                    if cand_stem == cleaned or cand_stem.endswith("/" + cleaned) or cand_stem.endswith("/" + cleaned + "/index"):
                        return [cand_path]
                return []

            if lang == "go":
                # Strip nearest-ancestor go.mod module prefix (supports multi-module monorepos)
                rel_mod = module
                for anc_dir in _ancestor_dirs(imp_dir):
                    gm_prefix = go_mods_by_dir.get(anc_dir)
                    if gm_prefix and module.startswith(gm_prefix + "/"):
                        sub = module[len(gm_prefix) + 1 :]
                        rel_mod = f"{anc_dir}/{sub}" if anc_dir else sub
                        break
                hits: list[str] = []
                for dpath, dfiles in dir_index.items():
                    if dpath and (
                        dpath == rel_mod
                        or rel_mod.endswith("/" + dpath)
                        or dpath.endswith("/" + rel_mod)
                    ):
                        hits.extend(f for f in dfiles if f.endswith(".go"))
                return hits

            if lang == "rust":
                # crate::foo::bar -> foo/bar.rs, foo/bar/mod.rs, foo.rs, or foo/mod.rs
                parts = [seg for seg in module.split("::") if seg]
                if not parts:
                    return []
                src_root = ""
                if "/src/" in importer:
                    src_root = importer.split("/src/", 1)[0] + "/src"
                elif importer.startswith("src/"):
                    src_root = "src"
                if parts[0] == "crate":
                    rel_parts = parts[1:]
                    anchor = src_root
                elif parts[0] == "self":
                    rel_parts = parts[1:]
                    anchor = imp_dir
                elif parts[0] == "super":
                    rel_parts = parts[1:]
                    anchor = imp_dir.rsplit("/", 1)[0] if "/" in imp_dir else ""
                else:
                    return []
                for end in range(len(rel_parts), 0, -1):
                    sub = "/".join(rel_parts[:end])
                    anchors = [anchor] if anchor else ["", imp_dir]
                    for anc in anchors:
                        cand = f"{anc}/{sub}" if anc else sub
                        hit = stem_index.get(cand) or stem_index.get(f"{cand}/mod")
                        if hit is not None:
                            return [hit]
                return []

            if lang in ("java", "kotlin"):
                hit = module_index.get(module)
                return [hit] if hit else []

            if lang in ("c", "cpp"):
                norm = _norm_posix(imp_dir, module)
                if norm in paths:
                    return [norm]
                base = module.rsplit("/", 1)[-1]
                cands = base_index.get(base, [])
                return cands[:1] if len(cands) == 1 else []

            return []

        graph: dict[str, set[str]] = {p: set() for p in paths}
        for p, skel in skeletons.items():
            lang = str(skel.get("language") or "python")
            for imp in skel.get("imports", []):
                if lang == "python":
                    target = _resolve_python(p, imp)
                    if target is not None and target != p:
                        graph[p].add(target)
                else:
                    for target in _resolve_polyglot(p, lang, imp):
                        if target and target != p:
                            graph[p].add(target)
        return graph

    @staticmethod
    def _pagerank(
        graph: dict[str, set[str]],
        personalization: dict[str, float],
        damping: float = GRAPH_DAMPING,
        iterations: int = GRAPH_ITERATIONS,
    ) -> dict[str, float]:
        """Personalized PageRank in pure Python (array-indexed power iteration).

        ``personalization`` need not be normalized; it is L1-normalized here.
        When it is all-zero the teleport distribution is uniform, i.e. plain
        PageRank. Dangling nodes distribute mass via the personalization vector.
        """
        nodes = list(graph)
        n = len(nodes)
        if n == 0:
            return {}
        idx_of = {k: i for i, k in enumerate(nodes)}
        out_edges: list[tuple[int, ...]] = [
            tuple(idx_of[d] for d in graph[k] if d in idx_of) for k in nodes
        ]
        active_edges: list[tuple[int, float, tuple[int, ...]]] = [
            (i, damping / len(outs), outs) for i, outs in enumerate(out_edges) if outs
        ]
        dangling_idx = [i for i, outs in enumerate(out_edges) if not outs]

        raw_p = [max(0.0, personalization.get(k, 0.0)) for k in nodes]
        total_p = sum(raw_p)
        if total_p > 0.0:
            inv_p = 1.0 / total_p
            teleport = [v * inv_p for v in raw_p]
        else:
            teleport = [1.0 / n] * n

        ranks = [1.0 / n] * n
        one_minus_d = 1.0 - damping
        sub = operator.sub
        for _ in range(iterations):
            dangling_mass = damping * sum(ranks[i] for i in dangling_idx) if dangling_idx else 0.0
            base_scale = one_minus_d + dangling_mass
            new = [base_scale * t for t in teleport]
            for src, coeff, outs in active_edges:
                r_src = ranks[src]
                if r_src:
                    share = coeff * r_src
                    for dst in outs:
                        new[dst] += share
            delta = sum(map(abs, map(sub, new, ranks)))
            ranks = new
            if delta < 1e-4:
                break
        return {nodes[i]: ranks[i] for i in range(n)}

    def _graph_scores(
        self,
        skeletons: dict[str, dict[str, Any]],
        base_scores: dict[str, float],
    ) -> dict[str, float]:
        """PageRank ranks normalized to [0, 1]; personalization from base scores.

        Combines workspace import edges with unambiguous cross-file symbol
        call/inheritance edges from :class:`SymbolIndex`. Generic "hub" sinks
        (``typing.py`` — imported by everyone, importing no one) are capped at
        half the next-best score so utility sinks cannot hijack ranking.
        """
        cache_key = (id(skeletons), len(skeletons))
        if self._graph_cache_key == cache_key and self._graph_cache is not None:
            graph = self._graph_cache
        else:
            graph = self._build_import_graph(skeletons)
            ref_graph = SymbolIndex.from_skeletons(skeletons).reference_graph()
            for src, dsts in ref_graph.items():
                if src in graph:
                    graph[src].update(d for d in dsts if d in graph and d != src)
            self._graph_cache_key = cache_key
            self._graph_cache = graph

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

    def _get_bm25_index(self, skeletons: dict[str, dict[str, Any]]) -> _BM25FIndex:
        cache_key = (id(skeletons), len(skeletons))
        if self._bm25_cache_key == cache_key and self._bm25_index is not None:
            return self._bm25_index
        idx = _BM25FIndex(skeletons)
        self._bm25_cache_key = cache_key
        self._bm25_index = idx
        return idx

    def rank(self, query: str) -> list[RankedFile]:
        """Rank every cached file using BM25F + RRF Embeddings + Personalized PageRank."""
        project_name = self.ast.workspace.name.lower() or None
        tokens = self._query_tokens(query, project_name=project_name)
        skeletons = self.ast.all_skeletons()
        if not skeletons:
            return []

        embed_scores: dict[str, float] | None = None
        if self.embedder and self.embedder.enabled:
            embed_scores = self.embedder.rank(query)

        bm25_index = self._get_bm25_index(skeletons)
        wants_tests = bool(set(tokens) & _TEST_QUERY_TOKENS)

        # Extract ordered query stem bigrams for phrase proximity matching
        q_stem_seq = [
            self._stem_token(p)
            for p in self._split_identifier(query)
            if len(p) >= 3 and p not in STOP_WORDS and p not in QUESTION_FILLER and not p.isdigit()
        ]
        q_bigrams = tuple(
            (q_stem_seq[i], q_stem_seq[i + 1])
            for i in range(len(q_stem_seq) - 1)
            if q_stem_seq[i] != q_stem_seq[i + 1]
        )

        # Pre-stem & compute IDF once per query; on large repos (>1200 files) use
        # compiled-C SQLite FTS5 BM25 pre-filtering for sub-15ms candidate selection.
        prepared_terms, unique_q_stems = bm25_index.prepare_query(tokens)
        candidates = bm25_index.candidate_paths(tokens)
        if len(skeletons) > 1200 and len(candidates) > 320:
            fts_hits = self.ast.fts_candidates(tokens, limit=300)
            if fts_hits:
                fts_set = {p for p, _ in fts_hits if p in skeletons}
                if fts_set:
                    candidates = fts_set
        bm25_raw: dict[str, tuple[float, list[str]]] = {}
        for p in candidates:
            sc, m = bm25_index.score(
                p,
                tokens,
                query_bigrams=q_bigrams,
                prepared_terms=prepared_terms,
                unique_q_stems=unique_q_stems,
            )
            if sc > 0.0 and not wants_tests and _is_test_path(p):
                sc *= 0.55
            if sc > 0.0:
                bm25_raw[p] = (sc, m)

        max_lex = max((sc for sc, _ in bm25_raw.values()), default=0.0)

        # Build rank positions for Weighted Reciprocal Rank Fusion when embeddings are active
        lex_rank_pos: dict[str, int] = {}
        embed_rank_pos: dict[str, int] = {}
        if embed_scores is not None:
            for pos, (p, _) in enumerate(
                sorted(bm25_raw.items(), key=lambda kv: (-kv[1][0], kv[0])), 1
            ):
                lex_rank_pos[p] = pos
            for pos, (p, _) in enumerate(
                sorted(embed_scores.items(), key=lambda kv: (-kv[1], kv[0])), 1
            ):
                embed_rank_pos[p] = pos

        ranked: list[RankedFile] = []
        for p, skel in skeletons.items():
            lex_score, matches = bm25_raw.get(p, (0.0, []))
            raw_semantic = skel.get("semantic")
            semantic = raw_semantic if isinstance(raw_semantic, dict) else {}
            embed_sim = (embed_scores or {}).get(p)

            if embed_sim is not None and max_lex > 0:
                lex_norm = lex_score / max_lex
                # Reciprocal Rank Fusion blended with normalized signal strengths
                rrf_lex = 1.0 / (RRF_K + lex_rank_pos.get(p, len(skeletons))) if lex_score > 0 else 0.0
                rrf_emb = 1.0 / (RRF_K + embed_rank_pos.get(p, len(skeletons)))
                rrf_norm = (0.50 * rrf_lex + 0.50 * rrf_emb) * (RRF_K + 1.0)
                if lex_score == 0.0:
                    score = 0.25 * rrf_norm + 0.75 * embed_sim
                else:
                    score = 0.45 * lex_norm + 0.35 * embed_sim + 0.20 * rrf_norm
            elif embed_sim is not None:
                score = embed_sim
            elif max_lex > 0:
                # Normalize BM25F into [0, 1] so GRAPH_BLEND_WEIGHT = 0.20 stays calibrated
                score = lex_score / max_lex
            else:
                score = 0.0

            ranked.append(
                RankedFile(
                    path=p,
                    score=score,
                    matches=matches,
                    skeleton=skel,
                    semantic=semantic,
                    embed_score=embed_sim,
                )
            )

        # Third signal: personalized PageRank over import + symbol-reference graph.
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

    def _project_map(
        self,
        ranked_order: list[str] | None = None,
        budget_chars: int = PROJECT_MAP_BUDGET_CHARS,
    ) -> str:
        """Terse symbol outline prioritized by query relevance / PageRank (zero LLM cost).

        Built deterministically from the AST sidecar. Prioritizing by
        ``ranked_order`` ensures relevant or structurally central modules in
        the second half of the alphabet (``router.py``, ``sessions.py``,
        ``types.py``) are never silently clipped off in larger repos.
        """
        files_map = self.ast.all_skeletons()
        if not files_map:
            return ""
        ordered: list[str] = []
        seen_paths: set[str] = set()
        if ranked_order:
            for p in ranked_order:
                if p in files_map and p not in seen_paths:
                    ordered.append(p)
                    seen_paths.add(p)
        else:
            gscores = self._graph_scores(files_map, dict.fromkeys(files_map, 1.0))
            if gscores:
                for p in sorted(files_map, key=lambda k: (-gscores.get(k, 0.0), k)):
                    ordered.append(p)
                    seen_paths.add(p)
        for p in sorted(files_map):
            if p not in seen_paths:
                ordered.append(p)

        lines: list[str] = []
        total = 0
        shown = 0
        for rel in ordered:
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
            if total + len(line) > budget_chars:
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
        is true, AST-boundary source chunks are embedded in ``<raw_source>``.
        ``@path`` mentions force those files into the context slots.
        """
        ranked = self.top_relevant(query, max_files=max_files)
        forced = self._forced_ranked(self._mentioned_files(query), self.ast.all_skeletons())
        if forced:
            seen = {r.path for r in forced}
            ranked = forced + [r for r in ranked if r.path not in seen]
            ranked = ranked[:max_files]
        ast_parts = [self._ast_block(r) for r in ranked]
        sem_parts = [self._semantic_block(r) for r in ranked]
        map_block = self._project_map(ranked_order=[r.path for r in ranked])

        raw_block = ""
        injected: list[str] = []
        if self.needs_source(query) and ranked:
            edit = self.has_edit_intent(query)
            want = ranked[:1] if edit else ranked[:MAX_CONTEXT_FILES]
            per_file = RAW_SOURCE_BUDGET_CHARS if edit else EXPLAIN_SOURCE_CHARS
            q_tokens = self._query_tokens(query, project_name=self.ast.workspace.name.lower() or None)
            parts: list[str] = []
            for top in want:
                try:
                    src_path = self.ast.workspace / top.path
                    text = src_path.read_text(encoding="utf-8", errors="replace").lstrip("\ufeff")
                    if text:
                        if edit and len(text) <= per_file:
                            excerpt = text
                        else:
                            excerpt = self._relevant_chunks(
                                text, q_tokens, per_file, skeleton=top.skeleton
                            )
                        lang = str(top.skeleton.get("language") or "python")
                        fence = _LANG_FENCE.get(lang, "")
                        parts.append(
                            "<raw_source>\n"
                            f"# File: {top.path}\n```{fence}\n{excerpt}\n```\n"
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
