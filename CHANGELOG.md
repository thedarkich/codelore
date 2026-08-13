# Changelog

All notable changes to this project will be documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.1.0] - 2026-08-13

### Added

- **Bring your own models** — codelore no longer assumes Ollama. A new
  `codelore/config.py` layer resolves settings with the precedence
  *defaults < config file < environment < CLI flags*. `codelore.toml` /
  `codelore.json` (or `$CODELORE_CONFIG` / `--config PATH`) select the
  backend and one model per role:

  - `backend = "ollama"` (default, unchanged behavior) or `"openai"`.
  - `[server] base_url / api_key / offline` and
    `[model] encoder / decoder / embed` (+ optional `[model.extra]`
    passthrough options such as `num_ctx`).
  - The new `OpenAICompatibleClient` (`codelore/llm_client.py`) speaks
    `/chat/completions`, `/embeddings`, and `/models` with a one-shot
    `/v1` prefix fallback, so vLLM, llama.cpp server, LM Studio, DeepSeek,
    OpenAI, OpenRouter etc. all work with no code changes. Stream chunks
    are normalized to Ollama's shape, so the REPL is backend-agnostic.
  - `codelore/llm_client.py` gains `create_client(config)`; `SemanticEngine`,
    `EmbeddingEngine`, `CodeloreRouter`, `Repl`, and every CLI subcommand
    now accept/derive a `CodeloreConfig`. `status` / `chat` / `init` /
    `semantic` / `semantic-show` all honor the config file.
  - Air-gap guard extended: `offline` now also works from the config file,
    not just `CODELORE_OFFLINE=1`.
  - No new dependencies. TOML configs require Python 3.11+ (`tomllib`);
    JSON configs work on 3.10.
- New tests: `tests/test_config.py` (precedence, parsing, validation,
  secret redaction) and `tests/test_openai_client.py` (payload shape, SSE
  streaming, `/v1` fallback, auth header, error mapping) via a fake
  `requests.Session` — still no network and no new deps.

## [Unreleased]

### Added

- **Patch-apply mode** — edit-intent queries now solicit the decoder for
  marker-based SEARCH/REPLACE patch hunks (`<<<<<<< SEARCH` / `=======` /
  `>>>>>>> REPLACE`) instead of free-form prose. `codelore/patch.py` parses
  them, resolves each hunk against the workspace file via exact then
  whitespace-normalized then fuzzy (`difflib`, threshold 0.85) match, and
  applies atomically per file — any hunk failure aborts the whole patch set.
  Decoder can decline with the literal `NO_PATCH`. New REPL command
  `/apply [--yes]` previews (dry-run) then writes; `/apply` state survives
  only until the next edit query. Inspired by aider's edit-format
  negotiation; stdlib-only, no new deps. Public API gains `FilePatch`,
  `Hunk`, `parse_patch`, `apply_patch`; `DecoderAnswer` gains `.patches`
  and `.no_patch`.
- **REPL: ASCII-only output** — purged remaining `→`, `←`, `·`, `▸` from
  user-visible strings per AGENTS.md cp1251 rule.
- **Ranking: graph-ranked context** — personalized PageRank over the import
  graph, blended as a third signal alongside lexical + embedding scores
  (`GRAPH_BLEND_WEIGHT = 0.20`). Files that are structurally central to the
  best query hits get elevated even when they share no vocabulary with the
  question. Fixes sqlalchemy-style failures where the relevant ORM internals
  never lexical-match. Hub modules that import nothing and are imported by
  everyone (`typing.py`-style sinks) are degree-capped so structure can't
  hijack the ranking. Idea adopted from aider's repo map. Pure Python, no
  new deps.
- `RankedFile.graph_score` and `tests/test_graph_rank.py` (5 tests).

### Fixed (benchmarking-driven)

- **Ranking: stop-word suppression** — tokens like `can`, `the`, `to`, `in`,
  plus project self-name (`sqlalchemy`, `click`) no longer score, fixing a
  regression where `test_*.py` files outranked real modules on sqlalchemy.
  (Found on 6-repo benchmark: 26/37 gold → 30/37 gold.)
- **Ranking: word-boundary matching** — `pool` no longer matches
  `pool_cleaner.py`; `connect` and `connection` stay distinct.
