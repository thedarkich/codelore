# AGENTS.md

> Guidance for AI agents (and future maintainers) working on **codelore**.

---

## What this is

**codelore** is a Windows-native, local, Python 3.10+ framework for AI-assisted code analysis & generation. It routes user queries through **two deterministic sidecars** (AST structure + encoder semantic summaries) before handing a structured prompt to a local Ollama **decoder** (default `qwen3:8b`). No vector DBs, no Docker, no cloud APIs.

**Current version:** `3.1.0` (MIT licensed).

Ranking is a three-signal blend: **BM25F** (field-weighted over path, defined
symbols, docstrings/signatures, semantic summaries, and imports/calls, with
camelCase/snake_case splitting and single-symbol co-occurrence) + **embedding
cosine fused via Weighted RRF** (when `nomic-embed-text` or similar detected) +
**personalized PageRank over the polyglot import + symbol-reference graph**
(pure Python, no deps — `router._graph_scores`).
Graph weight is `GRAPH_BLEND_WEIGHT = 0.20` in `router.py`; typing-style hub
sinks (out-degree 0, in-degree > n/2) are degree-capped so structure can't
hijack.

## Quick start for agents

```bash
# setup (from repo root)
python -m venv .venv && .venv\Scripts\activate      # Windows
pip install -e .[dev]

# test
pytest                          # runs mocked tests
pytest -m integration           # requires live Ollama

# run
codelore chat .                 # REPL against current dir
```

## Layout

```
project2/
├─ codelore/                    # the package
│  ├─ storage.py                # zero-dep stdlib sqlite3 WAL incremental sidecar store (5K+ file scale)
│  ├─ ast_engine.py             # AST + tree-sitter CST / polyglot outline walk + SQLite WAL sidecar (v3)
│  ├─ symbol_index.py           # cross-file symbol definitions, scope-aware callers & ref graph
│  ├─ semantic.py               # 120-word prose summaries (encoder)
│  ├─ embed.py                  # optional cosine-similarity re-rank
│  ├─ patch.py                  # SEARCH/REPLACE patch parsing + atomic apply
│  ├─ router.py                 # BM25F + RRF + PageRank + cAST chunking + stream
│  ├─ pack.py                   # query-focused, token-budgeted context packer + secret redaction + lore injection
│  ├─ diagnostics.py            # Tarjan cycles, layers, temporal coupling, DeepWiki, secret guard, flow trace
│  ├─ integrations.py           # 10-client MCP setup/detect (`--toolset core|full`), PR gate, Canvas 1.0 & Vault export
│  ├─ review.py                 # deterministic zero-LLM pre-PR code reviewer (secrets, co-changes, scope-aware callers)
│  ├─ vault.py                  # shared Human <-> AI Lore Notes & Bookmarks store (.codelore_cache/vault.json)
│  ├─ mcp_server.py             # zero-dep JSON-RPC 2.0 MCP stdio server (core 8 / full 18 tools, revision-cached index)
│  ├─ web_ui.py                 # zero-dep localhost HTTP API for `codelore ui` (bases, review, debounced poll, canvas)
│  ├─ web_ui_html.py            # thin offline assembler for `codelore/static/{index.html,app.css,app.js}`
│  ├─ static/                   # split frontend assets (`index.html`, `app.css`, `app.js`, verified by Playwright E2E)
│  ├─ repl.py                   # interactive REPL, slash commands
│  ├─ llm_client.py             # Ollama / OpenAI / Anthropic REST wrappers
│  └─ __main__.py               # argparse CLI (`mcp`, `setup`, `pr-report`, `wrap`, `ui`, `pack`, ...)
├─ vscode-extension/            # thin zero-npm-dep VS Code companion extension
├─ tests/                       # pytest, mostly mocked
├─ benchmarks/                  # benchmark harness (eval, stress, demo tasks)
├─ pyproject.toml               # build + tool config (ruff, mypy)
├─ LICENSE                      # MIT
└─ README.md                    # user-facing docs
```

## Conventions

