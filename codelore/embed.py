"""codelore Phase 5a: Lightweight embedding engine.

Ranks files by **cosine similarity** between the query and each cached
``<semantic_logic>`` summary. No vector DB — vectors are stored as plain
JSON arrays in `.codelore_cache/embeddings.json`, keyed by file hash.

Graceful degradation: if Ollama has no embedding-capable model (checked via
`/api/embed` → `/api/embeddings` fallback), `enabled` is False and callers
fall back to Phase-3 lexical ranking.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import math
from pathlib import Path
from typing import Any

from .ast_engine import ASTEngine, load_cache
from .config import CodeloreConfig
from .llm_client import ENV_EMBED_MODEL, PREFERRED_EMBED_MODELS

EMBEDDINGS_CACHE_FILENAME = "embeddings.json"
EMBEDDINGS_SCHEMA_VERSION = "codelore.embed.v1"

_QUERY_PROBES = PREFERRED_EMBED_MODELS  # ordered by speed/quality trade-off


def _norm(vec: list[float]) -> float:
    return math.sqrt(sum(v * v for v in vec))


def _cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    na, nb = _norm(a), _norm(b)
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


class EmbeddingEngine:
    """Caches file-summary embeddings and provides cosine ranking."""

    def __init__(
        self,
        workspace: str | Path,
        client: Any,  # OllamaClient / OpenAICompatibleClient / test double
        ast_engine: ASTEngine | None = None,
        config: CodeloreConfig | None = None,
    ):
        self.ast = ast_engine or ASTEngine(workspace)
        self.client = client
        self.config = config
        self.cache_path = self.ast.cache_dir / EMBEDDINGS_CACHE_FILENAME
        self.enabled = False
        self.embed_model: str | None = None
        self._detected = False
        self._mem_cache_key: tuple[int, int, str | None] | None = None
        self._mem_cache_data: dict[str, Any] | None = None

    # ------------------------------------------------------------------

    def detect(self) -> None:
        """Find a working embedding model. Sets ``self.embed_model``."""
        if self._detected:
            return
        self._detected = True

        available = self.client.list_models()
        if not available:
            return

        import os

        def resolve(query: str) -> str | None:
            """Match query against installed names, tolerating ':latest' suffixes."""
            if query in available:
                return query
            prefix_matches = [m for m in available if m.startswith(query + ":") or m.split(":")[0] == query]
            return prefix_matches[0] if prefix_matches else None

        env_model = os.environ.get(ENV_EMBED_MODEL) or (
            self.config.resolved_embed_model if self.config is not None else None
        )
        candidate_names: list[str] = []
        if env_model:
            candidate_names.append(env_model)
        candidate_names.extend(_QUERY_PROBES)

        for name in candidate_names:
            resolved = resolve(name)
            if resolved is None:
                continue
            if self.client.embed("health-probe", resolved) is not None:
                self.embed_model = resolved
                self.enabled = True
                return

    # ------------------------------------------------------------------

    def _load(self) -> dict[str, Any]:
        if not self.cache_path.is_file():
            self._mem_cache_key = None
            self._mem_cache_data = None
            return {"version": EMBEDDINGS_SCHEMA_VERSION, "model": self.embed_model, "files": {}}
        try:
            st = self.cache_path.stat()
            cache_key = (st.st_mtime_ns, st.st_size, self.embed_model)
            if self._mem_cache_key == cache_key and self._mem_cache_data is not None:
                return self._mem_cache_data
            with open(self.cache_path, encoding="utf-8") as fh:
                data = json.load(fh)
            if not isinstance(data, dict) or not isinstance(data.get("files"), dict):
                raise ValueError("bad cache shape")
            if data.get("model") != self.embed_model:
                # Embedding space changed — invalidate everything
                return {"version": EMBEDDINGS_SCHEMA_VERSION, "model": self.embed_model, "files": {}}
            self._mem_cache_key = cache_key
            self._mem_cache_data = data
            return data
        except (OSError, ValueError, json.JSONDecodeError):
            return {"version": EMBEDDINGS_SCHEMA_VERSION, "model": self.embed_model, "files": {}}

    def _all_summaries(self) -> dict[str, str]:
        """Map relpath -> summary from the AST cache."""
        out: dict[str, str] = {}
        cache = load_cache(self.ast.cache_file)
        for rel, skel in cache.get("files", {}).items():
            sem = skel.get("semantic")
            if isinstance(sem, dict) and isinstance(sem.get("summary"), str) and sem["summary"].strip():
                out[rel] = sem["summary"].strip()
        return out

    def ensure_embeddings(self, verbose: bool = True) -> dict[str, list[float]]:
        """Embed every file that has a semantic summary, hash-cached."""
        self.detect()
        model = self.embed_model
        if not self.enabled or model is None:
            return {}

        summaries = self._all_summaries()
        cache = self._load()
        raw_files = cache["files"]
        files: dict[str, dict[str, Any]] = raw_files if isinstance(raw_files, dict) else {}
        out: dict[str, list[float]] = {}
        changed = False

        for rel, summary in summaries.items():
            key = hashlib.sha256(summary.encode("utf-8")).hexdigest()
            entry = files.get(rel)
            if entry and entry.get("hash") == key:
                out[rel] = entry["vector"]
                continue

            vec = self.client.embed(summary, model)
            if vec is None:
                if verbose:
                    print(f"[embed] {rel}: endpoint returned None - skipping")
                continue
            files[rel] = {"hash": key, "vector": vec, "model": model}
            out[rel] = vec
            changed = True
            if verbose:
                print(f"[embed] {rel}: {len(vec)} dims")

        # DROP entries whose file disappeared
        stale = [k for k in files if k not in summaries]
        for k in stale:
            del files[k]
            changed = True

        if changed:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache["model"] = model
            self._atomic_write(cache)
            self._mem_cache_key = None
            self._mem_cache_data = None
        return out

    def _atomic_write(self, data: dict[str, Any]) -> None:
        """Atomically rewrite embeddings.json (import deferred so module loads fast)."""
        import os
        import tempfile

        text = json.dumps(data, ensure_ascii=False)
        fd, tmp = tempfile.mkstemp(dir=self.cache_path.parent, prefix=".CODELORE_emb_", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
            os.replace(tmp, self.cache_path)
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(tmp)
            raise

    def rank(self, query: str) -> dict[str, float] | None:
        """Map relpath -> cosine similarity to the query. None if disabled."""
        self.detect()
        if not self.enabled or self.embed_model is None:
            return None

        vecs = self._load().get("files", {})
        if not vecs:
            return None

        qvec = self.client.embed(query, self.embed_model)
        if qvec is None:
            return None
        return {rel: _cosine(qvec, entry["vector"]) for rel, entry in vecs.items()}
