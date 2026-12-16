<p align="center">
  <img src="assets/hero.png" alt="codelore v3.6.0 — The local knowledge graph for your codebase and AI agents" width="100%" />
</p>

<p align="center">
  <strong>Local codebase knowledge vault, Barnes-Hut architecture observatory, and full MCP server for AI coding agents.</strong>
</p>

<p align="center">
  <a href="https://github.com/thedarkich/codelore/actions/workflows/ci.yml"><img src="https://github.com/thedarkich/codelore/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="https://pypi.org/project/codelore-mcp/"><img src="https://img.shields.io/pypi/v/codelore-mcp?label=PyPI&color=38bdf8&labelColor=0f172a" alt="PyPI codelore-mcp" /></a>
  <img src="https://img.shields.io/badge/python-3.10%E2%80%933.14-3b82f6?style=flat&labelColor=0f172a" alt="Python 3.10–3.14" />
  <img src="https://img.shields.io/badge/mypy--strict-0%20errors-34d399?style=flat&labelColor=0f172a" alt="mypy strict 0 errors" />
  <img src="https://img.shields.io/badge/tests-206%20unit%20%2B%20Playwright%20E2E-818cf8?style=flat&labelColor=0f172a" alt="206 unit tests + Playwright E2E" />
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-94a3b8?style=flat&labelColor=0f172a" alt="MIT License" /></a>
</p>

<p align="center">
  <a href="#-quickstart">Quickstart</a> &nbsp;·&nbsp;
  <a href="#-observatory-ui">Observatory</a> &nbsp;·&nbsp;
  <a href="#-benchmarks">Benchmarks</a> &nbsp;·&nbsp;
  <a href="#-mcp-server--10-client-setup">MCP &amp; Agents</a> &nbsp;·&nbsp;
  <a href="#-architecture--pr-guard">Architecture</a> &nbsp;·&nbsp;
  <a href="#-configuration--development">Docs</a>
</p>

---

AI coding agents burn context windows grepping blind and re-discovering the same architectural gotchas every session. **codelore** turns any local repository into a fast, zero-cloud structural graph and Git-tracked knowledge vault — backed by **parallel SQLite WAL + FTS5**, **PageRank**, **Markdown Lore Notes (`.codelore/notes/`) with stale-lore detection**, and a **full MCP server** that plugs directly into Claude Code, Cursor, Codex, Windsurf, and VS Code.

## ⚡ Quickstart

```bash
# Install from PyPI (or run zero-install via `uvx codelore-mcp`)
pip install codelore-mcp

# 1. Open the interactive Observatory UI (Barnes-Hut Graph, Spatial Canvas, Live Lore Vault)
codelore ui .

# 2. Search your codebase in <10 ms or wire MCP into Claude Code, Cursor, Codex, Windsurf, VS Code…
codelore search "pagerank routing"
codelore setup claude --toolset core --write

# 3. Install a pre-push AST-diff PR guard, review changes, or keep SQLite FTS5 live with watch mode
codelore install-hooks
codelore review --strict
codelore watch .
```

