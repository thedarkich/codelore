"""Phase 2b: Semantic Compressor with sidecar caching.

Sends the *raw source code* of each scanned file to a lightweight encoder
model (e.g. ``qwen3:0.6b``) over the Ollama REST API and stores the returned
dense summary in the same ``.codelore_cache/ast_cache.json`` document as a
sibling ``semantic`` block. This preserves the Hybrid-Routing split:

* AST sidecar  -> deterministic, exact symbols  (Phase 1)
* semantic     -> dense logic summary, no syntax noise (Phase 2)

Cache invalidation is driven by the file hash already computed in Phase 1,
so unchanged files cost zero tokens.
"""
from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .ast_engine import ASTEngine, load_cache, save_cache
from .config import CodeloreConfig
from .llm_client import OllamaClient, OllamaError, create_client

SEMANTIC_MODEL_ENV = "CODELORE_ENCODER_MODEL"
SEMANTIC_TIMEOUT_S = 300
ENCODER_MAX_SOURCE_CHARS = 32_000  # ~8-10k tokens; qwen3:0.6b handles this fine on modern GPUs
RETRY_BACKOFF_S = 1.5

SEMANTIC_PROMPT_TEMPLATE = """\
Summarize the following Python module in prose, at most 120 words. No code, no markdown, no bullet lists.

Public API defined here: {public_names}

Describe what this module DOES, naming 1-3 of the above functions/classes explicitly,
and explain what user-facing task someone uses them for. Be concrete, avoid jargon.

File: {filename}
<raw_code>
{source}
</raw_code>

Plain prose summary mentioning specific function/class names (<=120 words):"""

_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", flags=re.DOTALL | re.IGNORECASE)


def _strip_think_blocks(text: str) -> str:
    """Remove <think>...</think> blocks and excess whitespace from model output."""
    return _THINK_BLOCK_RE.sub("", text).strip()


@dataclass
class SemanticResult:
    """Per-file outcome of the compression pass."""

    path: str
    status: str  # "generated" | "cached" | "skipped" | "error"
    tokens_eval: int = 0
    duration_ms: float = 0.0
    summary_chars: int = 0
    model: str = ""
    error: str | None = None


@dataclass
class SemanticReport:
    """Aggregate outcome of a semantic pass."""

    workspace: str
    cache_path: str
    model: str
    generated: int = 0
    cached: int = 0
    skipped: int = 0
    errors: int = 0
    files: list[SemanticResult] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.files is None:
            self.files = []

    @property
    def total(self) -> int:
        return self.generated + self.cached + self.skipped + self.errors

    def as_text(self) -> str:
        lines = [
            f"Workspace : {self.workspace}",
            f"Cache     : {self.cache_path}",
            f"Encoder   : {self.model}",
            f"  generated: {self.generated}",
            f"  cached   : {self.cached}",
            f"  skipped  : {self.skipped}",
            f"  errors   : {self.errors}",
            f"  total    : {self.total}",
        ]
        return "\n".join(lines)


