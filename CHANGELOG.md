# Changelog

All notable changes to this project will be documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [3.6.0] - 2026-12-16

### Added

- **Containerized MCP & Glama Introspection (`Dockerfile`, `.dockerignore`, `glama.json`)** —
  - Added a minimal non-root `python:3.12-slim` container (`ENTRYPOINT ["codelore-mcp"]`, `CMD ["--toolset", "core"]`) and `glama.json` for zero-friction Docker MCP usage and Glama / `awesome-mcp-servers` verification.
- **Multi-Baseline 5-Repo OSS Benchmark + Measured Context Token Savings (`benchmarks/oss_benchmark.py`, `.github/workflows/ci.yml`)** —
  - Expanded the CI OSS benchmark to 5 real repositories (`flask`, `click`, `requests`, `werkzeug`, `pytest` — 100 mined Git commits) comparing **Token Grep**, **Okapi Raw-Text BM25**, **PageRank-Only RepoMap**, and **codelore Full Hybrid** alongside measured context token reduction.
- **Cleaner CLI `--help`, CI Coverage & Contributor Templates (`codelore/__main__.py`, `.github/`)** —
  - Suppressed deprecated/low-level commands (`gui`, `semantic`, `show`, `semantic-show`, `pr-report`, `wrap`, `install-ci`) from top-level `codelore --help` while preserving 100% backward compatibility.
  - Added `pytest-cov` coverage reporting in CI plus `.github/ISSUE_TEMPLATE/` and `.github/PULL_REQUEST_TEMPLATE.md`.

## [3.5.0] - 2026-12-13

### Added

- **Standalone Live File Watcher (`codelore watch`, `codelore/ast_engine.py`, `codelore/__main__.py`)** —
  - Added `codelore watch [workspace] [--interval 1.0] [--max-cycles N] [--quiet]` (and `uvx codelore-mcp watch .`) for continuous, zero-dependency background incremental re-indexing of SQLite WAL + FTS5 outside the Observatory UI.
- **20,002-File Polyglot Monorepo Scale Verification (`benchmarks/scale_benchmark.py`)** —
  - Verified pure-Python SQLite WAL + FTS5 search scaling up to **20,002 files (19,997 edges)**: `38.33 ms` search p50 at 10,002 files and `63.13 ms` search p50 at 20,002 files (zero daemons, zero vector DBs).
- **Animated Product Demo (`assets/demo.gif`)** —
  - Added a 16-second animated walkthrough covering install, `<10 ms` search, MCP wiring, Barnes-Hut Global Graph, Git-tracked `.codelore/notes/`, Spatial Canvas v3, `codelore review --strict`, and `codelore watch`.

## [3.4.0] - 2026-12-12

### Added

- **Git-Tracked Markdown Lore Vault + Stale-Lore Detection (`codelore/vault.py`, `codelore/review.py`)** —
  - Moved persistent Human <-> AI Lore Notes out of gitignored `.codelore_cache/vault.json` into per-file Git-tracked Markdown files under **`.codelore/notes/<relpath>.md`** (with YAML frontmatter: `path`, `source_sha`, `updated_at`) and **`.codelore/bookmarks.json`**, so architectural invariants are committed, diffed, and reviewed in PRs.
  - Added one-shot transparent auto-migration from legacy `.codelore_cache/vault.json` and strict workspace path-traversal guards.
  - Added deterministic **stale-lore detection** (`check_lore_staleness`, `codelore lore list` `[STALE]` indicator, and `stale_lore` findings inside `codelore review`) that flags notes whenever the underlying source file's SHA-256 fingerprint changes or the file is deleted.
- **Observatory UI Security Hardening (`codelore/web_ui.py`, `codelore/static/*`)** —
  - Defends `codelore ui` against **DNS rebinding** (validating `Host` headers strictly against localhost/bound host on every request) and **CSRF / cross-origin prompt injection** (validating `Origin` headers + requiring a per-server random `X-Codelore-Token` header on all `POST` write endpoints, automatically injected via `<meta name="codelore-token">`).
  - Added `X-Content-Type-Options: nosniff` and `Referrer-Policy: no-referrer` response headers.
- **`uvx codelore-mcp` Entry Point & Essential CLI Ergonomics (`pyproject.toml`, `codelore/__main__.py`)** —
  - Added the `codelore-mcp` console script (`uvx codelore-mcp` starts the MCP stdio server directly; `uvx codelore-mcp ui .` / `search` / `--version` delegates cleanly to the full CLI).
  - Added `codelore --version` / `-V` and first-class `codelore search <query> [workspace]` CLI command.
- **Pure Vault Naming + MCP Registry Manifest (`server.json`, `CONTRIBUTING.md`)** —
  - Standardized vault export naming (`export-vault`, `codelore_export_vault`, `POST /api/export-vault`, `export_vault`, `.codelore_vault`) while keeping backward-compatible aliases (`export-obsidian`, `codelore_export_obsidian`, `/api/export-obsidian`, `export_obsidian_vault`).
  - Added official Model Context Protocol Registry `server.json` (`io.github.thedarkich/codelore`) and `CONTRIBUTING.md`.

## [3.3.0] - 2026-12-12

### Added

- **SQLite FTS5 Compiled-C Search + Config/Error-Literal Indexing (`codelore/storage.py`, `codelore/ast_engine.py`, `codelore/router.py`)** —
  - Added an incremental `fts_files` SQLite FTS5 virtual table synced atomically inside `apply_delta()` WAL transactions, pre-filtering large (>1,200-file) workspaces in compiled C before fine-grained BM25F + PageRank scoring.
  - Extracted uppercase config keys (`SESSION_COOKIE_DOMAIN`, `SERVER_NAME`), raised exception classes, and error strings into `skeleton["literals"]` and weighted them in BM25F to boost real-world bug localization.
