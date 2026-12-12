"""Self-contained Local Codebase Knowledge Vault SPA for ``codelore ui`` (v2.6).

Native desktop-grade workspace architecture: slim ribbon, draggable split
handles, reorderable multi-tab leaves, split-right dual pane, borderless code
documents with interactive line numbers and live-preview Markdown Lore Notes,
Spatial Architecture Canvas (JSON Canvas 1.0 with 4-side magnetic ports,
marquee multi-select, group carry, undo/redo, minimap, drag-from-sidebar,
and right-click expand neighbors), Vault Bases property database, Deterministic
PR Review studio, live file sync, and IDE deep links. Zero CDN, 100% offline.
"""
from __future__ import annotations

OBSERVATORY_HTML = r"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>codelore — Local Codebase Knowledge Vault</title>
<style>
/* Native codelore Graphite + Ice-Sapphire token system */
:root {
  --bg-primary: #14161a;
  --bg-secondary: #101216;
  --bg-surface: #191c22;
  --bg-modifier-hover: rgba(255, 255, 255, 0.055);
  --bg-modifier-active: rgba(56, 189, 248, 0.12);
  --divider: rgba(255, 255, 255, 0.075);
  --divider-strong: rgba(255, 255, 255, 0.14);
  --text-normal: #dcdfe6;
  --text-muted: #8b92a1;
  --text-faint: #5b6270;
  --accent: #38bdf8;
  --accent-strong: #0ea5e9;
  --accent-text: #7dd3fc;
  --ok: #4ade80;
  --warn: #eab308;
  --err: #f87171;
  --code-bg: #0f1115;
  --shadow-pop: 0 12px 32px rgba(0, 0, 0, 0.52);
  --font-ui: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  --font-mono: "JetBrains Mono", "Cascadia Code", ui-monospace, SFMono-Regular, Consolas, Menlo, monospace;
  --left-w: 244px;
  --right-w: 296px;
}

[data-theme="light"] {
  --bg-primary: #ffffff;
  --bg-secondary: #f5f6f8;
  --bg-surface: #f8f9fb;
  --bg-modifier-hover: rgba(15, 23, 42, 0.05);
  --bg-modifier-active: rgba(2, 132, 199, 0.10);
  --divider: rgba(15, 23, 42, 0.085);
  --divider-strong: rgba(15, 23, 42, 0.16);
  --text-normal: #1a1d24;
  --text-muted: #5a6270;
  --text-faint: #8c93a3;
  --accent: #0284c7;
  --accent-strong: #0369a1;
  --accent-text: #0369a1;
  --ok: #16a34a;
  --warn: #ca8a04;
  --err: #dc2626;
  --code-bg: #f6f8fa;
  --shadow-pop: 0 10px 28px rgba(15, 23, 42, 0.12);
}

* { box-sizing: border-box; }
html, body {
  margin: 0; padding: 0; height: 100%; overflow: hidden;
  background: var(--bg-primary); color: var(--text-normal);
  font-family: var(--font-ui); font-size: 13px; line-height: 1.5;
  -webkit-font-smoothing: antialiased;
}
::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: rgba(139, 146, 161, 0.22); border-radius: 99px; }
::-webkit-scrollbar-thumb:hover { background: rgba(139, 146, 161, 0.42); }

/* Master Obsidian Workspace Frame */
.workspace {
  display: grid;
  grid-template-rows: 38px 1fr 22px;
  grid-template-columns: 42px 1fr;
  height: 100vh; width: 100vw;
}

/* Top Window Title / Tab Strip */
.titlebar-corner {
  grid-column: 1; grid-row: 1;
  background: var(--bg-secondary);
  border-right: 1px solid var(--divider);
  border-bottom: 1px solid var(--divider);
  display: grid; place-items: center;
}
.titlebar {
  grid-column: 2; grid-row: 1;
  background: var(--bg-secondary);
  border-bottom: 1px solid var(--divider);
  display: flex; align-items: stretch; justify-content: space-between;
  padding-right: 10px; min-width: 0;
}
.tab-container {
  display: flex; align-items: flex-end; gap: 1px;
  padding: 5px 8px 0; overflow-x: auto; flex: 1; min-width: 0;
}
.ws-tab {
  display: inline-flex; align-items: center; gap: 6px;
  height: 33px; padding: 0 11px; border-radius: 6px 6px 0 0;
  color: var(--text-muted); font-size: 12px; font-weight: 500;
  cursor: pointer; border: 1px solid transparent; border-bottom: none;
  max-width: 200px; white-space: nowrap; user-select: none;
  transition: background 0.1s, color 0.1s;
}
.ws-tab:hover { background: var(--bg-modifier-hover); color: var(--text-normal); }
.ws-tab.is-active {
  background: var(--bg-primary); color: var(--text-normal);
  border-color: var(--divider); position: relative;
}
.ws-tab.is-active::after {
  content: ""; position: absolute; left: 0; right: 0; bottom: -1px; height: 2px; background: var(--bg-primary);
}
.ws-tab-name { overflow: hidden; text-overflow: ellipsis; }
.ws-tab-x {
  width: 16px; height: 16px; border-radius: 4px; display: grid; place-items: center;
  font-size: 11px; color: var(--text-faint); opacity: 0;
}
.ws-tab:hover .ws-tab-x, .ws-tab.is-active .ws-tab-x { opacity: 0.75; }
.ws-tab-x:hover { background: var(--bg-modifier-hover); color: var(--text-normal); opacity: 1; }
.titlebar-actions { display: flex; align-items: center; gap: 4px; flex-shrink: 0; }

/* Slim Native Ribbon */
.workspace-ribbon {
  grid-column: 1; grid-row: 2;
  background: var(--bg-secondary);
  border-right: 1px solid var(--divider);
  display: flex; flex-direction: column; align-items: center;
  padding: 6px 0; gap: 2px; user-select: none;
}
.rib-icon {
  width: 32px; height: 32px; border-radius: 6px; border: none; background: transparent;
  color: var(--text-muted); display: grid; place-items: center; cursor: pointer;
  position: relative; transition: background 0.1s, color 0.1s;
}
.rib-icon svg { width: 16px; height: 16px; stroke-width: 1.7; }
.rib-icon:hover { background: var(--bg-modifier-hover); color: var(--text-normal); }
.rib-icon.is-active { color: var(--accent-text); background: var(--bg-modifier-active); }
.rib-sep { width: 20px; height: 1px; background: var(--divider); margin: 5px 0; }
.rib-flex { flex: 1; }

/* Main Horizontal Workspace Split (Left Dock | Handle | Root Split | Handle | Right Dock) */
.workspace-body {
  grid-column: 2; grid-row: 2;
  display: flex; min-width: 0; min-height: 0; overflow: hidden;
}

.mod-left-split {
  width: var(--left-w); flex-shrink: 0;
  background: var(--bg-secondary);
  display: flex; flex-direction: column; overflow: hidden;
}
.mod-left-split.is-collapsed { width: 0 !important; display: none; }

.mod-right-split {
  width: var(--right-w); flex-shrink: 0;
  background: var(--bg-secondary);
  display: flex; flex-direction: column; overflow: hidden;
}
.mod-right-split.is-collapsed { width: 0 !important; display: none; }

/* Real Draggable Obsidian Resize Handles */
.resize-handle {
  width: 1px; flex-shrink: 0; background: var(--divider);
  cursor: col-resize; position: relative; z-index: 15;
  transition: background 0.12s;
}
.resize-handle::after {
  content: ""; position: absolute; top: 0; bottom: 0; left: -3px; right: -3px;
}
.resize-handle:hover, .resize-handle.dragging { background: var(--accent); width: 2px; }
.resize-handle.hidden { display: none; }

/* Dock Headers */
.dock-header {
  height: 36px; flex-shrink: 0; padding: 0 8px;
  border-bottom: 1px solid var(--divider);
  display: flex; align-items: center; gap: 2px;
}
.dock-tab {
  height: 26px; padding: 0 9px; border-radius: 5px; border: none; background: transparent;
  color: var(--text-muted); font-family: inherit; font-size: 11.5px; font-weight: 500;
  cursor: pointer; transition: background 0.1s, color 0.1s;
}
.dock-tab:hover { background: var(--bg-modifier-hover); color: var(--text-normal); }
.dock-tab.is-active { background: var(--bg-modifier-hover); color: var(--text-normal); font-weight: 600; }

.dock-search { padding: 7px 8px; border-bottom: 1px solid var(--divider); }
.dock-body { flex: 1; overflow-y: auto; padding: 6px 6px 16px; }

/* Clean Native File Explorer Tree (Obsidian Minimal style) */
.nav-folder-title {
  display: flex; align-items: center; justify-content: space-between;
  padding: 4px 6px; margin-top: 4px; border-radius: 4px;
  font-size: 11.5px; font-weight: 600; color: var(--text-muted);
  cursor: pointer; user-select: none;
}
.nav-folder-title:hover { background: var(--bg-modifier-hover); color: var(--text-normal); }
.nav-file {
  display: flex; align-items: center; justify-content: space-between; gap: 6px;
  padding: 3.5px 8px 3.5px 18px; border-radius: 4px; cursor: pointer;
  font-size: 12px; color: var(--text-muted);
  transition: background 0.08s, color 0.08s;
}
.nav-file:hover { background: var(--bg-modifier-hover); color: var(--text-normal); }
.nav-file.is-active { background: var(--bg-modifier-active); color: var(--accent-text); font-weight: 500; }
.nav-file-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.nav-file-meta { display: flex; align-items: center; gap: 5px; flex-shrink: 0; font-size: 10.5px; color: var(--text-faint); }
.nav-star { border: none; background: none; color: var(--text-faint); cursor: pointer; padding: 0 2px; font-size: 11px; opacity: 0; }
.nav-file:hover .nav-star, .nav-star.on { opacity: 1; }
.nav-star.on { color: var(--warn); }

/* Root Workspace Split (Supports Real Split-Right Dual Leaf!) */
.mod-root {
  flex: 1; min-width: 0; display: flex; background: var(--bg-primary); overflow: hidden;
}
.workspace-leaf {
  flex: 1; min-width: 0; display: flex; flex-direction: column; overflow: hidden; position: relative;
}
.workspace-leaf.secondary-leaf {
  border-left: 1px solid var(--divider);
  display: none;
}
.workspace-leaf.secondary-leaf.open { display: flex; }