class SemanticEngine:
    """Compresses source code into dense semantic summaries via Encoder.

    Reads file list + AST skeletons from :class:`ASTEngine`'s cache, calls
    the encoder once per changed file, and stores the result alongside the
    skeleton.  Works incrementally: only files whose hash differs from the
    cached semantic hash are re-compressed.
    """

    def __init__(
        self,
        workspace: str | Path,
        client: Any | None = None,  # OllamaClient / OpenAICompatibleClient or a test double
        encoder_model: str | None = None,
        temperature: float = 0.0,
        timeout_s: int = SEMANTIC_TIMEOUT_S,
        config: CodeloreConfig | None = None,
    ):
        self.ast = ASTEngine(workspace)
        self.client = client or create_client(config) if config is not None else client or OllamaClient(timeout=timeout_s)
        self.model = (
            encoder_model
            or (config.encoder_model if config is not None else None)
            or os.environ.get(SEMANTIC_MODEL_ENV, "qwen3:0.6b")
        )
        self.temperature = temperature

    # ------------------------------------------------------------------

    def _build_prompt(self, filename: str, source: str, skeleton: dict | None = None) -> str:
        if len(source) > ENCODER_MAX_SOURCE_CHARS:
            source = source[:ENCODER_MAX_SOURCE_CHARS] + "\n... (truncated)"
        public_names = self._extract_public_names(skeleton or {})
        return SEMANTIC_PROMPT_TEMPLATE.format(
            filename=filename, source=source, public_names=public_names
        )

    @staticmethod
    def _extract_public_names(skeleton: dict, limit: int = 12) -> str:
        """List top-level public functions and classes from AST skeleton.

        These are injected into the prompt so the encoder can ground its
        summary in real symbols instead of hallucinating abstract verbs.
        """
        names: list[str] = []
        for fn in skeleton.get("functions", []):
            name = fn.get("name") or ""
            if name and not name.startswith("_"):
                names.append(name + "()")
        for cls in skeleton.get("classes", []):
            name = cls.get("name") or ""
            if name and not name.startswith("_"):
                names.append(name)
                # Include 2 most public-looking methods
                pub_methods = [
                    m.get("name") for m in cls.get("methods", [])
                    if m.get("name") and not m.get("name", "").startswith("_")
                ][:2]
                for m in pub_methods:
                    names.append(f"{name}.{m}()")
        return ", ".join(names[:limit]) if names else "(none detected)"

    def process(self, force: bool = False, verbose: bool = False) -> SemanticReport:
        """Run a semantic compression pass over the workspace.

        * If the encoder is unreachable, aborts cleanly (errors=0, skipped=n).
        * Files with a Phase-1 ``parse_error`` are skipped (no tokens spent).
        * Unchanged files (hash match with no ``force``) are cached.
        """
        cache = load_cache(self.ast.cache_file)
        files_map: dict[str, Any] = cache.get("files", {})
        report = SemanticReport(
            workspace=str(self.ast.workspace),
            cache_path=str(self.ast.cache_file),
            model=self.model,
        )

        # Health gate: don't waste a pass if Ollama is down
        if not self.client.healthy():
            for rel in sorted(files_map):
                report.skipped += 1
                report.files.append(
                    SemanticResult(path=rel, status="skipped", error="ollama unreachable")
                )
            return report

        for rel, skeleton in sorted(files_map.items()):
            file_hash = skeleton.get("hash", "")
            sem = skeleton.get("semantic")

            cached_sem_valid = (
                not force
                and isinstance(sem, dict)
                and sem.get("hash") == file_hash
                and sem.get("model") == self.model
            )
            if cached_sem_valid:
                report.cached += 1
                report.files.append(
                    SemanticResult(path=rel, status="cached", summary_chars=len(str(sem.get("summary", ""))))
                )
                continue

            if skeleton.get("parse_error"):
                report.skipped += 1
                report.files.append(
                    SemanticResult(path=rel, status="skipped", error="parse_error in AST")
                )
                continue

            abs_path = (self.ast.workspace / rel).resolve()
            try:
                source = abs_path.read_text(encoding="utf-8")
            except (OSError, UnicodeError):
                source = abs_path.read_text(encoding="utf-8", errors="replace")

            prompt = self._build_prompt(rel, source, skeleton)
            started = time.perf_counter()
            try:
                result = self.client.generate(
                    prompt=prompt,
                    model=self.model,
                    temperature=self.temperature,
                    num_predict=256,
                    timeout=SEMANTIC_TIMEOUT_S,
                    think=False,  # encoder needs prose, not chain-of-thought
                )
            except OllamaError as exc:
                report.errors += 1
                report.files.append(
                    SemanticResult(path=rel, status="error", error=str(exc))
                )
                if verbose:
                    print(f"  [error] {rel}: {exc}")
                continue

            duration_ms = (time.perf_counter() - started) * 1000.0
            summary = _strip_think_blocks(result.text)
            if not summary:
                report.skipped += 1
                report.files.append(
                    SemanticResult(path=rel, status="skipped",
                                   error="encoder returned empty summary after think-strip")
                )
                if verbose:
                    print(f"  [skip] {rel}: empty summary from encoder")
                continue
            skeleton["semantic"] = {
                "hash": file_hash,
                "model": result.model,
                "summary": summary,
                "chars": len(summary),
                "prompt_eval_count": result.prompt_eval_count,
                "eval_count": result.eval_count,
                "eval_duration_ms": result.eval_duration_ms,
                "generated_at": time.time(),
            }
            report.generated += 1
            report.files.append(
                SemanticResult(
                    path=rel,
                    status="generated",
                    tokens_eval=result.eval_count,
                    duration_ms=duration_ms,
                    summary_chars=len(summary),
                    model=result.model,
                )
            )
            if verbose:
                print(f"  [gen] {rel}: {len(summary)} chars, {result.eval_count} tok, "
                      f"{duration_ms:.0f} ms")

        save_cache(self.ast.cache_file, cache)
        return report

    # ------------------------------------------------------------------

    def get_semantic(self, relpath: str) -> dict | None:
        """Retrieve the cached semantic block for a file, if any."""
        skel = self.ast.get_skeleton(relpath)
        if skel is None:
            return None
        sem = skel.get("semantic")
        return sem if isinstance(sem, dict) else None

    def all_semantics(self) -> dict[str, dict]:
        """Map of relpath -> semantic block for every file that has one."""
        out: dict[str, dict] = {}
        for rel, skel in self.ast.all_skeletons().items():
            sem = skel.get("semantic")
            if isinstance(sem, dict):
                out[rel] = sem
        return out