> **Zero-Install MCP (`uvx`) & Prebuilt Artifacts:** Run `uvx codelore-mcp --toolset core` directly in any MCP client, or grab the `.whl` / native VS Code extension (`codelore-vscode.vsix`) from [**GitHub Releases**](https://github.com/thedarkich/codelore/releases).

<p align="center">
  <img src="assets/demo.gif" alt="codelore v3.5.0 — 16-second product tour: install, search, MCP setup, Global Graph, Git-tracked Lore, Spatial Canvas, PR review & watch mode" width="100%" />
  <br />
  <sub><b>16-Second Product Tour</b> — From <code>pip install codelore-mcp</code> and MCP wiring to Barnes-Hut Graph, Git-tracked Lore Notes, Spatial Canvas v3, and <code>codelore review --strict</code>.</sub>
</p>

---

## 🔭 Observatory UI

Run `codelore ui .` to explore your codebase visually with zero build step and zero external servers.

<p align="center">
  <img src="assets/observatory-graph-forces.png" alt="codelore Observatory — Barnes-Hut Global Graph with radial constellation layout" width="100%" />
  <br />
  <sub><b>Barnes-Hut Global Graph</b> — O(N log N) quadtree physics, PageRank node sizing, smart label collision avoidance, and live 1-hop / 2-hop focus.</sub>
</p>

<table>
  <tr>
    <td width="50%" valign="top">
      <img src="assets/observatory-ui.png" alt="Live Markdown Lore Notes and Wikilinks" width="100%" />
      <br />
      <strong>Live Markdown Lore &amp; <code>[[Wikilinks]]</code></strong><br />
      <sub>Git-shared architectural invariants rendered live with Ice-Sapphire wikilinks, one-click <b>Copy Prompt</b>, backlinks, and affected tests.</sub>
    </td>
    <td width="50%" valign="top">
      <img src="assets/observatory-canvas.png" alt="Spatial Canvas v3 JSON Canvas 1.0" width="100%" />
      <br />
      <strong>Spatial Canvas v3 (JSON Canvas 1.0)</strong><br />
      <sub>Infinite architectural whiteboard with auto-swimlanes, Bezier dependency edges, minimap, and standard <code>.canvas</code> export.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="assets/observatory-bases.png" alt="Codebase Bases Table" width="100%" />
      <br />
      <strong>Codebase Bases &amp; Filterable Tables</strong><br />
      <sub>Sort and filter every module by PageRank centrality, symbol density, git churn, ownership, and architectural health grade.</sub>
    </td>
    <td width="50%" valign="top">
      <img src="assets/observatory-light.png" alt="Adaptive Light Theme and Multi-Layout Views" width="100%" />
      <br />
      <strong>Adaptive Light &amp; Dark Themes</strong><br />
      <sub>Instant theme switching alongside Layered DAG, Radial Rings, Squarified Treemap, and Live Git Diff Heatmap modes.</sub>
    </td>
  </tr>
</table>

<details>
<summary><strong>More Observatory Views</strong> — Health Audit, Layered DAG, Flow Tracer, Prompt Pack &amp; Auto-Wiki</summary>
<br />
<table>
  <tr>
    <td width="50%" valign="top">
      <img src="assets/observatory-health.png" alt="Architecture Health Diagnostics" width="100%" />
      <sub><b>Health &amp; Secret Guard</b> — Circular imports, dead symbols, god files, and regex secret scanning.</sub>
    </td>
    <td width="50%" valign="top">
      <img src="assets/observatory-layered.png" alt="Layered DAG Architecture" width="100%" />
      <sub><b>Layered DAG View</b> — Automatic topological tiering from entrypoints down to core engines.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="assets/observatory-trace.png" alt="Execution Flow Tracer" width="100%" />
      <sub><b>Execution Flow Tracer</b> — Trace call-graph paths between any two files or symbols.</sub>
    </td>
    <td width="50%" valign="top">
      <img src="assets/observatory-pack.png" alt="Token-Budgeted Prompt Pack" width="100%" />
      <sub><b>Prompt Pack Builder</b> — Token-budgeted cAST context bundles ready for any LLM.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="assets/observatory-wiki.png" alt="Auto-Generated DeepWiki" width="100%" />
      <sub><b>Zero-LLM Auto-Wiki</b> — Instant module summaries, API maps, and portable Vault export (<code>codelore export-vault</code>).</sub>
    </td>
    <td width="50%" valign="top">
      <img src="assets/observatory-treemap.png" alt="Squarified Treemap" width="100%" />
      <sub><b>Squarified Treemap</b> — Visualize repository footprint, complexity hotspots, and package boundaries.</sub>
    </td>
  </tr>
</table>
</details>

---

## ✨ What Makes codelore Different

<table>
  <tr>
    <td width="33.3%" valign="top">
      <h4>⚡ Parallel SQLite WAL + FTS5</h4>
      Multi-core <code>ThreadPoolExecutor</code> scanning with incremental <code>mtime</code> + SHA-256 skipping. Sub-10 ms FTS5 BM25 search at 2,002 files — zero daemons, zero vector databases.
    </td>
    <td width="33.3%" valign="top">
      <h4>🧠 Git-Tracked Lore &amp; Staleness</h4>
      Write invariants in Observatory or via <code>codelore_lore</code>. Saved as one Markdown file per source under <code>.codelore/notes/&lt;path&gt;.md</code> with SHA-256 fingerprints so stale notes get flagged in PR reviews.
    </td>
    <td width="33.3%" valign="top">
      <h4>🔌 Full MCP Protocol Server</h4>
      Exposes <b>18 tools</b> (or lean <code>--toolset core</code> with 8 surgical tools, ~58% fewer schema tokens), <b>3 MCP Resources</b> (<code>codelore://map</code>, <code>lore</code>, <code>health</code>), and <b>3 MCP Prompts</b>.
    </td>
  </tr>
  <tr>
    <td width="33.3%" valign="top">
      <h4>🛡️ AST-Diff PR Risk Guard</h4>
      <code>codelore review</code> diffs symbols against any git ref, flags breaking signatures, computes blast radius &amp; affected tests, and gates CI with <code>--strict</code>.
    </td>
    <td width="33.3%" valign="top">
      <h4>📦 Nested Monorepo Support</h4>
      Auto-resolves nested <code>tsconfig.json</code>, <code>package.json</code>, <code>go.mod</code>, and Python packages for cross-workspace import graphs and scoped navigation.
    </td>
    <td width="33.3%" valign="top">
      <h4>🔒 Local-First &amp; Hardened UI</h4>
      Zero cloud API keys. Observatory enforces strict localhost <code>Host</code>, <code>Origin</code>, and per-session <code>X-Codelore-Token</code> checks against DNS rebinding and CSRF. Optional <code>tree-sitter</code> CST for TS, JS, Go, Rust, Java &amp; C++.
    </td>
  </tr>
</table>

---

## 📊 Benchmarks

Every number below is measured locally and verified in CI (Run #105, **16/16 green** across Ubuntu, macOS, and Windows) — **zero synthetic queries** on real open-source commit histories.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/benchmark-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="assets/benchmark-light.svg" />
    <img src="assets/benchmark-dark.svg" alt="codelore v3.3.0 Verified Benchmarks — Real OSS Commit Localization & Parallel SQLite WAL + FTS5 Scale" width="100%" />
  </picture>
</p>

### Real OSS Commit Localization & Token Savings (`benchmarks/oss_benchmark.py`)

Commit messages mined directly from `git log` (100 real commits across 5 OSS repos — **zero synthetic queries**) compared head-to-head against Token Grep, Okapi Raw-Text BM25, and PageRank-Only RepoMap, plus measured cAST context token reduction:

| Repository | Files | Commits | Grep R@1 | Raw BM25 R@1 | RepoMap PR R@1 | **codelore R@1 / R@3 / R@5 / MRR** | **p50** | **Token Savings** |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`pallets/click`** | 93 | 20 | 25.0% | 40.0% | 0.0% | **75.0% / 90.0% / 95.0% / 0.818** | **2.4 ms** | **96.7%** |
| **`pallets/werkzeug`** | 145 | 20 | 35.0% | 45.0% | 0.0% | **75.0% / 80.0% / 85.0% / 0.800** | **3.7 ms** | **98.3%** |
| **`psf/requests`** | 37 | 20 | 35.0% | 70.0% | 0.0% | **65.0% / 95.0% / 95.0% / 0.797** | **1.9 ms** | **93.6%** |
| **`pytest-dev/pytest`** | 284 | 20 | 75.0% | 60.0% | 5.0% | **55.0% / 75.0% / 85.0% / 0.683** | **8.6 ms** | **99.2%** |
| **`pallets/flask`** | 88 | 20 | 30.0% | 45.0% | 0.0% | **45.0% / 75.0% / 80.0% / 0.620** | **2.0 ms** | **95.8%** |

### Parallel SQLite WAL + FTS5 Scale (`benchmarks/scale_benchmark.py`)

| Repo Size | Dependency Edges | Cold Index | 1-File Incremental Rescan | Import Graph | **FTS5 Search p50** | **Search p95** |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **502 files** | 497 | 454 ms | 34.2 ms | 2.9 ms | **5.97 ms** | 12.1 ms |
| **2,002 files** | 1,997 | 1.77 s | 112.7 ms | 12.7 ms | **9.23 ms** | 25.5 ms |
| **5,002 files** | 4,997 | 5.15 s | 274.2 ms | 42.8 ms | **32.89 ms** | 50.1 ms |
| **10,002 files** | 9,997 | 19.1 s | 830.5 ms | 134.8 ms | **38.33 ms** | 121.3 ms |
| **20,002 files** | 19,997 | 39.5 s | 1.15 s | 424.5 ms | **63.13 ms** | 223.3 ms |

<details>
<summary><strong>Additional Benchmarks &amp; Reproduction Commands</strong> — 40-Query Retrieval Suite &amp; Optional Local LLM Routing</summary>

#### 40-Query Deterministic Retrieval Suite (`benchmarks/retrieval_benchmark.py`)

| Metric | Result | Notes |
| :--- | :---: | :--- |
| **Recall@1** | **97.5%** | Top-1 target file accuracy across 40 codebase queries |
| **Recall@3** | **100.0%** | Zero misses within top 3 candidates |
| **MRR** | **0.9834** | Deterministic BM25 + PageRank + Symbol RRF |
| **Median Latency** | **1.9 ms** | Pure Python + SQLite WAL, zero cloud calls |
| **cAST Token Savings** | **95%** | Structural signature &amp; relevant-symbol packing vs. raw files |

```bash
# Reproduce every benchmark locally
python benchmarks/oss_benchmark.py
python benchmarks/scale_benchmark.py
python benchmarks/retrieval_benchmark.py
```

</details>

---

## 🔌 MCP Server & 10-Client Setup

Configure any major AI coding client in one command. Add `--toolset core` to expose the **8 highest-signal tools** (cutting MCP schema token overhead by ~60%) or omit it for the full **18-tool** catalog.

| Client | One-Command Auto-Setup |
| :--- | :--- |
| **Claude Code** | `codelore setup claude --toolset core --write` |
| **Cursor** | `codelore setup cursor --toolset core --write` |
| **OpenAI Codex CLI** | `codelore setup codex --toolset core --write` |
| **Windsurf** | `codelore setup windsurf --toolset core --write` |
| **VS Code (Copilot / MCP)** | `codelore setup vscode --toolset core --write` |
| **Cline / Zed / Gemini CLI / OpenCode / Antigravity** | `codelore setup <client> --toolset core --write` (or `codelore setup detect`) |

<details>
<summary><strong>Full MCP Reference</strong> — 18 Tools (8 Core), 3 Resources, 3 Prompts &amp; Manual Config</summary>

#### Core Toolset (`--toolset core` — 8 Surgical Tools)
| Tool | Purpose |
| :--- | :--- |
| `codelore_search` | Hybrid FTS5 BM25F + PageRank + Lore ranked file retrieval |
| `codelore_map` | PageRank-prioritized structural symbol map across all languages |
| `codelore_symbol` | Locate class, function, method, or variable definitions |
| `codelore_callers` | Find callers, subclasses, imports, and cross-file references |
| `codelore_read_chunks` | Read AST-boundary-complete code chunks targeted to a query/symbol |
| `codelore_impact` | Multi-hop blast-radius impact analysis &amp; affected tests |
| `codelore_lore` | List, read, or write Git-tracked Markdown Lore Notes (`.codelore/notes/`) |
| `codelore_patch` | Atomically apply SEARCH/REPLACE patch hunks with fuzzy alignment |

#### Extended Toolset (10 Additional Tools)
`codelore_deps`, `codelore_pack`, `codelore_diff_context`, `codelore_health`, `codelore_trace`, `codelore_wiki`, `codelore_coupling`, `codelore_pr_report`, `codelore_review`, `codelore_export_vault`.

#### MCP Resources &amp; Prompts
- **Resources:** `codelore://map` (ranked repo map) · `codelore://lore` (Git-tracked Lore Notes + staleness JSON) · `codelore://health` (architecture diagnostics JSON)
- **Prompts:** `investigate_bug` · `pre_pr_review` · `onboard_repo`

#### Manual MCP JSON Entry (`uvx` or installed `codelore`)
```json
{
  "mcpServers": {
    "codelore": {
      "command": "uvx",
      "args": ["codelore-mcp", "--toolset", "core"]
    }
  }
}
```

</details>

---

## 🏗️ Architecture & PR Guard

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/architecture-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="assets/architecture-light.svg" />
    <img src="assets/architecture-dark.svg" alt="codelore v3.3.0 System Architecture — Parallel Ingestion, Local SQLite WAL + FTS5, Intelligence Core, Developer Surfaces" width="100%" />
  </picture>
</p>

### AST-Diff PR Risk Gate in GitHub Actions

Run deterministic blast-radius and risk gating on every pull request in under 2 seconds — no API keys needed:

```yaml
name: Codelore PR Guard
on: [pull_request]

jobs:
  pr-guard:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install codelore-mcp
      - run: codelore review --base origin/${{ github.base_ref }} --strict
```

### How codelore Compares

| Capability | **codelore v3.5** | Aider RepoMap | Repomix | Cloud IDE Indexing |
| :--- | :---: | :---: | :---: | :---: |
| **100% Local & Offline (Zero Cloud / Vector DB)** | ✅ | ✅ | ✅ | ❌ |
| **Parallel SQLite WAL + FTS5 Incremental Store** | ✅ | ❌ | ❌ | Cloud |
| **Git-Shared Human ↔ AI Lore Vault (`[[wikilinks]]`)** | ✅ | ❌ | ❌ | ❌ |
| **Interactive Barnes-Hut Observatory & Spatial Canvas** | ✅ | ❌ | ❌ | ❌ |
| **Full MCP Server (Tools + Resources + Prompts)** | ✅ | ❌ | Partial | IDE-locked |
| **Deterministic AST-Diff PR Guard & CI Gate** | ✅ | ❌ | ❌ | ❌ |

---

## ⚙️ Configuration & Development

<details>
<summary><strong><code>codelore.toml</code> Config, CLI Reference &amp; Package Layout</strong></summary>

#### `codelore.toml` (Optional — Zero Config by Default)
```toml
# Optional local Ollama or OpenAI-compatible backend (codelore works 100% deterministically without an LLM)
backend = "ollama"
base_url = "http://localhost:11434"
encoder_model = "qwen2.5-coder:3b"
decoder_model = "qwen2.5-coder:7b"
offline = true
```

#### Key CLI Commands
```bash
codelore --version                                   # Print installed codelore version
codelore ui .                                        # Launch hardened Observatory Web UI
codelore watch .                                     # Continuously refresh SQLite WAL + FTS5 on edits
codelore search "pagerank routing"                   # Hybrid SQLite FTS5 + PageRank search
codelore find . CodeloreRouter                       # Locate symbol definitions across languages
codelore pack . -q "pagerank routing" --budget 4000  # Token-budgeted cAST context pack
codelore review --base main --strict                 # AST-diff blast radius, breaking sigs & stale lore
codelore health .                                    # Circular deps, dead code & secret guard audit
codelore export-vault . -o ./vault                   # Export portable Markdown + JSON Canvas vault
codelore chat .                                      # Interactive local codebase REPL
```

#### Repository Layout (`v3.6.0` — 22 Strict-Typed Modules)
```text
codelore/
├── ast_engine.py       # Parallel AST + optional tree-sitter CST indexer
├── storage.py          # Zero-daemon SQLite WAL + FTS5 incremental store
├── router.py           # Hybrid RRF retrieval (BM25 + PageRank + PPR + Lore)
├── symbol_index.py     # Cross-file symbol table, callers & call graphs
├── vault.py            # Git-tracked .codelore/notes/<path>.md Lore Vault & staleness
├── review.py           # AST-diff PR risk scoring, breaking sigs & stale-lore checks
├── diagnostics.py      # Circular deps, dead code, git hotspots & secret guard
├── mcp_server.py       # Full MCP server (18 tools, 3 resources, 3 prompts)
├── integrations.py     # 10-client auto-setup, vault export & Git review hooks
├── web_ui.py           # Hardened localhost Observatory server (Host/Origin/Token)
├── static/             # Modular Observatory frontend (graph, canvas, editor, bases)
└── pack.py / repl.py   # Token-budgeted prompt packer & interactive CLI REPL
Dockerfile / glama.json # Containerized MCP image & Glama registry metadata
server.json             # Official Model Context Protocol Registry manifest
vscode-extension/       # Native VS Code sidebar & inline Lore extension (.vsix)
tests/                  # 206 unit tests + tree-sitter CST + Playwright Chromium E2E
benchmarks/             # Real OSS commit localization & 5,002-file scale suite
```

#### Local Verification
```bash
pip install -e ".[dev,treesitter]"
ruff check codelore tests
mypy --strict codelore
pytest tests/ -q
```

</details>

---

<p align="center">
  <sub>Built by <a href="https://github.com/thedarkich">Nauan Darkhan</a> &nbsp;·&nbsp; <a href="https://pypi.org/project/codelore-mcp/">PyPI codelore-mcp</a> &nbsp;·&nbsp; <a href="CONTRIBUTING.md">Contributing</a> &nbsp;·&nbsp; <a href="LICENSE">MIT License</a></sub>
</p>