- **Nested Monorepo Config Resolution (`codelore/router.py`)** —
  - Resolves every TypeScript/JavaScript and Go file against its **nearest ancestor `tsconfig.json` / `jsconfig.json` / `go.mod`** (supporting Turborepo, pnpm, Nx, and multi-module Go monorepos where multiple packages define their own `@/*` aliases).
- **AST-Diff Breaking-Signature Detector & Local Git Hooks (`codelore/review.py`, `codelore/integrations.py`, `codelore install-hooks`)** —
  - Compares base-ref AST skeletons against working-tree skeletons in `codelore review` to deterministically flag **deleted public symbols**, **added required parameters**, and **removed/renamed parameters** that break untouched cross-file callers (`CRITICAL` / `BLOCK` verdict).
  - Added `codelore install-hooks` to install a local `.git/hooks/pre-push` or `pre-commit` zero-LLM review guard.
- **Full MCP Spec Compliance: Resources & Prompts (`codelore/mcp_server.py`)** —
  - Advertises `resources` & `prompts` capabilities alongside `tools`, exposing `codelore://map`, `codelore://lore`, `codelore://health` via `resources/list` + `resources/read` and native slash prompts (`investigate_bug`, `pre_pr_review`, `onboard_repo`) via `prompts/list` + `prompts/get`.
- **Live Git-Diff Blast Overlay + Shareable Standalone HTML Report (`codelore/static/*`, `codelore export-report`)** —
  - Added **Git Diff Blast** overlay on the Global Graph lighting up modified files (crimson), direct 1-hop dependents (amber), and impacted tests (emerald).
  - Added `codelore export-report` to generate a single-file, zero-dependency interactive HTML architecture & health report shareable in PRs, Slack, or Confluence.

## [3.2.0] - 2026-12-12

### Added

- **14×–23× Faster Parallel Cold Scan + Profile-Guided BM25F & PageRank Acceleration (`codelore/ast_engine.py`, `codelore/router.py`)** —
  - Parallelized `ASTEngine.scan()` file I/O & parsing via stdlib `ThreadPoolExecutor` (single-threaded SQLite WAL batch commit for zero lock contention):
    - **502 files:** `235.7 ms` cold scan (`6.9×` faster), `33.2 ms` 1-file rescan, `5.95 ms` search p50.
    - **2,002 files:** `1,083.8 ms` cold scan (`23.2×` faster vs v2.6), `112.1 ms` 1-file rescan, `20.87 ms` search p50.
    - **5,002 files:** `4,692.2 ms` cold scan (`13.9×` faster vs v3.1), `289.1 ms` 1-file rescan, `36.1 ms` import graph.
  - Pre-stemmed & pre-IDF'd query terms once per query in `_BM25FIndex.prepare_query()` (eliminating `O(N*Q)` redundant stemming) and accelerated `_pagerank()` with pre-scaled active edges and C-level `operator.sub` delta checks.
- **Aliased Imports, 2-Hop Barrel Re-Exports & MCP Disk Auto-Freshness (`codelore/ast_engine.py`, `codelore/symbol_index.py`, `codelore/mcp_server.py`)** —
  - Resolves `import { verifyJwt as checkToken } from './lib'` and `export { verifyJwt } from './auth'` / `export * from './auth'` so aliased calls and barrel-reexported callers resolve to the real defining file with `confidence="high"`.
  - Added debounced disk auto-freshness (2.0s) in `MCPServer._ensure_index()` so external edits made by Claude Code, Cursor, or editors are picked up automatically on the next MCP tool call via incremental SQLite WAL.
- **Real-World OSS Git-Commit Localization Benchmark + CI Job (`benchmarks/oss_benchmark.py`, `.github/workflows/ci.yml`)** —
  - Objective SWE-bench-style evaluator mining real historical commits from `pallets/flask`, `pallets/click`, and `psf/requests` (zero hand-crafted queries) comparing `codelore` against a naive token-overlap baseline on every CI run.
- **Observatory UI v3.2 Polish + Expanded Playwright E2E Suite (`codelore/static/app.js`, `tests/test_ui_e2e.py`)** —
  - Added 1-click **Copy Prompt** button in the file document header (emits grounded prompt with AST symbols, blast radius & Lore Note).
  - Expanded headless Chromium Playwright E2E CI to also verify Split-Right Dual Pane, `Ctrl+K` Command Palette, and live `/api/poll` auto-sync when new files appear on disk.

## [3.1.0] - 2026-12-12

### Added

- **Zero-Dependency SQLite WAL Sidecar Storage (`codelore/storage.py`, `codelore/ast_engine.py`)** —
  migrated primary AST sidecar persistence to stdlib `sqlite3` in WAL mode (`.codelore_cache/ast_cache.sqlite`) with lightweight header queries (zero JSON deserialization for untouched files) and single-row incremental upserts, plus automatic legacy `ast_cache.json` sync/mirroring for small repos (`<= 250` files):
  - **502 files:** `33.7 ms` 1-file incremental rescan (`2.3×` faster than v3.0), `2.2 ms` import graph.
  - **2,002 files:** `113.4 ms` 1-file incremental rescan (`4.2×` faster than v2.6), `10.4 ms` import graph.
  - **5,002 files:** `282.7 ms` 1-file incremental rescan, `39.1 ms` import graph, `68.3 ms` search p50.
- **Revision-Cached `SymbolIndex` & `import_graph` (`codelore/mcp_server.py`, `codelore/web_ui.py`)** —
  caches `SymbolIndex` and `import_graph` in memory keyed by `ASTEngine.cache_revision()`, eliminating repeated full-index rebuilds across MCP and Observatory API calls.
- **Complete Multi-Language `tree-sitter` CST Extractor + Dedicated CI Job (`codelore/ast_engine.py`, `tests/test_treesitter.py`, `.github/workflows/ci.yml`)** —
  fixed UTF-8 byte-offset slicing, added TS/JS arrow functions (`variable_declarator -> arrow_function`), Go `type_spec`, C/C++ declarators, parameter signatures, and CST call expressions (`call_expression`), verified live in CI with `pip install -e ".[dev,treesitter]"`.