/* Quiet Obsidian Leaf View Header (Back/Forward + Breadcrumbs + Action Icons) */
.view-header {
  height: 36px; flex-shrink: 0; padding: 0 12px;
  border-bottom: 1px solid var(--divider);
  display: flex; align-items: center; justify-content: space-between; gap: 10px;
  background: var(--bg-primary);
}
.vh-left { display: flex; align-items: center; gap: 6px; min-width: 0; }
.vh-crumb {
  font-size: 12px; color: var(--text-muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.vh-crumb strong { color: var(--text-normal); font-weight: 600; }
.vh-right { display: flex; align-items: center; gap: 3px; flex-shrink: 0; }

.icon-btn {
  height: 26px; padding: 0 7px; border-radius: 5px; border: none; background: transparent;
  color: var(--text-muted); font-family: inherit; font-size: 11.5px; font-weight: 500;
  display: inline-flex; align-items: center; gap: 5px; cursor: pointer;
  transition: background 0.1s, color 0.1s; white-space: nowrap;
}
.icon-btn:hover { background: var(--bg-modifier-hover); color: var(--text-normal); }
.icon-btn.is-active { background: var(--bg-modifier-active); color: var(--accent-text); }
.icon-btn svg { width: 14px; height: 14px; stroke-width: 1.75; }

.leaf-stage { flex: 1; position: relative; overflow: hidden; }
.leaf-view { display: none; position: absolute; inset: 0; overflow: auto; }
.leaf-view.is-active { display: block; }
#lv-graph.is-active, #lv-canvas.is-active { overflow: hidden; }

/* Flat Native Controls (ZERO neon glows, ZERO SaaS pill-spam) */
.flat-input, .flat-select {
  background: var(--bg-primary); border: 1px solid var(--divider-strong); border-radius: 5px;
  color: var(--text-normal); padding: 5px 8px; font-family: inherit; font-size: 12px; outline: none;
}
.flat-input:focus, .flat-select:focus { border-color: var(--accent); }
.flat-btn {
  height: 28px; padding: 0 11px; border-radius: 5px;
  border: 1px solid var(--divider-strong); background: var(--bg-surface); color: var(--text-normal);
  font-family: inherit; font-size: 12px; font-weight: 500; cursor: pointer;
  display: inline-flex; align-items: center; gap: 5px; white-space: nowrap;
}
.flat-btn:hover { background: var(--bg-modifier-hover); border-color: var(--text-faint); }
.flat-btn.primary { background: var(--accent-strong); border-color: transparent; color: #fff; font-weight: 600; }
.flat-btn.primary:hover { filter: brightness(1.08); }
.flat-btn.sm { height: 24px; padding: 0 8px; font-size: 11px; }
.kbd {
  font-family: var(--font-mono); font-size: 10px; padding: 1px 4px; border-radius: 3px;
  border: 1px solid var(--divider-strong); color: var(--text-faint);
}

/* Minimal Obsidian Graph Canvas (Flat matte, zero neon background noise) */
.graph-stage { position: relative; width: 100%; height: 100%; background: var(--bg-primary); }
#graphCanvas { width: 100%; height: 100%; display: block; cursor: grab; }
#graphCanvas:active { cursor: grabbing; }

.graph-float-tl {
  position: absolute; top: 10px; left: 10px; z-index: 10;
  display: flex; align-items: center; gap: 4px;
  background: var(--bg-secondary); border: 1px solid var(--divider); border-radius: 6px; padding: 3px;
}
.gseg {
  height: 24px; padding: 0 8px; border-radius: 4px; border: none; background: transparent;
  color: var(--text-muted); font-family: inherit; font-size: 11px; font-weight: 500; cursor: pointer;
}
.gseg:hover { color: var(--text-normal); background: var(--bg-modifier-hover); }
.gseg.is-active { background: var(--bg-modifier-active); color: var(--accent-text); font-weight: 600; }

.graph-float-tr { position: absolute; top: 10px; right: 10px; z-index: 12; }
.graph-settings {
  position: absolute; top: 44px; right: 10px; width: 248px; z-index: 14;
  background: var(--bg-secondary); border: 1px solid var(--divider-strong);
  border-radius: 7px; box-shadow: var(--shadow-pop);
  display: none; flex-direction: column; max-height: calc(100% - 60px); overflow-y: auto;
}
.graph-settings.open { display: flex; }
.gs-sec { padding: 10px 12px; border-bottom: 1px solid var(--divider); display: flex; flex-direction: column; gap: 8px; }
.gs-sec:last-child { border-bottom: none; }
.gs-title { font-size: 11px; font-weight: 600; color: var(--text-normal); display: flex; justify-content: space-between; align-items: center; }
.gs-row { display: flex; flex-direction: column; gap: 3px; font-size: 11px; color: var(--text-muted); }
.gs-row input[type="range"] { width: 100%; accent-color: var(--accent); margin: 0; }
.gs-check { display: flex; align-items: center; justify-content: space-between; font-size: 11.5px; color: var(--text-muted); cursor: pointer; }

.graph-float-br {
  position: absolute; bottom: 10px; right: 10px; z-index: 10;
  display: flex; align-items: center; gap: 2px;
  background: var(--bg-secondary); border: 1px solid var(--divider); border-radius: 6px; padding: 2px 4px;
}

.trace-strip {
  position: absolute; top: 46px; left: 10px; z-index: 11;
  display: none; align-items: center; gap: 8px; padding: 5px 10px;
  background: var(--bg-secondary); border: 1px solid var(--accent); border-radius: 6px; font-size: 11.5px;
}
.trace-strip.show { display: flex; }

/* BORDERLESS OBSIDIAN READING / CODE DOCUMENT (Zero-Box Metaphor!) */
.doc-canvas {
  max-width: 780px; margin: 0 auto; padding: 30px 36px 72px;
}
.doc-title {
  font-size: 28px; font-weight: 700; letter-spacing: -0.025em; margin: 0 0 8px;
  color: var(--text-normal); line-height: 1.2;
}
.doc-lead { font-size: 13.5px; color: var(--text-muted); margin: 0 0 22px; line-height: 1.6; }

/* Authentic Obsidian YAML Properties Table */
.props-block {
  margin-bottom: 24px; border-top: 1px solid var(--divider); border-bottom: 1px solid var(--divider);
  padding: 10px 0;
}
.props-heading {
  font-size: 11px; font-weight: 600; color: var(--text-faint); text-transform: uppercase;
  letter-spacing: 0.06em; margin-bottom: 6px;
}
.props-table { width: 100%; border-collapse: collapse; font-size: 12px; }
.props-table td { padding: 4px 0; vertical-align: middle; }
.props-table td.pk { width: 148px; color: var(--text-muted); font-family: var(--font-mono); font-size: 11.5px; }
.props-table td.pv { color: var(--text-normal); font-variant-numeric: tabular-nums; }

/* Seamless Inline Obsidian Lore Note (Zero loud card box!) */
.lore-inline {
  margin-bottom: 26px; padding-left: 14px; border-left: 2px solid var(--divider-strong);
}
.lore-inline:focus-within { border-left-color: var(--accent); }
.lore-hdr {
  display: flex; justify-content: space-between; align-items: center; margin-bottom: 5px;
  font-size: 11px; color: var(--text-faint);
}
.lore-editor {
  width: 100%; min-height: 54px; resize: vertical; border: none; background: transparent;
  color: var(--text-normal); font-family: var(--font-ui); font-size: 13.5px; line-height: 1.65;
  padding: 0; outline: none;
}
.lore-editor::placeholder { color: var(--text-faint); }
.wikilink {
  color: var(--accent-text); text-decoration: none; cursor: pointer;
  border-bottom: 1px solid rgba(56, 189, 248, 0.35); font-family: var(--font-mono); font-size: 12px;
  margin-right: 10px;
}
.wikilink:hover { border-bottom-color: var(--accent); color: var(--accent); }

/* Clean Section Dividers & Quiet Code Block */
.doc-sec-title {
  font-size: 12px; font-weight: 600; color: var(--text-muted);
  margin: 26px 0 10px; padding-bottom: 5px; border-bottom: 1px solid var(--divider);
  display: flex; justify-content: space-between; align-items: center;
}
pre.code {
  margin: 0; padding: 14px 16px; border-radius: 6px;
  background: var(--code-bg); border: 1px solid var(--divider);
  font-family: var(--font-mono); font-size: 12px; line-height: 1.58;
  overflow: auto; max-height: 520px; color: var(--text-normal); white-space: pre;
}
.tok-kw { color: #7dd3fc; font-weight: 600; }
.tok-str { color: #86efac; }
.tok-com { color: #636a7a; font-style: italic; }
.tok-num { color: #fcd34d; }
.tok-fn { color: #93c5fd; }
[data-theme="light"] .tok-kw { color: #0369a1; }
[data-theme="light"] .tok-str { color: #15803d; }
[data-theme="light"] .tok-com { color: #64748b; }
[data-theme="light"] .tok-num { color: #b45309; }
[data-theme="light"] .tok-fn { color: #1d4ed8; }

/* Quiet Inline Links List (Replaces noisy pill soup!) */
.quiet-list { display: flex; flex-direction: column; gap: 1px; }
.quiet-row {
  display: flex; align-items: center; justify-content: space-between; gap: 10px;
  padding: 5px 8px; border-radius: 4px; cursor: pointer;
  font-family: var(--font-mono); font-size: 11.8px; color: var(--text-muted);
}
.quiet-row:hover { background: var(--bg-modifier-hover); color: var(--text-normal); }
.quiet-tag { font-family: var(--font-ui); font-size: 11px; color: var(--text-faint); }

/* Right Dock Local Graph + Quiet Backlinks */
.local-graph-wrap {
  position: relative; height: 210px; flex-shrink: 0;
  border-bottom: 1px solid var(--divider); background: var(--bg-primary);
}
#localGraphCanvas { width: 100%; height: 100%; display: block; cursor: pointer; }
.lg-top {
  position: absolute; top: 6px; left: 8px; right: 8px;
  display: flex; justify-content: space-between; align-items: center;
  font-size: 11px; color: var(--text-faint); pointer-events: none;
}
.lg-top select {
  pointer-events: auto; background: var(--bg-secondary); border: 1px solid var(--divider);
  border-radius: 4px; color: var(--text-normal); font-size: 10.5px; padding: 1px 4px; outline: none;
}
.dock-sec-hdr {
  display: flex; justify-content: space-between; align-items: center;
  padding: 10px 8px 4px; font-size: 11px; font-weight: 600; color: var(--text-faint);
  text-transform: uppercase; letter-spacing: 0.05em;
}

/* Sub-views (Wiki, Ask, Trace, Health, Pack, MCP — Flat Minimal Editorial Style) */
.page-flat { max-width: 960px; margin: 0 auto; padding: 26px 34px 64px; }
.pf-h1 { font-size: 22px; font-weight: 700; letter-spacing: -0.02em; margin: 0 0 4px; }
.pf-sub { font-size: 12.5px; color: var(--text-muted); margin: 0 0 20px; }
.pf-table { width: 100%; border-collapse: collapse; font-size: 12px; }
.pf-table th {
  text-align: left; padding: 7px 8px; font-size: 10.5px; font-weight: 600;
  color: var(--text-faint); text-transform: uppercase; letter-spacing: 0.05em;
  border-bottom: 1px solid var(--divider);
}
.pf-table td { padding: 8px 8px; border-bottom: 1px solid var(--divider); font-variant-numeric: tabular-nums; }
.pf-table tr.click { cursor: pointer; }
.pf-table tr.click:hover { background: var(--bg-modifier-hover); }
.meter { width: 92px; height: 5px; border-radius: 99px; background: var(--divider); display: inline-block; vertical-align: middle; overflow: hidden; }
.meter > span { display: block; height: 100%; border-radius: 99px; }

.pack-split { display: grid; grid-template-columns: 236px 1fr; gap: 16px; margin-top: 14px; }
@media (max-width: 860px) { .pack-split { grid-template-columns: 1fr; } }

/* Obsidian JSON Canvas 1.0 Spatial Whiteboard (Flat Matte Minimal) */
.canvas-stage {
  position: relative; width: 100%; height: 100%; overflow: hidden; cursor: grab;
  background-color: var(--bg-primary);
  background-image: radial-gradient(var(--divider-strong) 1px, transparent 1px);
  background-size: 22px 22px;
}
.canvas-stage:active { cursor: grabbing; }
.canvas-viewport { position: absolute; left: 0; top: 0; transform-origin: 0 0; }
.canvas-edges { position: absolute; left: 0; top: 0; overflow: visible; pointer-events: none; }
.canvas-card {
  position: absolute; display: flex; flex-direction: column; overflow: visible;
  background: var(--bg-surface); border: 1px solid var(--divider-strong);
  border-radius: 7px; user-select: none;
  transition: border-color 0.1s, box-shadow 0.12s;
}
.canvas-card.is-selected { border-color: var(--accent); box-shadow: 0 0 0 1px rgba(56, 189, 248, 0.35); }
.canvas-card.drop-target { border-color: var(--accent); box-shadow: 0 0 0 2px rgba(56, 189, 248, 0.45); }
.canvas-card.is-note { background: var(--bg-secondary); border-left: 2px solid var(--accent); }
.canvas-card.is-group {
  background: rgba(139, 146, 161, 0.032); border: 1px dashed var(--divider-strong);
  z-index: 1;
}
.canvas-card:not(.is-group) { z-index: 3; }
.canvas-card[data-color="1"] { border-color: rgba(248, 113, 113, 0.62); }
.canvas-card[data-color="3"] { border-color: rgba(234, 179, 8, 0.62); }
.canvas-card[data-color="4"] { border-color: rgba(74, 222, 128, 0.58); }
.canvas-card[data-color="5"] { border-color: rgba(56, 189, 248, 0.68); }
.canvas-card.link-src { border-color: var(--accent); outline: 1px solid var(--accent); }

/* 4-Side Magnetic Drag-to-Connect Ports */
.cc-port {
  position: absolute; width: 10px; height: 10px; border-radius: 50%;
  background: var(--bg-primary); border: 1.5px solid var(--accent);
  opacity: 0; pointer-events: auto; cursor: crosshair; z-index: 9;
  transition: opacity 0.12s, transform 0.1s, background 0.1s;
}
.canvas-card:hover .cc-port, .canvas-card.is-selected .cc-port, .canvas-stage.connecting .cc-port { opacity: 0.9; }
.cc-port:hover { transform: scale(1.32); background: var(--accent); }
.cc-port.p-top { top: -5px; left: calc(50% - 5px); }
.cc-port.p-right { right: -5px; top: calc(50% - 5px); }
.cc-port.p-bottom { bottom: -5px; left: calc(50% - 5px); }
.cc-port.p-left { left: -5px; top: calc(50% - 5px); }

/* Rubber-Band Multi-Select Marquee & Drop Halo */
.canvas-marquee {
  position: absolute; display: none; pointer-events: none; z-index: 20;
  border: 1px solid var(--accent); background: rgba(56, 189, 248, 0.10); border-radius: 3px;
}
.canvas-stage.drag-over { outline: 2px dashed var(--accent); outline-offset: -4px; }

/* Live Spatial Canvas Minimap (bottom-left) */
.canvas-minimap {
  position: absolute; bottom: 10px; left: 10px; z-index: 12;
  width: 152px; height: 96px; border-radius: 6px; overflow: hidden;
  background: var(--bg-secondary); border: 1px solid var(--divider-strong);
  cursor: pointer; opacity: 0.92;
}
.canvas-minimap canvas { width: 100%; height: 100%; display: block; }

/* Floating Selection Action Bar (Canvas) */
.canvas-selbar {
  position: absolute; top: 10px; right: 10px; z-index: 13;
  display: none; align-items: center; gap: 3px;
  background: var(--bg-secondary); border: 1px solid var(--divider-strong);
  border-radius: 6px; padding: 3px; box-shadow: var(--shadow-pop);
}
.canvas-selbar.show { display: flex; }

/* Context Menu (Canvas & Graph Right-Click + Double-Click Quick Add) */
.ctx-menu {
  position: fixed; z-index: 130; min-width: 196px; display: none; flex-direction: column;
  background: var(--bg-secondary); border: 1px solid var(--divider-strong);
  border-radius: 7px; padding: 4px; box-shadow: var(--shadow-pop);
}
.ctx-menu.open { display: flex; }
.ctx-item {
  display: flex; align-items: center; justify-content: space-between; gap: 12px;
  padding: 6px 9px; border-radius: 4px; border: none; background: transparent;
  color: var(--text-normal); font-family: inherit; font-size: 12px; text-align: left;
  cursor: pointer;
}
.ctx-item:hover { background: var(--bg-modifier-active); color: var(--accent-text); }
.ctx-item.danger:hover { background: rgba(248, 113, 113, 0.14); color: var(--err); }
.ctx-sep { height: 1px; background: var(--divider); margin: 3px 4px; }
.ctx-hint { font-size: 10.5px; color: var(--text-faint); font-family: var(--font-mono); }

.cc-resize {
  position: absolute; right: 2px; bottom: 2px; width: 12px; height: 12px;
  cursor: nwse-resize; opacity: 0.35;
  background: linear-gradient(135deg, transparent 55%, var(--text-faint) 55%, var(--text-faint) 70%, transparent 70%);
}
.cc-resize:hover { opacity: 1; }
.cc-title-in {
  border: none; background: transparent; color: var(--text-muted); font-family: inherit;
  font-size: 11px; font-weight: 600; outline: none; width: 100%; letter-spacing: 0.03em;
}
.canvas-edge-hit { pointer-events: stroke; cursor: pointer; transition: stroke 0.1s; }
.canvas-edge-hit:hover { stroke: var(--accent) !important; stroke-width: 2.6 !important; }
.canvas-edge-hit.is-sel { stroke: var(--accent) !important; stroke-width: 2.5 !important; }
.canvas-edge-lbl {
  pointer-events: all; cursor: pointer; font-family: var(--font-ui); font-size: 10.5px;
  fill: var(--text-normal);
}
.cc-meta-row {
  display: flex; align-items: center; justify-content: space-between; gap: 6px;
  font-family: var(--font-mono); font-size: 10px; color: var(--text-faint);
  padding-top: 4px; border-top: 1px solid var(--divider);
}

/* Interactive Line-Numbered Code View & Live-Preview Lore Notes */
.code-lines {
  background: var(--code-bg); border: 1px solid var(--divider); border-radius: 6px;
  overflow: auto; max-height: 540px; font-family: var(--font-mono); font-size: 12px; line-height: 1.56;
}
.code-line { display: flex; padding: 0 12px 0 0; }
.code-line:hover { background: var(--bg-modifier-hover); }
.code-ln {
  width: 44px; flex-shrink: 0; text-align: right; padding-right: 12px; user-select: none;
  color: var(--text-faint); cursor: pointer; font-variant-numeric: tabular-nums;
}
.code-ln:hover { color: var(--accent-text); }
.code-src { white-space: pre; flex: 1; min-width: 0; }
.lore-rendered {
  font-size: 13.5px; line-height: 1.65; color: var(--text-normal); cursor: text;
  min-height: 36px; padding: 2px 0;
}
.lore-rendered code {
  font-family: var(--font-mono); font-size: 12px; background: var(--bg-surface);
  padding: 1px 5px; border-radius: 4px; border: 1px solid var(--divider);
}
.ws-tab.drag-over { border-left: 2px solid var(--accent); }

/* Obsidian Bases Table Controls */
.bases-bar {
  display: flex; align-items: center; justify-content: space-between; gap: 10px;
  flex-wrap: wrap; margin-bottom: 12px;
}
.bases-views {
  display: inline-flex; align-items: center; gap: 2px;
  background: var(--bg-secondary); border: 1px solid var(--divider); border-radius: 6px; padding: 2px;
}
.pf-table th.sort { cursor: pointer; user-select: none; }
.pf-table th.sort:hover { color: var(--text-normal); }
input[type="checkbox"] { accent-color: var(--accent); opacity: 0.78; cursor: pointer; }
input[type="checkbox"]:checked, input[type="checkbox"]:hover { opacity: 1; }
.verdict-tag {
  font-family: var(--font-mono); font-size: 11px; font-weight: 600;
  padding: 2px 8px; border-radius: 4px; border: 1px solid var(--divider-strong);
}
.verdict-approve { color: var(--ok); border-color: rgba(74, 222, 128, 0.35); }
.verdict-warn { color: var(--warn); border-color: rgba(234, 179, 8, 0.4); }
.verdict-block { color: var(--err); border-color: rgba(248, 113, 113, 0.45); }
.cc-hdr {
  height: 28px; flex-shrink: 0; padding: 0 8px; border-bottom: 1px solid var(--divider);
  display: flex; align-items: center; justify-content: space-between; gap: 6px;
  cursor: move; font-size: 11.5px; font-weight: 600; color: var(--text-normal);
}
.cc-hdr-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-family: var(--font-mono); }
.cc-del {
  border: none; background: transparent; color: var(--text-faint); cursor: pointer;
  font-size: 11px; padding: 0 3px; border-radius: 3px; opacity: 0.6;
}
.cc-del:hover { color: var(--err); opacity: 1; background: var(--bg-modifier-hover); }
.cc-body {
  flex: 1; padding: 8px 10px; font-size: 11.5px; color: var(--text-muted);
  line-height: 1.45; overflow: hidden; display: flex; flex-direction: column; justify-content: space-between;
}
.cc-path { font-family: var(--font-mono); font-size: 10.5px; color: var(--text-faint); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.cc-ta {
  width: 100%; height: 100%; border: none; background: transparent; color: var(--text-normal);
  font-family: var(--font-ui); font-size: 12px; line-height: 1.5; resize: none; outline: none;
}

.live-dot {
  display: inline-block; width: 6px; height: 6px; border-radius: 50%;
  background: var(--ok); margin-right: 5px; vertical-align: middle;
}
.sb-select {
  background: transparent; border: none; color: var(--text-muted);
  font-family: inherit; font-size: 11px; cursor: pointer; outline: none; padding: 0;
}
.sb-select:hover { color: var(--text-normal); }
.sb-select option { background: var(--bg-secondary); color: var(--text-normal); }
.detected-strip { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 12px; align-items: center; }

/* Obsidian Native Bottom Status Bar (22px) */
.statusbar {
  grid-column: 1 / 3; grid-row: 3;
  background: var(--bg-secondary); border-top: 1px solid var(--divider);
  display: flex; align-items: center; justify-content: space-between;
  padding: 0 10px; font-size: 11px; color: var(--text-faint); font-variant-numeric: tabular-nums;
}
.sb-grp { display: flex; align-items: center; gap: 12px; }
.sb-link { cursor: pointer; color: var(--text-muted); }
.sb-link:hover { color: var(--text-normal); }

/* Hover Page Preview Popover */
.hover-pop {
  position: fixed; z-index: 90; width: 380px; max-height: 300px; overflow: hidden;
  display: none; flex-direction: column; gap: 7px; padding: 12px 14px;
  background: var(--bg-secondary); border: 1px solid var(--divider-strong);
  border-radius: 7px; box-shadow: var(--shadow-pop); pointer-events: none;
}
.hover-pop.show { display: flex; }

/* Quick Switcher (Ctrl+O) & Command Palette (Ctrl+P / Ctrl+K) */
.modal-overlay {
  position: fixed; inset: 0; background: rgba(0, 0, 0, 0.52); z-index: 100;
  display: none; align-items: flex-start; justify-content: center; padding-top: 12vh;
}
.modal-overlay.open { display: flex; }
.prompt-box {
  width: min(560px, 92vw); background: var(--bg-secondary);
  border: 1px solid var(--divider-strong); border-radius: 8px;
  box-shadow: var(--shadow-pop); overflow: hidden;
}
.prompt-input {
  width: 100%; padding: 12px 14px; border: none; border-bottom: 1px solid var(--divider);
  background: transparent; color: var(--text-normal); font-size: 13.5px; outline: none; font-family: inherit;
}
.prompt-list { max-height: 340px; overflow-y: auto; padding: 5px; }
.prompt-item {
  display: flex; align-items: center; justify-content: space-between;
  padding: 7px 10px; border-radius: 5px; cursor: pointer; font-size: 12.5px;
}
.prompt-item:hover, .prompt-item.is-selected { background: var(--bg-modifier-active); color: var(--accent-text); }

.toast {
  position: fixed; bottom: 32px; right: 16px; z-index: 120;
  background: var(--bg-surface); border: 1px solid var(--divider-strong);
  color: var(--text-normal); padding: 7px 12px; border-radius: 6px;
  font-size: 12px; box-shadow: var(--shadow-pop);
  opacity: 0; pointer-events: none; transition: opacity 0.16s;
}
.toast.show { opacity: 1; }
</style>
</head>
<body>
<div class="workspace">
  <!-- TOP-LEFT BRAND MARK -->
  <div class="titlebar-corner" title="codelore">
    <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="var(--accent)" stroke-width="2">
      <circle cx="6" cy="6" r="2.4"/><circle cx="18" cy="6" r="2.4"/><circle cx="12" cy="18" r="2.4"/>
      <path d="M8.2 7.2L10.8 15.8M15.8 7.2L13.2 15.8M8.4 6h7.2"/>
    </svg>
  </div>

  <!-- TOP TAB BAR (Obsidian Desktop Chrome) -->
  <header class="titlebar">
    <div class="tab-container" id="tabBar"></div>
    <div class="titlebar-actions">
      <button class="icon-btn" id="btnSplitRight" title="Split Right — Dual Pane (Ctrl+\)">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M12 4v16"/></svg>
        <span>Split</span>
      </button>
      <button class="icon-btn" id="btnQuickOpen" title="Quick Switcher (Ctrl+O)">
        <span>Open</span><span class="kbd">Ctrl+O</span>
      </button>
      <button class="icon-btn" id="btnCmdPalette" title="Command Palette (Ctrl+P / Ctrl+K)">
        <span class="kbd">Ctrl+P</span>
      </button>
      <button class="icon-btn" id="btnHelpKeys" title="Keyboard Shortcuts (?)">?</button>
      <button class="icon-btn" id="btnRescan" title="Incremental AST Rescan">Rescan</button>
    </div>
  </header>

  <!-- LEFT RIBBON (42px Slim Native Strip) -->
  <nav class="workspace-ribbon" aria-label="Ribbon">
    <button class="rib-icon is-active" data-view="graph" title="Global Graph View (1–4 layouts)">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><circle cx="5" cy="6" r="2.4"/><circle cx="19" cy="6" r="2.4"/><circle cx="12" cy="18" r="2.4"/><path d="M7.2 7.3L10.7 15.7M16.8 7.3L13.3 15.7M7.4 6h9.2"/></svg>
    </button>
    <button class="rib-icon" data-view="canvas" title="Spatial Architecture Canvas (JSON Canvas 1.0 · C)">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><rect x="3" y="3" width="8" height="8" rx="1.5"/><rect x="13" y="3" width="8" height="6" rx="1.5"/><rect x="13" y="12" width="8" height="9" rx="1.5"/><rect x="3" y="14" width="8" height="7" rx="1.5"/></svg>
    </button>
    <button class="rib-icon" data-view="bases" title="Vault Bases — Property Database (D)">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M3 14h18M9 9v11"/></svg>
    </button>
    <button class="rib-icon" data-view="wiki" title="Living DeepWiki">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v18H6.5A2.5 2.5 0 0 1 4 18.5v-13z"/><path d="M8 7h8M8 11h8M8 15h5"/></svg>
    </button>
    <button class="rib-icon" data-view="search" title="Ask Codebase & Search">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.6-3.6"/></svg>
    </button>
    <button class="rib-icon" data-view="trace" title="Execution Flow Tracer">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><circle cx="5" cy="12" r="2.3"/><circle cx="19" cy="6" r="2.3"/><circle cx="19" cy="18" r="2.3"/><path d="M7.3 11.2L16.7 6.8M7.3 12.8L16.7 17.2"/></svg>
    </button>
    <button class="rib-icon" data-view="health" title="Architecture Health & Behavioral Risk">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M12 3l8 4v5c0 5-3.4 8.7-8 10-4.6-1.3-8-5-8-10V7l8-4z"/><path d="M8.5 12.5l2.3 2.3 4.8-5"/></svg>
    </button>
    <button class="rib-icon" data-view="pack" title="Context Packer + Secret Shield">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M4 7l8-4 8 4-8 4-8-4z"/><path d="M4 12l8 4 8-4"/><path d="M4 17l8 4 8-4"/></svg>
    </button>
    <button class="rib-icon" data-view="review" title="Deterministic Pre-PR Code Review">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><circle cx="6" cy="6" r="2.2"/><circle cx="18" cy="18" r="2.2"/><path d="M6 8.2V19M18 15.8V9a3 3 0 0 0-3-3h-3"/><path d="M14 4l-2 2 2 2"/></svg>
    </button>
    <button class="rib-icon" data-view="mcp" title="17-Tool MCP, 10 Clients & Git Diff">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 9l3 3-3 3M13 15h4"/></svg>
    </button>
    <div class="rib-flex"></div>
    <div class="rib-sep"></div>
    <button class="rib-icon" id="btnToggleLeft" title="Toggle Left Sidebar (B)">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16"/></svg>
    </button>
    <button class="rib-icon" id="btnToggleRight" title="Toggle Right Sidebar (I)">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M15 4v16"/></svg>
    </button>
    <button class="rib-icon" id="btnTheme" title="Toggle Dark / Light Theme">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>
    </button>
  </nav>

  <!-- HORIZONTAL WORKSPACE SPLIT -->
  <div class="workspace-body">
    <!-- LEFT DOCK (Files | Bookmarks | Tags) -->
    <aside class="mod-left-split" id="leftDock">
      <div class="dock-header">
        <button class="dock-tab is-active" data-ltab="files">Files</button>
        <button class="dock-tab" data-ltab="bookmarks">Bookmarks</button>
        <button class="dock-tab" data-ltab="tags">Tags</button>
      </div>
      <div class="dock-search">
        <input class="flat-input" id="vaultFilter" style="width:100%" placeholder="Filter files..." />
      </div>
      <div class="dock-body" id="leftDockBody"></div>
    </aside>

    <!-- DRAGGABLE LEFT RESIZE HANDLE -->
    <div class="resize-handle" id="resizeLeft" title="Drag to resize"></div>

    <!-- CENTER ROOT SPLIT (Primary Leaf + Optional Split-Right Secondary Leaf!) -->
    <main class="mod-root">
      <!-- PRIMARY LEAF -->
      <section class="workspace-leaf" id="primaryLeaf">
        <div class="view-header">
          <div class="vh-left">
            <button class="icon-btn" id="btnNavBack" title="Navigate Back (Alt+Left)">←</button>
            <button class="icon-btn" id="btnNavFwd" title="Navigate Forward (Alt+Right)">→</button>
            <div class="vh-crumb" id="viewBreadcrumb"><strong>Global Graph</strong></div>
          </div>
          <div class="vh-right" id="viewHeaderActions"></div>
        </div>

        <div class="leaf-stage">
          <!-- 1. GRAPH VIEW -->
          <div class="leaf-view is-active" id="lv-graph">
            <div class="graph-stage">
              <canvas id="graphCanvas"></canvas>

              <div class="graph-float-tl">
                <button class="gseg is-active" data-layout="constellation" title="Force Graph (1)">Graph</button>
                <button class="gseg" data-layout="layered" title="Architectural Layers (2)">Layers</button>
                <button class="gseg" data-layout="radial" title="Radial Blast (3)">Radial</button>
                <button class="gseg" data-layout="treemap" title="Hotspot Treemap (4)">Treemap</button>
                <span style="width:1px;height:14px;background:var(--divider);margin:0 2px"></span>
                <button class="gseg is-active" data-ego="0" title="Show full workspace graph">All</button>
                <button class="gseg" data-ego="1" title="Isolate 1-hop neighborhood of active file">1-hop</button>
                <button class="gseg" data-ego="2" title="Isolate 2-hop neighborhood of active file">2-hop</button>
              </div>

              <div class="graph-float-tr">
                <button class="flat-btn sm" id="btnGraphGear" title="Graph Settings">⚙ Settings</button>
              </div>

              <!-- Authentic Obsidian Graph Settings Accordion -->
              <div class="graph-settings" id="graphSettings">
                <div class="gs-sec">
                  <div class="gs-title"><span>Filters &amp; Overlay</span><button class="icon-btn" id="btnCloseGear" style="height:20px;padding:0 4px">✕</button></div>
                  <select class="flat-select" id="selOverlay" style="width:100%">
                    <option value="language">Color by Language</option>
                    <option value="hotspots">Overlay: Hotspot Heatmap</option>
                    <option value="cycles">Overlay: Circular Dependencies</option>
                    <option value="coupling">Overlay: Hidden Git Coupling</option>
                    <option value="orphans">Overlay: Orphan Modules</option>
                  </select>
                  <label class="gs-check"><span>Show Index hub</span><input type="checkbox" id="toggleIndex" checked /></label>
                  <label class="gs-check"><span>Show test files</span><input type="checkbox" id="toggleTests" checked /></label>
                  <label class="gs-check"><span>Directional arrows</span><input type="checkbox" id="toggleArrows" /></label>
                </div>
                <div class="gs-sec">
                  <div class="gs-title"><span>Display</span></div>
                  <div class="gs-row">
                    <div style="display:flex;justify-content:space-between"><span>Text fade threshold</span><span id="valFade">0.36</span></div>
                    <input type="range" id="slFade" min="0.2" max="1.2" step="0.06" value="0.36" />
                  </div>
                  <button class="flat-btn sm" id="btnTimeLapse" style="justify-content:center">▶ Animate Layers</button>
                </div>
                <div class="gs-sec">
                  <div class="gs-title"><span>Forces</span></div>
                  <div class="gs-row">
                    <div style="display:flex;justify-content:space-between"><span>Repel force</span><span id="valRepel">4800</span></div>
                    <input type="range" id="slRepel" min="1500" max="8500" step="250" value="4800" />
                  </div>
                  <div class="gs-row">
                    <div style="display:flex;justify-content:space-between"><span>Link distance</span><span id="valLink">155</span></div>
                    <input type="range" id="slLink" min="70" max="280" step="10" value="155" />
                  </div>
                </div>
              </div>

              <div class="trace-strip" id="traceStrip">
                <span id="traceStripTxt">Isolated path</span>
                <button class="flat-btn sm" id="btnClearTrace">Clear</button>
              </div>

              <div class="graph-float-br">
                <button class="icon-btn" id="btnZoomOut">-</button>
                <span id="zoomLabel" style="font-family:var(--font-mono);font-size:11px;color:var(--text-muted);min-width:34px;text-align:center">100%</span>
                <button class="icon-btn" id="btnZoomIn">+</button>
                <button class="icon-btn" id="btnFit">Fit</button>
                <button class="icon-btn" id="btnExportPng" title="Export PNG">PNG</button>
                <button class="icon-btn" id="btnCopyMermaid" title="Copy Mermaid">Mermaid</button>
              </div>
            </div>
          </div>

          <!-- 1B. SPATIAL ARCHITECTURE CANVAS (JSON CANVAS 1.0) -->
          <div class="leaf-view" id="lv-canvas">
            <div class="canvas-stage" id="canvasStage">
              <div class="canvas-viewport" id="canvasViewport">
                <svg class="canvas-edges" id="canvasEdges" width="1" height="1"></svg>
                <div id="canvasCards"></div>
              </div>
              <div class="canvas-marquee" id="canvasMarquee"></div>
              <div class="graph-float-tl">
                <button class="gseg" id="btnCanvasUndo" title="Undo (Ctrl+Z)">↶</button>
                <button class="gseg" id="btnCanvasRedo" title="Redo (Ctrl+Shift+Z)">↷</button>
                <span style="width:1px;height:14px;background:var(--divider);margin:0 2px"></span>
                <button class="gseg" id="btnCanvasAddNote" title="Add sticky note card">+ Note</button>
                <button class="gseg" id="btnCanvasAddGroup" title="Add group frame">+ Group</button>
                <button class="gseg" id="btnCanvasAddFile" title="Add active file card">+ File</button>
                <button class="gseg is-active" id="btnCanvasSnap" title="Toggle 22px magnetic grid snap">Snap</button>
                <button class="gseg" id="btnCanvasAuto" title="Auto-layout architectural columns">Auto</button>
                <button class="gseg" id="btnCanvasExport" title="Export standard JSON Canvas 1.0 (.canvas)">Export .canvas</button>
              </div>
              <div class="canvas-selbar" id="canvasSelBar">
                <span id="cSelCount" style="font-size:11px;color:var(--text-muted);padding:0 6px">1 selected</span>
                <button class="gseg" id="btnSelExpand" title="Pull imports & backlinks onto canvas">+ Neighbors</button>
                <button class="gseg" id="btnSelGroup" title="Wrap selected cards in a Group frame">Group</button>
                <button class="gseg" id="btnSelColor" title="Cycle hairline accent color">Color</button>
                <button class="gseg" id="btnSelDel" title="Delete selected (Del)" style="color:var(--err)">Delete</button>
              </div>
              <div class="canvas-minimap" id="canvasMinimap" title="Click or drag to pan Spatial Canvas">
                <canvas id="minimapCanvas" width="304" height="192"></canvas>
              </div>
              <div class="graph-float-br">
                <span id="cSaveState" style="font-size:10.5px;color:var(--text-faint);padding:0 6px">Synced</span>
                <button class="icon-btn" id="btnCZoomOut">-</button>
                <span id="cZoomLabel" style="font-family:var(--font-mono);font-size:11px;color:var(--text-muted);min-width:34px;text-align:center">92%</span>
                <button class="icon-btn" id="btnCZoomIn">+</button>
                <button class="icon-btn" id="btnCFit" title="Fit board (F)">Fit</button>
              </div>
            </div>
          </div>

          <!-- 1C. OBSIDIAN BASES (QUERYABLE PROPERTY DATABASE) -->
          <div class="leaf-view" id="lv-bases">
            <div class="page-flat" style="max-width:1120px">
              <div style="display:flex;justify-content:space-between;align-items:flex-end;gap:12px;flex-wrap:wrap;margin-bottom:14px">
                <div><h1 class="pf-h1">Vault Bases</h1><p class="pf-sub" style="margin:0" id="basesSub">Sortable property database across every file in your codebase.</p></div>
                <div style="display:flex;gap:6px;flex-wrap:wrap">
                  <button class="flat-btn sm" id="btnBasesPack" disabled>Pack Selected</button>
                  <button class="flat-btn sm" id="btnBasesCanvas" disabled>Add to Canvas</button>
                  <button class="flat-btn sm" id="btnBasesCsv">Export CSV</button>
                </div>
              </div>
              <div class="bases-bar">
                <div class="bases-views" id="basesViewBar">
                  <button class="gseg is-active" data-bview="all">All</button>
                  <button class="gseg" data-bview="hotspots">Hotspots</button>
                  <button class="gseg" data-bview="entry">Entrypoints</button>
                  <button class="gseg" data-bview="silos">Bus=1 Silos</button>
                  <button class="gseg" data-bview="orphans">Orphans</button>
                  <button class="gseg" data-bview="bookmarks">Bookmarked</button>
                  <button class="gseg" data-bview="noted">With Notes</button>
                </div>
                <input class="flat-input" id="basesFilter" style="width:230px" placeholder="Filter file, lang, author..." />
              </div>
              <div id="basesTableWrap" style="overflow-x:auto"></div>
            </div>
          </div>

          <!-- 2. BORDERLESS FILE DOCUMENT VIEW -->
          <div class="leaf-view" id="lv-file">
            <article class="doc-canvas" id="fileDocBody"></article>
          </div>

          <!-- 3. LIVING DEEPWIKI VIEW -->
          <div class="leaf-view" id="lv-wiki">
            <div class="page-flat" id="wikiBody"></div>
          </div>

          <!-- 4. ASK & HYBRID SEARCH VIEW -->
          <div class="leaf-view" id="lv-search">
            <div class="page-flat">
              <h1 class="pf-h1">Ask &amp; Search</h1>
              <p class="pf-sub">Sub-2ms hybrid BM25F + Polyglot PageRank + cAST chunks across your entire vault.</p>
              <div style="display:flex;gap:8px;margin-bottom:10px">
                <input class="flat-input" id="searchInput" style="flex:1;padding:8px 11px;font-size:13px" placeholder="Ask a question or search a symbol..." />
                <button class="flat-btn primary" id="btnRunSearch" style="height:34px;padding:0 14px">Search</button>
              </div>
              <div id="searchQuickRow" style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:16px;font-size:11.5px;color:var(--text-faint)"></div>
              <div id="askSummary"></div>
              <div id="searchResults"></div>
            </div>
          </div>

          <!-- 5. EXECUTION FLOW TRACER VIEW -->
          <div class="leaf-view" id="lv-trace">
            <div class="page-flat">
              <div style="display:flex;justify-content:space-between;align-items:flex-end;gap:12px;flex-wrap:wrap;margin-bottom:16px">
                <div><h1 class="pf-h1">Execution Flow Tracer</h1><p class="pf-sub" style="margin:0">Trace shortest call/import paths or map a full downstream dependency tree.</p></div>
                <div style="display:flex;gap:6px">
                  <button class="flat-btn sm" id="btnTraceIsolate" disabled>Isolate on Graph</button>
                  <button class="flat-btn sm" id="btnTraceMermaid" disabled>Copy Mermaid</button>
                </div>
              </div>
              <div style="display:grid;grid-template-columns:1fr 1fr 96px auto;gap:8px;margin-bottom:18px">
                <input class="flat-input" id="traceSrc" list="fileDatalist" style="font-family:var(--font-mono)" placeholder="Source file or symbol..." />
                <input class="flat-input" id="traceDst" list="fileDatalist" style="font-family:var(--font-mono)" placeholder="Target (optional)..." />
                <select class="flat-select" id="traceDepth"><option value="3">3 hops</option><option value="5" selected>5 hops</option><option value="8">8 hops</option></select>
                <button class="flat-btn primary" id="btnRunTrace">Trace</button>
              </div>
              <datalist id="fileDatalist"></datalist>
              <div id="traceOutput"></div>
            </div>
          </div>

          <!-- 6. ARCHITECTURE HEALTH & CODESCENE BEHAVIORAL VIEW -->
          <div class="leaf-view" id="lv-health">
            <div class="page-flat" id="healthBody"></div>
          </div>

          <!-- 7. INTERACTIVE CONTEXT PACKER VIEW -->
          <div class="leaf-view" id="lv-pack">
            <div class="page-flat">
              <div style="display:flex;justify-content:space-between;align-items:flex-end;gap:12px;flex-wrap:wrap;margin-bottom:14px">
                <div><h1 class="pf-h1">Context Pack</h1><p class="pf-sub" style="margin:0">Query-ranked or hand-picked context bundles with automatic credential redaction.</p></div>
                <div style="display:flex;gap:6px;align-items:center">
                  <span id="packShieldTxt" style="font-size:11.5px;color:var(--ok);margin-right:4px">Secret Shield ON</span>
                  <button class="flat-btn sm" id="btnCopyPack">Copy</button>
                  <button class="flat-btn sm primary" id="btnDownloadPack">Download</button>
                </div>
              </div>
              <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px">
                <button class="flat-btn sm" data-recipe="auto">Auto PageRank</button>
                <button class="flat-btn sm" data-recipe="bookmarks">Bookmarked</button>
                <button class="flat-btn sm" data-recipe="hotspots">Top 5 Hotspots</button>
                <button class="flat-btn sm" data-recipe="clear">Clear Picks</button>
              </div>
              <div style="display:grid;grid-template-columns:1fr 100px 80px 124px auto;gap:8px;margin-bottom:8px">
                <input class="flat-input" id="packQuery" placeholder="Focus query (optional)..." />
                <input class="flat-input" id="packBudget" type="number" value="8000" step="1000" style="font-family:var(--font-mono)" />
                <input class="flat-input" id="packTop" type="number" value="8" style="font-family:var(--font-mono)" />
                <select class="flat-select" id="packFmt"><option value="xml">XML (Claude)</option><option value="md">Markdown</option><option value="json">JSON</option></select>
                <button class="flat-btn primary" id="btnRunPack">Pack</button>
              </div>
              <div style="display:flex;justify-content:space-between;align-items:center;font-size:11.5px;color:var(--text-muted)">
                <label style="cursor:pointer"><input type="checkbox" id="packRedact" checked /> Auto-redact secrets</label>
                <span id="packMetrics"></span>
              </div>
              <div class="pack-split">
                <div style="border:1px solid var(--divider);border-radius:6px;padding:8px;max-height:54vh;overflow-y:auto" id="packFilePicker"></div>
                <pre class="code" id="packOutput" style="max-height:54vh">Generating context pack...</pre>
              </div>
            </div>
          </div>

          <!-- 7B. DETERMINISTIC PRE-PR CODE REVIEW STUDIO -->
          <div class="leaf-view" id="lv-review">
            <div class="page-flat">
              <div style="display:flex;justify-content:space-between;align-items:flex-end;gap:12px;flex-wrap:wrap;margin-bottom:14px">
                <div><h1 class="pf-h1">Deterministic PR Review</h1><p class="pf-sub" style="margin:0">Zero-LLM pre-PR guard: newly added secrets, missing temporal co-changes, untouched public API callers, test gaps &amp; git ownership reviewers.</p></div>
                <div style="display:flex;gap:6px">
                  <button class="flat-btn sm" id="btnCopyReview">Copy Markdown</button>
                  <button class="flat-btn sm primary" id="btnRunReview">Re-Review</button>
                </div>
              </div>
              <div style="display:flex;gap:8px;margin-bottom:16px">
                <input class="flat-input" id="reviewBaseRef" style="flex:1;font-family:var(--font-mono)" placeholder="Git base ref (leave blank for working tree + staged, or try HEAD~1 / origin/main)..." />
              </div>
              <div id="reviewBody"></div>
            </div>
          </div>

          <!-- 8. MCP CONNECT (18 TOOLS, 10 CLIENTS) & GIT DIFF VIEW -->
          <div class="leaf-view" id="lv-mcp">
            <div class="page-flat">
              <h1 class="pf-h1">MCP Server, Clients &amp; Git Diff</h1>
              <p class="pf-sub">18 zero-dependency MCP tools (including shared Lore Memory) ready for VS Code, Claude Code, Cursor, Codex, Gemini CLI, Windsurf, Zed, Cline, OpenCode, and Antigravity.</p>
              <div id="detectedClients" class="detected-strip"></div>
              <div style="display:grid;grid-template-columns:1fr 1fr;gap:18px;margin-bottom:22px">
                <div>
                  <div class="doc-sec-title" style="margin-top:0"><span>Universal Agent Config</span><span id="mcpTargetHint" style="font-family:var(--font-mono);font-size:10.5px;font-weight:400"></span></div>
                  <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px">
                    <select class="flat-select" id="mcpClient">
                      <option value="vscode">VS Code (.vscode/mcp.json)</option>
                      <option value="claude" selected>Claude Code (.mcp.json)</option>
                      <option value="cursor">Cursor (.cursor/mcp.json)</option>
                      <option value="codex">Codex CLI (config.toml)</option>
                      <option value="gemini">Gemini CLI (.gemini/settings.json)</option>
                      <option value="windsurf">Windsurf (mcp_config.json)</option>
                      <option value="zed">Zed (context_servers)</option>
                      <option value="cline">Cline (mcpServers)</option>
                      <option value="opencode">OpenCode (opencode.json)</option>
                      <option value="antigravity">Antigravity (mcpServers)</option>
                    </select>
                    <label style="display:inline-flex;align-items:center;gap:4px;font-size:11.5px;color:var(--text-muted)"><input type="checkbox" id="mcpUsePython" /> Python path</label>
                    <button class="flat-btn sm" id="btnCopyMcp">Copy</button>
                    <button class="flat-btn sm primary" id="btnWriteMcp">Write</button>
                  </div>
                  <pre class="code" id="mcpConfigOut" style="max-height:200px"></pre>
                </div>
                <div>
                  <div class="doc-sec-title" style="margin-top:0"><span>Git Working-Tree Impact</span><button class="icon-btn" id="btnRefreshDiff">Refresh</button></div>
                  <div id="diffPanel"></div>
                </div>
              </div>
              <div class="doc-sec-title"><span>Live 18-Tool Playground</span><span id="mcpLatTxt" style="font-family:var(--font-mono);font-size:11px">idle</span></div>
              <div style="display:grid;grid-template-columns:220px 1fr auto;gap:8px;margin-bottom:6px">
                <select class="flat-select" id="mcpToolSelect" style="font-family:var(--font-mono)"></select>
                <input class="flat-input" id="mcpToolArgs" value="{}" style="font-family:var(--font-mono)" />
                <button class="flat-btn primary" id="btnCallMcp">Run</button>
              </div>
              <div id="mcpToolDesc" style="font-size:11.5px;color:var(--text-muted);margin-bottom:8px"></div>
              <pre class="code" id="mcpCallOut" style="max-height:290px">Pick any MCP tool and click Run.</pre>
            </div>
          </div>
        </div>
      </section>

      <!-- SECONDARY SPLIT-RIGHT LEAF (True Obsidian Dual-Pane Reading!) -->
      <section class="workspace-leaf secondary-leaf" id="secondaryLeaf">
        <div class="view-header">
          <div class="vh-left"><div class="vh-crumb" id="secCrumb"><strong>Split Pane</strong></div></div>
          <div class="vh-right"><button class="icon-btn" id="btnCloseSplit" title="Close Split Pane">✕</button></div>
        </div>
        <div class="leaf-stage" style="overflow:auto">
          <article class="doc-canvas" id="secDocBody" style="padding:22px 26px 56px"></article>
        </div>
      </section>
    </main>

    <!-- DRAGGABLE RIGHT RESIZE HANDLE -->
    <div class="resize-handle" id="resizeRight" title="Drag to resize"></div>

    <!-- RIGHT DOCK (Local Graph + Backlinks + Outgoing + Outline) -->
    <aside class="mod-right-split" id="rightDock">
      <div class="dock-header">
        <button class="dock-tab is-active" data-rtab="links">Backlinks</button>
        <button class="dock-tab" data-rtab="outgoing">Outgoing</button>
        <button class="dock-tab" data-rtab="outline">Outline</button>
      </div>
      <div class="local-graph-wrap">
        <canvas id="localGraphCanvas"></canvas>
        <div class="lg-top">
          <span id="lgTitle">Local Graph</span>
          <label>Depth <select id="lgDepth"><option value="1" selected>1</option><option value="2">2</option><option value="3">3</option></select></label>
        </div>
      </div>
      <div class="dock-body" id="rightDockBody" style="padding:2px 6px 16px"></div>
    </aside>
  </div>

  <!-- NATIVE OBSIDIAN STATUS BAR (22px) -->
  <footer class="statusbar">
    <div class="sb-grp">
      <span id="sbVault">codelore</span>
      <span id="sbCounts">0 files · 0 links · 0 symbols</span>
      <span id="sbNotes">0 notes · 0 bookmarks</span>
    </div>
    <div class="sb-grp">
      <span id="sbLive" title="Auto-syncing workspace changes every 2.5s"><span class="live-dot"></span>Live</span>
      <label style="display:inline-flex;align-items:center;gap:3px">IDE <select id="sbIde" class="sb-select" title="Editor URI scheme for Open in IDE"><option value="vscode">VS Code</option><option value="cursor">Cursor</option><option value="windsurf">Windsurf</option><option value="zed">Zed</option></select></label>
      <span class="sb-link" id="sbHealth">Health --</span>
      <span id="sbScan">0 ms</span>
    </div>
  </footer>
</div>

<!-- HOVER PAGE PREVIEW -->
<div class="hover-pop" id="hoverPop">
  <div style="display:flex;justify-content:space-between;align-items:center;gap:8px">
    <strong style="font-family:var(--font-mono);font-size:12px;color:var(--accent-text)" id="hpPath"></strong>
    <span style="font-size:10.5px;color:var(--text-faint)" id="hpMeta"></span>
  </div>
  <div id="hpDoc" style="font-size:11.5px;color:var(--text-muted)"></div>
  <pre class="code" id="hpCode" style="max-height:170px;font-size:10.5px;padding:8px 10px"></pre>
</div>

<!-- QUICK SWITCHER (Ctrl+O) & COMMAND PALETTE (Ctrl+P / Ctrl+K) -->
<div class="modal-overlay" id="promptModal">
  <div class="prompt-box">
    <input class="prompt-input" id="promptInput" placeholder="Find or open a file..." />
    <div class="prompt-list" id="promptList"></div>
  </div>
</div>

<!-- CONTEXT MENU & SHORTCUTS GUIDE -->
<div class="ctx-menu" id="ctxMenu"></div>

<div class="modal-overlay" id="helpModal">
  <div class="prompt-box" style="padding:18px 20px">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
      <strong style="font-size:14px">Keyboard &amp; Canvas Shortcuts</strong>
      <button class="icon-btn" id="btnCloseHelp">✕</button>
    </div>
    <table class="props-table" style="font-size:12px">
      <tr><td class="pk">Ctrl+O / Ctrl+P</td><td class="pv">Quick Switcher / Command Palette</td></tr>
      <tr><td class="pk">Ctrl+\</td><td class="pv">Toggle Split-Right Dual Pane</td></tr>
      <tr><td class="pk">Alt+← / Alt+→</td><td class="pv">Navigate Back / Forward history</td></tr>
      <tr><td class="pk">G / C / D / R</td><td class="pv">Jump to Graph / Spatial Canvas / Bases / PR Review</td></tr>
      <tr><td class="pk">1–4 / F / B / I</td><td class="pv">Graph layouts / Fit view / Toggle Left or Right sidebar</td></tr>
      <tr><td class="pk">Canvas: Port Drag</td><td class="pv">Drag from any card edge port to connect Bezier arrows</td></tr>
      <tr><td class="pk">Canvas: Shift+Drag</td><td class="pv">Rubber-band multi-select cards &amp; drag together</td></tr>
      <tr><td class="pk">Canvas: Sidebar Drag</td><td class="pv">Drag any file from Left Explorer onto Canvas (auto-wires imports)</td></tr>
      <tr><td class="pk">Canvas: Right-Click</td><td class="pv">Expand Neighbors, Open in IDE, Group, Duplicate, Delete</td></tr>
      <tr><td class="pk">Canvas: Dbl-Click Edge</td><td class="pv">Edit custom directional arrow label</td></tr>
      <tr><td class="pk">Ctrl+Z / Ctrl+Shift+Z</td><td class="pv">50-step Canvas Undo / Redo</td></tr>
    </table>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>
(() => {
  const LANG_DOT = {
    python: '#38bdf8', typescript: '#60a5fa', javascript: '#eab308',
    go: '#2dd4bf', rust: '#fb923c', java: '#f87171', kotlin: '#a78bfa',
    c: '#94a3b8', cpp: '#818cf8', csharp: '#4ade80', ruby: '#fb7185', json: '#64748b'
  };

  const S = {
    overview: null, health: null, wiki: null,
    vault: { bookmarks: [], notes: {} },
    nodes: [], edges: [], couplings: [], nodeMap: new Map(), treemapRects: [],
    tabs: [{ id: 'view:graph', kind: 'view', view: 'graph', title: 'Global Graph', closable: false }],
    activeTabId: 'view:graph',
    history: [], historyIdx: -1,
    splitOpen: false, splitFile: null,
    leftTab: 'files', rightTab: 'links',
    activeFile: null, activeFileDetail: null,
    localGraphNodes: [],
    layout: 'constellation', overlay: 'language',
    filterText: '', activeTag: '',
    showTests: true, showArrows: false, showIndexHub: true,
    repelForce: 4800, linkDist: 155, textFade: 0.36,
    collapsedDirs: new Set(),
    timeLapseLayer: null,
    hoveredId: null, graphFocusedId: null, impactSet: null, traceIsolation: null, egoDepth: 0,
    cam: { x: 0, y: 0, zoom: 1 }, camTarget: null,
    draggingNode: null, panning: false, panStart: { x: 0, y: 0, cx: 0, cy: 0 },
    simTicks: 0, lastTrace: null, lastPack: null, packChecked: new Set(),
    previewCache: new Map(), previewTimer: null,
    promptMode: 'files', promptIdx: 0, promptItems: [],
    canvasData: { nodes: [], edges: [] }, canvasCam: { x: 40, y: 56, zoom: 0.92 },
    canvasSelected: new Set(), canvasSelEdge: null, canvasLoaded: false,
    canvasSnap: true, canvasUndo: [], canvasRedo: [], canvasSaveTimer: null,
    basesRows: [], basesView: 'all', basesSort: { col: 'hotspot_score', dir: -1 }, basesFilter: '', basesChecked: new Set(),
    lastReview: null, clientsInfo: null, revision: null,
    ideScheme: (typeof localStorage !== 'undefined' && localStorage.getItem('codelore_ide')) || 'vscode'
  };

  const $ = id => document.getElementById(id);
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  function toast(msg) { const el = $('toast'); el.textContent = msg; el.classList.add('show'); clearTimeout(el._t); el._t = setTimeout(() => el.classList.remove('show'), 2000); }
  async function api(url, opts) { const r = await fetch(url, opts); const d = await r.json(); if (!r.ok) throw new Error(d.error || `HTTP ${r.status}`); return d; }

  // Single-pass syntax highlighter
  const TOK_RE = /(#[^\n]*|\/\/[^\n]*|\/\*[\s\S]*?\*\/)|(["]{3}[\s\S]*?["]{3}|[']{3}[\s\S]*?[']{3}|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|\b(def|class|async|await|return|import|from|as|if|elif|else|for|while|try|except|finally|with|yield|raise|lambda|pass|break|continue|in|not|and|or|is|None|True|False|function|const|let|var|export|default|interface|type|struct|impl|pub|fn|func|package|match)\b|\b(\d+(?:\.\d+)?)\b|\b([A-Za-z_][A-Za-z0-9_]*)(?=\s*\()/g;
  function highlightCode(raw) {
    let out = '', last = 0, m; TOK_RE.lastIndex = 0;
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
  // REAL DRAGGABLE RESIZE HANDLES (Obsidian Native Ergonomics)
  // -----------------------------------------------------------------------
  function bindResize(handleEl, cssVar, isRight) {
    handleEl.addEventListener('mousedown', e => {
      e.preventDefault();
      handleEl.classList.add('dragging');
      const startX = e.clientX;
      const startW = parseInt(getComputedStyle(document.documentElement).getPropertyValue(cssVar), 10) || (isRight ? 296 : 244);
      const onMove = ev => {
        const dx = isRight ? (startX - ev.clientX) : (ev.clientX - startX);
        const w = Math.max(180, Math.min(480, startW + dx));
        document.documentElement.style.setProperty(cssVar, w + 'px');
        resizeCanvas(); drawGraph(); drawLocalGraph();
      };
      const onUp = () => {
        handleEl.classList.remove('dragging');
        window.removeEventListener('mousemove', onMove);
        window.removeEventListener('mouseup', onUp);
      };
      window.addEventListener('mousemove', onMove);
      window.addEventListener('mouseup', onUp);
    });
  }
  bindResize($('resizeLeft'), '--left-w', false);
  bindResize($('resizeRight'), '--right-w', true);

  // -----------------------------------------------------------------------
  // HOVER PAGE PREVIEW
  // -----------------------------------------------------------------------
  function bindHoverPreview(root) {
    root.querySelectorAll('[data-preview]').forEach(el => {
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
            $('hpDoc').textContent = p.note ? `Note: ${p.note}` : (p.doc || '');
            $('hpCode').innerHTML = highlightCode(p.snippet || '');
            const pop = $('hoverPop');
            pop.style.left = Math.min(window.innerWidth - 396, e.clientX + 14) + 'px';
            pop.style.top = Math.min(window.innerHeight - 310, Math.max(44, e.clientY - 12)) + 'px';
            pop.classList.add('show');
          } catch (_) {}
        }, 280);
      });
      el.addEventListener('mouseleave', () => { clearTimeout(S.previewTimer); $('hoverPop').classList.remove('show'); });
    });
  }

  // -----------------------------------------------------------------------
  // TABS, NAVIGATION HISTORY & REAL SPLIT-RIGHT DUAL PANE
  // -----------------------------------------------------------------------
  const VIEW_TITLES = {
    graph: 'Global Graph', canvas: 'Spatial Canvas', bases: 'Vault Bases', wiki: 'Living Wiki', search: 'Ask & Search',
    trace: 'Flow Tracer', health: 'Health & Risk', pack: 'Context Pack', review: 'PR Review', mcp: 'MCP & Clients'
  };

  // Open any workspace file + line directly in VS Code / Cursor / Windsurf / Zed
  function openInIde(absPath, line = 1) {
    if (!absPath) { toast('No file selected'); return; }
    const scheme = S.ideScheme || 'vscode';
    const posix = String(absPath).replace(/\\/g, '/');
    const norm = posix.startsWith('/') ? posix : '/' + posix;
    const uri = `${scheme}://file${encodeURI(norm)}:${Math.max(1, Number(line) || 1)}`;
    const a = document.createElement('a');
    a.href = uri;
    document.body.appendChild(a);
    a.click();
    a.remove();
    toast(`Opening in ${scheme} (line ${line})`);
  }
  $('sbIde').value = S.ideScheme;
  $('sbIde').addEventListener('change', e => {
    S.ideScheme = e.target.value;
    try { localStorage.setItem('codelore_ide', S.ideScheme); } catch (_) {}
    toast(`Editor set to ${S.ideScheme}`);
  });

  function pushHistory(tabId) {
    if (S.history[S.historyIdx] === tabId) return;
    S.history = S.history.slice(0, S.historyIdx + 1);
    S.history.push(tabId); S.historyIdx = S.history.length - 1;
  }

  function openViewTab(viewName) {
    const id = 'view:' + viewName;
    if (!S.tabs.some(t => t.id === id)) {
      S.tabs.push({ id, kind: 'view', view: viewName, title: VIEW_TITLES[viewName] || viewName, closable: viewName !== 'graph' });
    }
    activateTab(id);
  }

  async function openFileTab(relpath, { focusOnly = false, inSplit = false } = {}) {
    if (!S.nodeMap.has(relpath)) return;
    const fd = await api('/api/file?path=' + encodeURIComponent(relpath));
    if (inSplit) {
      S.splitOpen = true; S.splitFile = relpath;
      $('secondaryLeaf').classList.add('open');
      $('btnSplitRight').classList.add('is-active');
      $('secCrumb').innerHTML = relpath.split('/').map((s, i, a) => i === a.length - 1 ? `<strong>${esc(s)}</strong>` : esc(s)).join(' / ');
      renderFileInto($('secDocBody'), fd);
      setTimeout(() => { resizeCanvas(); fitView(); }, 40);
      return;
    }

    S.activeFile = relpath; S.activeFileDetail = fd;
    const imp = fd.impact || {};
    S.impactSet = {
      seed: new Set([relpath]),
      hop1: new Set(imp.direct_dependents || []),
      hop2: new Set((imp.transitive_dependents || []).map(x => x.path)),
      tests: new Set(imp.affected_tests || [])
    };
    renderRightDock(); renderLeftDock();

    if (focusOnly) {
      S.graphFocusedId = relpath;
      if (S.layout === 'radial') { computeTargetPositions(); setTimeout(fitView, 160); } else drawGraph();
      return;
    }
    if ($('rightDock').classList.contains('is-collapsed')) toggleRight();

    const id = 'file:' + relpath;
    if (!S.tabs.some(t => t.id === id)) {
      S.tabs.push({ id, kind: 'file', path: relpath, title: relpath.split('/').pop(), closable: true });
    }
    renderFileInto($('fileDocBody'), fd);
    activateTab(id);
  }

  function closeTab(id) {
    const idx = S.tabs.findIndex(t => t.id === id);
    if (idx < 0 || !S.tabs[idx].closable) return;
    S.tabs.splice(idx, 1);
    if (S.activeTabId === id) activateTab(S.tabs[Math.max(0, idx - 1)].id);
    else renderTabBar();
  }

  function activateTab(id, { recordHistory = true } = {}) {
    const tab = S.tabs.find(t => t.id === id); if (!tab) return;
    S.activeTabId = id;
    if (recordHistory) pushHistory(id);
    renderTabBar();
    document.querySelectorAll('.leaf-view').forEach(v => v.classList.remove('is-active'));
    document.querySelectorAll('.rib-icon[data-view]').forEach(b => b.classList.toggle('is-active', tab.kind === 'view' && b.dataset.view === tab.view));

    if (tab.kind === 'file') {
      $('lv-file').classList.add('is-active');
      $('viewBreadcrumb').innerHTML = tab.path.split('/').map((s, i, a) => i === a.length - 1 ? `<strong>${esc(s)}</strong>` : esc(s)).join(' / ');
      const starred = (S.vault.bookmarks || []).includes(tab.path);
      $('viewHeaderActions').innerHTML = `
        <button class="icon-btn ${starred ? 'is-active' : ''}" id="vhStar" title="Bookmark">${starred ? '★' : '☆'}</button>
        <button class="icon-btn" id="vhIde" title="Open in ${esc(S.ideScheme)}">Open in IDE</button>
        <button class="icon-btn" id="vhGraph" title="Focus in Graph">Graph</button>
        <button class="icon-btn" id="vhTrace" title="Trace Flow">Trace</button>
        <button class="icon-btn" id="vhPack" title="Pack Focus">Pack</button>
      `;
      $('vhStar').addEventListener('click', () => toggleBookmark(tab.path));
      $('vhIde').addEventListener('click', () => openInIde(S.activeFileDetail && S.activeFileDetail.abs_path, 1));
      $('vhGraph').addEventListener('click', () => { openViewTab('graph'); setLayout('radial'); });
      $('vhTrace').addEventListener('click', () => { $('traceSrc').value = tab.path; $('traceDst').value = ''; openViewTab('trace'); runTrace(); });
      $('vhPack').addEventListener('click', () => { $('packQuery').value = tab.path; S.packChecked.clear(); openViewTab('pack'); runPack(); });
      if (S.activeFile !== tab.path) openFileTab(tab.path);
    } else {
      $('lv-' + tab.view).classList.add('is-active');
      $('viewBreadcrumb').innerHTML = `<strong>${esc(tab.title)}</strong>`;
      $('viewHeaderActions').innerHTML = '';
      if (tab.view === 'graph') { resizeCanvas(); drawGraph(); }
      if (tab.view === 'canvas') loadCanvas(false);
      if (tab.view === 'bases') loadBases();
      if (tab.view === 'wiki') loadWiki();
      if (tab.view === 'health') loadHealth();
      if (tab.view === 'pack' && !S.lastPack) runPack();
      if (tab.view === 'review') loadReview();
      if (tab.view === 'mcp') { loadClients(); loadMcpSetup(); loadDiff(); }
    }
  }

  // Reusable Native Context Menu (Canvas Cards, Empty Canvas Quick-Add & Graph Nodes)
  function closeCtxMenu() { $('ctxMenu').classList.remove('open'); }
  function openCtxMenu(x, y, items) {
    const m = $('ctxMenu');
    m.innerHTML = items.map((it, i) => it === '-'
      ? '<div class="ctx-sep"></div>'
      : `<button class="ctx-item ${it.danger ? 'danger' : ''}" data-cxi="${i}"><span>${esc(it.label)}</span>${it.hint ? `<span class="ctx-hint">${esc(it.hint)}</span>` : ''}</button>`
    ).join('');
    m.style.left = Math.min(window.innerWidth - 220, Math.max(8, x)) + 'px';
    m.style.top = Math.min(window.innerHeight - Math.min(340, items.length * 32 + 12), Math.max(8, y)) + 'px';
    m.classList.add('open');
    m.querySelectorAll('[data-cxi]').forEach(btn => btn.addEventListener('click', ev => {
      ev.stopPropagation(); closeCtxMenu();
      const it = items[Number(btn.dataset.cxi)]; if (it && it.run) it.run();
    }));
  }
  window.addEventListener('click', closeCtxMenu);
  window.addEventListener('scroll', closeCtxMenu, true);

  function renderTabBar() {
    $('tabBar').innerHTML = S.tabs.map((t, idx) => `<div class="ws-tab ${t.id === S.activeTabId ? 'is-active' : ''}" draggable="true" data-tidx="${idx}" data-tid="${esc(t.id)}" title="${esc(t.path || t.title)}">
      <span class="ws-tab-name">${esc(t.title)}</span>
      ${t.closable ? `<span class="ws-tab-x" data-tx="${esc(t.id)}">✕</span>` : ''}
    </div>`).join('');
    $('tabBar').querySelectorAll('.ws-tab').forEach(el => {
      el.addEventListener('click', e => {
        if (e.target.dataset.tx) { e.stopPropagation(); closeTab(e.target.dataset.tx); return; }
        activateTab(el.dataset.tid);
      });
      el.addEventListener('auxclick', e => { if (e.button === 1) { e.preventDefault(); closeTab(el.dataset.tid); } });
      el.addEventListener('dragstart', e => { e.dataTransfer.setData('text/codelore-tab', el.dataset.tidx); });
      el.addEventListener('dragover', e => { if (e.dataTransfer.types.includes('text/codelore-tab')) { e.preventDefault(); el.classList.add('drag-over'); } });
      el.addEventListener('dragleave', () => el.classList.remove('drag-over'));
      el.addEventListener('drop', e => {
        el.classList.remove('drag-over');
        const from = Number(e.dataTransfer.getData('text/codelore-tab')), to = Number(el.dataset.tidx);
        if (Number.isFinite(from) && Number.isFinite(to) && from !== to && S.tabs[from]) {
          const [moved] = S.tabs.splice(from, 1);
          S.tabs.splice(to, 0, moved);
          renderTabBar();
        }
      });
    });
  }

  $('btnNavBack').addEventListener('click', () => { if (S.historyIdx > 0) { S.historyIdx--; activateTab(S.history[S.historyIdx], { recordHistory: false }); } });
  $('btnNavFwd').addEventListener('click', () => { if (S.historyIdx < S.history.length - 1) { S.historyIdx++; activateTab(S.history[S.historyIdx], { recordHistory: false }); } });

  function toggleSplitRight() {
    if (S.splitOpen) {
      S.splitOpen = false; $('secondaryLeaf').classList.remove('open'); $('btnSplitRight').classList.remove('is-active');
      setTimeout(() => { resizeCanvas(); drawGraph(); }, 40);
      return;
    }
    const target = S.activeFile || (S.nodes.find(n => !n.is_test) || S.nodes[0] || {}).id;
    if (target) openFileTab(target, { inSplit: true });
  }
  $('btnSplitRight').addEventListener('click', toggleSplitRight);
  $('btnCloseSplit').addEventListener('click', toggleSplitRight);
  document.querySelectorAll('.rib-icon[data-view]').forEach(b => b.addEventListener('click', () => openViewTab(b.dataset.view)));
  $('sbHealth').addEventListener('click', () => openViewTab('health'));

  // -----------------------------------------------------------------------
  // BORDERLESS CODE DOCUMENT RENDERER (Live-Preview Markdown Lore + Line-Click IDE Jump)
  // -----------------------------------------------------------------------
  function renderLoreMarkdown(md) {
    if (!md || !md.trim()) return `<span style="color:var(--text-faint)">Click to write engineering notes, invariants, or [[file.py]] links...</span>`;
    let html = esc(md);
    html = html.replace(/`([^`]+)`/g, '<code>$1</code>');
    html = html.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    html = html.replace(/\[\[([^\]]+)\]\]/g, (_, raw) => {
      const target = raw.trim();
      const hit = S.nodes.find(n => n.id === target || n.label === target || n.id.endsWith('/' + target));
      return hit ? `<a class="wikilink" data-open-file="${esc(hit.id)}" data-preview="${esc(hit.id)}">[[${esc(target)}]]</a>` : `<code>[[${esc(target)}]]</code>`;
    });
    return html.replace(/\n/g, '<br/>');
  }

  function renderCodeLines(raw, absPath, filter = '') {
    const q = filter.trim().toLowerCase();
    const lines = (raw || '').split('\n');
    return lines.map((ln, idx) => {
      if (q && !ln.toLowerCase().includes(q)) return '';
      const num = idx + 1;
      return `<div class="code-line"><span class="code-ln" data-ide-ln="${num}" title="Open line ${num} in IDE">${num}</span><span class="code-src">${highlightCode(ln)}</span></div>`;
    }).join('') || '<div style="padding:12px;color:var(--text-faint)">No matching lines.</div>';
  }

  function renderFileInto(container, fd) {
    const node = S.nodeMap.get(fd.path) || {}, imp = fd.impact || {}, deps = fd.deps || {};
    const riskCol = imp.risk_level === 'high' ? 'var(--err)' : imp.risk_level === 'medium' ? 'var(--warn)' : 'var(--ok)';

    container.innerHTML = `
      <h1 class="doc-title">${esc(fd.path.split('/').pop())}</h1>
      ${fd.module_doc ? `<p class="doc-lead">${esc(fd.module_doc)}</p>` : ''}

      <section class="props-block">
        <div class="props-heading">Properties</div>
        <table class="props-table">
          <tr><td class="pk">path</td><td class="pv" style="font-family:var(--font-mono)">${esc(fd.path)}</td></tr>
          <tr><td class="pk">language</td><td class="pv">${esc(fd.language)} · ${fd.lines} lines</td></tr>
          <tr><td class="pk">layer</td><td class="pv">Layer L${node.layer ?? 0}</td></tr>
          <tr><td class="pk">links</td><td class="pv">${(deps.imported_by || []).length} backlinks · ${(deps.imports || []).length} outgoing</td></tr>
          <tr><td class="pk">hotspot_risk</td><td class="pv">${node.hotspot_score ?? 0} / 100 · <span style="color:${riskCol}">${esc(imp.risk_level || 'low')} blast (${imp.total_impacted_files || 0} impacted)</span></td></tr>
        </table>
      </section>

      <section class="lore-inline">
        <div class="lore-hdr">
          <span>Lore note — supports **bold**, \`code\` &amp; [[file.py]] links (Ctrl+Enter to save)</span>
          <button class="icon-btn" data-save-lore style="height:22px">Save</button>
        </div>
        <div class="lore-rendered" data-lore-view>${renderLoreMarkdown(fd.note || '')}</div>
        <textarea class="lore-editor" data-lore-ta style="display:none" placeholder="Write engineering notes, invariants, or [[related_file.py]] links...">${esc(fd.note || '')}</textarea>
      </section>

      <div class="doc-sec-title">
        <span>Source <span style="font-weight:400;color:var(--text-faint)">(click any line # to jump in IDE)</span></span>
        <span style="display:inline-flex;align-items:center;gap:8px">
          <input class="flat-input" data-code-filter style="height:22px;width:150px;font-size:11px;padding:2px 7px" placeholder="Filter lines..." />
          <span style="font-family:var(--font-mono);font-size:11px;font-weight:400">${fd.truncated ? 'cAST excerpt' : fd.lines + ' lines'}</span>
        </span>
      </div>
      <div class="code-lines" data-code-box>${renderCodeLines(fd.excerpt || '', fd.abs_path)}</div>

      <div class="doc-sec-title"><span>Linked mentions (Backlinks)</span><span>${(imp.direct_dependents || []).length}</span></div>
      <div class="quiet-list">
        ${(imp.direct_dependents || []).map(p => `<div class="quiet-row" data-open-file="${esc(p)}" data-preview="${esc(p)}"><span>${esc(p)}</span><span class="quiet-tag">dependent</span></div>`).join('') || '<div style="font-size:12px;color:var(--text-faint);padding:4px 0">No incoming dependents.</div>'}
      </div>

      ${(imp.affected_tests || []).length ? `
        <div class="doc-sec-title"><span>Affected tests</span><span>${imp.affected_tests.length}</span></div>
        <div class="quiet-list">${imp.affected_tests.map(p => `<div class="quiet-row" data-open-file="${esc(p)}" data-preview="${esc(p)}"><span>${esc(p)}</span><span class="quiet-tag" style="color:var(--ok)">test</span></div>`).join('')}</div>
      ` : ''}
    `;

    const saveBtn = container.querySelector('[data-save-lore]');
    const loreView = container.querySelector('[data-lore-view]');
    const ta = container.querySelector('[data-lore-ta]');
    const commitLore = async () => {
      const note = ta.value;
      const res = await api('/api/vault/note', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ path: fd.path, note }) });
      if (note.trim()) S.vault.notes[fd.path] = note; else delete S.vault.notes[fd.path];
      S.previewCache.delete(fd.path); fd.note = res.note;
      updateStatusBar(); renderLeftDock(); renderFileInto(container, fd);
      toast('Saved note to .codelore_cache/vault.json');
    };
    loreView.addEventListener('click', e => {
      if (e.target.closest('[data-open-file]')) return;
      loreView.style.display = 'none'; ta.style.display = 'block'; ta.focus();
    });
    ta.addEventListener('keydown', e => { if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') { e.preventDefault(); commitLore(); } });
    saveBtn.addEventListener('click', commitLore);

    const codeBox = container.querySelector('[data-code-box]');
    const codeFilter = container.querySelector('[data-code-filter]');
    const bindLineClicks = () => codeBox.querySelectorAll('[data-ide-ln]').forEach(el => el.addEventListener('click', () => openInIde(fd.abs_path, Number(el.dataset.ideLn))));
    bindLineClicks();
    codeFilter.addEventListener('input', () => { codeBox.innerHTML = renderCodeLines(fd.excerpt || '', fd.abs_path, codeFilter.value); bindLineClicks(); });

    container.querySelectorAll('[data-open-file]').forEach(el => el.addEventListener('click', e => {
      openFileTab(el.dataset.openFile, { inSplit: e.ctrlKey || e.metaKey });
    }));
    bindHoverPreview(container);
  }

  // -----------------------------------------------------------------------
  // LEFT DOCK (Files | Bookmarks | Tags)
  // -----------------------------------------------------------------------
  function getTagsMap() {
    const map = new Map();
    const add = (t, id) => { if (!map.has(t)) map.set(t, []); map.get(t).push(id); };
    for (const n of S.nodes) {
      if (n.is_index) continue;
      add('#' + n.language, n.id);
      if (n.hotspot_score >= 55) add('#hotspot', n.id);
      if (n.layer === 0 && !n.is_test) add('#entrypoint', n.id);
      if (n.is_test) add('#tests', n.id);
      if (n.is_orphan) add('#orphan', n.id);
      if (S.vault.notes[n.id]) add('#noted', n.id);
    }
    return map;
  }

  function renderLeftDock() {
    const body = $('leftDockBody'), q = S.filterText.trim().toLowerCase();
    if (S.leftTab === 'bookmarks') {
      const bms = (S.vault.bookmarks || []).filter(p => S.nodeMap.has(p) && (!q || p.toLowerCase().includes(q)));
      body.innerHTML = bms.length
        ? bms.map(p => `<div class="nav-file ${p === S.activeFile ? 'is-active' : ''}" style="padding-left:8px" data-open-file="${esc(p)}" data-preview="${esc(p)}"><span class="nav-file-name">${esc(p)}</span><button class="nav-star on" data-star="${esc(p)}">★</button></div>`).join('')
        : `<div style="padding:12px 8px;color:var(--text-faint);font-size:12px">No bookmarks yet. Hover any file and click ☆ to pin it.</div>`;
    } else if (S.leftTab === 'tags') {
      body.innerHTML = [...getTagsMap().entries()].sort((a, b) => b[1].length - a[1].length).map(([tag, arr]) => `
        <div class="nav-file ${S.activeTag === tag ? 'is-active' : ''}" style="padding-left:8px" data-tag="${esc(tag)}">
          <span>${esc(tag)}</span><span class="nav-file-meta">${arr.length}</span>
        </div>`).join('');
      body.querySelectorAll('[data-tag]').forEach(el => el.addEventListener('click', () => {
        S.activeTag = S.activeTag === el.dataset.tag ? '' : el.dataset.tag;
        S.leftTab = 'files';
        document.querySelectorAll('[data-ltab]').forEach(b => b.classList.toggle('is-active', b.dataset.ltab === 'files'));
        renderLeftDock(); drawGraph();
      }));
      return;
    } else {
      const vis = visibleNodes().filter(n => !n.is_index), byDir = new Map();
      for (const n of vis) { if (!byDir.has(n.dir)) byDir.set(n.dir, []); byDir.get(n.dir).push(n); }
      const dirs = [...byDir.keys()].sort((a, b) => (a === '.' ? -1 : b === '.' ? 1 : a.localeCompare(b)));
      const tagBar = S.activeTag ? `<div style="display:flex;justify-content:space-between;align-items:center;padding:3px 6px 6px;font-size:11.5px;color:var(--accent-text)"><span>${esc(S.activeTag)}</span><button class="icon-btn" id="btnClrTag" style="height:20px">✕</button></div>` : '';
      body.innerHTML = tagBar + dirs.map(d => {
        const arr = byDir.get(d).sort((a, b) => b.pagerank - a.pagerank || a.label.localeCompare(b.label));
        const closed = S.collapsedDirs.has(d) && !q;
        return `<div class="nav-folder-title" data-fdir="${esc(d)}"><span>${closed ? '›' : '▾'} ${esc(d === '.' ? '(root)' : d)}</span><span style="font-weight:400;color:var(--text-faint)">${arr.length}</span></div>` +
          (closed ? '' : arr.map(n => {
            const st = (S.vault.bookmarks || []).includes(n.id), noted = Boolean(S.vault.notes[n.id]);
            return `<div class="nav-file ${n.id === S.activeFile ? 'is-active' : ''}" data-open-file="${esc(n.id)}" data-preview="${esc(n.id)}">
              <span class="nav-file-name">${esc(n.label)}</span>
              <span class="nav-file-meta">
                ${noted ? '<span title="Has Lore Note" style="color:var(--accent)">•</span>' : ''}
                ${n.hotspot_score >= 70 ? '<span title="Hotspot" style="color:var(--err)">●</span>' : ''}
                <button class="nav-star ${st ? 'on' : ''}" data-star="${esc(n.id)}">${st ? '★' : '☆'}</button>
              </span>
            </div>`;
          }).join(''));
      }).join('');
      body.querySelectorAll('[data-fdir]').forEach(el => el.addEventListener('click', () => {
        const d = el.dataset.fdir;
        if (S.collapsedDirs.has(d)) S.collapsedDirs.delete(d); else S.collapsedDirs.add(d);
        renderLeftDock();
      }));
      const ct = $('btnClrTag'); if (ct) ct.addEventListener('click', () => { S.activeTag = ''; renderLeftDock(); drawGraph(); });
    }
    body.querySelectorAll('[data-open-file]').forEach(el => {
      el.setAttribute('draggable', 'true');
      el.addEventListener('dragstart', e => { e.dataTransfer.setData('text/codelore-file', el.dataset.openFile); });
      el.addEventListener('mouseenter', () => { S.hoveredId = el.dataset.openFile; drawGraph(); });
      el.addEventListener('mouseleave', () => { S.hoveredId = null; drawGraph(); });
      el.addEventListener('click', e => {
        if (e.target.dataset.star) { e.stopPropagation(); toggleBookmark(e.target.dataset.star); return; }
        openFileTab(el.dataset.openFile, { inSplit: e.ctrlKey || e.metaKey });
      });
    });
    bindHoverPreview(body);
  }

  async function toggleBookmark(path) {
    const res = await api('/api/vault/bookmark', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ path }) });
    S.vault.bookmarks = res.bookmarks; updateStatusBar(); renderLeftDock();
    if (S.activeTabId === 'file:' + path) activateTab(S.activeTabId, { recordHistory: false });
    toast(res.bookmarked ? `Bookmarked ${path}` : `Removed bookmark`);
  }
  document.querySelectorAll('[data-ltab]').forEach(b => b.addEventListener('click', () => { S.leftTab = b.dataset.ltab; document.querySelectorAll('[data-ltab]').forEach(x => x.classList.toggle('is-active', x === b)); renderLeftDock(); }));
  $('vaultFilter').addEventListener('input', e => { S.filterText = e.target.value; renderLeftDock(); drawGraph(); });

  // -----------------------------------------------------------------------
  // RIGHT DOCK (Live Local Graph + Quiet Backlinks / Outgoing / Outline)
  // -----------------------------------------------------------------------
  const lgCanvas = $('localGraphCanvas'), lgCtx = lgCanvas.getContext('2d');

  function drawLocalGraph() {
    const rect = lgCanvas.parentElement.getBoundingClientRect();
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    lgCanvas.width = Math.max(1, Math.floor(rect.width * dpr));
    lgCanvas.height = Math.max(1, Math.floor(rect.height * dpr));
    lgCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const w = rect.width, h = rect.height;
    lgCtx.clearRect(0, 0, w, h);

    const centerId = S.activeFile || (S.nodes[0] && S.nodes[0].id);
    if (!centerId || !S.nodeMap.has(centerId)) return;
    $('lgTitle').textContent = centerId.split('/').pop();

    const maxDepth = Number($('lgDepth').value || 1), maxN = maxDepth === 1 ? 10 : 14;
    const depthMap = new Map([[centerId, 0]]), roleMap = new Map([[centerId, 'center']]);
    const localEdges = [], queue = [centerId];
    const ordered = S.edges.slice().sort((a, b) => (((S.nodeMap.get(a.source)||{}).is_test || (S.nodeMap.get(a.target)||{}).is_test)?1:0) - (((S.nodeMap.get(b.source)||{}).is_test || (S.nodeMap.get(b.target)||{}).is_test)?1:0));

    while (queue.length) {
      const cur = queue.shift(), d = depthMap.get(cur); if (d >= maxDepth) continue;
      for (const e of ordered) {
        if (e.source === cur && S.nodeMap.has(e.target)) {
          if (!depthMap.has(e.target) && depthMap.size < maxN) { depthMap.set(e.target, d + 1); roleMap.set(e.target, 'out'); queue.push(e.target); }
          if (depthMap.has(e.target)) localEdges.push(e);
        } else if (e.target === cur && S.nodeMap.has(e.source)) {
          if (!depthMap.has(e.source) && depthMap.size < maxN) { depthMap.set(e.source, d + 1); roleMap.set(e.source, 'in'); queue.push(e.source); }
          if (depthMap.has(e.source)) localEdges.push(e);
        }
      }
    }

    const cx = w / 2, cy = h / 2 + 10, pos = new Map([[centerId, { x: cx, y: cy }]]);
    const r1 = [...depthMap.entries()].filter(([, d]) => d === 1).map(([id]) => id);
    const r2 = [...depthMap.entries()].filter(([, d]) => d >= 2).map(([id]) => id);
    r1.forEach((id, i) => { const a = (i / Math.max(1, r1.length)) * Math.PI * 2 - Math.PI / 2; pos.set(id, { x: cx + Math.cos(a) * w * 0.35, y: cy + Math.sin(a) * h * 0.33 }); });
    r2.forEach((id, i) => { const a = (i / Math.max(1, r2.length)) * Math.PI * 2 - Math.PI / 4; pos.set(id, { x: cx + Math.cos(a) * w * 0.43, y: cy + Math.sin(a) * h * 0.41 }); });

    const isLight = document.documentElement.getAttribute('data-theme') === 'light';
    for (const e of localEdges) {
      const a = pos.get(e.source), b = pos.get(e.target); if (!a || !b) continue;
      const direct = e.source === centerId || e.target === centerId;
      lgCtx.strokeStyle = direct ? (isLight ? 'rgba(2,132,199,0.45)' : 'rgba(56,189,248,0.42)') : (isLight ? 'rgba(15,23,42,0.10)' : 'rgba(255,255,255,0.08)');
      lgCtx.lineWidth = direct ? 1.1 : 0.7;
      lgCtx.beginPath(); lgCtx.moveTo(a.x, a.y); lgCtx.lineTo(b.x, b.y); lgCtx.stroke();
    }

    S.localGraphNodes = [];
    for (const [id, pt] of pos.entries()) {
      const isC = id === centerId, r = isC ? 6.5 : 4.2;
      S.localGraphNodes.push({ id, x: pt.x, y: pt.y, r });
      lgCtx.beginPath(); lgCtx.arc(pt.x, pt.y, r, 0, Math.PI * 2);
      lgCtx.fillStyle = isC ? (isLight ? '#0284c7' : '#38bdf8') : (isLight ? '#64748b' : '#8b92a1');
      lgCtx.fill();
      lgCtx.fillStyle = isC ? (isLight ? '#1a1d24' : '#eef1f6') : (isLight ? '#5a6270' : '#8b92a1');
      lgCtx.font = `${isC ? 600 : 400} 9.5px ui-monospace, monospace`; lgCtx.textAlign = 'center';
      lgCtx.fillText(id.split('/').pop().slice(0, 15), pt.x, pt.y + r + 10);
    }
  }
  lgCanvas.addEventListener('click', e => {
    const r = lgCanvas.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
    const hit = S.localGraphNodes.find(n => Math.hypot(x - n.x, y - n.y) <= n.r + 6);
    if (hit) openFileTab(hit.id);
  });
  $('lgDepth').addEventListener('change', drawLocalGraph);

  function renderRightDock() {
    drawLocalGraph();
    const body = $('rightDockBody'), fd = S.activeFileDetail;
    if (!fd) { body.innerHTML = `<div style="padding:12px 8px;color:var(--text-faint);font-size:12px">Select any file to view its Local Graph, Backlinks, Outgoing Links, and AST Outline.</div>`; return; }
    const deps = fd.deps || {}, imp = fd.impact || {};

    if (S.rightTab === 'outline') {
      const syms = (fd.symbols || []).filter(s => s.kind !== 'variable' && s.kind !== 'key');
      body.innerHTML = `<div class="dock-sec-hdr"><span>Symbols</span><span>${syms.length}</span></div>` +
        (syms.map(s => `<div class="quiet-row" data-trace-s="${esc(s.name)}"><span style="overflow:hidden;text-overflow:ellipsis">${esc(s.qualname)}</span><span class="quiet-tag" data-ide-line="${s.lineno}" title="Open line ${s.lineno} in IDE" style="color:var(--accent-text)">:${s.lineno}</span></div>`).join('') || '<div style="padding:8px;color:var(--text-faint);font-size:12px">No definitions</div>');
      body.querySelectorAll('[data-trace-s]').forEach(el => el.addEventListener('click', e => {
        if (e.target.dataset.ideLine) { e.stopPropagation(); openInIde(fd.abs_path, e.target.dataset.ideLine); return; }
        $('traceSrc').value = el.dataset.traceS; $('traceDst').value = ''; openViewTab('trace'); runTrace();
      }));
      return;
    }

    if (S.rightTab === 'outgoing') {
      const out = deps.imports || [];
      body.innerHTML = `<div class="dock-sec-hdr"><span>Outgoing imports</span><span>${out.length}</span></div>` +
        (out.map(p => `<div class="quiet-row" data-open-file="${esc(p)}" data-preview="${esc(p)}"><span>${esc(p)}</span></div>`).join('') || '<div style="padding:8px;color:var(--text-faint);font-size:12px">No outgoing workspace imports</div>');
    } else {
      const inc = deps.imported_by || [], tests = imp.affected_tests || [];
      body.innerHTML = `
        <div class="dock-sec-hdr"><span>Linked mentions</span><span>${inc.length}</span></div>
        ${inc.map(p => `<div class="quiet-row" data-open-file="${esc(p)}" data-preview="${esc(p)}"><span>${esc(p)}</span></div>`).join('') || '<div style="padding:8px;color:var(--text-faint);font-size:12px">No incoming backlinks</div>'}
        <div class="dock-sec-hdr" style="margin-top:8px"><span>Affected tests</span><span>${tests.length}</span></div>
        ${tests.map(p => `<div class="quiet-row" data-open-file="${esc(p)}" data-preview="${esc(p)}"><span>${esc(p)}</span></div>`).join('') || '<div style="padding:8px;color:var(--text-faint);font-size:12px">None</div>'}
      `;
    }
    body.querySelectorAll('[data-open-file]').forEach(el => el.addEventListener('click', e => openFileTab(el.dataset.openFile, { inSplit: e.ctrlKey || e.metaKey })));
    bindHoverPreview(body);
  }
  document.querySelectorAll('[data-rtab]').forEach(b => b.addEventListener('click', () => { S.rightTab = b.dataset.rtab; document.querySelectorAll('[data-rtab]').forEach(x => x.classList.toggle('is-active', x === b)); renderRightDock(); }));

  // -----------------------------------------------------------------------
  // MINIMAL OBSIDIAN GLOBAL GRAPH ENGINE (Hover Dimming, Crisp Lines, 4 Layouts)
  // -----------------------------------------------------------------------
  const canvas = $('graphCanvas'), ctx = canvas.getContext('2d');
  function resizeCanvas() {
    const rect = canvas.parentElement.getBoundingClientRect(), dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.max(1, Math.floor(rect.width * dpr)); canvas.height = Math.max(1, Math.floor(rect.height * dpr));
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  window.addEventListener('resize', () => { resizeCanvas(); drawGraph(); drawLocalGraph(); });

  function egoNeighborhoodSet(centerId, depth) {
    if (!centerId || !depth) return null;
    const seen = new Set([centerId]);
    let frontier = [centerId];
    for (let hop = 0; hop < depth; hop++) {
      const next = [];
      for (const cur of frontier) {
        for (const e of S.edges) {
          if (e.source === cur && !seen.has(e.target)) { seen.add(e.target); next.push(e.target); }
          if (e.target === cur && !seen.has(e.source)) { seen.add(e.source); next.push(e.source); }
        }
      }
      frontier = next;
    }
    return seen;
  }

  function visibleNodes() {
    const q = S.filterText.trim().toLowerCase();
    const tagSet = S.activeTag ? new Set((getTagsMap().get(S.activeTag) || [])) : null;
    const egoSet = S.egoDepth > 0 && S.activeFile ? egoNeighborhoodSet(S.activeFile, S.egoDepth) : null;
    return S.nodes.filter(n => {
      if (n.is_index) return S.showIndexHub && S.layout === 'constellation' && !q && !tagSet && !egoSet;
      if (!S.showTests && n.is_test) return false;
      if (tagSet && !tagSet.has(n.id)) return false;
      if (egoSet && !egoSet.has(n.id)) return false;
      if (q && !n.id.toLowerCase().includes(q)) return false;
      if (S.timeLapseLayer !== null && (n.layer || 0) < S.timeLapseLayer) return false;
      return true;
    });
  }

  function flyToNode(nodeId) {
    const n = S.nodeMap.get(nodeId);
    if (!n || !Number.isFinite(n.x) || S.layout === 'treemap') return;
    const rect = canvas.parentElement.getBoundingClientRect();
    const z = Math.max(S.cam.zoom, 1.05);
    S.camTarget = { x: rect.width / 2 - n.x * z, y: rect.height / 2 - n.y * z, zoom: z };
  }

  function heatColor(s) { return s >= 75 ? '#f87171' : s >= 48 ? '#fb923c' : s >= 25 ? '#eab308' : '#525b6e'; }
  function getFocusNeighborhood() {
    const focus = S.hoveredId || S.graphFocusedId;
    if (!focus) return null;
    const set = new Set([focus]);
    for (const e of S.edges) { if (e.source === focus) set.add(e.target); if (e.target === focus) set.add(e.source); }
    return { focus, set };
  }

  function nodeColor(n, focusInfo, isLight) {
    if (S.overlay === 'hotspots') return n.is_index ? (isLight ? '#475569' : '#c5cbd6') : heatColor(n.hotspot_score || 0);
    if (S.overlay === 'cycles') return n.in_cycle ? '#f87171' : (isLight ? '#cbd5e1' : '#3a404d');
    if (S.overlay === 'orphans') return n.is_orphan ? '#38bdf8' : (isLight ? '#cbd5e1' : '#3a404d');
    if (S.overlay === 'coupling') return S.couplings.some(c => c.file_a === n.id || c.file_b === n.id) ? '#38bdf8' : (isLight ? '#cbd5e1' : '#3a404d');
    if (focusInfo && n.id === focusInfo.focus) return isLight ? '#0284c7' : '#38bdf8';
    if (S.layout === 'treemap') return LANG_DOT[n.language] || '#38bdf8';
    if (n.is_index) return isLight ? '#475569' : '#b8c0cc';
    return isLight ? '#717a8a' : '#9aa2b0';
  }

  function setLayout(name) {
    S.layout = name;
    document.querySelectorAll('[data-layout]').forEach(b => b.classList.toggle('is-active', b.dataset.layout === name));
    computeTargetPositions();
    if (name === 'treemap') drawGraph(); else setTimeout(fitView, 180);
  }

  function computeTargetPositions() {
    const vis = visibleNodes(); if (!vis.length || S.layout === 'treemap') { S.simTicks = 0; return; }
    if (S.layout === 'layered') {
      const byL = new Map(); for (const n of vis) { const l = n.layer || 0; if (!byL.has(l)) byL.set(l, []); byL.get(l).push(n); }
      const layers = [...byL.keys()].sort((a, b) => a - b), subGap = 148, lGap = 128;
      const meta = layers.map(l => { const arr = byL.get(l).sort((a, b) => b.pagerank - a.pagerank || a.id.localeCompare(b.id)); const cols = arr.length > 8 ? 2 : 1; return { l, arr, cols, rows: Math.ceil(arr.length / cols), w: cols === 2 ? subGap + 144 : 164 }; });
      let cx = -(meta.reduce((s, m) => s + m.w, 0) + Math.max(0, meta.length - 1) * lGap) / 2;
      for (const m of meta) {
        const mid = cx + m.w / 2, rg = 72, totH = Math.max(1, m.rows - 1) * rg;
        m.arr.forEach((n, i) => { n.tx = mid + (m.cols === 2 ? ((i % 2 === 0 ? -subGap : subGap) / 2) : 0); n.ty = Math.floor(i / m.cols) * rg - totH / 2; if (!Number.isFinite(n.x)) { n.x = n.tx; n.y = n.ty; } });
        cx += m.w + lGap;
      }
      S.simTicks = 28; return;
    }
    if (S.layout === 'radial') {
      const cid = S.activeFile || (vis.slice().sort((a, b) => b.pagerank - a.pagerank)[0] || vis[0]).id;
      const rings = { 0: [], 1: [], 2: [], 3: [] };
      for (const n of vis) { if (n.id === cid) rings[0].push(n); else if (S.impactSet && S.impactSet.hop1.has(n.id)) rings[1].push(n); else if (S.impactSet && S.impactSet.hop2.has(n.id)) rings[2].push(n); else rings[3].push(n); }
      [0, 1, 2, 3].forEach(r => rings[r].forEach((n, i) => { const rad = [0, 175, 315, 455][r]; if (r === 0) { n.tx = 0; n.ty = 0; } else { const a = (i / Math.max(1, rings[r].length)) * Math.PI * 2 - Math.PI / 2; n.tx = Math.cos(a) * rad; n.ty = Math.sin(a) * rad; } if (!Number.isFinite(n.x)) { n.x = n.tx; n.y = n.ty; } }));
      S.simTicks = 28; return;
    }
    // Golden-angle spherical constellation placement around center Index hub (zero initial clumps!)
    const golden = 2.399963229728653;
    const ordered = vis.slice().sort((a, b) => (b.is_index ? 1 : 0) - (a.is_index ? 1 : 0) || (b.in_degree + b.out_degree) - (a.in_degree + a.out_degree));
    ordered.forEach((n, i) => {
      if (n.is_index) { n.x = 0; n.y = 0; n.vx = 0; n.vy = 0; return; }
      if (!Number.isFinite(n.x)) {
        const a = i * golden, rad = 82 + Math.sqrt(i) * 86;
        n.x = Math.cos(a) * rad; n.y = Math.sin(a) * rad; n.vx = 0; n.vy = 0;
      }
    });
    const warmup = vis.length > 300 ? 85 : vis.length > 120 ? 140 : 210;
    runForceSteps(vis, warmup); S.simTicks = vis.length > 400 ? 12 : 24;
  }

  // Barnes-Hut Quadtree O(n log n) Force Layout (scales smoothly to 2,000+ files)
  function qtMake(cx, cy, half) {
    return { cx, cy, half, mass: 0, mx: 0, my: 0, body: null, ch: null };
  }
  function qtSubIndex(q, x, y) { return (x >= q.cx ? 1 : 0) + (y >= q.cy ? 2 : 0); }
  function qtInsert(q, n, depth) {
    if (q.mass === 0) { q.body = n; q.mass = 1; q.mx = n.x; q.my = n.y; return; }
    if (depth >= 14) {
      const m = q.mass + 1;
      q.mx = (q.mx * q.mass + n.x) / m; q.my = (q.my * q.mass + n.y) / m;
      q.mass = m; q.body = null; return;
    }
    if (!q.ch) {
      const h2 = q.half * 0.5;
      q.ch = [
        qtMake(q.cx - h2, q.cy - h2, h2), qtMake(q.cx + h2, q.cy - h2, h2),
        qtMake(q.cx - h2, q.cy + h2, h2), qtMake(q.cx + h2, q.cy + h2, h2)
      ];
      if (q.body) { const old = q.body; q.body = null; qtInsert(q.ch[qtSubIndex(q, old.x, old.y)], old, depth + 1); }
    }
    qtInsert(q.ch[qtSubIndex(q, n.x, n.y)], n, depth + 1);
    const m = q.mass + 1;
    q.mx = (q.mx * q.mass + n.x) / m; q.my = (q.my * q.mass + n.y) / m;
    q.mass = m;
  }
  function qtBuild(vis) {
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    for (const n of vis) {
      if (n.x < minX) minX = n.x; if (n.x > maxX) maxX = n.x;
      if (n.y < minY) minY = n.y; if (n.y > maxY) maxY = n.y;
    }
    const half = Math.max(64, (maxX - minX) * 0.52, (maxY - minY) * 0.52);
    const root = qtMake((minX + maxX) * 0.5, (minY + maxY) * 0.5, half);
    for (const n of vis) qtInsert(root, n, 0);
    return root;
  }
  function qtApplyForce(q, a, theta, repel) {
    if (!q || q.mass === 0) return;
    if (!q.ch && q.body === a) return;
    const dx = a.x - q.mx, dy = a.y - q.my, d2 = dx * dx + dy * dy + 0.01, d = Math.sqrt(d2);
    if (!q.ch || (q.half * 2) / d < theta) {
      let f = (repel * q.mass) / d2;
      if (!q.ch && q.body) {
        const minSep = a.r + q.body.r + 88;
        if (d < minSep) f += (minSep - d) * 0.28;
      }
      a.vx += (dx / d) * f; a.vy += (dy / d) * f;
      return;
    }
    for (let i = 0; i < 4; i++) if (q.ch[i].mass > 0) qtApplyForce(q.ch[i], a, theta, repel);
  }

  function runForceSteps(vis, steps) {
    if (vis.length < 2) return;
    const idSet = new Set(vis.map(n => n.id)), ve = S.edges.filter(e => idSet.has(e.source) && idSet.has(e.target));
    const repel = S.repelForce * 1.45;
    const useQuad = vis.length > 40;
    const theta = 0.72;
    for (let s = 0; s < steps; s++) {
      if (useQuad) {
        const root = qtBuild(vis);
        for (let i = 0; i < vis.length; i++) qtApplyForce(root, vis[i], theta, repel);
      } else {
        for (let i = 0; i < vis.length; i++) {
          const a = vis[i];
          for (let j = i + 1; j < vis.length; j++) {
            const b = vis[j], dx = a.x - b.x, dy = a.y - b.y, d2 = dx * dx + dy * dy + 0.01, d = Math.sqrt(d2);
            const minSep = a.r + b.r + 88;
            let f = repel / d2;
            if (d < minSep) f += (minSep - d) * 0.28;
            const fx = (dx / d) * f, fy = (dy / d) * f;
            a.vx += fx; a.vy += fy; b.vx -= fx; b.vy -= fy;
          }
        }
      }
      // Delicate spring links pulling connected modules into organic radial neighborhoods
      for (const e of ve) {
        const a = S.nodeMap.get(e.source), b = S.nodeMap.get(e.target); if (!a || !b) continue;
        const dx = b.x - a.x, dy = b.y - a.y, d = Math.sqrt(dx * dx + dy * dy) || 1;
        const targetD = e.kind === 'index' ? S.linkDist * 1.45 : S.linkDist;
        const k = e.kind === 'index' ? 0.0055 : 0.011;
        const f = (d - targetD) * k;
        a.vx += (dx / d) * f; a.vy += (dy / d) * f; b.vx -= (dx / d) * f; b.vy -= (dy / d) * f;
      }
      // Uniform gentle radial gravity toward (0,0) -> balanced circular constellation
      for (const n of vis) {
        if (n.is_index) { n.x *= 0.85; n.y *= 0.85; n.vx = 0; n.vy = 0; continue; }
        n.vx = (n.vx - n.x * 0.018) * 0.80;
        n.vy = (n.vy - n.y * 0.018) * 0.80;
        if (S.draggingNode !== n && !n.pinned) {
          n.x += Math.max(-22, Math.min(22, n.vx));
          n.y += Math.max(-22, Math.min(22, n.vy));
        }
      }
    }
  }

  function layoutRects(items, x, y, w, h, out) {
    if (!items.length || w <= 2 || h <= 2) return;
    if (items.length === 1) { out.push({ item: items[0], x, y, w, h }); return; }
    const tot = items.reduce((s, it) => s + it._w, 0) || 1; let acc = 0, sp = 1;
    for (let i = 0; i < items.length - 1; i++) { acc += items[i]._w; if (acc >= tot * 0.45) { sp = i + 1; break; } }
    const l = items.slice(0, sp), r = items.slice(sp), ratio = (l.reduce((s, it) => s + it._w, 0) || 1) / tot;
    if (w >= h) { layoutRects(l, x, y, w * ratio, h, out); layoutRects(r, x + w * ratio, y, w * (1 - ratio), h, out); }
    else { layoutRects(l, x, y, w, h * ratio, out); layoutRects(r, x, y + h * ratio, w, h * (1 - ratio), out); }
  }

  function drawTreemap(vis, w, h, isLight) {
    const groups = new Map(); for (const n of vis) { if (!groups.has(n.dir)) groups.set(n.dir, []); groups.get(n.dir).push(n); }
    const dItems = [...groups.entries()].map(([dir, arr]) => ({ dir, arr: arr.map(n => ({ ...n, _w: Math.max(8, n.symbols * 2 + Math.sqrt(n.size || 200)) })).sort((a, b) => b._w - a._w), _w: arr.reduce((s, n) => s + Math.max(8, n.symbols * 2 + Math.sqrt(n.size || 200)), 0) })).sort((a, b) => b._w - a._w);
    const dRects = []; layoutRects(dItems, 12, 50, Math.max(200, w - 24), Math.max(180, h - 98), dRects); S.treemapRects = [];
    for (const dr of dRects) {
      const gx = dr.x + 3, gy = dr.y + 3, gw = Math.max(10, dr.w - 6), gh = Math.max(10, dr.h - 6);
      ctx.fillStyle = isLight ? 'rgba(15,23,42,0.025)' : 'rgba(255,255,255,0.02)';
      ctx.strokeStyle = isLight ? 'rgba(15,23,42,0.10)' : 'rgba(255,255,255,0.08)';
      ctx.lineWidth = 1; ctx.beginPath(); ctx.roundRect(gx, gy, gw, gh, 6); ctx.fill(); ctx.stroke();
      ctx.fillStyle = isLight ? '#5a6270' : '#8b92a1'; ctx.font = '600 11px ui-monospace, monospace'; ctx.fillText(dr.item.dir + '/', gx + 8, gy + 16);
      const fRects = []; layoutRects(dr.item.arr, gx + 4, gy + 22, Math.max(4, gw - 8), Math.max(4, gh - 26), fRects);
      for (const fr of fRects) {
        const n = S.nodeMap.get(fr.item.id); if (!n) continue;
        const fx = fr.x + 2, fy = fr.y + 2, fw = Math.max(4, fr.w - 4), fh = Math.max(4, fr.h - 4);
        S.treemapRects.push({ node: n, x: fx, y: fy, w: fw, h: fh });
        const col = nodeColor(n, null, isLight), isSel = n.id === S.activeFile;
        ctx.fillStyle = col + (isSel ? '44' : '22'); ctx.strokeStyle = isSel ? col : col + '66';
        ctx.lineWidth = isSel ? 1.8 : 1; ctx.beginPath(); ctx.roundRect(fx, fy, fw, fh, 4); ctx.fill(); ctx.stroke();
        if (fw > 54 && fh > 24) {
          ctx.save(); ctx.beginPath(); ctx.rect(fx + 4, fy + 2, fw - 8, fh - 4); ctx.clip();
          ctx.fillStyle = isLight ? '#1a1d24' : '#dcdfe6'; ctx.font = '500 11px ui-monospace, monospace'; ctx.fillText(n.label, fx + 6, fy + 15);
          if (fh > 36) { ctx.fillStyle = isLight ? '#5a6270' : '#8b92a1'; ctx.font = '400 10px ui-sans-serif, system-ui'; ctx.fillText(S.overlay === 'hotspots' ? `risk ${n.hotspot_score}` : `${n.symbols} syms`, fx + 6, fy + 28); }
          ctx.restore();
        }
      }
    }
  }

  function fitView() {
    if (S.layout === 'treemap') { drawGraph(); return; }
    const vis = visibleNodes(); if (!vis.length) return;
    const rect = canvas.parentElement.getBoundingClientRect();
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    for (const n of vis) { minX = Math.min(minX, n.x - 45); maxX = Math.max(maxX, n.x + 45); minY = Math.min(minY, n.y - 35); maxY = Math.max(maxY, n.y + 35); }
    const z = Math.max(0.28, Math.min(1.5, Math.min((rect.width - 56) / Math.max(120, maxX - minX), (rect.height - 72) / Math.max(120, maxY - minY)) * 0.96));
    S.cam.zoom = z; S.cam.x = rect.width / 2 - ((minX + maxX) / 2) * z; S.cam.y = rect.height / 2 - ((minY + maxY) / 2) * z;
    $('zoomLabel').textContent = Math.round(z * 100) + '%'; drawGraph();
  }
  function screenToWorld(sx, sy) { return { x: (sx - S.cam.x) / S.cam.zoom, y: (sy - S.cam.y) / S.cam.zoom }; }

  function drawGraph() {
    const rect = canvas.parentElement.getBoundingClientRect(), w = rect.width, h = rect.height;
    const isLight = document.documentElement.getAttribute('data-theme') === 'light';
    ctx.clearRect(0, 0, w, h);
    const vis = visibleNodes();
    if (S.layout === 'treemap') { drawTreemap(vis, w, h, isLight); return; }
    const visSet = new Set(vis.map(n => n.id)), focusInfo = getFocusNeighborhood();
    ctx.save(); ctx.translate(S.cam.x, S.cam.y); ctx.scale(S.cam.zoom, S.cam.zoom);

    if (S.layout === 'layered') {
      const byL = new Map(); for (const n of vis) { const l = n.layer || 0; if (!byL.has(l)) byL.set(l, []); byL.get(l).push(n); }
      const names = ['L0 Entrypoints', 'L1 Orchestration', 'L2 Services', 'L3 Domain', 'L4 Core'];
      for (const [l, arr] of byL.entries()) {
        const minX = Math.min(...arr.map(n => n.x)) - 80, maxX = Math.max(...arr.map(n => n.x)) + 80;
        const minY = Math.min(...arr.map(n => n.y)) - 50, maxY = Math.max(...arr.map(n => n.y)) + 50;
        ctx.strokeStyle = isLight ? 'rgba(15,23,42,0.08)' : 'rgba(255,255,255,0.06)'; ctx.lineWidth = 1 / S.cam.zoom;
        ctx.beginPath(); ctx.roundRect(minX, minY, maxX - minX, maxY - minY, 8); ctx.stroke();
        ctx.fillStyle = isLight ? '#8c93a3' : '#5b6270'; ctx.font = '600 11px ui-sans-serif, system-ui'; ctx.textAlign = 'center';
        ctx.fillText(names[l] || ('L' + l), (minX + maxX) / 2, minY + 18); ctx.textAlign = 'left';
      }
    } else if (S.layout === 'radial') {
      for (const rad of [175, 315, 455]) {
        ctx.strokeStyle = isLight ? 'rgba(15,23,42,0.09)' : 'rgba(255,255,255,0.07)'; ctx.setLineDash([4, 5]); ctx.lineWidth = 1 / S.cam.zoom;
        ctx.beginPath(); ctx.arc(0, 0, rad, 0, Math.PI * 2); ctx.stroke(); ctx.setLineDash([]);
      }
    }

    // Ultra-fine spiderweb threads at rest; crisp Ice-Sapphire ONLY on hover/focus
    for (const e of S.edges) {
      if (!visSet.has(e.source) || !visSet.has(e.target)) continue;
      const a = S.nodeMap.get(e.source), b = S.nodeMap.get(e.target); if (!a || !b) continue;
      const key = e.source + '->' + e.target;
      const isTrace = S.traceIsolation && S.traceIsolation.edges.has(key);
      const isFocus = focusInfo && (e.source === focusInfo.focus || e.target === focusInfo.focus);
      let stroke = isLight ? 'rgba(15,23,42,0.10)' : 'rgba(255,255,255,0.085)', lw = e.kind === 'index' ? 0.55 : 0.72;
      if (S.traceIsolation) { stroke = isTrace ? '#38bdf8' : 'rgba(148,163,184,0.025)'; lw = isTrace ? 1.8 : 0.5; }
      else if (S.overlay === 'cycles') { stroke = e.in_cycle ? '#f87171' : 'rgba(148,163,184,0.035)'; lw = e.in_cycle ? 1.8 : 0.5; }
      else if (focusInfo) { stroke = isFocus ? (isLight ? '#0284c7' : '#38bdf8') : (isLight ? 'rgba(15,23,42,0.035)' : 'rgba(255,255,255,0.025)'); lw = isFocus ? 1.35 : 0.5; }

      ctx.strokeStyle = stroke; ctx.lineWidth = lw / Math.sqrt(S.cam.zoom);
      ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
      if (S.showArrows && (isFocus || isTrace || (S.overlay === 'cycles' && e.in_cycle))) {
        const ang = Math.atan2(b.y - a.y, b.x - a.x), ax = b.x - Math.cos(ang) * (b.r + 4), ay = b.y - Math.sin(ang) * (b.r + 4);
        ctx.fillStyle = stroke; ctx.beginPath(); ctx.moveTo(ax, ay);
        ctx.lineTo(ax - Math.cos(ang - 0.4) * 6, ay - Math.sin(ang - 0.4) * 6);
        ctx.lineTo(ax - Math.cos(ang + 0.4) * 6, ay - Math.sin(ang + 0.4) * 6);
        ctx.closePath(); ctx.fill();
      }
    }

    if (S.overlay === 'coupling') {
      for (const c of S.couplings) {
        if (!visSet.has(c.file_a) || !visSet.has(c.file_b)) continue;
        const a = S.nodeMap.get(c.file_a), b = S.nodeMap.get(c.file_b); if (!a || !b) continue;
        ctx.save(); ctx.strokeStyle = '#38bdf8'; ctx.setLineDash([5, 4]); ctx.lineWidth = 1.5 / Math.sqrt(S.cam.zoom);
        ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke(); ctx.restore();
      }
    }

    // Calm Silver-Slate Degree-Scaled Nodes + Spatial Label Collision Culling
    const labelQueue = [];
    for (const n of vis) {
      const inFocus = !focusInfo || focusInfo.set.has(n.id);
      const isMain = focusInfo && n.id === focusInfo.focus;
      const alpha = S.traceIsolation ? (S.traceIsolation.nodes.has(n.id) ? 1 : 0.14) : (inFocus ? 1 : 0.18);
      const col = nodeColor(n, focusInfo, isLight);
      ctx.save(); ctx.globalAlpha = alpha;
      ctx.beginPath(); ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2);
      ctx.fillStyle = col; ctx.fill();
      if (isMain) { ctx.strokeStyle = isLight ? '#0f172a' : '#e2e8f0'; ctx.lineWidth = 1.5 / Math.sqrt(S.cam.zoom); ctx.stroke(); }
      ctx.restore();
      if (S.cam.zoom >= S.textFade || n.is_index || isMain || (focusInfo && inFocus)) {
        const prio = (isMain ? 1e6 : 0) + (n.is_index ? 5e5 : 0) + ((focusInfo && inFocus) ? 1e4 : 0) + (n.in_degree + n.out_degree) * 10;
        labelQueue.push({ n, isMain, inFocus, alpha, prio });
      }
    }
    labelQueue.sort((a, b) => b.prio - a.prio);
    const placedBoxes = [];
    for (const item of labelQueue) {
      const { n, isMain, inFocus, alpha } = item;
      const fs = n.is_index ? 11.5 : 10.2;
      const mustDraw = isMain || n.is_index || (focusInfo && inFocus);
      const lx = n.x * S.cam.zoom + S.cam.x;
      const ly = (n.y + n.r + 12.5) * S.cam.zoom + S.cam.y;
      const hw = Math.max(24, n.label.length * fs * 0.30 * S.cam.zoom);
      const hh = (fs * 0.65) * S.cam.zoom;
      if (!mustDraw) {
        let hit = false;
        for (let i = 0; i < placedBoxes.length; i++) {
          const b = placedBoxes[i];
          if (Math.abs(lx - b.x) < (hw + b.hw) && Math.abs(ly - b.y) < (hh + b.hh)) { hit = true; break; }
        }
        if (hit) continue;
      }
      placedBoxes.push({ x: lx, y: ly, hw, hh });
      ctx.save(); ctx.globalAlpha = alpha;
      ctx.font = `${(isMain || n.is_index) ? 600 : 400} ${fs}px -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", sans-serif`;
      ctx.textAlign = 'center';
      ctx.fillStyle = isMain ? (isLight ? '#0f172a' : '#ffffff') : (isLight ? '#475569' : 'rgba(218,222,230,0.82)');
      ctx.fillText(n.label, n.x, n.y + n.r + 12.5);
      ctx.restore();
    }
    ctx.restore();
  }

  function animateGraph() {
    let needDraw = false;
    if (S.simTicks > 0 && S.layout !== 'treemap') {
      const vis = visibleNodes();
      if (S.layout === 'constellation') runForceSteps(vis, 1);
      else for (const n of vis) if (!n.pinned && Number.isFinite(n.tx)) { n.x += (n.tx - n.x) * 0.24; n.y += (n.ty - n.y) * 0.24; }
      S.simTicks--; needDraw = true;
    }
    if (S.camTarget) {
      S.cam.x += (S.camTarget.x - S.cam.x) * 0.2;
      S.cam.y += (S.camTarget.y - S.cam.y) * 0.2;
      S.cam.zoom += (S.camTarget.zoom - S.cam.zoom) * 0.2;
      $('zoomLabel').textContent = Math.round(S.cam.zoom * 100) + '%';
      if (Math.hypot(S.camTarget.x - S.cam.x, S.camTarget.y - S.cam.y) < 0.8 && Math.abs(S.camTarget.zoom - S.cam.zoom) < 0.005) S.camTarget = null;
      needDraw = true;
    }
    if (needDraw) drawGraph();
    requestAnimationFrame(animateGraph);
  }
  requestAnimationFrame(animateGraph);

  function hitNode(sx, sy) {
    if (S.layout === 'treemap') { for (let i = S.treemapRects.length - 1; i >= 0; i--) { const r = S.treemapRects[i]; if (sx >= r.x && sx <= r.x + r.w && sy >= r.y && sy <= r.y + r.h) return r.node; } return null; }
    const w = screenToWorld(sx, sy), vis = visibleNodes();
    for (let i = vis.length - 1; i >= 0; i--) if (Math.hypot(w.x - vis[i].x, w.y - vis[i].y) <= vis[i].r + 7) return vis[i];
    return null;
  }

  canvas.addEventListener('mousedown', e => {
    if (e.button !== 0) return;
    S.camTarget = null;
    const r = canvas.getBoundingClientRect(), sx = e.clientX - r.left, sy = e.clientY - r.top, hit = hitNode(sx, sy);
    if (S.layout === 'treemap') { if (hit && !hit.is_index) openFileTab(hit.id, { focusOnly: !e.shiftKey, inSplit: e.ctrlKey || e.metaKey }); return; }
    if (hit) { S.draggingNode = hit; S._dragMoved = false; }
    else { S.graphFocusedId = null; S.panning = true; S.panStart = { x: sx, y: sy, cx: S.cam.x, cy: S.cam.y }; drawGraph(); }
  });
  canvas.addEventListener('contextmenu', e => {
    e.preventDefault();
    const r = canvas.getBoundingClientRect(), hit = hitNode(e.clientX - r.left, e.clientY - r.top);
    if (!hit) return;
    openCtxMenu(e.clientX, e.clientY, [
      { label: `Open ${hit.label}`, hint: 'Tab', run: () => openFileTab(hit.id) },
      { label: 'Open Split Right', hint: 'Ctrl+Click', run: () => openFileTab(hit.id, { inSplit: true }) },
      { label: 'Focus 1-Hop Ego Neighborhood', run: () => { S.activeFile = hit.id; setEgoDepth(1); flyToNode(hit.id); } },
      { label: 'Add to Spatial Canvas', run: () => addFileToCanvas(hit.id, null, null, true) },
      { label: 'Trace Downstream Flow', run: () => { $('traceSrc').value = hit.id; $('traceDst').value = ''; openViewTab('trace'); runTrace(); } },
      '-',
      { label: hit.pinned ? 'Unpin Node Position' : 'Pin Node Position', run: () => { hit.pinned = !hit.pinned; drawGraph(); toast(hit.pinned ? 'Pinned node' : 'Unpinned node'); } }
    ]);
  });
  canvas.addEventListener('dblclick', e => { const r = canvas.getBoundingClientRect(), hit = hitNode(e.clientX - r.left, e.clientY - r.top); if (hit) { if (hit.is_index) openViewTab('wiki'); else openFileTab(hit.id); } });
  window.addEventListener('mousemove', e => {
    const r = canvas.getBoundingClientRect(), sx = e.clientX - r.left, sy = e.clientY - r.top;
    if (S.draggingNode) { const w = screenToWorld(sx, sy); S.draggingNode.x = S.draggingNode.tx = w.x; S.draggingNode.y = S.draggingNode.ty = w.y; S.draggingNode.pinned = true; S._dragMoved = true; drawGraph(); return; }
    if (S.panning) { S.cam.x = S.panStart.cx + (sx - S.panStart.x); S.cam.y = S.panStart.cy + (sy - S.panStart.y); drawGraph(); return; }
    if (e.target === canvas) { const hit = hitNode(sx, sy), prev = S.hoveredId; S.hoveredId = hit ? hit.id : null; canvas.style.cursor = hit ? 'pointer' : (S.layout === 'treemap' ? 'default' : 'grab'); if (prev !== S.hoveredId) drawGraph(); }
  });
  window.addEventListener('mouseup', () => { if (S.draggingNode && !S._dragMoved) { if (S.draggingNode.is_index) openViewTab('wiki'); else { openFileTab(S.draggingNode.id, { focusOnly: true }); flyToNode(S.draggingNode.id); } } S.draggingNode = null; S.panning = false; });
  canvas.addEventListener('wheel', e => {
    if (S.layout === 'treemap') return; e.preventDefault(); S.camTarget = null;
    const r = canvas.getBoundingClientRect(), sx = e.clientX - r.left, sy = e.clientY - r.top, b = screenToWorld(sx, sy);
    S.cam.zoom = Math.max(0.22, Math.min(2.6, S.cam.zoom * (e.deltaY < 0 ? 1.12 : 0.89)));
    S.cam.x = sx - b.x * S.cam.zoom; S.cam.y = sy - b.y * S.cam.zoom; $('zoomLabel').textContent = Math.round(S.cam.zoom * 100) + '%'; drawGraph();
  }, { passive: false });

  function setEgoDepth(d) {
    S.egoDepth = Number(d) || 0;
    document.querySelectorAll('[data-ego]').forEach(b => b.classList.toggle('is-active', Number(b.dataset.ego) === S.egoDepth));
    computeTargetPositions(); setTimeout(fitView, 80);
  }
  document.querySelectorAll('[data-ego]').forEach(b => b.addEventListener('click', () => setEgoDepth(b.dataset.ego)));

  document.querySelectorAll('[data-layout]').forEach(b => b.addEventListener('click', () => setLayout(b.dataset.layout)));
  $('btnGraphGear').addEventListener('click', () => $('graphSettings').classList.toggle('open'));
  $('btnCloseGear').addEventListener('click', () => $('graphSettings').classList.remove('open'));
  $('selOverlay').addEventListener('change', e => { S.overlay = e.target.value; drawGraph(); });
  $('toggleIndex').addEventListener('change', e => { S.showIndexHub = e.target.checked; computeTargetPositions(); fitView(); });
  $('toggleTests').addEventListener('change', e => { S.showTests = e.target.checked; renderLeftDock(); computeTargetPositions(); fitView(); });
  $('toggleArrows').addEventListener('change', e => { S.showArrows = e.target.checked; drawGraph(); });
  $('slFade').addEventListener('input', e => { S.textFade = Number(e.target.value); $('valFade').textContent = e.target.value; drawGraph(); });
  $('slRepel').addEventListener('input', e => { S.repelForce = Number(e.target.value); $('valRepel').textContent = e.target.value; S.simTicks = 45; });
  $('slLink').addEventListener('input', e => { S.linkDist = Number(e.target.value); $('valLink').textContent = e.target.value; S.simTicks = 45; });
  $('btnTimeLapse').addEventListener('click', () => {
    let cur = Math.max(...S.nodes.map(n => n.layer || 0), 1); S.timeLapseLayer = cur; drawGraph();
    const iv = setInterval(() => { cur--; if (cur < 0) { S.timeLapseLayer = null; clearInterval(iv); drawGraph(); return; } S.timeLapseLayer = cur; drawGraph(); }, 340);
  });
  $('btnZoomIn').addEventListener('click', () => { S.cam.zoom = Math.min(2.6, S.cam.zoom * 1.18); $('zoomLabel').textContent = Math.round(S.cam.zoom*100)+'%'; drawGraph(); });
  $('btnZoomOut').addEventListener('click', () => { S.cam.zoom = Math.max(0.22, S.cam.zoom * 0.84); $('zoomLabel').textContent = Math.round(S.cam.zoom*100)+'%'; drawGraph(); });
  $('btnFit').addEventListener('click', fitView);
  $('btnClearTrace').addEventListener('click', () => { S.traceIsolation = null; $('traceStrip').classList.remove('show'); drawGraph(); });
  $('btnExportPng').addEventListener('click', () => { const a = document.createElement('a'); a.download = `${S.overview.workspace_name}-${S.layout}.png`; a.href = canvas.toDataURL('image/png'); a.click(); });
  $('btnCopyMermaid').addEventListener('click', async () => { const h = S.health || await api('/api/health'); S.health = h; await navigator.clipboard.writeText(h.architecture.mermaid); toast('Mermaid copied'); });

  // -----------------------------------------------------------------------
  // SPATIAL ARCHITECTURE CANVAS v3 (Magnetic Ports, Marquee Multi-Select,
  // Group Carry, Undo/Redo, Drag-from-Sidebar, Expand Neighbors, Minimap)
  // -----------------------------------------------------------------------
  const CANVAS_COLORS = ['', '5', '4', '3', '1'];
  const GRID = 22;
  const snapVal = v => S.canvasSnap ? Math.round(v / GRID) * GRID : Math.round(v);
  let liveWire = null;

  function snapshotCanvas() {
    S.canvasUndo.push(JSON.stringify(S.canvasData));
    if (S.canvasUndo.length > 50) S.canvasUndo.shift();
    S.canvasRedo = [];
  }
  function canvasUndo() {
    if (!S.canvasUndo.length) { toast('Nothing to undo'); return; }
    S.canvasRedo.push(JSON.stringify(S.canvasData));
    S.canvasData = JSON.parse(S.canvasUndo.pop());
    S.canvasSelected.clear(); S.canvasSelEdge = null;
    renderCanvas(); scheduleCanvasAutoSave(); toast('Undid canvas action');
  }
  function canvasRedo() {
    if (!S.canvasRedo.length) { toast('Nothing to redo'); return; }
    S.canvasUndo.push(JSON.stringify(S.canvasData));
    S.canvasData = JSON.parse(S.canvasRedo.pop());
    S.canvasSelected.clear(); S.canvasSelEdge = null;
    renderCanvas(); scheduleCanvasAutoSave(); toast('Redid canvas action');
  }

  function scheduleCanvasAutoSave() {
    $('cSaveState').textContent = 'Saving...';
    clearTimeout(S.canvasSaveTimer);
    S.canvasSaveTimer = setTimeout(async () => {
      try {
        await api('/api/canvas', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(S.canvasData) });
        $('cSaveState').textContent = 'Saved';
      } catch (_) { $('cSaveState').textContent = 'Unsaved'; }
    }, 650);
  }

  function canvasClientToWorld(cx, cy) {
    const r = $('canvasStage').getBoundingClientRect();
    return { x: (cx - r.left - S.canvasCam.x) / S.canvasCam.zoom, y: (cy - r.top - S.canvasCam.y) / S.canvasCam.zoom };
  }

  function portAnchor(n, side) {
    const w = n.width || 244, h = n.height || 106;
    if (side === 'top') return { x: n.x + w / 2, y: n.y, dx: 0, dy: -1 };
    if (side === 'bottom') return { x: n.x + w / 2, y: n.y + h, dx: 0, dy: 1 };
    if (side === 'left') return { x: n.x, y: n.y + h / 2, dx: -1, dy: 0 };
    return { x: n.x + w, y: n.y + h / 2, dx: 1, dy: 0 };
  }

  function bestSides(a, b, prefFrom, prefTo) {
    const acx = a.x + (a.width || 244) / 2, acy = a.y + (a.height || 106) / 2;
    const bcx = b.x + (b.width || 244) / 2, bcy = b.y + (b.height || 106) / 2;
    const dx = bcx - acx, dy = bcy - acy;
    if (prefFrom && prefTo) return [prefFrom, prefTo];
    if (Math.abs(dx) >= Math.abs(dy) * 0.72) return dx >= 0 ? ['right', 'left'] : ['left', 'right'];
    return dy >= 0 ? ['bottom', 'top'] : ['top', 'bottom'];
  }

  function bezierEdgeD(p1, p2) {
    const dist = Math.hypot(p2.x - p1.x, p2.y - p1.y);
    const pull = Math.max(36, Math.min(160, dist * 0.42));
    const c1x = p1.x + p1.dx * pull, c1y = p1.y + p1.dy * pull;
    const c2x = p2.x + p2.dx * pull, c2y = p2.y + p2.dy * pull;
    const mx = 0.125 * p1.x + 0.375 * c1x + 0.375 * c2x + 0.125 * p2.x;
    const my = 0.125 * p1.y + 0.375 * c1y + 0.375 * c2y + 0.125 * p2.y;
    return { d: `M ${p1.x} ${p1.y} C ${c1x} ${c1y}, ${c2x} ${c2y}, ${p2.x} ${p2.y}`, mx, my };
  }

  function drawCanvasMinimap() {
    const mc = $('minimapCanvas'); if (!mc) return;
    const mctx = mc.getContext('2d'), mw = mc.width, mh = mc.height;
    mctx.clearRect(0, 0, mw, mh);
    const nodes = S.canvasData.nodes || []; if (!nodes.length) return;
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    for (const n of nodes) {
      minX = Math.min(minX, n.x - 40); maxX = Math.max(maxX, n.x + (n.width || 244) + 40);
      minY = Math.min(minY, n.y - 40); maxY = Math.max(maxY, n.y + (n.height || 106) + 40);
    }
    const spanX = Math.max(200, maxX - minX), spanY = Math.max(160, maxY - minY);
    const s = Math.min((mw - 16) / spanX, (mh - 16) / spanY);
    const ox = (mw - spanX * s) / 2 - minX * s, oy = (mh - spanY * s) / 2 - minY * s;
    S._mm = { s, ox, oy };
    for (const n of nodes) {
      const rx = n.x * s + ox, ry = n.y * s + oy, rw = (n.width || 244) * s, rh = (n.height || 106) * s;
      if (n.type === 'group') { mctx.strokeStyle = 'rgba(139,146,161,0.35)'; mctx.lineWidth = 1.5; mctx.strokeRect(rx, ry, rw, rh); }
      else { mctx.fillStyle = S.canvasSelected.has(n.id) ? '#38bdf8' : 'rgba(139,146,161,0.52)'; mctx.fillRect(rx, ry, Math.max(4, rw), Math.max(3, rh)); }
    }
    const sr = $('canvasStage').getBoundingClientRect();
    if (sr.width > 0 && sr.height > 0) {
      const vx = (-S.canvasCam.x / S.canvasCam.zoom) * s + ox;
      const vy = (-S.canvasCam.y / S.canvasCam.zoom) * s + oy;
      const vw = (sr.width / S.canvasCam.zoom) * s;
      const vh = (sr.height / S.canvasCam.zoom) * s;
      mctx.strokeStyle = '#38bdf8'; mctx.fillStyle = 'rgba(56,189,248,0.12)'; mctx.lineWidth = 2;
      mctx.fillRect(vx, vy, vw, vh); mctx.strokeRect(vx, vy, vw, vh);
    }
  }

  function applyCanvasTransform() {
    $('canvasViewport').style.transform = `translate(${S.canvasCam.x}px, ${S.canvasCam.y}px) scale(${S.canvasCam.zoom})`;
    $('cZoomLabel').textContent = Math.round(S.canvasCam.zoom * 100) + '%';
    drawCanvasMinimap();
  }

  function updateCanvasSelBar() {
    const bar = $('canvasSelBar'), cnt = S.canvasSelected.size;
    bar.classList.toggle('show', cnt > 0);
    if (cnt > 0) {
      $('cSelCount').textContent = `${cnt} selected`;
      const hasFile = [...S.canvasSelected].some(id => { const n = (S.canvasData.nodes || []).find(x => x.id === id); return n && n.type === 'file'; });
      $('btnSelExpand').style.display = hasFile ? '' : 'none';
    }
  }

  function renderCanvasEdges() {
    const svg = $('canvasEdges'), byId = new Map((S.canvasData.nodes || []).map(n => [n.id, n]));
    const isLight = document.documentElement.getAttribute('data-theme') === 'light';
    const stroke = isLight ? 'rgba(2, 132, 199, 0.50)' : 'rgba(56, 189, 248, 0.44)';
    const parts = [];
    for (const e of (S.canvasData.edges || [])) {
      const a = byId.get(e.fromNode), b = byId.get(e.toNode); if (!a || !b) continue;
      const [fs, ts] = bestSides(a, b, e.manualSide ? e.fromSide : null, e.manualSide ? e.toSide : null);
      const { d, mx, my } = bezierEdgeD(portAnchor(a, fs), portAnchor(b, ts));
      const isSel = S.canvasSelEdge === e.id;
      parts.push(`<path class="canvas-edge-hit ${isSel ? 'is-sel' : ''}" data-eid="${esc(e.id)}" title="Click to select · Double-click to label · Del to remove" d="${d}" fill="none" stroke="${stroke}" stroke-width="${isSel ? 2.4 : 1.5}" marker-end="url(#cArrow)"/>`);
      if (e.label) {
        const tw = Math.max(42, e.label.length * 6.4 + 14);
        parts.push(`<g data-elbl="${esc(e.id)}" style="cursor:pointer"><rect x="${mx - tw / 2}" y="${my - 10}" width="${tw}" height="20" rx="4" fill="${isLight ? '#f5f6f8' : '#101216'}" stroke="${isLight ? 'rgba(15,23,42,0.16)' : 'rgba(255,255,255,0.14)'}"/><text class="canvas-edge-lbl" x="${mx}" y="${my + 3.5}" text-anchor="middle">${esc(e.label)}</text></g>`);
      }
    }
    if (liveWire) {
      const { d } = bezierEdgeD(liveWire.p1, { x: liveWire.x, y: liveWire.y, dx: -liveWire.p1.dx, dy: -liveWire.p1.dy });
      parts.push(`<path d="${d}" fill="none" stroke="#38bdf8" stroke-width="2" stroke-dasharray="6 4" marker-end="url(#cArrow)"/>`);
    }
    svg.innerHTML = `<defs><marker id="cArrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="${stroke}"/></marker></defs>${parts.join('')}`;
    svg.querySelectorAll('[data-eid]').forEach(p => {
      p.addEventListener('click', ev => { ev.stopPropagation(); S.canvasSelected.clear(); S.canvasSelEdge = p.dataset.eid; updateCanvasSelBar(); renderCanvasEdges(); toast('Edge selected — double-click to label, Del to remove'); });
      p.addEventListener('dblclick', ev => {
        ev.stopPropagation();
        const edge = (S.canvasData.edges || []).find(x => x.id === p.dataset.eid); if (!edge) return;
        const lbl = window.prompt('Edge label (leave empty to clear):', edge.label || '');
        if (lbl !== null) { snapshotCanvas(); if (lbl.trim()) edge.label = lbl.trim(); else delete edge.label; renderCanvasEdges(); scheduleCanvasAutoSave(); }
      });
    });
    svg.querySelectorAll('[data-elbl]').forEach(g => g.addEventListener('dblclick', ev => {
      ev.stopPropagation();
      const edge = (S.canvasData.edges || []).find(x => x.id === g.dataset.elbl); if (!edge) return;
      const lbl = window.prompt('Edge label:', edge.label || '');
      if (lbl !== null) { snapshotCanvas(); if (lbl.trim()) edge.label = lbl.trim(); else delete edge.label; renderCanvasEdges(); scheduleCanvasAutoSave(); }
    }));
  }

  function wireAutoEdgesForNode(newNode) {
    if (!newNode || newNode.type !== 'file') return;
    const byFile = new Map((S.canvasData.nodes || []).filter(n => n.type === 'file').map(n => [n.file, n.id]));
    for (const e of S.edges) {
      if (e.source === newNode.file && byFile.has(e.target)) {
        const toId = byFile.get(e.target);
        if (toId !== newNode.id && !(S.canvasData.edges || []).some(x => x.fromNode === newNode.id && x.toNode === toId)) {
          S.canvasData.edges.push({ id: 'e_' + Date.now() + '_' + Math.random().toString(36).slice(2, 6), fromNode: newNode.id, toNode: toId, fromSide: 'right', toSide: 'left' });
        }
      } else if (e.target === newNode.file && byFile.has(e.source)) {
        const fromId = byFile.get(e.source);
        if (fromId !== newNode.id && !(S.canvasData.edges || []).some(x => x.fromNode === fromId && x.toNode === newNode.id)) {
          S.canvasData.edges.push({ id: 'e_' + Date.now() + '_' + Math.random().toString(36).slice(2, 6), fromNode: fromId, toNode: newNode.id, fromSide: 'right', toSide: 'left' });
        }
      }
    }
  }

  async function addFileToCanvas(relpath, wx = null, wy = null, switchTab = false) {
    if (!S.canvasLoaded) { S.canvasData = await api('/api/canvas'); S.canvasLoaded = true; }
    const existing = (S.canvasData.nodes || []).find(n => n.file === relpath);
    if (existing) {
      if (switchTab) openViewTab('canvas');
      S.canvasSelected = new Set([existing.id]); renderCanvas(); toast('Focused existing card on canvas'); return existing;
    }
    snapshotCanvas();
    const rect = $('canvasStage').getBoundingClientRect();
    const x = snapVal(wx !== null ? wx : ((rect.width ? rect.width / 2 : 420) - S.canvasCam.x) / S.canvasCam.zoom - 122);
    const y = snapVal(wy !== null ? wy : ((rect.height ? rect.height / 2 : 280) - S.canvasCam.y) / S.canvasCam.zoom - 53);
    const nd = S.nodeMap.get(relpath) || {};
    const card = { id: 'file_' + Date.now() + '_' + Math.random().toString(36).slice(2, 5), type: 'file', file: relpath, x, y, width: 244, height: 106, label: relpath.split('/').pop(), subtitle: nd.doc ? nd.doc.split('\n')[0].slice(0, 84) : (nd.language || 'code') };
    S.canvasData.nodes.push(card);
    wireAutoEdgesForNode(card);
    S.canvasSelected = new Set([card.id]);
    if (switchTab) openViewTab('canvas');
    renderCanvas(); scheduleCanvasAutoSave(); toast(`Added ${card.label} to Canvas`);
    return card;
  }

  function expandCanvasNeighbors(cardId) {
    const srcNode = (S.canvasData.nodes || []).find(n => n.id === cardId && n.type === 'file');
    if (!srcNode) return;
    const neighbors = [];
    for (const e of S.edges) {
      if (e.source === srcNode.file && S.nodeMap.has(e.target) && !neighbors.includes(e.target)) neighbors.push(e.target);
      if (e.target === srcNode.file && S.nodeMap.has(e.source) && !neighbors.includes(e.source)) neighbors.push(e.source);
    }
    const missing = neighbors.filter(p => !(S.canvasData.nodes || []).some(n => n.file === p)).slice(0, 6);
    if (!missing.length) { toast('All connected neighbors are already on the canvas'); return; }
    snapshotCanvas();
    missing.forEach((rel, idx) => {
      const nd = S.nodeMap.get(rel) || {};
      const isOut = S.edges.some(e => e.source === srcNode.file && e.target === rel);
      const nx = snapVal(srcNode.x + (isOut ? 320 : -320));
      const ny = snapVal(srcNode.y + (idx - (missing.length - 1) / 2) * 124);
      const card = { id: 'file_' + Date.now() + '_' + idx, type: 'file', file: rel, x: nx, y: ny, width: 244, height: 106, label: rel.split('/').pop(), subtitle: nd.doc ? nd.doc.split('\n')[0].slice(0, 84) : (nd.language || 'code') };
      S.canvasData.nodes.push(card);
      wireAutoEdgesForNode(card);
    });
    renderCanvas(); scheduleCanvasAutoSave(); toast(`Expanded ${missing.length} connected neighbor(s)`);
  }

  function wrapSelectedInGroup() {
    const picked = (S.canvasData.nodes || []).filter(n => S.canvasSelected.has(n.id) && n.type !== 'group');
    if (!picked.length) return;
    snapshotCanvas();
    const minX = Math.min(...picked.map(n => n.x)) - 22, minY = Math.min(...picked.map(n => n.y)) - 44;
    const maxX = Math.max(...picked.map(n => n.x + (n.width || 244))) + 22;
    const maxY = Math.max(...picked.map(n => n.y + (n.height || 106))) + 22;
    const grp = { id: 'group_' + Date.now(), type: 'group', label: 'Module Group', x: snapVal(minX), y: snapVal(minY), width: snapVal(maxX - minX), height: snapVal(maxY - minY) };
    S.canvasData.nodes.unshift(grp);
    S.canvasSelected = new Set([grp.id]);
    renderCanvas(); scheduleCanvasAutoSave(); toast('Wrapped selection in group');
  }

  function deleteCanvasSelection() {
    if (S.canvasSelEdge) {
      snapshotCanvas();
      S.canvasData.edges = (S.canvasData.edges || []).filter(e => e.id !== S.canvasSelEdge);
      S.canvasSelEdge = null; renderCanvasEdges(); scheduleCanvasAutoSave(); toast('Removed edge'); return;
    }
    if (!S.canvasSelected.size) return;
    snapshotCanvas();
    const del = S.canvasSelected;
    S.canvasData.nodes = (S.canvasData.nodes || []).filter(n => !del.has(n.id));
    S.canvasData.edges = (S.canvasData.edges || []).filter(e => !del.has(e.fromNode) && !del.has(e.toNode));
    S.canvasSelected.clear(); renderCanvas(); scheduleCanvasAutoSave(); toast('Removed selected item(s)');
  }

  function renderCanvas() {
    const host = $('canvasCards');
    host.innerHTML = (S.canvasData.nodes || []).map(n => {
      const isNote = n.type === 'text', isGroup = n.type === 'group', isFile = n.type === 'file';
      const sel = S.canvasSelected.has(n.id) ? 'is-selected' : '';
      const colAttr = n.color ? ` data-color="${esc(n.color)}"` : '';
      const meta = isFile ? S.nodeMap.get(n.file) : null;
      const langDot = meta ? (LANG_DOT[meta.language] || '#38bdf8') : '#38bdf8';
      const ports = isGroup ? '' : `<div class="cc-port p-top" data-port="top" data-pnode="${esc(n.id)}" title="Drag to connect"></div><div class="cc-port p-right" data-port="right" data-pnode="${esc(n.id)}" title="Drag to connect"></div><div class="cc-port p-bottom" data-port="bottom" data-pnode="${esc(n.id)}" title="Drag to connect"></div><div class="cc-port p-left" data-port="left" data-pnode="${esc(n.id)}" title="Drag to connect"></div>`;
      return `<div class="canvas-card ${isNote ? 'is-note' : ''} ${isGroup ? 'is-group' : ''} ${sel}"${colAttr} data-cid="${esc(n.id)}" style="left:${n.x}px;top:${n.y}px;width:${n.width || 244}px;height:${n.height || 106}px">
        ${ports}
        <div class="cc-hdr" data-cdrag="${esc(n.id)}">
          ${isGroup
            ? `<input class="cc-title-in" data-cglabel="${esc(n.id)}" value="${esc(n.label || 'Group')}" />`
            : `<span class="cc-hdr-name"><span style="display:inline-block;width:6px;height:6px;border-radius:50%;background:${langDot};margin-right:6px;vertical-align:middle"></span>${esc(isNote ? 'Note' : (n.label || (n.file || '').split('/').pop()))}</span>`}
          <span style="display:inline-flex;align-items:center;gap:2px;flex-shrink:0">
            ${isFile ? `<button class="cc-del" data-cexp="${esc(n.id)}" title="Expand connected neighbors">+</button>` : ''}
            <button class="cc-del" data-ccol="${esc(n.id)}" title="Cycle accent color">◐</button>
            <button class="cc-del" data-cdel="${esc(n.id)}" title="Remove card">✕</button>
          </span>
        </div>
        ${isGroup ? '' : `<div class="cc-body">
          ${isNote
            ? `<textarea class="cc-ta" data-ctext="${esc(n.id)}" placeholder="Write architecture note...">${esc(n.text || '')}</textarea>`
            : `<div style="overflow:hidden;text-overflow:ellipsis;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical">${esc(n.subtitle || '')}</div><div class="cc-meta-row"><span class="cc-path">${esc(n.file || '')}</span>${meta ? `<span style="flex-shrink:0">L${meta.layer} · ${meta.in_degree}←</span>` : ''}</div>`}
        </div>`}
        <div class="cc-resize" data-cresize="${esc(n.id)}" title="Drag to resize"></div>
      </div>`;
    }).join('');
    renderCanvasEdges();
    applyCanvasTransform();
    updateCanvasSelBar();

    // 4-Side Magnetic Port Drag-to-Connect
    host.querySelectorAll('[data-port]').forEach(pt => {
      pt.addEventListener('mousedown', e => {
        e.stopPropagation(); e.preventDefault();
        const fromId = pt.dataset.pnode, fromSide = pt.dataset.port;
        const fromNode = (S.canvasData.nodes || []).find(x => x.id === fromId); if (!fromNode) return;
        $('canvasStage').classList.add('connecting');
        const p1 = portAnchor(fromNode, fromSide);
        let hoverCard = null;
        liveWire = { p1, x: p1.x, y: p1.y };
        renderCanvasEdges();

        const onMove = ev => {
          const w = canvasClientToWorld(ev.clientX, ev.clientY);
          liveWire.x = w.x; liveWire.y = w.y;
          renderCanvasEdges();
          host.querySelectorAll('.canvas-card.drop-target').forEach(c => c.classList.remove('drop-target'));
          const el = document.elementFromPoint(ev.clientX, ev.clientY);
          const card = el && el.closest('.canvas-card');
          hoverCard = (card && card.dataset.cid !== fromId) ? card : null;
          if (hoverCard) hoverCard.classList.add('drop-target');
        };
        const onUp = ev => {
          window.removeEventListener('mousemove', onMove); window.removeEventListener('mouseup', onUp);
          $('canvasStage').classList.remove('connecting');
          host.querySelectorAll('.canvas-card.drop-target').forEach(c => c.classList.remove('drop-target'));
          const el = document.elementFromPoint(ev.clientX, ev.clientY);
          const portHit = el && el.closest('[data-port]');
          const cardHit = el && el.closest('.canvas-card');
          const toId = portHit ? portHit.dataset.pnode : (cardHit ? cardHit.dataset.cid : null);
          if (toId && toId !== fromId) {
            const toSide = portHit ? portHit.dataset.port : bestSides(fromNode, (S.canvasData.nodes || []).find(x => x.id === toId))[1];
            if (!(S.canvasData.edges || []).some(ed => ed.fromNode === fromId && ed.toNode === toId)) {
              snapshotCanvas();
              S.canvasData.edges.push({ id: 'e_' + Date.now(), fromNode: fromId, toNode: toId, fromSide, toSide, manualSide: Boolean(portHit) });
              scheduleCanvasAutoSave(); toast('Connected cards');
            }
          }
          liveWire = null; renderCanvasEdges();
        };
        window.addEventListener('mousemove', onMove); window.addEventListener('mouseup', onUp);
      });
    });

    // Card Dragging (Supports Multi-Select Group Drag + Group-Carries-Nested-Cards + Grid Snap!)
    host.querySelectorAll('[data-cdrag]').forEach(hdr => {
      hdr.addEventListener('mousedown', e => {
        if (e.button !== 0 || e.target.dataset.cdel || e.target.dataset.ccol || e.target.dataset.cexp || e.target.tagName === 'INPUT') return;
        e.stopPropagation();
        const nid = hdr.dataset.cdrag, node = (S.canvasData.nodes || []).find(x => x.id === nid);
        if (!node) return;
        S.canvasSelEdge = null;
        if (e.shiftKey) { if (S.canvasSelected.has(nid)) S.canvasSelected.delete(nid); else S.canvasSelected.add(nid); }
        else if (!S.canvasSelected.has(nid)) { S.canvasSelected = new Set([nid]); }
        host.querySelectorAll('.canvas-card').forEach(c => c.classList.toggle('is-selected', S.canvasSelected.has(c.dataset.cid)));
        updateCanvasSelBar();

        // Collect all cards moving together (multi-selected + any cards nested inside a dragged Group!)
        const movingSet = new Set(S.canvasSelected);
        for (const id of [...movingSet]) {
          const g = (S.canvasData.nodes || []).find(x => x.id === id && x.type === 'group');
          if (!g) continue;
          const gw = g.width || 300, gh = g.height || 200;
          for (const c of (S.canvasData.nodes || [])) {
            if (c.id !== g.id && c.x >= g.x - 10 && c.y >= g.y - 10 && c.x + (c.width || 244) <= g.x + gw + 10 && c.y + (c.height || 106) <= g.y + gh + 10) movingSet.add(c.id);
          }
        }
        const origins = [...movingSet].map(id => {
          const n = (S.canvasData.nodes || []).find(x => x.id === id);
          const el = host.querySelector(`.canvas-card[data-cid="${CSS.escape(id)}"]`);
          return n && el ? { n, el, ox: n.x, oy: n.y } : null;
        }).filter(Boolean);

        const sx = e.clientX, sy = e.clientY;
        let moved = false;
        const onMove = ev => {
          const dx = (ev.clientX - sx) / S.canvasCam.zoom, dy = (ev.clientY - sy) / S.canvasCam.zoom;
          if (!moved && Math.hypot(dx, dy) > 3) { snapshotCanvas(); moved = true; }
          if (!moved) return;
          for (const it of origins) {
            it.n.x = snapVal(it.ox + dx); it.n.y = snapVal(it.oy + dy);
            it.el.style.left = it.n.x + 'px'; it.el.style.top = it.n.y + 'px';
          }
          renderCanvasEdges(); drawCanvasMinimap();
        };
        const onUp = () => { window.removeEventListener('mousemove', onMove); window.removeEventListener('mouseup', onUp); if (moved) scheduleCanvasAutoSave(); };
        window.addEventListener('mousemove', onMove); window.addEventListener('mouseup', onUp);
      });
    });

    // Right-Click Context Menu on Cards
    host.querySelectorAll('.canvas-card').forEach(card => {
      card.addEventListener('contextmenu', e => {
        e.preventDefault(); e.stopPropagation();
        const cid = card.dataset.cid, node = (S.canvasData.nodes || []).find(x => x.id === cid); if (!node) return;
        if (!S.canvasSelected.has(cid)) { S.canvasSelected = new Set([cid]); renderCanvas(); }
        const items = [];
        if (node.type === 'file' && node.file) {
          items.push({ label: `Open ${node.label || node.file}`, hint: 'Dbl-Click', run: () => openFileTab(node.file) });
          items.push({ label: 'Open Split Right', run: () => openFileTab(node.file, { inSplit: true }) });
          items.push({ label: 'Expand Connected Neighbors', hint: '+', run: () => expandCanvasNeighbors(cid) });
          items.push('-');
        }
        items.push({ label: 'Wrap Selected in Group', run: wrapSelectedInGroup });
        items.push({ label: 'Cycle Accent Color', run: () => { snapshotCanvas(); const nxt = CANVAS_COLORS[(CANVAS_COLORS.indexOf(node.color || '') + 1) % CANVAS_COLORS.length]; if (nxt) node.color = nxt; else delete node.color; renderCanvas(); scheduleCanvasAutoSave(); } });
        items.push({ label: 'Duplicate Card', run: () => { snapshotCanvas(); const copy = { ...node, id: node.type + '_' + Date.now(), x: node.x + 28, y: node.y + 28 }; S.canvasData.nodes.push(copy); S.canvasSelected = new Set([copy.id]); renderCanvas(); scheduleCanvasAutoSave(); } });
        items.push('-');
        items.push({ label: 'Delete Selected', hint: 'Del', danger: true, run: deleteCanvasSelection });
        openCtxMenu(e.clientX, e.clientY, items);
      });
    });

    host.querySelectorAll('[data-cresize]').forEach(grip => {
      grip.addEventListener('mousedown', e => {
        e.stopPropagation(); e.preventDefault();
        const nid = grip.dataset.cresize, node = (S.canvasData.nodes || []).find(x => x.id === nid); if (!node) return;
        snapshotCanvas();
        const sx = e.clientX, sy = e.clientY, ow = node.width || 244, oh = node.height || 106;
        const cardEl = grip.closest('.canvas-card');
        const onMove = ev => {
          node.width = Math.max(160, snapVal(ow + (ev.clientX - sx) / S.canvasCam.zoom));
          node.height = Math.max(76, snapVal(oh + (ev.clientY - sy) / S.canvasCam.zoom));
          cardEl.style.width = node.width + 'px'; cardEl.style.height = node.height + 'px';
          renderCanvasEdges(); drawCanvasMinimap();
        };
        const onUp = () => { window.removeEventListener('mousemove', onMove); window.removeEventListener('mouseup', onUp); scheduleCanvasAutoSave(); };
        window.addEventListener('mousemove', onMove); window.addEventListener('mouseup', onUp);
      });
    });

    host.querySelectorAll('.canvas-card:not(.is-note):not(.is-group)').forEach(card => {
      card.addEventListener('dblclick', () => {
        const node = (S.canvasData.nodes || []).find(x => x.id === card.dataset.cid);
        if (node && node.file && S.nodeMap.has(node.file)) openFileTab(node.file);
      });
    });
    host.querySelectorAll('[data-cexp]').forEach(btn => btn.addEventListener('click', e => { e.stopPropagation(); expandCanvasNeighbors(btn.dataset.cexp); }));
    host.querySelectorAll('[data-ctext]').forEach(ta => ta.addEventListener('input', () => { const n = (S.canvasData.nodes || []).find(x => x.id === ta.dataset.ctext); if (n) { n.text = ta.value; scheduleCanvasAutoSave(); } }));
    host.querySelectorAll('[data-cglabel]').forEach(inp => inp.addEventListener('input', () => { const n = (S.canvasData.nodes || []).find(x => x.id === inp.dataset.cglabel); if (n) { n.label = inp.value; scheduleCanvasAutoSave(); } }));
    host.querySelectorAll('[data-ccol]').forEach(btn => btn.addEventListener('click', e => {
      e.stopPropagation(); snapshotCanvas();
      const node = (S.canvasData.nodes || []).find(x => x.id === btn.dataset.ccol); if (!node) return;
      const nxt = CANVAS_COLORS[(CANVAS_COLORS.indexOf(node.color || '') + 1) % CANVAS_COLORS.length];
      if (nxt) node.color = nxt; else delete node.color;
      renderCanvas(); scheduleCanvasAutoSave();
    }));
    host.querySelectorAll('[data-cdel]').forEach(btn => btn.addEventListener('click', e => {
      e.stopPropagation(); S.canvasSelected = new Set([btn.dataset.cdel]); deleteCanvasSelection();
    }));
  }

  function fitCanvas() {
    const nodes = S.canvasData.nodes || []; if (!nodes.length) return;
    const rect = $('canvasStage').getBoundingClientRect();
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    for (const n of nodes) {
      minX = Math.min(minX, n.x); maxX = Math.max(maxX, n.x + (n.width || 244));
      minY = Math.min(minY, n.y); maxY = Math.max(maxY, n.y + (n.height || 106));
    }
    const z = Math.max(0.35, Math.min(1.12, Math.min((rect.width - 96) / Math.max(200, maxX - minX), (rect.height - 120) / Math.max(160, maxY - minY))));
    S.canvasCam.zoom = z;
    S.canvasCam.x = Math.round(rect.width / 2 - ((minX + maxX) / 2) * z);
    S.canvasCam.y = Math.round(rect.height / 2 - ((minY + maxY) / 2) * z + 12);
    applyCanvasTransform();
  }

  async function loadCanvas(reset = false) {
    if (!S.canvasLoaded || reset) {
      if (reset && S.canvasLoaded) snapshotCanvas();
      S.canvasData = await api('/api/canvas' + (reset ? '?reset=1' : ''));
      S.canvasLoaded = true; S.canvasSelected.clear(); S.canvasSelEdge = null;
    }
    renderCanvas();
    setTimeout(fitCanvas, 30);
  }

  // Canvas Pan OR Shift+Drag Marquee Rubber-Band Multi-Select!
  $('canvasStage').addEventListener('mousedown', e => {
    if (e.button !== 0 || e.target.closest('.canvas-card') || e.target.closest('.graph-float-tl') || e.target.closest('.graph-float-br') || e.target.closest('.canvas-selbar') || e.target.closest('.canvas-minimap')) return;
    S.canvasSelEdge = null;
    if (e.shiftKey) {
      const r = $('canvasStage').getBoundingClientRect();
      const sx = e.clientX - r.left, sy = e.clientY - r.top;
      const mq = $('canvasMarquee');
      mq.style.display = 'block'; mq.style.left = sx + 'px'; mq.style.top = sy + 'px'; mq.style.width = '0px'; mq.style.height = '0px';
      const onMove = ev => {
        const cx = ev.clientX - r.left, cy = ev.clientY - r.top;
        const x0 = Math.min(sx, cx), y0 = Math.min(sy, cy), w = Math.abs(cx - sx), h = Math.abs(cy - sy);
        mq.style.left = x0 + 'px'; mq.style.top = y0 + 'px'; mq.style.width = w + 'px'; mq.style.height = h + 'px';
        const wx0 = (x0 - S.canvasCam.x) / S.canvasCam.zoom, wy0 = (y0 - S.canvasCam.y) / S.canvasCam.zoom;
        const wx1 = (x0 + w - S.canvasCam.x) / S.canvasCam.zoom, wy1 = (y0 + h - S.canvasCam.y) / S.canvasCam.zoom;
        S.canvasSelected = new Set((S.canvasData.nodes || []).filter(n => n.x + (n.width || 244) >= wx0 && n.x <= wx1 && n.y + (n.height || 106) >= wy0 && n.y <= wy1).map(n => n.id));
        $('canvasCards').querySelectorAll('.canvas-card').forEach(c => c.classList.toggle('is-selected', S.canvasSelected.has(c.dataset.cid)));
        updateCanvasSelBar();
      };
      const onUp = () => { mq.style.display = 'none'; window.removeEventListener('mousemove', onMove); window.removeEventListener('mouseup', onUp); drawCanvasMinimap(); };
      window.addEventListener('mousemove', onMove); window.addEventListener('mouseup', onUp);
      return;
    }
    if (S.canvasSelected.size) { S.canvasSelected.clear(); $('canvasCards').querySelectorAll('.canvas-card.is-selected').forEach(c => c.classList.remove('is-selected')); updateCanvasSelBar(); }
    renderCanvasEdges();
    const sx = e.clientX, sy = e.clientY, cx = S.canvasCam.x, cy = S.canvasCam.y;
    const onMove = ev => { S.canvasCam.x = cx + (ev.clientX - sx); S.canvasCam.y = cy + (ev.clientY - sy); applyCanvasTransform(); };
    const onUp = () => { window.removeEventListener('mousemove', onMove); window.removeEventListener('mouseup', onUp); };
    window.addEventListener('mousemove', onMove); window.addEventListener('mouseup', onUp);
  });

  // Double-Click Empty Canvas -> Floating Quick-Add Menu at Cursor!
  $('canvasStage').addEventListener('dblclick', e => {
    if (e.target.closest('.canvas-card') || e.target.closest('.graph-float-tl') || e.target.closest('.graph-float-br') || e.target.closest('.canvas-minimap')) return;
    const w = canvasClientToWorld(e.clientX, e.clientY);
    openCtxMenu(e.clientX, e.clientY, [
      { label: '+ Add Sticky Note Here', run: () => { snapshotCanvas(); S.canvasData.nodes.push({ id: 'note_' + Date.now(), type: 'text', text: '', x: snapVal(w.x - 120), y: snapVal(w.y - 60), width: 244, height: 120 }); renderCanvas(); scheduleCanvasAutoSave(); } },
      { label: '+ Add Active File Here', run: () => { const f = S.activeFile || (S.nodes.find(n => !n.is_test) || S.nodes[0] || {}).id; if (f) addFileToCanvas(f, w.x - 122, w.y - 53); } },
      { label: '+ Add Group Frame Here', run: () => { snapshotCanvas(); S.canvasData.nodes.unshift({ id: 'group_' + Date.now(), type: 'group', label: 'Architecture Group', x: snapVal(w.x - 170), y: snapVal(w.y - 110), width: 340, height: 220 }); renderCanvas(); scheduleCanvasAutoSave(); } }
    ]);
  });

  // Drag-and-Drop ANY File from Left File Explorer Straight onto Spatial Canvas!
  $('canvasStage').addEventListener('dragover', e => {
    if (e.dataTransfer.types.includes('text/codelore-file')) { e.preventDefault(); $('canvasStage').classList.add('drag-over'); }
  });
  $('canvasStage').addEventListener('dragleave', () => $('canvasStage').classList.remove('drag-over'));
  $('canvasStage').addEventListener('drop', e => {
    $('canvasStage').classList.remove('drag-over');
    const rel = e.dataTransfer.getData('text/codelore-file');
    if (rel && S.nodeMap.has(rel)) {
      const w = canvasClientToWorld(e.clientX, e.clientY);
      addFileToCanvas(rel, w.x - 122, w.y - 53);
    }
  });

  // Interactive Minimap Pan
  $('canvasMinimap').addEventListener('mousedown', e => {
    e.stopPropagation();
    const jump = ev => {
      if (!S._mm) return;
      const r = $('canvasMinimap').getBoundingClientRect(), sr = $('canvasStage').getBoundingClientRect();
      const mx = (ev.clientX - r.left) * 2, my = (ev.clientY - r.top) * 2;
      const wx = (mx - S._mm.ox) / S._mm.s, wy = (my - S._mm.oy) / S._mm.s;
      S.canvasCam.x = Math.round(sr.width / 2 - wx * S.canvasCam.zoom);
      S.canvasCam.y = Math.round(sr.height / 2 - wy * S.canvasCam.zoom);
      applyCanvasTransform();
    };
    jump(e);
    const onMove = ev => jump(ev);
    const onUp = () => { window.removeEventListener('mousemove', onMove); window.removeEventListener('mouseup', onUp); };
    window.addEventListener('mousemove', onMove); window.addEventListener('mouseup', onUp);
  });

  $('canvasStage').addEventListener('wheel', e => {
    if (e.target.tagName === 'TEXTAREA') return;
    e.preventDefault();
    const r = $('canvasStage').getBoundingClientRect(), mx = e.clientX - r.left, my = e.clientY - r.top;
    const wx = (mx - S.canvasCam.x) / S.canvasCam.zoom, wy = (my - S.canvasCam.y) / S.canvasCam.zoom;
    S.canvasCam.zoom = Math.max(0.28, Math.min(2.0, S.canvasCam.zoom * (e.deltaY < 0 ? 1.1 : 0.91)));
    S.canvasCam.x = mx - wx * S.canvasCam.zoom; S.canvasCam.y = my - wy * S.canvasCam.zoom;
    applyCanvasTransform();
  }, { passive: false });

  $('btnCanvasUndo').addEventListener('click', canvasUndo);
  $('btnCanvasRedo').addEventListener('click', canvasRedo);
  $('btnCanvasAddNote').addEventListener('click', () => {
    snapshotCanvas();
    const rect = $('canvasStage').getBoundingClientRect();
    const x = snapVal((rect.width / 2 - S.canvasCam.x) / S.canvasCam.zoom - 122);
    const y = snapVal((rect.height / 2 - S.canvasCam.y) / S.canvasCam.zoom - 60);
    const id = 'note_' + Date.now();
    S.canvasData.nodes.push({ id, type: 'text', text: '', x, y, width: 244, height: 120 });
    S.canvasSelected = new Set([id]); renderCanvas(); scheduleCanvasAutoSave();
  });
  $('btnCanvasAddGroup').addEventListener('click', () => {
    snapshotCanvas();
    const rect = $('canvasStage').getBoundingClientRect();
    const x = snapVal((rect.width / 2 - S.canvasCam.x) / S.canvasCam.zoom - 180);
    const y = snapVal((rect.height / 2 - S.canvasCam.y) / S.canvasCam.zoom - 120);
    const id = 'group_' + Date.now();
    S.canvasData.nodes.unshift({ id, type: 'group', label: 'Architecture Group', x, y, width: 380, height: 240 });
    S.canvasSelected = new Set([id]); renderCanvas(); scheduleCanvasAutoSave();
  });
  $('btnCanvasAddFile').addEventListener('click', () => {
    const f = S.activeFile || (S.nodes.find(n => !n.is_test) || S.nodes[0] || {}).id;
    if (f) addFileToCanvas(f);
  });
  $('btnCanvasSnap').addEventListener('click', () => {
    S.canvasSnap = !S.canvasSnap;
    $('btnCanvasSnap').classList.toggle('is-active', S.canvasSnap);
    toast(S.canvasSnap ? 'Magnetic 22px grid snap ON' : 'Grid snap OFF');
  });
  $('btnCanvasAuto').addEventListener('click', () => { loadCanvas(true); toast('Auto-laid out architectural board'); });
  $('btnSelExpand').addEventListener('click', () => { [...S.canvasSelected].forEach(id => expandCanvasNeighbors(id)); });
  $('btnSelGroup').addEventListener('click', wrapSelectedInGroup);
  $('btnSelColor').addEventListener('click', () => {
    if (!S.canvasSelected.size) return;
    snapshotCanvas();
    for (const id of S.canvasSelected) {
      const n = (S.canvasData.nodes || []).find(x => x.id === id); if (!n) continue;
      const nxt = CANVAS_COLORS[(CANVAS_COLORS.indexOf(n.color || '') + 1) % CANVAS_COLORS.length];
      if (nxt) n.color = nxt; else delete n.color;
    }
    renderCanvas(); scheduleCanvasAutoSave();
  });
  $('btnSelDel').addEventListener('click', deleteCanvasSelection);
  $('btnCanvasExport').addEventListener('click', () => {
    const spec = {
      nodes: (S.canvasData.nodes || []).map(n => {
        const base = { id: n.id, type: n.type, x: n.x, y: n.y, width: n.width || 244, height: n.height || 106 };
        if (n.color) base.color = n.color;
        if (n.type === 'text') base.text = n.text || '';
        else if (n.type === 'group') base.label = n.label || 'Group';
        else base.file = n.file;
        return base;
      }),
      edges: (S.canvasData.edges || []).map(e => {
        const out = { id: e.id, fromNode: e.fromNode, toNode: e.toNode, fromSide: e.fromSide || 'right', toSide: e.toSide || 'left' };
        if (e.label) out.label = e.label;
        return out;
      })
    };
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([JSON.stringify(spec, null, 2)], { type: 'application/json' }));
    a.download = `${(S.overview && S.overview.workspace_name) || 'codelore'}.canvas`;
    a.click();
    toast('Exported JSON Canvas 1.0 (.canvas)');
  });
  $('btnCZoomIn').addEventListener('click', () => { S.canvasCam.zoom = Math.min(2.0, S.canvasCam.zoom * 1.15); applyCanvasTransform(); });
  $('btnCZoomOut').addEventListener('click', () => { S.canvasCam.zoom = Math.max(0.28, S.canvasCam.zoom * 0.86); applyCanvasTransform(); });
  $('btnCFit').addEventListener('click', fitCanvas);

  // -----------------------------------------------------------------------
  // OBSIDIAN BASES (QUERYABLE PROPERTY DATABASE)
  // -----------------------------------------------------------------------
  function filteredBasesRows() {
    const q = S.basesFilter.trim().toLowerCase(), v = S.basesView;
    const rows = (S.basesRows || []).filter(r => {
      if (v === 'hotspots' && r.hotspot_score < 35) return false;
      if (v === 'entry' && (r.layer !== 0 || r.is_test)) return false;
      if (v === 'silos' && r.bus_factor !== 1) return false;
      if (v === 'orphans' && !r.is_orphan) return false;
      if (v === 'bookmarks' && !r.bookmarked) return false;
      if (v === 'noted' && !r.has_note) return false;
      if (q && !(r.path.toLowerCase().includes(q) || r.language.toLowerCase().includes(q) || (r.primary_author || '').toLowerCase().includes(q) || (r.note_preview || '').toLowerCase().includes(q))) return false;
      return true;
    });
    const { col, dir } = S.basesSort;
    return rows.slice().sort((a, b) => {
      const av = a[col] ?? '', bv = b[col] ?? '';
      return typeof av === 'number' && typeof bv === 'number' ? (av - bv) * dir : String(av).localeCompare(String(bv)) * dir;
    });
  }

  function renderBases() {
    const rows = filteredBasesRows();
    const { col, dir } = S.basesSort;
    const arr = c => col === c ? (dir < 0 ? ' ↓' : ' ↑') : '';
    $('basesSub').textContent = `Showing ${rows.length} of ${S.basesRows.length} indexed files · click any column to sort or check rows for bulk actions.`;
    $('btnBasesPack').disabled = S.basesChecked.size === 0;
    $('btnBasesPack').textContent = S.basesChecked.size ? `Pack Selected (${S.basesChecked.size})` : 'Pack Selected';
    $('btnBasesCanvas').disabled = S.basesChecked.size === 0;

    $('basesTableWrap').innerHTML = `<table class="pf-table">
      <thead><tr>
        <th style="width:26px"><input type="checkbox" id="basesChkAll" /></th>
        <th class="sort" data-bsort="path">File${arr('path')}</th>
        <th class="sort" data-bsort="language">Lang${arr('language')}</th>
        <th class="sort" data-bsort="layer">Tier${arr('layer')}</th>
        <th class="sort" data-bsort="lines">Lines${arr('lines')}</th>
        <th class="sort" data-bsort="symbols">Syms${arr('symbols')}</th>
        <th class="sort" data-bsort="backlinks">Backlinks${arr('backlinks')}</th>
        <th class="sort" data-bsort="hotspot_score">Risk${arr('hotspot_score')}</th>
        <th class="sort" data-bsort="bus_factor">Bus${arr('bus_factor')}</th>
        <th class="sort" data-bsort="note_preview">Lore Note${arr('note_preview')}</th>
      </tr></thead>
      <tbody>${rows.map(r => {
        const c = heatColor(r.hotspot_score);
        return `<tr class="click" data-bopen="${esc(r.path)}" data-preview="${esc(r.path)}">
          <td><input type="checkbox" data-bchk="${esc(r.path)}" ${S.basesChecked.has(r.path) ? 'checked' : ''} /></td>
          <td style="font-family:var(--font-mono)">${r.bookmarked ? '<span style="color:var(--warn);margin-right:4px">★</span>' : ''}${esc(r.path)}</td>
          <td style="color:var(--text-muted)">${esc(r.language)}</td>
          <td style="color:var(--text-muted)">L${r.layer}</td>
          <td>${r.lines}</td>
          <td>${r.symbols}</td>
          <td>${r.backlinks}</td>
          <td><span style="color:${c}">${r.hotspot_score}</span></td>
          <td style="color:${r.bus_factor === 1 ? 'var(--warn)' : 'var(--text-muted)'}">${r.bus_factor || '--'}</td>
          <td style="color:var(--text-faint);max-width:190px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(r.note_preview || '')}</td>
        </tr>`;
      }).join('') || '<tr><td colspan="10" style="color:var(--text-faint);padding:16px">No files match this view filter.</td></tr>'}</tbody>
    </table>`;

    $('basesTableWrap').querySelectorAll('[data-bsort]').forEach(th => th.addEventListener('click', () => {
      const k = th.dataset.bsort;
      S.basesSort = S.basesSort.col === k ? { col: k, dir: -S.basesSort.dir } : { col: k, dir: k === 'path' || k === 'language' ? 1 : -1 };
      renderBases();
    }));
    const chkAll = $('basesChkAll');
    if (chkAll) chkAll.addEventListener('change', () => {
      rows.forEach(r => { if (chkAll.checked) S.basesChecked.add(r.path); else S.basesChecked.delete(r.path); });
      renderBases();
    });
    $('basesTableWrap').querySelectorAll('[data-bchk]').forEach(cb => cb.addEventListener('click', e => {
      e.stopPropagation();
      if (cb.checked) S.basesChecked.add(cb.dataset.bchk); else S.basesChecked.delete(cb.dataset.bchk);
      renderBases();
    }));
    $('basesTableWrap').querySelectorAll('[data-bopen]').forEach(tr => tr.addEventListener('click', e => openFileTab(tr.dataset.bopen, { inSplit: e.ctrlKey || e.metaKey })));
    bindHoverPreview($('basesTableWrap'));
  }

  async function loadBases() {
    const d = await api('/api/bases');
    S.basesRows = d.rows || [];
    renderBases();
  }
  $('basesViewBar').querySelectorAll('[data-bview]').forEach(b => b.addEventListener('click', () => {
    S.basesView = b.dataset.bview;
    $('basesViewBar').querySelectorAll('[data-bview]').forEach(x => x.classList.toggle('is-active', x === b));
    renderBases();
  }));
  $('basesFilter').addEventListener('input', e => { S.basesFilter = e.target.value; renderBases(); });
  $('btnBasesPack').addEventListener('click', () => {
    S.packChecked = new Set(S.basesChecked); renderPackPicker(); openViewTab('pack'); runPack();
  });
  $('btnBasesCanvas').addEventListener('click', async () => {
    if (!S.canvasLoaded) await loadCanvas(false);
    let added = 0, ox = 80, oy = 80;
    for (const p of S.basesChecked) {
      if ((S.canvasData.nodes || []).some(n => n.file === p)) continue;
      const nd = S.nodeMap.get(p) || {};
      S.canvasData.nodes.push({ id: 'file_' + Date.now() + '_' + added, type: 'file', file: p, x: ox + (added % 3) * 260, y: oy + Math.floor(added / 3) * 124, width: 236, height: 100, label: p.split('/').pop(), subtitle: nd.language || 'code' });
      added++;
    }
    openViewTab('canvas'); renderCanvas(); scheduleCanvasAutoSave(); toast(`Added ${added} file(s) to Canvas`);
  });
  $('btnBasesCsv').addEventListener('click', () => {
    const rows = filteredBasesRows();
    const hdr = ['path', 'language', 'layer', 'lines', 'symbols', 'backlinks', 'outgoing', 'hotspot_score', 'commits', 'bus_factor', 'primary_author'];
    const csv = [hdr.join(','), ...rows.map(r => hdr.map(k => JSON.stringify(r[k] ?? '')).join(','))].join('\n');
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv' }));
    a.download = `${(S.overview && S.overview.workspace_name) || 'codelore'}-bases.csv`;
    a.click(); toast('Exported Bases CSV');
  });

  // -----------------------------------------------------------------------
  // DETERMINISTIC PRE-PR CODE REVIEW STUDIO
  // -----------------------------------------------------------------------
  async function loadReview() {
    const base = ($('reviewBaseRef').value || '').trim();
    const d = await api('/api/review' + (base ? '?base=' + encodeURIComponent(base) : ''));
    S.lastReview = d;
    const vCls = d.verdict === 'BLOCK' ? 'verdict-block' : d.verdict === 'REVIEW_CAREFULLY' ? 'verdict-warn' : 'verdict-approve';
    const findings = d.findings || [];
    $('reviewBody').innerHTML = `
      <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap;padding:12px 0;border-top:1px solid var(--divider);border-bottom:1px solid var(--divider);margin-bottom:18px;font-size:12.5px">
        <span class="verdict-tag ${vCls}">${esc(d.verdict)}</span>
        <span>Size <strong>${esc(d.size)}</strong> (<span style="color:var(--ok)">+${d.added_lines}</span> / <span style="color:var(--err)">-${d.removed_lines}</span>)</span>
        <span>${d.changed_files.length} changed file(s)</span>
        <span>Health <strong>${d.health_score}/100 (${esc(d.health_grade)})</strong></span>
        ${(d.suggested_reviewers || []).length ? `<span style="color:var(--text-muted)">Suggested reviewer: <strong style="color:var(--text-normal)">${esc(d.suggested_reviewers.map(r => r.author).join(', '))}</strong></span>` : ''}
      </div>
      <div class="doc-sec-title" style="margin-top:0"><span>Review findings</span><span>${findings.length}</span></div>
      ${findings.length ? findings.map(f => {
        const col = f.severity === 'critical' ? 'var(--err)' : f.severity === 'warning' ? 'var(--warn)' : 'var(--accent-text)';
        return `<div class="quiet-row" style="align-items:flex-start;padding:8px" data-open-file="${esc(f.path)}" data-preview="${esc(f.path)}">
          <div><span style="color:${col};font-weight:600;margin-right:6px">[${esc(f.severity.toUpperCase())}]</span><strong style="color:var(--text-normal)">${esc(f.title)}</strong>
          <div style="font-family:var(--font-ui);font-size:12px;color:var(--text-muted);margin-top:2px">${esc(f.detail)}</div></div>
          <span class="quiet-tag">${esc(f.path)}:${f.line}</span>
        </div>`;
      }).join('') : '<div style="font-size:12.5px;color:var(--ok);padding:8px 0">Zero secrets, missing co-changes, breaking API callers, or cycle risks found in this diff.</div>'}
      ${d.pytest_cmd ? `<div class="doc-sec-title"><span>Minimal verification command</span></div><pre class="code" style="padding:10px 12px">${esc(d.pytest_cmd)}</pre>` : ''}
    `;
    $('reviewBody').querySelectorAll('[data-open-file]').forEach(el => el.addEventListener('click', () => openFileTab(el.dataset.openFile)));
    bindHoverPreview($('reviewBody'));
  }
  $('btnRunReview').addEventListener('click', loadReview);
  $('reviewBaseRef').addEventListener('keydown', e => { if (e.key === 'Enter') loadReview(); });
  $('btnCopyReview').addEventListener('click', async () => { if (!S.lastReview) await loadReview(); await navigator.clipboard.writeText(S.lastReview.markdown || ''); toast('PR Review Markdown copied'); });

  async function triggerObsidianExport() {
    const res = await api('/api/export-obsidian', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ output_dir: '.codelore_obsidian_vault' }) });
    toast(`Exported ${res.notes_written} notes + Architecture.canvas to .codelore_obsidian_vault`);
  }

  // -----------------------------------------------------------------------
  // WIKI, ASK, TRACE, HEALTH, PACK, MCP (Clean Minimal Editorial)
  // -----------------------------------------------------------------------
  async function loadWiki() {
    if (!S.wiki) S.wiki = await api('/api/wiki');
    const w = S.wiki, ov = w.overview;
    $('wikiBody').innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:flex-end;gap:12px;margin-bottom:18px;flex-wrap:wrap">
        <div><h1 class="pf-h1">${esc(w.workspace_name)} — Living Wiki</h1><p class="pf-sub" style="margin:0">${ov.files} files · ${ov.clusters} clusters · ${ov.layers} architectural tiers · Health ${esc(ov.health_grade)} (${ov.health_score})</p></div>
        <div style="display:flex;gap:6px"><button class="flat-btn sm" id="btnWMer">Copy Mermaid</button><button class="flat-btn sm" id="btnWObs" title="Export portable Markdown Knowledge Vault (.md + YAML + .canvas)">Export Markdown Vault</button><button class="flat-btn sm primary" id="btnWDl">Export .md</button></div>
      </div>
      <div class="doc-sec-title" style="margin-top:0"><span>Start reading here</span><span>${(w.reading_path || []).length} steps</span></div>
      <div class="quiet-list">
        ${(w.reading_path || []).map(st => `<div class="quiet-row" style="padding:8px" data-open-file="${esc(st.path)}" data-preview="${esc(st.path)}">
          <div><strong style="color:var(--text-normal)">${st.step}. ${esc(st.path)}</strong> <span class="quiet-tag">· ${esc(st.role)} · ${st.dependents} backlinks</span><div style="font-family:var(--font-ui);font-size:12px;color:var(--text-muted);margin-top:2px">${esc(st.summary)}</div></div>
        </div>`).join('')}
      </div>
      <div class="doc-sec-title"><span>Top public API</span><span>${(w.top_api || []).length}</span></div>
      <table class="pf-table"><thead><tr><th>Symbol</th><th>Kind</th><th>Location</th><th>Callers</th></tr></thead><tbody>
        ${(w.top_api || []).slice(0, 14).map(s => `<tr class="click" data-open-file="${esc(s.path)}" data-preview="${esc(s.path)}"><td style="font-family:var(--font-mono);font-weight:600">${esc(s.name)}</td><td style="color:var(--text-muted)">${esc(s.kind)}</td><td style="font-family:var(--font-mono);color:var(--text-muted)">${esc(s.path)}:${s.lineno}</td><td>${s.callers}</td></tr>`).join('')}
      </tbody></table>
    `;
    $('btnWMer').addEventListener('click', async () => { await navigator.clipboard.writeText(w.mermaid); toast('Mermaid copied'); });
    $('btnWObs').addEventListener('click', triggerObsidianExport);
    $('btnWDl').addEventListener('click', () => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([w.markdown], { type: 'text/markdown' })); a.download = `${w.workspace_name}-wiki.md`; a.click(); });
    $('wikiBody').querySelectorAll('[data-open-file]').forEach(el => el.addEventListener('click', () => openFileTab(el.dataset.openFile)));
    bindHoverPreview($('wikiBody'));
  }

  async function runSearch() {
    const q = $('searchInput').value.trim(); if (!q) return;
    const d = await api('/api/ask?q=' + encodeURIComponent(q));
    $('askSummary').innerHTML = d.summary_bullets.length ? `<div class="lore-inline" style="margin-bottom:20px">
      <div class="lore-hdr"><span>Grounded summary (${d.latency_ms} ms)</span></div>
      <ul style="margin:0 0 8px 16px;padding:0;font-size:12.5px;display:flex;flex-direction:column;gap:4px">${d.summary_bullets.map(b => `<li>${esc(b)}</li>`).join('')}</ul>
      <div>${d.matched_symbols.map(s => `<a class="wikilink" data-open-file="${esc(s.path)}" data-preview="${esc(s.path)}">${esc(s.name)} (${s.callers})</a>`).join('')}</div>
    </div>` : '';
    $('searchResults').innerHTML = d.results.map((r, i) => `<div style="margin-bottom:22px">
      <div class="doc-sec-title" style="margin-top:0"><span style="font-family:var(--font-mono);color:var(--text-normal);cursor:pointer" data-open-file="${esc(r.path)}" data-preview="${esc(r.path)}">${i + 1}. ${esc(r.path)}</span><span class="quiet-tag">score ${r.score}${r.savings_pct > 0 ? ' · ' + r.savings_pct + '% saved' : ''}</span></div>
      ${r.chunk ? `<pre class="code">${highlightCode(r.chunk)}</pre>` : ''}
    </div>`).join('');
    ['askSummary', 'searchResults'].forEach(id => { $(id).querySelectorAll('[data-open-file]').forEach(el => el.addEventListener('click', () => openFileTab(el.dataset.openFile))); bindHoverPreview($(id)); });
  }
  $('btnRunSearch').addEventListener('click', runSearch);
  $('searchInput').addEventListener('keydown', e => { if (e.key === 'Enter') runSearch(); });

  async function runTrace() {
    const src = $('traceSrc').value.trim(), dst = $('traceDst').value.trim(), depth = $('traceDepth').value;
    if (!src) return;
    const d = await api(`/api/trace?source=${encodeURIComponent(src)}&target=${encodeURIComponent(dst)}&depth=${depth}`);
    S.lastTrace = d; $('btnTraceIsolate').disabled = !d.subgraph_nodes.length; $('btnTraceMermaid').disabled = !d.mermaid;
    if (!d.found) { $('traceOutput').innerHTML = `<div style="color:var(--warn)">No path found.</div>`; return; }
    $('traceOutput').innerHTML = d.mode === 'path'
      ? d.paths.map((path, i) => `<div class="doc-sec-title" style="margin-top:12px"><span>Path ${i + 1} (${path.length - 1} hops)</span></div><div style="font-family:var(--font-mono);font-size:12.5px;line-height:2">${path.map(p => `<a class="wikilink" data-open-file="${esc(p)}" data-preview="${esc(p)}">${esc(p)}</a>`).join(' → ')}</div>`).join('')
      : Object.entries(d.levels || {}).map(([lvl, arr]) => `<div class="doc-sec-title"><span>Hop ${lvl}</span><span>${arr.length}</span></div><div class="quiet-list">${arr.map(p => `<div class="quiet-row" data-open-file="${esc(p)}" data-preview="${esc(p)}"><span>${esc(p)}</span></div>`).join('')}</div>`).join('');
    $('traceOutput').querySelectorAll('[data-open-file]').forEach(el => el.addEventListener('click', () => openFileTab(el.dataset.openFile)));
    bindHoverPreview($('traceOutput'));
  }
  $('btnRunTrace').addEventListener('click', runTrace);
  $('btnTraceIsolate').addEventListener('click', () => {
    if (!S.lastTrace) return;
    S.traceIsolation = { nodes: new Set(S.lastTrace.subgraph_nodes || []), edges: new Set((S.lastTrace.subgraph_edges || []).map(e => e.source + '->' + e.target)) };
    $('traceStripTxt').textContent = `Isolated flow (${S.traceIsolation.nodes.size} files)`; $('traceStrip').classList.add('show');
    openViewTab('graph'); if (S.layout === 'treemap') setLayout('constellation'); else drawGraph();
  });
  $('btnTraceMermaid').addEventListener('click', async () => { if (S.lastTrace) { await navigator.clipboard.writeText(S.lastTrace.mermaid); toast('Mermaid copied'); } });

  async function loadHealth(refresh = false) {
    const h = await api('/api/health' + (refresh ? '?refresh=1' : '')); S.health = h; const s = h.summary;
    $('healthBody').innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:flex-end;gap:12px;margin-bottom:18px;flex-wrap:wrap">
        <div><h1 class="pf-h1">Architecture Health — ${h.score}/100 (${esc(h.grade)})</h1><p class="pf-sub" style="margin:0">${s.layers} tiers · ${s.cycles} cycles · ${s.hidden_couplings || 0} hidden temporal couplings · ${s.orphans} orphans · ${s.secrets} secrets</p></div>
        <div style="display:flex;gap:6px"><button class="flat-btn sm" id="btnHMap">Open Treemap</button><button class="flat-btn sm primary" id="btnHRef">Re-Audit</button></div>
      </div>
      <div class="doc-sec-title" style="margin-top:0"><span>Hotspot risk matrix (Churn × Coupling)</span></div>
      <table class="pf-table"><thead><tr><th>File</th><th>Risk</th><th>Commits</th><th>Backlinks</th><th>Imports</th><th>Symbols</th></tr></thead><tbody>
        ${(h.hotspots || []).slice(0, 12).map(r => { const c = heatColor(r.score); return `<tr class="click" data-open-file="${esc(r.path)}" data-preview="${esc(r.path)}"><td style="font-family:var(--font-mono)">${esc(r.path)}</td><td><span class="meter"><span style="width:${r.score}%;background:${c}"></span></span> <span style="margin-left:6px;color:${c}">${r.score}</span></td><td>${r.commits}</td><td>${r.in_degree}</td><td>${r.out_degree}</td><td>${r.symbols}</td></tr>`; }).join('')}
      </tbody></table>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:22px;margin-top:14px">
        <div><div class="doc-sec-title"><span>Hidden temporal coupling</span><span>${(h.temporal_coupling || []).length}</span></div>
          ${(h.temporal_coupling || []).length ? (h.temporal_coupling || []).slice(0, 8).map(c => `<div class="quiet-row" data-open-file="${esc(c.file_a)}"><span>${esc(c.file_a)} ↔ ${esc(c.file_b)}</span><span class="quiet-tag">${c.coupling_pct}%</span></div>`).join('') : '<div style="font-size:12px;color:var(--text-faint)">Requires Git commit history.</div>'}
        </div>
        <div><div class="doc-sec-title"><span>Circular dependencies &amp; secrets</span><span>${h.cycles.length + h.secrets.length}</span></div>
          ${h.cycles.map(c => `<div style="font-family:var(--font-mono);font-size:11.5px;color:var(--err);padding:3px 0">${esc(c.join(' → '))}</div>`).join('')}
          ${h.secrets.map(x => `<div style="font-family:var(--font-mono);font-size:11.5px;color:var(--err);padding:3px 0">${esc(x.path)}:${x.line} [${esc(x.kind)}]</div>`).join('')}
          ${(!h.cycles.length && !h.secrets.length) ? '<div style="font-size:12px;color:var(--ok)">Zero circular dependencies or leaked secrets.</div>' : ''}
        </div>
      </div>
    `;
    $('btnHRef').addEventListener('click', () => loadHealth(true));
    $('btnHMap').addEventListener('click', () => { openViewTab('graph'); $('selOverlay').value = 'hotspots'; S.overlay = 'hotspots'; setLayout('treemap'); });
    $('healthBody').querySelectorAll('[data-open-file]').forEach(el => el.addEventListener('click', () => openFileTab(el.dataset.openFile)));
    bindHoverPreview($('healthBody'));
  }

  function renderPackPicker() {
    $('packFilePicker').innerHTML = S.nodes.filter(n => !n.is_index).slice().sort((a, b) => (a.is_test - b.is_test) || (b.pagerank - a.pagerank)).map(n => `<label style="display:flex;align-items:center;gap:6px;padding:3px 4px;font-family:var(--font-mono);font-size:11px;color:var(--text-muted);cursor:pointer"><input type="checkbox" data-pf="${esc(n.id)}" ${S.packChecked.has(n.id) ? 'checked' : ''} /><span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(n.id)}</span></label>`).join('');
    $('packFilePicker').querySelectorAll('[data-pf]').forEach(cb => cb.addEventListener('change', () => { if (cb.checked) S.packChecked.add(cb.dataset.pf); else S.packChecked.delete(cb.dataset.pf); }));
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
    $('packShieldTxt').textContent = d.secrets_redacted > 0 ? `${d.secrets_redacted} redacted` : (redact === '1' ? 'Secret Shield Clean' : 'Redaction OFF');
    $('packMetrics').textContent = `${d.files_included.length}/${d.total_workspace_files} files · ~${d.estimated_tokens.toLocaleString()} tok · ${d.compression_ratio}x smaller`;
  }
  $('btnRunPack').addEventListener('click', runPack);
  $('btnCopyPack').addEventListener('click', async () => { if (!S.lastPack) await runPack(); await navigator.clipboard.writeText(S.lastPack.content); toast('Copied'); });
  $('btnDownloadPack').addEventListener('click', async () => { if (!S.lastPack) await runPack(); const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([S.lastPack.content], { type: 'text/plain' })); a.download = `codelore-pack.${S.lastPack.format}`; a.click(); });

  function fillMcpPreset(name) {
    const f = (S.nodes.find(n => !n.is_test) || S.nodes[0] || { id: 'main.py' }).id;
    const p = {
      codelore_map: { budget_chars: 4000 },
      codelore_search: { query: f.split('/').pop().replace(/\.[^.]+$/, ''), top_k: 5 },
      codelore_symbol: { name: 'main' },
      codelore_callers: { symbol: 'main' },
      codelore_read_chunks: { path: f, budget_chars: 3000 },
      codelore_deps: { path: f },
      codelore_impact: { target: f, max_depth: 3 },
      codelore_diff_context: {},
      codelore_health: { include_secrets: true },
      codelore_trace: { source: f, max_depth: 4 },
      codelore_wiki: { format: 'markdown' },
      codelore_coupling: { max_commits: 200 },
      codelore_pack: { query: '', budget_tokens: 4000, format: 'xml' },
      codelore_patch: { path: f, search: '', replace: '', dry_run: true },
      codelore_pr_report: { fail_on_secrets: false, fail_on_cycles: false, min_health: 0 },
      codelore_review: { base_ref: '', strict: false, format: 'markdown' },
      codelore_export_obsidian: { output_dir: '.codelore_obsidian_vault' },
      codelore_lore: { action: 'list' }
    };
    $('mcpToolArgs').value = JSON.stringify(p[name] || {});
    const spec = (S.overview && S.overview.mcp_tools || []).find(t => t.name === name);
    $('mcpToolDesc').textContent = spec ? spec.description : '';
  }
  $('mcpToolSelect').addEventListener('change', e => fillMcpPreset(e.target.value));

  async function loadClients() {
    if (!S.clientsInfo) S.clientsInfo = await api('/api/clients');
    const det = (S.clientsInfo && S.clientsInfo.detected) || [];
    const sup = new Set((S.clientsInfo && S.clientsInfo.supported) || []);
    $('detectedClients').innerHTML = det.length
      ? `<span style="font-size:11px;color:var(--text-faint);margin-right:4px">Detected locally:</span>` + det.map(t => {
        const clickable = sup.has(t.id);
        return `<button class="flat-btn sm" ${clickable ? `data-pick-client="${esc(t.id)}"` : 'disabled'} title="${esc(t.setup_cmd)}">${esc(t.name)}${t.configured ? ' ✓' : ''}</button>`;
      }).join('')
      : `<span style="font-size:11px;color:var(--text-faint)">Choose any of the 10 supported editors &amp; AI CLIs below to connect codelore via MCP.</span>`;
    $('detectedClients').querySelectorAll('[data-pick-client]').forEach(btn => btn.addEventListener('click', () => {
      $('mcpClient').value = btn.dataset.pickClient;
      loadMcpSetup(false);
    }));
  }

  async function loadMcpSetup(write = false) {
    const d = await api('/api/setup', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ client: $('mcpClient').value, use_python: $('mcpUsePython').checked, write }) });
    $('mcpConfigOut').textContent = d.snippet || (d.format === 'toml' ? d.toml : d.json);
    $('mcpTargetHint').textContent = d.target_file ? d.target_file.replace(/\\/g, '/').split('/').slice(-2).join('/') : 'copy & paste';
    $('btnWriteMcp').disabled = !d.target_file;
    $('btnWriteMcp').title = d.target_file ? `Write ${d.target_file}` : 'Paste snippet into client config';
    if (write && d.written_path) { S.clientsInfo = null; loadClients(); toast('Wrote ' + d.written_path); }
  }
  $('mcpClient').addEventListener('change', () => loadMcpSetup(false));
  $('mcpUsePython').addEventListener('change', () => loadMcpSetup(false));
  $('btnCopyMcp').addEventListener('click', async () => { await navigator.clipboard.writeText($('mcpConfigOut').textContent); toast('Config copied'); });
  $('btnWriteMcp').addEventListener('click', () => loadMcpSetup(true));
  async function loadDiff() {
    const d = await api('/api/diff'), el = $('diffPanel');
    if (d.error) { el.innerHTML = `<div style="color:var(--text-faint);font-size:12px">${esc(d.error)}</div>`; return; }
    const ch = d.changed_files || [], ts = d.recommended_tests || [];
    el.innerHTML = `<div style="font-size:12px;color:var(--text-muted);margin-bottom:8px">${ch.length} changed · ${(d.all_direct_dependents || []).length} dependents · ${ts.length} impacted tests</div>` +
      (ch.map(f => `<div class="quiet-row" data-open-file="${esc(f)}"><span>${esc(f)}</span></div>`).join('') || '<div style="font-size:12px;color:var(--ok)">Working tree clean.</div>') +
      (ts.length ? `<pre class="code" style="margin-top:8px;padding:8px 10px">pytest ${esc(ts.join(' '))}</pre>` : '');
    el.querySelectorAll('[data-open-file]').forEach(c => c.addEventListener('click', () => openFileTab(c.dataset.openFile)));
  }
  $('btnRefreshDiff').addEventListener('click', loadDiff);
  $('btnCallMcp').addEventListener('click', async () => {
    let args = {}; try { args = JSON.parse($('mcpToolArgs').value || '{}'); } catch (_) { toast('Invalid JSON'); return; }
    const res = await api('/api/mcp/call', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: $('mcpToolSelect').value, arguments: args }) });
    $('mcpLatTxt').textContent = `${res.latency_ms} ms`; $('mcpCallOut').textContent = res.text;
  });

  // -----------------------------------------------------------------------
  // SIDEBAR TOGGLES, QUICK SWITCHER (Ctrl+O) & COMMAND PALETTE (Ctrl+P/K)
  // -----------------------------------------------------------------------
  function toggleLeft() { const c = $('leftDock').classList.toggle('is-collapsed'); $('resizeLeft').classList.toggle('hidden', c); setTimeout(() => { resizeCanvas(); drawGraph(); }, 40); }
  function toggleRight() { const c = $('rightDock').classList.toggle('is-collapsed'); $('resizeRight').classList.toggle('hidden', c); setTimeout(() => { resizeCanvas(); drawGraph(); drawLocalGraph(); }, 40); }
  $('btnToggleLeft').addEventListener('click', toggleLeft);
  $('btnToggleRight').addEventListener('click', toggleRight);
  $('btnTheme').addEventListener('click', () => { document.documentElement.setAttribute('data-theme', document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark'); drawGraph(); drawLocalGraph(); if (S.canvasLoaded) renderCanvasEdges(); });

  function openPrompt(mode) {
    S.promptMode = mode;
    $('promptInput').placeholder = mode === 'files' ? 'Quick Switcher: open a file (Ctrl+Enter for split)...' : 'Command Palette: run a command...';
    $('promptInput').value = ''; $('promptModal').classList.add('open'); renderPrompt(''); $('promptInput').focus();
  }
  function closePrompt() { $('promptModal').classList.remove('open'); }
  function renderPrompt(q) {
    const low = q.trim().toLowerCase();
    const cmds = [
      { label: 'Split Right (Dual Pane)', hint: 'Ctrl+\\', run: toggleSplitRight },
      { label: 'Toggle Left Sidebar', hint: 'B', run: toggleLeft },
      { label: 'Toggle Right Sidebar', hint: 'I', run: toggleRight },
      { label: 'Graph: Force Constellation', hint: '1', run: () => { openViewTab('graph'); setLayout('constellation'); } },
      { label: 'Graph: Architectural Layers', hint: '2', run: () => { openViewTab('graph'); setLayout('layered'); } },
      { label: 'Graph: Radial Blast', hint: '3', run: () => { openViewTab('graph'); setLayout('radial'); } },
      { label: 'Graph: Hotspot Treemap', hint: '4', run: () => { openViewTab('graph'); $('selOverlay').value = 'hotspots'; S.overlay = 'hotspots'; setLayout('treemap'); } },
      { label: 'Open Spatial Canvas (JSON Canvas 1.0)', hint: 'C', run: () => openViewTab('canvas') },
      { label: 'Open Vault Bases (Property Database)', hint: 'D', run: () => openViewTab('bases') },
      { label: 'Open Deterministic PR Review', hint: 'R', run: () => openViewTab('review') },
      { label: 'Export Portable Markdown Vault (.md + .canvas)', hint: 'Action', run: triggerObsidianExport },
      { label: 'Open Active File in IDE', hint: S.ideScheme, run: () => openInIde(S.activeFileDetail && S.activeFileDetail.abs_path, 1) },
      { label: 'Keyboard & Canvas Shortcuts', hint: '?', run: () => $('helpModal').classList.add('open') },
      { label: 'Open Living DeepWiki', hint: 'View', run: () => openViewTab('wiki') },
      { label: 'Open Ask & Search', hint: 'View', run: () => openViewTab('search') },
      { label: 'Open Architecture Health', hint: 'View', run: () => openViewTab('health') },
      { label: 'Open Context Pack', hint: 'View', run: () => openViewTab('pack') },
      { label: 'Open MCP & Git Diff', hint: 'View', run: () => openViewTab('mcp') },
      { label: 'Toggle Dark / Light Theme', hint: 'Theme', run: () => $('btnTheme').click() }
    ];
    const files = S.nodes.filter(n => !n.is_index).map(n => ({ label: n.id, hint: (S.vault.bookmarks || []).includes(n.id) ? '★' : n.language, run: split => openFileTab(n.id, { inSplit: split }) }));
    const pool = S.promptMode === 'files' ? files : [...cmds, ...files];
    S.promptItems = pool.filter(it => !low || it.label.toLowerCase().includes(low)).slice(0, 14);
    S.promptIdx = 0;
    $('promptList').innerHTML = S.promptItems.map((it, i) => `<div class="prompt-item ${i === 0 ? 'is-selected' : ''}" data-pi="${i}"><span style="font-family:${S.promptMode === 'files' ? 'var(--font-mono)' : 'inherit'}">${esc(it.label)}</span><span class="quiet-tag">${esc(it.hint)}</span></div>`).join('');
    $('promptList').querySelectorAll('.prompt-item').forEach(el => el.addEventListener('click', e => { S.promptItems[Number(el.dataset.pi)].run(e.ctrlKey || e.metaKey); closePrompt(); }));
  }
  $('btnQuickOpen').addEventListener('click', () => openPrompt('files'));
  $('btnCmdPalette').addEventListener('click', () => openPrompt('commands'));
  $('promptModal').addEventListener('click', e => { if (e.target === $('promptModal')) closePrompt(); });
  $('promptInput').addEventListener('input', e => renderPrompt(e.target.value));
  $('promptInput').addEventListener('keydown', e => {
    if (e.key === 'Escape') closePrompt();
    if (e.key === 'ArrowDown') { e.preventDefault(); S.promptIdx = (S.promptIdx + 1) % Math.max(1, S.promptItems.length); }
    if (e.key === 'ArrowUp') { e.preventDefault(); S.promptIdx = (S.promptIdx - 1 + S.promptItems.length) % Math.max(1, S.promptItems.length); }
    if (e.key === 'Enter' && S.promptItems[S.promptIdx]) { S.promptItems[S.promptIdx].run(e.ctrlKey || e.metaKey); closePrompt(); return; }
    $('promptList').querySelectorAll('.prompt-item').forEach((el, i) => el.classList.toggle('is-selected', i === S.promptIdx));
  });
  $('btnHelpKeys').addEventListener('click', () => $('helpModal').classList.add('open'));
  $('btnCloseHelp').addEventListener('click', () => $('helpModal').classList.remove('open'));
  $('helpModal').addEventListener('click', e => { if (e.target === $('helpModal')) $('helpModal').classList.remove('open'); });
  window.addEventListener('keydown', e => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'o') { e.preventDefault(); openPrompt('files'); return; }
    if ((e.ctrlKey || e.metaKey) && (e.key.toLowerCase() === 'p' || e.key.toLowerCase() === 'k')) { e.preventDefault(); openPrompt('commands'); return; }
    if ((e.ctrlKey || e.metaKey) && e.key === '\\') { e.preventDefault(); toggleSplitRight(); return; }
    if (e.altKey && e.key === 'ArrowLeft') { e.preventDefault(); $('btnNavBack').click(); return; }
    if (e.altKey && e.key === 'ArrowRight') { e.preventDefault(); $('btnNavFwd').click(); return; }
    if (e.key === 'Escape') { closePrompt(); closeCtxMenu(); $('helpModal').classList.remove('open'); return; }
    if (['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement.tagName)) return;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z' && S.activeTabId === 'view:canvas') { e.preventDefault(); if (e.shiftKey) canvasRedo(); else canvasUndo(); return; }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'y' && S.activeTabId === 'view:canvas') { e.preventDefault(); canvasRedo(); return; }
    if ((e.key === 'Delete' || e.key === 'Backspace') && S.activeTabId === 'view:canvas' && (S.canvasSelected.size || S.canvasSelEdge)) { e.preventDefault(); deleteCanvasSelection(); return; }
    if (e.key === '?') { $('helpModal').classList.toggle('open'); return; }
    const k = e.key.toLowerCase();
    if (k === 'b') toggleLeft();
    if (k === 'i') toggleRight();
    if (k === 'g') openViewTab('graph');
    if (k === 'c') openViewTab('canvas');
    if (k === 'd') openViewTab('bases');
    if (k === 'r') openViewTab('review');
    if (k === 'f') { if (S.activeTabId === 'view:canvas') fitCanvas(); else fitView(); }
    if (e.key === '1') setLayout('constellation');
    if (e.key === '2') setLayout('layered');
    if (e.key === '3') setLayout('radial');
    if (e.key === '4') setLayout('treemap');
  });

  function updateStatusBar() {
    if (!S.overview) return;
    $('sbVault').textContent = `${S.overview.workspace_name} · v${S.overview.version}`;
    $('sbCounts').textContent = `${S.overview.stats.files} files · ${S.overview.stats.edges} links · ${S.overview.stats.symbols} symbols`;
    $('sbNotes').textContent = `${Object.keys(S.vault.notes || {}).length} notes · ${(S.vault.bookmarks || []).length} bookmarks`;
    $('sbHealth').textContent = `Health ${S.overview.stats.health_grade} (${S.overview.stats.health_score})`;
    $('sbScan').textContent = `${S.overview.stats.scan_ms} ms`;
  }

  // -----------------------------------------------------------------------
  // BOOTSTRAP
  // -----------------------------------------------------------------------
  async function loadOverview() {
    const [ov, vault] = await Promise.all([api('/api/overview'), api('/api/vault')]);
    S.overview = ov; S.vault = vault; S.couplings = ov.temporal_coupling || [];
    $('mcpToolSelect').innerHTML = ov.mcp_tools.map(t => `<option value="${esc(t.name)}">${esc(t.name)}</option>`).join('');
    $('fileDatalist').innerHTML = ov.nodes.map(n => `<option value="${esc(n.id)}"></option>`).join('');
    // Build file nodes (compact degree-scaled spheres) + central Workspace Index hub node
    const fileNodes = ov.nodes.map(n => ({ ...n, r: Math.max(3.8, Math.min(9.5, 3.8 + Math.sqrt(n.in_degree + n.out_degree) * 0.95 + (n.pagerank || 0) * 14)), x: NaN, y: NaN, vx: 0, vy: 0 }));
    const indexNode = { id: '__index__', label: 'Index', dir: '.', language: 'index', is_index: true, is_test: false, layer: 0, in_degree: fileNodes.length, out_degree: fileNodes.length, pagerank: 1, hotspot_score: 0, symbols: ov.stats.symbols, size: 0, r: 13.5, x: 0, y: 0, vx: 0, vy: 0 };
    const indexEdges = fileNodes
      .filter(n => !n.is_test || (n.in_degree + n.out_degree) === 0)
      .map(n => ({ source: '__index__', target: n.id, kind: 'index', in_cycle: false }));
    S.nodes = [indexNode, ...fileNodes];
    S.edges = [...ov.edges, ...indexEdges];
    S.nodeMap = new Map(S.nodes.map(n => [n.id, n]));
    fillMcpPreset(ov.mcp_tools[0] ? ov.mcp_tools[0].name : 'codelore_map');

    const topHubs = fileNodes.filter(n => !n.is_test).slice().sort((a, b) => b.pagerank - a.pagerank || b.in_degree - a.in_degree).slice(0, 6);
    $('searchQuickRow').innerHTML = '<span>Try:</span>' + topHubs.map(n => { const q = n.label.replace(/\.[^.]+$/, '').replace(/_/g, ' '); return `<a class="wikilink" data-sq="${esc(q)}">${esc(q)}</a>`; }).join('');
    $('searchQuickRow').querySelectorAll('[data-sq]').forEach(a => a.addEventListener('click', () => { $('searchInput').value = a.dataset.sq; runSearch(); }));

    const qp = new URLSearchParams(window.location.search);
    if (qp.get('theme') === 'light') document.documentElement.setAttribute('data-theme', 'light');
    if (qp.get('gear') === '1') $('graphSettings').classList.add('open');
    const reqFile = qp.get('file'), reqSplit = qp.get('split'), reqSel = qp.get('select'), reqView = qp.get('view');

    // Keep Right Dock collapsed on initial full-bleed Global Graph (auto-opens when opening a file!)
    if (!reqFile && (!reqView || reqView === 'graph')) {
      $('rightDock').classList.add('is-collapsed');
      $('resizeRight').classList.add('hidden');
    }

    renderTabBar(); renderLeftDock(); renderPackPicker(); updateStatusBar();
    resizeCanvas(); computeTargetPositions(); fitView();

    if (reqFile && S.nodeMap.has(reqFile)) await openFileTab(reqFile);
    else if (reqSel && S.nodeMap.has(reqSel)) await openFileTab(reqSel, { focusOnly: true });
    if (reqSplit && S.nodeMap.has(reqSplit)) await openFileTab(reqSplit, { inSplit: true });

    const reqLayout = qp.get('layout');
    if (reqLayout && ['constellation', 'layered', 'radial', 'treemap'].includes(reqLayout)) {
      S.layout = reqLayout;
      document.querySelectorAll('[data-layout]').forEach(b => b.classList.toggle('is-active', b.dataset.layout === reqLayout));
      computeTargetPositions(); S.nodes.forEach(n => { if (Number.isFinite(n.tx)) { n.x = n.tx; n.y = n.ty; } }); S.simTicks = 0; fitView();
    }
    const reqOverlay = qp.get('overlay');
    if (reqOverlay) { S.overlay = reqOverlay; $('selOverlay').value = reqOverlay; drawGraph(); }
    if (reqView && VIEW_TITLES[reqView]) openViewTab(reqView);
  }

  $('btnRescan').addEventListener('click', async () => {
    $('btnRescan').textContent = 'Scanning...';
    try {
      const r = await api('/api/rescan', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
      S.health = null; S.wiki = null; S.lastPack = null; S.previewCache.clear();
      await loadOverview(); toast(`Rescanned ${r.total} files in ${r.scan_ms} ms`);
    } finally { $('btnRescan').textContent = 'Rescan'; }
  });

  // Lightweight Live File Watcher Sync (auto-rescans when files change on disk)
  async function pollWorkspace() {
    if (document.hidden || !S.overview) return;
    try {
      const r = await api('/api/poll?debounce=1');
      if (S.revision === null) { S.revision = r.revision; return; }
      if (r.changed && r.revision !== S.revision) {
        S.revision = r.revision;
        S.health = null; S.wiki = null; S.lastPack = null; S.previewCache.clear();
        const prevFile = S.activeFile;
        await loadOverview();
        if (prevFile && S.nodeMap.has(prevFile)) await openFileTab(prevFile, { focusOnly: S.activeTabId !== 'file:' + prevFile });
        $('sbLive').innerHTML = `<span class="live-dot"></span>Synced · ${r.scan_ms}ms`;
        toast(`Live synced ${r.parsed} changed file(s)`);
      }
    } catch (_) {}
  }
  setInterval(pollWorkspace, 2500);

  loadOverview().catch(err => toast('Load error: ' + err.message));
})();
</script>
</body>
</html>
"""