- **Python ≥3.10.** Use modern typing (`str | None`, no `Optional`), dataclasses, structural pattern matching when helpful.
- **Stdlib-first.** Third-party deps only via `pyproject.toml` (currently just `requests`)
- **Cross-platform.** No `os.system("cls")`-style Windows-only paths; use `pathlib`, `shutil`, conditional logic where unavoidable. The project was bootstrapped on Windows — **run `pytest` on Linux/Mac before tagging a release.**
- **Schema discipline.** Any change to cache JSON format MUST bump `SCHEMA_VERSION` in `ast_engine.py` (currently `codelore.ast.v1`) and `EMBEDDINGS_SCHEMA_VERSION` in `embed.py`. The engines already **invalidate + rebuild** on version mismatch.
- **Ollama failures are not crashes.** All network calls degrade gracefully — `client.healthy()` gates semantic/embedding passes, REPL wraps `OllamaError` in `[error]` lines, streaming falls back to non-streaming on non-200 responses.
- **No silent global state.** Pass `workspace: Path` explicitly; cache dir is always `workspace/.codelore_cache/`.
- **REPL grammar.** Slash commands only, defined in `COMMANDS` dict in `repl.py`. Never introduce a command that collides with natural-language chat.
- **Patches apply atomically or not at all**: `apply_patch` dry-runs every hunk first; any failure means zero writes. Fix the failing hunk, not the surrounding logic.

## Things that bit us before

- **cp1251 console on Windows**: keep banner/prompt ASCII-only. Anywhere a user might print, avoid `→`/`—`/`▸` (we had to strip them). Use `->`, `--`, `>`. Em-dash/en-dash/arrows are now ASCII-free in every console-output path (print/raise/argparse); a handful remain in comments/docstrings only, which never reach the console.
- **Never mass-rewrite the tree with `str.replace`/regex on em-dash etc.** We nearly destroyed the codebase doing a global "strip non-ASCII" pass: it split hyphenated literals (`"utf-8"` -> `"utf - 8"`), mangled arrow type annotations (`-> int` -> `- > int`), and rewrote argparse flags (`"--force"` -> `"- - force"`) across string literals, breaking 3 tests invisibly under a passing compile. Recovery was only possible by restoring the package from the `dist/*.tar.gz` sdist. **Rule: to touch a non-ASCII char, use `edit` with the exact line, one occurrence at a time; never a global replace. Verify with `pytest -q` before and after any cleanup.**
- **Model naming**: `ollama list` returns `model:latest` even when you pulled `model`. `embed.detect()` prefix-matches tags (`name` or `name:latest`). Don't regress.
- **qwen3 thinking models**: return `"thinking"` field separately and empty `"response"` if `think: true` isn't handled. `llm_client.generate()` falls back to the thinking field; encoder requests send `think: false` explicitly.
- **Mock tests must stay mocked**: `test_phase*.py` and `test_graph_rank.py` use fake Ollama clients — never let them hit the network in CI. Add `@pytest.mark.integration` for anything requiring the daemon.
- **Cache filenames are stable**: `.codelore_cache/ast_cache.json` and `.codelore_cache/embeddings.json`. Don't rename without a migration path.
- **Ranking stop-words are load-bearing**: `STOP_WORDS` in `router.py` keeps "the"/"can"/"to" from matching every docstring in a 255-file project. Don't add grammatical filler back to the token stream.
- **Graph ranking is a nudge, not a takeover**: `GRAPH_BLEND_WEIGHT = 0.20`; personalization vector is seeded from the lexical/embedding base score, so structurally-central files only win when they connect to real query hits. The typing-sink degree cap in `_graph_scores` (`out-degree 0 && in-degree > n/2`) prevents `typing.py` from pinning rank-1 on every query — don't relax it.
- **Encoder prompts must be API-grounded**: the `_extract_public_names()` trick in `semantic.py` (injecting real function names from AST skeleton) is what stops the 0.6B model from hallucinating generic "prompts user" style summaries. Keep that placeholder in `SEMANTIC_PROMPT_TEMPLATE`.

## Public API (stable)

```python
import codelore

codelore.CodeloreRouter        # main orchestrator
codelore.ASTEngine
codelore.SemanticEngine
codelore.EmbeddingEngine
codelore.OllamaClient
codelore.OllamaError
codelore.parse_patch           # decoder text -> FilePatch list
codelore.apply_patch           # FilePatch list -> atomic write (or fail)
codelore.FilePatch
codelore.Hunk
codelore.FixResult             # fix_loop outcome
codelore.__version__
```

## Release checklist

- [ ] `pytest` green (mocked)
- [ ] `pytest -m integration` green on a machine with Ollama + qwen3:8b + qwen3:0.6b + nomic-embed-text
- [ ] Smoke on Linux & macOS (or CI passes)
- [ ] Version bump in `pyproject.toml` **and** `codelore/__init__.py`
- [ ] `CHANGELOG.md` entry under new version
- [ ] `python -m build` then `twine check dist/*`
- [ ] `git tag v<version>` and push

## Backlog (not yet done — ask user before starting)

- Incremental embeddings (only re-embed changed semantics, not full pass)
- Configurable top-N raw-source injection (currently 1 file on edit intent)
- Pluggable prompts (`{engine}.prompt_template` attr so users can override)
- Streaming cancellation via KeyboardInterrupt without corrupting history
