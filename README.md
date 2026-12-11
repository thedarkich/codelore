<div align="center">

# codelore

**Grounded code intelligence on consumer hardware.**

[![Version](https://img.shields.io/badge/version-1.3.0-2ea44f)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776ab.svg)](pyproject.toml)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux%20%7C%20macOS-lightgrey.svg)](README.md)
[![Stars](https://img.shields.io/github/stars/TheDarkich/codelore)](https://github.com/TheDarkich/codelore)
[![No Cloud](https://img.shields.io/badge/cloud-none-2ea44f)](README.md)
[![No Docker](https://img.shields.io/badge/docker-none-2ea44f)](README.md)

</div>

<p align="center">
  <img src="assets/banner.png" alt="codelore" width="100%">
</p>

Every codebase has a story: what each file does, how modules depend on each other, where a change will break things. codelore reads that story - **AST skeletons, 120-word semantic summaries, import-graph PageRank** - and routes only the relevant chapters to the decoder, so even a small local model answers like it wrote the code itself.

Works fully offline through [Ollama](https://ollama.com), or with any OpenAI-compatible / Anthropic backend for the heavy lifting. Stdlib-first, no telemetry, no containers, no vector DB.

## Features

<table>
<tr>
<td width="50%">

**🏠 Fully local by default**

No cloud APIs, no accounts, no telemetry. The only network client is one file (`llm_client.py`) talking to `localhost:11434`. Everything else stays on your machine. Remote backends only activate when you explicitly opt in via a config file / API key.

</td>
<td width="50%">

**🧩 Bring your own models**

Point codelore at *any* model server: [Ollama](https://ollama.com) (default), [vLLM](https://docs.vllm.ai), [llama.cpp server](https://github.com/ggml-org/llama.cpp), [LM Studio](https://lmstudio.ai), or a cloud API ([OpenAI](https://platform.openai.com), [DeepSeek](https://platform.deepseek.com), [OpenRouter](https://openrouter.ai) ...) via a `codelore.toml` / `codelore.json` config - a separate model per role (encoder, decoder, embedder).

</td>
</tr>
<tr>
<td width="50%">

**🗺️ Maps your entire codebase**

Python files get a true AST via the standard `ast` module (imports, classes, methods, signatures, docstrings); JavaScript/TypeScript, Java, Kotlin, Go, Rust, C/C++/C#, Swift, Lua, Ruby, PHP, shell, SQL and JSON get a zero-dependency outline extractor. Everything lands in one JSON sidecar with SHA-256 invalidation (warm rescans ~2 ms/file).

</td>
<td width="50%">

**🔍 Three-signal hybrid ranking**

Lexical matching (path ×3, symbol ×2, summary ×1), cosine similarity over encoder summaries, and personalized PageRank over the import graph — blended adaptively per query.

</td>
</tr>
<tr>
<td width="50%">

**🧩 Atomic patch generation + fix loop**

Aider-style SEARCH/REPLACE patch hunks. Resolved by exact, whitespace-normalized, then fuzzy match. All-or-nothing apply: one failed hunk aborts the whole patch set. The agentic fix loop goes further - apply, run your tests, feed failures back to the decoder, iterate until green.

</td>
<td width="50%">

**💻 Consumer GPU class**

Encoder (0.6B) and decoder (8B) co-resident at ~9.2 GB VRAM peak. Comfortably inside a 12 GB budget — no datacenter required.

</td>
</tr>
<tr>
<td width="50%">

**📦 No Docker, no vector DB**

Pure Python, stdlib-first, one `requests` dependency. The "vector database" is a JSON cache folder. The "orchestrator" is a local Ollama daemon.

</td>
<td width="50%">

**🔒 Hard air-gap mode**

`CODELORE_OFFLINE=1` makes any non-localhost endpoint fail at startup. For air-gapped environments, regulated code, or plain paranoia.

</td>
</tr>
<tr>
<td width="50%">

**🧪 Honest benchmarks**

96% gold-answer accuracy on code the decoder has never seen, vs. 16% for a naive paste baseline. Measured on invented symbols with zero training prior. Repeated fresh full runs (qwen3:8b): 24-25/25 gold, grounding 0.85-0.95, vs. 3-4/25 baseline.

</td>
<td width="50%">

**🛡️ Refuses to hallucinate**

Asked about a module that does not exist ("how does the warp drive work?"), codelore declines instead of inventing an answer — verified automatically. Swap any Ollama decoder/encoder freely.

</td>
</tr>
</table>

<p align="center">
  <img src="assets/architecture.png" alt="codelore architecture" width="85%">
</p>

## Getting Started

```bash
pip install codelore

# Pull the models (once)
ollama pull qwen3:8b           # decoder (8B chat reasoner)
ollama pull qwen3:0.6b         # encoder (semantic compressor)
ollama pull nomic-embed-text   # optional, for paraphrase ranking
```

## Usage

### 0. Desktop app (no terminal needed)

```bash
codelore gui
```

A minimal, terminal-styled desktop front-end (stdlib tkinter, no extra
dependencies) - one flat window, monospace, the chat is the app:

- **Pick a folder** - any codebase on your machine; everything is indexed
  locally and cached next to it
- **Collapsed config** - backend, base URL, API key and the three model
  slots live in a single toggle row; pick local Ollama or any
  OpenAI / Anthropic / Responses-compatible endpoint and pull the model
  list straight from the server
- **One click indexing** - AST scan, semantic summaries and embeddings
  with live progress in the header
- **Streaming chat** - answers arrive token by token, grounded in the
  folder you picked; `/plan <question>` plans without writing code,
  `/clear` resets the screen, sessions resume across restarts

Settings are saved as `codelore.toml` next to your workspace - the same
config file the CLI reads - so switching between the app and the terminal
keeps everything in sync. Your API key stays in that local file; the app
never sends it anywhere except the model server you configured.

### 1. Index your codebase

```bash
cd /to/your/project
codelore init .
```

```
[ast]      parsed=13 cached=0 errors=0 total=13
[semantic] 13 generated, 0 cached, 0 errors
[embed]    hybrid ranking active (nomic-embed-text)
[init] done. Run: codelore chat
```

`init` is a one-shot warmup: AST scan, semantic compression, embeddings. If Ollama is unreachable it degrades gracefully and tells you how to finish indexing later.

### 2. Ask questions

```bash
codelore chat .
```

```
[codelore] workspace -> C:\to\your\project

codelore> how does the cache invalidation work?

codelore> /files cache invalidation          # what will the decoder see?
  12.3  codelore/ast_engine.py [cache, invalidate, sha256, mtime]
   4.1  codelore/llm_client.py [cache, request]
   0.7  tests/test_phase1.py [cache, invalidate]

codelore> /show codelore/ast_engine.py       # inspect the grounded context
{
  "path": "codelore/ast_engine.py",
  "imports": ["ast", "hashlib", "json", "pathlib"],
  "classes": ["ASTEngine"],
  "functions": ["_cache_key", "scan", "get_skeleton"],
  ...
}
```

The answer streams from qwen3:8b — but it reads the skeleton above, it does not guess. `[codelore] ranking=hybrid` tells you which retrieval blend fired.

### 3. Edit files with patches

```bash
codelore> add type hints to the public class APIs
[codelore] ranking=hybrid  decoder=qwen3:8b [edit->raw]
...the decoder reads raw_source of the target file and returns patch hunks...

codelore> /apply
[preview] the following changes will be written:
  - codelore/router.py (1 hunk)
Apply? [y/N] y
[applied] codelore/router.py
```

Patch format (aider-inspired, marker-based):

```
codelore/router.py
<<<<<<< SEARCH
def rank(self, query: str) -> list[RankedFile]:
=======
def rank(self, query: str) -> list[RankedFile]:
    """Blend lexical, embedding, and graph scores for the query."""
>>>>>>> REPLACE
```

Why it is safe:

- Every hunk must match the actual file (exact → whitespace-normalized → fuzzy at 85 % similarity), or the whole patch set is **rejected** — never partially applied.
- Nothing is written until *every* hunk is located, so a bad edit cannot corrupt your files.
- Paths are validated to stay inside the workspace (`../escape` attempts fail).
- The decoder can decline with `NO_PATCH` when a change cannot be expressed as patches.
- Use `/apply --yes` to skip confirmation; `NO_PATCH` and `[applied]`/`[rejected]` outcomes are explicit.

### 4. Non-interactive CLI

```bash
codelore status                # Ollama health + models
codelore scan .                # AST only
codelore semantic .            # semantic pass on the cache
codelore show . src/main.py    # AST skeleton of one file (JSON)
codelore semantic-show . src/main.py
```

## How it works

Three complementary retrieval signals, blended per query:

| Signal | What it does | Cost |
|---|---|---|
| **Lexical** | Weighs path (×3), symbol (×2), summary content (×1) at word boundaries | ~free |
| **Embedding** *(optional)* | Cosine similarity over encoder summaries; rescues paraphrase queries | 50 ms/file |
| **Import-graph PageRank** | Personalized PageRank (damping 0.85, 30 iters) over module imports, degree-capped against ranking-sink hijacking | 3.7 ms @ 255 files |

The blend hands the decoder a structured prompt — `<project_map>` (every file's symbols, zero LLM cost), `<ast_structure>` skeletons, `<semantic_logic>` summaries, `<history>`, and raw source of the top files (top-1 on edit intent, top-3 on explain/defect queries). The model never guesses structure; it reads it.

## The Numbers

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/benchmark-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="assets/benchmark-light.svg">
    <img src="assets/benchmark-dark.svg" width="100%" alt="codelore benchmarks: 96% vs 16% gold-answer accuracy on unseen 68-file code, 0.846 vs 0.666 OSS grounding, 3.7 ms PageRank, 9.2 GB peak VRAM">
  </picture>
</p>

**On code the decoder has never seen** (synthetic 68-file repo, invented symbols, zero training prior) — the honest test for a private codebase:

| | gold answers | grounding |
|---|---|---|
| **codelore** | **24/25 (96 %)** | **0.85-0.95** |
| baseline (paste most-relevant files) | 3-4/25 (12-16 %) | 0.87 |

**On 6 famous repos** (click, requests, flask, fastapi, rich, sqlalchemy) the model already knows the code from training, so the baseline recovers — but codelore wins the blended score (correctness + grounding + compression): **0.784 vs 0.727**, with grounding 0.846 vs 0.666 (the decoder sees *relevant chunks* of the top-3 files, not file heads). The gap is the property that matters once your code is not in the training set.

| Stage | Latency (RTX 4070 Super, 12 GB) |
|---|---|
| AST re-scan (13 files) | ~3 ms cached, ~30 ms cold |
| Semantic (encoder 0.6B) | 0.5–0.9 s/file |
| Embedding (nomic-embed-text) | 50 ms/file |
| Decoder answer (8B) | 4–13 s streaming |

## Configuration

<details>
<summary>Config file, environment variables, REPL commands, and the prompt format</summary>

### Config file (bring your own models)

Precedence: **built-in defaults < config file < environment variables < CLI flags.**
codelore looks for `codelore.toml` (or `codelore.json`) in the workspace, or
anywhere via `$CODELORE_CONFIG` / `--config PATH`. With no config file, the
behavior is exactly v1.0 (local Ollama + env vars).

```toml
[server]
backend  = "openai"            # "ollama" (default) | "openai"
base_url = "http://localhost:8000/v1"   # vLLM / llama.cpp / LM Studio
api_key  = "sk-..."            # omit for local servers
offline  = false               # true = hard-fail non-localhost URLs

[model]
encoder = "Qwen/Qwen2.5-3B-Instruct"   # semantic compressor
decoder = "Qwen/Qwen2.5-14B-Instruct"  # chat / patch model
embed   = "BAAI/bge-m3"                # optional; empty = auto-detect

[model.extra]                  # passthrough request options
num_ctx = 8192
top_p   = 0.9
```

**Split backends — local encoder, cloud decoder.** Index-time work
(120-word summaries + embeddings) is cheap; your cloud tokens should only be
spent answering questions. Override each role's server:

```toml
[server]                       # decoder (answer generation) by default
backend  = "openai"
base_url = "https://api.moonshot.ai/v1"
api_key  = "sk-kimi-..."

[encoder_server]               # local small model for file summaries
backend  = "ollama"
base_url = "http://localhost:11434"

# [embed_server]               # embeddings; falls back to encoder_server
# backend  = "ollama"
# base_url = "http://localhost:11434"

[model]
encoder = "qwen3:0.6b"         # summaries written locally, for free
decoder = "kimi-k3"            # only your queries hit the cloud
embed   = "nomic-embed-text"   # falls back to the encoder server
```

Role resolution: `embed_server` → `encoder_server` → `[server]`. With the
example above, `init`/`scan` never touch Moonshot — summaries and embeddings
stay on Ollama, and every token billed to Kimi is one you actually asked for.

Point the `openai` backend at anything that speaks OpenAI's API:

| Server | `base_url` | Notes |
|---|---|---|
| [vLLM](https://docs.vllm.ai) | `http://localhost:8000/v1` | `--served-model-name` optional |
| [llama.cpp server](https://github.com/ggml-org/llama.cpp) | `http://localhost:8080/v1` | |
| [LM Studio](https://lmstudio.ai) | `http://localhost:1234/v1` | |
| [Ollama](https://ollama.com) | `http://localhost:11434` | `backend = "ollama"` (native API) |
| [Anthropic Claude](https://docs.anthropic.com/en/api/openai-sdk) | `https://api.anthropic.com/v1` | `claude-sonnet-5`, `claude-opus-5`, ... (official OpenAI-compat layer) |
| [Kimi / Moonshot](https://platform.kimi.ai) | `https://api.moonshot.ai/v1` | `kimi-k3`, `kimi-k2.7-code`, ... |
| [Gemini](https://ai.google.dev/gemini-api/docs/openai) | `https://generativelanguage.googleapis.com/v1beta/openai` | Google's official OpenAI-compat endpoint |
| [DeepSeek](https://platform.deepseek.com) | `https://api.deepseek.com` | needs `api_key` |
| [OpenAI](https://platform.openai.com) | `https://api.openai.com/v1` | needs `api_key` |
| [OpenRouter](https://openrouter.ai) | `https://openrouter.ai/api/v1` | needs `api_key`; routes to Claude/Kimi/Gemini too |

Cloud endpoints keep your data in the prompt by explicit choice only; the
`offline = true` flag (or `CODELORE_OFFLINE=1`) makes any non-localhost URL
fail at startup, preserving the air-gap promise.

> Tip: pick the smallest capable model as `encoder` (it writes dense prose
> summaries) and your best chat model as `decoder`. `embed` is optional — a
> working embedding endpoint enables paraphrase ranking, otherwise ranking
> falls back to lexical + graph signals.

**Provider caveats to know before you commit:**

- **Embeddings**: Anthropic, Moonshot (Kimi), and DeepSeek have **no
  embeddings API**. codelore detects this and gracefully falls back to
  lexical + graph ranking — chat still works, only paraphrase ranking is
  off. Providers with embedding endpoints (OpenAI, Gemini, vLLM with
  `BAAI/bge-m3` etc., LM Studio) get full hybrid ranking.
- **Reasoning models**: Claude and Kimi K3 reason by default and are billed
  per output token — leave big reasoners on the `decoder` role and use a
  small/cheap model as `encoder`, or your per-file summaries get expensive
  fast. Reasoning text (e.g. `reasoning_content`) is surfaced but excluded
  from summaries; set model-specific effort via `[model.extra]` if the
  provider supports it.
- **Anthropic compat layer** requires `max_tokens` (codelore always sends
  it) and is intended for evaluation; prompt caching, PDFs, and extended
  thinking are native-API-only features.

### Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `CODELORE_OLLAMA_URL` | `http://localhost:11434` | Ollama endpoint |
| `CODELORE_DECODER_MODEL` | `qwen3:8b` | chat model |
| `CODELORE_ENCODER_MODEL` | `qwen3:0.6b` | semantic compressor |
| `CODELORE_EMBED_MODEL` | auto-detect | override embedding model |
| `CODELORE_MAX_TOKENS` | `768` | decoder answer cap (~120 words ≈ 200 tokens) |
| `CODELORE_OFFLINE` | unset | `1` = hard-fail any non-localhost URL |
| `CODELORE_CONFIG` | unset | explicit path to a `codelore.toml` / `.json` config |

### REPL commands

| Command | Action |
|---|---|
| `/help` | show this table |
| `/workspace PATH` | switch workspace |
| `/rescan [--force] [--with-semantic]` | re-parse changed files |
| `/semantic [--force]` | run semantic pass alone |
| `/files [query]` | list ranked files (with relevance matches) |
| `/show RELPATH` | dump cached AST skeleton |
| `/sem RELPATH` | dump semantic summary |
| `/models` | show encoder/decoder + backend status |
| `/prompt QUERY` | print the prompt without calling the decoder |
| `/plan QUERY` | plan only - steps + files, no code written |
| `/history` | show session Q&A |
| `/apply [--yes]` | preview + apply the patch from the last edit answer |
| `/fix QUERY [--verify "pytest -q"]` | edit -> verify -> iterate until green |
| `/exit` | quit |

### What the prompt looks like

```xml
<project_map>
  app.py: main
  cache.py: CACHE
  ... every indexed file's symbols ...
</project_map>

<ast_structure>
  ... deterministic skeleton of top-ranked files ...
</ast_structure>

<semantic_logic>
  - path/to/file.py: dense prose summary from encoder ...
</semantic_logic>

<conversation_history>
  Q: previous question
  A: previous answer (clipped to 280 chars)
</conversation_history>

[optional: raw source chunks of the top files]

<raw_source>
# File: relative/file.py
```python
... relevant chunk, ≤3500 chars, with ~line markers ...
```
</raw_source>

<user_query>
your question here
</user_query>
```

</details>

## Development

```bash
pip install -e .[dev]
pytest                          # unit + mocked integration
pytest -m integration           # requires live Ollama
```

```
codelore/
├─ ast_engine.py     # multi-language outline extraction + SHA-256 sidecar cache (schema v2)
├─ semantic.py       # prose summaries via encoder
├─ embed.py          # cosine ranking (optional)
├─ router.py         # hybrid score blend, project map, chunk retrieval, prompt assembly
├─ repl.py           # interactive chat, slash commands, /plan, /fix loop
├─ patch.py          # SEARCH/REPLACE patch parsing + atomic apply (CRLF-safe)
├─ gui.py            # minimal terminal-styled desktop app
├─ llm_client.py     # Ollama / OpenAI / Anthropic / Responses clients
└─ __main__.py       # CLI entry: init/scan/semantic/show/chat/status/gui
```

## Community & Resources

- [GitHub Repository](https://github.com/TheDarkich/codelore)
- [Release Notes](https://github.com/TheDarkich/codelore/releases)
- [Issues](https://github.com/TheDarkich/codelore/issues)
- [Change Log](CHANGELOG.md)
- [Testing Guide](TESTING.md)

## License

[MIT](LICENSE) © 2026 Nauan Darkhan
