<p align="center">
  <img src="assets/hero.png" width="100%" alt="codelore v3.3.0 — Local Codebase Knowledge Vault & Full MCP Server: Parallel SQLite WAL + FTS5, Nested Monorepos, AST-Diff Breaking-Signature Guard, MCP Resources & Prompts, Real OSS Benchmarks & Playwright-tested UI">
</p>

<p align="center">
  <a href="#quickstart-30-seconds"><strong>Quickstart</strong></a>
  &nbsp;·&nbsp;
  <a href="#observatory-ui">Spatial Canvas &amp; Vault</a>
  &nbsp;·&nbsp;
  <a href="#add-to-your-ai-setup-mcp">10 Clients &amp; Full MCP</a>
  &nbsp;·&nbsp;
  <a href="#github-actions-pr-blast-radius-gate">AST-Diff Review &amp; Hooks</a>
  &nbsp;·&nbsp;
  <a href="#the-numbers">Benchmarks</a>
  &nbsp;·&nbsp;
  <a href="#why-codelore">vs Competitors</a>
  &nbsp;·&nbsp;
  <a href="CHANGELOG.md">v3.3.0 Changelog</a>
</p>

---

**codelore v3.3 is a local-first Codebase Knowledge Vault & Full MCP Server (Tools + Resources + Prompts) — powered by Parallel SQLite WAL + FTS5, Nested Monorepo Aliases, AST-Diff Breaking-Signature Review, and Real OSS Benchmarks.**

Every codebase has architectural truth that lives half in code and half in engineers' heads. **codelore v3.1** closes the **Human <-> AI Memory Loop**: architectural Lore Notes you write in the interactive **Codebase Vault** (or via `codelore lore`) are automatically injected into AI search hits (`codelore_search`), context packs (`codelore pack`), and exposed via **MCP Tool #18 (`codelore_lore`)**. Under the hood, v3.1 stores skeletons incrementally in **stdlib SQLite WAL** (`33.7 ms` 1-file rescan @ 502 files, `113.4 ms` @ 2,002 files, `282.7 ms` @ 5,002 files), caches `SymbolIndex` by revision, offers lean **`--toolset core`** (8 surgical tools, ~58% fewer tool-schema tokens) vs **`--toolset full`** (18 tools), ships a **CI-verified `tree-sitter` CST backend**, runs **headless Chromium Playwright E2E tests** in CI on split `codelore/static/` assets, enforces **blocking `mypy --strict`**, and builds an installable **`.vsix`** on every release — all in pure **Python 3.10+** (**zero Docker, zero vector DB, zero LSP daemons, zero npm at runtime, 100% offline air-gap safe**).

### Quickstart (30 Seconds)

```bash
# Install directly from GitHub Release wheel or git main (optional: add [treesitter] for CST parsing)
pip install "git+https://github.com/thedarkich/codelore.git"
# Optional tree-sitter CST upgrade:
# pip install "codelore[treesitter] @ git+https://github.com/thedarkich/codelore.git"

codelore ui .                                           # launch the Local Codebase Vault, Barnes-Hut Graph, Canvas & PR Review
codelore setup detect                                   # auto-detect installed CLIs/editors (VS Code, Claude, Cursor, Codex, Gemini...)
codelore setup vscode --toolset core --write            # lean 8-tool MCP profile (~58% fewer schema tokens; or omit for full 18)
codelore lore set billing.py "Use integer cents only"   # shared Human <-> AI note injected into search & packs
codelore review .                                       # deterministic AST-diff pre-PR review (breaking signatures, secrets, co-changes)
codelore install-hooks .                                # install local git pre-push guard running zero-LLM review in <200ms
codelore export-report . -o codelore-report.html        # single-file shareable HTML architecture & health report
codelore export-vault .                                 # export any repo into a portable Markdown + YAML + JSON Canvas 1.0 vault
codelore install-ci .                                   # drop .github/workflows/codelore-pr.yml PR review & secret gate into any repo
```

