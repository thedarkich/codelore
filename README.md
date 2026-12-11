<p align="center">
  <img src="assets/hero.png" width="100%" alt="codelore v1.3.0 — Grounded Code Intelligence on consumer hardware: 96% vs 16% unseen code accuracy, 3.7 ms PageRank at 255 files, 9.2 GB peak VRAM, 14+ languages, zero cloud/Docker/vector DB">
</p>

<p align="center">
  <a href="#getting-started"><strong>Quickstart</strong></a>
  &nbsp;·&nbsp;
  <a href="#the-numbers">Benchmarks</a>
  &nbsp;·&nbsp;
  <a href="#how-it-works">Architecture</a>
  &nbsp;·&nbsp;
  <a href="#0-desktop-app-no-terminal-needed">Desktop GUI</a>
  &nbsp;·&nbsp;
  <a href="#configuration">BYO Models</a>
  &nbsp;·&nbsp;
  <a href="CHANGELOG.md">v1.3.0 Changelog</a>
  &nbsp;·&nbsp;
  <a href="https://github.com/TheDarkich/codelore/releases">Releases</a>
</p>

---

Every codebase has a story: what each file does, how modules depend on each other, and where a change will break things. **codelore** reads that story — **AST skeletons, 120-word semantic summaries, and import-graph PageRank** — and routes only the relevant chapters to the decoder, so even a small 8B local model answers like it wrote the code itself.

