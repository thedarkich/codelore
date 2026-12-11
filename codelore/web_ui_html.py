"""Self-contained HTML/CSS/JS frontend for ``codelore ui`` (Observatory v2.1).

Zero external CDN dependencies -- 100% air-gap offline capable, pure vanilla
HTML5 Canvas + modern CSS + ES2020 served directly by Python's stdlib HTTP server.
"""
from __future__ import annotations

OBSERVATORY_HTML = r"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>codelore — Codebase Observatory</title>
<style>
:root {
  --bg: #07090e;
  --bg-elev: #0d1119;
  --bg-glass: rgba(13, 17, 25, 0.84);
  --bg-card: #111622;
  --bg-hover: #182032;
  --border: rgba(255, 255, 255, 0.08);
  --border-strong: rgba(255, 255, 255, 0.16);
  --text: #edf2f8;
  --text-muted: #93a1b8;
  --text-dim: #64738b;
  --accent: #4f8cff;
  --accent-soft: rgba(79, 140, 255, 0.16);
  --accent-glow: rgba(79, 140, 255, 0.38);
  --emerald: #34d399;
  --emerald-soft: rgba(52, 211, 153, 0.15);
  --amber: #fbbf24;
  --amber-soft: rgba(251, 191, 36, 0.15);
  --rose: #fb7185;
  --rose-soft: rgba(251, 113, 133, 0.16);
  --violet: #a78bfa;
  --violet-soft: rgba(167, 139, 250, 0.16);
  --cyan: #38bdf8;
  --grid-dot: rgba(148, 163, 184, 0.12);
  --shadow: 0 18px 48px rgba(0, 0, 0, 0.48);
  --font-sans: ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  --font-mono: ui-monospace, "Cascadia Code", "JetBrains Mono", "SFMono-Regular", Consolas, Menlo, monospace;
}

[data-theme="light"] {
  --bg: #f4f6fa;
  --bg-elev: #ffffff;
  --bg-glass: rgba(255, 255, 255, 0.88);
  --bg-card: #ffffff;
  --bg-hover: #eef2f8;
  --border: rgba(15, 23, 42, 0.09);
  --border-strong: rgba(15, 23, 42, 0.18);
  --text: #0f172a;
  --text-muted: #475569;
  --text-dim: #64748b;
  --accent: #2563eb;
  --accent-soft: rgba(37, 99, 235, 0.12);
  --accent-glow: rgba(37, 99, 235, 0.25);
  --emerald: #059669;
  --emerald-soft: rgba(5, 150, 105, 0.12);
  --amber: #d97706;
  --amber-soft: rgba(217, 119, 6, 0.13);
  --rose: #e11d48;
  --rose-soft: rgba(225, 29, 72, 0.12);
  --violet: #7c3aed;
  --violet-soft: rgba(124, 58, 237, 0.12);
  --cyan: #0284c7;
  --grid-dot: rgba(15, 23, 42, 0.09);
  --shadow: 0 14px 36px rgba(15, 23, 42, 0.12);
}

* { box-sizing: border-box; }
html, body {
  margin: 0; padding: 0; height: 100%; overflow: hidden;
  background: var(--bg); color: var(--text);
  font-family: var(--font-sans); font-size: 13px; line-height: 1.45;
  -webkit-font-smoothing: antialiased;
}

/* Scrollbars */
::-webkit-scrollbar { width: 7px; height: 7px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: rgba(148, 163, 184, 0.22); border-radius: 99px; }
::-webkit-scrollbar-thumb:hover { background: rgba(148, 163, 184, 0.38); }

/* App shell */
.app {
  display: grid;
  grid-template-rows: 50px 1fr;
  grid-template-columns: 70px 1fr;
  height: 100vh; width: 100vw;
}

