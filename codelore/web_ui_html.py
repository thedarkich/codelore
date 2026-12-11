"""Self-contained HTML/CSS/JS frontend for ``codelore ui`` (Observatory v2.2).

Zero external CDN dependencies -- 100% air-gap offline capable, pure vanilla
HTML5 Canvas + inline SVG + modern CSS + ES2020 served directly by Python's
stdlib HTTP server.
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
  --bg-glass: rgba(13, 17, 25, 0.86);
  --bg-card: #111622;
  --bg-hover: #182032;
  --border: rgba(255, 255, 255, 0.08);
  --border-strong: rgba(255, 255, 255, 0.16);
  --text: #edf2f8;
  --text-muted: #93a1b8;
  --text-dim: #64738b;
  --accent: #4f8cff;
  --accent-soft: rgba(79, 140, 255, 0.16);
  --accent-glow: rgba(79, 140, 255, 0.36);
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
  --bg-glass: rgba(255, 255, 255, 0.90);
  --bg-card: #ffffff;
  --bg-hover: #eef2f8;
  --border: rgba(15, 23, 42, 0.09);
  --border-strong: rgba(15, 23, 42, 0.18);
  --text: #0f172a;
  --text-muted: #475569;
  --text-dim: #64748b;
  --accent: #2563eb;
  --accent-soft: rgba(37, 99, 235, 0.12);
  --accent-glow: rgba(37, 99, 235, 0.24);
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
  font-family: var(--font-sans); font-size: 13px; line-height: 1.48;
  -webkit-font-smoothing: antialiased;
}
::-webkit-scrollbar { width: 7px; height: 7px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: rgba(148, 163, 184, 0.24); border-radius: 99px; }
::-webkit-scrollbar-thumb:hover { background: rgba(148, 163, 184, 0.40); }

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
  padding: 0 16px; background: var(--bg-elev);
  border-bottom: 1px solid var(--border); z-index: 40; gap: 12px;
}
.brand { display: flex; align-items: center; gap: 10px; min-width: 0; }
.brand-mark {
  width: 28px; height: 28px; border-radius: 8px;
  background: linear-gradient(135deg, #3b82f6 0%, #6366f1 100%);
  display: grid; place-items: center; flex-shrink: 0;
  box-shadow: 0 0 0 1px rgba(255,255,255,0.16) inset, 0 6px 16px rgba(79,140,255,0.28);
}
.brand-title { font-weight: 700; font-size: 14px; letter-spacing: -0.02em; }
.pill {
  display: inline-flex; align-items: center; gap: 5px;
  padding: 3px 9px; border-radius: 99px; font-size: 11px; font-weight: 600;
  border: 1px solid var(--border); background: var(--bg-card); color: var(--text-muted);
  font-variant-numeric: tabular-nums; white-space: nowrap;
}
.pill-accent { color: var(--accent); border-color: rgba(79,140,255,0.32); background: var(--accent-soft); }
.pill-good { color: var(--emerald); border-color: rgba(52,211,153,0.32); background: var(--emerald-soft); }
.pill-warn { color: var(--amber); border-color: rgba(251,191,36,0.32); background: var(--amber-soft); }
.pill-bad { color: var(--rose); border-color: rgba(251,113,133,0.35); background: var(--rose-soft); }
.pill-violet { color: var(--violet); border-color: rgba(167,139,250,0.36); background: var(--violet-soft); }
.pill-btn { cursor: pointer; transition: all 0.15s; }
.pill-btn:hover { border-color: var(--border-strong); background: var(--bg-hover); }

.telemetry { display: flex; align-items: center; gap: 8px; overflow: hidden; }
.top-actions { display: flex; align-items: center; gap: 7px; flex-shrink: 0; }

.btn {
  display: inline-flex; align-items: center; gap: 6px;
  padding: 6px 11px; border-radius: 8px;
  border: 1px solid var(--border); background: var(--bg-card); color: var(--text);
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
  background: var(--bg-elev); border-right: 1px solid var(--border);
  display: flex; flex-direction: column; align-items: center;
  padding: 8px 6px; gap: 3px; z-index: 30;
}
.rail-btn {
  width: 56px; height: 48px; border-radius: 10px;
  border: 1px solid transparent; background: transparent; color: var(--text-muted);
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 3px;
  cursor: pointer; font-size: 10px; font-weight: 600;
  transition: all 0.15s ease; position: relative;
}
.rail-btn svg { width: 17px; height: 17px; stroke-width: 1.8; }
.rail-btn:hover { color: var(--text); background: var(--bg-hover); }
.rail-btn.active { color: var(--accent); background: var(--accent-soft); border-color: rgba(79,140,255,0.28); }
.rail-badge {
  position: absolute; top: 4px; right: 5px; min-width: 15px; height: 15px; padding: 0 4px;
  border-radius: 99px; font-size: 9px; font-weight: 700; display: grid; place-items: center;
  background: var(--rose); color: #fff;
}

/* Stage */
.stage { position: relative; overflow: hidden; background: var(--bg); }
.view { display: none; position: absolute; inset: 0; overflow: auto; }
.view.active { display: block; }
#view-graph.active { overflow: hidden; }

/* Graph Stage with Collapsible File Tree Sidebar */
.graph-shell { display: flex; width: 100%; height: 100%; position: relative; }
.file-sidebar {
  width: 256px; flex-shrink: 0; background: var(--bg-elev);
  border-right: 1px solid var(--border);
  display: flex; flex-direction: column; z-index: 24;
  transition: width 0.2s ease, opacity 0.18s ease;
  overflow: hidden;
}
.file-sidebar.collapsed { width: 0; border-right: none; opacity: 0; pointer-events: none; }
.fs-head { padding: 11px 12px 9px; border-bottom: 1px solid var(--border); display: flex; flex-direction: column; gap: 8px; }
.fs-quick { display: grid; grid-template-columns: 1fr 1fr; gap: 5px; }
.fs-qbtn {
  padding: 6px 8px; border-radius: 7px; border: 1px solid var(--border);
  background: var(--bg-card); color: var(--text-muted); font-size: 10.5px; font-weight: 600;
  cursor: pointer; text-align: left; transition: all 0.14s;
}
.fs-qbtn:hover { border-color: var(--accent); color: var(--text); background: var(--accent-soft); }
.fs-list { flex: 1; overflow-y: auto; padding: 8px 8px 14px; }
.fs-dir {
  font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em;
  color: var(--text-dim); padding: 8px 6px 4px; display: flex; justify-content: space-between;
}
.fs-item {
  display: flex; align-items: center; justify-content: space-between; gap: 6px;
  padding: 5px 8px; border-radius: 6px; cursor: pointer;
  font-family: var(--font-mono); font-size: 11.5px; color: var(--text-muted);
  transition: background 0.12s, color 0.12s;
}
.fs-item:hover { background: var(--bg-hover); color: var(--text); }
.fs-item.active { background: var(--accent-soft); color: var(--accent); font-weight: 600; }
.fs-item-left { display: flex; align-items: center; gap: 6px; min-width: 0; }
.fs-item-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

.graph-wrap {
  position: relative; flex: 1; height: 100%; overflow: hidden;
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
  position: absolute; z-index: 20; background: var(--bg-glass);
  backdrop-filter: blur(14px); -webkit-backdrop-filter: blur(14px);
  border: 1px solid var(--border); border-radius: 11px; box-shadow: var(--shadow);
}
.hud-top-left {
  top: 12px; left: 12px; display: flex; align-items: center; gap: 7px; padding: 5px 7px;
  flex-wrap: wrap; max-width: calc(100% - 24px);
}
.seg {
  display: inline-flex; padding: 2px; border-radius: 8px;
  background: rgba(0, 0, 0, 0.24); border: 1px solid var(--border);
}
[data-theme="light"] .seg { background: rgba(15, 23, 42, 0.05); }
.seg-btn {
  padding: 4px 9px; border-radius: 6px; border: none; background: transparent;
  color: var(--text-muted); font-family: inherit; font-size: 11px; font-weight: 600;
  cursor: pointer; transition: all 0.14s; white-space: nowrap;
}
.seg-btn:hover { color: var(--text); }
.seg-btn.active { background: var(--accent); color: #fff; box-shadow: 0 2px 8px var(--accent-glow); }
.hud-sep { width: 1px; height: 18px; background: var(--border); }

.trace-banner {
  position: absolute; top: 64px; left: 12px; z-index: 21;
  display: none; align-items: center; gap: 10px; padding: 7px 12px;
  border-radius: 10px; background: rgba(79,140,255,0.16);
  border: 1px solid rgba(79,140,255,0.45); color: var(--text);
  backdrop-filter: blur(12px); font-size: 12px;
}
.trace-banner.show { display: flex; }

.hud-bottom-left { bottom: 12px; left: 12px; padding: 8px; display: flex; flex-direction: column; gap: 6px; }
#minimap { width: 168px; height: 104px; border-radius: 7px; background: rgba(0,0,0,0.32); border: 1px solid var(--border); display: block; }
[data-theme="light"] #minimap { background: rgba(15,23,42,0.04); }
.legend-row { display: flex; flex-wrap: wrap; gap: 7px; max-width: 170px; font-size: 10px; color: var(--text-muted); }
.legend-item { display: inline-flex; align-items: center; gap: 4px; }
.dot { width: 7px; height: 7px; border-radius: 99px; display: inline-block; flex-shrink: 0; }

.hud-bottom-right { bottom: 12px; right: 12px; display: flex; align-items: center; gap: 5px; padding: 5px 7px; }
.hud-bottom-right.shifted { right: 428px; transition: right 0.2s ease; }

/* Tooltip */
.tooltip {
  position: absolute; z-index: 35; pointer-events: none; display: none;
  min-width: 230px; max-width: 320px; padding: 10px 12px; border-radius: 10px;
  background: var(--bg-glass); backdrop-filter: blur(16px);
  border: 1px solid var(--border-strong); box-shadow: var(--shadow);
}
.tooltip.show { display: block; }
.tt-path { font-family: var(--font-mono); font-size: 12px; font-weight: 700; word-break: break-all; }
.tt-doc { font-size: 11px; color: var(--text-muted); margin-top: 4px; }
.tt-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; margin-top: 8px; padding-top: 8px; border-top: 1px solid var(--border); }
.tt-stat { font-size: 10px; color: var(--text-dim); }
.tt-stat b { display: block; font-size: 12px; color: var(--text); font-variant-numeric: tabular-nums; }

/* Right Inspector Drawer */
.drawer {
  position: absolute; top: 12px; right: 12px; bottom: 12px; width: 404px;
  z-index: 25; display: flex; flex-direction: column;
  transform: translateX(430px); opacity: 0; pointer-events: none;
  transition: transform 0.22s cubic-bezier(.22,1,.36,1), opacity 0.18s ease;
}
.drawer.open { transform: translateX(0); opacity: 1; pointer-events: auto; }
.drawer-head { padding: 13px 15px; border-bottom: 1px solid var(--border); display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; }
.drawer-title { font-family: var(--font-mono); font-size: 13px; font-weight: 700; word-break: break-all; }
.drawer-sub { font-size: 11px; color: var(--text-muted); margin-top: 3px; }
.drawer-actions { display: flex; flex-wrap: wrap; gap: 6px; padding: 9px 15px; border-bottom: 1px solid var(--border); background: rgba(0,0,0,0.12); }
.drawer-body { flex: 1; overflow-y: auto; padding: 14px 15px; display: flex; flex-direction: column; gap: 14px; }

/* Sub-View Page Shell */
.page { max-width: 1280px; margin: 0 auto; padding: 22px 26px 44px; display: flex; flex-direction: column; gap: 18px; }
.page-head { display: flex; align-items: flex-end; justify-content: space-between; gap: 16px; flex-wrap: wrap; }
.page-title { font-size: 20px; font-weight: 700; letter-spacing: -0.025em; margin: 0; }
.page-sub { color: var(--text-muted); font-size: 12.5px; margin-top: 3px; }

.card { background: var(--bg-card); border: 1px solid var(--border); border-radius: 12px; padding: 16px; }
.card-title {
  font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.08em;
  color: var(--text-dim); margin: 0 0 11px; display: flex; align-items: center; justify-content: space-between; gap: 8px;
}
.grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
.grid-3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
.grid-4 { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
@media (max-width: 960px) { .grid-2, .grid-3, .grid-4 { grid-template-columns: 1fr; } }

.input, .select {
  background: var(--bg); border: 1px solid var(--border-strong);
  border-radius: 8px; color: var(--text); padding: 8px 12px;
  font-family: inherit; font-size: 13px; outline: none;
}
.input:focus, .select:focus { border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-soft); }
.input-mono { font-family: var(--font-mono); font-size: 12.5px; }

/* Code Blocks */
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

/* Chips & Tables */
.chip-list { display: flex; flex-wrap: wrap; gap: 6px; }
.chip {
  display: inline-flex; align-items: center; gap: 5px; padding: 3px 8px; border-radius: 6px;
  background: var(--bg); border: 1px solid var(--border);
  font-family: var(--font-mono); font-size: 11px; color: var(--text-muted);
  cursor: pointer; transition: all 0.12s;
}
.chip:hover { border-color: var(--accent); color: var(--text); }
.chip-hop1 { border-color: rgba(251,191,36,0.4); color: var(--amber); background: var(--amber-soft); }
.chip-hop2 { border-color: rgba(167,139,250,0.4); color: var(--violet); background: var(--violet-soft); }
.chip-test { border-color: rgba(52,211,153,0.4); color: var(--emerald); background: var(--emerald-soft); }
.chip-cycle { border-color: rgba(251,113,133,0.45); color: var(--rose); background: var(--rose-soft); }

.table { width: 100%; border-collapse: collapse; font-size: 12px; }
.table th {
  text-align: left; padding: 8px 10px; font-size: 10.5px; font-weight: 700;
  text-transform: uppercase; letter-spacing: 0.06em; color: var(--text-dim);
  border-bottom: 1px solid var(--border);
}
.table td { padding: 9px 10px; border-bottom: 1px solid var(--border); vertical-align: middle; font-variant-numeric: tabular-nums; }
.table tr.click-row { cursor: pointer; transition: background 0.12s; }
.table tr.click-row:hover { background: var(--bg-hover); }

/* DeepWiki Layout */
.wiki-shell { display: grid; grid-template-columns: 248px 1fr; height: 100%; }
.wiki-nav {
  background: var(--bg-elev); border-right: 1px solid var(--border);
  padding: 16px 12px; overflow-y: auto; display: flex; flex-direction: column; gap: 4px;
}
.wiki-nav-lbl { font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.08em; color: var(--text-dim); padding: 10px 8px 4px; }
.wiki-nav-item {
  display: flex; align-items: center; justify-content: space-between;
  padding: 7px 10px; border-radius: 8px; cursor: pointer;
  font-size: 12.5px; font-weight: 500; color: var(--text-muted); transition: all 0.13s;
}
.wiki-nav-item:hover { background: var(--bg-hover); color: var(--text); }
.wiki-nav-item.active { background: var(--accent-soft); color: var(--accent); font-weight: 600; }
.wiki-main { overflow-y: auto; padding: 24px 30px 48px; }
.wiki-inner { max-width: 980px; margin: 0 auto; display: flex; flex-direction: column; gap: 18px; }
.step-card {
  display: grid; grid-template-columns: 36px 1fr auto; gap: 12px; align-items: center;
  padding: 12px 14px; border-radius: 10px; background: var(--bg); border: 1px solid var(--border);
  cursor: pointer; transition: border-color 0.14s, transform 0.12s;
}
.step-card:hover { border-color: var(--accent); transform: translateX(2px); }
.step-num {
  width: 32px; height: 32px; border-radius: 9px; display: grid; place-items: center;
  background: var(--accent-soft); color: var(--accent); font-weight: 800; font-size: 13px;
}

/* Health Gauge & Risk Bars */
.health-hero { display: grid; grid-template-columns: 210px 1fr; gap: 20px; align-items: center; }
@media (max-width: 780px) { .health-hero { grid-template-columns: 1fr; } }
.gauge-box { display: flex; flex-direction: column; align-items: center; justify-content: center; position: relative; }
.gauge-center { position: absolute; display: flex; flex-direction: column; align-items: center; }
.gauge-score { font-size: 36px; font-weight: 800; letter-spacing: -0.04em; font-variant-numeric: tabular-nums; }
.gauge-grade { font-size: 12px; font-weight: 700; color: var(--text-muted); margin-top: -2px; }
.bar-track { width: 116px; height: 7px; border-radius: 99px; background: rgba(148,163,184,0.16); overflow: hidden; display: inline-block; vertical-align: middle; }
.bar-fill { display: block; height: 100%; border-radius: 99px; }

/* Pack Studio Layout */
.pack-grid { display: grid; grid-template-columns: 270px 1fr; gap: 16px; align-items: start; }
@media (max-width: 960px) { .pack-grid { grid-template-columns: 1fr; } }
.pack-picker { max-height: 54vh; overflow-y: auto; display: flex; flex-direction: column; gap: 3px; }
.pack-file-row {
  display: flex; align-items: center; gap: 7px; padding: 4px 7px; border-radius: 6px;
  font-family: var(--font-mono); font-size: 11px; color: var(--text-muted); cursor: pointer;
}
.pack-file-row:hover { background: var(--bg-hover); color: var(--text); }

/* Trace Flow Pipeline */
.flow-chain { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; padding: 10px 0; }
.flow-node {
  padding: 8px 12px; border-radius: 9px; border: 1px solid var(--border-strong);
  background: var(--bg); font-family: var(--font-mono); font-size: 12px; font-weight: 600;
  cursor: pointer; transition: all 0.15s;
}
.flow-node:hover { border-color: var(--accent); transform: translateY(-1px); }
.flow-node.src { border-color: var(--emerald); background: var(--emerald-soft); color: var(--emerald); }
.flow-node.dst { border-color: var(--amber); background: var(--amber-soft); color: var(--amber); }
.flow-arrow { display: inline-flex; flex-direction: column; align-items: center; color: var(--text-dim); font-size: 10px; font-family: var(--font-mono); }

/* Modals (Palette + Quick Guide) */
.modal-bg {
  position: fixed; inset: 0; background: rgba(4, 7, 13, 0.72);
  backdrop-filter: blur(6px); z-index: 100;
  display: none; align-items: flex-start; justify-content: center; padding-top: 11vh;
}
.modal-bg.open { display: flex; }
.palette {
  width: min(640px, 92vw); background: var(--bg-elev);
  border: 1px solid var(--border-strong); border-radius: 14px;
  box-shadow: var(--shadow); overflow: hidden;
}
.palette-input {
  width: 100%; padding: 14px 16px; border: none; border-bottom: 1px solid var(--border);
  background: transparent; color: var(--text); font-size: 14px; outline: none; font-family: inherit;
}
.palette-list { max-height: 360px; overflow-y: auto; padding: 6px; }
.palette-item { display: flex; align-items: center; justify-content: space-between; padding: 9px 12px; border-radius: 8px; cursor: pointer; }
.palette-item:hover, .palette-item.active { background: var(--accent-soft); }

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
      <span class="pill pill-accent" id="verPill">v2.2</span>
      <span class="pill" id="wsPill">loading...</span>
    </div>

    <div class="telemetry">
      <button class="pill pill-good pill-btn" id="healthPill" title="Open Architecture Health & Behavioral Audit">Health --</button>
      <span class="pill" id="statFiles">0 files</span>
      <span class="pill" id="statEdges">0 edges</span>
      <span class="pill" id="statSyms">0 symbols</span>
      <span class="pill" id="statScan">0 ms</span>
    </div>

    <div class="top-actions">
      <button class="btn btn-sm" id="btnPalette" title="Jump anywhere or switch views">
        <span>Jump / Ask</span><span class="kbd">Ctrl+K</span>
      </button>
      <button class="btn btn-sm" id="btnGuide" title="Shortcuts & Quick Tour">? Guide</button>
      <button class="btn btn-sm" id="btnTheme" title="Toggle Dark/Light Theme">Theme</button>
      <button class="btn btn-sm btn-primary" id="btnRescan">Rescan</button>
    </div>
  </header>

  <!-- LEFT STUDIO RAIL (8 Focused Views) -->
  <nav class="rail" aria-label="Observatory Views">
    <button class="rail-btn active" data-view="graph" title="Interactive Architecture Graph & Treemap">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><circle cx="5" cy="6" r="2.5"/><circle cx="19" cy="6" r="2.5"/><circle cx="12" cy="18" r="2.5"/><path d="M7.2 7.4L10.6 15.8M16.8 7.4L13.4 15.8M7.5 6h9"/></svg>
      <span>Graph</span>
    </button>
    <button class="rail-btn" data-view="wiki" title="Living DeepWiki, Start Here Guide & Architecture Map">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v18H6.5A2.5 2.5 0 0 1 4 18.5v-13z"/><path d="M8 7h8M8 11h8M8 15h5"/></svg>
      <span>Wiki</span>
    </button>
    <button class="rail-btn" data-view="search" title="Ask Codebase & Hybrid BM25F Search">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.6-3.6"/></svg>
      <span>Ask</span>
    </button>
    <button class="rail-btn" data-view="symbols" title="Cross-File Symbol & Caller Explorer">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M8 5L3 12l5 7M16 5l5 7-5 7M14 4l-4 16"/></svg>
      <span>Symbols</span>
    </button>
    <button class="rail-btn" data-view="trace" title="Execution Flow & Call-Path Tracer">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><circle cx="5" cy="12" r="2.5"/><circle cx="19" cy="6" r="2.5"/><circle cx="19" cy="18" r="2.5"/><path d="M7.5 11.2L16.5 6.8M7.5 12.8L16.5 17.2"/></svg>
      <span>Trace</span>
    </button>
    <button class="rail-btn" data-view="health" title="Architecture Health, Hotspots, Temporal Coupling & Silos">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M12 3l8 4v5c0 5-3.4 8.7-8 10-4.6-1.3-8-5-8-10V7l8-4z"/><path d="M8.5 12.5l2.3 2.3 4.8-5"/></svg>
      <span>Health</span>
      <span class="rail-badge" id="healthBadge" style="display:none">0</span>
    </button>
    <button class="rail-btn" data-view="pack" title="Interactive AI Context Packer + Secret Shield">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M4 7l8-4 8 4-8 4-8-4z"/><path d="M4 12l8 4 8-4"/><path d="M4 17l8 4 8-4"/></svg>
      <span>Pack</span>
    </button>
    <button class="rail-btn" data-view="mcp" title="1-Click MCP Setup, 14-Tool Playground & Git Diff">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><rect x="3" y="4" width="18" height="16" rx="2.5"/><path d="M7 9l3 3-3 3M13 15h4"/></svg>
      <span>MCP</span>
    </button>
  </nav>

  <!-- MAIN STAGE -->
  <main class="stage">
    <!-- 1. GRAPH + COLLAPSIBLE FILE EXPLORER VIEW -->
    <section id="view-graph" class="view active">
      <div class="graph-shell">
        <!-- Collapsible Left File Explorer & Guided Actions -->
        <aside class="file-sidebar" id="fileSidebar">
          <div class="fs-head">
            <div style="display:flex;align-items:center;justify-content:space-between">
              <span style="font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:0.07em;color:var(--text-dim)">Explorer</span>
              <span class="kbd" title="Toggle sidebar">B</span>
            </div>
            <input class="input" id="graphFilter" style="padding:6px 9px;font-size:12px" placeholder="Filter files or folders..." />
            <div class="fs-quick">
              <button class="fs-qbtn" id="qLayers">Layers View</button>
              <button class="fs-qbtn" id="qTreemap">Hotspot Map</button>
              <button class="fs-qbtn" id="qWiki">Read Wiki</button>
              <button class="fs-qbtn" id="qPack">Pack for AI</button>
            </div>
          </div>
          <div class="fs-list" id="fileTreeList"></div>
        </aside>

        <div class="graph-wrap">
          <canvas id="graphCanvas"></canvas>

          <!-- Top-Left Layout + Overlay HUD -->
          <div class="hud hud-top-left">
            <button class="btn btn-sm" id="btnToggleSidebar" title="Toggle File Explorer (B)">Files</button>
            <div class="hud-sep"></div>
            <div class="seg" role="group" aria-label="Graph Layout">
              <button class="seg-btn active" data-layout="constellation" title="Clustered force graph (1)">Constellation</button>
              <button class="seg-btn" data-layout="layered" title="Topological architectural tiers (2)">Layered</button>
              <button class="seg-btn" data-layout="radial" title="Concentric blast-radius rings (3)">Radial</button>
              <button class="seg-btn" data-layout="treemap" title="CodeScene nested folder heatmap (4)">Treemap</button>
            </div>
            <div class="hud-sep"></div>
            <div class="seg" role="group" aria-label="Semantic Overlay">
              <button class="seg-btn active" data-overlay="language">Language</button>
              <button class="seg-btn" data-overlay="hotspots">Hotspots</button>
              <button class="seg-btn" data-overlay="cycles">Cycles</button>
              <button class="seg-btn" data-overlay="coupling" title="Hidden Git Temporal Coupling">Coupling</button>
              <button class="seg-btn" data-overlay="orphans">Orphans</button>
            </div>
            <div class="hud-sep"></div>
            <label style="display:inline-flex;align-items:center;gap:5px;font-size:11px;color:var(--text-muted);cursor:pointer;user-select:none">
              <input type="checkbox" id="toggleTests" checked /> Tests
            </label>
          </div>

          <div class="trace-banner" id="traceBanner">
            <span id="traceBannerText">Isolated flow active</span>
            <button class="btn btn-sm" id="btnClearTrace">Clear Isolation</button>
          </div>

          <div class="tooltip" id="nodeTooltip">
            <div class="tt-path" id="ttPath"></div>
            <div class="tt-doc" id="ttDoc"></div>
            <div class="tt-grid">
              <div class="tt-stat">Tier<b id="ttLayer">L0</b></div>
              <div class="tt-stat">Dependents<b id="ttDeg">0 / 0</b></div>
              <div class="tt-stat">Hotspot<b id="ttHot">0</b></div>
            </div>
          </div>

          <div class="hud hud-bottom-left" id="minimapHud">
            <canvas id="minimap" width="168" height="104"></canvas>
            <div class="legend-row" id="graphLegend"></div>
          </div>

          <div class="hud hud-bottom-right" id="graphControls">
            <button class="btn btn-sm btn-ghost" id="btnZoomOut" title="Zoom out">-</button>
            <span style="font-family:var(--font-mono);font-size:11px;color:var(--text-muted);min-width:38px;text-align:center" id="zoomLabel">100%</span>
            <button class="btn btn-sm btn-ghost" id="btnZoomIn" title="Zoom in">+</button>
            <button class="btn btn-sm" id="btnFit">Fit</button>
            <div class="hud-sep"></div>
            <button class="btn btn-sm" id="btnExportPng" title="Download high-res PNG snapshot">PNG</button>
            <button class="btn btn-sm" id="btnCopyMermaid" title="Copy Mermaid diagram">Mermaid</button>
          </div>

          <!-- Right Floating Inspector Drawer -->
          <aside class="hud drawer" id="inspectorDrawer">
            <div class="drawer-head">
              <div style="min-width:0">
                <div class="drawer-title" id="inspPath">Select a module</div>
                <div class="drawer-sub" id="inspMeta">Click any node to inspect AST &amp; blast radius</div>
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
      </div>
    </section>

    <!-- 2. LIVING DEEPWIKI VIEW (Beats Devin DeepWiki offline!) -->
    <section id="view-wiki" class="view">
      <div class="wiki-shell">
        <aside class="wiki-nav" id="wikiNav"></aside>
        <div class="wiki-main">
          <div class="wiki-inner">
            <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap">
              <div>
                <h1 class="page-title" id="wikiTitle">Living Codebase Wiki</h1>
                <div class="page-sub">Zero-LLM, always-up-to-date architecture guide generated directly from your AST &amp; PageRank graph</div>
              </div>
              <div style="display:flex;gap:8px">
                <button class="btn" id="btnWikiCopyMermaid">Copy Mermaid</button>
                <button class="btn btn-primary" id="btnWikiDownload">Export Wiki .md</button>
              </div>
            </div>

            <!-- Inline Ask this Codebase bar -->
            <div class="card" style="display:flex;gap:10px;align-items:center;padding:11px 14px">
              <span class="pill pill-accent">Ask Repo</span>
              <input class="input" id="wikiAskInput" style="flex:1;border:none;background:transparent;padding:4px 6px" placeholder="Ask anything about this codebase (e.g. 'how does ranking or patching work?')..." />
              <button class="btn btn-sm btn-primary" id="btnWikiAsk">Ask</button>
            </div>

            <div id="wikiContent"></div>
          </div>
        </div>
      </div>
    </section>

    <!-- 3. ASK CODEBASE & HYBRID SEARCH VIEW -->
    <section id="view-search" class="view">
      <div class="page">
        <div class="page-head">
          <div>
            <h1 class="page-title">Ask Codebase &amp; Hybrid Search</h1>
            <div class="page-sub">Instant grounded answers combining 5-field BM25F, SymbolIndex definitions, Polyglot PageRank &amp; cAST chunks</div>
          </div>
          <span class="pill pill-accent" id="searchMeta">Ready</span>
        </div>
        <div style="display:flex;gap:10px">
          <input class="input" id="searchInput" style="flex:1" placeholder="Ask a question or search a symbol (e.g. 'how does fuzzy patch alignment work?')..." />
          <button class="btn btn-primary" id="btnRunSearch">Ask / Search</button>
        </div>
        <div class="chip-list" id="searchSuggestions"></div>
        <div id="askSummaryBox"></div>
        <div id="searchResults" style="display:flex;flex-direction:column;gap:14px"></div>
      </div>
    </section>

    <!-- 4. SYMBOLS VIEW -->
    <section id="view-symbols" class="view">
      <div class="page">
        <div class="page-head">
          <div>
            <h1 class="page-title">Cross-File Symbol Explorer</h1>
            <div class="page-sub">Ranked by caller centrality across all languages — click any row to inspect blast radius or trace flow</div>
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
            <thead><tr><th>Symbol</th><th>Kind</th><th>File : Line</th><th>Callers</th><th>Action</th></tr></thead>
            <tbody id="symTbody"></tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- 5. EXECUTION FLOW TRACER VIEW -->
    <section id="view-trace" class="view">
      <div class="page">
        <div class="page-head">
          <div>
            <h1 class="page-title">Execution Flow &amp; Call-Path Tracer</h1>
            <div class="page-sub">Trace shortest call/import chains between any two files or symbols — or visualize a full downstream tree</div>
          </div>
          <div style="display:flex;gap:8px">
            <button class="btn" id="btnTraceIsolate" disabled>Isolate on Graph</button>
            <button class="btn" id="btnTraceMermaid" disabled>Copy Mermaid</button>
          </div>
        </div>
        <div class="card">
          <div style="display:grid;grid-template-columns:1fr 1fr 110px auto;gap:10px;align-items:end">
            <div>
              <div style="font-size:11px;color:var(--text-muted);margin-bottom:4px">Source (file or symbol)</div>
              <input class="input input-mono" id="traceSrc" list="fileDatalist" style="width:100%" placeholder="e.g. codelore/__main__.py" />
            </div>
            <div>
              <div style="font-size:11px;color:var(--text-muted);margin-bottom:4px">Target (optional — blank for downstream tree)</div>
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

    <!-- 6. ARCHITECTURE HEALTH + CODESCENE BEHAVIORAL ANALYSIS VIEW -->
    <section id="view-health" class="view">
      <div class="page">
        <div class="page-head">
          <div>
            <h1 class="page-title">Architecture Health &amp; Behavioral Risk</h1>
            <div class="page-sub">Tarjan cycles, Churn &times; Coupling hotspots, CodeScene hidden temporal coupling, bus-factor silos &amp; secret guard</div>
          </div>
          <div style="display:flex;gap:8px">
            <button class="btn" id="btnHealthTreemap">Open Hotspot Treemap</button>
            <button class="btn" id="btnDownloadWiki">Export Wiki .md</button>
            <button class="btn btn-primary" id="btnRefreshHealth">Re-Audit</button>
          </div>
        </div>

        <div class="card health-hero">
          <div class="gauge-box">
            <svg width="164" height="164" viewBox="0 0 164 164">
              <circle cx="82" cy="82" r="68" fill="none" stroke="rgba(148,163,184,0.14)" stroke-width="12"/>
              <circle id="gaugeArc" cx="82" cy="82" r="68" fill="none" stroke="#34d399" stroke-width="12"
                stroke-linecap="round" stroke-dasharray="427.26" stroke-dashoffset="427.26" transform="rotate(-90 82 82)"/>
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

        <div class="card">
          <div class="card-title">
            <span>Churn &times; Coupling Hotspot Matrix</span>
            <span style="font-weight:500;text-transform:none;letter-spacing:0;color:var(--text-muted)">Click any module to open its blast radius</span>
          </div>
          <table class="table">
            <thead><tr><th>Module</th><th>Risk Score</th><th>Git Commits</th><th>Fan-In</th><th>Fan-Out</th><th>Symbols</th></tr></thead>
            <tbody id="hotspotTbody"></tbody>
          </table>
        </div>

        <!-- CodeScene Behavioral Row: Temporal Coupling + Bus-Factor Knowledge Silos -->
        <div class="grid-2">
          <div class="card">
            <div class="card-title">
              <span>Hidden Temporal Coupling (Git Co-Change)</span>
              <span class="pill pill-violet" id="couplingPill">0 pairs</span>
            </div>
            <div id="couplingList"></div>
          </div>
          <div class="card">
            <div class="card-title">
              <span>Bus-Factor Knowledge Silos</span>
              <span class="pill" id="silosPill">0 silos</span>
            </div>
            <div id="silosList"></div>
          </div>
        </div>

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
      </div>
    </section>

    <!-- 7. INTERACTIVE SMART CONTEXT PACKER VIEW (Beats Repomix!) -->
    <section id="view-pack" class="view">
      <div class="page">
        <div class="page-head">
          <div>
            <h1 class="page-title">Smart Context Packer</h1>
            <div class="page-sub">Query-ranked or hand-picked context bundles with live token meter &amp; automatic credential redaction</div>
          </div>
          <div style="display:flex;gap:8px;align-items:center">
            <span class="pill pill-good" id="packShieldPill">Secret Shield ON</span>
            <button class="btn" id="btnCopyPack">Copy for AI</button>
            <button class="btn btn-primary" id="btnDownloadPack">Download</button>
          </div>
        </div>

        <div class="card">
          <div style="display:flex;align-items:center;gap:7px;flex-wrap:wrap;margin-bottom:12px">
            <span style="font-size:11px;font-weight:700;color:var(--text-dim);text-transform:uppercase;letter-spacing:0.06em">Recipes:</span>
            <button class="btn btn-sm" data-recipe="auto">Auto PageRank Core</button>
            <button class="btn btn-sm" data-recipe="entrypoints">Entrypoints &amp; CLI</button>
            <button class="btn btn-sm" data-recipe="hotspots">Top 5 Risky Hotspots</button>
            <button class="btn btn-sm" data-recipe="clear">Clear Manual Picks</button>
          </div>
          <div style="display:grid;grid-template-columns:1fr 130px 100px 140px auto;gap:10px;align-items:end">
            <div>
              <div style="font-size:11px;color:var(--text-muted);margin-bottom:4px">Focus Query (optional — or check exact files below)</div>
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
                <option value="xml">XML (Claude)</option>
                <option value="md">Markdown</option>
                <option value="json">JSON</option>
              </select>
            </div>
            <button class="btn btn-primary" id="btnRunPack">Generate</button>
          </div>
          <div style="margin-top:11px;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px">
            <label style="display:inline-flex;align-items:center;gap:6px;font-size:12px;color:var(--text-muted);cursor:pointer">
              <input type="checkbox" id="packRedact" checked /> Auto-redact API keys, tokens &amp; private keys
            </label>
            <div style="display:flex;gap:8px;align-items:center" id="packMetrics"></div>
          </div>
        </div>

        <div class="pack-grid">
          <div class="card" style="padding:12px">
            <div class="card-title">
              <span>Pick Files (Optional)</span>
              <span class="pill" id="packPickCount">auto</span>
            </div>
            <div class="pack-picker" id="packFilePicker"></div>
          </div>
          <pre class="code" id="packOutput" style="max-height:58vh">Generating AST-ranked context bundle...</pre>
        </div>
      </div>
    </section>

    <!-- 8. MCP CONNECT, 14-TOOL PLAYGROUND & GIT DIFF VIEW -->
    <section id="view-mcp" class="view">
      <div class="page">
        <div class="page-head">
          <div>
            <h1 class="page-title">MCP Connect Studio &amp; Git PR Impact</h1>
            <div class="page-sub">Plug codelore's 14 zero-dep MCP tools into Claude Code, Cursor, Codex, Windsurf, or Antigravity</div>
          </div>
          <span class="pill pill-accent" id="mcpToolCount">14 MCP tools</span>
        </div>

        <div class="grid-2">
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
                <input type="checkbox" id="mcpUsePython" /> Absolute python
              </label>
              <button class="btn" id="btnCopyMcp">Copy</button>
              <button class="btn btn-primary" id="btnWriteMcp">Write to Workspace</button>
            </div>
            <pre class="code" id="mcpConfigOut" style="max-height:220px"></pre>
          </div>

          <div class="card">
            <div class="card-title">
              <span>Live Git Diff &amp; PR Blast Radius</span>
              <button class="btn btn-sm" id="btnRefreshDiff">Refresh</button>
            </div>
            <div id="diffPanel" style="display:flex;flex-direction:column;gap:10px"></div>
          </div>
        </div>

        <div class="card">
          <div class="card-title"><span>Live 14-Tool MCP Playground (Auto-Preset Args)</span><span class="pill" id="mcpLatPill">idle</span></div>
          <div style="display:grid;grid-template-columns:230px 1fr auto;gap:10px;margin-bottom:10px">
            <select class="select input-mono" id="mcpToolSelect"></select>
            <input class="input input-mono" id="mcpToolArgs" value="{}" />
            <button class="btn btn-primary" id="btnCallMcp">Invoke Tool</button>
          </div>
          <div id="mcpToolDesc" style="font-size:11.5px;color:var(--text-muted);margin-bottom:10px"></div>
          <pre class="code" id="mcpCallOut" style="max-height:320px">Pick any tool above — example arguments auto-fill for your repository.</pre>
        </div>
      </div>
    </section>
  </main>
</div>

<!-- COMMAND PALETTE -->
<div class="modal-bg" id="paletteModal">
  <div class="palette">
    <input class="palette-input" id="paletteInput" placeholder="Jump to any file, switch layout (treemap, layered), or open Wiki / Health / Trace / Pack..." />
    <div class="palette-list" id="paletteList"></div>
  </div>
</div>

<!-- QUICK GUIDE MODAL -->
<div class="modal-bg" id="guideModal">
  <div class="palette" style="padding:20px 22px">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px">
      <strong style="font-size:16px">codelore Observatory — Quick Guide</strong>
      <button class="btn btn-sm btn-ghost" id="btnCloseGuide">✕</button>
    </div>
    <div class="grid-2" style="gap:10px;margin-bottom:14px">
      <div class="card" style="padding:11px"><strong>1. Start with Wiki</strong><div style="font-size:11.5px;color:var(--text-muted);margin-top:3px">Read the auto-generated "Start Here" path, click the interactive SVG architecture map, or ask questions.</div></div>
      <div class="card" style="padding:11px"><strong>2. Zero-Hairball Graph</strong><div style="font-size:11.5px;color:var(--text-muted);margin-top:3px">Switch between Constellation, Layered tiers, Radial Blast rings, or CodeScene Treemap.</div></div>
      <div class="card" style="padding:11px"><strong>3. Behavioral Risk</strong><div style="font-size:11.5px;color:var(--text-muted);margin-top:3px">Inspect Churn &times; Coupling Hotspots, Hidden Temporal Coupling, Bus-Factor silos &amp; Secrets.</div></div>
      <div class="card" style="padding:11px"><strong>4. Pack &amp; Connect MCP</strong><div style="font-size:11.5px;color:var(--text-muted);margin-top:3px">Bundle files with Secret Shield or 1-click write .mcp.json for Claude Code, Cursor &amp; Codex.</div></div>
    </div>
    <div style="display:flex;gap:12px;flex-wrap:wrap;font-size:11.5px;color:var(--text-muted);padding-top:10px;border-top:1px solid var(--border)">
      <span><span class="kbd">Ctrl+K</span> Jump anywhere</span>
      <span><span class="kbd">B</span> Toggle File Explorer</span>
      <span><span class="kbd">1</span>–<span class="kbd">4</span> Switch Graph Layouts</span>
      <span><span class="kbd">Esc</span> Close drawer / modal</span>
    </div>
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
    wiki: null,
    wikiActivePage: 'overview',
    nodes: [],
    edges: [],
    couplings: [],
    nodeMap: new Map(),
    treemapRects: [],
    layout: 'constellation', // constellation | layered | radial | treemap
    overlay: 'language',     // language | hotspots | cycles | coupling | orphans
    filterText: '',
    showTests: true,
    selectedId: null,
    hoveredId: null,
    impactSet: null,
    traceIsolation: null,
    cam: { x: 0, y: 0, zoom: 1 },
    draggingNode: null,
    panning: false,
    panStart: { x: 0, y: 0, cx: 0, cy: 0 },
    simTicks: 0,
    lastTrace: null,
    lastPack: null,
    packChecked: new Set(),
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

  // Single-pass syntax highlighter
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

  function switchView(name) {
    document.querySelectorAll('.rail-btn').forEach(b => b.classList.toggle('active', b.dataset.view === name));
    document.querySelectorAll('.view').forEach(v => v.classList.toggle('active', v.id === 'view-' + name));
    if (name === 'graph') { resizeCanvas(); drawGraph(); }
    if (name === 'wiki') loadWiki();
    if (name === 'symbols' && !$('symTbody').children.length) loadSymbols();
    if (name === 'health') loadHealth();
    if (name === 'pack' && !S.lastPack) runPack();
    if (name === 'mcp') { loadMcpSetup(); loadDiff(); }
  }
  document.querySelectorAll('.rail-btn').forEach(b => b.addEventListener('click', () => switchView(b.dataset.view)));
  $('healthPill').addEventListener('click', () => switchView('health'));
  $('btnTheme').addEventListener('click', () => {
    const cur = document.documentElement.getAttribute('data-theme');
    document.documentElement.setAttribute('data-theme', cur === 'dark' ? 'light' : 'dark');
    drawGraph();
  });
  $('btnGuide').addEventListener('click', () => $('guideModal').classList.add('open'));
  $('btnCloseGuide').addEventListener('click', () => $('guideModal').classList.remove('open'));
  $('guideModal').addEventListener('click', e => { if (e.target === $('guideModal')) $('guideModal').classList.remove('open'); });

  // Sidebar toggle & quick actions
  function toggleSidebar() {
    $('fileSidebar').classList.toggle('collapsed');
    setTimeout(() => { resizeCanvas(); drawGraph(); }, 210);
  }
  $('btnToggleSidebar').addEventListener('click', toggleSidebar);
  $('qLayers').addEventListener('click', () => setLayout('layered'));
  $('qTreemap').addEventListener('click', () => { setOverlay('hotspots'); setLayout('treemap'); });
  $('qWiki').addEventListener('click', () => switchView('wiki'));
  $('qPack').addEventListener('click', () => switchView('pack'));

  function renderFileTree() {
    const vis = visibleNodes();
    const byDir = new Map();
    for (const n of vis) {
      if (!byDir.has(n.dir)) byDir.set(n.dir, []);
      byDir.get(n.dir).push(n);
    }
    const dirs = [...byDir.keys()].sort((a, b) => (a === '.' ? -1 : b === '.' ? 1 : a.localeCompare(b)));
    $('fileTreeList').innerHTML = dirs.map(d => {
      const arr = byDir.get(d).sort((a, b) => b.pagerank - a.pagerank || a.label.localeCompare(b.label));
      return `
        <div class="fs-dir"><span>${esc(d === '.' ? '(root)' : d + '/')}</span><span>${arr.length}</span></div>
        ${arr.map(n => `
          <div class="fs-item ${n.id === S.selectedId ? 'active' : ''}" data-fid="${esc(n.id)}">
            <span class="fs-item-left">
              <i class="dot" style="background:${LANG_COLORS[n.language] || '#60a5fa'}"></i>
              <span class="fs-item-name" title="${esc(n.id)}">${esc(n.label)}</span>
            </span>
            <span style="font-size:10px;color:${n.hotspot_score >= 70 ? 'var(--rose)' : 'var(--text-dim)'}">${n.hotspot_score >= 70 ? '●' : n.symbols}</span>
          </div>
        `).join('')}
      `;
    }).join('');
    $('fileTreeList').querySelectorAll('.fs-item').forEach(el => {
      el.addEventListener('mouseenter', () => { S.hoveredId = el.dataset.fid; drawGraph(); });
      el.addEventListener('mouseleave', () => { S.hoveredId = null; drawGraph(); });
      el.addEventListener('click', () => selectFile(el.dataset.fid));
    });
  }

  // -----------------------------------------------------------------------
  // GRAPH + TREEMAP CANVAS ENGINE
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
    if (S.overlay === 'coupling') {
      const hit = S.couplings.some(c => c.file_a === n.id || c.file_b === n.id);
      return hit ? '#c084fc' : '#334155';
    }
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
    if (S.overlay === 'coupling' && S.couplings.length) {
      return S.couplings.some(c => c.file_a === n.id || c.file_b === n.id) ? 1.0 : 0.22;
    }
    if (S.impactSet) {
      const inImp = S.impactSet.seed.has(n.id) || S.impactSet.hop1.has(n.id) || S.impactSet.hop2.has(n.id) || S.impactSet.tests.has(n.id);
      return inImp ? 1.0 : 0.22;
    }
    return 1.0;
  }

  function setLayout(name) {
    S.layout = name;
    document.querySelectorAll('[data-layout]').forEach(b => b.classList.toggle('active', b.dataset.layout === name));
    $('minimapHud').style.display = name === 'treemap' ? 'none' : 'flex';
    computeTargetPositions();
    if (name === 'treemap') drawGraph();
    else setTimeout(fitView, 220);
  }

  function setOverlay(name) {
    S.overlay = name;
    document.querySelectorAll('[data-overlay]').forEach(b => b.classList.toggle('active', b.dataset.overlay === name));
    updateLegend();
    drawGraph();
  }

  function computeTargetPositions() {
    const vis = visibleNodes();
    if (!vis.length) return;
    if (S.layout === 'treemap') { S.simTicks = 0; return; }

    if (S.layout === 'layered') {
      const byLayer = new Map();
      for (const n of vis) {
        const l = n.layer || 0;
        if (!byLayer.has(l)) byLayer.set(l, []);
        byLayer.get(l).push(n);
      }
      const layers = [...byLayer.keys()].sort((a, b) => a - b);
      const subColGap = 152, layerGap = 135;
      const meta = layers.map(l => {
        const arr = byLayer.get(l).sort((a, b) => (b.pagerank - a.pagerank) || a.id.localeCompare(b.id));
        const cols = arr.length > 8 ? 2 : 1;
        return { l, arr, cols, rows: Math.ceil(arr.length / cols), width: cols === 2 ? subColGap + 150 : 170 };
      });
      const totalW = meta.reduce((acc, m) => acc + m.width, 0) + Math.max(0, meta.length - 1) * layerGap;
      let cx = -totalW / 2;
      for (const m of meta) {
        const midX = cx + m.width / 2;
        const rowGap = 76, totalH = Math.max(1, m.rows - 1) * rowGap;
        m.arr.forEach((n, idx) => {
          const c = idx % m.cols, r = Math.floor(idx / m.cols);
          n.tx = midX + (m.cols === 2 ? (c === 0 ? -subColGap / 2 : subColGap / 2) : 0);
          n.ty = r * rowGap - totalH / 2;
          if (!Number.isFinite(n.x)) { n.x = n.tx; n.y = n.ty; }
        });
        cx += m.width + layerGap;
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
        rings[r].forEach((n, i) => {
          if (r === 0) { n.tx = 0; n.ty = 0; }
          else {
            const ang = (i / Math.max(1, rings[r].length)) * Math.PI * 2 - Math.PI / 2;
            n.tx = Math.cos(ang) * radii[r];
            n.ty = Math.sin(ang) * radii[r];
          }
          if (!Number.isFinite(n.x)) { n.x = n.tx; n.y = n.ty; }
        });
      });
      S.simTicks = 28;
      return;
    }

    // Constellation
    const dirs = [...new Set(vis.map(n => n.dir))].sort();
    const dirAngles = new Map();
    dirs.forEach((d, i) => dirAngles.set(d, (i / Math.max(1, dirs.length)) * Math.PI * 2));
    const spread = Math.max(170, Math.sqrt(vis.length) * 68);
    vis.forEach((n, idx) => {
      if (!Number.isFinite(n.x)) {
        const ang = dirAngles.get(n.dir) || 0;
        const rad = dirs.length > 1 ? spread * 0.58 + ((idx % 7) - 3) * 28 : spread * 0.35;
        const la = ang + ((idx % 11) - 5) * 0.16;
        n.x = Math.cos(la) * rad; n.y = Math.sin(la) * rad; n.vx = 0; n.vy = 0;
      }
    });
    runForceSteps(vis, 95);
    S.simTicks = 30;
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
      for (let i = 0; i < vis.length; i++) {
        const a = vis[i];
        for (let j = i + 1; j < vis.length; j++) {
          const b = vis[j];
          let dx = a.x - b.x, dy = a.y - b.y;
          let d2 = dx * dx + dy * dy + 0.01, d = Math.sqrt(d2);
          const minSep = (a.r + b.r) + 56;
          let f = 2900 / d2;
          if (d < minSep) f += (minSep - d) * 0.22;
          const fx = (dx / d) * f, fy = (dy / d) * f;
          a.vx += fx; a.vy += fy; b.vx -= fx; b.vy -= fy;
        }
      }
      for (const e of visEdges) {
        const a = S.nodeMap.get(e.source), b = S.nodeMap.get(e.target);
        if (!a || !b) continue;
        const dx = b.x - a.x, dy = b.y - a.y, d = Math.sqrt(dx * dx + dy * dy) || 1;
        const f = (d - (a.dir === b.dir ? 125 : 210)) * 0.012;
        const fx = (dx / d) * f, fy = (dy / d) * f;
        a.vx += fx; a.vy += fy; b.vx -= fx; b.vy -= fy;
      }
      for (const n of vis) {
        const c = dirCenter.get(n.dir) || { x: 0, y: 0 };
        n.vx = (n.vx + (c.x - n.x) * 0.014) * 0.82;
        n.vy = (n.vy + (c.y - n.y) * 0.014) * 0.82;
        if (S.draggingNode !== n) {
          n.x += Math.max(-24, Math.min(24, n.vx));
          n.y += Math.max(-24, Math.min(24, n.vy));
        }
      }
    }
  }

  // Binary slice-and-dice squarish treemap packer (CodeScene Hotspot Map)
  function layoutRects(items, x, y, w, h, out) {
    if (!items.length || w <= 2 || h <= 2) return;
    if (items.length === 1) { out.push({ item: items[0], x, y, w, h }); return; }
    const total = items.reduce((s, it) => s + it._w, 0) || 1;
    let acc = 0, split = 1;
    for (let i = 0; i < items.length - 1; i++) {
      acc += items[i]._w;
      if (acc >= total * 0.45) { split = i + 1; break; }
    }
    const left = items.slice(0, split), right = items.slice(split);
    const ratio = (left.reduce((s, it) => s + it._w, 0) || 1) / total;
    if (w >= h) {
      const lw = w * ratio;
      layoutRects(left, x, y, lw, h, out);
      layoutRects(right, x + lw, y, w - lw, h, out);
    } else {
      const lh = h * ratio;
      layoutRects(left, x, y, w, lh, out);
      layoutRects(right, x, y + lh, w, h - lh, out);
    }
  }

  function drawTreemap(vis, w, h, isLight) {
    const drawerOpen = $('inspectorDrawer').classList.contains('open');
    const padL = 18, padR = drawerOpen ? 430 : 18, padT = 68, padB = 58;
    const availW = Math.max(220, w - padL - padR), availH = Math.max(200, h - padT - padB);

    const groups = new Map();
    for (const n of vis) {
      if (!groups.has(n.dir)) groups.set(n.dir, []);
      groups.get(n.dir).push(n);
    }
    const dirItems = [...groups.entries()].map(([dir, arr]) => ({
      dir,
      arr: arr.map(n => ({ ...n, _w: Math.max(8, n.symbols * 2 + Math.sqrt(n.size || 200)) })).sort((a, b) => b._w - a._w),
      _w: arr.reduce((s, n) => s + Math.max(8, n.symbols * 2 + Math.sqrt(n.size || 200)), 0)
    })).sort((a, b) => b._w - a._w);

    const dirRects = [];
    layoutRects(dirItems, padL, padT, availW, availH, dirRects);
    S.treemapRects = [];

    for (const dr of dirRects) {
      const gx = dr.x + 4, gy = dr.y + 4, gw = Math.max(10, dr.w - 8), gh = Math.max(10, dr.h - 8);
      ctx.fillStyle = isLight ? 'rgba(15,23,42,0.035)' : 'rgba(255,255,255,0.028)';
      ctx.strokeStyle = isLight ? 'rgba(15,23,42,0.12)' : 'rgba(255,255,255,0.09)';
      ctx.lineWidth = 1.2;
      ctx.beginPath(); ctx.roundRect(gx, gy, gw, gh, 10); ctx.fill(); ctx.stroke();

      ctx.fillStyle = isLight ? '#334155' : '#94a3b8';
      ctx.font = '700 11px ui-monospace, monospace';
      ctx.fillText((dr.item.dir === '.' ? '(root)' : dr.item.dir + '/') + ` (${dr.item.arr.length})`, gx + 10, gy + 18);

      const fileRects = [];
      layoutRects(dr.item.arr, gx + 6, gy + 24, Math.max(4, gw - 12), Math.max(4, gh - 30), fileRects);
      for (const fr of fileRects) {
        const n = S.nodeMap.get(fr.item.id);
        if (!n) continue;
        const fx = fr.x + 2, fy = fr.y + 2, fw = Math.max(4, fr.w - 4), fh = Math.max(4, fr.h - 4);
        S.treemapRects.push({ node: n, x: fx, y: fy, w: fw, h: fh });
        const col = nodeColor(n);
        const isSel = n.id === S.selectedId, isHov = n.id === S.hoveredId;
        ctx.fillStyle = col + (isSel ? '55' : isHov ? '42' : '2c');
        ctx.strokeStyle = isSel ? '#ffffff' : (isHov ? col : col + '88');
        ctx.lineWidth = isSel ? 2.2 : 1.1;
        ctx.beginPath(); ctx.roundRect(fx, fy, fw, fh, 7); ctx.fill(); ctx.stroke();

        if (fw > 56 && fh > 24) {
          ctx.save();
          ctx.beginPath(); ctx.rect(fx + 4, fy + 2, fw - 8, fh - 4); ctx.clip();
          ctx.fillStyle = isLight ? '#0f172a' : '#f1f5f9';
          ctx.font = '600 11px ui-monospace, Consolas, monospace';
          ctx.fillText(n.label, fx + 7, fy + 16);
          if (fh > 40) {
            ctx.fillStyle = isLight ? '#475569' : '#94a3b8';
            ctx.font = '500 10px ui-sans-serif, system-ui';
            const sub = S.overlay === 'hotspots' ? `risk ${n.hotspot_score} · ${n.in_degree} deps` : `${n.symbols} syms · ${n.in_degree} deps`;
            ctx.fillText(sub, fx + 7, fy + 31);
          }
          ctx.restore();
        }
      }
    }
  }

  function fitView() {
    if (S.layout === 'treemap') { drawGraph(); return; }
    const vis = visibleNodes();
    if (!vis.length) return;
    const rect = canvas.parentElement.getBoundingClientRect();
    const drawerOpen = $('inspectorDrawer').classList.contains('open');
    const padL = 54, padR = drawerOpen ? 430 : 54, padT = 76, padB = 104;
    const availW = Math.max(200, rect.width - padL - padR), availH = Math.max(200, rect.height - padT - padB);
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    for (const n of vis) {
      minX = Math.min(minX, n.x - 45); maxX = Math.max(maxX, n.x + 45);
      minY = Math.min(minY, n.y - 35); maxY = Math.max(maxY, n.y + 35);
    }
    const z = Math.max(0.28, Math.min(1.55, Math.min(availW / Math.max(120, maxX - minX), availH / Math.max(120, maxY - minY)) * 0.92));
    S.cam.zoom = z;
    S.cam.x = padL + availW / 2 - ((minX + maxX) / 2) * z;
    S.cam.y = padT + availH / 2 - ((minY + maxY) / 2) * z;
    $('zoomLabel').textContent = Math.round(S.cam.zoom * 100) + '%';
    drawGraph();
  }

  function screenToWorld(sx, sy) { return { x: (sx - S.cam.x) / S.cam.zoom, y: (sy - S.cam.y) / S.cam.zoom }; }

  function updateLegend() {
    const el = $('graphLegend');
    if (S.overlay === 'hotspots') {
      el.innerHTML = [['#fb7185','Critical'],['#fb923c','High'],['#fbbf24','Medium'],['#475569','Low']]
        .map(([c,l]) => `<span class="legend-item"><i class="dot" style="background:${c}"></i>${l}</span>`).join('');
      return;
    }
    if (S.overlay === 'cycles') { el.innerHTML = `<span class="legend-item"><i class="dot" style="background:#fb7185"></i>Circular Dep Cycle</span>`; return; }
    if (S.overlay === 'coupling') { el.innerHTML = `<span class="legend-item"><i class="dot" style="background:#c084fc"></i>Git Co-Change Coupling</span>`; return; }
    if (S.overlay === 'orphans') { el.innerHTML = `<span class="legend-item"><i class="dot" style="background:#c084fc"></i>Orphan Module</span>`; return; }
    if (S.impactSet) {
      el.innerHTML = [['#4f8cff','Target'],['#fbbf24','Hop 1'],['#a78bfa','Hop 2+'],['#34d399','Tests']]
        .map(([c,l]) => `<span class="legend-item"><i class="dot" style="background:${c}"></i>${l}</span>`).join('');
      return;
    }
    const langs = Object.keys((S.overview && S.overview.languages) || {}).slice(0, 6);
    el.innerHTML = langs.map(l => `<span class="legend-item"><i class="dot" style="background:${LANG_COLORS[l] || '#60a5fa'}"></i>${esc(l)}</span>`).join('');
  }

  function drawGraph() {
    const rect = canvas.parentElement.getBoundingClientRect();
    const w = rect.width, h = rect.height;
    const isLight = document.documentElement.getAttribute('data-theme') === 'light';
    ctx.clearRect(0, 0, w, h);
    const vis = visibleNodes();
    if (S.layout === 'treemap') { drawTreemap(vis, w, h, isLight); return; }

    const visSet = new Set(vis.map(n => n.id));
    ctx.save();
    ctx.translate(S.cam.x, S.cam.y);
    ctx.scale(S.cam.zoom, S.cam.zoom);

    // 1. Guides
    if (S.layout === 'constellation' && vis.length > 2) {
      const groups = new Map();
      for (const n of vis) { if (!groups.has(n.dir)) groups.set(n.dir, []); groups.get(n.dir).push(n); }
      let gi = 0;
      for (const [dir, arr] of groups.entries()) {
        if (arr.length < 2) { gi++; continue; }
        let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
        for (const n of arr) { minX = Math.min(minX, n.x - 42); maxX = Math.max(maxX, n.x + 42); minY = Math.min(minY, n.y - 34); maxY = Math.max(maxY, n.y + 38); }
        const pad = 24;
        ctx.fillStyle = HULL_PALETTE[gi % HULL_PALETTE.length];
        ctx.strokeStyle = isLight ? 'rgba(15,23,42,0.09)' : 'rgba(255,255,255,0.07)';
        ctx.lineWidth = 1.2 / S.cam.zoom;
        ctx.beginPath(); ctx.roundRect(minX - pad, minY - pad, (maxX - minX) + pad * 2, (maxY - minY) + pad * 2, 18); ctx.fill(); ctx.stroke();
        ctx.fillStyle = isLight ? 'rgba(15,23,42,0.52)' : 'rgba(203,213,225,0.48)';
        ctx.font = '700 11px ui-monospace, monospace';
        ctx.fillText(dir + '/', minX - pad + 12, minY - pad + 17);
        gi++;
      }
    } else if (S.layout === 'layered') {
      const byL = new Map();
      for (const n of vis) { const l = n.layer || 0; if (!byL.has(l)) byL.set(l, []); byL.get(l).push(n); }
      const tierNames = ['L0 Entrypoints', 'L1 Orchestration', 'L2 Services', 'L3 Domain', 'L4 Core Primitives'];
      for (const [l, arr] of byL.entries()) {
        const minX = Math.min(...arr.map(n => n.x)) - 84, maxX = Math.max(...arr.map(n => n.x)) + 84;
        const minY = Math.min(...arr.map(n => n.y)) - 58, maxY = Math.max(...arr.map(n => n.y)) + 58;
        ctx.fillStyle = isLight ? 'rgba(15,23,42,0.03)' : 'rgba(255,255,255,0.025)';
        ctx.strokeStyle = isLight ? 'rgba(15,23,42,0.08)' : 'rgba(255,255,255,0.07)';
        ctx.lineWidth = 1.1 / S.cam.zoom;
        ctx.beginPath(); ctx.roundRect(minX, minY, maxX - minX, maxY - minY, 16); ctx.fill(); ctx.stroke();
        ctx.fillStyle = isLight ? '#475569' : '#94a3b8';
        ctx.font = '700 11.5px ui-sans-serif, system-ui'; ctx.textAlign = 'center';
        ctx.fillText(tierNames[l] || ('L' + l + ' Core'), (minX + maxX) / 2, minY + 22);
        ctx.textAlign = 'left';
      }
    } else if (S.layout === 'radial') {
      for (const [rad, lbl, col] of [[185,'Hop 1 Direct','#fbbf24'],[330,'Hop 2-3 Transitive','#a78bfa'],[470,'Other Modules','#64748b']]) {
        ctx.strokeStyle = col + '33'; ctx.setLineDash([6, 6]); ctx.lineWidth = 1.2 / S.cam.zoom;
        ctx.beginPath(); ctx.arc(0, 0, rad, 0, Math.PI * 2); ctx.stroke(); ctx.setLineDash([]);
        ctx.fillStyle = col + 'aa'; ctx.font = '600 10px ui-sans-serif, system-ui'; ctx.fillText(lbl, 8, -rad + 14);
      }
    }

    // 2. Static Edges
    for (const e of S.edges) {
      if (!visSet.has(e.source) || !visSet.has(e.target)) continue;
      const a = S.nodeMap.get(e.source), b = S.nodeMap.get(e.target);
      if (!a || !b) continue;
      const key = e.source + '->' + e.target;
      const isTrace = S.traceIsolation && S.traceIsolation.edges.has(key);
      const touchesSel = S.selectedId && (e.source === S.selectedId || e.target === S.selectedId);
      const touchesHov = S.hoveredId && (e.source === S.hoveredId || e.target === S.hoveredId);
      let stroke = isLight ? 'rgba(15,23,42,0.15)' : 'rgba(148,163,184,0.19)', lw = 1.1;
      if (S.traceIsolation) { stroke = isTrace ? '#4f8cff' : 'rgba(148,163,184,0.04)'; lw = isTrace ? 2.6 : 0.7; }
      else if (S.overlay === 'cycles') { stroke = e.in_cycle ? '#fb7185' : 'rgba(148,163,184,0.06)'; lw = e.in_cycle ? 2.4 : 0.7; }
      else if (S.overlay === 'coupling') { stroke = 'rgba(148,163,184,0.06)'; lw = 0.7; }
      else if (touchesSel || touchesHov) { stroke = (e.target === S.selectedId || e.target === S.hoveredId) ? '#fbbf24' : '#4f8cff'; lw = 2.0; }

      const dx = b.x - a.x, dy = b.y - a.y, dist = Math.hypot(dx, dy) || 1;
      const mx = (a.x + b.x) / 2 - (dy / dist) * 14, my = (a.y + b.y) / 2 + (dx / dist) * 14;
      ctx.strokeStyle = stroke; ctx.lineWidth = lw / Math.sqrt(S.cam.zoom);
      ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.quadraticCurveTo(mx, my, b.x, b.y); ctx.stroke();

      if (isTrace || touchesSel || touchesHov || (S.overlay === 'cycles' && e.in_cycle)) {
        const ang = Math.atan2(b.y - my, b.x - mx);
        const ax = b.x - Math.cos(ang) * (b.r + 5), ay = b.y - Math.sin(ang) * (b.r + 5);
        ctx.fillStyle = stroke; ctx.beginPath(); ctx.moveTo(ax, ay);
        ctx.lineTo(ax - Math.cos(ang - 0.42) * 8, ay - Math.sin(ang - 0.42) * 8);
        ctx.lineTo(ax - Math.cos(ang + 0.42) * 8, ay - Math.sin(ang + 0.42) * 8);
        ctx.closePath(); ctx.fill();
      }
    }

    // 2b. Dashed Violet Temporal Coupling Arcs (CodeScene Hidden Dependencies!)
    if (S.overlay === 'coupling') {
      for (const c of S.couplings) {
        if (!visSet.has(c.file_a) || !visSet.has(c.file_b)) continue;
        const a = S.nodeMap.get(c.file_a), b = S.nodeMap.get(c.file_b);
        if (!a || !b) continue;
        const dx = b.x - a.x, dy = b.y - a.y, dist = Math.hypot(dx, dy) || 1;
        const mx = (a.x + b.x) / 2 - (dy / dist) * 26, my = (a.y + b.y) / 2 + (dx / dist) * 26;
        ctx.save();
        ctx.strokeStyle = c.hidden ? '#c084fc' : '#38bdf8';
        ctx.setLineDash([7, 5]); ctx.lineWidth = 2.2 / Math.sqrt(S.cam.zoom);
        ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.quadraticCurveTo(mx, my, b.x, b.y); ctx.stroke();
        ctx.restore();
      }
    }

    // 3. Nodes + Pill Labels
    for (const n of vis) {
      const col = nodeColor(n), alpha = nodeAlpha(n), isSel = n.id === S.selectedId, isHov = n.id === S.hoveredId;
      ctx.save(); ctx.globalAlpha = alpha;
      if (isSel || isHov || (S.overlay === 'hotspots' && n.hotspot_score >= 75)) {
        ctx.beginPath(); ctx.arc(n.x, n.y, n.r + (isSel ? 8 : 5), 0, Math.PI * 2);
        ctx.fillStyle = col + '38'; ctx.fill();
      }
      ctx.beginPath(); ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2);
      ctx.fillStyle = col; ctx.fill();
      ctx.lineWidth = isSel ? 2.6 : 1.4;
      ctx.strokeStyle = isSel ? '#ffffff' : (isLight ? '#ffffff' : '#07090e');
      ctx.stroke();

      if (S.cam.zoom >= 0.46 || isSel || isHov || n.in_degree >= 2 || (S.traceIsolation && S.traceIsolation.nodes.has(n.id))) {
        ctx.font = `${isSel ? 700 : 600} 11px ui-monospace, Consolas, monospace`;
        const tw = ctx.measureText(n.label).width, px = n.x - tw / 2 - 5, py = n.y + n.r + 5;
        ctx.fillStyle = isLight ? 'rgba(255,255,255,0.92)' : 'rgba(10,13,20,0.86)';
        ctx.strokeStyle = isSel ? col : (isLight ? 'rgba(15,23,42,0.14)' : 'rgba(255,255,255,0.10)');
        ctx.lineWidth = 1; ctx.beginPath(); ctx.roundRect(px, py, tw + 10, 17, 5); ctx.fill(); ctx.stroke();
        ctx.fillStyle = isLight ? '#0f172a' : '#e2e8f0'; ctx.fillText(n.label, px + 5, py + 12);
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
    for (const n of vis) { minX = Math.min(minX, n.x); maxX = Math.max(maxX, n.x); minY = Math.min(minY, n.y); maxY = Math.max(maxY, n.y); }
    minX -= 45; maxX += 45; minY -= 45; maxY += 45;
    const scale = Math.min(mw / Math.max(1, maxX - minX), mh / Math.max(1, maxY - minY));
    const ox = (mw - (maxX - minX) * scale) / 2 - minX * scale, oy = (mh - (maxY - minY) * scale) / 2 - minY * scale;
    for (const n of vis) {
      mctx.fillStyle = nodeColor(n); mctx.globalAlpha = nodeAlpha(n);
      mctx.beginPath(); mctx.arc(n.x * scale + ox, n.y * scale + oy, n.id === S.selectedId ? 3.2 : 2.1, 0, Math.PI * 2); mctx.fill();
    }
    mctx.globalAlpha = 1;
    const tl = screenToWorld(0, 0), br = screenToWorld(viewW, viewH);
    mctx.strokeStyle = '#4f8cff'; mctx.lineWidth = 1.2;
    mctx.strokeRect(tl.x * scale + ox, tl.y * scale + oy, (br.x - tl.x) * scale, (br.y - tl.y) * scale);
  }

  function animateGraph() {
    if (S.simTicks > 0 && S.layout !== 'treemap') {
      const vis = visibleNodes();
      if (S.layout === 'constellation') runForceSteps(vis, 1);
      else for (const n of vis) if (Number.isFinite(n.tx)) { n.x += (n.tx - n.x) * 0.24; n.y += (n.ty - n.y) * 0.24; }
      S.simTicks--; drawGraph();
    }
    requestAnimationFrame(animateGraph);
  }
  requestAnimationFrame(animateGraph);

  function hitNode(sx, sy) {
    if (S.layout === 'treemap') {
      for (let i = S.treemapRects.length - 1; i >= 0; i--) {
        const r = S.treemapRects[i];
        if (sx >= r.x && sx <= r.x + r.w && sy >= r.y && sy <= r.y + r.h) return r.node;
      }
      return null;
    }
    const w = screenToWorld(sx, sy), vis = visibleNodes();
    for (let i = vis.length - 1; i >= 0; i--) {
      if (Math.hypot(w.x - vis[i].x, w.y - vis[i].y) <= vis[i].r + 7) return vis[i];
    }
    return null;
  }

  canvas.addEventListener('mousedown', e => {
    const rect = canvas.getBoundingClientRect();
    const sx = e.clientX - rect.left, sy = e.clientY - rect.top;
    const hit = hitNode(sx, sy);
    if (S.layout === 'treemap') { if (hit) selectFile(hit.id); return; }
    if (hit) { S.draggingNode = hit; S._dragMoved = false; }
    else { S.panning = true; S.panStart = { x: sx, y: sy, cx: S.cam.x, cy: S.cam.y }; }
  });

  window.addEventListener('mousemove', e => {
    const rect = canvas.getBoundingClientRect();
    const sx = e.clientX - rect.left, sy = e.clientY - rect.top;
    if (S.draggingNode) {
      const w = screenToWorld(sx, sy);
      S.draggingNode.x = S.draggingNode.tx = w.x; S.draggingNode.y = S.draggingNode.ty = w.y;
      S._dragMoved = true; drawGraph(); return;
    }
    if (S.panning) { S.cam.x = S.panStart.cx + (sx - S.panStart.x); S.cam.y = S.panStart.cy + (sy - S.panStart.y); drawGraph(); return; }
    if (e.target === canvas) {
      const hit = hitNode(sx, sy), prev = S.hoveredId;
      S.hoveredId = hit ? hit.id : null;
      canvas.style.cursor = hit ? 'pointer' : (S.layout === 'treemap' ? 'default' : 'grab');
      const tt = $('nodeTooltip');
      if (hit) {
        $('ttPath').textContent = hit.id;
        $('ttDoc').textContent = hit.doc || `${hit.language} · ${hit.symbols} symbols · ${hit.churn} commits`;
        $('ttLayer').textContent = 'L' + (hit.layer || 0);
        $('ttDeg').textContent = `${hit.in_degree} in / ${hit.out_degree} out`;
        $('ttHot').textContent = `${hit.hotspot_score || 0}`;
        tt.style.left = Math.min(rect.width - 280, sx + 16) + 'px';
        tt.style.top = Math.min(rect.height - 120, sy + 16) + 'px';
        tt.classList.add('show');
      } else tt.classList.remove('show');
      if (prev !== S.hoveredId) drawGraph();
    }
  });
  window.addEventListener('mouseup', () => {
    if (S.draggingNode && !S._dragMoved) selectFile(S.draggingNode.id);
    S.draggingNode = null; S.panning = false;
  });
  canvas.addEventListener('wheel', e => {
    if (S.layout === 'treemap') return;
    e.preventDefault();
    const rect = canvas.getBoundingClientRect(), sx = e.clientX - rect.left, sy = e.clientY - rect.top;
    const before = screenToWorld(sx, sy);
    S.cam.zoom = Math.max(0.22, Math.min(2.6, S.cam.zoom * (e.deltaY < 0 ? 1.12 : 0.89)));
    S.cam.x = sx - before.x * S.cam.zoom; S.cam.y = sy - before.y * S.cam.zoom;
    $('zoomLabel').textContent = Math.round(S.cam.zoom * 100) + '%'; drawGraph();
  }, { passive: false });

  document.querySelectorAll('[data-layout]').forEach(btn => btn.addEventListener('click', () => setLayout(btn.dataset.layout)));
  document.querySelectorAll('[data-overlay]').forEach(btn => btn.addEventListener('click', () => setOverlay(btn.dataset.overlay)));
  $('graphFilter').addEventListener('input', e => { S.filterText = e.target.value; renderFileTree(); drawGraph(); });
  $('toggleTests').addEventListener('change', e => { S.showTests = e.target.checked; renderFileTree(); computeTargetPositions(); fitView(); });
  $('btnZoomIn').addEventListener('click', () => { S.cam.zoom = Math.min(2.6, S.cam.zoom * 1.18); $('zoomLabel').textContent = Math.round(S.cam.zoom*100)+'%'; drawGraph(); });
  $('btnZoomOut').addEventListener('click', () => { S.cam.zoom = Math.max(0.22, S.cam.zoom * 0.84); $('zoomLabel').textContent = Math.round(S.cam.zoom*100)+'%'; drawGraph(); });
  $('btnFit').addEventListener('click', fitView);
  $('btnClearTrace').addEventListener('click', () => { S.traceIsolation = null; $('traceBanner').classList.remove('show'); drawGraph(); });
  $('btnExportPng').addEventListener('click', () => {
    const a = document.createElement('a'); a.download = `${(S.overview && S.overview.workspace_name) || 'codelore'}-${S.layout}.png`;
    a.href = canvas.toDataURL('image/png'); a.click(); toast('Exported high-res PNG');
  });
  $('btnCopyMermaid').addEventListener('click', async () => {
    const h = S.health || await api('/api/health'); S.health = h;
    await navigator.clipboard.writeText(h.architecture.mermaid); toast('Mermaid diagram copied');
  });

  // -----------------------------------------------------------------------
  // INSPECTOR DRAWER
  // -----------------------------------------------------------------------
  async function selectFile(relpath) {
    S.selectedId = relpath;
    renderFileTree();
    $('inspectorDrawer').classList.add('open');
    $('graphControls').classList.add('shifted');
    $('inspPath').textContent = relpath;
    $('inspMeta').textContent = 'Loading AST skeleton & blast radius...';
    $('inspBody').innerHTML = '';

    try {
      const fd = await api('/api/file?path=' + encodeURIComponent(relpath));
      const imp = fd.impact || {}, node = S.nodeMap.get(relpath);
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
      const testHtml = (imp.affected_tests || []).map(p => `<span class="chip chip-test" data-jump="${esc(p)}">${esc(p)}</span>`).join('') || '<span style="color:var(--text-dim);font-size:11px">No test files impacted</span>';
      const symHtml = (fd.symbols || []).slice(0, 24).map(s => `<span class="chip" title="${esc(s.kind)} L${s.lineno}-${s.end_lineno}">${esc(s.qualname)}</span>`).join('') || '<span style="color:var(--text-dim);font-size:11px">No definitions</span>';

      $('inspBody').innerHTML = `
        ${fd.module_doc ? `<div style="font-size:12px;color:var(--text-muted)">${esc(fd.module_doc)}</div>` : ''}
        <div><div class="card-title"><span>Blast Radius (${imp.total_impacted_files || 0} impacted)</span></div><div class="chip-list">${hop1Html}${hop2Html}</div></div>
        <div><div class="card-title"><span>Affected Tests</span></div><div class="chip-list">${testHtml}</div></div>
        <div><div class="card-title"><span>AST Definitions (${(fd.symbols || []).length})</span></div><div class="chip-list">${symHtml}</div></div>
        <div><div class="card-title"><span>Source Preview ${fd.truncated ? '(cAST excerpt)' : ''}</span></div><pre class="code">${highlightCode(fd.excerpt || '')}</pre></div>
      `;
      $('inspBody').querySelectorAll('[data-jump]').forEach(el => el.addEventListener('click', () => selectFile(el.dataset.jump)));
    } catch (err) {
      $('inspBody').innerHTML = `<div style="color:var(--rose)">${esc(err.message)}</div>`;
    }
  }
  $('btnCloseDrawer').addEventListener('click', () => {
    $('inspectorDrawer').classList.remove('open');
    $('graphControls').classList.remove('shifted');
    S.selectedId = null; S.impactSet = null; renderFileTree(); updateLegend(); drawGraph();
  });
  $('btnInspRadial').addEventListener('click', () => { if (S.selectedId) setLayout('radial'); });
  $('btnInspTrace').addEventListener('click', () => { if (!S.selectedId) return; $('traceSrc').value = S.selectedId; $('traceDst').value = ''; switchView('trace'); runTrace(); });
  $('btnInspPack').addEventListener('click', () => { if (!S.selectedId) return; $('packQuery').value = S.selectedId; S.packChecked.clear(); switchView('pack'); runPack(); });

  // -----------------------------------------------------------------------
  // LIVING DEEPWIKI STUDIO (Interactive SVG Map + Start Here + Cluster Pages)
  // -----------------------------------------------------------------------
  function renderClusterSvg(wiki) {
    const pages = (wiki.pages || []).slice(0, 8);
    if (!pages.length) return '';
    const W = 860, H = 190, cols = Math.min(4, pages.length), bw = 184, bh = 62;
    const gapX = (W - cols * bw) / Math.max(1, cols + 1);
    const pos = new Map();
    const boxes = pages.map((pg, i) => {
      const r = Math.floor(i / cols), c = i % cols;
      const x = gapX + c * (bw + gapX), y = pages.length > 4 ? (r === 0 ? 20 : 108) : 64;
      pos.set(pg.id, { x: x + bw / 2, y: y + bh / 2 });
      const col = LANG_COLORS[pg.primary_language] || '#4f8cff';
      return `<g class="svg-cluster" data-wpage="${esc(pg.id)}" style="cursor:pointer">
        <rect x="${x}" y="${y}" width="${bw}" height="${bh}" rx="10" fill="rgba(79,140,255,0.10)" stroke="${col}" stroke-width="1.5"/>
        <text x="${x + 14}" y="${y + 26}" fill="currentColor" font-family="ui-monospace,monospace" font-size="13" font-weight="700">${esc(pg.title)}/</text>
        <text x="${x + 14}" y="${y + 45}" fill="#93a1b8" font-family="ui-sans-serif,system-ui" font-size="11">${pg.file_count} files · ${pg.symbol_count} syms</text>
      </g>`;
    }).join('');
    const lines = (wiki.cluster_edges || []).slice(0, 14).map((e, idx) => {
      const a = pos.get(e.source), b = pos.get(e.target);
      if (!a || !b) return '';
      const mx = (a.x + b.x) / 2;
      const arc = Math.abs(a.x - b.x) > 300 ? -52 : (idx % 2 === 0 ? -24 : 24);
      const my = (a.y + b.y) / 2 + arc;
      return `<path d="M ${a.x} ${a.y} Q ${mx} ${my} ${b.x} ${b.y}" fill="none" stroke="rgba(148,163,184,0.38)" stroke-width="1.6" stroke-dasharray="4 3"/>`;
    }).join('');
    return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto;display:block;border-radius:10px;background:var(--bg);border:1px solid var(--border)">${lines}${boxes}</svg>`;
  }

  async function loadWiki() {
    if (!S.wiki) S.wiki = await api('/api/wiki');
    const w = S.wiki;
    $('wikiTitle').textContent = `${w.workspace_name} — Living DeepWiki`;
    $('wikiNav').innerHTML = `
      <div class="wiki-nav-lbl">Getting Started</div>
      <div class="wiki-nav-item ${S.wikiActivePage === 'overview' ? 'active' : ''}" data-wp="overview"><span>Overview &amp; Start Here</span></div>
      <div class="wiki-nav-item ${S.wikiActivePage === 'api' ? 'active' : ''}" data-wp="api"><span>Top Public API</span><span class="pill">${w.top_api.length}</span></div>
      <div class="wiki-nav-lbl">Modules (${w.pages.length})</div>
      ${w.pages.map(p => `<div class="wiki-nav-item ${S.wikiActivePage === p.id ? 'active' : ''}" data-wp="${esc(p.id)}"><span style="font-family:var(--font-mono)">${esc(p.title)}/</span><span class="pill">${p.file_count}</span></div>`).join('')}
    `;
    $('wikiNav').querySelectorAll('[data-wp]').forEach(el => el.addEventListener('click', () => { S.wikiActivePage = el.dataset.wp; loadWiki(); }));

    const el = $('wikiContent');
    if (S.wikiActivePage === 'overview') {
      const ov = w.overview;
      el.innerHTML = `
        <div class="grid-4">
          <div class="card"><div style="font-size:11px;color:var(--text-dim)">Indexed Files</div><div style="font-size:22px;font-weight:800;margin-top:2px">${ov.files}</div></div>
          <div class="card"><div style="font-size:11px;color:var(--text-dim)">Module Clusters</div><div style="font-size:22px;font-weight:800;margin-top:2px">${ov.clusters}</div></div>
          <div class="card"><div style="font-size:11px;color:var(--text-dim)">Architecture Tiers</div><div style="font-size:22px;font-weight:800;margin-top:2px">${ov.layers}</div></div>
          <div class="card"><div style="font-size:11px;color:var(--text-dim)">Health Grade</div><div style="font-size:22px;font-weight:800;margin-top:2px;color:var(--emerald)">${esc(ov.health_grade)} · ${ov.health_score}</div></div>
        </div>
        <div class="card">
          <div class="card-title"><span>Interactive Architecture Map</span><span style="font-weight:500;text-transform:none;letter-spacing:0">Click any cluster to open its Wiki page</span></div>
          ${renderClusterSvg(w)}
        </div>
        <div class="card">
          <div class="card-title"><span>Start Reading Here — Guided Onboarding Path</span></div>
          <div style="display:flex;flex-direction:column;gap:9px">
            ${(w.reading_path || []).map(st => `
              <div class="step-card" data-jump="${esc(st.path)}">
                <div class="step-num">${st.step}</div>
                <div>
                  <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
                    <strong style="font-family:var(--font-mono)">${esc(st.path)}</strong>
                    <span class="pill pill-accent">${esc(st.role)}</span>
                    <span class="pill">${st.dependents} dependents</span>
                  </div>
                  <div style="font-size:12px;color:var(--text-muted);margin-top:3px">${esc(st.summary)}</div>
                  ${st.key_symbols.length ? `<div class="chip-list" style="margin-top:6px">${st.key_symbols.map(s => `<span class="chip">${esc(s)}</span>`).join('')}</div>` : ''}
                </div>
                <button class="btn btn-sm">Inspect</button>
              </div>
            `).join('')}
          </div>
        </div>
      `;
    } else if (S.wikiActivePage === 'api') {
      el.innerHTML = `
        <div class="card" style="padding:0;overflow:hidden">
          <table class="table">
            <thead><tr><th>Public Symbol</th><th>Kind</th><th>Location</th><th>Callers</th></tr></thead>
            <tbody>${(w.top_api || []).map(s => `
              <tr class="click-row" data-jump="${esc(s.path)}">
                <td><strong style="font-family:var(--font-mono)">${esc(s.name)}</strong><div style="font-size:11px;color:var(--text-muted)">${esc(s.doc)}</div></td>
                <td><span class="pill">${esc(s.kind)}</span></td>
                <td style="font-family:var(--font-mono);color:var(--text-muted)">${esc(s.path)}:${s.lineno}</td>
                <td><span class="pill pill-warn">${s.callers} callers</span></td>
              </tr>`).join('')}
            </tbody>
          </table>
        </div>
      `;
    } else {
      const pg = w.pages.find(p => p.id === S.wikiActivePage) || w.pages[0];
      el.innerHTML = `
        <div class="card">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:12px">
            <strong style="font-family:var(--font-mono);font-size:16px">${esc(pg.title)}/</strong>
            <div style="display:flex;gap:8px"><span class="pill">${pg.file_count} files</span><span class="pill">${pg.symbol_count} symbols</span><span class="pill pill-accent">${esc(pg.primary_language)}</span></div>
          </div>
          <div style="display:flex;flex-direction:column;gap:10px">
            ${(pg.modules || []).map(m => `
              <div style="padding:12px 14px;border-radius:10px;background:var(--bg);border:1px solid var(--border)">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
                  <strong style="font-family:var(--font-mono);cursor:pointer" data-jump="${esc(m.path)}">${esc(m.path)}</strong>
                  <div style="display:flex;gap:6px"><span class="pill">L${m.layer}</span><span class="pill">${m.in_degree} in / ${m.out_degree} out</span><button class="btn btn-sm" data-jump="${esc(m.path)}">Inspect</button></div>
                </div>
                <div style="font-size:12px;color:var(--text-muted);margin-top:4px">${esc(m.summary)}</div>
                ${m.symbols.length ? `<div class="chip-list" style="margin-top:7px">${m.symbols.map(s => `<span class="chip">${esc(s.name)} :${s.lineno}</span>`).join('')}</div>` : ''}
              </div>`).join('')}
          </div>
        </div>
      `;
    }
    el.querySelectorAll('[data-wpage]').forEach(g => g.addEventListener('click', () => { S.wikiActivePage = g.dataset.wpage; loadWiki(); }));
    el.querySelectorAll('[data-jump]').forEach(x => x.addEventListener('click', () => { switchView('graph'); selectFile(x.dataset.jump); }));
  }

  $('btnWikiAsk').addEventListener('click', () => {
    const q = $('wikiAskInput').value.trim();
    if (!q) return;
    $('searchInput').value = q; switchView('search'); runSearch();
  });
  $('wikiAskInput').addEventListener('keydown', e => { if (e.key === 'Enter') $('btnWikiAsk').click(); });
  $('btnWikiCopyMermaid').addEventListener('click', async () => {
    if (!S.wiki) await loadWiki();
    await navigator.clipboard.writeText(S.wiki.mermaid); toast('Mermaid diagram copied');
  });
  $('btnWikiDownload').addEventListener('click', async () => {
    if (!S.wiki) await loadWiki();
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([S.wiki.markdown], { type: 'text/markdown' }));
    a.download = `${S.wiki.workspace_name}-wiki.md`; a.click(); toast('Exported Wiki Markdown');
  });

  // -----------------------------------------------------------------------
  // ASK CODEBASE & HYBRID SEARCH VIEW
  // -----------------------------------------------------------------------
  async function runSearch() {
    const q = $('searchInput').value.trim();
    if (!q) return;
    $('searchMeta').textContent = 'Analyzing...';
    const data = await api('/api/ask?q=' + encodeURIComponent(q));
    $('searchMeta').textContent = `${data.results.length} hits · ${data.latency_ms} ms · ${data.ranking_mode}`;

    $('askSummaryBox').innerHTML = data.summary_bullets.length ? `
      <div class="card" style="border-color:rgba(79,140,255,0.34);background:linear-gradient(180deg, rgba(79,140,255,0.08), var(--bg-card))">
        <div class="card-title"><span>Grounded Codebase Answer (Zero-LLM)</span><span class="pill pill-accent">${data.latency_ms} ms</span></div>
        <ul style="margin:0 0 10px 16px;padding:0;display:flex;flex-direction:column;gap:5px;font-size:12.5px">
          ${data.summary_bullets.map(b => `<li>${esc(b)}</li>`).join('')}
        </ul>
        ${data.matched_symbols.length ? `<div class="chip-list">${data.matched_symbols.map(s => `<span class="chip chip-hop1" data-open="${esc(s.path)}">${esc(s.name)} (${s.callers} callers)</span>`).join('')}</div>` : ''}
      </div>
    ` : '';
    $('askSummaryBox').querySelectorAll('[data-open]').forEach(el => el.addEventListener('click', () => { switchView('graph'); selectFile(el.dataset.open); }));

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
    $('searchResults').querySelectorAll('[data-open]').forEach(el => el.addEventListener('click', () => { switchView('graph'); selectFile(el.dataset.open); }));
  }
  $('btnRunSearch').addEventListener('click', runSearch);
  $('searchInput').addEventListener('keydown', e => { if (e.key === 'Enter') runSearch(); });

  // -----------------------------------------------------------------------
  // SYMBOLS VIEW
  // -----------------------------------------------------------------------
  async function loadSymbols() {
    const q = $('symQuery').value.trim(), kind = $('symKind').value;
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
      if (e.target.dataset.traceSym) { $('traceSrc').value = e.target.dataset.traceSym; $('traceDst').value = ''; switchView('trace'); runTrace(); return; }
      switchView('graph'); selectFile(tr.dataset.path);
    }));
  }
  $('btnRunSyms').addEventListener('click', loadSymbols);
  $('symQuery').addEventListener('keydown', e => { if (e.key === 'Enter') loadSymbols(); });

  // -----------------------------------------------------------------------
  // TRACE VIEW
  // -----------------------------------------------------------------------
  async function runTrace() {
    const src = $('traceSrc').value.trim(), dst = $('traceDst').value.trim(), depth = $('traceDepth').value;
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
      $('traceOutput').innerHTML = `<div style="display:flex;flex-direction:column;gap:14px">${chains}<div class="card"><div class="card-title"><span>Trace Mermaid Flowchart</span></div><pre class="code">${esc(data.mermaid)}</pre></div></div>`;
    } else {
      const lvls = Object.entries(data.levels || {}).map(([lvl, arr]) => `
        <div style="margin-bottom:10px">
          <div style="font-size:11px;font-weight:700;color:var(--text-dim);margin-bottom:5px">HOP ${lvl} (${arr.length})</div>
          <div class="chip-list">${arr.map(p => `<span class="chip ${lvl === '0' ? 'chip-test' : 'chip-hop1'}" data-jump="${esc(p)}">${esc(p)}</span>`).join('')}</div>
        </div>`).join('');
      $('traceOutput').innerHTML = `<div class="grid-2"><div class="card"><div class="card-title"><span>Downstream Tree (${data.subgraph_nodes.length} files)</span></div>${lvls}</div><div class="card"><div class="card-title"><span>Mermaid Flowchart</span></div><pre class="code">${esc(data.mermaid)}</pre></div></div>`;
    }
    $('traceOutput').querySelectorAll('[data-jump]').forEach(el => el.addEventListener('click', () => { switchView('graph'); selectFile(el.dataset.jump); }));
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
    switchView('graph'); if (S.layout === 'treemap') setLayout('constellation'); else drawGraph();
  });
  $('btnTraceMermaid').addEventListener('click', async () => { if (S.lastTrace) { await navigator.clipboard.writeText(S.lastTrace.mermaid); toast('Trace Mermaid copied'); } });

  // -----------------------------------------------------------------------
  // HEALTH & CODESCENE BEHAVIORAL ANALYSIS VIEW
  // -----------------------------------------------------------------------
  async function loadHealth(refresh = false) {
    const h = await api('/api/health' + (refresh ? '?refresh=1' : ''));
    S.health = h;
    const score = h.score || 0, arc = $('gaugeArc');
    arc.style.strokeDashoffset = String(427.26 * (1 - score / 100));
    arc.style.stroke = score >= 88 ? '#34d399' : score >= 70 ? '#fbbf24' : '#fb7185';
    $('healthScoreNum').textContent = score;
    $('healthGradeTxt').textContent = 'Grade ' + h.grade;

    const s = h.summary;
    $('healthKpis').innerHTML = [
      ['Architectural Tiers', s.layers, ''],
      ['Circular Deps', s.cycles, s.cycles ? 'color:var(--rose)' : 'color:var(--emerald)'],
      ['Hidden Couplings', s.hidden_couplings || 0, (s.hidden_couplings || 0) ? 'color:var(--violet)' : 'color:var(--emerald)'],
      ['Secret Findings', s.secrets, s.secrets ? 'color:var(--rose)' : 'color:var(--emerald)']
    ].map(([k, v, st]) => `<div style="background:var(--bg);border:1px solid var(--border);border-radius:9px;padding:10px 12px"><div style="font-size:11px;color:var(--text-dim)">${k}</div><div style="font-size:20px;font-weight:800;margin-top:2px;font-variant-numeric:tabular-nums;${st}">${v}</div></div>`).join('');

    $('healthDeductions').innerHTML = (h.deductions || []).length
      ? 'Score breakdown: ' + h.deductions.map(d => `<span class="pill pill-warn">-${d.penalty} ${esc(d.reason)}</span>`).join(' ')
      : '<span class="pill pill-good">Zero structural penalties — clean modular architecture!</span>';

    $('hotspotTbody').innerHTML = (h.hotspots || []).slice(0, 14).map(r => {
      const col = heatColor(r.score);
      return `<tr class="click-row" data-jump="${esc(r.path)}">
        <td style="font-family:var(--font-mono);font-weight:600">${esc(r.path)}</td>
        <td><span class="bar-track"><span class="bar-fill" style="width:${r.score}%;background:${col}"></span></span> <b style="margin-left:6px;color:${col}">${r.score}</b></td>
        <td>${r.commits}</td><td>${r.in_degree}</td><td>${r.out_degree}</td><td>${r.symbols}</td>
      </tr>`;
    }).join('');
    $('hotspotTbody').querySelectorAll('tr').forEach(tr => tr.addEventListener('click', () => { switchView('graph'); selectFile(tr.dataset.jump); }));

    // Temporal Coupling
    const tc = h.temporal_coupling || [];
    $('couplingPill').textContent = `${tc.length} pairs`;
    $('couplingList').innerHTML = tc.length
      ? `<table class="table"><tbody>${tc.slice(0, 8).map(c => `<tr class="click-row" data-jump="${esc(c.file_a)}"><td style="font-family:var(--font-mono);font-size:11px">${esc(c.file_a)} ↔ ${esc(c.file_b)}</td><td><span class="pill ${c.hidden ? 'pill-violet' : ''}">${c.coupling_pct}% (${c.co_commits}c) ${c.hidden ? 'HIDDEN' : ''}</span></td></tr>`).join('')}</tbody></table>`
      : `<div style="color:var(--text-muted);font-size:12px">${s.commits_analyzed > 0 ? 'No hidden temporal coupling pairs found.' : 'Run inside a Git repository with commit history to unlock temporal coupling & bus-factor analysis.'}</div>`;
    $('couplingList').querySelectorAll('[data-jump]').forEach(el => el.addEventListener('click', () => { switchView('graph'); selectFile(el.dataset.jump); }));

    // Knowledge Silos
    const silos = h.knowledge_silos || [];
    $('silosPill').textContent = `${silos.length} silos`;
    $('silosList').innerHTML = silos.length
      ? `<table class="table"><tbody>${silos.slice(0, 8).map(x => `<tr class="click-row" data-jump="${esc(x.path)}"><td style="font-family:var(--font-mono);font-size:11px">${esc(x.path)}</td><td>${esc(x.primary_author)}</td><td><span class="pill pill-warn">${x.ownership_pct}% · BF=${x.bus_factor}</span></td></tr>`).join('')}</tbody></table>`
      : `<div style="color:var(--text-muted);font-size:12px">${s.commits_analyzed > 0 ? 'No high-risk single-author silos detected.' : 'Requires Git commit history.'}</div>`;
    $('silosList').querySelectorAll('[data-jump]').forEach(el => el.addEventListener('click', () => { switchView('graph'); selectFile(el.dataset.jump); }));

    $('cyclesPill').textContent = h.cycles.length;
    $('cyclesList').innerHTML = h.cycles.length
      ? h.cycles.map(c => `<div class="chip chip-cycle" style="width:100%" data-cyc="1">${esc(c.join(' -> '))}</div>`).join('')
      : '<span style="color:var(--emerald);font-size:12px">Zero circular dependencies found.</span>';
    $('cyclesList').querySelectorAll('[data-cyc]').forEach(el => el.addEventListener('click', () => { switchView('graph'); setOverlay('cycles'); }));

    $('orphansPill').textContent = h.orphans.length;
    $('orphansList').innerHTML = h.orphans.length
      ? h.orphans.map(o => `<span class="chip" data-jump="${esc(o)}">${esc(o)}</span>`).join('')
      : '<span style="color:var(--emerald);font-size:12px">No orphan modules.</span>';
    $('orphansList').querySelectorAll('[data-jump]').forEach(el => el.addEventListener('click', () => { switchView('graph'); selectFile(el.dataset.jump); }));

    $('secretsPill').textContent = h.secrets.length;
    $('secretsList').innerHTML = h.secrets.length
      ? h.secrets.map(sec => `<div class="chip chip-cycle">${esc(sec.path)}:${sec.line} [${esc(sec.kind)}] ${esc(sec.preview)}</div>`).join('')
      : '<span style="color:var(--emerald);font-size:12px">No hardcoded credentials detected.</span>';
  }
  $('btnRefreshHealth').addEventListener('click', () => loadHealth(true));
  $('btnHealthTreemap').addEventListener('click', () => { switchView('graph'); setOverlay('hotspots'); setLayout('treemap'); });
  $('btnDownloadWiki').addEventListener('click', () => $('btnWikiDownload').click());

  // -----------------------------------------------------------------------
  // INTERACTIVE CONTEXT PACKER VIEW
  // -----------------------------------------------------------------------
  function renderPackPicker() {
    $('packPickCount').textContent = S.packChecked.size ? `${S.packChecked.size} picked` : 'auto';
    $('packFilePicker').innerHTML = S.nodes.slice().sort((a, b) => (a.is_test - b.is_test) || (b.pagerank - a.pagerank)).map(n => `
      <label class="pack-file-row">
        <input type="checkbox" data-pf="${esc(n.id)}" ${S.packChecked.has(n.id) ? 'checked' : ''} />
        <i class="dot" style="background:${LANG_COLORS[n.language] || '#60a5fa'}"></i>
        <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(n.id)}</span>
      </label>
    `).join('');
    $('packFilePicker').querySelectorAll('[data-pf]').forEach(cb => cb.addEventListener('change', () => {
      if (cb.checked) S.packChecked.add(cb.dataset.pf); else S.packChecked.delete(cb.dataset.pf);
      $('packPickCount').textContent = S.packChecked.size ? `${S.packChecked.size} picked` : 'auto';
    }));
  }

  document.querySelectorAll('[data-recipe]').forEach(btn => btn.addEventListener('click', () => {
    const r = btn.dataset.recipe;
    S.packChecked.clear();
    if (r === 'entrypoints') {
      S.nodes.filter(n => !n.is_test && n.layer === 0).slice(0, 6).forEach(n => S.packChecked.add(n.id));
    } else if (r === 'hotspots') {
      S.nodes.filter(n => !n.is_test).slice().sort((a, b) => b.hotspot_score - a.hotspot_score).slice(0, 5).forEach(n => S.packChecked.add(n.id));
    }
    renderPackPicker();
    runPack();
  }));

  async function runPack() {
    const q = $('packQuery').value.trim(), budget = $('packBudget').value, top = $('packTop').value;
    const fmt = $('packFmt').value, redact = $('packRedact').checked ? '1' : '0';
    const filesParam = S.packChecked.size ? `&files=${encodeURIComponent([...S.packChecked].join(','))}` : '';
    const data = await api(`/api/pack?q=${encodeURIComponent(q)}&budget=${budget}&top=${top}&format=${fmt}&redact=${redact}${filesParam}`);
    S.lastPack = data;
    $('packOutput').textContent = data.content;
    $('packShieldPill').textContent = data.secrets_redacted > 0 ? `${data.secrets_redacted} secret(s) redacted` : (redact === '1' ? 'Secret Shield Clean' : 'Redaction OFF');
    const pct = Math.min(100, Math.round((data.estimated_tokens / Math.max(1, Number(budget))) * 100));
    $('packMetrics').innerHTML = `
      <span class="pill">${data.files_included.length} / ${data.total_workspace_files} files</span>
      <span class="pill pill-accent">~${data.estimated_tokens.toLocaleString()} / ${Number(budget).toLocaleString()} tok (${pct}%)</span>
      <span class="pill pill-good">${data.compression_ratio}x smaller</span>
    `;
  }
  $('btnRunPack').addEventListener('click', runPack);
  $('btnCopyPack').addEventListener('click', async () => { if (!S.lastPack) await runPack(); await navigator.clipboard.writeText(S.lastPack.content); toast('Context bundle copied for AI'); });
  $('btnDownloadPack').addEventListener('click', async () => {
    if (!S.lastPack) await runPack();
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([S.lastPack.content], { type: 'text/plain' }));
    a.download = `codelore-pack.${S.lastPack.format}`; a.click();
  });

  // -----------------------------------------------------------------------
  // MCP STUDIO (14 Tools with Smart Auto-Preset Args) & GIT DIFF
  // -----------------------------------------------------------------------
  function fillMcpPreset(toolName) {
    const topFile = (S.nodes.find(n => !n.is_test) || S.nodes[0] || { id: 'main.py' }).id;
    const presets = {
      codelore_map: { budget_chars: 4000 },
      codelore_search: { query: topFile.split('/').pop().replace(/\.[^.]+$/, ''), top_k: 5 },
      codelore_symbol: { name: 'main' },
      codelore_callers: { symbol: 'main' },
      codelore_read_chunks: { path: topFile, budget_chars: 3000 },
      codelore_deps: { path: topFile },
      codelore_impact: { target: topFile, max_depth: 3 },
      codelore_diff_context: {},
      codelore_health: { include_secrets: true },
      codelore_trace: { source: topFile, max_depth: 4 },
      codelore_wiki: { format: 'markdown' },
      codelore_coupling: { max_commits: 200 },
      codelore_pack: { query: '', budget_tokens: 4000, format: 'xml' },
      codelore_patch: { path: topFile, search: '', replace: '', dry_run: true }
    };
    $('mcpToolArgs').value = JSON.stringify(presets[toolName] || {});
    const spec = (S.overview && S.overview.mcp_tools || []).find(t => t.name === toolName);
    $('mcpToolDesc').textContent = spec ? spec.description : '';
  }
  $('mcpToolSelect').addEventListener('change', e => fillMcpPreset(e.target.value));

  async function loadMcpSetup(write = false) {
    const client = $('mcpClient').value, use_python = $('mcpUsePython').checked;
    const data = await api('/api/setup', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ client, use_python, write }) });
    $('mcpConfigOut').textContent = client === 'codex' ? data.toml : data.json;
    if (write && data.written_path) toast('Wrote ' + data.written_path);
  }
  $('mcpClient').addEventListener('change', () => loadMcpSetup(false));
  $('mcpUsePython').addEventListener('change', () => loadMcpSetup(false));
  $('btnCopyMcp').addEventListener('click', async () => { await navigator.clipboard.writeText($('mcpConfigOut').textContent); toast('MCP config copied'); });
  $('btnWriteMcp').addEventListener('click', () => loadMcpSetup(true));

  async function loadDiff() {
    const d = await api('/api/diff'), el = $('diffPanel');
    if (d.error) { el.innerHTML = `<div style="color:var(--text-muted)">${esc(d.error)}</div>`; return; }
    const changed = d.changed_files || [], tests = d.recommended_tests || [];
    const pytestCmd = tests.length ? `pytest ${tests.join(' ')}` : '';
    el.innerHTML = `
      <div style="display:flex;gap:8px;flex-wrap:wrap"><span class="pill">${changed.length} changed</span><span class="pill pill-warn">${(d.all_direct_dependents || []).length} dependents</span><span class="pill pill-good">${tests.length} impacted tests</span></div>
      ${changed.length ? `<div class="chip-list">${changed.map(f => `<span class="chip" data-jump="${esc(f)}">${esc(f)}</span>`).join('')}</div>` : '<div style="color:var(--emerald);font-size:12px">Working tree clean.</div>'}
      ${pytestCmd ? `<div style="display:flex;gap:8px;align-items:center"><pre class="code" style="flex:1;padding:7px 10px">${esc(pytestCmd)}</pre><button class="btn btn-sm" id="btnCopyPytest">Copy</button></div>` : ''}
    `;
    el.querySelectorAll('[data-jump]').forEach(c => c.addEventListener('click', () => { switchView('graph'); selectFile(c.dataset.jump); }));
    const cp = $('btnCopyPytest'); if (cp) cp.addEventListener('click', async () => { await navigator.clipboard.writeText(pytestCmd); toast('pytest command copied'); });
  }
  $('btnRefreshDiff').addEventListener('click', loadDiff);
  $('btnCallMcp').addEventListener('click', async () => {
    const name = $('mcpToolSelect').value; let args = {};
    try { args = JSON.parse($('mcpToolArgs').value || '{}'); } catch (e) { toast('Invalid JSON arguments'); return; }
    $('mcpLatPill').textContent = 'running...';
    const res = await api('/api/mcp/call', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name, arguments: args }) });
    $('mcpLatPill').textContent = `${res.latency_ms} ms`; $('mcpCallOut').textContent = res.text;
  });

  // -----------------------------------------------------------------------
  // COMMAND PALETTE & KEYBOARD SHORTCUTS
  // -----------------------------------------------------------------------
  function openPalette() { $('paletteModal').classList.add('open'); $('paletteInput').value = ''; renderPalette(''); $('paletteInput').focus(); }
  function closeModals() { $('paletteModal').classList.remove('open'); $('guideModal').classList.remove('open'); }
  function renderPalette(q) {
    const low = q.trim().toLowerCase();
    const actions = [
      { label: 'Open Living DeepWiki & Start Here Guide', kind: 'view', run: () => switchView('wiki') },
      { label: 'Layout: CodeScene Hotspot Treemap', kind: 'layout', run: () => { switchView('graph'); setOverlay('hotspots'); setLayout('treemap'); } },
      { label: 'Layout: Layered Architectural Tiers', kind: 'layout', run: () => { switchView('graph'); setLayout('layered'); } },
      { label: 'Layout: Constellation + Cluster Hulls', kind: 'layout', run: () => { switchView('graph'); setLayout('constellation'); } },
      { label: 'Overlay: Hidden Git Temporal Coupling', kind: 'overlay', run: () => { switchView('graph'); setOverlay('coupling'); } },
      { label: 'Open Ask Codebase & Hybrid Search', kind: 'view', run: () => switchView('search') },
      { label: 'Open Architecture Health & Behavioral Risk', kind: 'view', run: () => switchView('health') },
      { label: 'Open Execution Flow Tracer', kind: 'view', run: () => switchView('trace') },
      { label: 'Open Smart Context Packer', kind: 'view', run: () => switchView('pack') },
      { label: 'Open MCP Connect (14 Tools) & Git Diff', kind: 'view', run: () => switchView('mcp') }
    ];
    const files = S.nodes.map(n => ({ label: n.id, kind: n.language, run: () => { switchView('graph'); selectFile(n.id); } }));
    S.paletteItems = [...actions, ...files].filter(it => !low || it.label.toLowerCase().includes(low)).slice(0, 14);
    S.paletteIdx = 0;
    $('paletteList').innerHTML = S.paletteItems.map((it, i) => `
      <div class="palette-item ${i === 0 ? 'active' : ''}" data-pidx="${i}">
        <span style="font-family:${it.kind === 'view' || it.kind === 'layout' || it.kind === 'overlay' ? 'inherit' : 'var(--font-mono)'}">${esc(it.label)}</span>
        <span class="pill">${esc(it.kind)}</span>
      </div>`).join('');
    $('paletteList').querySelectorAll('.palette-item').forEach(el => el.addEventListener('click', () => { S.paletteItems[Number(el.dataset.pidx)].run(); closeModals(); }));
  }
  $('btnPalette').addEventListener('click', openPalette);
  $('paletteModal').addEventListener('click', e => { if (e.target === $('paletteModal')) closeModals(); });
  $('paletteInput').addEventListener('input', e => renderPalette(e.target.value));
  $('paletteInput').addEventListener('keydown', e => {
    if (e.key === 'Escape') closeModals();
    if (e.key === 'ArrowDown') { e.preventDefault(); S.paletteIdx = (S.paletteIdx + 1) % Math.max(1, S.paletteItems.length); }
    if (e.key === 'ArrowUp') { e.preventDefault(); S.paletteIdx = (S.paletteIdx - 1 + S.paletteItems.length) % Math.max(1, S.paletteItems.length); }
    if (e.key === 'Enter' && S.paletteItems[S.paletteIdx]) { S.paletteItems[S.paletteIdx].run(); closeModals(); return; }
    $('paletteList').querySelectorAll('.palette-item').forEach((el, i) => el.classList.toggle('active', i === S.paletteIdx));
  });
  window.addEventListener('keydown', e => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); openPalette(); return; }
    if (e.key === 'Escape') { closeModals(); return; }
    if (['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement.tagName)) return;
    if (e.key.toLowerCase() === 'b') toggleSidebar();
    if (e.key === '1') setLayout('constellation');
    if (e.key === '2') setLayout('layered');
    if (e.key === '3') setLayout('radial');
    if (e.key === '4') setLayout('treemap');
  });

  // -----------------------------------------------------------------------
  // BOOTSTRAP & RESCAN
  // -----------------------------------------------------------------------
  async function loadOverview() {
    const ov = await api('/api/overview');
    S.overview = ov;
    S.couplings = ov.temporal_coupling || [];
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
    const hb = $('healthBadge'); hb.style.display = issues > 0 ? 'grid' : 'none'; hb.textContent = String(issues);

    $('mcpToolCount').textContent = `${ov.mcp_tools.length} MCP tools`;
    $('mcpToolSelect').innerHTML = ov.mcp_tools.map(t => `<option value="${esc(t.name)}">${esc(t.name)}</option>`).join('');
    $('fileDatalist').innerHTML = ov.nodes.map(n => `<option value="${esc(n.id)}"></option>`).join('');

    S.nodes = ov.nodes.map(n => ({
      ...n, r: Math.max(9, Math.min(24, 9 + Math.sqrt(n.in_degree + 1) * 4.2 + (n.pagerank || 0) * 26)),
      x: NaN, y: NaN, vx: 0, vy: 0
    }));
    S.edges = ov.edges;
    S.nodeMap = new Map(S.nodes.map(n => [n.id, n]));
    fillMcpPreset(ov.mcp_tools[0] ? ov.mcp_tools[0].name : 'codelore_map');

    const topHubs = ov.nodes.filter(n => !n.is_test).slice().sort((a, b) => (b.pagerank - a.pagerank) || (b.in_degree - a.in_degree)).slice(0, 6)
      .map(n => n.label.replace(/\.[^.]+$/, '').replace(/_/g, ' '));
    $('searchSuggestions').innerHTML = '<span style="font-size:11px;color:var(--text-dim);align-self:center;margin-right:4px">Try asking:</span>' +
      topHubs.map(q => `<span class="chip" data-sq="${esc(q)}">${esc(q)}</span>`).join('');
    $('searchSuggestions').querySelectorAll('[data-sq]').forEach(c => c.addEventListener('click', () => { $('searchInput').value = c.dataset.sq; runSearch(); }));

    renderFileTree();
    renderPackPicker();
    resizeCanvas();
    computeTargetPositions();
    updateLegend();
    fitView();

    const qp = new URLSearchParams(window.location.search);
    if (qp.get('theme') === 'light') document.documentElement.setAttribute('data-theme', 'light');
    if (qp.get('sidebar') === '0') $('fileSidebar').classList.add('collapsed');
    const reqSelect = qp.get('select');
    if (reqSelect && S.nodeMap.has(reqSelect)) await selectFile(reqSelect);
    const reqLayout = qp.get('layout');
    if (reqLayout && ['constellation', 'layered', 'radial', 'treemap'].includes(reqLayout)) {
      S.layout = reqLayout;
      document.querySelectorAll('[data-layout]').forEach(b => b.classList.toggle('active', b.dataset.layout === reqLayout));
      $('minimapHud').style.display = reqLayout === 'treemap' ? 'none' : 'flex';
      computeTargetPositions();
      S.nodes.forEach(n => { if (Number.isFinite(n.tx)) { n.x = n.tx; n.y = n.ty; } });
      S.simTicks = 0; fitView();
    } else if (reqSelect) fitView();
    const reqOverlay = qp.get('overlay');
    if (reqOverlay && ['language', 'hotspots', 'cycles', 'coupling', 'orphans'].includes(reqOverlay)) setOverlay(reqOverlay);
    const reqView = qp.get('view');
    if (reqView && ['graph', 'wiki', 'search', 'symbols', 'trace', 'health', 'pack', 'mcp'].includes(reqView)) {
      switchView(reqView);
      if (reqView === 'search' && qp.get('q')) { $('searchInput').value = qp.get('q'); await runSearch(); }
      if (reqView === 'trace' && qp.get('src')) { $('traceSrc').value = qp.get('src'); $('traceDst').value = qp.get('dst') || ''; await runTrace(); }
    }
  }

  $('btnRescan').addEventListener('click', async () => {
    $('btnRescan').textContent = 'Scanning...';
    try {
      const r = await api('/api/rescan', { method: 'POST', headers: {'Content-Type':'application/json'}, body: '{}' });
      S.health = null; S.wiki = null; S.lastPack = null;
      await loadOverview(); toast(`Rescanned ${r.total} files in ${r.scan_ms} ms`);
    } finally { $('btnRescan').textContent = 'Rescan'; }
  });

  loadOverview().catch(err => toast('Load error: ' + err.message));
})();
</script>
</body>
</html>
"""