> **VS Code Extension:** Download `codelore-vscode.vsix` directly from [GitHub Releases](https://github.com/thedarkich/codelore/releases/latest) and run `code --install-extension codelore-vscode.vsix`.

- **SQLite WAL Incremental Sidecar + Revision-Cached `SymbolIndex` (`codelore/storage.py`)** — Single-row WAL upserts with zero JSON deserialization for untouched files (`33.7 ms` 1-file rescan @ 502 files, `113.4 ms` @ 2,002 files, `282.7 ms` @ 5,002 files) and O(1) revision-cached `SymbolIndex` reuse across MCP and Observatory API calls.
- **Shared Human <-> AI Lore Memory Loop (`codelore_lore` MCP #18 + `codelore lore`)** — Persistent `.codelore_cache/vault.json` notes authored by engineers or AI agents are automatically surfaced inside `codelore_search`, injected into XML/Markdown/JSON `codelore pack` bundles, and rendered live with `[[wikilinks]]` inside `codelore ui .`.
- **CI-Verified `tree-sitter` CST + Polyglot Alias/Barrel Graph + Scope-Aware Callers** — Resolves `tsconfig.json`/`jsconfig.json` `@/*` path aliases, `index.ts` barrels, `go.mod` module prefixes, Rust `mod.rs`, and TS/JS arrow functions; disambiguates same-name callers (`User.save` vs `Order.save`) via import-graph confidence ranking (`high`/`medium`/`low`); optional `tree-sitter` CST backend verified in CI across TypeScript, Go, and Rust.
- **Playwright-Verified Observatory UI (`codelore/static/*`) & Spatial Canvas v3** — Split static assets (`index.html`, `app.css`, `app.js`), Barnes-Hut Quadtree `O(n log n)` Global Graph with spatial label collision culling, tactile Canvas v3 (4-side magnetic ports, `Shift+Drag` marquee multi-select, group carry, 50-step Undo/Redo, drag-from-sidebar auto-wiring, minimap, JSON Canvas 1.0), and Vault Bases — verified end-to-end in headless Chromium on every push.
- **Universal 10-Client MCP Server (`--toolset core` 8 tools | `full` 18 tools) + `.vsix` Extension** — Native configs for **VS Code, Claude Code, Cursor, Codex CLI, Gemini CLI, Windsurf, Zed, Cline, OpenCode, and Antigravity**, `codelore wrap -- <any-cli>`, and installable `codelore-vscode.vsix` with live Blast-Radius status bar.
- **Inverted BM25F + Polyglot PageRank + cAST Chunking** — **97.5% Recall@1 / 100% Recall@3** (`1.9 ms p50`, **95% cAST token savings**), Living DeepWiki, Deterministic Zero-LLM PR Reviewer, and atomic fuzzy `SEARCH/REPLACE` patching.

---

## Add to Your AI Setup (MCP)

Install once, plug into **any of 10 editors & AI CLIs** in 10 seconds:

```bash
pip install codelore
codelore setup detect              # scan PATH & workspace for installed editors/CLIs
```

| Client / Editor | 1-Command Setup | Native Config Written |
| --- | --- | --- |
| **VS Code** (Copilot Agent) | `codelore setup vscode --write` | `.vscode/mcp.json` (`servers` + `stdio`) |
| **Claude Code** | `codelore setup claude --write` | `.mcp.json` (`mcpServers`) |
| **Cursor** | `codelore setup cursor --write` | `.cursor/mcp.json` (`mcpServers`) |
| **Codex CLI** | `codelore setup codex` | `~/.codex/config.toml` (`[mcp_servers.codelore]`) |
| **Gemini CLI** | `codelore setup gemini --write` | `.gemini/settings.json` (`mcpServers`) |
| **OpenCode** | `codelore setup opencode --write` | `opencode.json` (`mcp` local array) |
| **Zed** | `codelore setup zed` | `settings.json` (`context_servers`) |
| **Windsurf / Cline / Antigravity** | `codelore setup windsurf --write` | `.mcp.json` (`mcpServers`) |
| **Any other CLI** (`aider`, `ollama`, scripts) | `codelore wrap -q "auth" -- ollama run qwen3:8b` | Pipes AST-packed, redacted context via `stdin` |

> **VS Code Extension:** Open [`vscode-extension/`](vscode-extension/) to get the embedded Codebase Vault panel, live **Blast-Radius status bar** for your active file, pre-PR self-review, and 1-click `.vscode/mcp.json` wiring — zero npm dependencies.

### 18 Surgical MCP Tools Exposed

| Tool | What it gives your agent |
| --- | --- |
| `codelore_map` | PageRank-prioritized repo symbol map (classes, functions, variables) at ~1% the tokens of reading files |
| `codelore_search` | Inverted BM25F + Import/Call PageRank (+ optional RRF embeddings) ranking with match reasons & attached Lore Notes |
| `codelore_symbol` | Locate class, function, method, or variable definitions across 14+ languages with exact line ranges & signatures |
| `codelore_callers` | Find every caller, subclass, import, and cross-file reference with scope-aware confidence (`high`/`medium`/`low`) & `exclude_ambiguous` |
| `codelore_read_chunks` | Read AST-boundary-complete source chunks targeted to a query or symbol within a strict char budget |
| `codelore_deps` | Inspect outgoing imports (including `tsconfig` aliases, `index.ts` barrels, `go.mod`, Rust `mod.rs`) and incoming `imported_by` edges |
| `codelore_impact` | Multi-hop blast-radius analysis for a file or symbol: direct callers, transitive dependents, risk rating, and affected tests |
| `codelore_diff_context` | Map current `git diff` changes to modified symbols, reverse dependents, and recommended tests |
| `codelore_health` | Zero-LLM architecture audit: 0–100 score & grade, Tarjan circular dependencies, git churn × coupling hotspots, orphans, secret scan, and Mermaid diagram |
| `codelore_trace` | Trace shortest call/import execution paths between two files/symbols (`source -> target`) or downstream call trees with subgraph & Mermaid output |
| `codelore_wiki` | Multi-page Living DeepWiki with guided "Start Here" reading path, module pages, top public APIs, and architecture diagram |
| `codelore_coupling` | CodeScene-style behavioral git analysis: hidden temporal coupling (files co-changing without static imports) & bus-factor knowledge silos |
| `codelore_pack` | Generate a query-focused, token-budgeted XML / Markdown / JSON context pack with automatic secret redaction & Lore Note injection |
| `codelore_patch` | Atomically validate (`dry_run`) and apply `SEARCH/REPLACE` hunks with span-exact fuzzy alignment and auto-rescan |
| `codelore_pr_report` | Generate a CI-ready PR Blast-Radius, Health & Secret Gate report + Markdown comment against any git base ref |
| `codelore_review` | Deterministic zero-LLM pre-PR code review: added secrets, missing temporal co-changes, scope-verified untouched callers, test gaps & git reviewers |
| `codelore_export_obsidian` | Export the entire repo as a portable Markdown Knowledge Vault (`.md` + YAML frontmatter + `[[wikilinks]]` + `Architecture.canvas`) |
| `codelore_lore` | Read, list, create, update, or delete persistent Human <-> AI Markdown Lore Notes in `.codelore_cache/vault.json` |

---

## GitHub Actions PR Blast-Radius Gate

Drop this 12-line workflow into `.github/workflows/codelore-pr.yml` to enforce secret safety, cycle checks, health thresholds, and blast-radius reports on every pull request — zero API keys required:

```yaml
name: codelore PR Intelligence
on: [pull_request]
jobs:
  codelore-gate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with: { fetch-depth: 0 }
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: pip install codelore
      - run: |
          codelore pr-report . \
            --base origin/${{ github.base_ref }} \
            --fail-on-secrets \
            --min-health 75 \
            -o pr-report.md
          cat pr-report.md >> $GITHUB_STEP_SUMMARY
```

---

## Observatory UI

Launch the full **Local Codebase Knowledge Vault** right in your browser with **zero extra dependencies** (pure Python stdlib `http.server` + single offline HTML5 Canvas/SVG bundle — zero Node, zero npm, zero CDN):

```bash
codelore ui .
```

<p align="center">
  <img src="assets/observatory-ui.png" width="100%" alt="codelore ui — Local Codebase Knowledge Vault: Multi-tab Workspace, Properties Frontmatter, Live-Preview Markdown Lore Notes with [[wikilinks]], Live Local Graph, Backlinks & Outgoing Links">
</p>

<table>
  <tr>
    <td width="50%">
      <img src="assets/observatory-canvas.png" width="100%" alt="codelore ui — Spatial Architecture Canvas v3 (JSON Canvas 1.0) with 4-side magnetic ports, architectural group frames, minimap, drag-from-sidebar & smart Bezier routing">
      <p align="center"><sub><strong>Spatial Canvas v3 (JSON Canvas 1.0)</strong> — Magnetic ports, auto-grouped columns, minimap, Undo/Redo &amp; drag-from-sidebar</sub></p>
    </td>
    <td width="50%">
      <img src="assets/observatory-bases.png" width="100%" alt="codelore ui — Vault Bases Property Database with saved views, sorting, bulk Pack/Canvas actions & CSV export">
      <p align="center"><sub><strong>Vault Bases (Property Database)</strong> — Sortable codebase table, 7 saved views, bulk Pack/Canvas &amp; CSV export</sub></p>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="assets/observatory-light.png" width="100%" alt="codelore ui — Light Vault Theme with Lore Notes, Backlinks & Local Graph">
      <p align="center"><sub><strong>Clean Light Theme</strong> — Properties frontmatter, live-preview <code>[[wikilinks]]</code>, Backlinks &amp; click-line-to-IDE</sub></p>
    </td>
    <td width="50%">
      <img src="assets/observatory-graph-forces.png" width="100%" alt="codelore ui — Global Graph with Ego-Focus (1-hop/2-hop), Pinned Nodes, Physics Sliders & Time-Lapse Animate">
      <p align="center"><sub><strong>Global Graph v3 + Ego-Focus &amp; Physics</strong> — 1-hop/2-hop slice, pinned drag, right-click menu &amp; live file sync</sub></p>
    </td>
  </tr>
</table>

- **4-Pane Resizable Codebase Vault** — Left slim Ribbon, collapsible Explorer Sidebar (`Files`, `★ Bookmarks`, `# Tags`, draggable straight onto Canvas), center **Reorderable Multi-Tab + Split-Right Dual Pane (`Ctrl+\`)**, and right **Live Local Graph (depth 1–3) + Backlinks + Outgoing Links + AST Outline** (`B` / `I` to toggle sidebars).
- **Spatial Canvas v3 (JSON Canvas 1.0)** — Drag directly from any card's **4 magnetic ports** to connect Bezier arrows, `Shift+Drag` marquee multi-select, drag a Group to carry all nested cards, right-click any card to **Expand Connected Neighbors**, double-click arrows to label them, `Ctrl+Z`/`Ctrl+Shift+Z` 50-step Undo/Redo, and pan instantly via the live **Minimap**.
- **Interactive Code Docs & Live-Preview Lore Notes** — Click any line number to open that exact line in VS Code/Cursor/Windsurf/Zed, filter lines live, attach Markdown Lore Notes with clickable `[[file.py]]` links (stored in `.codelore_cache/vault.json`), and hover any file link anywhere for an instant **Hover Preview**.
- **4 Graph Layouts (`1`–`4`), Ego-Focus (`All`/`1-hop`/`2-hop`), Vault Bases, PR Review & 17-Tool MCP Studio** — Built into one offline workspace with `Ctrl+O` / `Ctrl+P`, `?` Shortcuts Guide, and Dark/Light themes (strictly bound to `127.0.0.1`).

---

## The Numbers

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/benchmark-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="assets/benchmark-light.svg">
    <img src="assets/benchmark-dark.svg" width="100%" alt="codelore v2.0 benchmarks: 97.5% Recall@1 and 100.0% Recall@3 across 40 queries (+42.5pp vs v1.3), 0.9834 MRR, 1.9-3.9ms p50 latency, 9.2ms at 500 files, 96% unseen code accuracy">
  </picture>
</p>

### 1. Deterministic Retrieval, Chunking & 500-File Scale Benchmark (`v2.0` vs `v1.3`)

Reproducible with zero LLM required (`python benchmarks/retrieval_benchmark.py`) across **40 queries** spanning a 60-file polyglot microservice repo (Python + TypeScript + Go + Rust), `codelore`'s own repository, and the 68-file unseen `astrolabe` repo — plus a **500-file polyglot monorepo scale test**:

| Suite | Metric | `v1.3.0` | `v2.0.0` | Gain |
| --- | --- | ---: | ---: | ---: |
| **Polyglot** (Py + TS + Go + Rust, 60 files) | Recall@1 / Recall@3 | 55.6% / 55.6% | **94.4% / 100.0%** | **+38.8 pp / +44.4 pp** |
| **Polyglot** | Rank p50 / Graph edges | 11.31 ms / 2 | **1.92 ms / 8** | **5.9× faster · 4.0× edges** |
| **codelore self-bench** (36 real files) | Recall@1 / MRR | 58.3% / 0.719 | **100.0% / 1.000** | **+41.7 pp (12/12)** |
| **codelore self-bench** | Rank p50 latency | 25.87 ms | **3.87 ms** | **6.7× faster** |
| **Unseen `astrolabe`** (68 files) | Recall@1 / MRR | 50.0% / 0.576 | **100.0% / 1.000** | **+50.0 pp (10/10)** |
| **Unseen `astrolabe`** | Rank p50 latency | 12.94 ms | **2.69 ms** | **4.8× faster** |
| **OVERALL (40 queries)** | **Recall@1 / Recall@3** | **55.0% / 67.5%** | **97.5% / 100.0%** | **+42.5 pp / +32.5 pp** |
| **OVERALL (40 queries)** | **MRR / NDCG@3** | **0.6146 / 0.6191** | **0.9834 / 0.9875** | **+60%** |
| **500-file monorepo scale** (Py/TS/Go/Rust) | R@1 / R@3 / p50 | — | **94.4% / 100.0% / 9.2 ms** | **Sub-10ms @ 500 files** |
| **cAST Chunking** (500-line Py & TS) | Valid Python syntax / Edit late-fn | False / False | **True / True** | **95.0% token savings** |

### 1B. Polyglot Scale Benchmark (`500`, `2,000` & `5,000` Files — Parallel SQLite WAL + FTS5 via `benchmarks/scale_benchmark.py`)

Measured on Windows 11 (Python 3.14, parallel `ThreadPoolExecutor` + stdlib SQLite WAL + compiled-C FTS5 BM25 pre-filtering + C-loop PageRank, Python + TypeScript `@core/*` aliases + `go.mod` packages):

| Workspace Size | Resolved Import Edges | Cold Scan (Parallel) | 1-File Incremental Rescan | Import Graph Build | Search p50 | Search p95 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **502 files** | 497 | **454.4 ms** | **34.2 ms** | **2.9 ms** | **5.97 ms** | 13.51 ms |
| **2,002 files** | 1,997 | **1.77 s** | **112.7 ms** | **12.7 ms** | **9.23 ms** | 25.50 ms |
| **5,002 files** | 4,997 | **5.15 s** | **274.2 ms** | **42.8 ms** | **32.89 ms** | 50.11 ms |

### 1C. Real-World OSS Git-Commit Localization Benchmark (`benchmarks/oss_benchmark.py` — Verified Live in CI)

Zero synthetic repos and zero hand-written queries: every CI run shallow-clones **`pallets/flask`**, **`pallets/click`**, and **`psf/requests`**, mines real historical bug-fix/feature commits from `git log`, uses the real commit subject as the query, and evaluates against a naive keyword baseline:

| Repository | Files | Cold Scan | Mined Commits | Baseline (R@1 / R@3 / MRR) | **codelore v3.2 (R@1 / R@3 / R@5 / MRR)** | R@1 Gain | Query p50 |
| --- | ---: | ---: | ---: | :---: | :---: | ---: | ---: |
| **`pallets/flask`** | 88 | 330.8 ms | 20 real commits | 30.0% / 65.0% / 0.498 | **50.0% / 75.0% / 80.0% / 0.636** | **+20.0 pp** | **1.57 ms** |
| **`pallets/click`** | 93 | 513.7 ms | 20 real commits | 25.0% / 55.0% / 0.444 | **75.0% / 90.0% / 95.0% / 0.818** | **+50.0 pp** | **2.01 ms** |
| **`psf/requests`** | 37 | 187.0 ms | 20 real commits | 35.0% / 75.0% / 0.561 | **65.0% / 95.0% / 95.0% / 0.797** | **+30.0 pp** | **1.54 ms** |

### 2. End-to-End Local LLM Benchmarks (Ollama, RTX 4070 SUPER 12 GB)

**On code the decoder has never seen** (synthetic 68-file `astrolabe` repo, invented symbols, zero training prior):

| | Gold answers (`qwen3:8b`) | Grounding |
| --- | --- | --- |
| **codelore** | **24–25 / 25 (96%)** | **0.85–0.95** |
| Baseline (paste top files) | 3–4 / 25 (12–16%) | 0.87 |

**On 6 famous OSS repos** (`click`, `requests`, `flask`, `fastapi`, `rich`, `sqlalchemy`), codelore wins both blended score (**0.784 vs. 0.727**) and context grounding (**0.846 vs. 0.666**).

| Stage | Latency |
| --- | --- |
| Rank query (`n=100`, 68-file repo) | `4.6 ms` p50 · `6.5 ms` p95 |
| Patch throughput (`apply_patch`) | `6,151 hunks/s` (atomic, CRLF-safe) |
| Import-graph PageRank | `3.7 ms` @ 255 files |
| Semantic compression (`qwen3:0.6b`, optional) | `0.5–0.9 s/file` |
| Decoder answer (`qwen3:8b`, ~9.2 GB co-resident) | `4–13 s` streaming |

---

## Why codelore

| Capability | **codelore v3.3** | DeepWiki | CodeScene | GitNexus | Serena MCP | Repomix |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| 100% local, zero Docker / zero npm / free | **Yes** | Cloud | Paid | No (Node) | Yes | No (Node) |
| Zero per-language LSP daemon setup (+ optional `tree-sitter`) | **Yes** | Yes | Yes | Yes | No (LSP) | Yes |
| Local Vault + Bases + Spatial Canvas v3 + Barnes-Hut Graph | **Yes (offline)** | Static | Web SaaS | Graph only | No | No |
| Shared Human <-> AI Persistent Lore Memory (`codelore_lore`) | **Yes** | No | No | No | Memory | No |
| Living Wiki + Start Here + SVG Map | **Yes (0 LLM)** | Yes (LLM) | No | Partial | No | No |
| Hidden Temporal Coupling & Bus-Factor Silos | **Yes** | No | Yes | No | No | No |
| Hybrid BM25F + Polyglot PageRank (`tsconfig`/`go.mod`/`mod.rs`) | **Yes** | Cloud | No | Graph/BM25 | No | No |
| Scope-aware cross-file symbol, caller & flow tracer | **Yes** | No | No | Yes | Yes (LSP) | No |
| Interactive `pack` + Auto Secret Redaction + Lore Injection | **Yes** | No | No | No | No | Static + Secretlint |
| Deterministic Zero-LLM PR Reviewer & CI Gate (`mypy --strict`) | **Yes (free)** | No | Paid | No | No | No |
| VS Code Extension + 10-Client Auto Setup | **Yes** | No | IDE Plugin | No | Manual | No |
| 18-tool MCP server + `wrap` for any CLI | **Yes** | No | No | MCP | MCP | MCP |

---

## How It Works

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/architecture-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="assets/architecture-light.svg">
    <img src="assets/architecture-dark.svg" width="100%" alt="codelore v2.1 architecture: AST + polyglot import/call sidecar feeding BM25F, RRF embeddings, Personalized PageRank, SymbolIndex, diagnostics & flow tracer, cAST chunker, 12-tool MCP server, Observatory UI, context packer, and atomic patch engine">
  </picture>
</p>

Three complementary retrieval signals fused per query:

| Signal | Mechanism | Cost |
| --- | --- | --- |
| **BM25F + Co-Occurrence** | 5 weighted fields (path, symbols, docs/signatures, summaries, refs) with camel/snake splitting, IDF, length norm, and single-symbol co-occurrence | `~1 ms` |
| **Embedding + RRF** *(optional)* | Cosine similarity over encoder summaries fused with BM25F via Weighted Reciprocal Rank Fusion (`k=40`) | `50 ms/file` |
| **Polyglot PageRank** | Personalized PageRank (`d=0.85`, early-exit convergence) over Python/TS/JS/Go/Rust/Java/C++ imports + cross-file call graph, hub-sink degree-capped | `~3 ms` |

---

## Usage

### 1. Context packing (`codelore pack`) — Repomix, but query-ranked
```bash
# Pack the most relevant AST-chunked code for a task into an 8k-token XML bundle
codelore pack . -q "how does authentication verify JWT tokens?" --budget 8000 --format xml

# Structural PageRank overview in Markdown, written to a file
codelore pack . --budget 12000 --format md -o context.md
```

### 2. Instant symbol, caller, blast-radius, DeepWiki, temporal coupling & flow tracing
```bash
codelore find . CodeloreRouter                      # definitions with line ranges & signatures
codelore callers . apply_patch                      # every caller, import, and subclass across files
codelore impact . codelore/patch.py                 # multi-hop dependents, risk level & affected tests
codelore health .                                   # 0-100 score, circular deps, hotspots, orphans, secrets
codelore wiki . -o ARCHITECTURE.md                  # zero-LLM Living DeepWiki & onboarding guide
codelore coupling .                                 # hidden git temporal coupling & bus-factor silos
codelore trace . codelore/__main__.py ast_engine.py # shortest call/import path (or omit target for tree)
```

### 3. Standalone local AI chat, `/fix` loop & Desktop GUI
```bash
# Optional local Ollama models (or configure any OpenAI/Anthropic endpoint in codelore.toml)
ollama pull qwen3:8b           # decoder
ollama pull qwen3:0.6b         # encoder (120-word file summaries)
ollama pull nomic-embed-text   # optional embeddings

codelore init .                # one-shot warmup (AST + semantic + embeddings)
codelore chat .                # interactive REPL (/files, /find, /callers, /plan, /apply, /fix)
codelore gui                   # stdlib tkinter desktop app (zero extra deps)
```

In chat, edit-intent queries emit atomic `SEARCH/REPLACE` patches and `/fix QUERY --verify "pytest -q"` iterates edit → verify → re-index until green. Use `@path/to/file.ts` (any supported language) to pin files into the top context slot.

---

## Configuration

<details>
<summary><code>codelore.toml</code> (BYO / split local+cloud backends), provider caveats, env vars, REPL commands &amp; prompt XML</summary>

### Config file (bring your own models)

Precedence: **built-in defaults < config file < environment variables < CLI flags.**
codelore looks for `codelore.toml` (or `codelore.json`) in the workspace, or anywhere via `$CODELORE_CONFIG` / `--config PATH`.

```toml
[server]
backend  = "openai"            # "ollama" (default) | "openai" | "openai-response" | "anthropic"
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
backend  = "anthropic"
api_key  = "sk-ant-..."

[encoder_server]               # local small model for file summaries
backend  = "ollama"
base_url = "http://localhost:11434"

[model]
encoder = "qwen3:0.6b"         # summaries written locally, for free
decoder = "claude-sonnet-4-6"  # only your queries hit the cloud
embed   = "nomic-embed-text"   # falls back to encoder_server
```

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
| `/find SYMBOL` | Locate symbol definitions across the workspace |
| `/callers SYMBOL` | Find callers, subclasses, and imports of a symbol |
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
pytest                                   # 174 mocked unit, protocol & UI tests
pytest -m integration                    # requires live Ollama
python benchmarks/retrieval_benchmark.py # deterministic 40-query retrieval & chunking bench
```

```text
codelore/
├─ ast_engine.py     # Python AST + 14+ lang outlines, polyglot imports, .gitignore, schema v3
├─ symbol_index.py   # cross-file symbol table, caller lookup & multi-hop blast-radius impact
├─ router.py         # inverted BM25F + RRF + Polyglot PageRank + cAST chunking + /fix loop
├─ mcp_server.py     # zero-dependency JSON-RPC 2.0 MCP stdio server (10 tools)
├─ web_ui.py         # zero-dependency localhost HTTP API for the Observatory web UI
├─ web_ui_html.py    # self-contained offline Observatory SPA (force graph, search, pack, MCP)
├─ pack.py           # query-focused, token-budgeted context packer (XML / MD / JSON)
├─ patch.py          # SEARCH/REPLACE parser + atomic span-exact fuzzy apply (CRLF-safe)
├─ semantic.py       # 120-word prose summaries via encoder
├─ embed.py          # cosine ranking (optional, mtime-cached)
├─ repl.py           # interactive chat, slash commands, /find, /callers, /impact, /plan, /fix
├─ gui.py            # minimal terminal-styled desktop app (stdlib tkinter)
├─ llm_client.py     # Ollama / OpenAI / Anthropic / Responses clients
└─ __main__.py       # CLI: ui / mcp / setup / pack / find / callers / impact / init / chat / gui
```

---

<sub><a href="CHANGELOG.md">Changelog</a> · <a href="TESTING.md">Testing Guide</a> · <a href="https://github.com/TheDarkich/codelore/releases">Releases</a> · <a href="LICENSE">MIT License</a> © 2026 Nauan Darkhan</sub>
