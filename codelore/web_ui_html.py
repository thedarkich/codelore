"""Self-contained Observatory SPA for ``codelore ui`` (zero external CDN)."""
from __future__ import annotations

OBSERVATORY_HTML = r"""<!doctype html>
<html lang="en" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>codelore — Codebase Observatory</title>
<style>
  :root {
    --canvas: #080b11;
    --surface: #0f141d;
    --surface-2: #151c28;
    --surface-glass: rgba(15, 20, 29, 0.88);
    --hairline: #1e293b;
    --hairline-strong: #334155;
    --ink: #ecf2f8;
    --ink-2: #b8c7db;
    --muted: #7c8ea6;
    --signal: #38bdf8;
    --signal-soft: rgba(56, 189, 248, 0.14);
    --signal-ring: rgba(56, 189, 248, 0.36);
    --impact: #f59e0b;
    --impact-soft: rgba(245, 158, 11, 0.14);
    --ok: #34d399;
    --ok-soft: rgba(52, 211, 153, 0.14);
    --danger: #f87171;
    --danger-soft: rgba(248, 113, 113, 0.14);
    --shadow: 0 20px 50px rgba(0, 0, 0, 0.55);
    --dot: rgba(148, 163, 184, 0.12);
    --sans: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', system-ui, sans-serif;
    --mono: 'JetBrains Mono', 'Cascadia Code', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  }

  [data-theme="light"] {
    --canvas: #f7f9fc;
    --surface: #ffffff;
    --surface-2: #f1f5f9;
    --surface-glass: rgba(255, 255, 255, 0.92);
    --hairline: #e2e8f0;
    --hairline-strong: #cbd5e1;
    --ink: #0f172a;
    --ink-2: #334155;
    --muted: #64748b;
    --signal: #0284c7;
    --signal-soft: rgba(2, 132, 199, 0.10);
    --signal-ring: rgba(2, 132, 199, 0.32);
    --impact: #d97706;
    --impact-soft: rgba(217, 119, 6, 0.12);
    --ok: #059669;
    --ok-soft: rgba(5, 150, 105, 0.12);
    --danger: #dc2626;
    --danger-soft: rgba(220, 38, 38, 0.12);
    --shadow: 0 18px 40px rgba(15, 23, 42, 0.12);
    --dot: rgba(15, 23, 42, 0.08);
  }

  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body {
    height: 100%; width: 100%; overflow: hidden;
    background: var(--canvas); color: var(--ink);
    font-family: var(--sans); font-size: 13.5px; line-height: 1.5;
    -webkit-font-smoothing: antialiased;
  }
  button, input, select, textarea { font-family: inherit; color: inherit; }
  button { cursor: pointer; background: none; border: none; }
  :focus-visible { outline: 2px solid var(--signal); outline-offset: 2px; }

  /* Shell layout */
  .shell {
    display: grid;
    grid-template-rows: 48px 1fr 28px;
    height: 100vh; width: 100vw;
  }

  /* Top Command Bar */
  .topbar {
    display: grid; grid-template-columns: 1fr minmax(260px, 460px) 1fr;
    align-items: center; gap: 12px;
    padding: 0 14px; background: var(--surface);
    border-bottom: 1px solid var(--hairline); z-index: 20;
  }
  .brand { display: flex; align-items: center; gap: 10px; min-width: 0; }
  .brand-mark {
    width: 24px; height: 24px; border-radius: 6px;
    display: grid; place-items: center; flex-shrink: 0;
    background: var(--signal-soft); border: 1px solid var(--signal-ring);
  }
  .brand-name { font-weight: 700; font-size: 14px; letter-spacing: -0.02em; }
  .ws-pill {
    font-family: var(--mono); font-size: 12px; color: var(--ink-2);
    background: var(--surface-2); border: 1px solid var(--hairline);
    padding: 2px 8px; border-radius: 6px;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 240px;
  }
  .ver-tag { font-family: var(--mono); font-size: 11px; color: var(--muted); }

  .cmd-trigger {
    display: flex; align-items: center; justify-content: space-between;
    height: 32px; padding: 0 10px 0 12px; width: 100%;
    background: var(--surface-2); border: 1px solid var(--hairline);
    border-radius: 8px; color: var(--muted); font-size: 12.5px;
    transition: border-color .15s, color .15s;
  }
  .cmd-trigger:hover { border-color: var(--hairline-strong); color: var(--ink-2); }
  .cmd-trigger .left { display: flex; align-items: center; gap: 8px; }
  .kbd {
    font-family: var(--mono); font-size: 11px; color: var(--muted);
    background: var(--surface); border: 1px solid var(--hairline);
    padding: 1px 6px; border-radius: 5px;
  }

  .top-actions { display: flex; align-items: center; justify-content: flex-end; gap: 8px; }
  .btn {
    display: inline-flex; align-items: center; gap: 6px;
    height: 30px; padding: 0 10px; border-radius: 7px;
    font-size: 12.5px; font-weight: 500;
    border: 1px solid var(--hairline); background: var(--surface-2); color: var(--ink-2);
    transition: border-color .15s, background .15s, color .15s;
  }
  .btn:hover { border-color: var(--hairline-strong); color: var(--ink); }
  .btn.primary {
    background: var(--signal); border-color: var(--signal); color: #06131f; font-weight: 600;
  }
  [data-theme="light"] .btn.primary { color: #ffffff; }
  .btn.primary:hover { filter: brightness(1.06); }
  .btn.subtle { background: transparent; border-color: transparent; }
  .btn.subtle:hover { background: var(--surface-2); }
  .status-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--ok); }

  /* Body area: rail + workspace */
  .body { display: grid; grid-template-columns: 50px 1fr; min-height: 0; overflow: hidden; }

  .rail {
    background: var(--surface); border-right: 1px solid var(--hairline);
    display: flex; flex-direction: column; align-items: center;
    padding: 10px 0; gap: 4px; z-index: 15;
  }
  .rail-btn {
    position: relative; width: 38px; height: 38px; border-radius: 9px;
    display: grid; place-items: center; color: var(--muted);
    transition: background .12s, color .12s;
  }
  .rail-btn:hover { background: var(--surface-2); color: var(--ink); }
  .rail-btn.active { background: var(--signal-soft); color: var(--signal); }
  .rail-btn.active::before {
    content: ""; position: absolute; left: -6px; top: 9px; bottom: 9px;
    width: 3px; border-radius: 0 3px 3px 0; background: var(--signal);
  }
  .rail-spacer { flex: 1; }

  .main { position: relative; min-width: 0; min-height: 0; overflow: hidden; }
  .view { position: absolute; inset: 0; display: none; min-height: 0; }
  .view.active { display: flex; }

  /* ---------- VIEW 1: GRAPH OBSERVATORY ---------- */
  .graph-view { flex-direction: row; }
  .sidebar {
    width: 264px; flex-shrink: 0; background: var(--surface);
    border-right: 1px solid var(--hairline);
    display: flex; flex-direction: column; min-height: 0;
  }
  .sidebar.collapsed { display: none; }
  .side-head {
    padding: 10px 12px; border-bottom: 1px solid var(--hairline);
    display: flex; flex-direction: column; gap: 8px;
  }
  .input {
    width: 100%; height: 31px; padding: 0 10px;
    background: var(--surface-2); border: 1px solid var(--hairline);
    border-radius: 7px; font-size: 12.5px; color: var(--ink);
  }
  .input:focus { border-color: var(--signal); outline: none; }
  .side-filters {
    display: flex; align-items: center; justify-content: space-between;
    font-size: 11.5px; color: var(--muted);
  }
  .chk { display: inline-flex; align-items: center; gap: 6px; cursor: pointer; }
  .file-list { flex: 1; overflow-y: auto; padding: 6px; }
  .file-item {
    display: grid; grid-template-columns: 8px 1fr auto; align-items: center; gap: 8px;
    padding: 6px 8px; border-radius: 6px; cursor: pointer;
    font-size: 12.5px; color: var(--ink-2);
  }
  .file-item:hover { background: var(--surface-2); color: var(--ink); }
  .file-item.selected { background: var(--signal-soft); color: var(--ink); }
  .lang-dot { width: 7px; height: 7px; border-radius: 50%; }
  .file-name {
    font-family: var(--mono); font-size: 12px;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .file-dir { display: block; font-family: var(--sans); font-size: 11px; color: var(--muted); }
  .pr-val {
    font-family: var(--mono); font-size: 11px; color: var(--muted);
    font-variant-numeric: tabular-nums;
  }

  .canvas-stage {
    position: relative; flex: 1; min-width: 0; overflow: hidden;
    background-color: var(--canvas);
    background-image: radial-gradient(var(--dot) 1px, transparent 1px);
    background-size: 22px 22px;
  }
  #graphCanvas { width: 100%; height: 100%; display: block; cursor: grab; }
  #graphCanvas:active { cursor: grabbing; }

  .graph-hud {
    position: absolute; left: 16px; top: 16px; z-index: 5;
    display: flex; align-items: center; gap: 8px; pointer-events: none;
  }
  .hud-chip {
    pointer-events: auto; display: inline-flex; align-items: center; gap: 8px;
    padding: 6px 11px; border-radius: 8px;
    background: var(--surface-glass); border: 1px solid var(--hairline);
    backdrop-filter: blur(12px); font-size: 12px; color: var(--ink-2);
  }
  .hud-chip strong { color: var(--ink); font-family: var(--mono); font-variant-numeric: tabular-nums; }

  .graph-controls {
    position: absolute; left: 16px; bottom: 16px; z-index: 5;
    display: flex; align-items: center; gap: 8px; flex-wrap: wrap;
  }
  .legend {
    display: inline-flex; align-items: center; gap: 12px;
    padding: 6px 12px; border-radius: 8px;
    background: var(--surface-glass); border: 1px solid var(--hairline);
    backdrop-filter: blur(12px); font-size: 11.5px; color: var(--ink-2);
  }
  .leg-item { display: inline-flex; align-items: center; gap: 5px; }
  .leg-swatch { width: 8px; height: 8px; border-radius: 50%; }

  /* Floating Inspector Drawer */
  .inspector {
    position: absolute; top: 14px; right: 14px; bottom: 14px; width: 420px; max-width: calc(100% - 28px);
    background: var(--surface-glass); border: 1px solid var(--hairline);
    border-radius: 12px; backdrop-filter: blur(16px); box-shadow: var(--shadow);
    display: flex; flex-direction: column; overflow: hidden; z-index: 10;
    transform: translateX(0); transition: transform .18s ease, opacity .18s ease;
  }
  .inspector.hidden { transform: translateX(24px); opacity: 0; pointer-events: none; }
  .insp-head {
    padding: 13px 15px; border-bottom: 1px solid var(--hairline);
    display: flex; align-items: flex-start; justify-content: space-between; gap: 10px;
  }
  .insp-path { font-family: var(--mono); font-size: 13px; font-weight: 600; word-break: break-all; }
  .insp-meta { display: flex; align-items: center; gap: 8px; margin-top: 4px; font-size: 11.5px; color: var(--muted); }
  .badge {
    display: inline-flex; align-items: center; gap: 4px;
    padding: 1px 7px; border-radius: 999px; font-family: var(--mono); font-size: 11px; font-weight: 600;
  }
  .badge.low { background: var(--ok-soft); color: var(--ok); }
  .badge.medium { background: var(--impact-soft); color: var(--impact); }
  .badge.high { background: var(--danger-soft); color: var(--danger); }
  .badge.signal { background: var(--signal-soft); color: var(--signal); }
  .insp-tabs {
    display: flex; gap: 2px; padding: 6px 12px 0; border-bottom: 1px solid var(--hairline);
  }
  .tab-btn {
    padding: 6px 10px; font-size: 12px; font-weight: 500; color: var(--muted);
    border-bottom: 2px solid transparent; margin-bottom: -1px;
  }
  .tab-btn.active { color: var(--ink); border-bottom-color: var(--signal); }
  .insp-body { flex: 1; overflow-y: auto; padding: 14px 15px; display: flex; flex-direction: column; gap: 14px; }
  .sec-title { font-size: 12px; font-weight: 600; color: var(--ink-2); margin-bottom: 6px; }
  .pill-list { display: flex; flex-wrap: wrap; gap: 6px; }
  .link-pill {
    font-family: var(--mono); font-size: 11.5px; padding: 3px 8px; border-radius: 6px;
    background: var(--surface-2); border: 1px solid var(--hairline); color: var(--ink-2);
    transition: border-color .12s, color .12s;
  }
  .link-pill:hover { border-color: var(--signal); color: var(--signal); }
  .link-pill.test { border-color: rgba(52, 211, 153, 0.35); color: var(--ok); }
  .link-pill.hop2 { border-color: rgba(245, 158, 11, 0.35); color: var(--impact); }

  .sym-row {
    display: flex; align-items: center; justify-content: space-between; gap: 8px;
    padding: 6px 8px; border-radius: 6px; font-size: 12px; cursor: pointer;
    border: 1px solid transparent;
  }
  .sym-row:hover { background: var(--surface-2); border-color: var(--hairline); }
  .sym-name { font-family: var(--mono); font-size: 12px; color: var(--ink); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .sym-kind { font-family: var(--mono); font-size: 10.5px; color: var(--muted); flex-shrink: 0; }

  /* Code viewer */
  .code-block {
    background: var(--canvas); border: 1px solid var(--hairline); border-radius: 8px;
    font-family: var(--mono); font-size: 12px; line-height: 1.55;
    overflow: auto; padding: 12px; white-space: pre; tab-size: 4;
    color: var(--ink-2);
  }
  .tok-kw { color: #7dd3fc; }
  .tok-str { color: #86efac; }
  .tok-com { color: #64748b; font-style: italic; }
  .tok-num { color: #fbbf24; }
  .tok-fn { color: #c4b5fd; }
  [data-theme="light"] .tok-kw { color: #0369a1; }
  [data-theme="light"] .tok-str { color: #15803d; }
  [data-theme="light"] .tok-com { color: #64748b; }
  [data-theme="light"] .tok-num { color: #b45309; }
  [data-theme="light"] .tok-fn { color: #6d28d9; }

  /* ---------- VIEW 2: SEARCH WORKBENCH ---------- */
  .split-view { flex-direction: column; width: 100%; }
  .view-toolbar {
    padding: 12px 18px; background: var(--surface); border-bottom: 1px solid var(--hairline);
    display: flex; align-items: center; gap: 10px; flex-wrap: wrap;
  }
  .search-input-lg {
    flex: 1; min-width: 240px; height: 36px; padding: 0 12px;
    background: var(--surface-2); border: 1px solid var(--hairline);
    border-radius: 8px; font-size: 13.5px; color: var(--ink);
  }
  .search-input-lg:focus { border-color: var(--signal); outline: none; }
  .split-body { flex: 1; display: grid; grid-template-columns: 380px 1fr; min-height: 0; overflow: hidden; }
  .list-pane { border-right: 1px solid var(--hairline); overflow-y: auto; padding: 10px; background: var(--surface); }
  .detail-pane { overflow-y: auto; padding: 18px 22px; display: flex; flex-direction: column; gap: 14px; }

  .result-row {
    padding: 10px 12px; border-radius: 8px; cursor: pointer;
    border: 1px solid transparent; margin-bottom: 4px;
  }
  .result-row:hover { background: var(--surface-2); }
  .result-row.active { background: var(--signal-soft); border-color: var(--signal-ring); }
  .result-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
  .result-path { font-family: var(--mono); font-size: 12.5px; font-weight: 600; color: var(--ink); }
  .result-score { font-family: var(--mono); font-size: 12px; color: var(--signal); font-weight: 600; font-variant-numeric: tabular-nums; }
  .score-bar { height: 3px; background: var(--hairline); border-radius: 99px; margin: 6px 0; overflow: hidden; }
  .score-bar > i { display: block; height: 100%; background: var(--signal); border-radius: 99px; }
  .tag-row { display: flex; flex-wrap: wrap; gap: 4px; }
  .tag {
    font-family: var(--mono); font-size: 10.5px; color: var(--muted);
    background: var(--surface-2); border: 1px solid var(--hairline);
    padding: 1px 6px; border-radius: 4px;
  }

  /* ---------- VIEW 4: PACK STUDIO ---------- */
  .pack-grid { flex: 1; display: grid; grid-template-columns: 330px 1fr; min-height: 0; overflow: hidden; }
  .pack-controls {
    padding: 16px; background: var(--surface); border-right: 1px solid var(--hairline);
    display: flex; flex-direction: column; gap: 14px; overflow-y: auto;
  }
  .field label { display: block; font-size: 12px; font-weight: 500; color: var(--ink-2); margin-bottom: 6px; }
  .seg { display: grid; grid-template-columns: repeat(3, 1fr); gap: 4px; background: var(--surface-2); padding: 3px; border-radius: 8px; border: 1px solid var(--hairline); }
  .seg button { height: 28px; border-radius: 6px; font-size: 12px; font-weight: 500; color: var(--muted); }
  .seg button.active { background: var(--surface); color: var(--ink); border: 1px solid var(--hairline); }
  .stat-strip {
    display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px;
    padding: 10px; border-radius: 8px; background: var(--surface-2); border: 1px solid var(--hairline);
  }
  .stat-cell b { display: block; font-family: var(--mono); font-size: 15px; color: var(--ink); font-variant-numeric: tabular-nums; }
  .stat-cell span { font-size: 11px; color: var(--muted); }

  /* ---------- VIEW 5: MCP CONNECT STUDIO ---------- */
  .mcp-grid { flex: 1; display: grid; grid-template-columns: 440px 1fr; min-height: 0; overflow: hidden; }
  .mcp-left {
    padding: 18px; background: var(--surface); border-right: 1px solid var(--hairline);
    overflow-y: auto; display: flex; flex-direction: column; gap: 14px;
  }
  .mcp-right {
    padding: 18px 22px; overflow-y: auto; display: flex; flex-direction: column; gap: 14px;
  }
  .client-pills { display: flex; flex-wrap: wrap; gap: 6px; }
  .client-pill {
    padding: 6px 11px; border-radius: 7px; font-size: 12.5px; font-weight: 500;
    background: var(--surface-2); border: 1px solid var(--hairline); color: var(--ink-2);
  }
  .client-pill.active { background: var(--signal-soft); border-color: var(--signal); color: var(--signal); }
  textarea.code-input {
    width: 100%; min-height: 92px; padding: 10px; border-radius: 8px;
    background: var(--surface-2); border: 1px solid var(--hairline);
    font-family: var(--mono); font-size: 12px; color: var(--ink); resize: vertical;
  }

  /* Bottom Status Bar */
  .statusbar {
    display: flex; align-items: center; justify-content: space-between;
    padding: 0 14px; background: var(--surface);
    border-top: 1px solid var(--hairline);
    font-family: var(--mono); font-size: 11px; color: var(--muted);
    font-variant-numeric: tabular-nums;
  }
  .statusbar .grp { display: flex; align-items: center; gap: 14px; }

  /* Command Palette Modal (Cmd+K) */
  .palette-backdrop {
    position: fixed; inset: 0; background: rgba(4, 7, 12, 0.62);
    backdrop-filter: blur(4px); display: none; align-items: flex-start; justify-content: center;
    padding-top: 12vh; z-index: 100;
  }
  .palette-backdrop.open { display: flex; }
  .palette {
    width: 560px; max-width: calc(100vw - 32px);
    background: var(--surface); border: 1px solid var(--hairline-strong);
    border-radius: 12px; box-shadow: var(--shadow); overflow: hidden;
  }
  .palette-input {
    width: 100%; height: 46px; padding: 0 16px; border: none;
    border-bottom: 1px solid var(--hairline); background: transparent;
    font-size: 14px; color: var(--ink);
  }
  .palette-input:focus { outline: none; }
  .palette-list { max-height: 360px; overflow-y: auto; padding: 6px; }
  .palette-item {
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
    padding: 8px 10px; border-radius: 7px; cursor: pointer; font-size: 13px;
  }
  .palette-item:hover, .palette-item.active { background: var(--signal-soft); color: var(--ink); }
  .palette-sub { font-family: var(--mono); font-size: 11.5px; color: var(--muted); }

  /* Toast */
  .toast {
    position: fixed; right: 18px; bottom: 42px; z-index: 120;
    padding: 8px 14px; border-radius: 8px;
    background: var(--surface); border: 1px solid var(--signal-ring);
    box-shadow: var(--shadow); font-size: 12.5px; color: var(--ink);
    opacity: 0; transform: translateY(8px); pointer-events: none;
    transition: opacity .18s, transform .18s;
  }
  .toast.show { opacity: 1; transform: translateY(0); }

  .empty-state {
    padding: 32px 20px; color: var(--muted); font-size: 13px;
    display: flex; flex-direction: column; gap: 8px; align-items: flex-start;
  }
  .hint-chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }

  @media (max-width: 900px) {
    .sidebar { display: none; }
    .split-body, .pack-grid, .mcp-grid { grid-template-columns: 1fr; }
    .inspector { width: calc(100% - 28px); }
    .topbar { grid-template-columns: auto 1fr auto; }
  }
</style>
</head>
<body>
<div class="shell">
  <!-- Top Command Bar -->
  <header class="topbar">
    <div class="brand">
      <div class="brand-mark" aria-hidden="true">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="color:var(--signal)">
          <polygon points="12 2 21 7 21 17 12 22 3 17 3 7 12 2"/>
          <circle cx="12" cy="12" r="2.6" fill="currentColor"/>
        </svg>
      </div>
      <span class="brand-name">codelore</span>
      <span class="ws-pill" id="wsName">loading...</span>
      <span class="ver-tag" id="verTag"></span>
    </div>

    <button class="cmd-trigger" id="cmdOpenBtn" type="button" title="Open command palette (Ctrl+K)">
      <span class="left">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>
        <span>Search files, symbols, blast radius...</span>
      </span>
      <span class="kbd">Ctrl K</span>
    </button>

    <div class="top-actions">
      <button class="btn" id="rescanBtn" type="button" title="Run incremental AST rescan">
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12a9 9 0 1 1-2.64-6.36"/><polyline points="21 3 21 9 15 9"/></svg>
        <span>Rescan</span>
      </button>
      <button class="btn" id="themeBtn" type="button" title="Toggle dark/light theme">Theme</button>
      <button class="btn primary" id="quickMcpBtn" type="button">
        <span class="status-dot" style="background:currentColor"></span>
        <span>Connect MCP</span>
      </button>
    </div>
  </header>

  <!-- Main Body -->
  <div class="body">
    <nav class="rail" aria-label="Workspace views">
      <button class="rail-btn active" data-view="graph" title="Dependency & Blast-Radius Graph">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="6" cy="6" r="3"/><circle cx="18" cy="6" r="3"/><circle cx="12" cy="18" r="3"/><path d="M8.6 7.5 10.6 15.4M15.4 7.5 13.4 15.4M9 6h6"/></svg>
      </button>
      <button class="rail-btn" data-view="search" title="BM25F + cAST Search Workbench">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
      </button>
      <button class="rail-btn" data-view="symbols" title="Cross-File Symbol & Caller Explorer">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="m7 8-4 4 4 4"/><path d="m17 8 4 4-4 4"/><path d="m14 4-4 16"/></svg>
      </button>
      <button class="rail-btn" data-view="pack" title="Query-Focused Context Packer">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/><path d="m3.3 7 8.7 5 8.7-5M12 22V12"/></svg>
      </button>
      <button class="rail-btn" data-view="mcp" title="MCP Connect & 10-Tool Live Tester">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M12 2v6"/><path d="M6 8h12"/><path d="M8 8v5a4 4 0 0 0 8 0V8"/><path d="M12 17v5"/></svg>
      </button>
      <div class="rail-spacer"></div>
      <button class="rail-btn" id="toggleSideBtn" title="Toggle File Explorer">
        <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M9 3v18"/></svg>
      </button>
    </nav>

    <main class="main">
      <!-- VIEW 1: GRAPH OBSERVATORY -->
      <section class="view graph-view active" id="view-graph">
        <aside class="sidebar" id="fileSidebar">
          <div class="side-head">
            <input class="input" id="fileFilter" placeholder="Filter files..." autocomplete="off">
            <div class="side-filters">
              <label class="chk"><input type="checkbox" id="hideTestsChk"> Hide tests</label>
              <span id="fileCountLbl">0 files</span>
            </div>
          </div>
          <div class="file-list" id="fileList"></div>
        </aside>

        <div class="canvas-stage" id="canvasStage">
          <canvas id="graphCanvas"></canvas>

          <div class="graph-hud">
            <div class="hud-chip">
              <strong id="hudFiles">0</strong> files
              <span>/</span>
              <strong id="hudEdges">0</strong> edges
              <span>/</span>
              <strong id="hudSymbols">0</strong> symbols
            </div>
            <div class="hud-chip" id="hudSelection" style="display:none"></div>
          </div>

          <div class="graph-controls">
            <div class="legend">
              <span class="leg-item"><span class="leg-swatch" style="background:var(--signal)"></span>Selected / Hop 1</span>
              <span class="leg-item"><span class="leg-swatch" style="background:var(--impact)"></span>Transitive (Hop 2-3)</span>
              <span class="leg-item"><span class="leg-swatch" style="background:var(--ok)"></span>Affected tests</span>
            </div>
            <button class="btn" id="fitGraphBtn" type="button">Fit view</button>
            <button class="btn" id="clearSelBtn" type="button">Clear focus</button>
          </div>

          <!-- Floating Inspector Drawer -->
          <aside class="inspector hidden" id="inspector">
            <div class="insp-head">
              <div style="min-width:0">
                <div class="insp-path" id="inspPath">-</div>
                <div class="insp-meta" id="inspMeta"></div>
              </div>
              <button class="btn subtle" id="closeInspBtn" type="button" title="Close">✕</button>
            </div>
            <div class="insp-tabs">
              <button class="tab-btn active" data-itab="impact" type="button">Blast radius</button>
              <button class="tab-btn" data-itab="symbols" type="button">AST outline</button>
              <button class="tab-btn" data-itab="source" type="button">Source</button>
            </div>
            <div class="insp-body" id="inspBody"></div>
          </aside>
        </div>
      </section>

      <!-- VIEW 2: LIVE BM25F + cAST SEARCH -->
      <section class="view split-view" id="view-search">
        <div class="view-toolbar">
          <input class="search-input-lg" id="searchInput" placeholder="Ask a natural-language question or type a symbol (e.g. 'fuzzy patch window' or 'PageRank hub sink')...">
          <button class="btn primary" id="runSearchBtn" type="button">Search</button>
          <span class="badge signal" id="searchLatency">Ready</span>
        </div>
        <div class="split-body">
          <div class="list-pane" id="searchResults">
            <div class="empty-state">
              <div>Run a live inverted BM25F + Polyglot PageRank query across your indexed repository.</div>
              <div class="hint-chips" id="searchHints"></div>
            </div>
          </div>
          <div class="detail-pane" id="searchDetail">
            <div class="empty-state">Select a ranked file to inspect its AST-boundary cAST chunk, match signals, and token savings.</div>
          </div>
        </div>
      </section>

      <!-- VIEW 3: SYMBOL & CALLER EXPLORER -->
      <section class="view split-view" id="view-symbols">
        <div class="view-toolbar">
          <input class="search-input-lg" id="symSearchInput" placeholder="Filter symbols across all languages (class, function, method)...">
          <select class="input" id="symKindSelect" style="width:150px">
            <option value="">All kinds</option>
            <option value="class">class</option>
            <option value="function">function</option>
            <option value="method">method</option>
            <option value="async_function">async_function</option>
          </select>
          <span class="badge signal" id="symCountBadge">0 symbols</span>
        </div>
        <div class="split-body">
          <div class="list-pane" id="symList"></div>
          <div class="detail-pane" id="symDetail">
            <div class="empty-state">Select a symbol to view its signature, docstring, callers, and multi-hop blast radius.</div>
          </div>
        </div>
      </section>

      <!-- VIEW 4: CONTEXT PACK STUDIO -->
      <section class="view split-view" id="view-pack">
        <div class="pack-grid">
          <div class="pack-controls">
            <div>
              <div style="font-weight:600;font-size:15px;margin-bottom:4px">Context Pack Studio</div>
              <div style="color:var(--muted);font-size:12.5px">Build a query-ranked, token-budgeted bundle using cAST chunking + PageRank.</div>
            </div>
            <div class="field">
              <label for="packQuery">Focus query (leave empty for structural overview)</label>
              <input class="input" id="packQuery" placeholder="e.g. authentication token verification">
            </div>
            <div class="field">
              <label for="packBudget">Token budget: <strong id="packBudgetVal" style="font-family:var(--mono)">8,000</strong> tokens</label>
              <input type="range" id="packBudget" min="2000" max="32000" step="1000" value="8000" style="width:100%">
            </div>
            <div class="field">
              <label>Output format</label>
              <div class="seg" id="packFmtSeg">
                <button type="button" class="active" data-fmt="xml">XML</button>
                <button type="button" data-fmt="md">Markdown</button>
                <button type="button" data-fmt="json">JSON</button>
              </div>
            </div>
            <div style="display:flex;gap:8px">
              <button class="btn primary" id="buildPackBtn" type="button" style="flex:1;justify-content:center">Generate pack</button>
              <button class="btn" id="copyPackBtn" type="button">Copy</button>
            </div>
            <div class="stat-strip" id="packStats">
              <div class="stat-cell"><b id="pkTok">-</b><span>Packed tok</span></div>
              <div class="stat-cell"><b id="pkRatio">-</b><span>Compression</span></div>
              <div class="stat-cell"><b id="pkFiles">-</b><span>Files</span></div>
            </div>
          </div>
          <div class="detail-pane">
            <pre class="code-block" id="packOutput" style="flex:1">Click "Generate pack" to assemble a token-budgeted context bundle.</pre>
          </div>
        </div>
      </section>

      <!-- VIEW 5: MCP CONNECT & 10-TOOL LIVE TESTER -->
      <section class="view split-view" id="view-mcp">
        <div class="mcp-grid">
          <div class="mcp-left">
            <div>
              <div style="font-weight:600;font-size:15px;margin-bottom:4px">Connect codelore MCP</div>
              <div style="color:var(--muted);font-size:12.5px">Zero-dependency JSON-RPC 2.0 stdio server with 10 surgical tools.</div>
            </div>
            <div class="client-pills" id="mcpClients">
              <button class="client-pill active" data-client="claude" type="button">Claude Code</button>
              <button class="client-pill" data-client="cursor" type="button">Cursor</button>
              <button class="client-pill" data-client="codex" type="button">Codex</button>
              <button class="client-pill" data-client="windsurf" type="button">Windsurf</button>
              <button class="client-pill" data-client="antigravity" type="button">Antigravity</button>
            </div>
            <label class="chk" style="font-size:12.5px;color:var(--ink-2)">
              <input type="checkbox" id="usePyChk" checked>
              Use absolute Python executable (prevents GUI PATH errors)
            </label>
            <div id="claudeCliWrap">
              <div class="sec-title">CLI one-liner</div>
              <pre class="code-block" id="mcpCliCode" style="white-space:pre-wrap;word-break:break-all"></pre>
            </div>
            <div>
              <div class="sec-title" id="mcpSnippetTitle">Workspace config</div>
              <pre class="code-block" id="mcpSnippetCode" style="white-space:pre-wrap;word-break:break-all"></pre>
            </div>
            <div style="display:flex;gap:8px">
              <button class="btn" id="copyMcpBtn" type="button" style="flex:1;justify-content:center">Copy config</button>
              <button class="btn primary" id="writeMcpBtn" type="button" style="flex:1;justify-content:center">Write to workspace</button>
            </div>
          </div>

          <div class="mcp-right">
            <div style="display:flex;align-items:center;justify-content:space-between;gap:12px">
              <div>
                <div style="font-weight:600;font-size:15px">Live MCP Tool Playground</div>
                <div style="color:var(--muted);font-size:12.5px">Invoke any of the 10 MCP tools directly against this repository.</div>
              </div>
              <span class="badge signal" id="mcpLatency">10 tools</span>
            </div>
            <div style="display:flex;gap:8px">
              <select class="input" id="mcpToolSelect" style="flex:1"></select>
              <button class="btn primary" id="runMcpToolBtn" type="button">Run tool</button>
            </div>
            <div id="mcpToolDesc" style="font-size:12.5px;color:var(--muted)"></div>
            <div class="field">
              <label for="mcpArgsInput">Arguments (JSON)</label>
              <textarea class="code-input" id="mcpArgsInput">{}</textarea>
            </div>
            <pre class="code-block" id="mcpToolOutput" style="flex:1;min-height:240px">Select a tool and click "Run tool" to inspect the live MCP response.</pre>
          </div>
        </div>
      </section>
    </main>
  </div>

  <!-- Bottom Status Bar -->
  <footer class="statusbar">
    <div class="grp">
      <span><span class="status-dot" style="display:inline-block;margin-right:5px"></span>Localhost air-gap safe</span>
      <span id="sbStats">-</span>
      <span id="sbLangs">-</span>
    </div>
    <div class="grp">
      <span id="sbMode">ranking: BM25F + PageRank</span>
      <span>10 MCP tools</span>
    </div>
  </footer>
</div>

<!-- Global Command Palette (Ctrl+K / Cmd+K) -->
<div class="palette-backdrop" id="paletteModal">
  <div class="palette" role="dialog" aria-label="Command palette">
    <input class="palette-input" id="paletteInput" placeholder="Jump to file, symbol, or view..." autocomplete="off">
    <div class="palette-list" id="paletteList"></div>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>
(() => {
  const LANG_COLORS = {
    python: '#38bdf8',
    typescript: '#22d3ee',
    javascript: '#facc15',
    go: '#34d399',
    rust: '#fb923c',
    java: '#f472b6',
    kotlin: '#c084fc',
    c: '#94a3b8',
    cpp: '#a78bfa',
    sql: '#2dd4bf',
    json: '#64748b',
  };

  const state = {
    overview: null,
    selectedPath: null,
    selectedFileDetail: null,
    impactMap: new Map(), // path -> hop (0=seed, 1=direct, 2+=transitive)
    affectedTests: new Set(),
    inspTab: 'impact',
    packFmt: 'xml',
    mcpClient: 'claude',
    mcpConfig: null,
    allSymbols: [],
    // Graph simulation state
    nodes: [],
    edges: [],
    nodeById: new Map(),
    cam: { x: 0, y: 0, zoom: 1 },
    dragNode: null,
    panning: false,
    panStart: { x: 0, y: 0 },
    hoverNode: null,
    animAlpha: 1.0,
    pulseT: 0,
    paletteItems: [],
    paletteIdx: 0,
  };

  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

  function toast(msg) {
    const el = $('toast');
    el.textContent = msg;
    el.classList.add('show');
    clearTimeout(toast._t);
    toast._t = setTimeout(() => el.classList.remove('show'), 2200);
  }

  async function api(url, opts) {
    const r = await fetch(url, opts);
    const data = await r.json();
    if (!r.ok) throw new Error(data.error || `HTTP ${r.status}`);
    return data;
  }

  // Single-pass offline syntax highlighter (cannot corrupt HTML tags)
  const SYNTAX_RE = /(#[^\n]*|\/\/[^\n]*)|("(?:\\.|[^"\n])*"|'(?:\\.|[^'\n])*')|\b(def|async|await|class|return|import|from|export|function|const|let|var|if|elif|else|for|while|try|except|finally|with|as|pub|fn|struct|impl|use|package|func|type|interface|true|false|None|null|True|False|pass|raise|yield)\b|\b(\d+(?:\.\d+)?)\b/g;
  function highlightCode(src) {
    let out = '';
    let last = 0;
    let m;
    SYNTAX_RE.lastIndex = 0;
    while ((m = SYNTAX_RE.exec(src)) !== null) {
      if (m.index > last) out += esc(src.slice(last, m.index));
      if (m[1]) out += `<span class="tok-com">${esc(m[1])}</span>`;
      else if (m[2]) out += `<span class="tok-str">${esc(m[2])}</span>`;
      else if (m[3]) out += `<span class="tok-kw">${esc(m[3])}</span>`;
      else if (m[4]) out += `<span class="tok-num">${esc(m[4])}</span>`;
      last = SYNTAX_RE.lastIndex;
    }
    if (last < src.length) out += esc(src.slice(last));
    return out;
  }

  function cleanDoc(doc) {
    if (!doc) return '';
    const firstPara = String(doc).split(/\n\s*\n/)[0].replace(/\s+/g, ' ').trim();
    if (firstPara.length <= 210) return firstPara;
    return firstPara.slice(0, 207).replace(/\s+\S*$/, '') + '...';
  }

  // ---------- VIEW SWITCHING ----------
  function switchView(name) {
    document.querySelectorAll('.rail-btn[data-view]').forEach((b) => {
      b.classList.toggle('active', b.dataset.view === name);
    });
    document.querySelectorAll('.view').forEach((v) => {
      v.classList.toggle('active', v.id === 'view-' + name);
    });
    if (name === 'graph') {
      resizeCanvas();
      drawGraph();
    } else if (name === 'symbols' && !state.allSymbols.length) {
      loadSymbols('');
    } else if (name === 'mcp' && !state.mcpConfig) {
      refreshMcpSetup(false);
    } else if (name === 'search') {
      $('searchInput').focus();
    }
  }

  document.querySelectorAll('.rail-btn[data-view]').forEach((btn) => {
    btn.addEventListener('click', () => switchView(btn.dataset.view));
  });
  $('quickMcpBtn').addEventListener('click', () => switchView('mcp'));
  $('toggleSideBtn').addEventListener('click', () => {
    $('fileSidebar').classList.toggle('collapsed');
    setTimeout(() => { resizeCanvas(); drawGraph(); }, 20);
  });

  // Theme toggle
  $('themeBtn').addEventListener('click', () => {
    const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.theme = next;
    drawGraph();
  });

  // ---------- LOAD OVERVIEW & BUILD GRAPH ----------
  async function loadOverview() {
    const data = await api('/api/overview');
    state.overview = data;
    $('wsName').textContent = data.workspace_name;
    $('verTag').textContent = 'v' + data.version;
    $('hudFiles').textContent = data.stats.files;
    $('hudEdges').textContent = data.stats.edges;
    $('hudSymbols').textContent = data.stats.symbols;
    $('sbStats').textContent = `${data.stats.files} files · ${data.stats.edges} edges · ~${data.stats.estimated_tokens.toLocaleString()} tok`;
    const topLangs = Object.entries(data.languages).slice(0, 4).map(([k, v]) => `${k}:${v}`).join(' ');
    $('sbLangs').textContent = topLangs;
    $('sbMode').textContent = `ranking: ${data.ranking_mode} (BM25F + PageRank)`;

    initGraphData(data.nodes, data.edges);
    renderFileList();
    populateSearchHints(data.nodes);
    populateMcpTools(data.mcp_tools);
  }

  function populateSearchHints(nodes) {
    const hints = $('searchHints');
    const top = [...nodes].filter((n) => !n.is_test).sort((a, b) => b.pagerank - a.pagerank).slice(0, 4);
    const queries = top.map((n) => n.label.replace(/\.[^.]+$/, '').replace(/[_-]+/g, ' '));
    hints.innerHTML = '';
    queries.forEach((q) => {
      const b = document.createElement('button');
      b.className = 'link-pill';
      b.textContent = q;
      b.onclick = () => { $('searchInput').value = q; runSearch(); };
      hints.appendChild(b);
    });
  }

  // ---------- FILE EXPLORER ----------
  function renderFileList() {
    const q = $('fileFilter').value.trim().toLowerCase();
    const hideTests = $('hideTestsChk').checked;
    const nodes = (state.overview?.nodes || [])
      .filter((n) => (!hideTests || !n.is_test) && (!q || n.id.toLowerCase().includes(q)))
      .sort((a, b) => (b.pagerank - a.pagerank) || a.id.localeCompare(b.id));
    $('fileCountLbl').textContent = `${nodes.length} files`;
    const list = $('fileList');
    list.innerHTML = '';
    for (const n of nodes) {
      const div = document.createElement('div');
      div.className = 'file-item' + (state.selectedPath === n.id ? ' selected' : '');
      const color = n.is_test ? '#64748b' : (LANG_COLORS[n.language] || '#94a3b8');
      const dir = n.id.includes('/') ? n.id.slice(0, n.id.lastIndexOf('/')) : '.';
      div.innerHTML = `
        <span class="lang-dot" style="background:${color}"></span>
        <div style="min-width:0">
          <div class="file-name">${esc(n.label)}</div>
          <span class="file-dir">${esc(dir)}</span>
        </div>
        <span class="pr-val">${n.pagerank > 0 ? n.pagerank.toFixed(2) : ''}</span>
      `;
      div.onclick = () => selectNode(n.id, true);
      list.appendChild(div);
    }
  }
  $('fileFilter').addEventListener('input', renderFileList);
  $('hideTestsChk').addEventListener('change', () => { renderFileList(); drawGraph(); });

  // ---------- FORCE-DIRECTED GRAPH CANVAS ----------
  const canvas = $('graphCanvas');
  const ctx = canvas.getContext('2d');

  function resizeCanvas() {
    const rect = $('canvasStage').getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.max(1, Math.floor(rect.width * dpr));
    canvas.height = Math.max(1, Math.floor(rect.height * dpr));
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  window.addEventListener('resize', () => { resizeCanvas(); drawGraph(); });

  function initGraphData(rawNodes, rawEdges) {
    // Deterministic seeded spiral init grouped by directory
    const dirs = [...new Set(rawNodes.map((n) => n.dir))];
    const dirAngle = new Map(dirs.map((d, i) => [d, (i / Math.max(1, dirs.length)) * Math.PI * 2]));
    const count = Math.max(1, rawNodes.length);
    const spread = Math.min(540, 200 + Math.sqrt(count) * 48);

    state.nodes = rawNodes.map((n, i) => {
      const baseA = dirAngle.get(n.dir) || 0;
      const jitterA = ((i * 2.39996) % (Math.PI * 2)) * 0.35;
      const r = (1 - n.pagerank * 0.48) * spread * (0.50 + ((i * 37) % 100) / 145);
      return {
        ...n,
        x: Math.cos(baseA + jitterA) * r,
        y: Math.sin(baseA + jitterA) * r,
        vx: 0,
        vy: 0,
        radius: 6.5 + Math.min(11, n.pagerank * 10 + Math.sqrt(n.in_degree) * 1.4),
      };
    });
    state.nodeById = new Map(state.nodes.map((n) => [n.id, n]));
    state.edges = rawEdges
      .map((e) => ({ source: state.nodeById.get(e.source), target: state.nodeById.get(e.target), kind: e.kind }))
      .filter((e) => e.source && e.target);

    // Run 130 warm-up physics steps so the constellation opens airy & settled
    for (let s = 0; s < 130; s++) stepPhysics(0.95 * (1 - s / 135));
    state.animAlpha = 0.16;
    resizeCanvas();
    fitView();
  }

  function stepPhysics(alpha) {
    const nodes = state.nodes;
    const n = nodes.length;
    if (!n) return;
    const repulse = n > 120 ? 3400 : 6800;
    for (let i = 0; i < n; i++) {
      const a = nodes[i];
      for (let j = i + 1; j < n; j++) {
        const b = nodes[j];
        let dx = b.x - a.x;
        let dy = b.y - a.y;
        let d2 = dx * dx + dy * dy + 25;
        if (d2 > 360000) continue;
        const d = Math.sqrt(d2);
        let f = (repulse * alpha) / d2;
        const minDist = (a.radius + b.radius) * 3.8;
        if (d < minDist) f += (minDist - d) * 0.18 * alpha;
        const fx = (dx / d) * f;
        const fy = (dy / d) * f;
        a.vx -= fx; a.vy -= fy;
        b.vx += fx; b.vy += fy;
      }
    }
    for (const e of state.edges) {
      const dx = e.target.x - e.source.x;
      const dy = e.target.y - e.source.y;
      const d = Math.sqrt(dx * dx + dy * dy) || 1;
      const ideal = e.kind === 'import' ? 155 : 205;
      const f = (d - ideal) * 0.014 * alpha;
      const fx = (dx / d) * f;
      const fy = (dy / d) * f;
      e.source.vx += fx; e.source.vy += fy;
      e.target.vx -= fx; e.target.vy -= fy;
    }
    for (const node of nodes) {
      if (node === state.dragNode) { node.vx = 0; node.vy = 0; continue; }
      node.vx += -node.x * 0.005 * alpha;
      node.vy += -node.y * 0.005 * alpha;
      node.vx *= 0.82; node.vy *= 0.82;
      node.x += node.vx; node.y += node.vy;
    }
  }

  function fitView() {
    const rect = $('canvasStage').getBoundingClientRect();
    const visible = state.nodes.filter((n) => !$('hideTestsChk').checked || !n.is_test);
    if (!visible.length) return;
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    for (const n of visible) {
      minX = Math.min(minX, n.x - 56); maxX = Math.max(maxX, n.x + 56);
      minY = Math.min(minY, n.y - 56); maxY = Math.max(maxY, n.y + 56);
    }
    const rightReserve = state.selectedPath ? 450 : 60;
    const leftReserve = 50;
    const availW = Math.max(220, rect.width - rightReserve - leftReserve);
    const availH = Math.max(220, rect.height - 150);
    const zoom = Math.max(0.32, Math.min(1.45, Math.min(availW / (maxX - minX || 1), availH / (maxY - minY || 1))));
    const cx = (minX + maxX) / 2;
    const cy = (minY + maxY) / 2;
    const centerScreenX = leftReserve + availW / 2;
    const centerScreenY = 74 + availH / 2;
    state.cam = {
      zoom,
      x: centerScreenX - cx * zoom,
      y: centerScreenY - cy * zoom,
    };
    drawGraph();
  }

  function screenToWorld(sx, sy) {
    return { x: (sx - state.cam.x) / state.cam.zoom, y: (sy - state.cam.y) / state.cam.zoom };
  }

  function cssVar(name) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  }

  function drawGraph() {
    const rect = $('canvasStage').getBoundingClientRect();
    ctx.clearRect(0, 0, rect.width, rect.height);
    const hideTests = $('hideTestsChk').checked;
    const hasFocus = Boolean(state.selectedPath);
    const dark = document.documentElement.dataset.theme !== 'light';
    const cSignal = cssVar('--signal');
    const cImpact = cssVar('--impact');
    const cOk = cssVar('--ok');
    const cInk = cssVar('--ink');

    ctx.save();
    ctx.translate(state.cam.x, state.cam.y);
    ctx.scale(state.cam.zoom, state.cam.zoom);

    // 1. Edges
    for (const e of state.edges) {
      if (hideTests && (e.source.is_test || e.target.is_test)) continue;
      const sHop = state.impactMap.get(e.source.id);
      const tHop = state.impactMap.get(e.target.id);
      const activeEdge = hasFocus && sHop !== undefined && tHop !== undefined;

      ctx.beginPath();
      const mx = (e.source.x + e.target.x) / 2 - (e.target.y - e.source.y) * 0.08;
      const my = (e.source.y + e.target.y) / 2 + (e.target.x - e.source.x) * 0.08;
      ctx.moveTo(e.source.x, e.source.y);
      ctx.quadraticCurveTo(mx, my, e.target.x, e.target.y);

      if (activeEdge) {
        const isDirect = sHop <= 1 && tHop <= 1;
        ctx.strokeStyle = isDirect ? cSignal : cImpact;
        ctx.lineWidth = isDirect ? 1.8 / state.cam.zoom : 1.3 / state.cam.zoom;
        ctx.globalAlpha = 0.85;
      } else {
        ctx.strokeStyle = dark ? 'rgba(148,163,184,0.22)' : 'rgba(51,65,85,0.20)';
        ctx.lineWidth = (e.kind === 'import' ? 1.0 : 0.7) / state.cam.zoom;
        ctx.globalAlpha = hasFocus ? 0.10 : 0.75;
      }
      ctx.stroke();

      // Subtle directional flow dot on active blast-radius edges
      if (activeEdge) {
        const t = (state.pulseT % 1);
        const px = (1 - t) * (1 - t) * e.source.x + 2 * (1 - t) * t * mx + t * t * e.target.x;
        const py = (1 - t) * (1 - t) * e.source.y + 2 * (1 - t) * t * my + t * t * e.target.y;
        ctx.beginPath();
        ctx.arc(px, py, 2.5 / state.cam.zoom, 0, Math.PI * 2);
        ctx.fillStyle = (sHop <= 1 && tHop <= 1) ? cSignal : cImpact;
        ctx.globalAlpha = 0.95;
        ctx.fill();
      }
    }

    // 2. Nodes
    ctx.globalAlpha = 1;
    for (const n of state.nodes) {
      if (hideTests && n.is_test) continue;
      const hop = state.impactMap.get(n.id);
      const isSelected = n.id === state.selectedPath;
      const isHover = state.hoverNode && state.hoverNode.id === n.id;
      const isTestHit = state.affectedTests.has(n.id);

      let fill = n.is_test ? '#64748b' : (LANG_COLORS[n.language] || '#94a3b8');
      let alpha = 0.92;
      if (hasFocus) {
        if (isSelected) { fill = cSignal; alpha = 1; }
        else if (isTestHit) { fill = cOk; alpha = 1; }
        else if (hop === 1) { fill = cSignal; alpha = 0.95; }
        else if (hop >= 2) { fill = cImpact; alpha = 0.95; }
        else { alpha = 0.16; }
      }

      ctx.globalAlpha = alpha;
      if (isSelected || isHover) {
        ctx.beginPath();
        ctx.arc(n.x, n.y, n.radius + 6, 0, Math.PI * 2);
        ctx.fillStyle = isSelected ? 'rgba(56,189,248,0.22)' : 'rgba(148,163,184,0.18)';
        ctx.fill();
      }

      ctx.beginPath();
      ctx.arc(n.x, n.y, n.radius, 0, Math.PI * 2);
      ctx.fillStyle = fill;
      ctx.fill();
      ctx.lineWidth = isSelected ? 2 : 1;
      ctx.strokeStyle = isSelected ? '#ffffff' : (dark ? '#080b11' : '#ffffff');
      ctx.stroke();

      // Crisp pill-backed labels: avoid clutter by prioritizing selected/hop-1/hover/hubs
      const showLabel = hasFocus
        ? (isSelected || isHover || hop === 1 || isTestHit)
        : (isHover || n.pagerank >= 0.22 || state.cam.zoom >= 1.15 || state.nodes.length <= 28);
      if (showLabel) {
        const fontSize = Math.max(9.5, Math.min(12.5, 11 / Math.sqrt(state.cam.zoom)));
        ctx.font = `${isSelected ? 600 : 500} ${fontSize}px ${cssVar('--mono')}`;
        const tw = ctx.measureText(n.label).width;
        const px = 5 / Math.sqrt(state.cam.zoom);
        const py = 2.5 / Math.sqrt(state.cam.zoom);
        const ly = n.y + n.radius + fontSize + 5;
        ctx.globalAlpha = dark ? 0.82 : 0.90;
        ctx.fillStyle = dark ? '#080b11' : '#ffffff';
        ctx.fillRect(n.x - tw / 2 - px, ly - fontSize + 1 - py, tw + px * 2, fontSize + py * 2);
        ctx.textAlign = 'center';
        ctx.fillStyle = isSelected ? cSignal : cInk;
        ctx.globalAlpha = 0.96;
        ctx.fillText(n.label, n.x, ly);
      }
    }
    ctx.restore();
  }

  function tick() {
    if (state.animAlpha > 0.01) {
      stepPhysics(state.animAlpha);
      state.animAlpha *= 0.94;
      drawGraph();
    } else if (state.selectedPath) {
      state.pulseT += 0.008;
      drawGraph();
    }
    requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);

  function hitTest(sx, sy) {
    const w = screenToWorld(sx, sy);
    const hideTests = $('hideTestsChk').checked;
    for (let i = state.nodes.length - 1; i >= 0; i--) {
      const n = state.nodes[i];
      if (hideTests && n.is_test) continue;
      const dx = w.x - n.x, dy = w.y - n.y;
      const r = n.radius + 5;
      if (dx * dx + dy * dy <= r * r) return n;
    }
    return null;
  }

  canvas.addEventListener('mousedown', (ev) => {
    const rect = canvas.getBoundingClientRect();
    const sx = ev.clientX - rect.left, sy = ev.clientY - rect.top;
    const hit = hitTest(sx, sy);
    if (hit) {
      state.dragNode = hit;
      state.dragMoved = false;
      state.panStart = { x: sx, y: sy };
    } else {
      state.panning = true;
      state.panStart = { x: ev.clientX - state.cam.x, y: ev.clientY - state.cam.y };
    }
  });
  window.addEventListener('mousemove', (ev) => {
    const rect = canvas.getBoundingClientRect();
    const sx = ev.clientX - rect.left, sy = ev.clientY - rect.top;
    if (state.dragNode) {
      if (Math.hypot(sx - state.panStart.x, sy - state.panStart.y) > 4) state.dragMoved = true;
      const w = screenToWorld(sx, sy);
      state.dragNode.x = w.x; state.dragNode.y = w.y;
      state.animAlpha = Math.max(state.animAlpha, 0.12);
      drawGraph();
    } else if (state.panning) {
      state.cam.x = ev.clientX - state.panStart.x;
      state.cam.y = ev.clientY - state.panStart.y;
      drawGraph();
    } else if (ev.target === canvas) {
      const hit = hitTest(sx, sy);
      if (hit !== state.hoverNode) {
        state.hoverNode = hit;
        canvas.style.cursor = hit ? 'pointer' : 'grab';
        drawGraph();
      }
    }
  });
  window.addEventListener('mouseup', () => {
    if (state.dragNode && !state.dragMoved) {
      selectNode(state.dragNode.id, false);
    }
    state.dragNode = null;
    state.panning = false;
  });
  canvas.addEventListener('wheel', (ev) => {
    ev.preventDefault();
    const rect = canvas.getBoundingClientRect();
    const sx = ev.clientX - rect.left, sy = ev.clientY - rect.top;
    const factor = ev.deltaY < 0 ? 1.12 : 0.89;
    const nextZoom = Math.max(0.25, Math.min(3.0, state.cam.zoom * factor));
    state.cam.x = sx - (sx - state.cam.x) * (nextZoom / state.cam.zoom);
    state.cam.y = sy - (sy - state.cam.y) * (nextZoom / state.cam.zoom);
    state.cam.zoom = nextZoom;
    drawGraph();
  }, { passive: false });

  $('fitGraphBtn').addEventListener('click', fitView);
  $('clearSelBtn').addEventListener('click', clearSelection);
  $('closeInspBtn').addEventListener('click', clearSelection);

  function clearSelection() {
    state.selectedPath = null;
    state.selectedFileDetail = null;
    state.impactMap.clear();
    state.affectedTests.clear();
    $('inspector').classList.add('hidden');
    $('hudSelection').style.display = 'none';
    renderFileList();
    drawGraph();
  }

  async function selectNode(relpath, centerOnNode) {
    state.selectedPath = relpath;
    renderFileList();
    $('inspector').classList.remove('hidden');
    $('inspPath').textContent = relpath;
    $('inspBody').innerHTML = '<div style="color:var(--muted)">Loading AST &amp; blast radius...</div>';

    try {
      const detail = await api(`/api/file?path=${encodeURIComponent(relpath)}`);
      state.selectedFileDetail = detail;
      state.impactMap.clear();
      state.affectedTests.clear();
      state.impactMap.set(relpath, 0);
      for (const p of detail.impact.direct_dependents || []) state.impactMap.set(p, 1);
      for (const item of detail.impact.transitive_dependents || []) state.impactMap.set(item.path, item.hops);
      for (const t of detail.impact.affected_tests || []) state.affectedTests.add(t);

      const risk = detail.impact.risk_level || 'low';
      $('inspMeta').innerHTML = `
        <span class="badge ${risk}">${risk} risk</span>
        <span>${esc(detail.language)}</span>
        <span>${detail.lines} lines</span>
        <span>${detail.impact.total_impacted_files} impacted</span>
      `;
      $('hudSelection').style.display = 'inline-flex';
      $('hudSelection').innerHTML = `Focus: <strong>${esc(relpath)}</strong> · ${detail.impact.total_impacted_files} impacted (${risk} risk)`;

      if (centerOnNode) {
        fitView();
      }
      renderInspectorBody();
      drawGraph();
    } catch (err) {
      $('inspBody').innerHTML = `<div style="color:var(--danger)">${esc(err.message)}</div>`;
    }
  }

  document.querySelectorAll('.tab-btn[data-itab]').forEach((b) => {
    b.addEventListener('click', () => {
      state.inspTab = b.dataset.itab;
      document.querySelectorAll('.tab-btn[data-itab]').forEach((x) => x.classList.toggle('active', x === b));
      renderInspectorBody();
    });
  });

  function renderInspectorBody() {
    const d = state.selectedFileDetail;
    if (!d) return;
    const body = $('inspBody');
    if (state.inspTab === 'impact') {
      const imp = d.impact;
      const pills = (arr, cls = '') => arr.length
        ? arr.map((p) => `<button class="link-pill ${cls}" data-jump="${esc(p)}">${esc(p)}</button>`).join('')
        : '<span style="color:var(--muted);font-size:12px">None</span>';
      const transPills = (imp.transitive_dependents || []).length
        ? imp.transitive_dependents.map((x) => `<button class="link-pill hop2" data-jump="${esc(x.path)}">${esc(x.path)} (hop ${x.hops})</button>`).join('')
        : '<span style="color:var(--muted);font-size:12px">None</span>';
      body.innerHTML = `
        ${d.module_doc ? `<div style="color:var(--ink-2);font-size:12.5px">${esc(cleanDoc(d.module_doc))}</div>` : ''}
        <div>
          <div class="sec-title">Direct dependents (hop 1 · ${imp.direct_dependents.length})</div>
          <div class="pill-list">${pills(imp.direct_dependents)}</div>
        </div>
        <div>
          <div class="sec-title">Transitive blast radius (hop 2-3 · ${imp.transitive_dependents.length})</div>
          <div class="pill-list">${transPills}</div>
        </div>
        <div>
          <div class="sec-title">Affected tests to run (${imp.affected_tests.length})</div>
          <div class="pill-list">${pills(imp.affected_tests, 'test')}</div>
        </div>
        <div>
          <div class="sec-title">Outgoing workspace imports (${d.deps.imports.length})</div>
          <div class="pill-list">${pills(d.deps.imports)}</div>
        </div>
      `;
      body.querySelectorAll('[data-jump]').forEach((btn) => {
        btn.onclick = () => selectNode(btn.dataset.jump, true);
      });
    } else if (state.inspTab === 'symbols') {
      if (!d.symbols.length) {
        body.innerHTML = '<div style="color:var(--muted)">No extracted symbols in this file.</div>';
        return;
      }
      body.innerHTML = d.symbols.map((s) => `
        <div class="sym-row" data-sym="${esc(s.name)}">
          <span class="sym-name">${esc(s.qualname)}${esc(s.signature ? s.signature.slice(0, 42) : '')}</span>
          <span class="sym-kind">${esc(s.kind)} · L${s.lineno}</span>
        </div>
      `).join('');
      body.querySelectorAll('[data-sym]').forEach((row) => {
        row.onclick = () => {
          switchView('symbols');
          $('symSearchInput').value = row.dataset.sym;
          loadSymbols(row.dataset.sym);
        };
      });
    } else {
      body.innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center">
          <span style="font-size:12px;color:var(--muted)">${d.truncated ? 'Showing cAST / head excerpt (6,000 chars)' : 'Full file'}</span>
          <button class="btn" id="copyFileSrcBtn" type="button">Copy</button>
        </div>
        <pre class="code-block">${highlightCode(d.excerpt)}</pre>
      `;
      $('copyFileSrcBtn').onclick = () => { navigator.clipboard?.writeText(d.excerpt); toast('Copied source'); };
    }
  }

  // ---------- VIEW 2: LIVE SEARCH ----------
  let searchTimer = null;
  async function runSearch() {
    const q = $('searchInput').value.trim();
    if (!q) return;
    try {
      const data = await api(`/api/search?q=${encodeURIComponent(q)}&top=15`);
      $('searchLatency').textContent = `${data.latency_ms} ms · ${data.results.length} hits`;
      const list = $('searchResults');
      if (!data.results.length) {
        list.innerHTML = '<div class="empty-state">No matching files found.</div>';
        return;
      }
      const maxSc = Math.max(...data.results.map((r) => r.score), 0.001);
      list.innerHTML = '';
      data.results.forEach((r, i) => {
        const div = document.createElement('div');
        div.className = 'result-row' + (i === 0 ? ' active' : '');
        const pct = Math.max(6, Math.round((r.score / maxSc) * 100));
        div.innerHTML = `
          <div class="result-top">
            <span class="result-path">${esc(r.path)}</span>
            <span class="result-score">${r.score.toFixed(3)}</span>
          </div>
          <div class="score-bar"><i style="width:${pct}%"></i></div>
          <div class="tag-row">${(r.matches || []).slice(0, 6).map((m) => `<span class="tag">${esc(m)}</span>`).join('')}</div>
        `;
        div.onclick = () => {
          list.querySelectorAll('.result-row').forEach((el) => el.classList.remove('active'));
          div.classList.add('active');
          renderSearchDetail(r);
        };
        list.appendChild(div);
      });
      renderSearchDetail(data.results[0]);
    } catch (err) {
      toast(err.message);
    }
  }

  function renderSearchDetail(r) {
    const pane = $('searchDetail');
    pane.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap">
        <div>
          <div style="font-family:var(--mono);font-size:15px;font-weight:600">${esc(r.path)}</div>
          <div style="font-size:12px;color:var(--muted);margin-top:3px">
            score ${r.score.toFixed(3)} ${r.graph_score != null ? `· graph ${r.graph_score.toFixed(3)}` : ''}
            ${r.savings_pct > 0 ? `· cAST saved ${r.savings_pct}% tokens (${r.chunk_chars.toLocaleString()} / ${r.orig_chars.toLocaleString()} chars)` : ''}
          </div>
        </div>
        <div style="display:flex;gap:8px">
          <button class="btn" id="openInGraphBtn" type="button">Inspect in graph</button>
          <button class="btn" id="copyChunkBtn" type="button">Copy chunk</button>
        </div>
      </div>
      ${r.doc ? `<div style="color:var(--ink-2);font-size:13px">${esc(r.doc)}</div>` : ''}
      ${r.summary ? `<div style="padding:10px 12px;border-radius:8px;background:var(--surface);border:1px solid var(--hairline);font-size:12.5px;color:var(--ink-2)">${esc(r.summary)}</div>` : ''}
      <pre class="code-block" style="flex:1">${highlightCode(r.chunk || '(Click Inspect in graph to view full file)')}</pre>
    `;
    $('openInGraphBtn').onclick = () => { switchView('graph'); selectNode(r.path, true); };
    $('copyChunkBtn').onclick = () => { navigator.clipboard?.writeText(r.chunk || ''); toast('Copied cAST chunk'); };
  }

  $('runSearchBtn').addEventListener('click', runSearch);
  $('searchInput').addEventListener('input', () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(runSearch, 180);
  });
  $('searchInput').addEventListener('keydown', (e) => { if (e.key === 'Enter') runSearch(); });

  // ---------- VIEW 3: SYMBOLS ----------
  async function loadSymbols(q) {
    const kind = $('symKindSelect').value;
    const data = await api(`/api/symbols?q=${encodeURIComponent(q)}&kind=${encodeURIComponent(kind)}&limit=100`);
    state.allSymbols = data.symbols;
    $('symCountBadge').textContent = `${data.count} / ${data.total_definitions} defs`;
    const list = $('symList');
    list.innerHTML = '';
    data.symbols.forEach((s, i) => {
      const row = document.createElement('div');
      row.className = 'result-row' + (i === 0 ? ' active' : '');
      row.innerHTML = `
        <div class="result-top">
          <span class="result-path">${esc(s.qualname)}</span>
          <span class="tag">${esc(s.kind)}</span>
        </div>
        <div style="display:flex;justify-content:space-between;font-size:11.5px;color:var(--muted);margin-top:4px;font-family:var(--mono)">
          <span>${esc(s.path)}:${s.lineno}</span>
          <span>${s.caller_count} refs</span>
        </div>
      `;
      row.onclick = () => {
        list.querySelectorAll('.result-row').forEach((el) => el.classList.remove('active'));
        row.classList.add('active');
        showSymbolImpact(s);
      };
      list.appendChild(row);
    });
    if (data.symbols.length) showSymbolImpact(data.symbols[0]);
  }

  async function showSymbolImpact(sym) {
    const pane = $('symDetail');
    pane.innerHTML = '<div style="color:var(--muted)">Computing blast radius...</div>';
    const imp = await api(`/api/impact?target=${encodeURIComponent(sym.name)}&depth=3`);
    pane.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px">
        <div>
          <div style="font-family:var(--mono);font-size:16px;font-weight:700">${esc(sym.qualname)}</div>
          <div style="font-family:var(--mono);font-size:12px;color:var(--muted);margin-top:4px">${esc(sym.path)}:${sym.lineno}-${sym.end_lineno} · ${esc(sym.kind)}</div>
        </div>
        <div style="display:flex;gap:8px;align-items:center">
          <span class="badge ${imp.risk_level}">${imp.risk_level} risk</span>
          <button class="btn" id="symGraphBtn" type="button">Open file in graph</button>
        </div>
      </div>
      ${sym.signature ? `<pre class="code-block" style="padding:9px 12px">${highlightCode(sym.qualname + sym.signature)}</pre>` : ''}
      ${sym.doc ? `<div style="color:var(--ink-2);font-size:13px">${esc(sym.doc)}</div>` : ''}
      <div>
        <div class="sec-title">Callers &amp; references (${imp.direct_callers.length})</div>
        <div class="pill-list">
          ${imp.direct_callers.length ? imp.direct_callers.map((c) => `<button class="link-pill" data-j="${esc(c.path)}">${esc(c.path)}:${c.lineno} (${esc(c.caller)} · ${esc(c.kind)})</button>`).join('') : '<span style="color:var(--muted);font-size:12px">No cross-file callers detected</span>'}
        </div>
      </div>
      <div>
        <div class="sec-title">Affected tests (${imp.affected_tests.length})</div>
        <div class="pill-list">
          ${imp.affected_tests.length ? imp.affected_tests.map((t) => `<button class="link-pill test" data-j="${esc(t)}">${esc(t)}</button>`).join('') : '<span style="color:var(--muted);font-size:12px">None</span>'}
        </div>
      </div>
    `;
    $('symGraphBtn').onclick = () => { switchView('graph'); selectNode(sym.path, true); };
    pane.querySelectorAll('[data-j]').forEach((b) => { b.onclick = () => { switchView('graph'); selectNode(b.dataset.j, true); }; });
  }

  let symTimer = null;
  $('symSearchInput').addEventListener('input', () => {
    clearTimeout(symTimer);
    symTimer = setTimeout(() => loadSymbols($('symSearchInput').value), 160);
  });
  $('symKindSelect').addEventListener('change', () => loadSymbols($('symSearchInput').value));

  // ---------- VIEW 4: PACK STUDIO ----------
  $('packBudget').addEventListener('input', () => {
    $('packBudgetVal').textContent = Number($('packBudget').value).toLocaleString();
  });
  $('packFmtSeg').querySelectorAll('button').forEach((b) => {
    b.addEventListener('click', () => {
      state.packFmt = b.dataset.fmt;
      $('packFmtSeg').querySelectorAll('button').forEach((x) => x.classList.toggle('active', x === b));
    });
  });
  async function generatePack() {
    const q = $('packQuery').value.trim();
    const budget = $('packBudget').value;
    $('packOutput').textContent = 'Building context pack...';
    const data = await api(`/api/pack?q=${encodeURIComponent(q)}&budget=${budget}&format=${state.packFmt}`);
    $('pkTok').textContent = data.estimated_tokens.toLocaleString();
    $('pkRatio').textContent = `${data.compression_ratio}x`;
    $('pkFiles').textContent = `${data.files_included.length}/${data.total_workspace_files}`;
    $('packOutput').textContent = data.content;
    toast(`Packed ${data.files_included.length} files (${data.compression_ratio}x smaller)`);
  }
  $('buildPackBtn').addEventListener('click', generatePack);
  $('copyPackBtn').addEventListener('click', () => {
    navigator.clipboard?.writeText($('packOutput').textContent);
    toast('Copied context pack');
  });

  // ---------- VIEW 5: MCP CONNECT & PLAYGROUND ----------
  const DEFAULT_TOOL_ARGS = {
    codelore_map: { budget_chars: 3000 },
    codelore_search: { query: 'ranking pagerank', top_k: 5 },
    codelore_symbol: { name: 'rank' },
    codelore_callers: { symbol: 'apply_patch' },
    codelore_read_chunks: { path: '', query: 'main', budget_chars: 3000 },
    codelore_deps: { path: '' },
    codelore_impact: { target: '', max_depth: 3 },
    codelore_diff_context: {},
    codelore_pack: { query: '', budget_tokens: 4000, format: 'xml' },
    codelore_patch: { path: 'README.md', search: '', replace: '', dry_run: true },
  };

  function populateMcpTools(tools) {
    const sel = $('mcpToolSelect');
    sel.innerHTML = '';
    const firstFile = state.overview?.nodes?.find((n) => !n.is_test)?.id || '';
    DEFAULT_TOOL_ARGS.codelore_read_chunks.path = firstFile;
    DEFAULT_TOOL_ARGS.codelore_deps.path = firstFile;
    DEFAULT_TOOL_ARGS.codelore_impact.target = firstFile;
    for (const t of tools) {
      const opt = document.createElement('option');
      opt.value = t.name;
      opt.textContent = t.name;
      sel.appendChild(opt);
    }
    updateSelectedTool();
  }

  function updateSelectedTool() {
    const name = $('mcpToolSelect').value;
    const spec = (state.overview?.mcp_tools || []).find((t) => t.name === name);
    $('mcpToolDesc').textContent = spec ? spec.description : '';
    $('mcpArgsInput').value = JSON.stringify(DEFAULT_TOOL_ARGS[name] || {}, null, 2);
  }
  $('mcpToolSelect').addEventListener('change', updateSelectedTool);

  async function runMcpTool() {
    const name = $('mcpToolSelect').value;
    let args = {};
    try { args = JSON.parse($('mcpArgsInput').value || '{}'); }
    catch { toast('Invalid JSON arguments'); return; }
    $('mcpToolOutput').textContent = 'Running...';
    const res = await api('/api/mcp/call', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, arguments: args }),
    });
    $('mcpLatency').textContent = `${res.latency_ms} ms`;
    $('mcpToolOutput').textContent = res.text;
  }
  $('runMcpToolBtn').addEventListener('click', runMcpTool);

  async function refreshMcpSetup(write) {
    const data = await api('/api/setup', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ client: state.mcpClient, use_python: $('usePyChk').checked, write }),
    });
    state.mcpConfig = data;
    $('claudeCliWrap').style.display = state.mcpClient === 'claude' ? 'block' : 'none';
    $('mcpCliCode').textContent = data.claude_cli;
    const isToml = state.mcpClient === 'codex';
    $('mcpSnippetTitle').textContent = isToml ? '~/.codex/config.toml' : (state.mcpClient === 'cursor' ? '.cursor/mcp.json' : '.mcp.json');
    $('mcpSnippetCode').textContent = isToml ? data.toml : data.json;
    $('writeMcpBtn').disabled = isToml;
    if (write && data.written_path) toast(`Wrote ${data.written_path}`);
  }
  $('mcpClients').querySelectorAll('button').forEach((b) => {
    b.addEventListener('click', () => {
      state.mcpClient = b.dataset.client;
      $('mcpClients').querySelectorAll('button').forEach((x) => x.classList.toggle('active', x === b));
      refreshMcpSetup(false);
    });
  });
  $('usePyChk').addEventListener('change', () => refreshMcpSetup(false));
  $('copyMcpBtn').addEventListener('click', () => {
    navigator.clipboard?.writeText($('mcpSnippetCode').textContent);
    toast('Copied MCP config');
  });
  $('writeMcpBtn').addEventListener('click', () => refreshMcpSetup(true));

  // ---------- RESCAN ----------
  $('rescanBtn').addEventListener('click', async () => {
    const rep = await api('/api/rescan', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    toast(`Rescanned ${rep.total} files (${rep.parsed} parsed, ${rep.cached} cached) in ${rep.scan_ms} ms`);
    await loadOverview();
  });

  // ---------- COMMAND PALETTE (Ctrl+K / Cmd+K) ----------
  function openPalette() {
    $('paletteModal').classList.add('open');
    $('paletteInput').value = '';
    $('paletteInput').focus();
    renderPalette('');
  }
  function closePalette() { $('paletteModal').classList.remove('open'); }
  $('cmdOpenBtn').addEventListener('click', openPalette);
  $('paletteModal').addEventListener('click', (e) => { if (e.target === $('paletteModal')) closePalette(); });

  function renderPalette(q) {
    const low = q.trim().toLowerCase();
    const items = [];
    const actions = [
      { title: 'View: Dependency & Blast-Radius Graph', sub: 'view', run: () => switchView('graph') },
      { title: 'View: BM25F + cAST Search Workbench', sub: 'view', run: () => switchView('search') },
      { title: 'View: Cross-File Symbol Explorer', sub: 'view', run: () => switchView('symbols') },
      { title: 'View: Context Pack Studio', sub: 'view', run: () => switchView('pack') },
      { title: 'View: Connect MCP & 10-Tool Playground', sub: 'view', run: () => switchView('mcp') },
    ];
    for (const a of actions) {
      if (!low || a.title.toLowerCase().includes(low)) items.push(a);
    }
    for (const n of (state.overview?.nodes || [])) {
      if (!low || n.id.toLowerCase().includes(low)) {
        items.push({
          title: n.id,
          sub: `${n.language} · ${n.symbols} syms`,
          run: () => { switchView('graph'); selectNode(n.id, true); },
        });
      }
      if (items.length >= 25) break;
    }
    state.paletteItems = items;
    state.paletteIdx = 0;
    const list = $('paletteList');
    list.innerHTML = items.map((it, idx) => `
      <div class="palette-item ${idx === 0 ? 'active' : ''}" data-pidx="${idx}">
        <span>${esc(it.title)}</span>
        <span class="palette-sub">${esc(it.sub)}</span>
      </div>
    `).join('');
    list.querySelectorAll('.palette-item').forEach((el) => {
      el.onclick = () => { items[Number(el.dataset.pidx)].run(); closePalette(); };
    });
  }

  $('paletteInput').addEventListener('input', (e) => renderPalette(e.target.value));
  $('paletteInput').addEventListener('keydown', (e) => {
    if (e.key === 'Escape') { closePalette(); return; }
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      state.paletteIdx = Math.min(state.paletteItems.length - 1, state.paletteIdx + 1);
      $('paletteList').querySelectorAll('.palette-item').forEach((el, i) => el.classList.toggle('active', i === state.paletteIdx));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      state.paletteIdx = Math.max(0, state.paletteIdx - 1);
      $('paletteList').querySelectorAll('.palette-item').forEach((el, i) => el.classList.toggle('active', i === state.paletteIdx));
    } else if (e.key === 'Enter' && state.paletteItems[state.paletteIdx]) {
      state.paletteItems[state.paletteIdx].run();
      closePalette();
    }
  });

  window.addEventListener('keydown', (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      if ($('paletteModal').classList.contains('open')) closePalette();
      else openPalette();
    } else if (e.key === 'Escape' && $('paletteModal').classList.contains('open')) {
      closePalette();
    }
  });

  loadOverview()
    .then(() => {
      const sp = new URLSearchParams(window.location.search);
      const v = sp.get('view');
      const focus = sp.get('focus');
      const q = sp.get('q');
      if (v) switchView(v);
      if (focus) selectNode(focus, true);
      if (q && v === 'search') { $('searchInput').value = q; runSearch(); }
    })
    .catch((err) => toast('Failed to load workspace: ' + err.message));
})();
</script>
</body>
</html>
"""