- **Lean MCP Toolset Profiles (`--toolset core|full`)** —
  `codelore mcp --toolset core` and `codelore setup <client> --toolset core` expose **8 surgical core tools** (`map`, `search`, `symbol`, `callers`, `read_chunks`, `impact`, `lore`, `patch`) saving ~58% MCP tool-schema context tokens per LLM turn, alongside `--toolset full` (all 18 tools). Marked legacy Tkinter `codelore gui` as deprecated in favor of `codelore ui`.
- **Split Static Frontend Assets + Headless Chromium Playwright E2E CI (`codelore/static/*`, `tests/test_ui_e2e.py`, `.github/workflows/ci.yml`)** —
  extracted the monolithic `web_ui_html.py` string into maintainable `codelore/static/{index.html,app.css,app.js}` package files (checked via `node --check` and verified inside built wheels), and added a dedicated Playwright Chromium E2E CI job testing Global Graph, Spatial Canvas v3 Undo/Redo, Vault Bases, and persistent Lore Notes with zero console/page errors.
- **Installable VS Code `.vsix` Release Packaging (`.github/workflows/release.yml`)** —
  release workflow now packages a real installable `codelore-vscode.vsix` via `@vscode/vsce` alongside the verified Python wheel and sdist.

## [3.0.0] - 2026-12-12

### Added

