"""Self-contained Obsidian-for-Codebases SPA for ``codelore ui`` (v2.3.0).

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
<title>codelore — Obsidian for Codebases</title>
<style>
:root {
  --bg: #111216;
  --bg-sidebar: #16171d;
  --bg-elev: #1b1d25;
  --bg-card: #1e2029;
  --bg-glass: rgba(22, 23, 29, 0.90);
  --bg-hover: #262936;
  --border: rgba(255, 255, 255, 0.08);
  --border-strong: rgba(255, 255, 255, 0.16);
  --text: #e8eaf0;
  --text-muted: #989eb0;
  --text-dim: #666c80;
  --accent: #9d74ff;
  --accent-hi: #b89aff;
  --accent-soft: rgba(157, 116, 255, 0.15);
  --accent-glow: rgba(157, 116, 255, 0.34);
  --blue: #5899ff;
  --emerald: #34d399;
  --emerald-soft: rgba(52, 211, 153, 0.14);
  --amber: #fbbf24;
  --amber-soft: rgba(251, 191, 36, 0.15);
  --rose: #fb7185;
  --rose-soft: rgba(251, 113, 133, 0.15);
  --cyan: #38bdf8;
  --grid-dot: rgba(157, 116, 255, 0.11);
  --shadow: 0 20px 52px rgba(0, 0, 0, 0.56);
  --font-sans: ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  --font-mono: ui-monospace, "Cascadia Code", "JetBrains Mono", "SFMono-Regular", Consolas, Menlo, monospace;
}

[data-theme="light"] {
  --bg: #f6f6fa;
  --bg-sidebar: #efeff5;
  --bg-elev: #ffffff;
  --bg-card: #ffffff;
  --bg-glass: rgba(255, 255, 255, 0.92);
  --bg-hover: #e7e6f2;
  --border: rgba(17, 18, 22, 0.09);
  --border-strong: rgba(17, 18, 22, 0.18);
  --text: #18181f;
  --text-muted: #52556a;
  --text-dim: #797d94;
  --accent: #7c3aed;
  --accent-hi: #6d28d9;
  --accent-soft: rgba(124, 58, 237, 0.11);
  --accent-glow: rgba(124, 58, 237, 0.24);
  --blue: #2563eb;
  --emerald: #059669;
  --emerald-soft: rgba(5, 150, 105, 0.12);
  --amber: #d97706;
  --amber-soft: rgba(217, 119, 6, 0.13);
  --rose: #e11d48;
  --rose-soft: rgba(225, 29, 72, 0.12);
  --cyan: #0284c7;
  --grid-dot: rgba(124, 58, 237, 0.10);
  --shadow: 0 14px 38px rgba(17, 18, 22, 0.14);
}

* { box-sizing: border-box; }
html, body {
  margin: 0; padding: 0; height: 100%; overflow: hidden;
  background: var(--bg); color: var(--text);
  font-family: var(--font-sans); font-size: 13px; line-height: 1.5;
  -webkit-font-smoothing: antialiased;
}
::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: rgba(152, 158, 176, 0.24); border-radius: 99px; }
::-webkit-scrollbar-thumb:hover { background: rgba(157, 116, 255, 0.45); }

/* 4-Pane Obsidian Vault Shell */
.vault-shell {
  display: grid;
  grid-template-columns: 44px auto 1fr auto;
  grid-template-rows: 42px 1fr 24px;
  height: 100vh; width: 100vw;
}

/* Top Tab Chrome (spans after ribbon) */
.ribbon-top {
  grid-column: 1; grid-row: 1;
  background: var(--bg-sidebar); border-right: 1px solid var(--border); border-bottom: 1px solid var(--border);
  display: grid; place-items: center;
}
.brand-gem {
  width: 24px; height: 24px; border-radius: 7px;
  background: linear-gradient(135deg, #8b5cf6 0%, #6366f1 100%);
  display: grid; place-items: center;
  box-shadow: 0 0 14px rgba(157, 116, 255, 0.36);
}
.tabbar {
  grid-column: 2 / 5; grid-row: 1;
  background: var(--bg-sidebar); border-bottom: 1px solid var(--border);
  display: flex; align-items: stretch; justify-content: space-between;
  padding: 0 10px 0 0; overflow: hidden; gap: 10px;
}
.tabs-scroll {
  display: flex; align-items: flex-end; gap: 2px; padding: 5px 8px 0;
  overflow-x: auto; flex: 1; min-width: 0;
}
.tab {
  display: inline-flex; align-items: center; gap: 7px;
  padding: 6px 11px; border-radius: 8px 8px 0 0;
  background: transparent; color: var(--text-muted);
  border: 1px solid transparent; border-bottom: none;
  font-size: 12px; font-weight: 500; cursor: pointer;
  max-width: 210px; white-space: nowrap; transition: background 0.12s, color 0.12s;
  user-select: none;
}
.tab:hover { background: var(--bg-hover); color: var(--text); }
.tab.active {
  background: var(--bg); color: var(--text); font-weight: 600;
  border-color: var(--border); position: relative;
}
.tab.active::after {
  content: ""; position: absolute; left: 0; right: 0; bottom: -1px; height: 2px; background: var(--bg);
}
.tab-label { overflow: hidden; text-overflow: ellipsis; }
.tab-close {
  font-size: 11px; color: var(--text-dim); border-radius: 4px; padding: 0 3px;
  line-height: 1.2; opacity: 0.65;
}
.tab-close:hover { background: rgba(251, 113, 133, 0.2); color: var(--rose); opacity: 1; }
.tabbar-right { display: flex; align-items: center; gap: 7px; flex-shrink: 0; }

/* Slim Obsidian Left Ribbon */
.ribbon {
  grid-column: 1; grid-row: 2;
  background: var(--bg-sidebar); border-right: 1px solid var(--border);
  display: flex; flex-direction: column; align-items: center;
  padding: 8px 0; gap: 3px; z-index: 30;
}
.rib-btn {
  width: 34px; height: 34px; border-radius: 8px;
  border: 1px solid transparent; background: transparent; color: var(--text-muted);
  display: grid; place-items: center; cursor: pointer; position: relative;
  transition: all 0.13s;
}
.rib-btn svg { width: 17px; height: 17px; stroke-width: 1.8; }
.rib-btn:hover { background: var(--bg-hover); color: var(--text); }
.rib-btn.active { background: var(--accent-soft); color: var(--accent-hi); border-color: rgba(157, 116, 255, 0.30); }
.rib-badge {
  position: absolute; top: 2px; right: 2px; min-width: 13px; height: 13px; padding: 0 3px;
  border-radius: 99px; font-size: 8.5px; font-weight: 700; display: grid; place-items: center;
  background: var(--rose); color: #fff;
}
.rib-sep { width: 22px; height: 1px; background: var(--border); margin: 4px 0; }
.rib-spacer { flex: 1; }

/* Left Vault Sidebar (Files | Bookmarks | Tags) */
.left-pane {
  grid-column: 2; grid-row: 2;
  width: 252px; background: var(--bg-sidebar); border-right: 1px solid var(--border);
  display: flex; flex-direction: column; overflow: hidden;
  transition: width 0.18s ease, opacity 0.15s ease;
}
.left-pane.collapsed { width: 0; border-right: none; opacity: 0; pointer-events: none; }
.pane-tabs {
  display: grid; grid-template-columns: repeat(3, 1fr);
  padding: 6px 8px; gap: 4px; border-bottom: 1px solid var(--border);
}
.pane-tab {
  padding: 5px 4px; border-radius: 6px; border: none; background: transparent;
  color: var(--text-muted); font-size: 11px; font-weight: 600; cursor: pointer;
  transition: all 0.12s;
}
.pane-tab:hover { color: var(--text); background: var(--bg-hover); }
.pane-tab.active { background: var(--accent-soft); color: var(--accent-hi); }
.pane-search { padding: 8px 9px; border-bottom: 1px solid var(--border); }
.pane-body { flex: 1; overflow-y: auto; padding: 6px 7px 14px; }

.tree-dir {
  font-size: 10.5px; font-weight: 700; letter-spacing: 0.04em; color: var(--text-dim);
  padding: 8px 6px 3px; display: flex; align-items: center; justify-content: space-between;
  cursor: pointer; user-select: none;
}
.tree-dir:hover { color: var(--text-muted); }
.tree-row {
  display: flex; align-items: center; justify-content: space-between; gap: 6px;
  padding: 4.5px 7px; border-radius: 6px; cursor: pointer;
  font-family: var(--font-mono); font-size: 11.5px; color: var(--text-muted);
  transition: background 0.1s, color 0.1s;
}
.tree-row:hover { background: var(--bg-hover); color: var(--text); }
.tree-row.active { background: var(--accent-soft); color: var(--accent-hi); font-weight: 600; }
.tree-left { display: flex; align-items: center; gap: 6px; min-width: 0; }
.tree-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.tree-star {
  opacity: 0; font-size: 11px; color: var(--text-dim); padding: 0 3px; border: none; background: none; cursor: pointer;
}
.tree-row:hover .tree-star, .tree-star.starred { opacity: 1; }
.tree-star.starred { color: var(--amber); }

/* Center Workspace Stage */
.center-pane {
  grid-column: 3; grid-row: 2;
  position: relative; overflow: hidden; background: var(--bg);
}
.view { display: none; position: absolute; inset: 0; overflow: auto; }
.view.active { display: block; }
#view-graph.active { overflow: hidden; }

/* Right Obsidian Inspector Sidebar (Local Graph | Links | Outline) */
.right-pane {
  grid-column: 4; grid-row: 2;
  width: 316px; background: var(--bg-sidebar); border-left: 1px solid var(--border);
  display: flex; flex-direction: column; overflow: hidden;
  transition: width 0.18s ease, opacity 0.15s ease;
}
.right-pane.collapsed { width: 0; border-left: none; opacity: 0; pointer-events: none; }
.local-graph-box {
  position: relative; margin: 10px; border-radius: 10px; overflow: hidden;
  background: var(--bg); border: 1px solid var(--border); height: 224px;
}
#localGraphCanvas { width: 100%; height: 100%; display: block; cursor: pointer; }
.lg-hud {
  position: absolute; top: 7px; left: 8px; right: 8px;
  display: flex; align-items: center; justify-content: space-between; pointer-events: none;
}
.lg-pill {
  pointer-events: auto; font-size: 10px; font-weight: 700; padding: 2px 7px; border-radius: 99px;
  background: var(--bg-glass); border: 1px solid var(--border); color: var(--text-muted);
}
.insp-sec { padding: 10px 12px; border-bottom: 1px solid var(--border); }
.insp-sec-title {
  font-size: 10.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.07em;
  color: var(--text-dim); margin-bottom: 8px; display: flex; justify-content: space-between; align-items: center;
}
.link-row {
  display: flex; align-items: center; justify-content: space-between; gap: 8px;
  padding: 5px 8px; border-radius: 6px; cursor: pointer;
  font-family: var(--font-mono); font-size: 11px; color: var(--text-muted);
  transition: background 0.11s, color 0.11s;
}
.link-row:hover { background: var(--bg-hover); color: var(--text); }

/* Bottom Obsidian Status Bar */
.statusbar {
  grid-column: 1 / 5; grid-row: 3;
  background: var(--bg-sidebar); border-top: 1px solid var(--border);
  display: flex; align-items: center; justify-content: space-between;
  padding: 0 12px; font-size: 11px; color: var(--text-dim);
  font-variant-numeric: tabular-nums;
}
.status-group { display: flex; align-items: center; gap: 14px; }

/* Pills, Buttons, Inputs */
.pill {
  display: inline-flex; align-items: center; gap: 5px;
  padding: 2.5px 8px; border-radius: 99px; font-size: 11px; font-weight: 600;
  border: 1px solid var(--border); background: var(--bg-card); color: var(--text-muted);
  font-variant-numeric: tabular-nums; white-space: nowrap;
}
.pill-accent { color: var(--accent-hi); border-color: rgba(157,116,255,0.34); background: var(--accent-soft); }
.pill-good { color: var(--emerald); border-color: rgba(52,211,153,0.32); background: var(--emerald-soft); }
.pill-warn { color: var(--amber); border-color: rgba(251,191,36,0.32); background: var(--amber-soft); }
.pill-bad { color: var(--rose); border-color: rgba(251,113,133,0.35); background: var(--rose-soft); }
.pill-btn { cursor: pointer; transition: all 0.13s; }
.pill-btn:hover { border-color: var(--border-strong); background: var(--bg-hover); }

.btn {
  display: inline-flex; align-items: center; gap: 5px; padding: 6px 11px; border-radius: 7px;
  border: 1px solid var(--border); background: var(--bg-card); color: var(--text);
  font-family: inherit; font-size: 12px; font-weight: 500; cursor: pointer;
  transition: all 0.13s; white-space: nowrap;
}
.btn:hover { border-color: var(--border-strong); background: var(--bg-hover); }
.btn-primary { background: var(--accent); border-color: transparent; color: #fff; font-weight: 600; box-shadow: 0 4px 14px var(--accent-glow); }
.btn-primary:hover { filter: brightness(1.09); background: var(--accent); }
.btn-sm { padding: 3.5px 8px; font-size: 11px; border-radius: 6px; }
.btn-ghost { background: transparent; border-color: transparent; color: var(--text-muted); }
.btn-ghost:hover { background: var(--bg-hover); color: var(--text); }
.kbd {
  font-family: var(--font-mono); font-size: 10px; padding: 1px 5px; border-radius: 4px;
  border: 1px solid var(--border-strong); color: var(--text-dim); background: var(--bg);
}
.input, .select {
  background: var(--bg); border: 1px solid var(--border-strong); border-radius: 7px;
  color: var(--text); padding: 7px 10px; font-family: inherit; font-size: 12.5px; outline: none;
}
.input:focus, .select:focus { border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-soft); }
.input-mono { font-family: var(--font-mono); font-size: 12px; }
.dot { width: 7px; height: 7px; border-radius: 99px; display: inline-block; flex-shrink: 0; }

/* Graph Stage & Obsidian Physics Gear Panel */
.graph-wrap {
  position: relative; width: 100%; height: 100%;
  background:
    radial-gradient(circle at 25% 20%, rgba(157, 116, 255, 0.08), transparent 46%),
    radial-gradient(circle at 78% 82%, rgba(88, 153, 255, 0.06), transparent 44%),
    radial-gradient(var(--grid-dot) 1px, transparent 1px);
  background-size: 100% 100%, 100% 100%, 24px 24px;
}
#graphCanvas { width: 100%; height: 100%; display: block; cursor: grab; }
#graphCanvas:active { cursor: grabbing; }

.hud {
  position: absolute; z-index: 20; background: var(--bg-glass);
  backdrop-filter: blur(14px); -webkit-backdrop-filter: blur(14px);
  border: 1px solid var(--border); border-radius: 10px; box-shadow: var(--shadow);
}
.hud-top-left { top: 12px; left: 12px; display: flex; align-items: center; gap: 7px; padding: 5px 7px; flex-wrap: wrap; max-width: calc(100% - 76px); }
.hud-top-right { top: 12px; right: 12px; padding: 4px; }
.seg { display: inline-flex; padding: 2px; border-radius: 7px; background: rgba(0, 0, 0, 0.25); border: 1px solid var(--border); }
[data-theme="light"] .seg { background: rgba(17, 18, 22, 0.05); }
.seg-btn {
  padding: 4px 9px; border-radius: 5px; border: none; background: transparent;
  color: var(--text-muted); font-family: inherit; font-size: 11px; font-weight: 600;
  cursor: pointer; transition: all 0.13s; white-space: nowrap;
}
.seg-btn:hover { color: var(--text); }
.seg-btn.active { background: var(--accent); color: #fff; box-shadow: 0 2px 8px var(--accent-glow); }
.hud-sep { width: 1px; height: 18px; background: var(--border); }

/* Obsidian Physics & Display Settings Floating Panel */
.physics-panel {
  position: absolute; top: 54px; right: 12px; width: 256px; z-index: 26;
  padding: 12px 14px; display: none; flex-direction: column; gap: 10px;
}
.physics-panel.open { display: flex; }
.slider-row { display: flex; flex-direction: column; gap: 3px; font-size: 11px; color: var(--text-muted); }
.slider-head { display: flex; justify-content: space-between; font-variant-numeric: tabular-nums; }
.slider-row input[type="range"] { width: 100%; accent-color: var(--accent); cursor: pointer; }

.hud-bottom-left { bottom: 12px; left: 12px; padding: 7px; display: flex; flex-direction: column; gap: 6px; }
#minimap { width: 158px; height: 96px; border-radius: 6px; background: rgba(0,0,0,0.32); border: 1px solid var(--border); display: block; }
[data-theme="light"] #minimap { background: rgba(17,18,22,0.04); }
.legend-row { display: flex; flex-wrap: wrap; gap: 6px; max-width: 160px; font-size: 10px; color: var(--text-muted); }
.legend-item { display: inline-flex; align-items: center; gap: 4px; }
.hud-bottom-right { bottom: 12px; right: 12px; display: flex; align-items: center; gap: 5px; padding: 5px 7px; }

.trace-banner {
  position: absolute; top: 62px; left: 12px; z-index: 21;
  display: none; align-items: center; gap: 10px; padding: 6px 12px; border-radius: 9px;
  background: var(--accent-soft); border: 1px solid rgba(157,116,255,0.45); color: var(--text);
  backdrop-filter: blur(12px); font-size: 12px;
}
.trace-banner.show { display: flex; }

/* Obsidian File Note & Code Document View */
.doc-page { max-width: 960px; margin: 0 auto; padding: 24px 30px 56px; display: flex; flex-direction: column; gap: 16px; }
.doc-crumb { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; font-size: 12px; color: var(--text-dim); }
.doc-h1 { font-family: var(--font-mono); font-size: 24px; font-weight: 800; letter-spacing: -0.025em; margin: 2px 0 0; word-break: break-all; }
.frontmatter {
  display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 8px;
  padding: 11px 14px; border-radius: 10px; background: var(--bg-card); border: 1px solid var(--border);
}
@media (max-width: 900px) { .frontmatter { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
.fm-cell { font-size: 10.5px; color: var(--text-dim); }
.fm-cell b { display: block; font-size: 13px; color: var(--text); margin-top: 2px; font-variant-numeric: tabular-nums; }

.lore-card {
  border-radius: 10px; border: 1px solid rgba(157, 116, 255, 0.30);
  background: linear-gradient(180deg, rgba(157, 116, 255, 0.08), var(--bg-card));
  padding: 13px 15px; display: flex; flex-direction: column; gap: 8px;
}
.lore-textarea {
  width: 100%; min-height: 76px; resize: vertical;
  background: rgba(0, 0, 0, 0.22); border: 1px solid var(--border); border-radius: 7px;
  color: var(--text); font-family: var(--font-sans); font-size: 12.5px; line-height: 1.55;
  padding: 9px 11px; outline: none;
}
[data-theme="light"] .lore-textarea { background: rgba(255, 255, 255, 0.85); }
.lore-textarea:focus { border-color: var(--accent); }

/* Sub-View Common Shell */
.page { max-width: 1180px; margin: 0 auto; padding: 22px 26px 46px; display: flex; flex-direction: column; gap: 16px; }
.page-head { display: flex; align-items: flex-end; justify-content: space-between; gap: 14px; flex-wrap: wrap; }
.page-title { font-size: 20px; font-weight: 700; letter-spacing: -0.025em; margin: 0; }
.page-sub { color: var(--text-muted); font-size: 12.5px; margin-top: 3px; }
.card { background: var(--bg-card); border: 1px solid var(--border); border-radius: 11px; padding: 15px; }
.card-title {
  font-size: 10.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.08em;
  color: var(--text-dim); margin: 0 0 10px; display: flex; align-items: center; justify-content: space-between; gap: 8px;
}
.grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
.grid-3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
.grid-4 { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }
@media (max-width: 960px) { .grid-2, .grid-3, .grid-4 { grid-template-columns: 1fr; } }

pre.code {
  margin: 0; padding: 12px 14px; border-radius: 9px;
  background: #0d0e13; border: 1px solid var(--border);
  font-family: var(--font-mono); font-size: 11.8px; line-height: 1.56;
  overflow: auto; max-height: 440px; color: #dde2f0; white-space: pre;
}
[data-theme="light"] pre.code { background: #f8f8fc; color: #1e2030; }
.tok-kw { color: #c4b5fd; font-weight: 600; }
.tok-str { color: #86efac; }
.tok-com { color: #676d85; font-style: italic; }
.tok-num { color: #fbbf24; }
.tok-fn { color: #7dd3fc; }
[data-theme="light"] .tok-kw { color: #6d28d9; }
[data-theme="light"] .tok-str { color: #15803d; }
[data-theme="light"] .tok-com { color: #64748b; }
[data-theme="light"] .tok-num { color: #b45309; }
[data-theme="light"] .tok-fn { color: #0369a1; }

.chip-list { display: flex; flex-wrap: wrap; gap: 6px; }
.chip {
  display: inline-flex; align-items: center; gap: 5px; padding: 3px 8px; border-radius: 6px;
  background: var(--bg); border: 1px solid var(--border);
  font-family: var(--font-mono); font-size: 11px; color: var(--text-muted);
  cursor: pointer; transition: all 0.12s;
}
.chip:hover { border-color: var(--accent); color: var(--text); }
.chip-wiki { border-color: rgba(157,116,255,0.42); color: var(--accent-hi); background: var(--accent-soft); }
.chip-hop1 { border-color: rgba(251,191,36,0.4); color: var(--amber); background: var(--amber-soft); }
.chip-test { border-color: rgba(52,211,153,0.4); color: var(--emerald); background: var(--emerald-soft); }
.chip-cycle { border-color: rgba(251,113,133,0.45); color: var(--rose); background: var(--rose-soft); }

.table { width: 100%; border-collapse: collapse; font-size: 12px; }
.table th { text-align: left; padding: 8px 10px; font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: var(--text-dim); border-bottom: 1px solid var(--border); }
.table td { padding: 8.5px 10px; border-bottom: 1px solid var(--border); vertical-align: middle; font-variant-numeric: tabular-nums; }
.table tr.click-row { cursor: pointer; transition: background 0.1s; }
.table tr.click-row:hover { background: var(--bg-hover); }

/* Health & Pack helpers */
.health-hero { display: grid; grid-template-columns: 200px 1fr; gap: 18px; align-items: center; }
.gauge-box { display: flex; flex-direction: column; align-items: center; justify-content: center; position: relative; }
.gauge-center { position: absolute; display: flex; flex-direction: column; align-items: center; }
.gauge-score { font-size: 34px; font-weight: 800; letter-spacing: -0.04em; font-variant-numeric: tabular-nums; }
.bar-track { width: 112px; height: 7px; border-radius: 99px; background: rgba(152,158,176,0.18); overflow: hidden; display: inline-block; vertical-align: middle; }
.bar-fill { display: block; height: 100%; border-radius: 99px; }
.pack-grid { display: grid; grid-template-columns: 256px 1fr; gap: 14px; align-items: start; }
.pack-picker { max-height: 52vh; overflow-y: auto; display: flex; flex-direction: column; gap: 2px; }
.pack-file-row { display: flex; align-items: center; gap: 7px; padding: 4px 6px; border-radius: 6px; font-family: var(--font-mono); font-size: 11px; color: var(--text-muted); cursor: pointer; }
.pack-file-row:hover { background: var(--bg-hover); color: var(--text); }
.flow-chain { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; padding: 8px 0; }
.flow-node { padding: 7px 11px; border-radius: 8px; border: 1px solid var(--border-strong); background: var(--bg); font-family: var(--font-mono); font-size: 12px; font-weight: 600; cursor: pointer; }
.flow-node.src { border-color: var(--emerald); background: var(--emerald-soft); color: var(--emerald); }
.flow-node.dst { border-color: var(--amber); background: var(--amber-soft); color: var(--amber); }
.flow-arrow { display: inline-flex; flex-direction: column; align-items: center; color: var(--text-dim); font-size: 10px; font-family: var(--font-mono); }
.step-card { display: grid; grid-template-columns: 34px 1fr auto; gap: 12px; align-items: center; padding: 11px 13px; border-radius: 9px; background: var(--bg); border: 1px solid var(--border); cursor: pointer; }
.step-card:hover { border-color: var(--accent); }
.step-num { width: 30px; height: 30px; border-radius: 8px; display: grid; place-items: center; background: var(--accent-soft); color: var(--accent-hi); font-weight: 800; }

/* Obsidian Hover Page Preview Popover */
.hover-preview {
  position: fixed; z-index: 95; width: 390px; max-height: 330px; overflow: hidden;
  display: none; flex-direction: column; gap: 8px; padding: 12px 14px;
  border-radius: 11px; background: var(--bg-elev); border: 1px solid rgba(157,116,255,0.42);
  box-shadow: var(--shadow); pointer-events: none;
}
.hover-preview.show { display: flex; }

/* Quick Switcher & Guide Modals */
.modal-bg {
  position: fixed; inset: 0; background: rgba(7, 8, 12, 0.72);
  backdrop-filter: blur(6px); z-index: 100;
  display: none; align-items: flex-start; justify-content: center; padding-top: 11vh;
}
.modal-bg.open { display: flex; }
.palette { width: min(620px, 92vw); background: var(--bg-elev); border: 1px solid var(--border-strong); border-radius: 13px; box-shadow: var(--shadow); overflow: hidden; }
.palette-input { width: 100%; padding: 13px 16px; border: none; border-bottom: 1px solid var(--border); background: transparent; color: var(--text); font-size: 14px; outline: none; font-family: inherit; }
.palette-list { max-height: 360px; overflow-y: auto; padding: 6px; }
.palette-item { display: flex; align-items: center; justify-content: space-between; padding: 8.5px 12px; border-radius: 7px; cursor: pointer; }
.palette-item:hover, .palette-item.active { background: var(--accent-soft); }

.toast {
  position: fixed; bottom: 34px; left: 50%; transform: translateX(-50%) translateY(16px);
  background: var(--bg-elev); color: var(--text); border: 1px solid rgba(157,116,255,0.4);
  padding: 8px 15px; border-radius: 99px; font-size: 12px; font-weight: 600;
  box-shadow: var(--shadow); opacity: 0; pointer-events: none; transition: all 0.2s; z-index: 120;
}
.toast.show { opacity: 1; transform: translateX(-50%) translateY(0); }
</style>
</head>
<body>
<div class="vault-shell">
  <!-- TOP-LEFT GEM -->
  <div class="ribbon-top" title="codelore — Obsidian for Codebases">
    <div class="brand-gem">
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2.2">
        <polygon points="12 2 20 8 17 21 7 21 4 8 12 2"/>
      </svg>
    </div>
  </div>

  <!-- TOP OBSIDIAN TAB BAR -->
  <header class="tabbar">
    <div class="tabs-scroll" id="tabBar"></div>
    <div class="tabbar-right">
      <button class="pill pill-good pill-btn" id="healthPill" title="Open Architecture Health & Behavioral Audit">Health --</button>
      <button class="btn btn-sm" id="btnQuickSwitch" title="Quick Switcher (Ctrl+O / Ctrl+K)"><span>Quick Switch</span><span class="kbd">Ctrl+K</span></button>
      <button class="btn btn-sm btn-primary" id="btnRescan">Rescan</button>
    </div>
  </header>

  <!-- LEFT SLIM OBSIDIAN RIBBON -->
  <nav class="ribbon" aria-label="Vault Ribbon">
    <button class="rib-btn active" data-open-view="graph" title="Global Graph & Treemap (G)">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><circle cx="5" cy="6" r="2.5"/><circle cx="19" cy="6" r="2.5"/><circle cx="12" cy="18" r="2.5"/><path d="M7.2 7.4L10.6 15.8M16.8 7.4L13.4 15.8M7.5 6h9"/></svg>
    </button>
    <button class="rib-btn" data-open-view="wiki" title="Living DeepWiki & Start Here">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v18H6.5A2.5 2.5 0 0 1 4 18.5v-13z"/><path d="M8 7h8M8 11h8M8 15h5"/></svg>
    </button>
    <button class="rib-btn" data-open-view="search" title="Ask Codebase & Hybrid Search">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.6-3.6"/></svg>
    </button>
    <button class="rib-btn" data-open-view="trace" title="Execution Flow & Call-Path Tracer">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><circle cx="5" cy="12" r="2.5"/><circle cx="19" cy="6" r="2.5"/><circle cx="19" cy="18" r="2.5"/><path d="M7.5 11.2L16.5 6.8M7.5 12.8L16.5 17.2"/></svg>
    </button>
    <button class="rib-btn" data-open-view="health" title="Architecture Health, Hotspots & Temporal Coupling">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M12 3l8 4v5c0 5-3.4 8.7-8 10-4.6-1.3-8-5-8-10V7l8-4z"/><path d="M8.5 12.5l2.3 2.3 4.8-5"/></svg>
      <span class="rib-badge" id="healthBadge" style="display:none">0</span>
    </button>
    <button class="rib-btn" data-open-view="pack" title="Interactive Context Packer + Secret Shield">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M4 7l8-4 8 4-8 4-8-4z"/><path d="M4 12l8 4 8-4"/><path d="M4 17l8 4 8-4"/></svg>
    </button>
    <button class="rib-btn" data-open-view="mcp" title="14-Tool MCP Connect & Git PR Diff">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><rect x="3" y="4" width="18" height="16" rx="2.5"/><path d="M7 9l3 3-3 3M13 15h4"/></svg>
    </button>

    <div class="rib-spacer"></div>
    <div class="rib-sep"></div>
    <button class="rib-btn" id="btnToggleLeft" title="Toggle Left Vault Sidebar (B)">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16"/></svg>
    </button>
    <button class="rib-btn" id="btnToggleRight" title="Toggle Right Local Graph & Backlinks (I)">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M15 4v16"/></svg>
    </button>
    <button class="rib-btn" id="btnTheme" title="Toggle Dark / Light Vault Theme">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>
    </button>
    <button class="rib-btn" id="btnGuide" title="Obsidian Vault Shortcuts & Guide (?)">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 0 1 5 .8c0 1.7-2.5 2.2-2.5 3.7M12 17h.01"/></svg>
    </button>
  </nav>

  <!-- LEFT VAULT SIDEBAR (Files | Bookmarks | Tags) -->
  <aside class="left-pane" id="leftPane">
    <div class="pane-tabs">
      <button class="pane-tab active" data-ltab="files">Files</button>
      <button class="pane-tab" data-ltab="bookmarks">★ Pins</button>
      <button class="pane-tab" data-ltab="tags"># Tags</button>
    </div>
    <div class="pane-search">
      <input class="input" id="vaultFilter" style="width:100%;padding:5.5px 9px;font-size:12px" placeholder="Filter vault files or #tags..." />
    </div>
    <div class="pane-body" id="leftPaneBody"></div>
  </aside>

  <!-- CENTER MULTI-TAB WORKSPACE -->
  <main class="center-pane">
    <!-- 1. GLOBAL GRAPH VIEW (Obsidian Graph + Physics Gear + Treemap + Layered + Radial) -->
    <section id="view-graph" class="view active">
      <div class="graph-wrap">
        <canvas id="graphCanvas"></canvas>

        <div class="hud hud-top-left">
          <div class="seg" role="group" aria-label="Graph Layout">
            <button class="seg-btn active" data-layout="constellation" title="Obsidian Force Constellation (1)">Constellation</button>
            <button class="seg-btn" data-layout="layered" title="Architectural Tiers (2)">Layered</button>
            <button class="seg-btn" data-layout="radial" title="Radial Blast Rings (3)">Radial</button>
            <button class="seg-btn" data-layout="treemap" title="CodeScene Hotspot Treemap (4)">Treemap</button>
          </div>
          <div class="hud-sep"></div>
          <div class="seg" role="group" aria-label="Semantic Overlay">
            <button class="seg-btn active" data-overlay="language">Language</button>
            <button class="seg-btn" data-overlay="hotspots">Hotspots</button>
            <button class="seg-btn" data-overlay="cycles">Cycles</button>
            <button class="seg-btn" data-overlay="coupling">Coupling</button>
            <button class="seg-btn" data-overlay="orphans">Orphans</button>
          </div>
        </div>

        <!-- Obsidian Display & Forces Gear Toggle -->
        <div class="hud hud-top-right">
          <button class="btn btn-sm btn-ghost" id="btnPhysicsGear" title="Graph Display & Physics Controls">⚙ Forces</button>
        </div>

        <div class="hud physics-panel" id="physicsPanel">
          <div style="display:flex;justify-content:space-between;align-items:center">
            <strong style="font-size:11.5px;text-transform:uppercase;letter-spacing:0.06em;color:var(--text-dim)">Display &amp; Forces</strong>
            <button class="btn btn-sm btn-ghost" id="btnClosePhysics">✕</button>
          </div>
          <div class="slider-row">
            <div class="slider-head"><span>Repel Force</span><span id="valRepel">3000</span></div>
            <input type="range" id="slRepel" min="1000" max="6500" step="250" value="3000" />
          </div>
          <div class="slider-row">
            <div class="slider-head"><span>Link Distance</span><span id="valLink">150</span></div>
            <input type="range" id="slLink" min="70" max="280" step="10" value="150" />
          </div>
          <div class="slider-row">
            <div class="slider-head"><span>Text Fade Threshold</span><span id="valFade">0.46</span></div>
            <input type="range" id="slFade" min="0.2" max="1.2" step="0.06" value="0.46" />
          </div>
          <div style="display:flex;justify-content:space-between;font-size:11.5px;color:var(--text-muted)">
            <label style="cursor:pointer"><input type="checkbox" id="toggleTests" checked /> Show Tests</label>
            <label style="cursor:pointer"><input type="checkbox" id="toggleArrows" checked /> Arrows</label>
          </div>
          <button class="btn btn-sm btn-primary" id="btnTimeLapse" style="justify-content:center">▶ Time-Lapse Animate</button>
        </div>

        <div class="trace-banner" id="traceBanner">
          <span id="traceBannerText">Isolated flow active</span>
          <button class="btn btn-sm" id="btnClearTrace">Clear</button>
        </div>

        <div class="hud hud-bottom-left" id="minimapHud">
          <canvas id="minimap" width="158" height="96"></canvas>
          <div class="legend-row" id="graphLegend"></div>
        </div>

        <div class="hud hud-bottom-right">
          <button class="btn btn-sm btn-ghost" id="btnZoomOut">-</button>
          <span style="font-family:var(--font-mono);font-size:11px;color:var(--text-muted);min-width:36px;text-align:center" id="zoomLabel">100%</span>
          <button class="btn btn-sm btn-ghost" id="btnZoomIn">+</button>
          <button class="btn btn-sm" id="btnFit">Fit</button>
          <div class="hud-sep"></div>
          <button class="btn btn-sm" id="btnExportPng">PNG</button>
          <button class="btn btn-sm" id="btnCopyMermaid">Mermaid</button>
        </div>
      </div>
    </section>

    <!-- 2. OBSIDIAN FILE NOTE & CODE DOCUMENT VIEW -->
    <section id="view-file" class="view">
      <div class="doc-page" id="fileDocBody"></div>
    </section>

    <!-- 3. LIVING DEEPWIKI VIEW -->
    <section id="view-wiki" class="view">
      <div class="page" id="wikiBody"></div>
    </section>

    <!-- 4. ASK CODEBASE & HYBRID SEARCH VIEW -->
    <section id="view-search" class="view">
      <div class="page">
        <div class="page-head">
          <div>
            <h1 class="page-title">Ask Codebase &amp; Hybrid Search</h1>
            <div class="page-sub">Instant zero-LLM grounded answers combining BM25F, SymbolIndex, Polyglot PageRank &amp; cAST chunks</div>
          </div>
          <span class="pill pill-accent" id="searchMeta">Ready</span>
        </div>
        <div style="display:flex;gap:10px">
          <input class="input" id="searchInput" style="flex:1" placeholder="Ask anything or search a symbol (e.g. 'how does fuzzy patch alignment work?')..." />
          <button class="btn btn-primary" id="btnRunSearch">Ask / Search</button>
        </div>
        <div class="chip-list" id="searchSuggestions"></div>
        <div id="askSummaryBox"></div>
        <div id="searchResults" style="display:flex;flex-direction:column;gap:12px"></div>
      </div>
    </section>

    <!-- 5. EXECUTION FLOW TRACER VIEW -->
    <section id="view-trace" class="view">
      <div class="page">
        <div class="page-head">
          <div>
            <h1 class="page-title">Execution Flow &amp; Call-Path Tracer</h1>
            <div class="page-sub">Trace shortest call/import chains between any two files or symbols — or map a full downstream call tree</div>
          </div>
          <div style="display:flex;gap:8px">
            <button class="btn" id="btnTraceIsolate" disabled>Isolate on Graph</button>
            <button class="btn" id="btnTraceMermaid" disabled>Copy Mermaid</button>
          </div>
        </div>
        <div class="card">
          <div style="display:grid;grid-template-columns:1fr 1fr 110px auto;gap:10px;align-items:end">
            <div><div style="font-size:11px;color:var(--text-muted);margin-bottom:4px">Source</div><input class="input input-mono" id="traceSrc" list="fileDatalist" style="width:100%" placeholder="e.g. codelore/__main__.py" /></div>
            <div><div style="font-size:11px;color:var(--text-muted);margin-bottom:4px">Target (optional)</div><input class="input input-mono" id="traceDst" list="fileDatalist" style="width:100%" placeholder="e.g. codelore/ast_engine.py" /></div>
            <div><div style="font-size:11px;color:var(--text-muted);margin-bottom:4px">Max Hops</div><select class="select" id="traceDepth" style="width:100%"><option value="3">3 hops</option><option value="5" selected>5 hops</option><option value="8">8 hops</option></select></div>
            <button class="btn btn-primary" id="btnRunTrace">Trace Flow</button>
          </div>
          <datalist id="fileDatalist"></datalist>
        </div>
        <div id="traceOutput"></div>
      </div>
    </section>

    <!-- 6. HEALTH & CODESCENE BEHAVIORAL RISK VIEW -->
    <section id="view-health" class="view">
      <div class="page" id="healthBody"></div>
    </section>

    <!-- 7. INTERACTIVE SMART CONTEXT PACKER VIEW -->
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
          <div style="display:flex;align-items:center;gap:7px;flex-wrap:wrap;margin-bottom:10px">
            <span style="font-size:10.5px;font-weight:700;color:var(--text-dim);text-transform:uppercase">Recipes:</span>
            <button class="btn btn-sm" data-recipe="auto">Auto PageRank Core</button>
            <button class="btn btn-sm" data-recipe="bookmarks">★ Bookmarked Files</button>
            <button class="btn btn-sm" data-recipe="hotspots">Top 5 Risky Hotspots</button>
            <button class="btn btn-sm" data-recipe="clear">Clear Picks</button>
          </div>
          <div style="display:grid;grid-template-columns:1fr 124px 96px 140px auto;gap:10px;align-items:end">
            <div><div style="font-size:11px;color:var(--text-muted);margin-bottom:4px">Focus Query</div><input class="input" id="packQuery" style="width:100%" placeholder="Optional query (or check files below)" /></div>
            <div><div style="font-size:11px;color:var(--text-muted);margin-bottom:4px">Token Budget</div><input class="input input-mono" id="packBudget" type="number" value="8000" step="1000" style="width:100%" /></div>
            <div><div style="font-size:11px;color:var(--text-muted);margin-bottom:4px">Max Files</div><input class="input input-mono" id="packTop" type="number" value="8" style="width:100%" /></div>
            <div><div style="font-size:11px;color:var(--text-muted);margin-bottom:4px">Format</div><select class="select" id="packFmt" style="width:100%"><option value="xml">XML (Claude)</option><option value="md">Markdown</option><option value="json">JSON</option></select></div>
            <button class="btn btn-primary" id="btnRunPack">Generate</button>
          </div>
          <div style="margin-top:10px;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px">
            <label style="font-size:12px;color:var(--text-muted);cursor:pointer"><input type="checkbox" id="packRedact" checked /> Auto-redact API keys, tokens &amp; private keys</label>
            <div style="display:flex;gap:8px" id="packMetrics"></div>
          </div>
        </div>
        <div class="pack-grid">
          <div class="card" style="padding:11px"><div class="card-title"><span>Pick Files</span><span class="pill" id="packPickCount">auto</span></div><div class="pack-picker" id="packFilePicker"></div></div>
          <pre class="code" id="packOutput" style="max-height:56vh">Generating bundle...</pre>
        </div>
      </div>
    </section>

    <!-- 8. MCP CONNECT (14 TOOLS) & GIT DIFF VIEW -->
    <section id="view-mcp" class="view">
      <div class="page">
        <div class="page-head">
          <div><h1 class="page-title">MCP Connect Studio &amp; Git PR Impact</h1><div class="page-sub">Wire codelore's 14 zero-dep MCP tools into Claude Code, Cursor, Codex, Windsurf, or Antigravity</div></div>
          <span class="pill pill-accent" id="mcpToolCount">14 MCP tools</span>
        </div>
        <div class="grid-2">
          <div class="card">
            <div class="card-title"><span>1-Click Agent Setup</span></div>
            <div style="display:flex;gap:7px;flex-wrap:wrap;margin-bottom:10px">
              <select class="select" id="mcpClient"><option value="claude">Claude Code (.mcp.json)</option><option value="cursor">Cursor (.cursor/mcp.json)</option><option value="codex">Codex (config.toml)</option><option value="windsurf">Windsurf</option><option value="antigravity">Antigravity</option></select>
              <label style="display:inline-flex;align-items:center;gap:5px;font-size:12px;color:var(--text-muted)"><input type="checkbox" id="mcpUsePython" /> Absolute python</label>
              <button class="btn btn-sm" id="btnCopyMcp">Copy</button>
              <button class="btn btn-sm btn-primary" id="btnWriteMcp">Write</button>
            </div>
            <pre class="code" id="mcpConfigOut" style="max-height:220px"></pre>
          </div>
          <div class="card">
            <div class="card-title"><span>Live Git Diff &amp; PR Blast Radius</span><button class="btn btn-sm" id="btnRefreshDiff">Refresh</button></div>
            <div id="diffPanel" style="display:flex;flex-direction:column;gap:9px"></div>
          </div>
        </div>
        <div class="card">
          <div class="card-title"><span>Live 14-Tool MCP Playground (Auto-Preset Args)</span><span class="pill" id="mcpLatPill">idle</span></div>
          <div style="display:grid;grid-template-columns:230px 1fr auto;gap:10px;margin-bottom:8px">
            <select class="select input-mono" id="mcpToolSelect"></select>
            <input class="input input-mono" id="mcpToolArgs" value="{}" />
            <button class="btn btn-primary" id="btnCallMcp">Invoke Tool</button>
          </div>
          <div id="mcpToolDesc" style="font-size:11.5px;color:var(--text-muted);margin-bottom:8px"></div>
          <pre class="code" id="mcpCallOut" style="max-height:300px">Select any tool to run live against this vault.</pre>
        </div>
      </div>
    </section>
  </main>

  <!-- RIGHT OBSIDIAN INSPECTOR SIDEBAR (Local Graph + Backlinks + Outgoing + Outline) -->
  <aside class="right-pane" id="rightPane">
    <div class="pane-tabs">
      <button class="pane-tab active" data-rtab="links">Local Graph &amp; Links</button>
      <button class="pane-tab" data-rtab="outline">Outline</button>
      <button class="pane-tab" data-rtab="backlinks">Backlinks</button>
    </div>

    <!-- Live Local Graph (Obsidian's #1 daily feature!) -->
    <div class="local-graph-box" id="localGraphBox">
      <canvas id="localGraphCanvas"></canvas>
      <div class="lg-hud">
        <span class="lg-pill" id="lgTitle">Local Graph</span>
        <span class="lg-pill">Depth <select id="lgDepth" style="background:transparent;border:none;color:var(--accent-hi);font-weight:700;outline:none;cursor:pointer"><option value="1" selected>1</option><option value="2">2</option><option value="3">3</option></select></span>
      </div>
    </div>

    <div class="pane-body" id="rightPaneBody" style="padding:0 0 14px"></div>
  </aside>

  <!-- BOTTOM OBSIDIAN STATUS BAR -->
  <footer class="statusbar">
    <div class="status-group">
      <span id="sbVault">codelore vault</span>
      <span id="sbStats">0 files · 0 links · 0 symbols</span>
      <span id="sbNotes">0 lore notes · 0 ★ pins</span>
    </div>
    <div class="status-group">
      <span id="sbActive">Global Graph</span>
      <span id="sbScan">0 ms</span>
    </div>
  </footer>
</div>

<!-- OBSIDIAN HOVER PAGE PREVIEW POPOVER -->
<div class="hover-preview" id="hoverPreview">
  <div style="display:flex;justify-content:space-between;align-items:center;gap:8px">
    <strong style="font-family:var(--font-mono);font-size:12px;color:var(--accent-hi)" id="hpPath"></strong>
    <span class="pill" id="hpMeta"></span>
  </div>
  <div id="hpDoc" style="font-size:11.5px;color:var(--text-muted)"></div>
  <div id="hpSyms" class="chip-list"></div>
  <pre class="code" id="hpCode" style="max-height:165px;font-size:10.5px;padding:8px 10px"></pre>
</div>

<!-- QUICK SWITCHER (Ctrl+K / Ctrl+O) -->
<div class="modal-bg" id="paletteModal">
  <div class="palette">
    <input class="palette-input" id="paletteInput" placeholder="Quick Switcher: open any file tab, ★ bookmark, Wiki, Treemap, or #tag..." />
    <div class="palette-list" id="paletteList"></div>
  </div>
</div>

<!-- SHORTCUTS & VAULT GUIDE -->
<div class="modal-bg" id="guideModal">
  <div class="palette" style="padding:20px 22px">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px">
      <strong style="font-size:16px">codelore — Obsidian for Codebases</strong>
      <button class="btn btn-sm btn-ghost" id="btnCloseGuide">✕</button>
    </div>
    <div class="grid-2" style="gap:10px;margin-bottom:14px">
      <div class="card" style="padding:11px"><strong>Multi-Tab Code Vault</strong><div style="font-size:11.5px;color:var(--text-muted);margin-top:3px">Open files as tabs, star ★ Bookmarks, attach persistent Markdown Lore Notes with [[wikilinks]], and hover any link for Page Preview.</div></div>
      <div class="card" style="padding:11px"><strong>Local Graph &amp; Backlinks</strong><div style="font-size:11.5px;color:var(--text-muted);margin-top:3px">The right sidebar shows every file's live Local Graph (depth 1–3), incoming Backlinks, Outgoing Links, and AST Outline.</div></div>
      <div class="card" style="padding:11px"><strong>Physics &amp; Time-Lapse</strong><div style="font-size:11.5px;color:var(--text-muted);margin-top:3px">Click ⚙ Forces on the Global Graph to tune Repel Force, Link Distance, Text Fade, or play a layer-by-layer Time-Lapse.</div></div>
      <div class="card" style="padding:11px"><strong>AI-Native Superpowers</strong><div style="font-size:11.5px;color:var(--text-muted);margin-top:3px">Includes Living DeepWiki, CodeScene Treemap &amp; Temporal Coupling, Smart Context Pack + Secret Shield, and 14 MCP tools.</div></div>
    </div>
    <div style="display:flex;gap:12px;flex-wrap:wrap;font-size:11.5px;color:var(--text-muted);padding-top:10px;border-top:1px solid var(--border)">
      <span><span class="kbd">Ctrl+K</span> / <span class="kbd">Ctrl+O</span> Quick Switcher</span>
      <span><span class="kbd">B</span> Left Vault</span>
      <span><span class="kbd">I</span> Right Inspector</span>
      <span><span class="kbd">1</span>–<span class="kbd">4</span> Graph Layouts</span>
      <span><span class="kbd">Esc</span> Close</span>
    </div>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>
(() => {
  const LANG_COLORS = {
    python: '#9d74ff', typescript: '#38bdf8', javascript: '#fbbf24',
    go: '#2dd4bf', rust: '#fb923c', java: '#f87171', kotlin: '#c084fc',
    c: '#94a3b8', cpp: '#818cf8', csharp: '#34d399', ruby: '#fb7185',
    json: '#64748b', shell: '#4ade80', sql: '#f472b6'
  };
  const HULL_PALETTE = [
    'rgba(157,116,255,0.09)', 'rgba(88,153,255,0.09)', 'rgba(52,211,153,0.09)',
    'rgba(251,191,36,0.08)', 'rgba(56,189,248,0.09)', 'rgba(251,113,133,0.08)'
  ];

  const S = {
    overview: null, health: null, wiki: null,
    vault: { bookmarks: [], notes: {} },
    nodes: [], edges: [], couplings: [], nodeMap: new Map(), treemapRects: [],
    tabs: [{ id: 'view:graph', kind: 'view', view: 'graph', title: 'Global Graph', closable: false }],
    activeTabId: 'view:graph',
    leftTab: 'files', rightTab: 'links',
    activeFile: null, activeFileDetail: null,
    localGraphNodes: [],
    layout: 'constellation', overlay: 'language',
    filterText: '', activeTag: '',
    showTests: true, showArrows: true,
    repelForce: 3000, linkDist: 150, textFade: 0.46,
    timeLapseLayer: null,
    hoveredId: null, impactSet: null, traceIsolation: null,
    cam: { x: 0, y: 0, zoom: 1 },
    draggingNode: null, panning: false, panStart: { x: 0, y: 0, cx: 0, cy: 0 },
    simTicks: 0, lastTrace: null, lastPack: null, packChecked: new Set(),
    previewCache: new Map(), previewTimer: null,
    paletteIdx: 0, paletteItems: []
  };

  const $ = id => document.getElementById(id);
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  function toast(msg) {
    const el = $('toast'); el.textContent = msg; el.classList.add('show');
    clearTimeout(el._t); el._t = setTimeout(() => el.classList.remove('show'), 2100);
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

  // -----------------------------------------------------------------------
  // OBSIDIAN HOVER PAGE PREVIEW
  // -----------------------------------------------------------------------
  function bindHoverPreview(rootEl) {
    rootEl.querySelectorAll('[data-preview]').forEach(el => {
      el.addEventListener('mouseenter', e => {
        const path = el.dataset.preview;
        if (!path || !S.nodeMap.has(path)) return;
        clearTimeout(S.previewTimer);
        S.previewTimer = setTimeout(async () => {
          try {
            let p = S.previewCache.get(path);
            if (!p) { p = await api('/api/preview?path=' + encodeURIComponent(path)); S.previewCache.set(path, p); }
            $('hpPath').textContent = p.path;
            $('hpMeta').textContent = `${p.language} · ${p.lines}L · ${p.backlinks} backlinks`;
            $('hpDoc').textContent = p.note ? `Lore: ${p.note}` : (p.doc || 'No docstring');
            $('hpSyms').innerHTML = (p.symbols || []).map(s => `<span class="chip">${esc(s)}</span>`).join('');
            $('hpCode').innerHTML = highlightCode(p.snippet || '');
            const box = $('hoverPreview');
            box.style.left = Math.min(window.innerWidth - 410, e.clientX + 16) + 'px';
            box.style.top = Math.min(window.innerHeight - 340, Math.max(48, e.clientY - 20)) + 'px';
            box.classList.add('show');
          } catch (_) {}
        }, 280);
      });
      el.addEventListener('mouseleave', () => { clearTimeout(S.previewTimer); $('hoverPreview').classList.remove('show'); });
    });
  }

  // -----------------------------------------------------------------------
  // MULTI-TAB WORKSPACE ENGINE
  // -----------------------------------------------------------------------
  const VIEW_TITLES = {
    graph: 'Global Graph', wiki: 'Living Wiki', search: 'Ask & Search',
    trace: 'Flow Tracer', health: 'Health & Coupling', pack: 'Context Pack', mcp: 'MCP & Diff'
  };

  function openViewTab(viewName) {
    const id = 'view:' + viewName;
    if (!S.tabs.some(t => t.id === id)) {
      S.tabs.push({ id, kind: 'view', view: viewName, title: VIEW_TITLES[viewName] || viewName, closable: viewName !== 'graph' });
    }
    activateTab(id);
  }

  async function openFileTab(relpath, { focusGraphOnly = false } = {}) {
    if (!S.nodeMap.has(relpath)) return;
    S.activeFile = relpath;
    const fd = await api('/api/file?path=' + encodeURIComponent(relpath));
    S.activeFileDetail = fd;
    const imp = fd.impact || {};
    S.impactSet = {
      seed: new Set([relpath]),
      hop1: new Set(imp.direct_dependents || []),
      hop2: new Set((imp.transitive_dependents || []).map(x => x.path)),
      tests: new Set(imp.affected_tests || [])
    };
    renderRightInspector();
    renderLeftPane();
    updateLegend();

    if (focusGraphOnly) {
      if (S.layout === 'radial') { computeTargetPositions(); setTimeout(fitView, 180); }
      else drawGraph();
      $('sbActive').textContent = relpath;
      return;
    }

    const id = 'file:' + relpath;
    if (!S.tabs.some(t => t.id === id)) {
      S.tabs.push({ id, kind: 'file', path: relpath, title: relpath.split('/').pop(), closable: true });
    }
    renderFileDocument(fd);
    activateTab(id);
  }

  function closeTab(id) {
    const idx = S.tabs.findIndex(t => t.id === id);
    if (idx < 0 || !S.tabs[idx].closable) return;
    S.tabs.splice(idx, 1);
    if (S.activeTabId === id) activateTab(S.tabs[Math.max(0, idx - 1)].id);
    else renderTabBar();
  }

  function activateTab(id) {
    const tab = S.tabs.find(t => t.id === id);
    if (!tab) return;
    S.activeTabId = id;
    renderTabBar();
    document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
    document.querySelectorAll('.rib-btn[data-open-view]').forEach(b => b.classList.toggle('active', tab.kind === 'view' && b.dataset.openView === tab.view));

    if (tab.kind === 'file') {
      $('view-file').classList.add('active');
      $('sbActive').textContent = tab.path;
      if (S.activeFile !== tab.path) openFileTab(tab.path);
    } else {
      $('view-' + tab.view).classList.add('active');
      $('sbActive').textContent = tab.title;
      if (tab.view === 'graph') { resizeCanvas(); drawGraph(); }
      if (tab.view === 'wiki') loadWiki();
      if (tab.view === 'health') loadHealth();
      if (tab.view === 'pack' && !S.lastPack) runPack();
      if (tab.view === 'mcp') { loadMcpSetup(); loadDiff(); }
    }
  }

  function renderTabBar() {
    $('tabBar').innerHTML = S.tabs.map(t => {
      const icon = t.kind === 'file'
        ? `<i class="dot" style="background:${LANG_COLORS[(S.nodeMap.get(t.path) || {}).language] || '#9d74ff'}"></i>`
        : `<span style="color:var(--accent-hi);font-size:11px">✦</span>`;
      return `<div class="tab ${t.id === S.activeTabId ? 'active' : ''}" data-tid="${esc(t.id)}" title="${esc(t.path || t.title)}">
        ${icon}<span class="tab-label">${esc(t.title)}</span>
        ${t.closable ? `<span class="tab-close" data-tclose="${esc(t.id)}">✕</span>` : ''}
      </div>`;
    }).join('');
    $('tabBar').querySelectorAll('.tab').forEach(el => el.addEventListener('click', e => {
      if (e.target.dataset.tclose) { e.stopPropagation(); closeTab(e.target.dataset.tclose); return; }
      activateTab(el.dataset.tid);
    }));
  }

  document.querySelectorAll('[data-open-view]').forEach(b => b.addEventListener('click', () => openViewTab(b.dataset.openView)));
  $('healthPill').addEventListener('click', () => openViewTab('health'));

  // -----------------------------------------------------------------------
  // LEFT VAULT SIDEBAR (Files | ★ Bookmarks | # Tags)
  // -----------------------------------------------------------------------
  function getTagsMap() {
    const map = new Map();
    const add = (tag, id) => { if (!map.has(tag)) map.set(tag, []); map.get(tag).push(id); };
    for (const n of S.nodes) {
      add('#' + n.language, n.id);
      if (n.hotspot_score >= 55) add('#hotspot', n.id);
      if (n.layer === 0 && !n.is_test) add('#entrypoint', n.id);
      if (n.is_test) add('#tests', n.id);
      if (n.is_orphan) add('#orphan', n.id);
      if (n.in_cycle) add('#cycle', n.id);
      if (S.vault.notes[n.id]) add('#has-lore-note', n.id);
    }
    return map;
  }

  function renderLeftPane() {
    const body = $('leftPaneBody');
    const q = S.filterText.trim().toLowerCase();

    if (S.leftTab === 'bookmarks') {
      const bms = (S.vault.bookmarks || []).filter(p => S.nodeMap.has(p) && (!q || p.toLowerCase().includes(q)));
      body.innerHTML = bms.length
        ? bms.map(p => {
            const n = S.nodeMap.get(p);
            return `<div class="tree-row ${p === S.activeFile ? 'active' : ''}" data-open-file="${esc(p)}" data-preview="${esc(p)}">
              <span class="tree-left"><i class="dot" style="background:${LANG_COLORS[n.language] || '#9d74ff'}"></i><span class="tree-name">${esc(p)}</span></span>
              <button class="tree-star starred" data-star="${esc(p)}" title="Remove bookmark">★</button>
            </div>`;
          }).join('')
        : `<div style="padding:14px 10px;color:var(--text-dim);font-size:12px">No pinned files yet.<br><br>Hover any file in <b>Files</b> and click <b>★</b> to pin core modules to your Vault.</div>`;
    } else if (S.leftTab === 'tags') {
      const tags = getTagsMap();
      body.innerHTML = [...tags.entries()].sort((a, b) => b[1].length - a[1].length).map(([tag, arr]) => `
        <div class="tree-row ${S.activeTag === tag ? 'active' : ''}" data-tag="${esc(tag)}">
          <span style="color:var(--accent-hi)">${esc(tag)}</span>
          <span class="pill">${arr.length}</span>
        </div>
      `).join('');
      body.querySelectorAll('[data-tag]').forEach(el => el.addEventListener('click', () => {
        S.activeTag = S.activeTag === el.dataset.tag ? '' : el.dataset.tag;
        S.leftTab = 'files';
        document.querySelectorAll('[data-ltab]').forEach(b => b.classList.toggle('active', b.dataset.ltab === 'files'));
        renderLeftPane(); drawGraph();
      }));
      return;
    } else {
      const vis = visibleNodes();
      const byDir = new Map();
      for (const n of vis) { if (!byDir.has(n.dir)) byDir.set(n.dir, []); byDir.get(n.dir).push(n); }
      const dirs = [...byDir.keys()].sort((a, b) => (a === '.' ? -1 : b === '.' ? 1 : a.localeCompare(b)));
      const tagChip = S.activeTag ? `<div style="padding:4px 6px 8px;display:flex;justify-content:space-between;align-items:center"><span class="pill pill-accent">${esc(S.activeTag)}</span><button class="btn btn-sm btn-ghost" id="btnClearTag">Clear</button></div>` : '';
      body.innerHTML = tagChip + dirs.map(d => {
        const arr = byDir.get(d).sort((a, b) => b.pagerank - a.pagerank || a.label.localeCompare(b.label));
        return `<div class="tree-dir"><span>▾ ${esc(d === '.' ? '(root)' : d + '/')}</span><span>${arr.length}</span></div>` +
          arr.map(n => {
            const starred = (S.vault.bookmarks || []).includes(n.id);
            const hasNote = Boolean(S.vault.notes[n.id]);
            return `<div class="tree-row ${n.id === S.activeFile ? 'active' : ''}" data-open-file="${esc(n.id)}" data-preview="${esc(n.id)}">
              <span class="tree-left">
                <i class="dot" style="background:${LANG_COLORS[n.language] || '#9d74ff'}"></i>
                <span class="tree-name">${esc(n.label)}</span>
                ${hasNote ? '<span title="Has Lore Note" style="color:var(--accent-hi);font-size:10px">✎</span>' : ''}
              </span>
              <span style="display:flex;align-items:center;gap:3px">
                ${n.hotspot_score >= 70 ? '<span title="High Hotspot Risk" style="color:var(--rose);font-size:9px">●</span>' : ''}
                <button class="tree-star ${starred ? 'starred' : ''}" data-star="${esc(n.id)}" title="Pin Bookmark">★</button>
              </span>
            </div>`;
          }).join('');
      }).join('');
      const ct = $('btnClearTag');
      if (ct) ct.addEventListener('click', () => { S.activeTag = ''; renderLeftPane(); drawGraph(); });
    }

    body.querySelectorAll('[data-open-file]').forEach(el => {
      el.addEventListener('mouseenter', () => { S.hoveredId = el.dataset.openFile; drawGraph(); });
      el.addEventListener('mouseleave', () => { S.hoveredId = null; drawGraph(); });
      el.addEventListener('click', e => {
        if (e.target.dataset.star) { e.stopPropagation(); toggleBookmark(e.target.dataset.star); return; }
        openFileTab(el.dataset.openFile);
      });
    });
    bindHoverPreview(body);
  }

  async function toggleBookmark(path) {
    const res = await api('/api/vault/bookmark', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ path }) });
    S.vault.bookmarks = res.bookmarks;
    updateStatusBar();
    renderLeftPane();
    if (S.activeFile === path && S.activeFileDetail) { S.activeFileDetail.bookmarked = res.bookmarked; renderFileDocument(S.activeFileDetail); }
    toast(res.bookmarked ? `★ Bookmarked ${path}` : `Removed bookmark ${path}`);
  }

  document.querySelectorAll('[data-ltab]').forEach(b => b.addEventListener('click', () => {
    S.leftTab = b.dataset.ltab;
    document.querySelectorAll('[data-ltab]').forEach(x => x.classList.toggle('active', x === b));
    renderLeftPane();
  }));
  $('vaultFilter').addEventListener('input', e => { S.filterText = e.target.value; renderLeftPane(); drawGraph(); });

  // -----------------------------------------------------------------------
  // OBSIDIAN FILE DOCUMENT VIEW (Properties + Persistent Lore Note + Code)
  // -----------------------------------------------------------------------
  function extractWikilinks(text) {
    const out = [], re = /\[\[([^\]]+)\]\]/g;
    let m; while ((m = re.exec(text || '')) !== null) {
      const raw = m[1].trim();
      const hit = S.nodes.find(n => n.id === raw || n.label === raw || n.id.endsWith('/' + raw));
      if (hit && !out.includes(hit.id)) out.push(hit.id);
    }
    return out;
  }

  function renderFileDocument(fd) {
    const node = S.nodeMap.get(fd.path) || {};
    const imp = fd.impact || {}, deps = fd.deps || {};
    const wikilinks = extractWikilinks(fd.note || '');
    const crumbs = fd.path.split('/').map((seg, i, arr) => i === arr.length - 1 ? `<strong style="color:var(--text)">${esc(seg)}</strong>` : esc(seg)).join(' › ');
    const riskCls = imp.risk_level === 'high' ? 'pill-bad' : imp.risk_level === 'medium' ? 'pill-warn' : 'pill-good';

    $('fileDocBody').innerHTML = `
      <div class="doc-crumb">
        <span>${crumbs}</span>
        <div style="display:flex;gap:6px;flex-wrap:wrap">
          <button class="btn btn-sm" id="btnDocStar">${fd.bookmarked ? '★ Bookmarked' : '☆ Bookmark'}</button>
          <button class="btn btn-sm" id="btnDocGraph">Focus in Graph</button>
          <button class="btn btn-sm" id="btnDocTrace">Trace Flow</button>
          <button class="btn btn-sm" id="btnDocPack">Pack Focus</button>
        </div>
      </div>

      <div>
        <h1 class="doc-h1">${esc(fd.path.split('/').pop())}</h1>
        ${fd.module_doc ? `<div style="color:var(--text-muted);font-size:13px;margin-top:6px">${esc(fd.module_doc)}</div>` : ''}
      </div>

      <!-- Obsidian Properties Frontmatter -->
      <div class="frontmatter">
        <div class="fm-cell">Language<b>${esc(fd.language)}</b></div>
        <div class="fm-cell">Arch Tier<b>Layer L${node.layer ?? 0}</b></div>
        <div class="fm-cell">Backlinks<b>${(deps.imported_by || []).length} incoming</b></div>
        <div class="fm-cell">Outgoing<b>${(deps.imports || []).length} imports</b></div>
        <div class="fm-cell">Hotspot Risk<b>${node.hotspot_score ?? 0} / 100</b></div>
        <div class="fm-cell">Blast Radius<b><span class="pill ${riskCls}">${esc(imp.risk_level || 'low')} (${imp.total_impacted_files || 0})</span></b></div>
      </div>

      <!-- Persistent Obsidian Markdown Lore Note -->
      <div class="lore-card">
        <div style="display:flex;justify-content:space-between;align-items:center">
          <span style="font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:0.07em;color:var(--accent-hi)">✎ Vault Lore Note (supports [[file.py]] wikilinks)</span>
          <span style="font-size:11px;color:var(--text-dim)" id="loreSaveStatus">Saved to .codelore_cache/vault.json</span>
        </div>
        <textarea class="lore-textarea" id="loreTextarea" placeholder="Attach architectural notes, invariants, TODOs, or [[linked_module.py]] references to this file...">${esc(fd.note || '')}</textarea>
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
          <div class="chip-list" id="loreWikilinks">
            ${wikilinks.map(w => `<span class="chip chip-wiki" data-open-file="${esc(w)}" data-preview="${esc(w)}">[[${esc(w)}]]</span>`).join('')}
          </div>
          <button class="btn btn-sm btn-primary" id="btnSaveLore">Save Note</button>
        </div>
      </div>

      <!-- Linked Mentions Strip -->
      <div class="grid-2">
        <div class="card" style="padding:12px">
          <div class="card-title"><span>Backlinks &amp; Blast Radius (${(imp.direct_dependents || []).length})</span></div>
          <div class="chip-list">
            ${(imp.direct_dependents || []).map(p => `<span class="chip chip-hop1" data-open-file="${esc(p)}" data-preview="${esc(p)}">${esc(p)}</span>`).join('') || '<span style="font-size:11.5px;color:var(--text-dim)">No direct dependents</span>'}
          </div>
        </div>
        <div class="card" style="padding:12px">
          <div class="card-title"><span>Affected Tests (${(imp.affected_tests || []).length})</span></div>
          <div class="chip-list">
            ${(imp.affected_tests || []).map(p => `<span class="chip chip-test" data-open-file="${esc(p)}" data-preview="${esc(p)}">${esc(p)}</span>`).join('') || '<span style="font-size:11.5px;color:var(--text-dim)">No affected test files</span>'}
          </div>
        </div>
      </div>

      <!-- Source Preview -->
      <div class="card" style="padding:13px">
        <div class="card-title"><span>Source Code (${fd.lines} lines${fd.truncated ? ' · cAST excerpt' : ''})</span></div>
        <pre class="code">${highlightCode(fd.excerpt || '')}</pre>
      </div>
    `;

    $('btnDocStar').addEventListener('click', () => toggleBookmark(fd.path));
    $('btnDocGraph').addEventListener('click', () => { openViewTab('graph'); setLayout('radial'); });
    $('btnDocTrace').addEventListener('click', () => { $('traceSrc').value = fd.path; $('traceDst').value = ''; openViewTab('trace'); runTrace(); });
    $('btnDocPack').addEventListener('click', () => { $('packQuery').value = fd.path; S.packChecked.clear(); openViewTab('pack'); runPack(); });
    $('btnSaveLore').addEventListener('click', async () => {
      const note = $('loreTextarea').value;
      const res = await api('/api/vault/note', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ path: fd.path, note }) });
      if (note.trim()) S.vault.notes[fd.path] = note; else delete S.vault.notes[fd.path];
      S.previewCache.delete(fd.path);
      fd.note = res.note;
      $('loreSaveStatus').textContent = 'Saved ✓';
      updateStatusBar(); renderLeftPane();
      toast('Lore note saved to vault');
    });
    $('fileDocBody').querySelectorAll('[data-open-file]').forEach(el => el.addEventListener('click', () => openFileTab(el.dataset.openFile)));
    bindHoverPreview($('fileDocBody'));
  }

  // -----------------------------------------------------------------------
  // RIGHT OBSIDIAN INSPECTOR (Live Local Graph + Backlinks + AST Outline)
  // -----------------------------------------------------------------------
  const lgCanvas = $('localGraphCanvas');
  const lgCtx = lgCanvas.getContext('2d');

  function drawLocalGraph() {
    const box = $('localGraphBox');
    const rect = box.getBoundingClientRect();
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    lgCanvas.width = Math.max(1, Math.floor(rect.width * dpr));
    lgCanvas.height = Math.max(1, Math.floor(rect.height * dpr));
    lgCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const w = rect.width, h = rect.height;
    lgCtx.clearRect(0, 0, w, h);

    const centerId = S.activeFile || (S.nodes[0] && S.nodes[0].id);
    if (!centerId || !S.nodeMap.has(centerId)) return;
    $('lgTitle').textContent = centerId.split('/').pop();

    const maxDepth = Number($('lgDepth').value || 1);
    const maxNeighbors = maxDepth === 1 ? 10 : 14;
    const depthMap = new Map([[centerId, 0]]);
    const roleMap = new Map([[centerId, 'center']]);
    const localEdges = [];
    const queue = [centerId];

    // Prefer non-test production neighbors first so Local Graph stays crisp & readable
    const orderedEdges = S.edges.slice().sort((a, b) => {
      const aTest = ((S.nodeMap.get(a.source) || {}).is_test || (S.nodeMap.get(a.target) || {}).is_test) ? 1 : 0;
      const bTest = ((S.nodeMap.get(b.source) || {}).is_test || (S.nodeMap.get(b.target) || {}).is_test) ? 1 : 0;
      return aTest - bTest;
    });

    while (queue.length) {
      const cur = queue.shift(), d = depthMap.get(cur);
      if (d >= maxDepth) continue;
      for (const e of orderedEdges) {
        if (e.source === cur && S.nodeMap.has(e.target)) {
          if (!depthMap.has(e.target) && depthMap.size < maxNeighbors) {
            depthMap.set(e.target, d + 1);
            roleMap.set(e.target, S.nodeMap.get(e.target).is_test ? 'test' : 'out');
            queue.push(e.target);
          }
          if (depthMap.has(e.target)) localEdges.push(e);
        } else if (e.target === cur && S.nodeMap.has(e.source)) {
          if (!depthMap.has(e.source) && depthMap.size < maxNeighbors) {
            depthMap.set(e.source, d + 1);
            roleMap.set(e.source, S.nodeMap.get(e.source).is_test ? 'test' : 'in');
            queue.push(e.source);
          }
          if (depthMap.has(e.source)) localEdges.push(e);
        }
      }
    }

    const cx = w / 2, cy = h / 2 + 10;
    const pos = new Map([[centerId, { x: cx, y: cy }]]);
    const ring1 = [...depthMap.entries()].filter(([, d]) => d === 1).map(([id]) => id);
    const ring2 = [...depthMap.entries()].filter(([, d]) => d >= 2).map(([id]) => id);
    const rx1 = w * 0.36, ry1 = h * 0.34, rx2 = w * 0.43, ry2 = h * 0.41;
    ring1.forEach((id, i) => {
      const a = (i / Math.max(1, ring1.length)) * Math.PI * 2 - Math.PI / 2;
      pos.set(id, { x: cx + Math.cos(a) * rx1, y: cy + Math.sin(a) * ry1 });
    });
    ring2.forEach((id, i) => {
      const a = (i / Math.max(1, ring2.length)) * Math.PI * 2 - Math.PI / 4;
      pos.set(id, { x: cx + Math.cos(a) * rx2, y: cy + Math.sin(a) * ry2 });
    });

    // Draw edges (only direct center links + subtle cross links)
    for (const e of localEdges) {
      const a = pos.get(e.source), b = pos.get(e.target);
      if (!a || !b) continue;
      const isDirect = e.source === centerId || e.target === centerId;
      lgCtx.strokeStyle = !isDirect ? 'rgba(152,158,176,0.16)' : (e.target === centerId ? 'rgba(251,191,36,0.62)' : 'rgba(157,116,255,0.58)');
      lgCtx.lineWidth = isDirect ? 1.4 : 0.8;
      lgCtx.beginPath(); lgCtx.moveTo(a.x, a.y); lgCtx.lineTo(b.x, b.y); lgCtx.stroke();
    }

    // Draw nodes with pill-backed crisp labels
    S.localGraphNodes = [];
    const isLight = document.documentElement.getAttribute('data-theme') === 'light';
    const roleColors = { center: '#9d74ff', in: '#fbbf24', out: '#5899ff', test: '#34d399' };
    for (const [id, pt] of pos.entries()) {
      const r = id === centerId ? 8 : 5.5;
      const col = roleColors[roleMap.get(id)] || '#9d74ff';
      S.localGraphNodes.push({ id, x: pt.x, y: pt.y, r });
      lgCtx.beginPath(); lgCtx.arc(pt.x, pt.y, r, 0, Math.PI * 2);
      lgCtx.fillStyle = col; lgCtx.fill();
      if (id === centerId) { lgCtx.strokeStyle = '#fff'; lgCtx.lineWidth = 2; lgCtx.stroke(); }
      const lbl = id.split('/').pop().slice(0, 15);
      lgCtx.font = `${id === centerId ? 700 : 500} 9.5px ui-monospace, monospace`;
      const tw = lgCtx.measureText(lbl).width;
      lgCtx.fillStyle = isLight ? 'rgba(255,255,255,0.88)' : 'rgba(17,18,22,0.84)';
      lgCtx.beginPath(); lgCtx.roundRect(pt.x - tw / 2 - 3, pt.y + r + 2, tw + 6, 13, 3); lgCtx.fill();
      lgCtx.fillStyle = isLight ? '#18181f' : '#e2e6f3';
      lgCtx.textAlign = 'center';
      lgCtx.fillText(lbl, pt.x, pt.y + r + 11.5);
    }
  }

  lgCanvas.addEventListener('click', e => {
    const rect = lgCanvas.getBoundingClientRect();
    const x = e.clientX - rect.left, y = e.clientY - rect.top;
    const hit = S.localGraphNodes.find(n => Math.hypot(x - n.x, y - n.y) <= n.r + 6);
    if (hit) openFileTab(hit.id);
  });
  $('lgDepth').addEventListener('change', drawLocalGraph);

  function renderRightInspector() {
    drawLocalGraph();
    const body = $('rightPaneBody');
    const fd = S.activeFileDetail;
    if (!fd) {
      body.innerHTML = `<div style="padding:14px;color:var(--text-dim);font-size:12px">Click any file in the Vault or Graph to inspect its <b>Local Graph</b>, <b>Backlinks</b>, <b>Outgoing Links</b>, and <b>AST Outline</b>.</div>`;
      return;
    }
    const deps = fd.deps || {}, imp = fd.impact || {};

    if (S.rightTab === 'outline') {
      const syms = (fd.symbols || []).filter(s => s.kind !== 'variable' && s.kind !== 'key');
      body.innerHTML = `<div class="insp-sec">
        <div class="insp-sec-title"><span>AST Outline</span><span>${syms.length}</span></div>
        ${syms.map(s => `<div class="link-row" data-trace-s="${esc(s.name)}">
          <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(s.qualname)}</span>
          <span class="pill" style="font-size:9.5px">:${s.lineno}</span>
        </div>`).join('') || '<div style="font-size:11.5px;color:var(--text-dim)">No functions or classes</div>'}
      </div>`;
      body.querySelectorAll('[data-trace-s]').forEach(el => el.addEventListener('click', () => {
        $('traceSrc').value = el.dataset.traceS; $('traceDst').value = ''; openViewTab('trace'); runTrace();
      }));
      return;
    }

    const backlinks = deps.imported_by || [];
    const outgoing = deps.imports || [];
    const tests = imp.affected_tests || [];
    const relCouplings = S.couplings.filter(c => c.file_a === fd.path || c.file_b === fd.path);

    body.innerHTML = `
      <div class="insp-sec">
        <div class="insp-sec-title"><span>Backlinks (Incoming)</span><span class="pill pill-warn">${backlinks.length}</span></div>
        ${backlinks.map(p => `<div class="link-row" data-open-file="${esc(p)}" data-preview="${esc(p)}"><span style="color:var(--amber)">←</span><span style="flex:1;overflow:hidden;text-overflow:ellipsis">${esc(p)}</span></div>`).join('') || '<div style="font-size:11.5px;color:var(--text-dim)">No incoming backlinks</div>'}
      </div>
      ${S.rightTab === 'links' ? `
      <div class="insp-sec">
        <div class="insp-sec-title"><span>Outgoing Links (Imports)</span><span class="pill pill-accent">${outgoing.length}</span></div>
        ${outgoing.map(p => `<div class="link-row" data-open-file="${esc(p)}" data-preview="${esc(p)}"><span style="color:var(--accent-hi)">→</span><span style="flex:1;overflow:hidden;text-overflow:ellipsis">${esc(p)}</span></div>`).join('') || '<div style="font-size:11.5px;color:var(--text-dim)">No outgoing workspace imports</div>'}
      </div>` : ''}
      <div class="insp-sec">
        <div class="insp-sec-title"><span>Affected Tests</span><span class="pill pill-good">${tests.length}</span></div>
        ${tests.map(p => `<div class="link-row" data-open-file="${esc(p)}" data-preview="${esc(p)}"><span style="color:var(--emerald)">✓</span><span style="flex:1;overflow:hidden;text-overflow:ellipsis">${esc(p)}</span></div>`).join('') || '<div style="font-size:11.5px;color:var(--text-dim)">No directly impacted tests</div>'}
      </div>
      ${relCouplings.length ? `<div class="insp-sec"><div class="insp-sec-title"><span>Temporal Coupling</span><span class="pill pill-accent">${relCouplings.length}</span></div>
        ${relCouplings.map(c => { const other = c.file_a === fd.path ? c.file_b : c.file_a; return `<div class="link-row" data-open-file="${esc(other)}" data-preview="${esc(other)}"><span>${esc(other)}</span><span class="pill">${c.coupling_pct}%</span></div>`; }).join('')}
      </div>` : ''}
    `;
    body.querySelectorAll('[data-open-file]').forEach(el => el.addEventListener('click', () => openFileTab(el.dataset.openFile)));
    bindHoverPreview(body);
  }

  document.querySelectorAll('[data-rtab]').forEach(b => b.addEventListener('click', () => {
    S.rightTab = b.dataset.rtab;
    document.querySelectorAll('[data-rtab]').forEach(x => x.classList.toggle('active', x === b));
    renderRightInspector();
  }));

  // -----------------------------------------------------------------------
  // GLOBAL GRAPH + PHYSICS + TIME-LAPSE + CODESCENE TREEMAP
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
  window.addEventListener('resize', () => { resizeCanvas(); drawGraph(); drawLocalGraph(); });

  function visibleNodes() {
    const q = S.filterText.trim().toLowerCase();
    const tagSet = S.activeTag ? new Set((getTagsMap().get(S.activeTag) || [])) : null;
    return S.nodes.filter(n => {
      if (!S.showTests && n.is_test) return false;
      if (tagSet && !tagSet.has(n.id)) return false;
      if (q && !n.id.toLowerCase().includes(q)) return false;
      if (S.timeLapseLayer !== null && (n.layer || 0) < S.timeLapseLayer) return false;
      return true;
    });
  }

  function heatColor(s) { return s >= 75 ? '#fb7185' : s >= 48 ? '#fb923c' : s >= 25 ? '#fbbf24' : '#4b5268'; }
  function nodeColor(n) {
    if (S.overlay === 'hotspots') return heatColor(n.hotspot_score || 0);
    if (S.overlay === 'cycles') return n.in_cycle ? '#fb7185' : '#35394a';
    if (S.overlay === 'orphans') return n.is_orphan ? '#c084fc' : '#35394a';
    if (S.overlay === 'coupling') return S.couplings.some(c => c.file_a === n.id || c.file_b === n.id) ? '#c084fc' : '#35394a';
    if (S.impactSet) {
      if (S.impactSet.seed.has(n.id)) return '#9d74ff';
      if (S.impactSet.tests.has(n.id)) return '#34d399';
      if (S.impactSet.hop1.has(n.id)) return '#fbbf24';
      if (S.impactSet.hop2.has(n.id)) return '#5899ff';
    }
    return LANG_COLORS[n.language] || '#9d74ff';
  }
  function nodeAlpha(n) {
    if (S.traceIsolation) return S.traceIsolation.nodes.has(n.id) ? 1.0 : 0.14;
    if (S.overlay === 'cycles') return n.in_cycle ? 1.0 : 0.18;
    if (S.overlay === 'orphans') return n.is_orphan ? 1.0 : 0.18;
    if (S.impactSet) {
      const hit = S.impactSet.seed.has(n.id) || S.impactSet.hop1.has(n.id) || S.impactSet.hop2.has(n.id) || S.impactSet.tests.has(n.id);
      return hit ? 1.0 : 0.22;
    }
    return 1.0;
  }

  function setLayout(name) {
    S.layout = name;
    document.querySelectorAll('[data-layout]').forEach(b => b.classList.toggle('active', b.dataset.layout === name));
    $('minimapHud').style.display = name === 'treemap' ? 'none' : 'flex';
    computeTargetPositions();
    if (name === 'treemap') drawGraph(); else setTimeout(fitView, 200);
  }
  function setOverlay(name) {
    S.overlay = name;
    document.querySelectorAll('[data-overlay]').forEach(b => b.classList.toggle('active', b.dataset.overlay === name));
    updateLegend(); drawGraph();
  }

  function computeTargetPositions() {
    const vis = visibleNodes();
    if (!vis.length || S.layout === 'treemap') { S.simTicks = 0; return; }
    if (S.layout === 'layered') {
      const byL = new Map();
      for (const n of vis) { const l = n.layer || 0; if (!byL.has(l)) byL.set(l, []); byL.get(l).push(n); }
      const layers = [...byL.keys()].sort((a, b) => a - b);
      const subColGap = 152, layerGap = 135;
      const meta = layers.map(l => {
        const arr = byL.get(l).sort((a, b) => b.pagerank - a.pagerank || a.id.localeCompare(b.id));
        const cols = arr.length > 8 ? 2 : 1;
        return { l, arr, cols, rows: Math.ceil(arr.length / cols), width: cols === 2 ? subColGap + 150 : 170 };
      });
      const totalW = meta.reduce((s, m) => s + m.width, 0) + Math.max(0, meta.length - 1) * layerGap;
      let cx = -totalW / 2;
      for (const m of meta) {
        const midX = cx + m.width / 2, rowGap = 76, totalH = Math.max(1, m.rows - 1) * rowGap;
        m.arr.forEach((n, idx) => {
          const c = idx % m.cols, r = Math.floor(idx / m.cols);
          n.tx = midX + (m.cols === 2 ? (c === 0 ? -subColGap / 2 : subColGap / 2) : 0);
          n.ty = r * rowGap - totalH / 2;
          if (!Number.isFinite(n.x)) { n.x = n.tx; n.y = n.ty; }
        });
        cx += m.width + layerGap;
      }
      S.simTicks = 28; return;
    }
    if (S.layout === 'radial') {
      const centerId = S.activeFile || (vis.slice().sort((a, b) => b.pagerank - a.pagerank)[0] || vis[0]).id;
      const rings = { 0: [], 1: [], 2: [], 3: [] };
      for (const n of vis) {
        if (n.id === centerId) rings[0].push(n);
        else if (S.impactSet && S.impactSet.hop1.has(n.id)) rings[1].push(n);
        else if (S.impactSet && S.impactSet.hop2.has(n.id)) rings[2].push(n);
        else rings[3].push(n);
      }
      const radii = { 0: 0, 1: 185, 2: 330, 3: 470 };
      [0, 1, 2, 3].forEach(r => rings[r].forEach((n, i) => {
        if (r === 0) { n.tx = 0; n.ty = 0; }
        else { const a = (i / Math.max(1, rings[r].length)) * Math.PI * 2 - Math.PI / 2; n.tx = Math.cos(a) * radii[r]; n.ty = Math.sin(a) * radii[r]; }
        if (!Number.isFinite(n.x)) { n.x = n.tx; n.y = n.ty; }
      }));
      S.simTicks = 28; return;
    }
    const dirs = [...new Set(vis.map(n => n.dir))].sort();
    const dirAngles = new Map(); dirs.forEach((d, i) => dirAngles.set(d, (i / Math.max(1, dirs.length)) * Math.PI * 2));
    const spread = Math.max(170, Math.sqrt(vis.length) * 68);
    vis.forEach((n, idx) => {
      if (!Number.isFinite(n.x)) {
        const ang = dirAngles.get(n.dir) || 0, rad = dirs.length > 1 ? spread * 0.58 + ((idx % 7) - 3) * 28 : spread * 0.35;
        const la = ang + ((idx % 11) - 5) * 0.16;
        n.x = Math.cos(la) * rad; n.y = Math.sin(la) * rad; n.vx = 0; n.vy = 0;
      }
    });
    runForceSteps(vis, 90); S.simTicks = 30;
  }

  function runForceSteps(vis, steps) {
    const idSet = new Set(vis.map(n => n.id));
    const visEdges = S.edges.filter(e => idSet.has(e.source) && idSet.has(e.target));
    const dirs = [...new Set(vis.map(n => n.dir))].sort(), dirCenter = new Map();
    const ringR = dirs.length > 1 ? Math.max(220, Math.sqrt(vis.length) * 62) : 0;
    dirs.forEach((d, i) => { const a = (i / Math.max(1, dirs.length)) * Math.PI * 2 - Math.PI / 2; dirCenter.set(d, { x: Math.cos(a) * ringR, y: Math.sin(a) * ringR }); });
    for (let s = 0; s < steps; s++) {
      for (let i = 0; i < vis.length; i++) {
        const a = vis[i];
        for (let j = i + 1; j < vis.length; j++) {
          const b = vis[j], dx = a.x - b.x, dy = a.y - b.y, d2 = dx * dx + dy * dy + 0.01, d = Math.sqrt(d2);
          const minSep = a.r + b.r + 54;
          let f = S.repelForce / d2; if (d < minSep) f += (minSep - d) * 0.22;
          const fx = (dx / d) * f, fy = (dy / d) * f;
          a.vx += fx; a.vy += fy; b.vx -= fx; b.vy -= fy;
        }
      }
      for (const e of visEdges) {
        const a = S.nodeMap.get(e.source), b = S.nodeMap.get(e.target); if (!a || !b) continue;
        const dx = b.x - a.x, dy = b.y - a.y, d = Math.sqrt(dx * dx + dy * dy) || 1;
        const f = (d - (a.dir === b.dir ? S.linkDist * 0.85 : S.linkDist * 1.35)) * 0.012;
        a.vx += (dx / d) * f; a.vy += (dy / d) * f; b.vx -= (dx / d) * f; b.vy -= (dy / d) * f;
      }
      for (const n of vis) {
        const c = dirCenter.get(n.dir) || { x: 0, y: 0 };
        n.vx = (n.vx + (c.x - n.x) * 0.014) * 0.82; n.vy = (n.vy + (c.y - n.y) * 0.014) * 0.82;
        if (S.draggingNode !== n) { n.x += Math.max(-24, Math.min(24, n.vx)); n.y += Math.max(-24, Math.min(24, n.vy)); }
      }
    }
  }

  function layoutRects(items, x, y, w, h, out) {
    if (!items.length || w <= 2 || h <= 2) return;
    if (items.length === 1) { out.push({ item: items[0], x, y, w, h }); return; }
    const total = items.reduce((s, it) => s + it._w, 0) || 1;
    let acc = 0, split = 1;
    for (let i = 0; i < items.length - 1; i++) { acc += items[i]._w; if (acc >= total * 0.45) { split = i + 1; break; } }
    const left = items.slice(0, split), right = items.slice(split);
    const ratio = (left.reduce((s, it) => s + it._w, 0) || 1) / total;
    if (w >= h) { const lw = w * ratio; layoutRects(left, x, y, lw, h, out); layoutRects(right, x + lw, y, w - lw, h, out); }
    else { const lh = h * ratio; layoutRects(left, x, y, w, lh, out); layoutRects(right, x, y + lh, w, h - lh, out); }
  }

  function drawTreemap(vis, w, h, isLight) {
    const padL = 16, padR = 16, padT = 62, padB = 54;
    const groups = new Map();
    for (const n of vis) { if (!groups.has(n.dir)) groups.set(n.dir, []); groups.get(n.dir).push(n); }
    const dirItems = [...groups.entries()].map(([dir, arr]) => ({
      dir, arr: arr.map(n => ({ ...n, _w: Math.max(8, n.symbols * 2 + Math.sqrt(n.size || 200)) })).sort((a, b) => b._w - a._w),
      _w: arr.reduce((s, n) => s + Math.max(8, n.symbols * 2 + Math.sqrt(n.size || 200)), 0)
    })).sort((a, b) => b._w - a._w);
    const dirRects = []; layoutRects(dirItems, padL, padT, Math.max(200, w - padL - padR), Math.max(180, h - padT - padB), dirRects);
    S.treemapRects = [];
    for (const dr of dirRects) {
      const gx = dr.x + 4, gy = dr.y + 4, gw = Math.max(10, dr.w - 8), gh = Math.max(10, dr.h - 8);
      ctx.fillStyle = isLight ? 'rgba(17,18,22,0.035)' : 'rgba(255,255,255,0.028)';
      ctx.strokeStyle = isLight ? 'rgba(17,18,22,0.12)' : 'rgba(255,255,255,0.09)';
      ctx.lineWidth = 1.1; ctx.beginPath(); ctx.roundRect(gx, gy, gw, gh, 9); ctx.fill(); ctx.stroke();
      ctx.fillStyle = isLight ? '#475569' : '#989eb0'; ctx.font = '700 11px ui-monospace, monospace';
      ctx.fillText((dr.item.dir === '.' ? '(root)' : dr.item.dir + '/') + ` (${dr.item.arr.length})`, gx + 9, gy + 17);
      const fileRects = []; layoutRects(dr.item.arr, gx + 5, gy + 23, Math.max(4, gw - 10), Math.max(4, gh - 28), fileRects);
      for (const fr of fileRects) {
        const n = S.nodeMap.get(fr.item.id); if (!n) continue;
        const fx = fr.x + 2, fy = fr.y + 2, fw = Math.max(4, fr.w - 4), fh = Math.max(4, fr.h - 4);
        S.treemapRects.push({ node: n, x: fx, y: fy, w: fw, h: fh });
        const col = nodeColor(n), isSel = n.id === S.activeFile, isHov = n.id === S.hoveredId;
        ctx.fillStyle = col + (isSel ? '55' : isHov ? '42' : '2c');
        ctx.strokeStyle = isSel ? '#fff' : (isHov ? col : col + '88');
        ctx.lineWidth = isSel ? 2 : 1.1; ctx.beginPath(); ctx.roundRect(fx, fy, fw, fh, 6); ctx.fill(); ctx.stroke();
        if (fw > 52 && fh > 24) {
          ctx.save(); ctx.beginPath(); ctx.rect(fx + 4, fy + 2, fw - 8, fh - 4); ctx.clip();
          ctx.fillStyle = isLight ? '#18181f' : '#eef0f6'; ctx.font = '600 11px ui-monospace, monospace';
          ctx.fillText(n.label, fx + 6, fy + 15);
          if (fh > 38) { ctx.fillStyle = isLight ? '#52556a' : '#989eb0'; ctx.font = '500 10px ui-sans-serif, system-ui'; ctx.fillText(S.overlay === 'hotspots' ? `risk ${n.hotspot_score} · ${n.in_degree} deps` : `${n.symbols} syms · ${n.in_degree} in`, fx + 6, fy + 29); }
          ctx.restore();
        }
      }
    }
  }

  function fitView() {
    if (S.layout === 'treemap') { drawGraph(); return; }
    const vis = visibleNodes(); if (!vis.length) return;
    const rect = canvas.parentElement.getBoundingClientRect();
    const padL = 48, padR = 48, padT = 72, padB = 96;
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    for (const n of vis) { minX = Math.min(minX, n.x - 45); maxX = Math.max(maxX, n.x + 45); minY = Math.min(minY, n.y - 35); maxY = Math.max(maxY, n.y + 35); }
    const z = Math.max(0.28, Math.min(1.55, Math.min((rect.width - padL - padR) / Math.max(120, maxX - minX), (rect.height - padT - padB) / Math.max(120, maxY - minY)) * 0.92));
    S.cam.zoom = z; S.cam.x = rect.width / 2 - ((minX + maxX) / 2) * z; S.cam.y = padT + (rect.height - padT - padB) / 2 - ((minY + maxY) / 2) * z;
    $('zoomLabel').textContent = Math.round(z * 100) + '%'; drawGraph();
  }
  function screenToWorld(sx, sy) { return { x: (sx - S.cam.x) / S.cam.zoom, y: (sy - S.cam.y) / S.cam.zoom }; }

  function updateLegend() {
    const el = $('graphLegend');
    if (S.overlay === 'hotspots') { el.innerHTML = [['#fb7185','Critical'],['#fb923c','High'],['#fbbf24','Med'],['#4b5268','Low']].map(([c,l]) => `<span class="legend-item"><i class="dot" style="background:${c}"></i>${l}</span>`).join(''); return; }
    if (S.overlay === 'cycles') { el.innerHTML = `<span class="legend-item"><i class="dot" style="background:#fb7185"></i>Circular Dep</span>`; return; }
    if (S.overlay === 'coupling') { el.innerHTML = `<span class="legend-item"><i class="dot" style="background:#c084fc"></i>Git Co-Change</span>`; return; }
    if (S.impactSet) { el.innerHTML = [['#9d74ff','Active'],['#fbbf24','Backlinks'],['#5899ff','Hop 2+'],['#34d399','Tests']].map(([c,l]) => `<span class="legend-item"><i class="dot" style="background:${c}"></i>${l}</span>`).join(''); return; }
    el.innerHTML = Object.keys((S.overview && S.overview.languages) || {}).slice(0, 6).map(l => `<span class="legend-item"><i class="dot" style="background:${LANG_COLORS[l] || '#9d74ff'}"></i>${esc(l)}</span>`).join('');
  }

  function drawGraph() {
    const rect = canvas.parentElement.getBoundingClientRect(), w = rect.width, h = rect.height;
    const isLight = document.documentElement.getAttribute('data-theme') === 'light';
    ctx.clearRect(0, 0, w, h);
    const vis = visibleNodes();
    if (S.layout === 'treemap') { drawTreemap(vis, w, h, isLight); return; }
    const visSet = new Set(vis.map(n => n.id));
    ctx.save(); ctx.translate(S.cam.x, S.cam.y); ctx.scale(S.cam.zoom, S.cam.zoom);

    if (S.layout === 'constellation' && vis.length > 2) {
      const groups = new Map(); for (const n of vis) { if (!groups.has(n.dir)) groups.set(n.dir, []); groups.get(n.dir).push(n); }
      let gi = 0;
      for (const [dir, arr] of groups.entries()) {
        if (arr.length < 2) { gi++; continue; }
        let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
        for (const n of arr) { minX = Math.min(minX, n.x - 42); maxX = Math.max(maxX, n.x + 42); minY = Math.min(minY, n.y - 34); maxY = Math.max(maxY, n.y + 38); }
        const pad = 24;
        ctx.fillStyle = HULL_PALETTE[gi % HULL_PALETTE.length]; ctx.strokeStyle = isLight ? 'rgba(17,18,22,0.09)' : 'rgba(255,255,255,0.07)';
        ctx.lineWidth = 1.2 / S.cam.zoom; ctx.beginPath(); ctx.roundRect(minX - pad, minY - pad, (maxX - minX) + pad * 2, (maxY - minY) + pad * 2, 18); ctx.fill(); ctx.stroke();
        ctx.fillStyle = isLight ? 'rgba(17,18,22,0.52)' : 'rgba(210,214,228,0.48)'; ctx.font = '700 11px ui-monospace, monospace'; ctx.fillText(dir + '/', minX - pad + 12, minY - pad + 17);
        gi++;
      }
    } else if (S.layout === 'layered') {
      const byL = new Map(); for (const n of vis) { const l = n.layer || 0; if (!byL.has(l)) byL.set(l, []); byL.get(l).push(n); }
      const names = ['L0 Entrypoints', 'L1 Orchestration', 'L2 Services', 'L3 Domain', 'L4 Core Primitives'];
      for (const [l, arr] of byL.entries()) {
        const minX = Math.min(...arr.map(n => n.x)) - 84, maxX = Math.max(...arr.map(n => n.x)) + 84;
        const minY = Math.min(...arr.map(n => n.y)) - 56, maxY = Math.max(...arr.map(n => n.y)) + 56;
        ctx.fillStyle = isLight ? 'rgba(17,18,22,0.03)' : 'rgba(255,255,255,0.026)'; ctx.strokeStyle = isLight ? 'rgba(17,18,22,0.08)' : 'rgba(255,255,255,0.07)';
        ctx.lineWidth = 1.1 / S.cam.zoom; ctx.beginPath(); ctx.roundRect(minX, minY, maxX - minX, maxY - minY, 15); ctx.fill(); ctx.stroke();
        ctx.fillStyle = isLight ? '#52556a' : '#989eb0'; ctx.font = '700 11px ui-sans-serif, system-ui'; ctx.textAlign = 'center';
        ctx.fillText(names[l] || ('L' + l + ' Core'), (minX + maxX) / 2, minY + 21); ctx.textAlign = 'left';
      }
    } else if (S.layout === 'radial') {
      for (const [rad, lbl, col] of [[185,'Hop 1 Direct','#fbbf24'],[330,'Hop 2-3','#5899ff'],[470,'Other','#666c80']]) {
        ctx.strokeStyle = col + '33'; ctx.setLineDash([6, 6]); ctx.lineWidth = 1.2 / S.cam.zoom; ctx.beginPath(); ctx.arc(0, 0, rad, 0, Math.PI * 2); ctx.stroke(); ctx.setLineDash([]);
        ctx.fillStyle = col + 'bb'; ctx.font = '600 10px ui-sans-serif, system-ui'; ctx.fillText(lbl, 8, -rad + 14);
      }
    }

    for (const e of S.edges) {
      if (!visSet.has(e.source) || !visSet.has(e.target)) continue;
      const a = S.nodeMap.get(e.source), b = S.nodeMap.get(e.target); if (!a || !b) continue;
      const key = e.source + '->' + e.target, isTrace = S.traceIsolation && S.traceIsolation.edges.has(key);
      const touches = (S.activeFile && (e.source === S.activeFile || e.target === S.activeFile)) || (S.hoveredId && (e.source === S.hoveredId || e.target === S.hoveredId));
      let stroke = isLight ? 'rgba(17,18,22,0.15)' : 'rgba(152,158,176,0.20)', lw = 1.1;
      if (S.traceIsolation) { stroke = isTrace ? '#9d74ff' : 'rgba(152,158,176,0.04)'; lw = isTrace ? 2.5 : 0.7; }
      else if (S.overlay === 'cycles') { stroke = e.in_cycle ? '#fb7185' : 'rgba(152,158,176,0.06)'; lw = e.in_cycle ? 2.4 : 0.7; }
      else if (touches) { stroke = (e.target === S.activeFile || e.target === S.hoveredId) ? '#fbbf24' : '#9d74ff'; lw = 2.0; }
      const dx = b.x - a.x, dy = b.y - a.y, dist = Math.hypot(dx, dy) || 1;
      const mx = (a.x + b.x) / 2 - (dy / dist) * 14, my = (a.y + b.y) / 2 + (dx / dist) * 14;
      ctx.strokeStyle = stroke; ctx.lineWidth = lw / Math.sqrt(S.cam.zoom);
      ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.quadraticCurveTo(mx, my, b.x, b.y); ctx.stroke();
      if (S.showArrows && (isTrace || touches || (S.overlay === 'cycles' && e.in_cycle))) {
        const ang = Math.atan2(b.y - my, b.x - mx), ax = b.x - Math.cos(ang) * (b.r + 5), ay = b.y - Math.sin(ang) * (b.r + 5);
        ctx.fillStyle = stroke; ctx.beginPath(); ctx.moveTo(ax, ay);
        ctx.lineTo(ax - Math.cos(ang - 0.42) * 8, ay - Math.sin(ang - 0.42) * 8);
        ctx.lineTo(ax - Math.cos(ang + 0.42) * 8, ay - Math.sin(ang + 0.42) * 8);
        ctx.closePath(); ctx.fill();
      }
    }

    if (S.overlay === 'coupling') {
      for (const c of S.couplings) {
        if (!visSet.has(c.file_a) || !visSet.has(c.file_b)) continue;
        const a = S.nodeMap.get(c.file_a), b = S.nodeMap.get(c.file_b); if (!a || !b) continue;
        const dx = b.x - a.x, dy = b.y - a.y, dist = Math.hypot(dx, dy) || 1;
        ctx.save(); ctx.strokeStyle = c.hidden ? '#c084fc' : '#38bdf8'; ctx.setLineDash([7, 5]); ctx.lineWidth = 2.1 / Math.sqrt(S.cam.zoom);
        ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.quadraticCurveTo((a.x + b.x) / 2 - (dy / dist) * 26, (a.y + b.y) / 2 + (dx / dist) * 26, b.x, b.y); ctx.stroke(); ctx.restore();
      }
    }

    for (const n of vis) {
      const col = nodeColor(n), alpha = nodeAlpha(n), isSel = n.id === S.activeFile, isHov = n.id === S.hoveredId;
      ctx.save(); ctx.globalAlpha = alpha;
      if (isSel || isHov || (S.overlay === 'hotspots' && n.hotspot_score >= 75)) {
        ctx.beginPath(); ctx.arc(n.x, n.y, n.r + (isSel ? 8 : 5), 0, Math.PI * 2); ctx.fillStyle = col + '3a'; ctx.fill();
      }
      ctx.beginPath(); ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2); ctx.fillStyle = col; ctx.fill();
      ctx.lineWidth = isSel ? 2.5 : 1.4; ctx.strokeStyle = isSel ? '#fff' : (isLight ? '#fff' : '#111216'); ctx.stroke();
      if (S.cam.zoom >= S.textFade || isSel || isHov || n.in_degree >= 2) {
        ctx.font = `${isSel ? 700 : 600} 11px ui-monospace, Consolas, monospace`;
        const tw = ctx.measureText(n.label).width, px = n.x - tw / 2 - 5, py = n.y + n.r + 5;
        ctx.fillStyle = isLight ? 'rgba(255,255,255,0.92)' : 'rgba(17,18,22,0.88)';
        ctx.strokeStyle = isSel ? col : (isLight ? 'rgba(17,18,22,0.14)' : 'rgba(255,255,255,0.10)');
        ctx.lineWidth = 1; ctx.beginPath(); ctx.roundRect(px, py, tw + 10, 17, 5); ctx.fill(); ctx.stroke();
        ctx.fillStyle = isLight ? '#18181f' : '#e8eaf0'; ctx.fillText(n.label, px + 5, py + 12);
      }
      ctx.restore();
    }
    ctx.restore();
    drawMinimap(vis, w, h);
  }

  function drawMinimap(vis, viewW, viewH) {
    const mw = miniCanvas.width, mh = miniCanvas.height; mctx.clearRect(0, 0, mw, mh); if (!vis.length) return;
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    for (const n of vis) { minX = Math.min(minX, n.x); maxX = Math.max(maxX, n.x); minY = Math.min(minY, n.y); maxY = Math.max(maxY, n.y); }
    minX -= 45; maxX += 45; minY -= 45; maxY += 45;
    const scale = Math.min(mw / Math.max(1, maxX - minX), mh / Math.max(1, maxY - minY));
    const ox = (mw - (maxX - minX) * scale) / 2 - minX * scale, oy = (mh - (maxY - minY) * scale) / 2 - minY * scale;
    for (const n of vis) { mctx.fillStyle = nodeColor(n); mctx.globalAlpha = nodeAlpha(n); mctx.beginPath(); mctx.arc(n.x * scale + ox, n.y * scale + oy, n.id === S.activeFile ? 3 : 2, 0, Math.PI * 2); mctx.fill(); }
    mctx.globalAlpha = 1;
    const tl = screenToWorld(0, 0), br = screenToWorld(viewW, viewH);
    mctx.strokeStyle = '#9d74ff'; mctx.lineWidth = 1.2; mctx.strokeRect(tl.x * scale + ox, tl.y * scale + oy, (br.x - tl.x) * scale, (br.y - tl.y) * scale);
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
      for (let i = S.treemapRects.length - 1; i >= 0; i--) { const r = S.treemapRects[i]; if (sx >= r.x && sx <= r.x + r.w && sy >= r.y && sy <= r.y + r.h) return r.node; }
      return null;
    }
    const w = screenToWorld(sx, sy), vis = visibleNodes();
    for (let i = vis.length - 1; i >= 0; i--) if (Math.hypot(w.x - vis[i].x, w.y - vis[i].y) <= vis[i].r + 7) return vis[i];
    return null;
  }

  canvas.addEventListener('mousedown', e => {
    const rect = canvas.getBoundingClientRect(), sx = e.clientX - rect.left, sy = e.clientY - rect.top, hit = hitNode(sx, sy);
    if (S.layout === 'treemap') { if (hit) openFileTab(hit.id, { focusGraphOnly: !e.shiftKey }); return; }
    if (hit) { S.draggingNode = hit; S._dragMoved = false; }
    else { S.panning = true; S.panStart = { x: sx, y: sy, cx: S.cam.x, cy: S.cam.y }; }
  });
  canvas.addEventListener('dblclick', e => {
    const rect = canvas.getBoundingClientRect(), hit = hitNode(e.clientX - rect.left, e.clientY - rect.top);
    if (hit) openFileTab(hit.id);
  });
  window.addEventListener('mousemove', e => {
    const rect = canvas.getBoundingClientRect(), sx = e.clientX - rect.left, sy = e.clientY - rect.top;
    if (S.draggingNode) { const w = screenToWorld(sx, sy); S.draggingNode.x = S.draggingNode.tx = w.x; S.draggingNode.y = S.draggingNode.ty = w.y; S._dragMoved = true; drawGraph(); return; }
    if (S.panning) { S.cam.x = S.panStart.cx + (sx - S.panStart.x); S.cam.y = S.panStart.cy + (sy - S.panStart.y); drawGraph(); return; }
    if (e.target === canvas) {
      const hit = hitNode(sx, sy), prev = S.hoveredId; S.hoveredId = hit ? hit.id : null;
      canvas.style.cursor = hit ? 'pointer' : (S.layout === 'treemap' ? 'default' : 'grab');
      if (prev !== S.hoveredId) drawGraph();
    }
  });
  window.addEventListener('mouseup', () => {
    if (S.draggingNode && !S._dragMoved) openFileTab(S.draggingNode.id, { focusGraphOnly: true });
    S.draggingNode = null; S.panning = false;
  });
  canvas.addEventListener('wheel', e => {
    if (S.layout === 'treemap') return;
    e.preventDefault();
    const rect = canvas.getBoundingClientRect(), sx = e.clientX - rect.left, sy = e.clientY - rect.top, before = screenToWorld(sx, sy);
    S.cam.zoom = Math.max(0.22, Math.min(2.6, S.cam.zoom * (e.deltaY < 0 ? 1.12 : 0.89)));
    S.cam.x = sx - before.x * S.cam.zoom; S.cam.y = sy - before.y * S.cam.zoom;
    $('zoomLabel').textContent = Math.round(S.cam.zoom * 100) + '%'; drawGraph();
  }, { passive: false });

  // Physics gear controls + Time-Lapse
  $('btnPhysicsGear').addEventListener('click', () => $('physicsPanel').classList.toggle('open'));
  $('btnClosePhysics').addEventListener('click', () => $('physicsPanel').classList.remove('open'));
  $('slRepel').addEventListener('input', e => { S.repelForce = Number(e.target.value); $('valRepel').textContent = e.target.value; S.simTicks = 45; });
  $('slLink').addEventListener('input', e => { S.linkDist = Number(e.target.value); $('valLink').textContent = e.target.value; S.simTicks = 45; });
  $('slFade').addEventListener('input', e => { S.textFade = Number(e.target.value); $('valFade').textContent = e.target.value; drawGraph(); });
  $('toggleTests').addEventListener('change', e => { S.showTests = e.target.checked; renderLeftPane(); computeTargetPositions(); fitView(); });
  $('toggleArrows').addEventListener('change', e => { S.showArrows = e.target.checked; drawGraph(); });
  $('btnTimeLapse').addEventListener('click', () => {
    const maxL = Math.max(...S.nodes.map(n => n.layer || 0), 1);
    let cur = maxL;
    S.timeLapseLayer = cur; drawGraph();
    toast('Playing architecture layer time-lapse...');
    const iv = setInterval(() => {
      cur--;
      if (cur < 0) { S.timeLapseLayer = null; clearInterval(iv); drawGraph(); toast('Time-lapse complete'); return; }
      S.timeLapseLayer = cur; drawGraph();
    }, 360);
  });

  document.querySelectorAll('[data-layout]').forEach(b => b.addEventListener('click', () => setLayout(b.dataset.layout)));
  document.querySelectorAll('[data-overlay]').forEach(b => b.addEventListener('click', () => setOverlay(b.dataset.overlay)));
  $('btnZoomIn').addEventListener('click', () => { S.cam.zoom = Math.min(2.6, S.cam.zoom * 1.18); $('zoomLabel').textContent = Math.round(S.cam.zoom*100)+'%'; drawGraph(); });
  $('btnZoomOut').addEventListener('click', () => { S.cam.zoom = Math.max(0.22, S.cam.zoom * 0.84); $('zoomLabel').textContent = Math.round(S.cam.zoom*100)+'%'; drawGraph(); });
  $('btnFit').addEventListener('click', fitView);
  $('btnClearTrace').addEventListener('click', () => { S.traceIsolation = null; $('traceBanner').classList.remove('show'); drawGraph(); });
  $('btnExportPng').addEventListener('click', () => { const a = document.createElement('a'); a.download = `${S.overview.workspace_name}-${S.layout}.png`; a.href = canvas.toDataURL('image/png'); a.click(); toast('PNG exported'); });
  $('btnCopyMermaid').addEventListener('click', async () => { const h = S.health || await api('/api/health'); S.health = h; await navigator.clipboard.writeText(h.architecture.mermaid); toast('Mermaid copied'); });

  // -----------------------------------------------------------------------
  // WIKI, ASK, TRACE, HEALTH, PACK, MCP VIEWS
  // -----------------------------------------------------------------------
  async function loadWiki() {
    if (!S.wiki) S.wiki = await api('/api/wiki');
    const w = S.wiki, ov = w.overview;
    $('wikiBody').innerHTML = `
      <div class="page-head">
        <div><h1 class="page-title">${esc(w.workspace_name)} — Living DeepWiki</h1><div class="page-sub">Zero-LLM, always-fresh documentation generated from your code vault</div></div>
        <div style="display:flex;gap:8px"><button class="btn" id="btnWCopy">Copy Mermaid</button><button class="btn btn-primary" id="btnWDl">Export .md</button></div>
      </div>
      <div class="grid-4">
        <div class="card"><div style="font-size:11px;color:var(--text-dim)">Vault Files</div><div style="font-size:22px;font-weight:800">${ov.files}</div></div>
        <div class="card"><div style="font-size:11px;color:var(--text-dim)">Clusters</div><div style="font-size:22px;font-weight:800">${ov.clusters}</div></div>
        <div class="card"><div style="font-size:11px;color:var(--text-dim)">Arch Tiers</div><div style="font-size:22px;font-weight:800">${ov.layers}</div></div>
        <div class="card"><div style="font-size:11px;color:var(--text-dim)">Health</div><div style="font-size:22px;font-weight:800;color:var(--emerald)">${esc(ov.health_grade)} · ${ov.health_score}</div></div>
      </div>
      <div class="card">
        <div class="card-title"><span>Start Reading Here — Guided Vault Path</span></div>
        <div style="display:flex;flex-direction:column;gap:8px">
          ${(w.reading_path || []).map(st => `<div class="step-card" data-open-file="${esc(st.path)}" data-preview="${esc(st.path)}">
            <div class="step-num">${st.step}</div>
            <div><strong style="font-family:var(--font-mono)">${esc(st.path)}</strong> <span class="pill pill-accent">${esc(st.role)}</span> <span class="pill">${st.dependents} backlinks</span>
              <div style="font-size:12px;color:var(--text-muted);margin-top:2px">${esc(st.summary)}</div></div>
            <button class="btn btn-sm">Open Tab</button>
          </div>`).join('')}
        </div>
      </div>
      <div class="card">
        <div class="card-title"><span>Top Public API Cheat Sheet</span></div>
        <table class="table"><thead><tr><th>Symbol</th><th>Kind</th><th>File</th><th>Callers</th></tr></thead><tbody>
          ${(w.top_api || []).slice(0, 12).map(s => `<tr class="click-row" data-open-file="${esc(s.path)}" data-preview="${esc(s.path)}"><td style="font-family:var(--font-mono);font-weight:600">${esc(s.name)}</td><td><span class="pill">${esc(s.kind)}</span></td><td style="font-family:var(--font-mono);color:var(--text-muted)">${esc(s.path)}:${s.lineno}</td><td><span class="pill pill-warn">${s.callers}</span></td></tr>`).join('')}
        </tbody></table>
      </div>
    `;
    $('btnWCopy').addEventListener('click', async () => { await navigator.clipboard.writeText(w.mermaid); toast('Mermaid copied'); });
    $('btnWDl').addEventListener('click', () => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([w.markdown], { type: 'text/markdown' })); a.download = `${w.workspace_name}-wiki.md`; a.click(); });
    $('wikiBody').querySelectorAll('[data-open-file]').forEach(el => el.addEventListener('click', () => openFileTab(el.dataset.openFile)));
    bindHoverPreview($('wikiBody'));
  }

  async function runSearch() {
    const q = $('searchInput').value.trim(); if (!q) return;
    $('searchMeta').textContent = 'Searching...';
    const data = await api('/api/ask?q=' + encodeURIComponent(q));
    $('searchMeta').textContent = `${data.results.length} hits · ${data.latency_ms} ms`;
    $('askSummaryBox').innerHTML = data.summary_bullets.length ? `<div class="lore-card">
      <div class="card-title" style="margin:0"><span>Grounded Vault Answer (Zero-LLM)</span><span class="pill pill-accent">${data.latency_ms} ms</span></div>
      <ul style="margin:0 0 6px 16px;padding:0;display:flex;flex-direction:column;gap:4px;font-size:12.5px">${data.summary_bullets.map(b => `<li>${esc(b)}</li>`).join('')}</ul>
      <div class="chip-list">${data.matched_symbols.map(s => `<span class="chip chip-hop1" data-open-file="${esc(s.path)}" data-preview="${esc(s.path)}">${esc(s.name)} (${s.callers})</span>`).join('')}</div>
    </div>` : '';
    $('searchResults').innerHTML = data.results.map((r, i) => `<div class="card">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px;flex-wrap:wrap">
        <div><span class="pill pill-accent">#${i + 1}</span> <strong style="font-family:var(--font-mono);cursor:pointer;margin-left:5px" data-open-file="${esc(r.path)}" data-preview="${esc(r.path)}">${esc(r.path)}</strong> <span class="pill">score ${r.score}</span> ${r.savings_pct > 0 ? `<span class="pill pill-good">${r.savings_pct}% saved</span>` : ''}</div>
        <button class="btn btn-sm" data-open-file="${esc(r.path)}">Open Tab</button>
      </div>
      ${r.chunk ? `<pre class="code">${highlightCode(r.chunk)}</pre>` : ''}
    </div>`).join('');
    ['askSummaryBox', 'searchResults'].forEach(id => {
      $(id).querySelectorAll('[data-open-file]').forEach(el => el.addEventListener('click', () => openFileTab(el.dataset.openFile)));
      bindHoverPreview($(id));
    });
  }
  $('btnRunSearch').addEventListener('click', runSearch);
  $('searchInput').addEventListener('keydown', e => { if (e.key === 'Enter') runSearch(); });

  async function runTrace() {
    const src = $('traceSrc').value.trim(), dst = $('traceDst').value.trim(), depth = $('traceDepth').value;
    if (!src) { toast('Enter a source file or symbol'); return; }
    const data = await api(`/api/trace?source=${encodeURIComponent(src)}&target=${encodeURIComponent(dst)}&depth=${depth}`);
    S.lastTrace = data; $('btnTraceIsolate').disabled = !data.subgraph_nodes.length; $('btnTraceMermaid').disabled = !data.mermaid;
    if (!data.found) { $('traceOutput').innerHTML = `<div class="card" style="color:var(--amber)">No path found.</div>`; return; }
    if (data.mode === 'path') {
      $('traceOutput').innerHTML = data.steps.map((steps, idx) => `<div class="card" style="margin-bottom:12px"><div class="card-title"><span>Path #${idx + 1} (${steps.length} hops)</span></div><div class="flow-chain">${data.paths[idx].map((p, pi) => `<div class="flow-node ${pi === 0 ? 'src' : pi === data.paths[idx].length - 1 ? 'dst' : ''}" data-open-file="${esc(p)}" data-preview="${esc(p)}">${esc(p)}</div>${pi < steps.length ? `<div class="flow-arrow"><span>${esc(steps[pi].kind)}</span><span>──&gt;</span></div>` : ''}`).join('')}</div></div>`).join('');
    } else {
      $('traceOutput').innerHTML = `<div class="card"><div class="card-title"><span>Downstream Tree (${data.subgraph_nodes.length} files)</span></div>${Object.entries(data.levels || {}).map(([lvl, arr]) => `<div style="margin-bottom:9px"><div style="font-size:10.5px;color:var(--text-dim);margin-bottom:4px">HOP ${lvl}</div><div class="chip-list">${arr.map(p => `<span class="chip" data-open-file="${esc(p)}" data-preview="${esc(p)}">${esc(p)}</span>`).join('')}</div></div>`).join('')}</div>`;
    }
    $('traceOutput').querySelectorAll('[data-open-file]').forEach(el => el.addEventListener('click', () => openFileTab(el.dataset.openFile)));
    bindHoverPreview($('traceOutput'));
  }
  $('btnRunTrace').addEventListener('click', runTrace);
  $('btnTraceIsolate').addEventListener('click', () => {
    if (!S.lastTrace) return;
    S.traceIsolation = { nodes: new Set(S.lastTrace.subgraph_nodes || []), edges: new Set((S.lastTrace.subgraph_edges || []).map(e => e.source + '->' + e.target)) };
    $('traceBannerText').textContent = `Isolated flow (${S.traceIsolation.nodes.size} files)`; $('traceBanner').classList.add('show');
    openViewTab('graph'); if (S.layout === 'treemap') setLayout('constellation'); else drawGraph();
  });
  $('btnTraceMermaid').addEventListener('click', async () => { if (S.lastTrace) { await navigator.clipboard.writeText(S.lastTrace.mermaid); toast('Trace Mermaid copied'); } });

  async function loadHealth(refresh = false) {
    const h = await api('/api/health' + (refresh ? '?refresh=1' : '')); S.health = h;
    const s = h.summary, score = h.score || 0, col = score >= 88 ? '#34d399' : score >= 70 ? '#fbbf24' : '#fb7185';
    $('healthBody').innerHTML = `
      <div class="page-head">
        <div><h1 class="page-title">Architecture Health &amp; Behavioral Risk</h1><div class="page-sub">Tarjan cycles, Churn &times; Coupling hotspots, CodeScene temporal coupling, bus-factor silos &amp; secret guard</div></div>
        <div style="display:flex;gap:8px"><button class="btn" id="btnHMap">Open Hotspot Treemap</button><button class="btn btn-primary" id="btnHRef">Re-Audit</button></div>
      </div>
      <div class="card health-hero">
        <div class="gauge-box">
          <svg width="156" height="156" viewBox="0 0 164 164"><circle cx="82" cy="82" r="68" fill="none" stroke="rgba(152,158,176,0.14)" stroke-width="12"/>
            <circle cx="82" cy="82" r="68" fill="none" stroke="${col}" stroke-width="12" stroke-linecap="round" stroke-dasharray="427.26" stroke-dashoffset="${427.26 * (1 - score / 100)}" transform="rotate(-90 82 82)"/></svg>
          <div class="gauge-center"><div class="gauge-score">${score}</div><div style="font-size:12px;font-weight:700;color:var(--text-muted)">Grade ${esc(h.grade)}</div></div>
        </div>
        <div class="grid-4">
          <div class="card" style="background:var(--bg);padding:10px"><div style="font-size:11px;color:var(--text-dim)">Tiers</div><div style="font-size:20px;font-weight:800">${s.layers}</div></div>
          <div class="card" style="background:var(--bg);padding:10px"><div style="font-size:11px;color:var(--text-dim)">Cycles</div><div style="font-size:20px;font-weight:800;color:${s.cycles ? 'var(--rose)' : 'var(--emerald)'}">${s.cycles}</div></div>
          <div class="card" style="background:var(--bg);padding:10px"><div style="font-size:11px;color:var(--text-dim)">Hidden Couplings</div><div style="font-size:20px;font-weight:800;color:var(--accent-hi)">${s.hidden_couplings || 0}</div></div>
          <div class="card" style="background:var(--bg);padding:10px"><div style="font-size:11px;color:var(--text-dim)">Secrets</div><div style="font-size:20px;font-weight:800;color:${s.secrets ? 'var(--rose)' : 'var(--emerald)'}">${s.secrets}</div></div>
        </div>
      </div>
      <div class="card"><div class="card-title"><span>Churn &times; Coupling Hotspot Matrix</span></div>
        <table class="table"><thead><tr><th>Module</th><th>Risk Score</th><th>Commits</th><th>Backlinks</th><th>Imports</th><th>Symbols</th></tr></thead><tbody>
          ${(h.hotspots || []).slice(0, 12).map(r => { const c = heatColor(r.score); return `<tr class="click-row" data-open-file="${esc(r.path)}" data-preview="${esc(r.path)}"><td style="font-family:var(--font-mono);font-weight:600">${esc(r.path)}</td><td><span class="bar-track"><span class="bar-fill" style="width:${r.score}%;background:${c}"></span></span> <b style="margin-left:6px;color:${c}">${r.score}</b></td><td>${r.commits}</td><td>${r.in_degree}</td><td>${r.out_degree}</td><td>${r.symbols}</td></tr>`; }).join('')}
        </tbody></table>
      </div>
      <div class="grid-3">
        <div class="card"><div class="card-title"><span>Circular Deps</span><span class="pill">${h.cycles.length}</span></div>${h.cycles.length ? h.cycles.map(c => `<div class="chip chip-cycle">${esc(c.join(' -> '))}</div>`).join('') : '<span style="color:var(--emerald);font-size:12px">Zero circular dependencies.</span>'}</div>
        <div class="card"><div class="card-title"><span>Orphan Modules</span><span class="pill">${h.orphans.length}</span></div><div class="chip-list">${h.orphans.length ? h.orphans.map(o => `<span class="chip" data-open-file="${esc(o)}">${esc(o)}</span>`).join('') : '<span style="color:var(--emerald);font-size:12px">No orphan modules.</span>'}</div></div>
        <div class="card"><div class="card-title"><span>Secret Leak Guard</span><span class="pill">${h.secrets.length}</span></div>${h.secrets.length ? h.secrets.map(sec => `<div class="chip chip-cycle">${esc(sec.path)}:${sec.line} [${esc(sec.kind)}]</div>`).join('') : '<span style="color:var(--emerald);font-size:12px">Zero hardcoded credentials.</span>'}</div>
      </div>
    `;
    $('btnHRef').addEventListener('click', () => loadHealth(true));
    $('btnHMap').addEventListener('click', () => { openViewTab('graph'); setOverlay('hotspots'); setLayout('treemap'); });
    $('healthBody').querySelectorAll('[data-open-file]').forEach(el => el.addEventListener('click', () => openFileTab(el.dataset.openFile)));
    bindHoverPreview($('healthBody'));
  }

  function renderPackPicker() {
    $('packPickCount').textContent = S.packChecked.size ? `${S.packChecked.size} picked` : 'auto';
    $('packFilePicker').innerHTML = S.nodes.slice().sort((a, b) => (a.is_test - b.is_test) || (b.pagerank - a.pagerank)).map(n => `<label class="pack-file-row"><input type="checkbox" data-pf="${esc(n.id)}" ${S.packChecked.has(n.id) ? 'checked' : ''} /><i class="dot" style="background:${LANG_COLORS[n.language] || '#9d74ff'}"></i><span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(n.id)}</span></label>`).join('');
    $('packFilePicker').querySelectorAll('[data-pf]').forEach(cb => cb.addEventListener('change', () => {
      if (cb.checked) S.packChecked.add(cb.dataset.pf); else S.packChecked.delete(cb.dataset.pf);
      $('packPickCount').textContent = S.packChecked.size ? `${S.packChecked.size} picked` : 'auto';
    }));
  }
  document.querySelectorAll('[data-recipe]').forEach(b => b.addEventListener('click', () => {
    const r = b.dataset.recipe; S.packChecked.clear();
    if (r === 'bookmarks') (S.vault.bookmarks || []).forEach(p => S.packChecked.add(p));
    else if (r === 'hotspots') S.nodes.filter(n => !n.is_test).slice().sort((a, b) => b.hotspot_score - a.hotspot_score).slice(0, 5).forEach(n => S.packChecked.add(n.id));
    renderPackPicker(); runPack();
  }));
  async function runPack() {
    const q = $('packQuery').value.trim(), budget = $('packBudget').value, top = $('packTop').value, fmt = $('packFmt').value, redact = $('packRedact').checked ? '1' : '0';
    const fp = S.packChecked.size ? `&files=${encodeURIComponent([...S.packChecked].join(','))}` : '';
    const d = await api(`/api/pack?q=${encodeURIComponent(q)}&budget=${budget}&top=${top}&format=${fmt}&redact=${redact}${fp}`);
    S.lastPack = d; $('packOutput').textContent = d.content;
    $('packShieldPill').textContent = d.secrets_redacted > 0 ? `${d.secrets_redacted} redacted` : (redact === '1' ? 'Secret Shield Clean' : 'Redaction OFF');
    $('packMetrics').innerHTML = `<span class="pill">${d.files_included.length}/${d.total_workspace_files} files</span><span class="pill pill-accent">~${d.estimated_tokens.toLocaleString()} tok</span><span class="pill pill-good">${d.compression_ratio}x smaller</span>`;
  }
  $('btnRunPack').addEventListener('click', runPack);
  $('btnCopyPack').addEventListener('click', async () => { if (!S.lastPack) await runPack(); await navigator.clipboard.writeText(S.lastPack.content); toast('Copied context pack'); });
  $('btnDownloadPack').addEventListener('click', async () => { if (!S.lastPack) await runPack(); const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([S.lastPack.content], { type: 'text/plain' })); a.download = `codelore-pack.${S.lastPack.format}`; a.click(); });

  function fillMcpPreset(name) {
    const f = (S.nodes.find(n => !n.is_test) || S.nodes[0] || { id: 'main.py' }).id;
    const presets = { codelore_map: { budget_chars: 4000 }, codelore_search: { query: f.split('/').pop().replace(/\.[^.]+$/, ''), top_k: 5 }, codelore_symbol: { name: 'main' }, codelore_callers: { symbol: 'main' }, codelore_read_chunks: { path: f, budget_chars: 3000 }, codelore_deps: { path: f }, codelore_impact: { target: f, max_depth: 3 }, codelore_diff_context: {}, codelore_health: { include_secrets: true }, codelore_trace: { source: f, max_depth: 4 }, codelore_wiki: { format: 'markdown' }, codelore_coupling: { max_commits: 200 }, codelore_pack: { query: '', budget_tokens: 4000, format: 'xml' }, codelore_patch: { path: f, search: '', replace: '', dry_run: true } };
    $('mcpToolArgs').value = JSON.stringify(presets[name] || {});
    const spec = (S.overview && S.overview.mcp_tools || []).find(t => t.name === name);
    $('mcpToolDesc').textContent = spec ? spec.description : '';
  }
  $('mcpToolSelect').addEventListener('change', e => fillMcpPreset(e.target.value));
  async function loadMcpSetup(write = false) {
    const client = $('mcpClient').value, use_python = $('mcpUsePython').checked;
    const d = await api('/api/setup', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ client, use_python, write }) });
    $('mcpConfigOut').textContent = client === 'codex' ? d.toml : d.json;
    if (write && d.written_path) toast('Wrote ' + d.written_path);
  }
  $('mcpClient').addEventListener('change', () => loadMcpSetup(false));
  $('mcpUsePython').addEventListener('change', () => loadMcpSetup(false));
  $('btnCopyMcp').addEventListener('click', async () => { await navigator.clipboard.writeText($('mcpConfigOut').textContent); toast('Config copied'); });
  $('btnWriteMcp').addEventListener('click', () => loadMcpSetup(true));
  async function loadDiff() {
    const d = await api('/api/diff'), el = $('diffPanel');
    if (d.error) { el.innerHTML = `<div style="color:var(--text-muted)">${esc(d.error)}</div>`; return; }
    const ch = d.changed_files || [], tests = d.recommended_tests || [], cmd = tests.length ? `pytest ${tests.join(' ')}` : '';
    el.innerHTML = `<div style="display:flex;gap:7px"><span class="pill">${ch.length} changed</span><span class="pill pill-warn">${(d.all_direct_dependents || []).length} dependents</span><span class="pill pill-good">${tests.length} tests</span></div>${ch.length ? `<div class="chip-list">${ch.map(f => `<span class="chip" data-open-file="${esc(f)}">${esc(f)}</span>`).join('')}</div>` : '<div style="color:var(--emerald);font-size:12px">Working tree clean.</div>'}${cmd ? `<pre class="code" style="padding:7px 10px">${esc(cmd)}</pre>` : ''}`;
    el.querySelectorAll('[data-open-file]').forEach(c => c.addEventListener('click', () => openFileTab(c.dataset.openFile)));
  }
  $('btnRefreshDiff').addEventListener('click', loadDiff);
  $('btnCallMcp').addEventListener('click', async () => {
    const name = $('mcpToolSelect').value; let args = {};
    try { args = JSON.parse($('mcpToolArgs').value || '{}'); } catch (_) { toast('Invalid JSON'); return; }
    const res = await api('/api/mcp/call', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name, arguments: args }) });
    $('mcpLatPill').textContent = `${res.latency_ms} ms`; $('mcpCallOut').textContent = res.text;
  });

  // -----------------------------------------------------------------------
  // SIDEBAR TOGGLES, QUICK SWITCHER & SHORTCUTS
  // -----------------------------------------------------------------------
  function toggleLeft() { $('leftPane').classList.toggle('collapsed'); setTimeout(() => { resizeCanvas(); drawGraph(); }, 190); }
  function toggleRight() { $('rightPane').classList.toggle('collapsed'); setTimeout(() => { resizeCanvas(); drawGraph(); drawLocalGraph(); }, 190); }
  $('btnToggleLeft').addEventListener('click', toggleLeft);
  $('btnToggleRight').addEventListener('click', toggleRight);
  $('btnTheme').addEventListener('click', () => { document.documentElement.setAttribute('data-theme', document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark'); drawGraph(); drawLocalGraph(); });
  $('btnGuide').addEventListener('click', () => $('guideModal').classList.add('open'));
  $('btnCloseGuide').addEventListener('click', () => $('guideModal').classList.remove('open'));
  $('guideModal').addEventListener('click', e => { if (e.target === $('guideModal')) $('guideModal').classList.remove('open'); });

  function openPalette() { $('paletteModal').classList.add('open'); $('paletteInput').value = ''; renderPalette(''); $('paletteInput').focus(); }
  function closeModals() { $('paletteModal').classList.remove('open'); $('guideModal').classList.remove('open'); }
  function renderPalette(q) {
    const low = q.trim().toLowerCase();
    const cmds = [
      { label: 'Global Graph View', kind: 'view', run: () => openViewTab('graph') },
      { label: 'Living DeepWiki & Start Here', kind: 'view', run: () => openViewTab('wiki') },
      { label: 'CodeScene Hotspot Treemap', kind: 'layout', run: () => { openViewTab('graph'); setOverlay('hotspots'); setLayout('treemap'); } },
      { label: 'Layered Architectural Tiers', kind: 'layout', run: () => { openViewTab('graph'); setLayout('layered'); } },
      { label: 'Ask Codebase & Hybrid Search', kind: 'view', run: () => openViewTab('search') },
      { label: 'Architecture Health & Coupling', kind: 'view', run: () => openViewTab('health') },
      { label: 'Smart Context Packer', kind: 'view', run: () => openViewTab('pack') },
      { label: 'MCP Connect (14 Tools) & Git Diff', kind: 'view', run: () => openViewTab('mcp') }
    ];
    const files = S.nodes.map(n => ({ label: n.id, kind: (S.vault.bookmarks || []).includes(n.id) ? '★ pin' : n.language, run: () => openFileTab(n.id) }));
    S.paletteItems = [...cmds, ...files].filter(it => !low || it.label.toLowerCase().includes(low)).slice(0, 14);
    S.paletteIdx = 0;
    $('paletteList').innerHTML = S.paletteItems.map((it, i) => `<div class="palette-item ${i === 0 ? 'active' : ''}" data-pi="${i}"><span style="font-family:${it.kind === 'view' || it.kind === 'layout' ? 'inherit' : 'var(--font-mono)'}">${esc(it.label)}</span><span class="pill">${esc(it.kind)}</span></div>`).join('');
    $('paletteList').querySelectorAll('.palette-item').forEach(el => el.addEventListener('click', () => { S.paletteItems[Number(el.dataset.pi)].run(); closeModals(); }));
  }
  $('btnQuickSwitch').addEventListener('click', openPalette);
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
    if ((e.ctrlKey || e.metaKey) && (e.key.toLowerCase() === 'k' || e.key.toLowerCase() === 'o')) { e.preventDefault(); openPalette(); return; }
    if (e.key === 'Escape') { closeModals(); return; }
    if (['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement.tagName)) return;
    if (e.key.toLowerCase() === 'b') toggleLeft();
    if (e.key.toLowerCase() === 'i') toggleRight();
    if (e.key === '1') setLayout('constellation');
    if (e.key === '2') setLayout('layered');
    if (e.key === '3') setLayout('radial');
    if (e.key === '4') setLayout('treemap');
  });

  function updateStatusBar() {
    if (!S.overview) return;
    $('sbVault').textContent = `${S.overview.workspace_name} · v${S.overview.version}`;
    $('sbStats').textContent = `${S.overview.stats.files} files · ${S.overview.stats.edges} links · ${S.overview.stats.symbols} symbols`;
    $('sbNotes').textContent = `${Object.keys(S.vault.notes || {}).length} lore notes · ${(S.vault.bookmarks || []).length} ★ pins`;
    $('sbScan').textContent = `${S.overview.stats.scan_ms} ms`;
  }

  // -----------------------------------------------------------------------
  // BOOTSTRAP
  // -----------------------------------------------------------------------
  async function loadOverview() {
    const [ov, vault] = await Promise.all([api('/api/overview'), api('/api/vault')]);
    S.overview = ov; S.vault = vault; S.couplings = ov.temporal_coupling || [];
    const hp = $('healthPill');
    hp.textContent = `Health ${ov.stats.health_grade} · ${ov.stats.health_score}`;
    hp.className = 'pill pill-btn ' + (ov.stats.health_score >= 88 ? 'pill-good' : ov.stats.health_score >= 70 ? 'pill-warn' : 'pill-bad');
    const issues = (ov.stats.cycles || 0) + (ov.stats.secrets || 0);
    $('healthBadge').style.display = issues > 0 ? 'grid' : 'none'; $('healthBadge').textContent = String(issues);
    $('mcpToolCount').textContent = `${ov.mcp_tools.length} MCP tools`;
    $('mcpToolSelect').innerHTML = ov.mcp_tools.map(t => `<option value="${esc(t.name)}">${esc(t.name)}</option>`).join('');
    $('fileDatalist').innerHTML = ov.nodes.map(n => `<option value="${esc(n.id)}"></option>`).join('');

    S.nodes = ov.nodes.map(n => ({ ...n, r: Math.max(8.5, Math.min(22, 8.5 + Math.sqrt(n.in_degree + 1) * 4.0 + (n.pagerank || 0) * 24)), x: NaN, y: NaN, vx: 0, vy: 0 }));
    S.edges = ov.edges; S.nodeMap = new Map(S.nodes.map(n => [n.id, n]));
    fillMcpPreset(ov.mcp_tools[0] ? ov.mcp_tools[0].name : 'codelore_map');

    const topHubs = ov.nodes.filter(n => !n.is_test).slice().sort((a, b) => b.pagerank - a.pagerank || b.in_degree - a.in_degree).slice(0, 6);
    $('searchSuggestions').innerHTML = '<span style="font-size:11px;color:var(--text-dim);align-self:center">Try asking:</span>' +
      topHubs.map(n => { const q = n.label.replace(/\.[^.]+$/, '').replace(/_/g, ' '); return `<span class="chip" data-sq="${esc(q)}">${esc(q)}</span>`; }).join('');
    $('searchSuggestions').querySelectorAll('[data-sq]').forEach(c => c.addEventListener('click', () => { $('searchInput').value = c.dataset.sq; runSearch(); }));

    renderTabBar(); renderLeftPane(); renderPackPicker(); updateStatusBar();
    resizeCanvas(); computeTargetPositions(); updateLegend(); fitView();

    // Auto-select top core hub for the Right Local Graph & Backlinks panel
    const qp = new URLSearchParams(window.location.search);
    if (qp.get('theme') === 'light') document.documentElement.setAttribute('data-theme', 'light');
    if (qp.get('physics') === '1') $('physicsPanel').classList.add('open');
    const reqFile = qp.get('file');
    const reqSelect = qp.get('select') || (topHubs[0] && topHubs[0].id);
    if (reqFile && S.nodeMap.has(reqFile)) {
      await openFileTab(reqFile);
    } else if (reqSelect && S.nodeMap.has(reqSelect)) {
      await openFileTab(reqSelect, { focusGraphOnly: true });
    }
    const reqLayout = qp.get('layout');
    if (reqLayout && ['constellation', 'layered', 'radial', 'treemap'].includes(reqLayout)) {
      S.layout = reqLayout;
      document.querySelectorAll('[data-layout]').forEach(b => b.classList.toggle('active', b.dataset.layout === reqLayout));
      $('minimapHud').style.display = reqLayout === 'treemap' ? 'none' : 'flex';
      computeTargetPositions();
      S.nodes.forEach(n => { if (Number.isFinite(n.tx)) { n.x = n.tx; n.y = n.ty; } });
      S.simTicks = 0; fitView();
    }
    const reqOverlay = qp.get('overlay');
    if (reqOverlay && ['language', 'hotspots', 'cycles', 'coupling', 'orphans'].includes(reqOverlay)) setOverlay(reqOverlay);
    const reqView = qp.get('view');
    if (reqView && VIEW_TITLES[reqView]) {
      openViewTab(reqView);
      if (reqView === 'search' && qp.get('q')) { $('searchInput').value = qp.get('q'); await runSearch(); }
    }
  }

  $('btnRescan').addEventListener('click', async () => {
    $('btnRescan').textContent = 'Scanning...';
    try {
      const r = await api('/api/rescan', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
      S.health = null; S.wiki = null; S.lastPack = null; S.previewCache.clear();
      await loadOverview(); toast(`Rescanned ${r.total} files in ${r.scan_ms} ms`);
    } finally { $('btnRescan').textContent = 'Rescan'; }
  });

  loadOverview().catch(err => toast('Load error: ' + err.message));
})();
</script>
</body>
</html>
"""