Works fully offline through [Ollama](https://ollama.com), or split across any local/cloud OpenAI-compatible or Anthropic endpoint (`codelore.toml`). Pure Python 3.10+, stdlib-first (one `requests` dependency), zero telemetry, zero Docker, zero vector DB.

- **Fully local & air-gap ready** — Only one file (`llm_client.py`) touches the network (`localhost:11434` by default); `CODELORE_OFFLINE=1` hard-fails any non-localhost endpoint at startup.
- **14+ language AST sidecars** — True Python `ast` skeletons plus zero-dependency outline extractors for TS/JS, Java, Kotlin, Go, Rust, C/C++/C#, Swift, Lua, Ruby, PHP, shell, SQL, and JSON cached with SHA-256 invalidation (`~2 ms/file` warm).
- **Atomic `SEARCH/REPLACE` + `/fix` loop** — Exact → whitespace → 85% fuzzy matching with all-or-nothing apply (workspace-jailed against `../` escape) and iterative test verification until green.
- **Refuses to hallucinate** — Tested on invented symbols with zero training prior (`96%` vs `16%` naive paste); explicitly declines questions about nonexistent modules.

---

## The Numbers

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/benchmark-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="assets/benchmark-light.svg">
    <img src="assets/benchmark-dark.svg" width="100%" alt="codelore benchmarks: 96% vs 16% gold-answer accuracy on unseen 68-file code, 0.846 vs 0.666 OSS grounding, 3.7 ms PageRank at 255 files, 9.2 GB peak VRAM">
  </picture>
</p>

**On code the decoder has never seen** (synthetic 68-file repo, invented symbols, zero training prior) — the honest test for a private codebase:

| | Gold answers (`qwen3:8b`) | Grounding |
| --- | --- | --- |
| **codelore** | **24–25 / 25 (96%)** | **0.85–0.95** |
| Baseline (paste top files) | 3–4 / 25 (12–16%) | 0.87 |

**On 6 famous OSS repos** (`click`, `requests`, `flask`, `fastapi`, `rich`, `sqlalchemy`), the model already knows the code from pretraining, yet codelore still wins the blended score (**0.784 vs. 0.727**) and context grounding (**0.846 vs. 0.666** — the decoder reads *relevant chunks* of top-3 files rather than truncated file heads).

| Stage | Latency (RTX 4070 SUPER, 12 GB) |
| --- | --- |
| AST re-scan (13 files) | `~3 ms` cached · `~30 ms` cold |
| Import-graph PageRank | `3.7 ms` @ 255 files |
| Semantic compression (`qwen3:0.6b`) | `0.5–0.9 s/file` |
| Embeddings (`nomic-embed-text`) | `50 ms/file` |
| Decoder answer (`qwen3:8b`, ~9.2 GB co-resident) | `4–13 s` streaming |

---

## How It Works

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/architecture-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="assets/architecture-light.svg">
    <img src="assets/architecture-dark.svg" width="100%" alt="codelore three-signal hybrid retrieval and atomic patch pipeline: local AST/semantic/embedding JSON sidecar feeding lexical, cosine, and PageRank ranking into structured grounded prompts and atomic SEARCH/REPLACE patch application">
  </picture>
</p>

Three complementary retrieval signals blended adaptively per query:

| Signal | Mechanism | Cost |
| --- | --- | --- |
| **Lexical** | Weighs path (`×3`), symbol (`×2`), and summary (`×1`) at word boundaries | `~free` |
| **Embedding** *(optional)* | Cosine similarity over encoder summaries; rescues paraphrase queries | `50 ms/file` |
| **Import-graph PageRank** | Personalized PageRank (damping `0.85`, 30 iters) over module imports, degree-capped against ranking-sink hijacking | `3.7 ms @ 255 files` |

The blend hands the decoder a structured prompt — `<project_map>` (every file's symbols, zero LLM cost), `<ast_structure>` skeletons, `<semantic_logic>` summaries, `<history>`, and raw source chunks of top files (top-1 on edit intent, top-3 on explain/defect queries).

---

## Getting Started

```bash
pip install codelore

# Pull local Ollama models (once) — or bring your own server in codelore.toml
ollama pull qwen3:8b           # decoder (8B chat reasoner)
ollama pull qwen3:0.6b         # encoder (semantic compressor)
ollama pull nomic-embed-text   # optional, for paraphrase ranking
```

## Usage

### 0. Desktop app (no terminal needed)

```bash
codelore gui
```

A minimal, terminal-styled desktop front-end (stdlib `tkinter`, zero extra dependencies) — one flat window, monospace, where chat is the app: pick any local folder, toggle collapsed backend/model config (`codelore.toml`, kept in sync with the CLI), one-click index with live progress, and stream grounded answers (`/plan <question>`, `/clear`, persistent sessions).

### 1. Index your codebase

```bash
cd /to/your/project
codelore init .
```

```text
[ast]      parsed=13 cached=0 errors=0 total=13
[semantic] 13 generated, 0 cached, 0 errors
[embed]    hybrid ranking active (nomic-embed-text)
[init] done. Run: codelore chat
```

### 2. Ask grounded questions

```bash
codelore chat .
```

```text
[codelore] workspace -> C:\to\your\project

codelore> how does the cache invalidation work?

codelore> /files cache invalidation          # inspect what the decoder will see
  12.3  codelore/ast_engine.py [cache, invalidate, sha256, mtime]
   4.1  codelore/llm_client.py [cache, request]
   0.7  tests/test_phase1.py [cache, invalidate]

codelore> /show codelore/ast_engine.py       # inspect the AST skeleton
{
  "path": "codelore/ast_engine.py",
  "imports": ["ast", "hashlib", "json", "pathlib"],
  "classes": ["ASTEngine"],
  "functions": ["_cache_key", "scan", "get_skeleton"]
}
```

### 3. Edit files with atomic patches & `/fix`

```bash
codelore> add type hints to the public class APIs
[codelore] ranking=hybrid  decoder=qwen3:8b [edit->raw]

codelore> /apply
[preview] the following changes will be written:
  - codelore/router.py (1 hunk)
Apply? [y/N] y
[applied] codelore/router.py
```

Patch format (aider-inspired `SEARCH/REPLACE` — every hunk must match via exact → whitespace → 85% fuzzy or the entire patch set rejects atomically, paths are workspace-jailed, and `/fix QUERY --verify "pytest -q"` iterates until green):

```text
codelore/router.py
<<<<<<< SEARCH
def rank(self, query: str) -> list[RankedFile]:
=======
def rank(self, query: str) -> list[RankedFile]:
    """Blend lexical, embedding, and graph scores for the query."""
>>>>>>> REPLACE
```

### 4. Non-interactive CLI

```bash
codelore status                # Ollama health + models
codelore scan .                # AST only
codelore semantic .            # semantic pass on the cache
codelore show . src/main.py    # AST skeleton of one file (JSON)
codelore semantic-show . src/main.py
```

---

## Configuration

<details>
<summary><code>codelore.toml</code> (BYO / split local+cloud backends), provider caveats, env vars, REPL commands &amp; prompt XML</summary>

### Config file (bring your own models)

Precedence: **built-in defaults < config file < environment variables < CLI flags.**
codelore looks for `codelore.toml` (or `codelore.json`) in the workspace, or anywhere via `$CODELORE_CONFIG` / `--config PATH`. With no config file, behavior matches v1.0 (local Ollama + env vars).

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

**Split backends — local encoder, cloud decoder.** Keep index-time summaries and embeddings local on Ollama so cloud tokens are only spent on your queries (`embed_server` → `encoder_server` → `[server]`):

```toml
[server]                       # decoder (answer generation)
backend  = "openai"
base_url = "https://api.moonshot.ai/v1"
api_key  = "sk-kimi-..."

[encoder_server]               # local small model for file summaries
backend  = "ollama"
base_url = "http://localhost:11434"

[model]
encoder = "qwen3:0.6b"         # summaries written locally, for free
decoder = "kimi-k3"            # only your queries hit the cloud
embed   = "nomic-embed-text"   # falls back to encoder_server
```

| Server | `base_url` | Notes |
| --- | --- | --- |
| [vLLM](https://docs.vllm.ai) | `http://localhost:8000/v1` | `--served-model-name` optional |
| [llama.cpp server](https://github.com/ggml-org/llama.cpp) | `http://localhost:8080/v1` | |
| [LM Studio](https://lmstudio.ai) | `http://localhost:1234/v1` | |
| [Ollama](https://ollama.com) | `http://localhost:11434` | `backend = "ollama"` (native API) |
| [Anthropic Claude](https://docs.anthropic.com/en/api/openai-sdk) | `https://api.anthropic.com/v1` | Official OpenAI-compat layer |
| [Kimi / Moonshot](https://platform.kimi.ai) | `https://api.moonshot.ai/v1` | `kimi-k3`, `kimi-k2.7-code`, … |
| [Gemini](https://ai.google.dev/gemini-api/docs/openai) | `https://generativelanguage.googleapis.com/v1beta/openai` | Official OpenAI-compat endpoint |
| [DeepSeek](https://platform.deepseek.com) | `https://api.deepseek.com` | needs `api_key` |
| [OpenAI](https://platform.openai.com) | `https://api.openai.com/v1` | needs `api_key` |
| [OpenRouter](https://openrouter.ai) | `https://openrouter.ai/api/v1` | routes to Claude/Kimi/Gemini |

**Provider caveats:**
- **Embeddings:** Anthropic, Moonshot (Kimi), and DeepSeek have no embeddings API; codelore automatically falls back to lexical + graph ranking.
- **Reasoning models:** Keep large reasoners on `decoder` and use a small/local model as `encoder`; `reasoning_content` is surfaced but excluded from summaries.
- **Anthropic compat layer:** Always receives `max_tokens`; prompt caching and extended thinking are native-API-only.

### Environment variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `CODELORE_OLLAMA_URL` | `http://localhost:11434` | Ollama endpoint |
| `CODELORE_DECODER_MODEL` | `qwen3:8b` | Chat / patch model |
| `CODELORE_ENCODER_MODEL` | `qwen3:0.6b` | Semantic compressor |
| `CODELORE_EMBED_MODEL` | auto-detect | Override embedding model |
| `CODELORE_MAX_TOKENS` | `768` | Decoder answer cap |
| `CODELORE_OFFLINE` | unset | `1` = hard-fail non-localhost URLs |
| `CODELORE_CONFIG` | unset | Explicit path to `codelore.toml` / `.json` |

### REPL commands

| Command | Action |
| --- | --- |
| `/help` | Show command table |
| `/workspace PATH` | Switch workspace |
| `/rescan [--force] [--with-semantic]` | Re-parse changed files |
| `/semantic [--force]` | Run semantic pass alone |
| `/files [query]` | List ranked files with relevance matches |
| `/show RELPATH` | Dump cached AST skeleton |
| `/sem RELPATH` | Dump semantic summary |
| `/models` | Show encoder/decoder + backend status |
| `/prompt QUERY` | Print grounded prompt without calling decoder |
| `/plan QUERY` | Plan only — steps + files, no code written |
| `/history` | Show session Q&A |
| `/apply [--yes]` | Preview + apply patch from last edit answer |
| `/fix QUERY [--verify "pytest -q"]` | Edit → verify → iterate until green |
| `/exit` | Quit |

### Grounded prompt structure

```xml
<project_map>...</project_map>
<ast_structure>...</ast_structure>
<semantic_logic>...</semantic_logic>
<conversation_history>...</conversation_history>
<raw_source>...</raw_source>
<user_query>...</user_query>
```

</details>

---

## Development

```bash
pip install -e .[dev]
pytest                          # unit + mocked integration
pytest -m integration           # requires live Ollama
```

```text
codelore/
├─ ast_engine.py     # multi-language outline extraction + SHA-256 sidecar cache (schema v2)
├─ semantic.py       # 120-word prose summaries via encoder
├─ embed.py          # cosine ranking (optional)
├─ router.py         # hybrid score blend, project map, chunk retrieval, prompt assembly
├─ repl.py           # interactive chat, slash commands, /plan, /fix loop
├─ patch.py          # SEARCH/REPLACE patch parsing + atomic apply (CRLF-safe)
├─ gui.py            # minimal terminal-styled desktop app (stdlib tkinter)
├─ llm_client.py     # Ollama / OpenAI / Anthropic / Responses clients
└─ __main__.py       # CLI entry: init/scan/semantic/show/chat/status/gui
```

---

<sub><a href="CHANGELOG.md">Changelog</a> · <a href="TESTING.md">Testing Guide</a> · <a href="https://github.com/TheDarkich/codelore/releases">Releases</a> · <a href="LICENSE">MIT License</a> © 2026 Nauan Darkhan</sub>