/* Top Bar */
.topbar {
  grid-column: 1 / -1;
  display: flex; align-items: center; justify-content: space-between;
  padding: 0 16px;
  background: var(--bg-elev);
  border-bottom: 1px solid var(--border);
  z-index: 40;
  gap: 12px;
}
.brand {
  display: flex; align-items: center; gap: 10px; min-width: 0;
}
.brand-mark {
  width: 28px; height: 28px; border-radius: 8px;
  background: linear-gradient(135deg, #3b82f6 0%, #6366f1 100%);
  display: grid; place-items: center;
  box-shadow: 0 0 0 1px rgba(255,255,255,0.16) inset, 0 6px 16px rgba(79,140,255,0.28);
  flex-shrink: 0;
}
.brand-title { font-weight: 700; font-size: 14px; letter-spacing: -0.02em; }
.pill {
  display: inline-flex; align-items: center; gap: 5px;
  padding: 3px 9px; border-radius: 99px;
  font-size: 11px; font-weight: 600;
  border: 1px solid var(--border);
  background: var(--bg-card); color: var(--text-muted);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.pill-accent { color: var(--accent); border-color: rgba(79,140,255,0.3); background: var(--accent-soft); }
.pill-good { color: var(--emerald); border-color: rgba(52,211,153,0.32); background: var(--emerald-soft); }
.pill-warn { color: var(--amber); border-color: rgba(251,191,36,0.32); background: var(--amber-soft); }
.pill-bad { color: var(--rose); border-color: rgba(251,113,133,0.35); background: var(--rose-soft); }
.pill-btn { cursor: pointer; transition: border-color 0.15s, background 0.15s, transform 0.1s; }
.pill-btn:hover { border-color: var(--border-strong); background: var(--bg-hover); }

.telemetry {
  display: flex; align-items: center; gap: 8px; flex-wrap: nowrap; overflow: hidden;
}
.top-actions { display: flex; align-items: center; gap: 8px; flex-shrink: 0; }

.btn {
  display: inline-flex; align-items: center; gap: 6px;
  padding: 6px 11px; border-radius: 8px;
  border: 1px solid var(--border);
  background: var(--bg-card); color: var(--text);
  font-family: inherit; font-size: 12px; font-weight: 500;
  cursor: pointer; transition: all 0.15s ease; white-space: nowrap;
}
.btn:hover { border-color: var(--border-strong); background: var(--bg-hover); }
.btn-primary {
  background: var(--accent); border-color: transparent; color: #fff; font-weight: 600;
  box-shadow: 0 4px 14px var(--accent-glow);
}
.btn-primary:hover { filter: brightness(1.08); background: var(--accent); }
.btn-sm { padding: 4px 9px; font-size: 11px; border-radius: 6px; }
.btn-ghost { background: transparent; border-color: transparent; color: var(--text-muted); }
.btn-ghost:hover { background: var(--bg-hover); color: var(--text); }
.kbd {
  font-family: var(--font-mono); font-size: 10px; padding: 1px 5px;
  border-radius: 4px; border: 1px solid var(--border-strong);
  color: var(--text-dim); background: var(--bg);
}

/* Left Rail */
.rail {
  background: var(--bg-elev);
  border-right: 1px solid var(--border);
  display: flex; flex-direction: column; align-items: center;
  padding: 10px 6px; gap: 4px; z-index: 30;
}
.rail-btn {
  width: 56px; height: 52px; border-radius: 10px;
  border: 1px solid transparent; background: transparent;
  color: var(--text-muted);
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 4px;
  cursor: pointer; font-size: 10px; font-weight: 600; letter-spacing: 0.01em;
  transition: all 0.15s ease; position: relative;
}
.rail-btn svg { width: 18px; height: 18px; stroke-width: 1.8; }
.rail-btn:hover { color: var(--text); background: var(--bg-hover); }
.rail-btn.active {
  color: var(--accent); background: var(--accent-soft);
  border-color: rgba(79, 140, 255, 0.28);
}
.rail-badge {
  position: absolute; top: 5px; right: 6px;
  min-width: 15px; height: 15px; padding: 0 4px; border-radius: 99px;
  font-size: 9px; font-weight: 700; display: grid; place-items: center;
  background: var(--rose); color: #fff;
}
.rail-spacer { flex: 1; }

/* Main Stage */
.stage {
  position: relative; overflow: hidden; background: var(--bg);
}
.view { display: none; position: absolute; inset: 0; overflow: auto; }
.view.active { display: block; }
#view-graph.active { overflow: hidden; }

/* Graph View */
.graph-wrap {
  position: relative; width: 100%; height: 100%;
  background:
    radial-gradient(circle at 22% 18%, rgba(79, 140, 255, 0.08), transparent 46%),
    radial-gradient(circle at 80% 82%, rgba(167, 139, 250, 0.06), transparent 44%),
    radial-gradient(var(--grid-dot) 1px, transparent 1px);
  background-size: 100% 100%, 100% 100%, 24px 24px;
}
#graphCanvas { width: 100%; height: 100%; display: block; cursor: grab; }
#graphCanvas:active { cursor: grabbing; }

/* Floating Graph HUDs */
.hud {
  position: absolute; z-index: 20;
  background: var(--bg-glass);
  backdrop-filter: blur(14px); -webkit-backdrop-filter: blur(14px);
  border: 1px solid var(--border);
  border-radius: 11px;
  box-shadow: var(--shadow);
}
.hud-top-left {
  top: 14px; left: 14px;
  display: flex; align-items: center; gap: 8px; padding: 6px 8px;
  flex-wrap: wrap; max-width: calc(100% - 28px);
}
.seg {
  display: inline-flex; padding: 2px; border-radius: 8px;
  background: rgba(0, 0, 0, 0.24); border: 1px solid var(--border);
}
[data-theme="light"] .seg { background: rgba(15, 23, 42, 0.05); }
.seg-btn {
  padding: 4px 10px; border-radius: 6px; border: none; background: transparent;
  color: var(--text-muted); font-family: inherit; font-size: 11px; font-weight: 600;
  cursor: pointer; transition: all 0.15s; white-space: nowrap;
}
.seg-btn:hover { color: var(--text); }
.seg-btn.active {
  background: var(--accent); color: #fff;
  box-shadow: 0 2px 8px var(--accent-glow);
}
.hud-sep { width: 1px; height: 20px; background: var(--border); }
.hud-input {
  background: transparent; border: 1px solid var(--border); border-radius: 7px;
  color: var(--text); padding: 4px 9px; font-size: 12px; width: 170px; outline: none;
  font-family: inherit;
}
.hud-input:focus { border-color: var(--accent); }

.trace-banner {
  position: absolute; top: 68px; left: 14px; z-index: 21;
  display: none; align-items: center; gap: 10px; padding: 7px 12px;
  border-radius: 10px; background: rgba(79,140,255,0.16);
  border: 1px solid rgba(79,140,255,0.45); color: var(--text);
  backdrop-filter: blur(12px); font-size: 12px;
}
.trace-banner.show { display: flex; }

.hud-bottom-left {
  bottom: 14px; left: 14px; padding: 8px;
  display: flex; flex-direction: column; gap: 7px;
}
#minimap {
  width: 176px; height: 112px; border-radius: 7px;
  background: rgba(0,0,0,0.32); border: 1px solid var(--border); display: block;
}
[data-theme="light"] #minimap { background: rgba(15,23,42,0.04); }
.legend-row {
  display: flex; flex-wrap: wrap; gap: 8px; max-width: 176px;
  font-size: 10px; color: var(--text-muted);
}
.legend-item { display: inline-flex; align-items: center; gap: 4px; }
.dot { width: 7px; height: 7px; border-radius: 99px; display: inline-block; }

.hud-bottom-right {
  bottom: 14px; right: 14px;
  display: flex; align-items: center; gap: 5px; padding: 5px 7px;
}
.hud-bottom-right.shifted { right: 436px; transition: right 0.2s ease; }

/* Hover Tooltip */
.tooltip {
  position: absolute; z-index: 35; pointer-events: none;
  display: none; min-width: 230px; max-width: 320px;
  padding: 10px 12px; border-radius: 10px;
  background: var(--bg-glass); backdrop-filter: blur(16px);
  border: 1px solid var(--border-strong); box-shadow: var(--shadow);
}
.tooltip.show { display: block; }
.tt-path { font-family: var(--font-mono); font-size: 12px; font-weight: 700; word-break: break-all; }
.tt-doc { font-size: 11px; color: var(--text-muted); margin-top: 4px; }
.tt-grid {
  display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px;
  margin-top: 8px; padding-top: 8px; border-top: 1px solid var(--border);
}
.tt-stat { font-size: 10px; color: var(--text-dim); }
.tt-stat b { display: block; font-size: 12px; color: var(--text); font-variant-numeric: tabular-nums; }

/* Floating Inspector Drawer */
.drawer {
  position: absolute; top: 14px; right: 14px; bottom: 14px; width: 410px;
  z-index: 25; display: flex; flex-direction: column;
  transform: translateX(440px); opacity: 0; pointer-events: none;
  transition: transform 0.22s cubic-bezier(.22,1,.36,1), opacity 0.18s ease;
}
.drawer.open { transform: translateX(0); opacity: 1; pointer-events: auto; }
.drawer-head {
  padding: 13px 15px; border-bottom: 1px solid var(--border);
  display: flex; align-items: flex-start; justify-content: space-between; gap: 10px;
}
.drawer-title { font-family: var(--font-mono); font-size: 13px; font-weight: 700; word-break: break-all; }
.drawer-sub { font-size: 11px; color: var(--text-muted); margin-top: 3px; }
.drawer-actions {
  display: flex; flex-wrap: wrap; gap: 6px; padding: 9px 15px;
  border-bottom: 1px solid var(--border); background: rgba(0,0,0,0.12);
}
.drawer-body { flex: 1; overflow-y: auto; padding: 14px 15px; display: flex; flex-direction: column; gap: 14px; }

/* Common Page Layout for Sub-Views */
.page {
  max-width: 1260px; margin: 0 auto; padding: 22px 26px 40px;
  display: flex; flex-direction: column; gap: 18px;
}
.page-head {
  display: flex; align-items: flex-end; justify-content: space-between; gap: 16px; flex-wrap: wrap;
}
.page-title { font-size: 20px; font-weight: 700; letter-spacing: -0.025em; margin: 0; }
.page-sub { color: var(--text-muted); font-size: 12.5px; margin-top: 3px; }

.card {
  background: var(--bg-card); border: 1px solid var(--border);
  border-radius: 12px; padding: 16px;
}
.card-title {
  font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.08em;
  color: var(--text-dim); margin: 0 0 11px; display: flex; align-items: center; justify-content: space-between;
}
.grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
.grid-3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
.grid-4 { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
@media (max-width: 960px) {
  .grid-2, .grid-3, .grid-4 { grid-template-columns: 1fr; }
}

.input, .select {
  background: var(--bg); border: 1px solid var(--border-strong);
  border-radius: 8px; color: var(--text); padding: 8px 12px;
  font-family: inherit; font-size: 13px; outline: none;
}
.input:focus, .select:focus { border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-soft); }
.input-mono { font-family: var(--font-mono); font-size: 12.5px; }

/* Code Blocks (Single-Pass Syntax Highlighting) */
pre.code {
  margin: 0; padding: 12px 14px; border-radius: 9px;
  background: #0a0d14; border: 1px solid var(--border);
  font-family: var(--font-mono); font-size: 11.8px; line-height: 1.55;
  overflow: auto; max-height: 360px; color: #dbe5f5; white-space: pre;
}
[data-theme="light"] pre.code { background: #f8fafc; color: #1e293b; }
.tok-kw { color: #93c5fd; font-weight: 600; }
.tok-str { color: #86efac; }
.tok-com { color: #64748b; font-style: italic; }
.tok-num { color: #fbbf24; }
.tok-fn { color: #c4b5fd; }
[data-theme="light"] .tok-kw { color: #1d4ed8; }
[data-theme="light"] .tok-str { color: #15803d; }
[data-theme="light"] .tok-com { color: #64748b; }
[data-theme="light"] .tok-num { color: #b45309; }
[data-theme="light"] .tok-fn { color: #6d28d9; }

/* Chips & Lists */
.chip-list { display: flex; flex-wrap: wrap; gap: 6px; }
.chip {
  display: inline-flex; align-items: center; gap: 5px;
  padding: 3px 8px; border-radius: 6px;
  background: var(--bg); border: 1px solid var(--border);
  font-family: var(--font-mono); font-size: 11px; color: var(--text-muted);
  cursor: pointer; transition: all 0.12s;
}
.chip:hover { border-color: var(--accent); color: var(--text); }
.chip-hop1 { border-color: rgba(251,191,36,0.4); color: var(--amber); background: var(--amber-soft); }
.chip-hop2 { border-color: rgba(167,139,250,0.4); color: var(--violet); background: var(--violet-soft); }
.chip-test { border-color: rgba(52,211,153,0.4); color: var(--emerald); background: var(--emerald-soft); }
.chip-cycle { border-color: rgba(251,113,133,0.45); color: var(--rose); background: var(--rose-soft); }

/* Data Tables */
.table { width: 100%; border-collapse: collapse; font-size: 12px; }
.table th {
  text-align: left; padding: 8px 10px; font-size: 10.5px; font-weight: 700;
  text-transform: uppercase; letter-spacing: 0.06em; color: var(--text-dim);
  border-bottom: 1px solid var(--border);
}
.table td {
  padding: 9px 10px; border-bottom: 1px solid var(--border);
  vertical-align: middle; font-variant-numeric: tabular-nums;
}
.table tr.click-row { cursor: pointer; transition: background 0.12s; }
.table tr.click-row:hover { background: var(--bg-hover); }

/* Health Gauge & Risk Bars */
.health-hero {
  display: grid; grid-template-columns: 220px 1fr; gap: 20px; align-items: center;
}
@media (max-width: 780px) { .health-hero { grid-template-columns: 1fr; } }
.gauge-box {
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  position: relative;
}
.gauge-center {
  position: absolute; display: flex; flex-direction: column; align-items: center;
}
.gauge-score { font-size: 36px; font-weight: 800; letter-spacing: -0.04em; font-variant-numeric: tabular-nums; }
.gauge-grade { font-size: 12px; font-weight: 700; color: var(--text-muted); margin-top: -2px; }
.bar-track {
  width: 116px; height: 7px; border-radius: 99px; background: rgba(148,163,184,0.16); overflow: hidden;
  display: inline-block; vertical-align: middle;
}
.bar-fill { display: block; height: 100%; border-radius: 99px; }

/* Trace Flow Pipeline */
.flow-chain {
  display: flex; align-items: center; gap: 8px; flex-wrap: wrap; padding: 10px 0;
}
.flow-node {
  padding: 8px 12px; border-radius: 9px; border: 1px solid var(--border-strong);
  background: var(--bg); font-family: var(--font-mono); font-size: 12px; font-weight: 600;
  cursor: pointer; transition: all 0.15s;
}
.flow-node:hover { border-color: var(--accent); transform: translateY(-1px); }
.flow-node.src { border-color: var(--emerald); background: var(--emerald-soft); color: var(--emerald); }
.flow-node.dst { border-color: var(--amber); background: var(--amber-soft); color: var(--amber); }
.flow-arrow {
  display: inline-flex; flex-direction: column; align-items: center;
  color: var(--text-dim); font-size: 10px; font-family: var(--font-mono);
}

/* Command Palette */
.modal-bg {
  position: fixed; inset: 0; background: rgba(4, 7, 13, 0.7);
  backdrop-filter: blur(6px); z-index: 100;
  display: none; align-items: flex-start; justify-content: center; padding-top: 12vh;
}
.modal-bg.open { display: flex; }
.palette {
  width: min(620px, 92vw); background: var(--bg-elev);
  border: 1px solid var(--border-strong); border-radius: 14px;
  box-shadow: var(--shadow); overflow: hidden;
}
.palette-input {
  width: 100%; padding: 14px 16px; border: none; border-bottom: 1px solid var(--border);
  background: transparent; color: var(--text); font-size: 14px; outline: none; font-family: inherit;
}
.palette-list { max-height: 360px; overflow-y: auto; padding: 6px; }
.palette-item {
  display: flex; align-items: center; justify-content: space-between;
  padding: 9px 12px; border-radius: 8px; cursor: pointer;
}
.palette-item:hover, .palette-item.active { background: var(--accent-soft); }

/* Toast */
.toast {
  position: fixed; bottom: 20px; left: 50%; transform: translateX(-50%) translateY(20px);
  background: var(--bg-elev); color: var(--text); border: 1px solid var(--border-strong);
  padding: 9px 16px; border-radius: 99px; font-size: 12px; font-weight: 600;
  box-shadow: var(--shadow); opacity: 0; pointer-events: none; transition: all 0.2s; z-index: 120;
}
.toast.show { opacity: 1; transform: translateX(-50%) translateY(0); }
</style>
</head>
<body>
<div class="app">
  <!-- TOP STUDIO BAR -->
  <header class="topbar">
    <div class="brand">
      <div class="brand-mark" aria-hidden="true">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2.2">
          <circle cx="6" cy="6" r="2.6"/><circle cx="18" cy="6" r="2.6"/><circle cx="12" cy="18" r="2.6"/>
          <path d="M8.3 7.3L10.8 15.6M15.7 7.3L13.2 15.6M8.6 6h6.8"/>
        </svg>
      </div>
      <span class="brand-title">codelore</span>
      <span class="pill pill-accent" id="verPill">v2.1</span>
      <span class="pill" id="wsPill">loading...</span>
    </div>

    <div class="telemetry">
      <button class="pill pill-good pill-btn" id="healthPill" title="Open Architecture Health Dashboard">Health --</button>
      <span class="pill" id="statFiles">0 files</span>
      <span class="pill" id="statEdges">0 edges</span>
      <span class="pill" id="statSyms">0 symbols</span>
      <span class="pill" id="statScan">0 ms</span>
    </div>

    <div class="top-actions">
      <button class="btn btn-sm" id="btnPalette" title="Command Palette">
        <span>Jump / Run</span><span class="kbd">Ctrl+K</span>
      </button>
      <button class="btn btn-sm" id="btnTheme" title="Toggle Dark/Light Theme">Theme</button>
      <button class="btn btn-sm btn-primary" id="btnRescan">Rescan</button>
    </div>
  </header>

  <!-- LEFT STUDIO RAIL -->
  <nav class="rail" aria-label="Observatory Views">
    <button class="rail-btn active" data-view="graph" title="Architecture Graph">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><circle cx="5" cy="6" r="2.5"/><circle cx="19" cy="6" r="2.5"/><circle cx="12" cy="18" r="2.5"/><path d="M7.2 7.4L10.6 15.8M16.8 7.4L13.4 15.8M7.5 6h9"/></svg>
      <span>Graph</span>
    </button>
    <button class="rail-btn" data-view="search" title="Hybrid BM25F + PageRank Search">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.6-3.6"/></svg>
      <span>Search</span>
    </button>
    <button class="rail-btn" data-view="symbols" title="Cross-File Symbol & Caller Explorer">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M8 5L3 12l5 7M16 5l5 7-5 7M14 4l-4 16"/></svg>
      <span>Symbols</span>
    </button>
    <button class="rail-btn" data-view="trace" title="Execution Flow & Call-Path Tracer">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><circle cx="5" cy="12" r="2.5"/><circle cx="19" cy="6" r="2.5"/><circle cx="19" cy="18" r="2.5"/><path d="M7.5 11.2L16.5 6.8M7.5 12.8L16.5 17.2"/></svg>
      <span>Trace</span>
    </button>
    <button class="rail-btn" data-view="health" title="Architecture Health, Hotspots, Cycles & Wiki">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M12 3l8 4v5c0 5-3.4 8.7-8 10-4.6-1.3-8-5-8-10V7l8-4z"/><path d="M8.5 12.5l2.3 2.3 4.8-5"/></svg>
      <span>Health</span>
      <span class="rail-badge" id="healthBadge" style="display:none">0</span>
    </button>
    <button class="rail-btn" data-view="pack" title="Smart Token-Budgeted Context Packer">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M4 7l8-4 8 4-8 4-8-4z"/><path d="M4 12l8 4 8-4"/><path d="M4 17l8 4 8-4"/></svg>
      <span>Pack</span>
    </button>
    <button class="rail-btn" data-view="mcp" title="Connect MCP, 12-Tool Playground & Git Diff">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><rect x="3" y="4" width="18" height="16" rx="2.5"/><path d="M7 9l3 3-3 3M13 15h4"/></svg>
      <span>MCP</span>
    </button>
  </nav>

  <!-- MAIN STAGE -->
  <main class="stage">
    <!-- 1. GRAPH VIEW -->
    <section id="view-graph" class="view active">
      <div class="graph-wrap">
        <canvas id="graphCanvas"></canvas>

        <!-- Top-Left Layout + Overlay + Filter HUD -->
        <div class="hud hud-top-left">
          <div class="seg" role="group" aria-label="Graph Layout">
            <button class="seg-btn active" data-layout="constellation">Constellation</button>
            <button class="seg-btn" data-layout="layered">Layered</button>
            <button class="seg-btn" data-layout="radial">Radial Blast</button>
          </div>
          <div class="hud-sep"></div>
          <div class="seg" role="group" aria-label="Semantic Overlay">
            <button class="seg-btn active" data-overlay="language">Language</button>
            <button class="seg-btn" data-overlay="hotspots">Hotspots</button>
            <button class="seg-btn" data-overlay="cycles">Cycles</button>
            <button class="seg-btn" data-overlay="orphans">Orphans</button>
          </div>
          <div class="hud-sep"></div>
          <input class="hud-input" id="graphFilter" placeholder="Filter file or folder..." />
          <label style="display:inline-flex;align-items:center;gap:5px;font-size:11px;color:var(--text-muted);cursor:pointer;user-select:none">
            <input type="checkbox" id="toggleTests" checked /> Tests
          </label>
        </div>

        <!-- Active Trace Isolation Banner -->
        <div class="trace-banner" id="traceBanner">
          <span id="traceBannerText">Isolated flow active</span>
          <button class="btn btn-sm" id="btnClearTrace">Clear Isolation</button>
        </div>

        <!-- Hover Tooltip -->
        <div class="tooltip" id="nodeTooltip">
          <div class="tt-path" id="ttPath"></div>
          <div class="tt-doc" id="ttDoc"></div>
          <div class="tt-grid">
            <div class="tt-stat">Layer<b id="ttLayer">L0</b></div>
            <div class="tt-stat">Fan-In / Out<b id="ttDeg">0 / 0</b></div>
            <div class="tt-stat">Hotspot<b id="ttHot">0</b></div>
          </div>
        </div>

        <!-- Bottom-Left Minimap + Dynamic Legend -->
        <div class="hud hud-bottom-left">
          <canvas id="minimap" width="176" height="112"></canvas>
          <div class="legend-row" id="graphLegend"></div>
        </div>

        <!-- Bottom-Right Zoom & Export Controls -->
        <div class="hud hud-bottom-right" id="graphControls">
          <button class="btn btn-sm btn-ghost" id="btnZoomOut" title="Zoom out">-</button>
          <span style="font-family:var(--font-mono);font-size:11px;color:var(--text-muted);min-width:40px;text-align:center" id="zoomLabel">100%</span>
          <button class="btn btn-sm btn-ghost" id="btnZoomIn" title="Zoom in">+</button>
          <button class="btn btn-sm" id="btnFit">Fit</button>
          <div class="hud-sep"></div>
          <button class="btn btn-sm" id="btnExportPng" title="Download high-res PNG snapshot">Export PNG</button>
          <button class="btn btn-sm" id="btnCopyMermaid" title="Copy Mermaid architecture diagram">Mermaid</button>
        </div>

        <!-- Floating Right Inspector Drawer -->
        <aside class="hud drawer" id="inspectorDrawer">
          <div class="drawer-head">
            <div style="min-width:0">
              <div class="drawer-title" id="inspPath">Select a module</div>
              <div class="drawer-sub" id="inspMeta">Click any node to inspect AST & blast radius</div>
            </div>
            <button class="btn btn-sm btn-ghost" id="btnCloseDrawer" title="Close">✕</button>
          </div>
          <div class="drawer-actions">
            <button class="btn btn-sm" id="btnInspRadial">Radial Blast</button>
            <button class="btn btn-sm" id="btnInspTrace">Trace Flow</button>
            <button class="btn btn-sm" id="btnInspPack">Pack Focus</button>
          </div>
          <div class="drawer-body" id="inspBody"></div>
        </aside>
      </div>
    </section>

    <!-- 2. SEARCH VIEW -->
    <section id="view-search" class="view">
      <div class="page">
        <div class="page-head">
          <div>
            <h1 class="page-title">Hybrid Code Search</h1>
            <div class="page-sub">Inverted 5-field BM25F + Import/Reference PageRank + AST-boundary cAST chunks</div>
          </div>
          <span class="pill pill-accent" id="searchMeta">Ready</span>
        </div>
        <div style="display:flex;gap:10px">
          <input class="input" id="searchInput" style="flex:1" placeholder="Ask a question or enter symbol/identifier (e.g. 'apply fuzzy patch' or 'verify jwt')..." />
          <button class="btn btn-primary" id="btnRunSearch">Search</button>
        </div>
        <div class="chip-list" id="searchSuggestions"></div>
        <div id="searchResults" style="display:flex;flex-direction:column;gap:14px"></div>
      </div>
    </section>

    <!-- 3. SYMBOLS VIEW -->
    <section id="view-symbols" class="view">
      <div class="page">
        <div class="page-head">
          <div>
            <h1 class="page-title">Cross-File Symbol Explorer</h1>
            <div class="page-sub">Deterministic AST symbol table across all supported languages — click any row for blast radius</div>
          </div>
          <span class="pill" id="symCountPill">0 symbols</span>
        </div>
        <div style="display:flex;gap:10px;flex-wrap:wrap">
          <input class="input" id="symQuery" style="flex:1;min-width:220px" placeholder="Filter symbol name (e.g. CodeloreRouter, pack_workspace)..." />
          <select class="select" id="symKind">
            <option value="">All kinds</option>
            <option value="class">Classes</option>
            <option value="function">Functions</option>
            <option value="method">Methods</option>
            <option value="async_function">Async Functions</option>
          </select>
          <button class="btn btn-primary" id="btnRunSyms">Filter</button>
        </div>
        <div class="card" style="padding:0;overflow:hidden">
          <table class="table">
            <thead><tr><th>Symbol</th><th>Kind</th><th>File : Lines</th><th>Callers</th><th>Action</th></tr></thead>
            <tbody id="symTbody"></tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- 4. EXECUTION FLOW & CALL-PATH TRACER VIEW -->
    <section id="view-trace" class="view">
      <div class="page">
        <div class="page-head">
          <div>
            <h1 class="page-title">Execution Flow &amp; Dependency Tracer</h1>
            <div class="page-sub">Trace the shortest call/import chain between any two files or symbols — or map a full downstream call tree</div>
          </div>
          <div style="display:flex;gap:8px">
            <button class="btn" id="btnTraceIsolate" disabled>Isolate on Graph</button>
            <button class="btn" id="btnTraceMermaid" disabled>Copy Mermaid</button>
          </div>
        </div>
        <div class="card">
          <div style="display:grid;grid-template-columns:1fr 1fr 110px auto;gap:10px;align-items:end">
            <div>
              <div style="font-size:11px;color:var(--text-muted);margin-bottom:4px">Source (file path or symbol)</div>
              <input class="input input-mono" id="traceSrc" list="fileDatalist" style="width:100%" placeholder="e.g. codelore/__main__.py" />
            </div>
            <div>
              <div style="font-size:11px;color:var(--text-muted);margin-bottom:4px">Target (optional — leave empty for downstream tree)</div>
              <input class="input input-mono" id="traceDst" list="fileDatalist" style="width:100%" placeholder="e.g. codelore/ast_engine.py" />
            </div>
            <div>
              <div style="font-size:11px;color:var(--text-muted);margin-bottom:4px">Max Hops</div>
              <select class="select" id="traceDepth" style="width:100%">
                <option value="3">3 hops</option>
                <option value="5" selected>5 hops</option>
                <option value="8">8 hops</option>
              </select>
            </div>
            <button class="btn btn-primary" id="btnRunTrace">Trace Flow</button>
          </div>
          <datalist id="fileDatalist"></datalist>
        </div>
        <div id="traceOutput"></div>
      </div>
    </section>

    <!-- 5. ARCHITECTURE HEALTH, HOTSPOTS & AUTO-WIKI VIEW -->
    <section id="view-health" class="view">
      <div class="page">
        <div class="page-head">
          <div>
            <h1 class="page-title">Architecture Health &amp; Hotspots</h1>
            <div class="page-sub">Zero-LLM structural audit: Tarjan circular dependencies, git churn &times; coupling hotspots, orphans, secret guard &amp; auto-wiki</div>
          </div>
          <div style="display:flex;gap:8px">
            <button class="btn" id="btnHealthOverlay">Show Hotspots on Graph</button>
            <button class="btn" id="btnDownloadWiki">Export Wiki .md</button>
            <button class="btn btn-primary" id="btnRefreshHealth">Re-Audit</button>
          </div>
        </div>

        <!-- Score Ring + KPI Row -->
        <div class="card health-hero">
          <div class="gauge-box">
            <svg width="164" height="164" viewBox="0 0 164 164">
              <circle cx="82" cy="82" r="68" fill="none" stroke="rgba(148,163,184,0.14)" stroke-width="12"/>
              <circle id="gaugeArc" cx="82" cy="82" r="68" fill="none" stroke="#34d399" stroke-width="12"
                stroke-linecap="round" stroke-dasharray="427.26" stroke-dashoffset="427.26"
                transform="rotate(-90 82 82)"/>
            </svg>
            <div class="gauge-center">
              <div class="gauge-score" id="healthScoreNum">--</div>
              <div class="gauge-grade" id="healthGradeTxt">Grade --</div>
            </div>
          </div>
          <div style="display:flex;flex-direction:column;gap:12px">
            <div class="grid-4" id="healthKpis"></div>
            <div id="healthDeductions" style="font-size:12px;color:var(--text-muted)"></div>
          </div>
        </div>

        <!-- Hotspots Table -->
        <div class="card">
          <div class="card-title">
            <span>Churn &times; Coupling Hotspot Matrix</span>
            <span style="font-weight:500;text-transform:none;letter-spacing:0;color:var(--text-muted)">Files most likely to cause cascading regressions</span>
          </div>
          <table class="table">
            <thead><tr><th>Module</th><th>Risk Score</th><th>Git Commits</th><th>Fan-In</th><th>Fan-Out</th><th>Symbols</th></tr></thead>
            <tbody id="hotspotTbody"></tbody>
          </table>
        </div>

        <!-- Cycles, Orphans & Secrets -->
        <div class="grid-3">
          <div class="card">
            <div class="card-title"><span>Circular Dependencies</span><span class="pill" id="cyclesPill">0</span></div>
            <div id="cyclesList" style="display:flex;flex-direction:column;gap:8px"></div>
          </div>
          <div class="card">
            <div class="card-title"><span>Orphan Modules</span><span class="pill" id="orphansPill">0</span></div>
            <div id="orphansList" class="chip-list"></div>
          </div>
          <div class="card">
            <div class="card-title"><span>Secret Leak Guard</span><span class="pill" id="secretsPill">0</span></div>
            <div id="secretsList" style="display:flex;flex-direction:column;gap:8px"></div>
          </div>
        </div>

        <!-- Auto-Generated Architecture Wiki & Mermaid -->
        <div class="grid-2">
          <div class="card">
            <div class="card-title"><span>Auto-Generated Module Clusters</span></div>
            <div id="clustersList" style="display:flex;flex-direction:column;gap:10px"></div>
          </div>
          <div class="card">
            <div class="card-title">
              <span>Mermaid Architecture Diagram</span>
              <button class="btn btn-sm" id="btnCopyHealthMermaid">Copy Mermaid</button>
            </div>
            <pre class="code" id="healthMermaid" style="max-height:300px"></pre>
          </div>
        </div>
      </div>
    </section>

    <!-- 6. SMART CONTEXT PACKER VIEW -->
    <section id="view-pack" class="view">
      <div class="page">
        <div class="page-head">
          <div>
            <h1 class="page-title">Smart Context Packer</h1>
            <div class="page-sub">Query-focused, AST-ranked &amp; token-budgeted bundles with automatic credential redaction</div>
          </div>
          <div style="display:flex;gap:8px;align-items:center">
            <span class="pill pill-good" id="packShieldPill">Secret Shield ON</span>
            <button class="btn" id="btnCopyPack">Copy Bundle</button>
            <button class="btn btn-primary" id="btnDownloadPack">Download</button>
          </div>
        </div>
        <div class="card">
          <div style="display:grid;grid-template-columns:1fr 140px 110px 110px auto;gap:10px;align-items:end">
            <div>
              <div style="font-size:11px;color:var(--text-muted);margin-bottom:4px">Focus Query (optional — empty = PageRank core)</div>
              <input class="input" id="packQuery" style="width:100%" placeholder="e.g. authentication middleware and token verification" />
            </div>
            <div>
              <div style="font-size:11px;color:var(--text-muted);margin-bottom:4px">Token Budget</div>
              <input class="input input-mono" id="packBudget" type="number" value="8000" min="500" max="64000" step="1000" style="width:100%" />
            </div>
            <div>
              <div style="font-size:11px;color:var(--text-muted);margin-bottom:4px">Max Files</div>
              <input class="input input-mono" id="packTop" type="number" value="8" min="1" max="25" style="width:100%" />
            </div>
            <div>
              <div style="font-size:11px;color:var(--text-muted);margin-bottom:4px">Format</div>
              <select class="select" id="packFmt" style="width:100%">
                <option value="xml">XML</option>
                <option value="md">Markdown</option>
                <option value="json">JSON</option>
              </select>
            </div>
            <button class="btn btn-primary" id="btnRunPack">Generate</button>
          </div>
          <div style="margin-top:11px;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px">
            <label style="display:inline-flex;align-items:center;gap:6px;font-size:12px;color:var(--text-muted);cursor:pointer">
              <input type="checkbox" id="packRedact" checked /> Auto-redact API keys, tokens &amp; private keys before packing
            </label>
            <div style="display:flex;gap:8px" id="packMetrics"></div>
          </div>
        </div>
        <pre class="code" id="packOutput" style="max-height:54vh">Click Generate to build a compressed, AST-ranked LLM context bundle.</pre>
      </div>
    </section>

    <!-- 7. MCP CONNECT, 12-TOOL PLAYGROUND & GIT DIFF VIEW -->
    <section id="view-mcp" class="view">
      <div class="page">
        <div class="page-head">
          <div>
            <h1 class="page-title">MCP Connect Studio &amp; Git PR Impact</h1>
            <div class="page-sub">Wire codelore's 12 zero-dep MCP tools into Claude Code, Cursor, Codex, Windsurf, or Antigravity</div>
          </div>
          <span class="pill pill-accent" id="mcpToolCount">12 MCP tools</span>
        </div>

        <div class="grid-2">
          <!-- Client Setup -->
          <div class="card">
            <div class="card-title"><span>1-Click Agent Setup</span></div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px">
              <select class="select" id="mcpClient">
                <option value="claude">Claude Code (.mcp.json)</option>
                <option value="cursor">Cursor (.cursor/mcp.json)</option>
                <option value="codex">Codex (config.toml)</option>
                <option value="windsurf">Windsurf</option>
                <option value="antigravity">Antigravity</option>
              </select>
              <label style="display:inline-flex;align-items:center;gap:5px;font-size:12px;color:var(--text-muted)">
                <input type="checkbox" id="mcpUsePython" /> Use absolute python
              </label>
              <button class="btn" id="btnCopyMcp">Copy Config</button>
              <button class="btn btn-primary" id="btnWriteMcp">Write to Workspace</button>
            </div>
            <pre class="code" id="mcpConfigOut" style="max-height:220px"></pre>
          </div>

          <!-- Git Working-Tree Diff Impact -->
          <div class="card">
            <div class="card-title">
              <span>Live Git Diff &amp; PR Blast Radius</span>
              <button class="btn btn-sm" id="btnRefreshDiff">Refresh Diff</button>
            </div>
            <div id="diffPanel" style="display:flex;flex-direction:column;gap:10px"></div>
          </div>
        </div>

        <!-- Live 12-Tool Playground -->
        <div class="card">
          <div class="card-title"><span>Live MCP Tool Playground</span><span class="pill" id="mcpLatPill">idle</span></div>
          <div style="display:grid;grid-template-columns:240px 1fr auto;gap:10px;margin-bottom:10px">
            <select class="select input-mono" id="mcpToolSelect"></select>
            <input class="input input-mono" id="mcpToolArgs" value="{}" placeholder='JSON arguments, e.g. {"query": "router"}' />
            <button class="btn btn-primary" id="btnCallMcp">Invoke Tool</button>
          </div>
          <pre class="code" id="mcpCallOut" style="max-height:320px">Select any of the 12 MCP tools and click Invoke Tool to test live JSON-RPC responses.</pre>
        </div>
      </div>
    </section>
  </main>
</div>

<!-- COMMAND PALETTE -->
<div class="modal-bg" id="paletteModal">
  <div class="palette">
    <input class="palette-input" id="paletteInput" placeholder="Type a file path, view name, or action (layered, hotspots, health, trace, pack)..." />
    <div class="palette-list" id="paletteList"></div>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>
(() => {
  const LANG_COLORS = {
    python: '#4f8cff', typescript: '#38bdf8', javascript: '#fbbf24',
    go: '#2dd4bf', rust: '#fb923c', java: '#f87171', kotlin: '#a78bfa',
    c: '#94a3b8', cpp: '#818cf8', csharp: '#34d399', ruby: '#fb7185',
    json: '#64748b', shell: '#4ade80', sql: '#f472b6'
  };
  const HULL_PALETTE = [
    'rgba(79,140,255,0.09)', 'rgba(167,139,250,0.09)', 'rgba(52,211,153,0.09)',
    'rgba(251,191,36,0.08)', 'rgba(56,189,248,0.09)', 'rgba(251,113,133,0.08)'
  ];

  const S = {
    overview: null,
    health: null,
    nodes: [],
    edges: [],
    nodeMap: new Map(),
    layout: 'constellation', // constellation | layered | radial
    overlay: 'language',     // language | hotspots | cycles | orphans
    filterText: '',
    showTests: true,
    selectedId: null,
    hoveredId: null,
    impactSet: null,         // {seed:Set, hop1:Set, hop2:Set, tests:Set}
    traceIsolation: null,    // {label:string, nodes:Set, edges:Set}
    cam: { x: 0, y: 0, zoom: 1 },
    draggingNode: null,
    panning: false,
    panStart: { x: 0, y: 0, cx: 0, cy: 0 },
    simTicks: 0,
    lastTrace: null,
    lastPack: null,
    paletteIdx: 0,
    paletteItems: []
  };

  const $ = id => document.getElementById(id);
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

  function toast(msg) {
    const el = $('toast');
    el.textContent = msg;
    el.classList.add('show');
    clearTimeout(el._t);
    el._t = setTimeout(() => el.classList.remove('show'), 2200);
  }

  async function api(url, opts) {
    const res = await fetch(url, opts);
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
    return data;
  }

  // Single-pass syntax highlighter (never chains .replace on HTML)
  const TOK_RE = /(#[^\n]*|\/\/[^\n]*|\/\*[\s\S]*?\*\/)|(["]{3}[\s\S]*?["]{3}|[']{3}[\s\S]*?[']{3}|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|\b(def|class|async|await|return|import|from|as|if|elif|else|for|while|try|except|finally|with|yield|raise|lambda|pass|break|continue|in|not|and|or|is|None|True|False|function|const|let|var|export|default|interface|type|struct|impl|pub|fn|func|package|match)\b|\b(\d+(?:\.\d+)?)\b|\b([A-Za-z_][A-Za-z0-9_]*)(?=\s*\()/g;
  function highlightCode(raw) {
    let out = '', last = 0, m;
    TOK_RE.lastIndex = 0;
    while ((m = TOK_RE.exec(raw)) !== null) {
      if (m.index > last) out += esc(raw.slice(last, m.index));
      if (m[1]) out += `<span class="tok-com">${esc(m[1])}</span>`;
      else if (m[2]) out += `<span class="tok-str">${esc(m[2])}</span>`;
      else if (m[3]) out += `<span class="tok-kw">${esc(m[3])}</span>`;
      else if (m[4]) out += `<span class="tok-num">${esc(m[4])}</span>`;
      else if (m[5]) out += `<span class="tok-fn">${esc(m[5])}</span>`;
      last = TOK_RE.lastIndex;
    }
    return out + esc(raw.slice(last));
  }

  // View switching
  function switchView(name) {
    document.querySelectorAll('.rail-btn').forEach(b => b.classList.toggle('active', b.dataset.view === name));
    document.querySelectorAll('.view').forEach(v => v.classList.toggle('active', v.id === 'view-' + name));
    if (name === 'graph') { resizeCanvas(); drawGraph(); }
    if (name === 'symbols' && !$('symTbody').children.length) loadSymbols();
    if (name === 'health') loadHealth();
    if (name === 'pack' && !S.lastPack) runPack();
    if (name === 'mcp') { loadMcpSetup(); loadDiff(); }
  }
  document.querySelectorAll('.rail-btn').forEach(b => b.addEventListener('click', () => switchView(b.dataset.view)));
  $('healthPill').addEventListener('click', () => switchView('health'));

  // Theme toggle
  $('btnTheme').addEventListener('click', () => {
    const cur = document.documentElement.getAttribute('data-theme');
    document.documentElement.setAttribute('data-theme', cur === 'dark' ? 'light' : 'dark');
    drawGraph();
  });

  // -----------------------------------------------------------------------
  // GRAPH ENGINE (Constellation + Cluster Hulls | Layered | Radial Blast)
  // -----------------------------------------------------------------------
  const canvas = $('graphCanvas');
  const ctx = canvas.getContext('2d');
  const miniCanvas = $('minimap');
  const mctx = miniCanvas.getContext('2d');

  function resizeCanvas() {
    const rect = canvas.parentElement.getBoundingClientRect();
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.max(1, Math.floor(rect.width * dpr));
    canvas.height = Math.max(1, Math.floor(rect.height * dpr));
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  window.addEventListener('resize', () => { resizeCanvas(); drawGraph(); });

  function visibleNodes() {
    const q = S.filterText.trim().toLowerCase();
    return S.nodes.filter(n => {
      if (!S.showTests && n.is_test) return false;
      if (q && !n.id.toLowerCase().includes(q)) return false;
      return true;
    });
  }

  function computeTargetPositions() {
    const vis = visibleNodes();
    if (!vis.length) return;

    if (S.layout === 'layered') {
      // Group by architectural layer (0 = Entrypoints -> max = Core Primitives)
      // Wrap tall layers into 2 clean sub-columns so labels NEVER overlap
      const byLayer = new Map();
      for (const n of vis) {
        const l = n.layer || 0;
        if (!byLayer.has(l)) byLayer.set(l, []);
        byLayer.get(l).push(n);
      }
      const layers = [...byLayer.keys()].sort((a, b) => a - b);
      const subColGap = 152;
      const layerGap = 135;
      const layerMeta = layers.map(l => {
        const arr = byLayer.get(l).sort((a, b) => (b.pagerank - a.pagerank) || a.id.localeCompare(b.id));
        const cols = arr.length > 8 ? 2 : 1;
        const rows = Math.ceil(arr.length / cols);
        const width = cols === 2 ? subColGap + 150 : 170;
        return { l, arr, cols, rows, width };
      });
      const totalW = layerMeta.reduce((acc, m) => acc + m.width, 0) + Math.max(0, layerMeta.length - 1) * layerGap;
      let cursorX = -totalW / 2;
      for (const m of layerMeta) {
        const centerX = cursorX + m.width / 2;
        const rowGap = 76;
        const totalH = Math.max(1, m.rows - 1) * rowGap;
        m.arr.forEach((n, idx) => {
          const c = idx % m.cols;
          const r = Math.floor(idx / m.cols);
          const xOff = m.cols === 2 ? (c === 0 ? -subColGap / 2 : subColGap / 2) : 0;
          n.tx = centerX + xOff;
          n.ty = r * rowGap - totalH / 2;
          if (!Number.isFinite(n.x)) { n.x = n.tx; n.y = n.ty; }
        });
        cursorX += m.width + layerGap;
      }
      S.simTicks = 28;
      return;
    }

    if (S.layout === 'radial') {
      const centerId = S.selectedId || (vis.slice().sort((a, b) => b.pagerank - a.pagerank)[0] || vis[0]).id;
      const rings = { 0: [], 1: [], 2: [], 3: [] };
      for (const n of vis) {
        if (n.id === centerId) rings[0].push(n);
        else if (S.impactSet && S.impactSet.hop1.has(n.id)) rings[1].push(n);
        else if (S.impactSet && S.impactSet.hop2.has(n.id)) rings[2].push(n);
        else rings[3].push(n);
      }
      const radii = { 0: 0, 1: 185, 2: 330, 3: 470 };
      [0, 1, 2, 3].forEach(r => {
        const arr = rings[r];
        arr.forEach((n, i) => {
          if (r === 0) {
            n.tx = 0; n.ty = 0;
          } else {
            const ang = (i / Math.max(1, arr.length)) * Math.PI * 2 - Math.PI / 2;
            n.tx = Math.cos(ang) * radii[r];
            n.ty = Math.sin(ang) * radii[r];
          }
          if (!Number.isFinite(n.x)) { n.x = n.tx; n.y = n.ty; }
        });
      });
      S.simTicks = 28;
      return;
    }

    // Constellation: directory-clustered seed + smooth force relaxation
    const dirs = [...new Set(vis.map(n => n.dir))].sort();
    const dirAngles = new Map();
    dirs.forEach((d, i) => dirAngles.set(d, (i / Math.max(1, dirs.length)) * Math.PI * 2));
    const spread = Math.max(170, Math.sqrt(vis.length) * 68);
    vis.forEach((n, idx) => {
      if (!Number.isFinite(n.x)) {
        const ang = dirAngles.get(n.dir) || 0;
        const jitter = ((idx % 7) - 3) * 28;
        const rad = dirs.length > 1 ? spread * 0.55 + jitter : spread * 0.35;
        const localAng = ang + ((idx % 11) - 5) * 0.16;
        n.x = Math.cos(localAng) * rad;
        n.y = Math.sin(localAng) * rad;
        n.vx = 0; n.vy = 0;
      }
    });
    // Run deterministic synchronous warm-up ticks so initial view is crisp immediately
    runForceSteps(vis, 95);
    S.simTicks = 35;
  }

  function runForceSteps(vis, steps) {
    const idSet = new Set(vis.map(n => n.id));
    const visEdges = S.edges.filter(e => idSet.has(e.source) && idSet.has(e.target));
    const dirs = [...new Set(vis.map(n => n.dir))].sort();
    const dirCenter = new Map();
    const ringR = dirs.length > 1 ? Math.max(230, Math.sqrt(vis.length) * 64) : 0;
    dirs.forEach((d, i) => {
      const a = (i / Math.max(1, dirs.length)) * Math.PI * 2 - Math.PI / 2;
      dirCenter.set(d, { x: Math.cos(a) * ringR, y: Math.sin(a) * ringR });
    });

    for (let s = 0; s < steps; s++) {
      // Repulsion + collision separation
      for (let i = 0; i < vis.length; i++) {
        const a = vis[i];
        for (let j = i + 1; j < vis.length; j++) {
          const b = vis[j];
          let dx = a.x - b.x, dy = a.y - b.y;
          let d2 = dx * dx + dy * dy + 0.01;
          let d = Math.sqrt(d2);
          const minSep = (a.r + b.r) + 56;
          let f = 2900 / d2;
          if (d < minSep) f += (minSep - d) * 0.22;
          const fx = (dx / d) * f, fy = (dy / d) * f;
          a.vx += fx; a.vy += fy;
          b.vx -= fx; b.vy -= fy;
        }
      }
      // Edge spring attraction
      for (const e of visEdges) {
        const a = S.nodeMap.get(e.source), b = S.nodeMap.get(e.target);
        if (!a || !b) continue;
        const dx = b.x - a.x, dy = b.y - a.y;
        const d = Math.sqrt(dx * dx + dy * dy) || 1;
        const targetLen = a.dir === b.dir ? 125 : 210;
        const f = (d - targetLen) * 0.012;
        const fx = (dx / d) * f, fy = (dy / d) * f;
        a.vx += fx; a.vy += fy;
        b.vx -= fx; b.vy -= fy;
      }
      // Soft cluster gravity
      for (const n of vis) {
        const c = dirCenter.get(n.dir) || { x: 0, y: 0 };
        n.vx += (c.x - n.x) * 0.014;
        n.vy += (c.y - n.y) * 0.014;
        n.vx *= 0.82; n.vy *= 0.82;
        if (S.draggingNode !== n) {
          n.x += Math.max(-24, Math.min(24, n.vx));
          n.y += Math.max(-24, Math.min(24, n.vy));
        }
      }
    }
  }

  function heatColor(score) {
    if (score >= 75) return '#fb7185';
    if (score >= 48) return '#fb923c';
    if (score >= 25) return '#fbbf24';
    return '#475569';
  }

  function nodeColor(n) {
    if (S.overlay === 'hotspots') return heatColor(n.hotspot_score || 0);
    if (S.overlay === 'cycles') return n.in_cycle ? '#fb7185' : '#334155';
    if (S.overlay === 'orphans') return n.is_orphan ? '#c084fc' : '#334155';
    if (S.impactSet) {
      if (S.impactSet.seed.has(n.id)) return '#4f8cff';
      if (S.impactSet.tests.has(n.id)) return '#34d399';
      if (S.impactSet.hop1.has(n.id)) return '#fbbf24';
      if (S.impactSet.hop2.has(n.id)) return '#a78bfa';
    }
    return LANG_COLORS[n.language] || '#60a5fa';
  }

  function nodeAlpha(n) {
    if (S.traceIsolation) return S.traceIsolation.nodes.has(n.id) ? 1.0 : 0.14;
    if (S.overlay === 'cycles') return n.in_cycle ? 1.0 : 0.2;
    if (S.overlay === 'orphans') return n.is_orphan ? 1.0 : 0.2;
    if (S.impactSet) {
      const inImp = S.impactSet.seed.has(n.id) || S.impactSet.hop1.has(n.id) || S.impactSet.hop2.has(n.id) || S.impactSet.tests.has(n.id);
      return inImp ? 1.0 : 0.22;
    }
    return 1.0;
  }

  function fitView() {
    const vis = visibleNodes();
    if (!vis.length) return;
    const rect = canvas.parentElement.getBoundingClientRect();
    const drawerOpen = $('inspectorDrawer').classList.contains('open');
    const padL = 60, padR = drawerOpen ? 445 : 60, padT = 82, padB = 110;
    const availW = Math.max(220, rect.width - padL - padR);
    const availH = Math.max(220, rect.height - padT - padB);

    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    for (const n of vis) {
      minX = Math.min(minX, n.x - 45); maxX = Math.max(maxX, n.x + 45);
      minY = Math.min(minY, n.y - 35); maxY = Math.max(maxY, n.y + 35);
    }
    const bw = Math.max(120, maxX - minX), bh = Math.max(120, maxY - minY);
    const z = Math.max(0.28, Math.min(1.55, Math.min(availW / bw, availH / bh) * 0.92));
    S.cam.zoom = z;
    S.cam.x = padL + availW / 2 - ((minX + maxX) / 2) * z;
    S.cam.y = padT + availH / 2 - ((minY + maxY) / 2) * z;
    $('zoomLabel').textContent = Math.round(S.cam.zoom * 100) + '%';
    drawGraph();
  }

  function worldToScreen(wx, wy) {
    return { x: wx * S.cam.zoom + S.cam.x, y: wy * S.cam.zoom + S.cam.y };
  }
  function screenToWorld(sx, sy) {
    return { x: (sx - S.cam.x) / S.cam.zoom, y: (sy - S.cam.y) / S.cam.zoom };
  }

  function updateLegend() {
    const el = $('graphLegend');
    if (S.overlay === 'hotspots') {
      el.innerHTML = [
        ['#fb7185', 'Critical (75+)'], ['#fb923c', 'High (48+)'],
        ['#fbbf24', 'Medium'], ['#475569', 'Low']
      ].map(([c, l]) => `<span class="legend-item"><i class="dot" style="background:${c}"></i>${l}</span>`).join('');
      return;
    }
    if (S.overlay === 'cycles') {
      el.innerHTML = `<span class="legend-item"><i class="dot" style="background:#fb7185"></i>Circular Dep Cycle</span>`;
      return;
    }
    if (S.overlay === 'orphans') {
      el.innerHTML = `<span class="legend-item"><i class="dot" style="background:#c084fc"></i>Orphan Module</span>`;
      return;
    }
    if (S.impactSet) {
      el.innerHTML = [
        ['#4f8cff', 'Target'], ['#fbbf24', 'Hop 1'], ['#a78bfa', 'Hop 2+'], ['#34d399', 'Tests']
      ].map(([c, l]) => `<span class="legend-item"><i class="dot" style="background:${c}"></i>${l}</span>`).join('');
      return;
    }
    const langs = Object.keys((S.overview && S.overview.languages) || {}).slice(0, 6);
    el.innerHTML = langs.map(l =>
      `<span class="legend-item"><i class="dot" style="background:${LANG_COLORS[l] || '#60a5fa'}"></i>${esc(l)}</span>`
    ).join('');
  }

  function drawGraph() {
    const rect = canvas.parentElement.getBoundingClientRect();
    const w = rect.width, h = rect.height;
    const isLight = document.documentElement.getAttribute('data-theme') === 'light';
    ctx.clearRect(0, 0, w, h);

    const vis = visibleNodes();
    const visSet = new Set(vis.map(n => n.id));
    ctx.save();
    ctx.translate(S.cam.x, S.cam.y);
    ctx.scale(S.cam.zoom, S.cam.zoom);

    // 1. Background Layout Guides (Cluster Hulls | Layer Lanes | Radial Rings)
    if (S.layout === 'constellation' && vis.length > 2) {
      const groups = new Map();
      for (const n of vis) {
        if (!groups.has(n.dir)) groups.set(n.dir, []);
        groups.get(n.dir).push(n);
      }
      let gi = 0;
      for (const [dir, arr] of groups.entries()) {
        if (arr.length < 2) { gi++; continue; }
        let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
        for (const n of arr) {
          minX = Math.min(minX, n.x - 42); maxX = Math.max(maxX, n.x + 42);
          minY = Math.min(minY, n.y - 34); maxY = Math.max(maxY, n.y + 38);
        }
        const pad = 24;
        ctx.fillStyle = HULL_PALETTE[gi % HULL_PALETTE.length];
        ctx.strokeStyle = isLight ? 'rgba(15,23,42,0.09)' : 'rgba(255,255,255,0.07)';
        ctx.lineWidth = 1.2 / S.cam.zoom;
        ctx.beginPath();
        ctx.roundRect(minX - pad, minY - pad, (maxX - minX) + pad * 2, (maxY - minY) + pad * 2, 18);
        ctx.fill(); ctx.stroke();

        ctx.fillStyle = isLight ? 'rgba(15,23,42,0.52)' : 'rgba(203,213,225,0.48)';
        ctx.font = '700 11px ui-monospace, monospace';
        ctx.fillText(dir + '/', minX - pad + 12, minY - pad + 17);
        gi++;
      }
    } else if (S.layout === 'layered') {
      const byL = new Map();
      for (const n of vis) {
        const l = n.layer || 0;
        if (!byL.has(l)) byL.set(l, []);
        byL.get(l).push(n);
      }
      const tierNames = ['L0 Entrypoints', 'L1 Orchestration', 'L2 Services', 'L3 Domain', 'L4 Core Primitives'];
      for (const [l, arr] of byL.entries()) {
        const minX = Math.min(...arr.map(n => n.x)) - 84, maxX = Math.max(...arr.map(n => n.x)) + 84;
        const minY = Math.min(...arr.map(n => n.y)) - 58, maxY = Math.max(...arr.map(n => n.y)) + 58;
        ctx.fillStyle = isLight ? 'rgba(15,23,42,0.03)' : 'rgba(255,255,255,0.025)';
        ctx.strokeStyle = isLight ? 'rgba(15,23,42,0.08)' : 'rgba(255,255,255,0.07)';
        ctx.lineWidth = 1.1 / S.cam.zoom;
        ctx.beginPath();
        ctx.roundRect(minX, minY, maxX - minX, maxY - minY, 16);
        ctx.fill(); ctx.stroke();
        ctx.fillStyle = isLight ? '#475569' : '#94a3b8';
        ctx.font = '700 11.5px ui-sans-serif, system-ui';
        ctx.textAlign = 'center';
        ctx.fillText(tierNames[l] || ('L' + l + ' Core'), (minX + maxX) / 2, minY + 22);
        ctx.textAlign = 'left';
      }
    } else if (S.layout === 'radial') {
      const rings = [[185, 'Hop 1 Direct', '#fbbf24'], [330, 'Hop 2-3 Transitive', '#a78bfa'], [470, 'Other Modules', '#64748b']];
      for (const [rad, lbl, col] of rings) {
        ctx.strokeStyle = col + '33';
        ctx.setLineDash([6, 6]);
        ctx.lineWidth = 1.2 / S.cam.zoom;
        ctx.beginPath();
        ctx.arc(0, 0, rad, 0, Math.PI * 2);
        ctx.stroke();
        ctx.setLineDash([]);
        ctx.fillStyle = col + 'aa';
        ctx.font = '600 10px ui-sans-serif, system-ui';
        ctx.fillText(lbl, 8, -rad + 14);
      }
    }

    // 2. Edges (Smooth curves with directional arrows)
    for (const e of S.edges) {
      if (!visSet.has(e.source) || !visSet.has(e.target)) continue;
      const a = S.nodeMap.get(e.source), b = S.nodeMap.get(e.target);
      if (!a || !b) continue;

      const key = e.source + '->' + e.target;
      const isTraceEdge = S.traceIsolation && S.traceIsolation.edges.has(key);
      const isCycleEdge = e.in_cycle;
      const touchesSel = S.selectedId && (e.source === S.selectedId || e.target === S.selectedId);

      let stroke = isLight ? 'rgba(15,23,42,0.16)' : 'rgba(148,163,184,0.20)';
      let lw = 1.1;
      if (S.traceIsolation) {
        stroke = isTraceEdge ? '#4f8cff' : (isLight ? 'rgba(15,23,42,0.04)' : 'rgba(148,163,184,0.04)');
        lw = isTraceEdge ? 2.6 : 0.7;
      } else if (S.overlay === 'cycles') {
        stroke = isCycleEdge ? '#fb7185' : 'rgba(148,163,184,0.06)';
        lw = isCycleEdge ? 2.4 : 0.7;
      } else if (touchesSel) {
        stroke = e.target === S.selectedId ? '#fbbf24' : '#4f8cff';
        lw = 2.0;
      } else if (isCycleEdge) {
        stroke = 'rgba(251,113,133,0.48)';
        lw = 1.5;
      }

      const dx = b.x - a.x, dy = b.y - a.y;
      const dist = Math.hypot(dx, dy) || 1;
      const mx = (a.x + b.x) / 2 - (dy / dist) * (S.layout === 'layered' ? 12 : 16);
      const my = (a.y + b.y) / 2 + (dx / dist) * (S.layout === 'layered' ? 12 : 16);

      ctx.strokeStyle = stroke;
      ctx.lineWidth = lw / Math.sqrt(S.cam.zoom);
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.quadraticCurveTo(mx, my, b.x, b.y);
      ctx.stroke();

      // Directional arrowhead for highlighted / traced / cycle edges
      if (isTraceEdge || touchesSel || (S.overlay === 'cycles' && isCycleEdge)) {
        const ang = Math.atan2(b.y - my, b.x - mx);
        const ax = b.x - Math.cos(ang) * (b.r + 5);
        const ay = b.y - Math.sin(ang) * (b.r + 5);
        ctx.fillStyle = stroke;
        ctx.beginPath();
        ctx.moveTo(ax, ay);
        ctx.lineTo(ax - Math.cos(ang - 0.42) * 8, ay - Math.sin(ang - 0.42) * 8);
        ctx.lineTo(ax - Math.cos(ang + 0.42) * 8, ay - Math.sin(ang + 0.42) * 8);
        ctx.closePath();
        ctx.fill();
      }
    }

    // 3. Nodes + Crisp Pill Labels
    for (const n of vis) {
      const col = nodeColor(n);
      const alpha = nodeAlpha(n);
      const isSel = n.id === S.selectedId;
      const isHov = n.id === S.hoveredId;

      ctx.save();
      ctx.globalAlpha = alpha;

      // Halo glow for selected / hovered / critical hotspot / cycle
      if (isSel || isHov || (S.overlay === 'hotspots' && n.hotspot_score >= 75) || (S.overlay === 'cycles' && n.in_cycle)) {
        ctx.beginPath();
        ctx.arc(n.x, n.y, n.r + (isSel ? 8 : 5), 0, Math.PI * 2);
        ctx.fillStyle = col + '38';
        ctx.fill();
      }

      // Main orb
      ctx.beginPath();
      ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2);
      ctx.fillStyle = col;
      ctx.fill();
      ctx.lineWidth = isSel ? 2.6 : 1.4;
      ctx.strokeStyle = isSel ? '#ffffff' : (isLight ? '#ffffff' : '#07090e');
      ctx.stroke();

      // Pill label
      const showLabel = S.cam.zoom >= 0.46 || isSel || isHov || n.in_degree >= 2 || (S.traceIsolation && S.traceIsolation.nodes.has(n.id));
      if (showLabel) {
        const text = n.label;
        ctx.font = `${isSel ? 700 : 600} 11px ui-monospace, Consolas, monospace`;
        const tw = ctx.measureText(text).width;
        const px = n.x - tw / 2 - 5, py = n.y + n.r + 5;
        ctx.fillStyle = isLight ? 'rgba(255,255,255,0.92)' : 'rgba(10,13,20,0.86)';
        ctx.strokeStyle = isSel ? col : (isLight ? 'rgba(15,23,42,0.14)' : 'rgba(255,255,255,0.10)');
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.roundRect(px, py, tw + 10, 17, 5);
        ctx.fill(); ctx.stroke();
        ctx.fillStyle = isLight ? '#0f172a' : '#e2e8f0';
        ctx.fillText(text, px + 5, py + 12);
      }
      ctx.restore();
    }

    ctx.restore();
    drawMinimap(vis, w, h);
  }

  function drawMinimap(vis, viewW, viewH) {
    const mw = miniCanvas.width, mh = miniCanvas.height;
    mctx.clearRect(0, 0, mw, mh);
    if (!vis.length) return;
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    for (const n of vis) {
      minX = Math.min(minX, n.x); maxX = Math.max(maxX, n.x);
      minY = Math.min(minY, n.y); maxY = Math.max(maxY, n.y);
    }
    const pad = 45;
    minX -= pad; maxX += pad; minY -= pad; maxY += pad;
    const scale = Math.min(mw / Math.max(1, maxX - minX), mh / Math.max(1, maxY - minY));
    const ox = (mw - (maxX - minX) * scale) / 2 - minX * scale;
    const oy = (mh - (maxY - minY) * scale) / 2 - minY * scale;

    for (const n of vis) {
      mctx.fillStyle = nodeColor(n);
      mctx.globalAlpha = nodeAlpha(n);
      mctx.beginPath();
      mctx.arc(n.x * scale + ox, n.y * scale + oy, n.id === S.selectedId ? 3.2 : 2.1, 0, Math.PI * 2);
      mctx.fill();
    }
    mctx.globalAlpha = 1;
    // Viewport box
    const tl = screenToWorld(0, 0), br = screenToWorld(viewW, viewH);
    mctx.strokeStyle = '#4f8cff';
    mctx.lineWidth = 1.2;
    mctx.strokeRect(tl.x * scale + ox, tl.y * scale + oy, (br.x - tl.x) * scale, (br.y - tl.y) * scale);
  }

  function animateGraph() {
    if (S.simTicks > 0) {
      const vis = visibleNodes();
      if (S.layout === 'constellation') {
        runForceSteps(vis, 1);
      } else {
        for (const n of vis) {
          if (Number.isFinite(n.tx)) {
            n.x += (n.tx - n.x) * 0.24;
            n.y += (n.ty - n.y) * 0.24;
          }
        }
      }
      S.simTicks--;
      drawGraph();
    }
    requestAnimationFrame(animateGraph);
  }
  requestAnimationFrame(animateGraph);

  function hitNode(sx, sy) {
    const w = screenToWorld(sx, sy);
    const vis = visibleNodes();
    for (let i = vis.length - 1; i >= 0; i--) {
      const n = vis[i];
      if (Math.hypot(w.x - n.x, w.y - n.y) <= n.r + 7) return n;
    }
    return null;
  }

  // Canvas pointer interactions
  canvas.addEventListener('mousedown', e => {
    const rect = canvas.getBoundingClientRect();
    const sx = e.clientX - rect.left, sy = e.clientY - rect.top;
    const hit = hitNode(sx, sy);
    if (hit) {
      S.draggingNode = hit;
      S._dragMoved = false;
    } else {
      S.panning = true;
      S.panStart = { x: sx, y: sy, cx: S.cam.x, cy: S.cam.y };
    }
  });

  window.addEventListener('mousemove', e => {
    const rect = canvas.getBoundingClientRect();
    const sx = e.clientX - rect.left, sy = e.clientY - rect.top;
    if (S.draggingNode) {
      const w = screenToWorld(sx, sy);
      S.draggingNode.x = w.x; S.draggingNode.y = w.y;
      S.draggingNode.tx = w.x; S.draggingNode.ty = w.y;
      S._dragMoved = true;
      drawGraph();
      return;
    }
    if (S.panning) {
      S.cam.x = S.panStart.cx + (sx - S.panStart.x);
      S.cam.y = S.panStart.cy + (sy - S.panStart.y);
      drawGraph();
      return;
    }
    if (e.target === canvas) {
      const hit = hitNode(sx, sy);
      const prev = S.hoveredId;
      S.hoveredId = hit ? hit.id : null;
      canvas.style.cursor = hit ? 'pointer' : 'grab';
      const tt = $('nodeTooltip');
      if (hit) {
        $('ttPath').textContent = hit.id;
        $('ttDoc').textContent = hit.doc || `${hit.language} · ${hit.symbols} symbols · ${hit.churn} git commits`;
        $('ttLayer').textContent = 'L' + (hit.layer || 0);
        $('ttDeg').textContent = `${hit.in_degree} / ${hit.out_degree}`;
        $('ttHot').textContent = `${hit.hotspot_score || 0}`;
        tt.style.left = Math.min(rect.width - 280, sx + 16) + 'px';
        tt.style.top = Math.min(rect.height - 120, sy + 16) + 'px';
        tt.classList.add('show');
      } else {
        tt.classList.remove('show');
      }
      if (prev !== S.hoveredId) drawGraph();
    }
  });

  window.addEventListener('mouseup', () => {
    if (S.draggingNode && !S._dragMoved) selectFile(S.draggingNode.id);
    S.draggingNode = null;
    S.panning = false;
  });

  canvas.addEventListener('wheel', e => {
    e.preventDefault();
    const rect = canvas.getBoundingClientRect();
    const sx = e.clientX - rect.left, sy = e.clientY - rect.top;
    const before = screenToWorld(sx, sy);
    const factor = e.deltaY < 0 ? 1.12 : 0.89;
    S.cam.zoom = Math.max(0.22, Math.min(2.6, S.cam.zoom * factor));
    S.cam.x = sx - before.x * S.cam.zoom;
    S.cam.y = sy - before.y * S.cam.zoom;
    $('zoomLabel').textContent = Math.round(S.cam.zoom * 100) + '%';
    drawGraph();
  }, { passive: false });

  // Layout & Overlay buttons
  document.querySelectorAll('[data-layout]').forEach(btn => btn.addEventListener('click', () => {
    S.layout = btn.dataset.layout;
    document.querySelectorAll('[data-layout]').forEach(b => b.classList.toggle('active', b === btn));
    computeTargetPositions();
    setTimeout(fitView, 220);
  }));
  document.querySelectorAll('[data-overlay]').forEach(btn => btn.addEventListener('click', () => {
    S.overlay = btn.dataset.overlay;
    document.querySelectorAll('[data-overlay]').forEach(b => b.classList.toggle('active', b === btn));
    updateLegend();
    drawGraph();
  }));
  $('graphFilter').addEventListener('input', e => { S.filterText = e.target.value; drawGraph(); });
  $('toggleTests').addEventListener('change', e => { S.showTests = e.target.checked; computeTargetPositions(); fitView(); });
  $('btnZoomIn').addEventListener('click', () => { S.cam.zoom = Math.min(2.6, S.cam.zoom * 1.18); $('zoomLabel').textContent = Math.round(S.cam.zoom*100)+'%'; drawGraph(); });
  $('btnZoomOut').addEventListener('click', () => { S.cam.zoom = Math.max(0.22, S.cam.zoom * 0.84); $('zoomLabel').textContent = Math.round(S.cam.zoom*100)+'%'; drawGraph(); });
  $('btnFit').addEventListener('click', fitView);
  $('btnClearTrace').addEventListener('click', () => {
    S.traceIsolation = null;
    $('traceBanner').classList.remove('show');
    drawGraph();
  });
  $('btnExportPng').addEventListener('click', () => {
    const a = document.createElement('a');
    a.download = `${(S.overview && S.overview.workspace_name) || 'codelore'}-graph.png`;
    a.href = canvas.toDataURL('image/png');
    a.click();
    toast('Graph exported as high-res PNG');
  });
  $('btnCopyMermaid').addEventListener('click', async () => {
    const h = S.health || await api('/api/health');
    S.health = h;
    await navigator.clipboard.writeText(h.architecture.mermaid);
    toast('Architecture Mermaid diagram copied');
  });

  // -----------------------------------------------------------------------
  // INSPECTOR DRAWER
  // -----------------------------------------------------------------------
  async function selectFile(relpath) {
    S.selectedId = relpath;
    $('inspectorDrawer').classList.add('open');
    $('graphControls').classList.add('shifted');
    $('inspPath').textContent = relpath;
    $('inspMeta').textContent = 'Loading AST skeleton & blast radius...';
    $('inspBody').innerHTML = '';

    try {
      const fd = await api('/api/file?path=' + encodeURIComponent(relpath));
      const imp = fd.impact || {};
      const node = S.nodeMap.get(relpath);
      S.impactSet = {
        seed: new Set([relpath]),
        hop1: new Set(imp.direct_dependents || []),
        hop2: new Set((imp.transitive_dependents || []).map(x => x.path)),
        tests: new Set(imp.affected_tests || [])
      };
      updateLegend();
      if (S.layout === 'radial') { computeTargetPositions(); setTimeout(fitView, 220); }
      else drawGraph();

      const riskCls = imp.risk_level === 'high' ? 'pill-bad' : imp.risk_level === 'medium' ? 'pill-warn' : 'pill-good';
      $('inspMeta').innerHTML = `${esc(fd.language)} · ${fd.lines} lines · L${node ? node.layer : 0} · <span class="pill ${riskCls}" style="padding:1px 7px">${esc(imp.risk_level || 'low')} blast</span>`;

      const hop1Html = (imp.direct_dependents || []).map(p => `<span class="chip chip-hop1" data-jump="${esc(p)}">${esc(p)}</span>`).join('') || '<span style="color:var(--text-dim);font-size:11px">None</span>';
      const hop2Html = (imp.transitive_dependents || []).map(x => `<span class="chip chip-hop2" data-jump="${esc(x.path)}">${esc(x.path)} (h${x.hops})</span>`).join('');
      const testHtml = (imp.affected_tests || []).map(p => `<span class="chip chip-test" data-jump="${esc(p)}">${esc(p)}</span>`).join('') || '<span style="color:var(--text-dim);font-size:11px">No test files directly impacted</span>';
      const symHtml = (fd.symbols || []).slice(0, 24).map(s =>
        `<span class="chip" title="${esc(s.kind)} L${s.lineno}-${s.end_lineno}">${esc(s.qualname)}</span>`
      ).join('') || '<span style="color:var(--text-dim);font-size:11px">No definitions</span>';

      $('inspBody').innerHTML = `
        ${fd.module_doc ? `<div style="font-size:12px;color:var(--text-muted)">${esc(fd.module_doc)}</div>` : ''}
        <div>
          <div class="card-title"><span>Blast Radius (${imp.total_impacted_files || 0} impacted)</span></div>
          <div class="chip-list">${hop1Html}${hop2Html}</div>
        </div>
        <div>
          <div class="card-title"><span>Affected Tests</span></div>
          <div class="chip-list">${testHtml}</div>
        </div>
        <div>
          <div class="card-title"><span>AST Definitions (${(fd.symbols || []).length})</span></div>
          <div class="chip-list">${symHtml}</div>
        </div>
        <div>
          <div class="card-title"><span>Source Preview ${fd.truncated ? '(cAST excerpt)' : ''}</span></div>
          <pre class="code">${highlightCode(fd.excerpt || '')}</pre>
        </div>
      `;
      $('inspBody').querySelectorAll('[data-jump]').forEach(el => {
        el.addEventListener('click', () => selectFile(el.dataset.jump));
      });
    } catch (err) {
      $('inspBody').innerHTML = `<div style="color:var(--rose)">${esc(err.message)}</div>`;
    }
  }

  $('btnCloseDrawer').addEventListener('click', () => {
    $('inspectorDrawer').classList.remove('open');
    $('graphControls').classList.remove('shifted');
    S.selectedId = null; S.impactSet = null;
    updateLegend(); drawGraph();
  });
  $('btnInspRadial').addEventListener('click', () => {
    if (!S.selectedId) return;
    S.layout = 'radial';
    document.querySelectorAll('[data-layout]').forEach(b => b.classList.toggle('active', b.dataset.layout === 'radial'));
    computeTargetPositions(); setTimeout(fitView, 220);
  });
  $('btnInspTrace').addEventListener('click', () => {
    if (!S.selectedId) return;
    $('traceSrc').value = S.selectedId;
    $('traceDst').value = '';
    switchView('trace');
    runTrace();
  });
  $('btnInspPack').addEventListener('click', () => {
    if (!S.selectedId) return;
    $('packQuery').value = S.selectedId;
    switchView('pack');
    runPack();
  });

  // -----------------------------------------------------------------------
  // SEARCH VIEW
  // -----------------------------------------------------------------------
  async function runSearch() {
    const q = $('searchInput').value.trim();
    if (!q) return;
    $('searchMeta').textContent = 'Searching...';
    const data = await api('/api/search?q=' + encodeURIComponent(q) + '&top=12');
    $('searchMeta').textContent = `${data.results.length} hits · ${data.latency_ms} ms · ${data.ranking_mode}`;
    $('searchResults').innerHTML = data.results.map((r, i) => `
      <div class="card">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:8px;flex-wrap:wrap">
          <div style="display:flex;align-items:center;gap:8px">
            <span class="pill pill-accent">#${i + 1}</span>
            <strong style="font-family:var(--font-mono);cursor:pointer" data-open="${esc(r.path)}">${esc(r.path)}</strong>
            <span class="pill">score ${r.score}</span>
            ${r.savings_pct > 0 ? `<span class="pill pill-good">${r.savings_pct}% cAST saved</span>` : ''}
          </div>
          <button class="btn btn-sm" data-open="${esc(r.path)}">Inspect on Graph</button>
        </div>
        ${r.doc ? `<div style="font-size:12px;color:var(--text-muted);margin-bottom:8px">${esc(r.doc)}</div>` : ''}
        ${r.chunk ? `<pre class="code">${highlightCode(r.chunk)}</pre>` : ''}
      </div>
    `).join('') || '<div class="card">No matching files found.</div>';
    $('searchResults').querySelectorAll('[data-open]').forEach(el => el.addEventListener('click', () => {
      switchView('graph'); selectFile(el.dataset.open);
    }));
  }
  $('btnRunSearch').addEventListener('click', runSearch);
  $('searchInput').addEventListener('keydown', e => { if (e.key === 'Enter') runSearch(); });

  // -----------------------------------------------------------------------
  // SYMBOLS VIEW
  // -----------------------------------------------------------------------
  async function loadSymbols() {
    const q = $('symQuery').value.trim();
    const kind = $('symKind').value;
    const data = await api(`/api/symbols?q=${encodeURIComponent(q)}&kind=${encodeURIComponent(kind)}&limit=100`);
    $('symCountPill').textContent = `${data.count} / ${data.total_definitions} definitions`;
    $('symTbody').innerHTML = data.symbols.map(s => `
      <tr class="click-row" data-path="${esc(s.path)}">
        <td style="font-family:var(--font-mono);font-weight:600">${esc(s.qualname)}</td>
        <td><span class="pill">${esc(s.kind)}</span></td>
        <td style="font-family:var(--font-mono);color:var(--text-muted)">${esc(s.path)}:${s.lineno}</td>
        <td><span class="pill ${s.caller_count > 3 ? 'pill-warn' : ''}">${s.caller_count} callers</span></td>
        <td><button class="btn btn-sm" data-trace-sym="${esc(s.name)}">Trace</button></td>
      </tr>
    `).join('');
    $('symTbody').querySelectorAll('tr').forEach(tr => tr.addEventListener('click', e => {
      if (e.target.dataset.traceSym) {
        $('traceSrc').value = e.target.dataset.traceSym;
        $('traceDst').value = '';
        switchView('trace'); runTrace();
        return;
      }
      switchView('graph'); selectFile(tr.dataset.path);
    }));
  }
  $('btnRunSyms').addEventListener('click', loadSymbols);
  $('symQuery').addEventListener('keydown', e => { if (e.key === 'Enter') loadSymbols(); });

  // -----------------------------------------------------------------------
  // EXECUTION FLOW & PATH TRACER VIEW
  // -----------------------------------------------------------------------
  async function runTrace() {
    const src = $('traceSrc').value.trim();
    const dst = $('traceDst').value.trim();
    const depth = $('traceDepth').value;
    if (!src) { toast('Enter a source file or symbol'); return; }
    const data = await api(`/api/trace?source=${encodeURIComponent(src)}&target=${encodeURIComponent(dst)}&depth=${depth}`);
    S.lastTrace = data;
    $('btnTraceIsolate').disabled = !data.subgraph_nodes.length;
    $('btnTraceMermaid').disabled = !data.mermaid;

    if (!data.found) {
      $('traceOutput').innerHTML = `<div class="card" style="color:var(--amber)">No directed call/import path found from <code>${esc(src)}</code>${dst ? ` to <code>${esc(dst)}</code>` : ''}.</div>`;
      return;
    }

    if (data.mode === 'path') {
      const chains = data.steps.map((steps, idx) => {
        const path = data.paths[idx];
        const parts = path.map((p, pi) => {
          const cls = pi === 0 ? 'src' : (pi === path.length - 1 ? 'dst' : '');
          const arrow = pi < steps.length ? `<div class="flow-arrow"><span>${esc(steps[pi].kind)}</span><span>───&gt;</span></div>` : '';
          return `<div class="flow-node ${cls}" data-jump="${esc(p)}">${esc(p)}</div>${arrow}`;
        }).join('');
        return `<div class="card"><div class="card-title"><span>Path #${idx + 1} (${steps.length} hops)</span></div><div class="flow-chain">${parts}</div></div>`;
      }).join('');
      $('traceOutput').innerHTML = `
        <div style="display:flex;flex-direction:column;gap:14px">
          ${chains}
          <div class="card"><div class="card-title"><span>Trace Mermaid Flowchart</span></div><pre class="code">${esc(data.mermaid)}</pre></div>
        </div>`;
    } else {
      const lvls = Object.entries(data.levels || {}).map(([lvl, arr]) => `
        <div style="margin-bottom:10px">
          <div style="font-size:11px;font-weight:700;color:var(--text-dim);margin-bottom:5px">HOP ${lvl} (${arr.length})</div>
          <div class="chip-list">${arr.map(p => `<span class="chip ${lvl === '0' ? 'chip-test' : 'chip-hop1'}" data-jump="${esc(p)}">${esc(p)}</span>`).join('')}</div>
        </div>
      `).join('');
      $('traceOutput').innerHTML = `
        <div class="grid-2">
          <div class="card"><div class="card-title"><span>Downstream Execution Tree (${data.subgraph_nodes.length} files)</span></div>${lvls}</div>
          <div class="card"><div class="card-title"><span>Mermaid Flowchart</span></div><pre class="code">${esc(data.mermaid)}</pre></div>
        </div>`;
    }
    $('traceOutput').querySelectorAll('[data-jump]').forEach(el => el.addEventListener('click', () => {
      switchView('graph'); selectFile(el.dataset.jump);
    }));
  }
  $('btnRunTrace').addEventListener('click', runTrace);
  $('btnTraceIsolate').addEventListener('click', () => {
    if (!S.lastTrace) return;
    S.traceIsolation = {
      label: S.lastTrace.target ? `Flow: ${S.lastTrace.source} -> ${S.lastTrace.target}` : `Downstream: ${S.lastTrace.source}`,
      nodes: new Set(S.lastTrace.subgraph_nodes || []),
      edges: new Set((S.lastTrace.subgraph_edges || []).map(e => e.source + '->' + e.target))
    };
    $('traceBannerText').textContent = S.traceIsolation.label + ` (${S.traceIsolation.nodes.size} modules)`;
    $('traceBanner').classList.add('show');
    switchView('graph');
    drawGraph();
  });
  $('btnTraceMermaid').addEventListener('click', async () => {
    if (!S.lastTrace) return;
    await navigator.clipboard.writeText(S.lastTrace.mermaid);
    toast('Trace Mermaid diagram copied');
  });

  // -----------------------------------------------------------------------
  // ARCHITECTURE HEALTH, HOTSPOTS & WIKI VIEW
  // -----------------------------------------------------------------------
  async function loadHealth(refresh = false) {
    const h = await api('/api/health' + (refresh ? '?refresh=1' : ''));
    S.health = h;

    // Score gauge
    const score = h.score || 0;
    const circ = 427.26;
    const arc = $('gaugeArc');
    arc.style.strokeDashoffset = String(circ * (1 - score / 100));
    arc.style.stroke = score >= 88 ? '#34d399' : score >= 70 ? '#fbbf24' : '#fb7185';
    $('healthScoreNum').textContent = score;
    $('healthGradeTxt').textContent = 'Grade ' + h.grade;

    const s = h.summary;
    $('healthKpis').innerHTML = [
      ['Architectural Layers', s.layers, ''],
      ['Circular Deps', s.cycles, s.cycles ? 'color:var(--rose)' : 'color:var(--emerald)'],
      ['Orphan Modules', s.orphans, s.orphans ? 'color:var(--amber)' : 'color:var(--emerald)'],
      ['Secret Findings', s.secrets, s.secrets ? 'color:var(--rose)' : 'color:var(--emerald)']
    ].map(([k, v, st]) => `<div style="background:var(--bg);border:1px solid var(--border);border-radius:9px;padding:10px 12px"><div style="font-size:11px;color:var(--text-dim)">${k}</div><div style="font-size:20px;font-weight:800;margin-top:2px;font-variant-numeric:tabular-nums;${st}">${v}</div></div>`).join('');

    $('healthDeductions').innerHTML = (h.deductions || []).length
      ? 'Score breakdown: ' + h.deductions.map(d => `<span class="pill pill-warn">-${d.penalty} ${esc(d.reason)}</span>`).join(' ')
      : '<span class="pill pill-good">Zero structural penalties detected — clean modular architecture!</span>';

    // Hotspots table
    $('hotspotTbody').innerHTML = (h.hotspots || []).slice(0, 14).map(r => {
      const col = heatColor(r.score);
      return `<tr class="click-row" data-jump="${esc(r.path)}">
        <td style="font-family:var(--font-mono);font-weight:600">${esc(r.path)}</td>
        <td><span class="bar-track"><span class="bar-fill" style="width:${r.score}%;background:${col}"></span></span> <b style="margin-left:6px;color:${col}">${r.score}</b></td>
        <td>${r.commits}</td><td>${r.in_degree}</td><td>${r.out_degree}</td><td>${r.symbols}</td>
      </tr>`;
    }).join('');
    $('hotspotTbody').querySelectorAll('tr').forEach(tr => tr.addEventListener('click', () => {
      switchView('graph'); selectFile(tr.dataset.jump);
    }));

    // Cycles
    $('cyclesPill').textContent = h.cycles.length;
    $('cyclesList').innerHTML = h.cycles.length
      ? h.cycles.map(c => `<div class="chip chip-cycle" style="width:100%;justify-content:space-between" data-cycle="${esc(c.join('|'))}">${esc(c.join(' -> '))}</div>`).join('')
      : '<span style="color:var(--emerald);font-size:12px">Zero circular dependencies found.</span>';
    $('cyclesList').querySelectorAll('[data-cycle]').forEach(el => el.addEventListener('click', () => {
      S.overlay = 'cycles';
      document.querySelectorAll('[data-overlay]').forEach(b => b.classList.toggle('active', b.dataset.overlay === 'cycles'));
      switchView('graph'); updateLegend(); drawGraph();
    }));

    // Orphans
    $('orphansPill').textContent = h.orphans.length;
    $('orphansList').innerHTML = h.orphans.length
      ? h.orphans.map(o => `<span class="chip" data-jump="${esc(o)}">${esc(o)}</span>`).join('')
      : '<span style="color:var(--emerald);font-size:12px">No unreferenced orphan modules.</span>';
    $('orphansList').querySelectorAll('[data-jump]').forEach(el => el.addEventListener('click', () => {
      switchView('graph'); selectFile(el.dataset.jump);
    }));

    // Secrets
    $('secretsPill').textContent = h.secrets.length;
    $('secretsList').innerHTML = h.secrets.length
      ? h.secrets.map(sec => `<div class="chip chip-cycle">${esc(sec.path)}:${sec.line} [${esc(sec.kind)}] ${esc(sec.preview)}</div>`).join('')
      : '<span style="color:var(--emerald);font-size:12px">No hardcoded credentials detected.</span>';

    // Clusters & Mermaid
    $('clustersList').innerHTML = (h.architecture.clusters || []).map(cl => `
      <div style="padding:10px 12px;border-radius:9px;background:var(--bg);border:1px solid var(--border)">
        <div style="display:flex;justify-content:space-between;align-items:center">
          <strong style="font-family:var(--font-mono)">${esc(cl.name)}</strong>
          <span class="pill">${cl.files} files · ${cl.symbols} syms · ${esc(cl.primary_language)}</span>
        </div>
        ${cl.hubs.length ? `<div class="chip-list" style="margin-top:7px">${cl.hubs.map(hb => `<span class="chip" data-jump="${esc(hb)}">${esc(hb)}</span>`).join('')}</div>` : ''}
      </div>
    `).join('');
    $('clustersList').querySelectorAll('[data-jump]').forEach(el => el.addEventListener('click', () => {
      switchView('graph'); selectFile(el.dataset.jump);
    }));
    $('healthMermaid').textContent = h.architecture.mermaid;
  }

  $('btnRefreshHealth').addEventListener('click', () => loadHealth(true));
  $('btnHealthOverlay').addEventListener('click', () => {
    S.overlay = 'hotspots';
    document.querySelectorAll('[data-overlay]').forEach(b => b.classList.toggle('active', b.dataset.overlay === 'hotspots'));
    switchView('graph'); updateLegend(); drawGraph();
  });
  $('btnCopyHealthMermaid').addEventListener('click', async () => {
    if (!S.health) return;
    await navigator.clipboard.writeText(S.health.architecture.mermaid);
    toast('Architecture Mermaid copied');
  });
  $('btnDownloadWiki').addEventListener('click', () => {
    if (!S.health) return;
    const blob = new Blob([S.health.architecture.markdown], { type: 'text/markdown' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `${S.health.architecture.workspace_name}-architecture.md`;
    a.click();
    toast('Downloaded Architecture Wiki Markdown');
  });

  // -----------------------------------------------------------------------
  // PACK VIEW
  // -----------------------------------------------------------------------
  async function runPack() {
    const q = $('packQuery').value.trim();
    const budget = $('packBudget').value;
    const top = $('packTop').value;
    const fmt = $('packFmt').value;
    const redact = $('packRedact').checked ? '1' : '0';
    $('packOutput').textContent = 'Packing AST-ranked context bundle...';
    const data = await api(`/api/pack?q=${encodeURIComponent(q)}&budget=${budget}&top=${top}&format=${fmt}&redact=${redact}`);
    S.lastPack = data;
    $('packOutput').textContent = data.content;
    $('packShieldPill').textContent = data.secrets_redacted > 0
      ? `${data.secrets_redacted} secret(s) redacted`
      : (redact === '1' ? 'Secret Shield Clean' : 'Redaction OFF');
    $('packMetrics').innerHTML = `
      <span class="pill">${data.files_included.length} / ${data.total_workspace_files} files</span>
      <span class="pill pill-accent">~${data.estimated_tokens.toLocaleString()} tok</span>
      <span class="pill pill-good">${data.compression_ratio}x smaller</span>
    `;
  }
  $('btnRunPack').addEventListener('click', runPack);
  $('btnCopyPack').addEventListener('click', async () => {
    if (!S.lastPack) await runPack();
    await navigator.clipboard.writeText(S.lastPack.content);
    toast('Context bundle copied to clipboard');
  });
  $('btnDownloadPack').addEventListener('click', async () => {
    if (!S.lastPack) await runPack();
    const ext = S.lastPack.format === 'md' ? 'md' : S.lastPack.format;
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([S.lastPack.content], { type: 'text/plain' }));
    a.download = `codelore-pack.${ext}`;
    a.click();
  });

  // -----------------------------------------------------------------------
  // MCP CONNECT, PLAYGROUND & GIT DIFF VIEW
  // -----------------------------------------------------------------------
  async function loadMcpSetup(write = false) {
    const client = $('mcpClient').value;
    const use_python = $('mcpUsePython').checked;
    const data = await api('/api/setup', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ client, use_python, write })
    });
    $('mcpConfigOut').textContent = client === 'codex' ? data.toml : data.json;
    if (write && data.written_path) toast('Wrote ' + data.written_path);
  }
  $('mcpClient').addEventListener('change', () => loadMcpSetup(false));
  $('mcpUsePython').addEventListener('change', () => loadMcpSetup(false));
  $('btnCopyMcp').addEventListener('click', async () => {
    await navigator.clipboard.writeText($('mcpConfigOut').textContent);
    toast('MCP config copied');
  });
  $('btnWriteMcp').addEventListener('click', () => loadMcpSetup(true));

  async function loadDiff() {
    const d = await api('/api/diff');
    const el = $('diffPanel');
    if (d.error) {
      el.innerHTML = `<div style="color:var(--text-muted)">${esc(d.error)}</div>`;
      return;
    }
    const changed = d.changed_files || [];
    const tests = d.recommended_tests || [];
    const pytestCmd = tests.length ? `pytest ${tests.join(' ')}` : '';
    el.innerHTML = `
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <span class="pill">${changed.length} changed files</span>
        <span class="pill pill-warn">${(d.all_direct_dependents || []).length} direct dependents</span>
        <span class="pill pill-good">${tests.length} impacted tests</span>
      </div>
      ${changed.length
        ? `<div class="chip-list">${changed.map(f => `<span class="chip" data-jump="${esc(f)}">${esc(f)}</span>`).join('')}</div>`
        : '<div style="color:var(--emerald);font-size:12px">Working tree clean — no uncommitted changes.</div>'}
      ${pytestCmd ? `<div style="display:flex;gap:8px;align-items:center"><pre class="code" style="flex:1;padding:7px 10px">${esc(pytestCmd)}</pre><button class="btn btn-sm" id="btnCopyPytest">Copy</button></div>` : ''}
    `;
    el.querySelectorAll('[data-jump]').forEach(c => c.addEventListener('click', () => {
      switchView('graph'); selectFile(c.dataset.jump);
    }));
    const cp = $('btnCopyPytest');
    if (cp) cp.addEventListener('click', async () => { await navigator.clipboard.writeText(pytestCmd); toast('Minimal pytest command copied'); });
  }
  $('btnRefreshDiff').addEventListener('click', loadDiff);

  $('btnCallMcp').addEventListener('click', async () => {
    const name = $('mcpToolSelect').value;
    let args = {};
    try { args = JSON.parse($('mcpToolArgs').value || '{}'); }
    catch (e) { toast('Invalid JSON arguments'); return; }
    $('mcpLatPill').textContent = 'running...';
    const res = await api('/api/mcp/call', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, arguments: args })
    });
    $('mcpLatPill').textContent = `${res.latency_ms} ms`;
    $('mcpCallOut').textContent = res.text;
  });

  // -----------------------------------------------------------------------
  // COMMAND PALETTE (Ctrl+K)
  // -----------------------------------------------------------------------
  function openPalette() {
    $('paletteModal').classList.add('open');
    $('paletteInput').value = '';
    renderPalette('');
    $('paletteInput').focus();
  }
  function closePalette() { $('paletteModal').classList.remove('open'); }
  function renderPalette(q) {
    const low = q.trim().toLowerCase();
    const actions = [
      { label: 'Layout: Layered Architecture', kind: 'action', run: () => { switchView('graph'); document.querySelector('[data-layout="layered"]').click(); } },
      { label: 'Layout: Constellation + Package Hulls', kind: 'action', run: () => { switchView('graph'); document.querySelector('[data-layout="constellation"]').click(); } },
      { label: 'Overlay: Hotspot Heatmap (Git Churn x Coupling)', kind: 'action', run: () => { switchView('graph'); document.querySelector('[data-overlay="hotspots"]').click(); } },
      { label: 'Overlay: Circular Dependencies', kind: 'action', run: () => { switchView('graph'); document.querySelector('[data-overlay="cycles"]').click(); } },
      { label: 'Open Architecture Health & Wiki', kind: 'view', run: () => switchView('health') },
      { label: 'Open Execution Flow Tracer', kind: 'view', run: () => switchView('trace') },
      { label: 'Open Smart Context Packer', kind: 'view', run: () => switchView('pack') },
      { label: 'Open MCP Connect & Git Diff', kind: 'view', run: () => switchView('mcp') }
    ];
    const files = S.nodes.map(n => ({ label: n.id, kind: n.language, run: () => { switchView('graph'); selectFile(n.id); } }));
    S.paletteItems = [...actions, ...files].filter(it => !low || it.label.toLowerCase().includes(low)).slice(0, 14);
    S.paletteIdx = 0;
    $('paletteList').innerHTML = S.paletteItems.map((it, i) => `
      <div class="palette-item ${i === 0 ? 'active' : ''}" data-pidx="${i}">
        <span style="font-family:${it.kind === 'action' || it.kind === 'view' ? 'inherit' : 'var(--font-mono)'}">${esc(it.label)}</span>
        <span class="pill">${esc(it.kind)}</span>
      </div>
    `).join('');
    $('paletteList').querySelectorAll('.palette-item').forEach(el => el.addEventListener('click', () => {
      S.paletteItems[Number(el.dataset.pidx)].run(); closePalette();
    }));
  }
  $('btnPalette').addEventListener('click', openPalette);
  $('paletteModal').addEventListener('click', e => { if (e.target === $('paletteModal')) closePalette(); });
  $('paletteInput').addEventListener('input', e => renderPalette(e.target.value));
  $('paletteInput').addEventListener('keydown', e => {
    if (e.key === 'Escape') closePalette();
    if (e.key === 'ArrowDown') { e.preventDefault(); S.paletteIdx = (S.paletteIdx + 1) % Math.max(1, S.paletteItems.length); }
    if (e.key === 'ArrowUp') { e.preventDefault(); S.paletteIdx = (S.paletteIdx - 1 + S.paletteItems.length) % Math.max(1, S.paletteItems.length); }
    if (e.key === 'Enter' && S.paletteItems[S.paletteIdx]) { S.paletteItems[S.paletteIdx].run(); closePalette(); return; }
    $('paletteList').querySelectorAll('.palette-item').forEach((el, i) => el.classList.toggle('active', i === S.paletteIdx));
  });
  window.addEventListener('keydown', e => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); openPalette(); }
    if (e.key === 'Escape') closePalette();
  });

  // -----------------------------------------------------------------------
  // BOOTSTRAP & RESCAN
  // -----------------------------------------------------------------------
  async function loadOverview() {
    const ov = await api('/api/overview');
    S.overview = ov;
    $('verPill').textContent = 'v' + ov.version;
    $('wsPill').textContent = ov.workspace_name;
    $('statFiles').textContent = `${ov.stats.files} files`;
    $('statEdges').textContent = `${ov.stats.edges} edges`;
    $('statSyms').textContent = `${ov.stats.symbols} symbols`;
    $('statScan').textContent = `${ov.stats.scan_ms} ms`;

    const hp = $('healthPill');
    hp.textContent = `Health ${ov.stats.health_grade} · ${ov.stats.health_score}`;
    hp.className = 'pill pill-btn ' + (ov.stats.health_score >= 88 ? 'pill-good' : ov.stats.health_score >= 70 ? 'pill-warn' : 'pill-bad');
    const issues = (ov.stats.cycles || 0) + (ov.stats.secrets || 0);
    const hb = $('healthBadge');
    hb.style.display = issues > 0 ? 'grid' : 'none';
    hb.textContent = String(issues);

    $('mcpToolCount').textContent = `${ov.mcp_tools.length} MCP tools`;
    $('mcpToolSelect').innerHTML = ov.mcp_tools.map(t => `<option value="${esc(t.name)}">${esc(t.name)}</option>`).join('');
    $('fileDatalist').innerHTML = ov.nodes.map(n => `<option value="${esc(n.id)}"></option>`).join('');

    // Populate Search quick-query chips from top PageRank production hubs
    const topHubs = ov.nodes
      .filter(n => !n.is_test)
      .slice()
      .sort((a, b) => (b.pagerank - a.pagerank) || (b.in_degree - a.in_degree))
      .slice(0, 6)
      .map(n => n.label.replace(/\.[^.]+$/, '').replace(/_/g, ' '));
    const sugEl = $('searchSuggestions');
    if (sugEl) {
      sugEl.innerHTML = '<span style="font-size:11px;color:var(--text-dim);align-self:center;margin-right:4px">Try:</span>' +
        topHubs.map(q => `<span class="chip" data-sq="${esc(q)}">${esc(q)}</span>`).join('');
      sugEl.querySelectorAll('[data-sq]').forEach(c => c.addEventListener('click', () => {
        $('searchInput').value = c.dataset.sq;
        runSearch();
      }));
    }

    S.nodes = ov.nodes.map(n => ({
      ...n,
      r: Math.max(9, Math.min(24, 9 + Math.sqrt(n.in_degree + 1) * 4.2 + (n.pagerank || 0) * 26)),
      x: NaN, y: NaN, vx: 0, vy: 0
    }));
    S.edges = ov.edges;
    S.nodeMap = new Map(S.nodes.map(n => [n.id, n]));

    resizeCanvas();
    computeTargetPositions();
    updateLegend();
    fitView();

    // Support bookmarkable query params: ?view=health&layout=layered&overlay=hotspots&select=path&src=...&dst=...&theme=light
    const qp = new URLSearchParams(window.location.search);
    if (qp.get('theme') === 'light') {
      document.documentElement.setAttribute('data-theme', 'light');
    }
    const reqSelect = qp.get('select');
    if (reqSelect && S.nodeMap.has(reqSelect)) {
      await selectFile(reqSelect);
    }
    const reqLayout = qp.get('layout');
    if (reqLayout && ['constellation', 'layered', 'radial'].includes(reqLayout)) {
      S.layout = reqLayout;
      document.querySelectorAll('[data-layout]').forEach(b => b.classList.toggle('active', b.dataset.layout === reqLayout));
      computeTargetPositions();
      S.nodes.forEach(n => { if (Number.isFinite(n.tx)) { n.x = n.tx; n.y = n.ty; } });
      S.simTicks = 0;
      fitView();
    } else if (reqSelect) {
      fitView();
    }
    const reqOverlay = qp.get('overlay');
    if (reqOverlay && ['language', 'hotspots', 'cycles', 'orphans'].includes(reqOverlay)) {
      S.overlay = reqOverlay;
      document.querySelectorAll('[data-overlay]').forEach(b => b.classList.toggle('active', b.dataset.overlay === reqOverlay));
      updateLegend();
      drawGraph();
    }
    const reqView = qp.get('view');
    if (reqView && ['graph', 'search', 'symbols', 'trace', 'health', 'pack', 'mcp'].includes(reqView)) {
      switchView(reqView);
      if (reqView === 'search' && qp.get('q')) {
        $('searchInput').value = qp.get('q');
        await runSearch();
      }
      if (reqView === 'trace' && qp.get('src')) {
        $('traceSrc').value = qp.get('src');
        $('traceDst').value = qp.get('dst') || '';
        await runTrace();
      }
    }
  }

  $('btnRescan').addEventListener('click', async () => {
    $('btnRescan').textContent = 'Scanning...';
    try {
      const r = await api('/api/rescan', { method: 'POST', headers: {'Content-Type':'application/json'}, body: '{}' });
      S.health = null;
      await loadOverview();
      toast(`Rescanned ${r.total} files in ${r.scan_ms} ms`);
    } finally {
      $('btnRescan').textContent = 'Rescan';
    }
  });

  loadOverview().catch(err => toast('Load error: ' + err.message));
})();
</script>
</body>
</html>
"""