- **Ranking: compound token split** — `lazy-load` now also yields `lazy` and
  `load`, which is how it actually finds `LazyLoader` classes.
- **Semantic: API-grounded prompts** — public function/class names extracted
  from the AST skeleton and injected into the encoder prompt, forcing the
  encoder to ground its summary in concrete symbols (was producing abstract
  "prompts user" without ever naming `echo()`).
- **Semantic: larger window** — `ENCODER_MAX_SOURCE_CHARS` 12_000 → 32_000 so
  functions defined past the 12k cutoff (e.g. `secho` at line 779 of
  `termui.py`) are now visible to the encoder.
- **Ranking: adaptive blend** — when no word-boundary lexical hits exist
  (paraphrase-style queries), embeddings contribute 85% of score instead of
  50%.

### Benchmarks

- New 6-repo test suite (`benchmarks/`) with gold-regex scoring against
  click, requests, flask, fastapi, rich, sqlalchemy. Codelore wins on
  decorated / ORM-heavy repos (+33pp on click/flask) and ties or slightly
  trails only on tiny repos where alphabetical paste suffices.

## [1.0.0] - 2026-08-10

**Initial public release of codelore.**

Local AI code analysis & generation framework. Combines a deterministic AST sidecar
with encoder-compressed semantic summaries to route code-aware queries to a local
Ollama decoder. Zero cloud dependency, zero Docker, zero vector DB.

### Features

- **AST skeleton cache** — every `.py` file walked via the stdlib `ast` module, hashed
  (SHA-256 of path+mtime_ns+size) for sub-millis incremental rescans.
- **Semantic compression** — each file gets a 120-word prose summary from a small
  encoder model (default `qwen3:0.6b`); cached alongside the AST.
- **Hybrid ranking** — lexical scoring (path ×3, symbol ×2, semantic ×1) blended
  50/50 with cosine similarity from an optional embedding model
  (`nomic-embed-text` auto-detected).
- **Streaming decoder answers** — token-by-token output via Ollama NDJSON, with
  graceful fallback to non-streaming on degraded endpoints.
- **Edit-intent detection** — when the query suggests modification, the top-ranked
  file's raw source is injected into the prompt (≤9000 chars).
- **Conversation memory** — last 4 Q&A turns fed back to the decoder for follow-ups.
- **REPL** with slash commands: `/help /workspace /rescan /semantic /files /show
  /sem /models /prompt /history /clear /exit`.
- **Crash tolerance** — parse-time `RecursionError`/`MemoryError`/`OSError` are
  captured per-file and never abort the scan; atomic cache writes retry under
  Windows file-lock contention.
- **Cross-platform** — Python 3.10+, stdlib + `requests` only; runs on
  Windows/Linux/macOS.

### Robustness (validated via stress battery)

- 13-file edge-case corpus: decorators, generics, async/await, match-statements,
  metaclasses, PEP 695 type syntax, Unicode identifiers, malformed files.
- 50 rapid file mutations with full invalidation fidelity.
- 500-file workspace: cold scan ~150ms, warm ~70ms, single-edit ~70ms.
- 8-thread × 10-scan concurrency: cache file remains valid JSON.
- Non-UTF8, BOM, CRLF, deep-nesting, binary, emoji input handled without crashes.
- 5 back-to-back streaming answers sustained ~19s without VRAM regression.

### Public API (stable from v1.0.0)

```python
import codelore

codelore.CodeloreRouter        # main orchestrator
codelore.ASTEngine             # Phase 1: AST + caching
codelore.SemanticEngine        # Phase 2: prose summaries
codelore.EmbeddingEngine       # Phase 5: optional cosine ranking
codelore.OllamaClient          # Phase 2a: REST wrapper
codelore.OllamaError
codelore.__version__
```

### Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `CODELORE_OLLAMA_URL` | `http://localhost:11434` | Ollama endpoint |
| `CODELORE_DECODER_MODEL` | `qwen3:8b` | chat / code-gen model |
| `CODELORE_ENCODER_MODEL` | `qwen3:0.6b` | semantic compressor |
| `CODELORE_EMBED_MODEL` | auto-detect | override embedding model |

[Unreleased]: https://github.com/TheDarkich/codelore/compare/v1.1.0...HEAD
[1.1.0]: https://github.com/TheDarkich/codelore/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/TheDarkich/codelore/releases/tag/v1.0.0