- **Shared Human <-> AI Lore Memory Loop (`codelore/vault.py`, MCP #18 `codelore_lore`, `codelore lore` CLI)** —
  bridges human engineering notes in `.codelore_cache/vault.json` directly into every AI coding workflow:
  - Exposed **MCP Tool #18 (`codelore_lore`)** with `list`, `get`, `set`, and `delete` actions so AI agents can read and persist module invariants alongside engineers.
  - Automatically injects saved Lore Notes into `codelore_search` hits (`lore_note`) and `codelore pack` outputs (`<lore_note>` in XML, `> **Lore note:**` in Markdown, `"lore_note"` in JSON).
  - Added `codelore lore [list|get|set|delete]` CLI subcommand.
- **Real Polyglot Alias, Barrel & Optional `tree-sitter` Engine (`codelore/router.py`, `codelore/ast_engine.py`)** —
  - Resolves **`tsconfig.json` / `jsconfig.json`** JSONC `compilerOptions.paths` (`@/*`, `@ui/*`) + `baseUrl`, TypeScript/JavaScript **`index.ts` barrels**, **`go.mod`** module prefixes, and **Rust `mod.rs`** crate submodules.
  - Extracts modern TS/JS **`export const fn = (...) =>`** arrow functions and automatically upgrades polyglot CST parsing when optional `pip install "codelore[treesitter]"` (`tree-sitter-language-pack`) is installed — zero overhead when absent.
- **Scope-Aware Caller Disambiguation (`codelore/symbol_index.py`, `codelore/review.py`, `codelore_callers`)** —
  - `CallerRef` now carries `confidence` (`high` / `medium` / `low`); `find_callers(..., defined_in=..., import_graph=..., exclude_ambiguous=True)` ranks import-connected and qualified callers `"high"` and filters unrelated same-name collisions (`User.save` vs `Order.save`) out of Pre-PR reviews.
- **Barnes-Hut Quadtree `O(n log n)` Global Graph + Single-Read `racy-git` Scanner + 2,000-File Scale Benchmark** —
  - Replaced `O(n²)` force repulsion in Global Graph (`codelore/web_ui_html.py`) with a zero-dep **Barnes-Hut Quadtree (`theta = 0.72`)** and priority-ordered **spatial label collision culling** + debounced `/api/poll?debounce=1`.
  - Upgraded `ASTEngine.scan()` to single-read bytes + `racy-git` `(mtime_ns, size)` fast-path — cutting 2,002-file cold scan latency by **2×** (`25.1s -> 12.3s`) and 1-file incremental rescan by **3×** (`480 ms -> 166.9 ms`, `76.3 ms` @ 502 files) as verified by `benchmarks/scale_benchmark.py`.
- **Blocking `mypy --strict` CI & Automated Release Pipeline (`.github/workflows/ci.yml`, `.github/workflows/release.yml`)** —
  - Resolved all strict type errors across `codelore/` (including a `Path(ws)` runtime bug in `codelore export-obsidian`) and removed `|| true` so `mypy codelore` is now a **hard CI merge gate**.
  - Added `.github/workflows/release.yml` to build, `twine check`, attach wheels/sdist/VS Code bundle to GitHub Releases, and support PyPI OIDC Trusted Publishing.

## [2.6.0] - 2026-12-12

### Added

- **Next-Gen Interactive Spatial Canvas v3 (`Canvas` tab + `codelore/integrations.py`)**:
  - **4-Side Magnetic Drag-to-Connect Ports** (`top`, `right`, `bottom`, `left`) with live dashed Bezier rubber-band wire preview and automatic optimal port routing (`bottom->top` for intra-column links, `right->left` across architectural tiers).
  - **Auto-Grouped Architectural Columns** (`Entrypoints & Surface`, `Orchestration & Analysis`, `Core Engines & Data`) with **Group-Carries-Children** dragging.
  - **`Shift+Drag` Rubber-Band Multi-Select Marquee + Multi-Card Drag + `22px` Magnetic Grid Snap** + Floating Selection Action Bar (`+ Neighbors`, `Group`, `Color`, `Delete`).
  - **50-Step Undo / Redo Stack (`Ctrl+Z` / `Ctrl+Shift+Z` / `Ctrl+Y`)**, **Double-Click Edge Label Editing** (JSON Canvas 1.0 `label` spec), and **Live Interactive Minimap** (bottom-left).
  - **Drag-and-Drop Files from Left Explorer Sidebar Straight onto Canvas** with automatic import-edge wiring, plus **Right-Click Context Menu** (`Expand Connected Neighbors`, `Open Split Right`, `Wrap Selected in Group`, `Duplicate`, `Delete`) and double-click empty-canvas Quick-Add menu.
- **Next-Gen Global Graph & Code Document Interactions**:
  - Global Graph adds **Right-Click Node Context Menu**, **Pinned Dragged Nodes**, smooth **Camera Fly-To** easing, and 1-click **`All` / `1-hop` / `2-hop` Ego-Graph Filter**.
  - Code Document view adds **Line-Numbered Click-to-IDE Jump**, **In-File Live Line Filter**, **Live-Preview Markdown Lore Notes** (click to edit, `Ctrl+Enter` to save, inline bold/code/`[[wikilinks]]`), **Drag-to-Reorder Workspace Tabs + Middle-Click Close**, and a **`?` Keyboard & Canvas Shortcuts Guide**.
  - Added `codelore export-vault` CLI alias alongside `codelore export-obsidian`.

## [2.5.0] - 2026-12-12

### Added

- **Deterministic Zero-LLM Pre-PR Code Reviewer (`codelore/review.py`, `codelore review`, MCP #16 `codelore_review`, `PR Review` tab)** —
  inspects unified `git diff` hunks in milliseconds with zero LLM calls:
  - Flags **newly added secrets** on exact `+` diff lines.
  - Flags **missing CodeScene temporal co-change partners** (*"you edited `billing.py` without `receipt.py`"*).
  - Flags **modified public API symbols with untouched cross-file callers** and **high-impact production edits missing test updates**.
  - Suggests **human reviewers** from git ownership history, computes diff size (`XS`–`XL`) & verdict (`APPROVE` / `REVIEW_CAREFULLY` / `BLOCK`), and emits copy-ready GitHub PR Review Markdown.
- **Native Obsidian Vault Exporter (`codelore export-obsidian`, MCP #17 `codelore_export_obsidian`, 1-click UI button)** —
  exports any repository into a genuine Obsidian Desktop Vault folder (`Home.md` Map of Content, `Architecture.canvas` JSON Canvas 1.0, and per-file `.md` notes with full YAML frontmatter, AST symbols, `[[wikilinks]]`, backlinks, and saved Lore Notes).
- **Obsidian Bases Property Database (`Bases` ribbon tab + `/api/bases`)** —
  sortable, filterable database table across every file (`Tier`, `Lines`, `Symbols`, `Backlinks`, `Hotspot Risk`, `Bus Factor`, `Lore Note`) with 7 saved views (`All`, `Hotspots`, `Entrypoints`, `Bus=1 Silos`, `Orphans`, `Bookmarked`, `With Notes`), bulk checkbox actions (`Pack Selected`, `Add to Canvas`), and 1-click CSV export.
- **Spatial Canvas v2 (`lv-canvas`)** —
  upgraded the JSON Canvas 1.0 whiteboard with **Group frames (`+ Group`)**, interactive **Link Mode** (click source -> target to draw Bezier edges, click edge to delete), subtle **hairline accent color cycling** (`color` 1–5 spec), **card resize grips**, and **auto-save debounce**.
- **Self-Dogfooding CI & VS Code Extension v2.5 (`codelore install-ci`, `.github/workflows/codelore-pr.yml`, `vscode-extension/`)** —
  added `codelore install-ci`, wired `codelore-pr.yml` into `codelore` itself, and added `codelore: Run Pre-PR Self-Review` and `codelore: Export Native Obsidian Vault` commands to the zero-npm VS Code extension.

## [2.4.0] - 2026-12-12

### Added

- **Universal 10-Client Auto-Detection & Native MCP Setup (`codelore/integrations.py`, `codelore setup`)** —
  `codelore setup detect` automatically discovers installed local editors & AI CLIs on `PATH` and existing workspace configs, and `codelore setup <client> [--write]` generates or safely merges native MCP configs for all **10 clients**: **VS Code** (`.vscode/mcp.json` using `"servers"` + `"type": "stdio"`), **Claude Code** (`.mcp.json`), **Cursor** (`.cursor/mcp.json`), **Codex CLI** (`config.toml`), **Gemini CLI** (`.gemini/settings.json`), **Windsurf**, **Zed** (`context_servers`), **Cline**, **OpenCode** (`opencode.json`), and **Antigravity**.
- **Universal Pipe Wrapper (`codelore wrap -- <any-cli...>`)** —
  pipes query-ranked, token-budgeted, secret-redacted workspace context into any downstream CLI tool (`aider`, `ollama`, `llm`, custom scripts) via stdin.
- **GitHub Actions PR Blast-Radius, Health & Secret Gate (`codelore pr-report` + MCP #15 `codelore_pr_report`)** —
  computes multi-hop blast radius, minimal `pytest` verification command, 0–100 architecture health score, circular dependencies, and secret findings against any git base ref, emitting a clean GitHub PR Markdown comment and enforcing `--fail-on-secrets`, `--fail-on-cycles`, and `--min-health N` CI exit codes.
- **Obsidian JSON Canvas 1.0 Spatial Architecture Whiteboard (`Canvas` tab + `/api/canvas`)** —
  auto-generates a compact multi-column architectural board with smooth Bezier directional edges, draggable file cards (double-click to open), editable sticky notes, `.codelore_cache/canvas.json` persistence, and 1-click **Export `.canvas`** (standard JSON Canvas 1.0 readable natively by Obsidian).
- **Live File Watcher Sync (`/api/poll`) & Open-in-IDE Deep Links** —
  the Minimal-Obsidian Vault auto-syncs workspace edits every 2.5s without hanging sockets, and adds 1-click **Open in IDE** (`vscode://`, `cursor://`, `windsurf://`, `zed://`) in the document header and per-symbol AST Outline line jumps.
- **Thin Official VS Code Extension (`vscode-extension/`)** —
  zero-npm-dependency VS Code companion embedding `codelore ui` inside a side-by-side Webview panel, displaying a live **Blast-Radius status bar item** for the active editor file, running PR reports, and wiring `.vscode/mcp.json` in one command.

## [2.3.0] - 2026-12-12

### Added

- **"Obsidian for Codebases" 4-Pane Local Vault UI (`codelore ui .`)** —
  redesigned the offline Observatory into a true Obsidian-style local-first code
  vault (`codelore/web_ui.py`, `codelore/web_ui_html.py`) with royal amethyst &
  velvet charcoal dark/light themes:
  - **Multi-Tab Workspace & File Code Documents** — open multiple files and
    studio views as browser-style tabs with Properties frontmatter (`Language`,
    `Arch Tier`, `Backlinks`, `Outgoing`, `Hotspot Risk`, `Blast Radius`).
  - **Persistent Vault Bookmarks (`★ Pins`) & Markdown Lore Notes** — attach
    persistent Markdown notes with clickable `[[file.py]]` wikilinks to any
    source file and star key modules, persisted locally in
    `.codelore_cache/vault.json` (`/api/vault`, `/api/vault/bookmark`,
    `/api/vault/note`) without polluting git-tracked code.
  - **Live Local Graph, Backlinks, Outgoing Links & AST Outline Sidebar** —
    dedicated right Obsidian pane showing the active file's interactive
    neighborhood graph (depth 1–3), incoming backlinks, outgoing imports,
    affected tests, temporal coupling, and symbol outline.
  - **Obsidian Hover Page Preview (`/api/preview`)** — hover any file link chip
    anywhere in the vault to preview its docstring, Lore Note, backlink count,
    symbols, and syntax-highlighted snippet without leaving your tab.
  - **Graph Physics Controls & Time-Lapse Animate (`⚙ Forces`)** — live sliders
    for `Repel Force`, `Link Distance`, `Text Fade Threshold`, `Show Arrows`,
    `Show Tests`, and chronological layer-by-layer **Time-Lapse Animate**, plus
    auto-extracted `#Tags` (`#python`, `#hotspot`, `#entrypoint`, `#has-lore-note`)
    and `Ctrl+O` / `Ctrl+K` Quick Switcher.

## [2.2.0] - 2026-12-12

### Added

- **Living DeepWiki & Guided Onboarding (`codelore wiki` + MCP #13 `codelore_wiki` + Observatory `Wiki` tab)** —
  zero-LLM, always-up-to-date multi-page codebase wiki with a guided
  "Start Reading Here" onboarding path, interactive clickable SVG cluster
  architecture map, per-module pages, top public API cheat sheet, and inline
  "Ask Repo" Q&A.
- **CodeScene-Style Behavioral Git Analysis (`codelore coupling` + MCP #14 `codelore_coupling`)** —
  single-pass `git log` analysis (`git_history_analysis`) detecting **Hidden
  Temporal Coupling** (files that historically co-change in commits without
  static imports) and **Bus-Factor Knowledge Silos** (single-author ownership
  risk), rendered both in `Health` tables and as dashed violet arcs on the
  Graph `Coupling` overlay.
- **CodeScene Hotspot Treemap & Collapsible File Explorer (`codelore ui .`)** —
  added a 4th zero-hairball graph layout (`Treemap`: nested folder heatmap sized
  by code complexity and colored by Language or Hotspot Risk), a collapsible
  left File Explorer sidebar (`B` key) with 1-click guided actions, instant
  zero-LLM grounded answers (`/api/ask`), interactive file-picker checkboxes &
  preset recipes in `Pack`, auto-filled example arguments for all 14 MCP tools,
  and a `? Guide` shortcut cheatsheet.

## [2.1.0] - 2026-12-12

### Added

- **Architecture Diagnostics, Hotspots, Secret Guard, Auto-Wiki & Flow Tracer (`codelore/diagnostics.py`)** —
  pure-stdlib static analysis engine adding:
  - Iterative **Tarjan SCC** circular dependency detection (`find_cycles`) and
    SCC-condensed topological architectural layer assignment (`compute_layers`).
  - Fast single-pass **`git log` Churn × Coupling × Complexity Hotspot Matrix**
    (`git_churn`, `compute_hotspots`) that degrades gracefully outside git repos.
  - High-precision **Orphan Module Detection** (`find_orphans`) and zero-dep
    **Credential / Secret Leak Guard** (`scan_secrets_text`, `redact_secrets`).
  - Zero-LLM **Architecture Brief & Mermaid Diagram Generator**
    (`build_architecture_brief`) and **0–100 Architecture Health Audit**
    (`architecture_health`).
  - **Execution Flow & Dependency Path Tracer** (`trace_flow`) supporting both
    shortest `source -> target` call/import chains and bounded downstream trees.
- **Automatic Secret Redaction in `codelore pack`** — `pack_workspace()` now
  redacts high-confidence API keys, GitHub PATs, AWS keys, and private key
  blocks by default (`--no-redact` to disable) and reports `secrets_redacted`.
- **2 New MCP Tools (10 → 12 total)** — added `codelore_health` and
  `codelore_trace` to `codelore/mcp_server.py`, plus `codelore health` and
  `codelore trace` CLI subcommands (`--json`, `--mermaid`).
- **Next-Gen Observatory UI v2.1 (`codelore ui .`)** — upgraded with 3 smooth
  morphing graph layouts (**Constellation + Directory Cluster Hulls**,
  **Hierarchical Layered Tiers**, **Radial Blast-Radius Rings**), 4 semantic
  overlays (`Language`, `Hotspots`, `Cycles`, `Orphans`), interactive minimap,
  hover tooltip HUD, 1-click HiDPI PNG & Mermaid export, **Execution Flow
  Tracer** tab with graph isolation, **Architecture Health & Auto-Wiki** tab,
  Secret Redaction Shield in `Pack`, and live **Git Diff PR Impact** review
  with copyable minimal `pytest` command.

## [2.0.0] - 2026-12-11

### Added

- **Zero-dependency Observatory Web UI (`codelore ui [workspace]`)** —
  pure stdlib `ThreadingHTTPServer` bound to `127.0.0.1` serving a
  self-contained offline SPA (`codelore/web_ui.py`, `codelore/web_ui_html.py`)
  with interactive force-directed polyglot dependency & blast-radius graph,
  floating AST/impact inspector, live BM25F + cAST chunk search workbench,
  cross-file symbol explorer, token-budgeted Context Pack studio, 1-click MCP
  config writer + live 10-tool playground, `Ctrl+K` command palette, and
  dark/light themes.
- **Zero-dependency MCP stdio server (`codelore mcp [workspace]` + `codelore setup`)** —
  drop-in JSON-RPC 2.0 MCP server for Claude Code, Cursor, Codex, Windsurf,
  Cline, and Antigravity with zero extra dependencies (`codelore/mcp_server.py`).
  Exposes 10 surgical tools: `codelore_map`, `codelore_search`,
  `codelore_symbol`, `codelore_callers`, `codelore_read_chunks`,
  `codelore_deps`, `codelore_impact`, `codelore_diff_context`, `codelore_pack`,
  and `codelore_patch`. New `codelore setup [claude|cursor|codex|windsurf|antigravity] [--write]`
  generates or merges MCP config with optional `--use-python` for GUI PATH safety.
- **Inverted BM25F + Identifier Splitting + Bigram Proximity + Coord + RRF** —
  replaced unweighted lexical presence counts in `CodeloreRouter` with an
  inverted-posting-list, field-weighted BM25F index across 5 fields (path,
  defined symbols, docstrings/signatures, semantic summaries, imports/calls),
  camelCase/PascalCase/snake_case splitting, Porter-lite stemming, Zoekt-style
  multi-token symbol co-occurrence, adjacent bigram phrase bonus, Lucene
  IDF-weighted query coordination, production-over-test de-boost, Weighted RRF
  with dense embeddings, and array-indexed PageRank.
- **Cross-file Symbol Graph & Blast-Radius Impact (`codelore/symbol_index.py`)** —
  deterministic `SymbolIndex` built from the AST sidecar providing
  `find_symbol()`, `find_callers()`, `file_dependencies()`,
  `impact_analysis()` (multi-hop reverse import/caller BFS, affected test
  files, risk rating), and `reference_graph()`. Exposed via CLI
  (`codelore find`, `codelore callers`, `codelore impact`), REPL (`/find`,
  `/callers`, `/impact`), and MCP.
- **cAST-style AST-boundary chunking** — `_relevant_chunks()` now extracts
  complete AST/brace-bounded functions and classes plus a compact module
  header/imports instead of fixed 40-line slices, keeping extracted Python
  chunks syntactically valid (`ast.parse`-verified) and ensuring edit mode
  surfaces late-file functions instead of truncating at `text[:9000]`.
- **Polyglot import extraction & graph resolution** — extracts and resolves
  imports for TypeScript/JavaScript (`import`/`export from`/`require`), Go
  (single & grouped `import`), Rust (`use crate::`/`super::`/`self::`/`mod`),
  Java/Kotlin, and C/C++ (`#include "..."`), plus fixes Python relative
  imports (`from . import mod`, `from ..pkg import x`). Cache schema bumped
  to `codelore.ast.v3` (auto-rebuilds while preserving valid semantic
  summaries).
- **Query-focused context packer (`codelore pack`)** — token-budgeted XML,
  Markdown, or JSON codebase packs ranked by BM25F + PageRank + cAST chunking
  (`codelore/pack.py`).
- **`.gitignore` awareness & modern ignore defaults** — `ASTEngine` respects
  workspace `.gitignore` patterns and skips `target`, `.next`, `.nuxt`,
  `.turbo`, `coverage`, `htmlcov`, `vendor`, `out`, `*.egg-info`.
- **Deterministic retrieval, chunking & 500-file scale benchmark suite**
  (`benchmarks/retrieval_benchmark.py`) — zero-LLM reproducible 40-query suite
  across Polyglot (Py+TS+Go+Rust), `codelore` self-bench, and unseen
  `astrolabe` repos plus a 500-file monorepo scale test. Verified v2.0 vs v1.3
  gains: Recall@1 **55.0% -> 97.5%** (+42.5 pp), Recall@3 **67.5% -> 100.0%**,
  MRR **0.6146 -> 0.9834**, p50 latency **1.9–3.9 ms** (4.8×–6.7× faster),
  and **9.2 ms p50 at 500 files**.

### Fixed

- **Fuzzy patch window slice bug (`codelore/patch.py`)** — `_apply_hunk` now
  slices using the exact matched sliding window length (`_find_fuzzy_span`)
  instead of `len(search_lines)`, preventing silent line duplication or loss
  when an off-by-1/2 fuzzy window wins. Preserves `_find_fuzzy` return
  signature for backwards compatibility.
- **Polyglot root filenames in patches & `@mentions`** — `parse_patch()` and
  `MENTION_RE` now recognize all supported extensions in
  `LANGUAGE_EXTENSIONS` (`.ts`, `.tsx`, `.js`, `.go`, `.rs`, `.java`, etc.),
  and `<raw_source>` code fences dynamically emit the file's actual language.
- **PageRank-prioritized `<project_map>`** — orders files by query relevance /
  PageRank centrality instead of A-to-Z alphabetical truncation so late-alphabet
  modules (`router.py`, `sessions.py`, `types.py`) are no longer dropped.
- **In-memory cache snapshot & instant offline cold start** — `ASTEngine`
  caches `ast_cache.json` keyed by `(mtime_ns, size)`, PageRank exits early on
  L1 convergence (`< 1e-5`), and `MCPServer`/`pack_workspace` skip blocking
  embedding probes when no `embeddings.json` cache exists.

## [1.3.0] - 2026-08-16

### Added

- **Professional logo/icon** — new code-graph mark (hexagon of
  bracket-strokes around nodes: AST + PageRank identity), supersampled,
  shipped as 256px PNG + 7-size ICO. Replaces the previous corrupt PNG
  that Tk silently rejected, leaving the app without an icon.
- **Multi-language indexing** — beyond Python, codelore now scans and
  underwrites JavaScript/TypeScript, Java, Kotlin, Go, Rust, C/C++/C#,
  Swift, Lua, Ruby, PHP, shell, SQL and JSON via a zero-dependency
  outline extractor (classes/functions/variables/keys per language).
  The whole pipeline - semantic summaries, ranking, project map, chunk
  retrieval, fix loop - is language-agnostic; only Python gets a true
  AST, everything else gets a deterministic regex outline. Cache schema
  bumped to `codelore.ast.v2` (auto-rebuilds).
- **SQL and end-block languages done right** — SQL tables/views become
  outline classes, functions/procedures become functions; Lua/Ruby
  functions (including `local function` and `def self.x`) are captured
  even though they have no opening brace; C#/C++ `namespace` is
  indexed.
- **Repeated benchmark runs** — `CODELORE_BENCH_REPEATS=n` re-runs the
  6-repo benchmark n times with per-rep labels (the convention taken
  from Prime Intellect's prime-envs eval CLI), so gold/grounding claims
  carry statistical spread instead of a single lucky run.

### Fixed

- **Forced rescans no longer wipe valid summaries** — a `force=True`
  AST re-parse keeps the encoder summary of every unchanged file
  (hash-matched). Before this, `fix_loop`, watch-mode and `/rescan
  --force` threw away all summaries and re-encoded the entire
  workspace on every iteration.
- **REPL `/fix` now finishes its own job** — session is saved after
  the loop, and the semantic pass re-encodes *only* the patched files
  (verified live: "1 regenerated, 1 cached").
- **Prompt hygiene** — the encoder prompt no longer carries a raw BOM
  from Windows editors; `scan` already stripped it, the semantic
  source read didn't.
- **Eval repetition ordering** — repeated-run answer files are picked
  numerically (`_r10` after `_r9`), not lexicographically.
- **Empty files were falsely marked errored** — comment-only stubs,
  shebang scripts and SQL now index cleanly instead of being dropped
  from the project map and semantic pass.
- **GUI watch mode no longer freezes the UI** — auto re-indexing runs
  in the background thread; and when the encoder is unreachable it
  reports once instead of retrying every 5 seconds.
- **Cancelled streams are visible** — the GUI prints `[stopped]` and
  the REPL prints `[cancelled]` with history untouched; REPL `/plan`
  answers now persist to the session file.
- **Eval harness survives repeated runs** — evaluates the last `_rN`
  answer file when `CODELORE_BENCH_REPEATS > 1`.

## [1.2.0] - 2026-08-15

### Added

- **`/fix` and `/plan` REPL commands** — `/plan QUERY` produces a
  step-by-step implementation plan without writing code; `/fix QUERY
  [--verify "pytest -q"]` runs the full edit -> verify -> iterate loop
  and refreshes the index on success. Both verified live against a real
  decoder.
- **Fix loop** (Aider-style edit -> verify -> iterate) —
  `CodeloreRouter.fix_loop(query, verify_command=..., max_iters=3,
  auto_commit=True)`: generates a patch, applies it atomically, runs your
  test/lint command in the workspace, and on failure feeds the error
  output back to the decoder for another attempt. The AST sidecar is
  re-scanned after every apply so later iterations read the *current*
  code. Accepts verify commands as strings or argv lists. On success
  optionally commits via git. Exported as `codelore.FixResult`.
- **@file mentions** — `@path/to/file.py` in a query forces that file
  into the top context slot, ignoring relevance (Cursor/Continue style).
- **Plan mode** — `router.answer(query, plan=True)` swaps the patch
  instruction for a planning instruction: steps with exact files to
  modify, no code written, no hunks parsed.
- **Project map** — every prompt now carries a zero-LLM-cost symbol outline
  of the whole workspace (`<project_map>`), built deterministically from the
  AST sidecar. The decoder can navigate any file, not just the ranked top-3.
- **Chunk-level retrieval** — explain/defect queries no longer inject the
  *head* of the top-3 files (which routinely missed the answer, e.g.
  `resolve_redirects` at line 186 of `sessions.py`); the new
  `_relevant_chunks()` scores 40-line windows by query-token density and
  injects the best windows with `~line` markers, file-head position
  irrelevant. On the 6-famous-repos benchmark this flipped a 0.022 loss
  into a **0.057 win** (0.784 vs 0.727), with grounding up to **0.846 vs
  0.666** (+18 points).
- **Wider explain-intent detection** — "where does this happen?"-style
  mechanism questions (`where|happen|located|invoked|triggered|...`) now
  trigger raw-source injection; previously they fell through to
  summary-only prompts.
- **Raw source for explain/defect queries** — mechanism questions and bug
  reports now inject raw source of the **top-3** ranked files (edits keep
  top-1 at the full 9k budget). On the 6-famous-repos benchmark this flipped
  the blended score from 0.703 vs baseline 0.725 to **0.738 vs 0.727**
  (grounding 0.729 vs 0.666).
- **Explain/defect queries now see raw source too** — mechanism questions
  ("how does routing work?") and defect reports ("is there a bug in
  throttle?") inject the top-ranked file's raw source alongside the
  summaries, via the new `CodeloreRouter.needs_source()`. Pure lookups
  ("what does add() return?") stay summary-only.
- **Pluggable prompt template** — the decoder system instruction is now
  `CodeloreRouter.prompt_template`, overridable per instance to tune
  reading order or tone per model family.
- **Stress badge in the GUI** — the welcome screen shows the last
  stress-battery score (gold + grounding) when run from a source
  checkout.
- **Benchmark harness fixes** — warm-cache runs now report cached counts
  alongside parsed/generated, and the baseline decoder is overridable via
  `CODELORE_BENCH_DECODER`.
- **GUI session persistence** — conversation history is saved to
  `.codelore_cache/session.json` after every answer and on window close,
  and resumed (last 50 turns) the next time you index the same folder.
- **Minimal opencode-styled GUI** — the app was rebuilt as one flat
  terminal-style window: monospace chat that fills the screen, collapsed
  config row, header status instead of cards/panels, and slash commands
  (`/plan`, `/clear`, `/help`) in the input.
- **Stop button in the GUI** — a running answer can now be cancelled
  mid-stream (`cancel_event` on `router.answer`); partial text is kept,
  history stays uncorrupted.
- **Watch mode in the GUI** — after indexing, the app watches the
  workspace and auto re-indexes (AST + semantic deltas) whenever files
  change - Aider-style, with a quiet status line.
- **REPL session persistence** — chat history survives restarts via the
  same `.codelore_cache/session.json` the GUI uses.

### Changed

- **Stronger citation instruction** — the decoder is now explicitly told
  to cite the exact file paths and symbols it references (the gap that
  made `deepseek-v4-pro` lose the grounding comparison).

- **Decoder reading order** — the prompt now instructs every backend model
  to read the semantic summaries FIRST, use the AST skeleton for exact
  names/signatures, and touch raw source only for precise edits. Repeated
  stress-battery runs land 24-25/25 gold markers at 0.85-0.95 grounding
  (no-routing baseline: 3/25).
- **Knowledge policy** — the decoder is told to combine the routed context
  with its own knowledge of the codebase and to never invent file paths
  (cite only paths that exist in the map).
- **Full summaries reach the decoder** — the semantic block is no longer
  truncated at 320 chars; ~800 chars cover the full 120-word summary.
- **Defaults unchanged after re-validation** — qwen3:4b @ 300 tokens was
  re-measured on the new prompt: still 25/25 gold but grounding drops to
  0.81 (short answers cite fewer files), so `qwen3:8b` remains the default
  decoder. The 4b/300 profile stays a documented speed option.

### Fixed

- **CRLF-safe patches** — `apply_patch` now preserves a file's dominant
  line ending (Windows CRLF repos no longer get rewritten to LF, which
  used to produce whole-file noise diffs).
- **Scoped auto-commit** — `fix_loop(auto_commit=True)` stages only the
  files the loop touched, never unrelated user changes sitting in the
  working tree.
- **REPL Ctrl+C safety** — interrupting a streaming answer now cancels
  cleanly (`[cancelled]`) and keeps the REPL alive; history stays
  uncorrupted.
- **GUI backend switching** — changing the backend (or its URL) now
  invalidates the indexed router so answers can't silently use the old
  server; the app tells you to re-index.
- **GUI config save** — an empty base URL is no longer written to
  `codelore.toml` (previously it could round-trip as a literal empty
  string and shadow the backend's default).

## [1.1.2] - 2026-08-13

### Added

- **Desktop GUI** — `python -m codelore gui` (or `codelore gui`) opens a
  native Tk app: folder picker, per-role backend / model / API-key settings
  persisted to `workspace/codelore.toml` (the same file format the CLI
  reads), model listing, live indexing with progress, and a streaming
  chat with answer bubbles. Ships with `codelore-gui.bat` / `codelore-gui.vbs`
  double-click launchers and an app icon. Warns when the chosen folder
  contains no Python files.
- **Answer-length control** — pass `num_predict=` to
  `CodeloreRouter(...)` / `.answer(...)`, or set `CODELORE_MAX_TOKENS`
  (default 768; a ~120-word answer is roughly 200 tokens).
- **Anthropic and OpenAI Responses-API test suites** covering the new
  client paths end to end.
- **Model × length matrix** (`benchmarks/shootout_matrix.py`) — measures
  gold-hit rate and grounding for model/cap combinations:
  `qwen3:4b` with a 300-token cap hits **25/25 gold at 90.1 % grounding**,
  `qwen3:8b` hits 23/25 at 93.5 %.

### Changed

- Benchmark scripts no longer hardcode machine paths — repo roots come
  from `CODELORE_BENCH_REPOS` (default `$HOME`), output from
  `CODELORE_OUT_DIR`.

## [1.1.1] - 2026-08-13

### Added

- **Split backends per role** — `[encoder_server]`, `[decoder_server]` and
  `[embed_server]` sections let the heavy lifting stay local while queries go
  to the cloud. A typical setup: the encoder (120-word file summaries) and the
  embedding model run on a small local model, and only the decoder (answer
  generation for your actual questions) hits Claude / GPT / Kimi — so your
  cloud budget is spent on queries, not on indexing. `embed_server` falls back
  to `encoder_server`, which falls back to `[server]`.

### Fixed

- **Reasoning-model hardening** — models that reject `max_tokens` (e.g. Kimi
  K3, GPT-5-class Claude models that insist on `max_completion_tokens`) and
  models that reject `temperature` no longer fail: a 400 that names the
  offending parameter is retried once with the corrected payload
  (`max_tokens` → `max_completion_tokens`, or `temperature` dropped). Set
  `max_completion_tokens` in `[model.extra]` / `[model.option]` to use the new
  field from the very first request.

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

[Unreleased]: https://github.com/TheDarkich/codelore/compare/v1.3.0...HEAD
[1.3.0]: https://github.com/TheDarkich/codelore/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/TheDarkich/codelore/compare/v1.1.2...v1.2.0
[1.1.2]: https://github.com/TheDarkich/codelore/compare/v1.1.1...v1.1.2
[1.1.1]: https://github.com/TheDarkich/codelore/compare/v1.1.0...v1.1.1
[1.1.0]: https://github.com/TheDarkich/codelore/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/TheDarkich/codelore/releases/tag/v1.0.0
