"""Universal CLI/editor integrations, PR blast-radius gate, and JSON Canvas 1.0 builder.

Pure Python standard library + codelore core (zero external dependencies):
  * ``SUPPORTED_CLIENTS``   -- 10 AI CLIs & editors (VS Code, Claude, Cursor, Codex,
                               Gemini CLI, Windsurf, Zed, Cline, OpenCode, Antigravity)
  * ``detect_installed_tools`` -- detects local CLIs/editors on PATH & workspace configs
  * ``build_client_config`` -- generates or safely merges native MCP config files
  * ``generate_pr_report``  -- GitHub Actions PR blast-radius + health + secret gate
  * ``auto_architecture_canvas`` -- generates an Obsidian JSON Canvas 1.0 architecture board
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from .diagnostics import architecture_health, build_deep_wiki
from .router import CodeloreRouter, _is_test_path
from .symbol_index import SymbolIndex

SUPPORTED_CLIENTS: tuple[str, ...] = (
    "vscode",
    "claude",
    "cursor",
    "codex",
    "gemini",
    "windsurf",
    "zed",
    "cline",
    "opencode",
    "antigravity",
)

_DETECT_BINARIES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("vscode", "VS Code", ("code", "code-insiders")),
    ("cursor", "Cursor", ("cursor",)),
    ("claude", "Claude Code", ("claude",)),
    ("codex", "Codex CLI", ("codex",)),
    ("gemini", "Gemini CLI", ("gemini",)),
    ("zed", "Zed", ("zed",)),
    ("windsurf", "Windsurf", ("windsurf",)),
    ("opencode", "OpenCode", ("opencode",)),
    ("aider", "Aider", ("aider",)),
    ("ollama", "Ollama", ("ollama",)),
)


def detect_installed_tools(workspace: str | Path) -> list[dict[str, Any]]:
    """Detect AI coding CLIs and editors available on PATH or configured in workspace."""
    ws = Path(workspace).resolve()
    config_hints: dict[str, Path] = {
        "vscode": ws / ".vscode" / "mcp.json",
        "claude": ws / ".mcp.json",
        "cursor": ws / ".cursor" / "mcp.json",
        "gemini": ws / ".gemini" / "settings.json",
    }
    found: list[dict[str, Any]] = []
    for key, label, bins in _DETECT_BINARIES:
        exe = next((shutil.which(b) for b in bins if shutil.which(b)), None)
        cfg_path = config_hints.get(key)
        configured = bool(cfg_path and cfg_path.is_file())
        if exe or configured:
            found.append(
                {
                    "id": key,
                    "name": label,
                    "binary": exe or "",
                    "configured": configured,
                    "setup_cmd": f"codelore setup {key} --write"
                    if key in ("vscode", "claude", "cursor", "gemini")
                    else (f"codelore setup {key}" if key in SUPPORTED_CLIENTS else "codelore pack . | " + key),
                }
            )
    return found


def build_client_config(
    workspace: str | Path,
    client: str,
    *,
    use_python: bool = False,
    write: bool = False,
    toolset: str = "full",
) -> dict[str, Any]:
    """Generate (and optionally merge/write) native MCP config for any supported client."""
    ws = Path(workspace).resolve()
    ws_str = str(ws)
    key = client.strip().lower()
    if key not in SUPPORTED_CLIENTS:
        raise ValueError(f"unsupported client {client!r}; expected one of {', '.join(SUPPORTED_CLIENTS)}")
    ts_mode = (toolset or "full").strip().lower()
    if ts_mode not in ("core", "full"):
        raise ValueError(f"unsupported toolset {toolset!r}; expected 'core' or 'full'")

    command = sys.executable if use_python else "codelore"
    cmd_args = ["-m", "codelore", "mcp", ws_str] if use_python else ["mcp", ws_str]
    if ts_mode == "core":
        cmd_args.extend(["--toolset", "core"])
    entry: dict[str, Any] = {"command": command, "args": cmd_args}

    # Client-specific envelope format & workspace config path
    target_file: Path | None = None
    top_key = "mcpServers"
    snippet_obj: dict[str, Any]
    format_kind = "json"
    snippet_text = ""

    if key == "vscode":
        # VS Code native .vscode/mcp.json uses top-level "servers" + "type": "stdio"
        top_key = "servers"
        entry = {"type": "stdio", "command": command, "args": cmd_args}
        snippet_obj = {"servers": {"codelore": entry}}
        target_file = ws / ".vscode" / "mcp.json"
        snippet_text = json.dumps(snippet_obj, indent=2)
    elif key == "cursor":
        snippet_obj = {"mcpServers": {"codelore": entry}}
        target_file = ws / ".cursor" / "mcp.json"
        snippet_text = json.dumps(snippet_obj, indent=2)
    elif key == "gemini":
        snippet_obj = {"mcpServers": {"codelore": entry}}
        target_file = ws / ".gemini" / "settings.json"
        snippet_text = json.dumps(snippet_obj, indent=2)
    elif key == "codex":
        format_kind = "toml"
        args_toml = ", ".join(json.dumps(a) for a in cmd_args)
        snippet_text = f"[mcp_servers.codelore]\ncommand = {json.dumps(command)}\nargs = [{args_toml}]\n"
        snippet_obj = {"mcp_servers": {"codelore": entry}}
    elif key == "zed":
        top_key = "context_servers"
        zed_entry = {"command": {"path": command, "args": cmd_args}}
        snippet_obj = {"context_servers": {"codelore": zed_entry}}
        entry = zed_entry
        snippet_text = json.dumps(snippet_obj, indent=2)
    elif key == "opencode":
        top_key = "mcp"
        oc_entry = {"type": "local", "command": [command, *cmd_args], "enabled": True}
        snippet_obj = {"mcp": {"codelore": oc_entry}}
        entry = oc_entry
        target_file = ws / "opencode.json"
        snippet_text = json.dumps(snippet_obj, indent=2)
    else:
        # claude, windsurf, cline, antigravity
        snippet_obj = {"mcpServers": {"codelore": entry}}
        target_file = ws / ".mcp.json"
        snippet_text = json.dumps(snippet_obj, indent=2)

    cli_cmd = f'claude mcp add codelore -- "{command}" ' + " ".join(f'"{a}"' for a in cmd_args)
    args_toml = ", ".join(json.dumps(a) for a in cmd_args)
    toml_text = f"[mcp_servers.codelore]\ncommand = {json.dumps(command)}\nargs = [{args_toml}]\n"

    written_path = ""
    if write:
        if target_file is None:
            raise ValueError(f"--write is not supported for {key!r}; paste the printed snippet into its config file")
        existing: dict[str, Any] = {}
        if target_file.is_file():
            try:
                loaded = json.loads(target_file.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    existing = loaded
            except (OSError, json.JSONDecodeError):
                existing = {}
        container = existing.get(top_key)
        if not isinstance(container, dict):
            container = {}
            existing[top_key] = container
        container["codelore"] = entry
        target_file.parent.mkdir(parents=True, exist_ok=True)
        target_file.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")
        written_path = str(target_file)

    return {
        "client": key,
        "format": format_kind,
        "use_python": use_python,
        "command": command,
        "args": cmd_args,
        "snippet": snippet_text,
        "json": json.dumps(snippet_obj, indent=2),
        "toml": toml_text,
        "claude_cli": cli_cmd,
        "target_file": str(target_file) if target_file else "",
        "written_path": written_path,
    }


def generate_pr_report(
    workspace: str | Path,
    *,
    base_ref: str = "",
    fail_on_secrets: bool = False,
    fail_on_cycles: bool = False,
    min_health: int = 0,
) -> dict[str, Any]:
    """Generate a CI-ready PR Blast-Radius, Health & Secret Gate report + Markdown comment."""
    ws = Path(workspace).resolve()
    router = CodeloreRouter(ws, enable_embeddings=False)
    router.ast.scan()
    skels = router.ast.all_skeletons()
    graph = router._build_import_graph(skels)
    idx = SymbolIndex.from_skeletons(skels)
    ref_graph = idx.reference_graph()
    pr = router._graph_scores(skels, dict.fromkeys(skels, 1.0)) if any(graph.values()) else {}
    health = architecture_health(ws, skels, graph, ref_graph=ref_graph, pagerank=pr, include_secrets=True)

    changed: set[str] = set()
    git_available = shutil.which("git") is not None
    if git_available:
        cmds = (
            [["git", "-C", str(ws), "diff", "--name-only", base_ref]]
            if base_ref.strip()
            else [
                ["git", "-C", str(ws), "diff", "--name-only"],
                ["git", "-C", str(ws), "diff", "--cached", "--name-only"],
            ]
        )
        for cmd in cmds:
            try:
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
                if proc.returncode == 0:
                    changed.update(ln.strip().replace("\\", "/") for ln in proc.stdout.splitlines() if ln.strip())
            except (OSError, subprocess.SubprocessError):
                continue

    impacts: list[dict[str, Any]] = []
    all_tests: set[str] = set()
    all_deps: set[str] = set()
    for rel in sorted(changed):
        if rel not in skels:
            continue
        imp = idx.impact_analysis(rel, graph, max_depth=3)
        all_tests.update(imp["affected_tests"])
        all_deps.update(imp["direct_dependents"])
        impacts.append(
            {
                "path": rel,
                "risk": imp["risk_level"],
                "direct": len(imp["direct_dependents"]),
                "transitive": len(imp["transitive_dependents"]),
                "tests": len(imp["affected_tests"]),
            }
        )

    gate_failures: list[str] = []
    if fail_on_secrets and health["secrets"]:
        gate_failures.append(f"{len(health['secrets'])} potential hardcoded secret(s) detected")
    if fail_on_cycles and health["cycles"]:
        gate_failures.append(f"{len(health['cycles'])} circular dependency cycle(s) detected")
    if min_health > 0 and int(health["score"]) < min_health:
        gate_failures.append(f"health score {health['score']} is below minimum {min_health}")

    rec_tests = sorted(all_tests)
    pytest_cmd = f"pytest {' '.join(rec_tests)}" if rec_tests else ""

    # Build clean GitHub PR Markdown comment
    status_badge = "PASS" if not gate_failures else "GATE FAILED"
    lines = [
        f"## codelore PR Intelligence -- `{status_badge}`",
        "",
        f"**Architecture Health:** `{health['score']}/100` (Grade `{health['grade']}`) | "
        f"**Cycles:** `{health['summary']['cycles']}` | "
        f"**Secrets:** `{health['summary']['secrets']}` | "
        f"**Changed Indexed Files:** `{len(impacts)}`",
        "",
    ]
    if impacts:
        lines.extend(
            [
                "### Blast Radius",
                "",
                "| Changed File | Risk | Direct Deps | Transitive | Affected Tests |",
                "| --- | :---: | ---: | ---: | ---: |",
            ]
        )
        for row in impacts:
            lines.append(
                f"| `{row['path']}` | **{row['risk']}** | {row['direct']} | {row['transitive']} | {row['tests']} |"
            )
        lines.append("")
    else:
        lines.append("_No indexed source files changed in this diff._\n")

    if pytest_cmd:
        lines.extend(["### Minimal Verification Command", "", "```bash", pytest_cmd, "```", ""])

    if gate_failures:
        lines.append("### Gate Failures")
        for gf in gate_failures:
            lines.append(f"- {gf}")
        lines.append("")

    return {
        "ok": not gate_failures,
        "base_ref": base_ref or "working-tree",
        "health_score": health["score"],
        "health_grade": health["grade"],
        "cycles": len(health["cycles"]),
        "secrets": len(health["secrets"]),
        "changed_files": sorted(changed),
        "impacts": impacts,
        "direct_dependents": sorted(all_deps - changed),
        "recommended_tests": rec_tests,
        "pytest_cmd": pytest_cmd,
        "gate_failures": gate_failures,
        "markdown": "\n".join(lines),
    }


def auto_architecture_canvas(
    skeletons: dict[str, dict[str, Any]],
    import_graph: dict[str, set[str]],
    pagerank: dict[str, float],
    layers: dict[str, int],
    *,
    max_nodes: int = 12,
) -> dict[str, Any]:
    """Generate an Obsidian JSON Canvas 1.0 compatible architecture board."""
    prod = [p for p in skeletons if not _is_test_path(p)]
    ranked = sorted(
        prod or list(skeletons),
        key=lambda p: (-pagerank.get(p, 0.0), -len(import_graph.get(p, ())), p),
    )[:max_nodes]
    ranked_set = set(ranked)

    # Place nodes cleanly in up to 3 compact architectural columns with subtle Group frames
    sorted_layers = sorted({int(layers.get(p, 0)) for p in ranked})
    max_cols = min(3, max(1, len(sorted_layers)))
    col_buckets: dict[int, list[str]] = {}
    for p in ranked:
        lyr = int(layers.get(p, 0))
        idx_pos = sorted_layers.index(lyr)
        col = min(max_cols - 1, (idx_pos * max_cols) // max(1, len(sorted_layers)))
        col_buckets.setdefault(col, []).append(p)

    col_names = ["Entrypoints & Surface", "Orchestration & Analysis", "Core Engines & Data"]
    nodes: list[dict[str, Any]] = []
    id_map: dict[str, str] = {}
    pos_map: dict[str, tuple[int, int]] = {}
    col_x = 44
    for col in sorted(col_buckets):
        items = col_buckets[col]
        # Subtle architectural group frame behind each column (JSON Canvas 1.0 `group`)
        grp_h = 56 + len(items) * 130
        if len(col_buckets) > 1 and len(items) >= 2:
            nodes.append(
                {
                    "id": f"grp_{col + 1}",
                    "type": "group",
                    "label": col_names[col] if col < len(col_names) else f"Tier Group {col + 1}",
                    "x": col_x - 20,
                    "y": 14,
                    "width": 284,
                    "height": grp_h,
                }
            )
        row_y = 58
        for rel in items:
            nid = f"file_{len(id_map) + 1}"
            id_map[rel] = nid
            pos_map[rel] = (col_x, row_y)
            sk = skeletons[rel]
            doc = str(sk.get("module_doc") or "").strip().splitlines()
            nodes.append(
                {
                    "id": nid,
                    "type": "file",
                    "file": rel,
                    "x": col_x,
                    "y": row_y,
                    "width": 244,
                    "height": 106,
                    "label": rel.rsplit("/", 1)[-1],
                    "subtitle": doc[0][:84] if doc else str(sk.get("language") or "code"),
                }
            )
            row_y += 130
        col_x += 344

    edges: list[dict[str, Any]] = []
    for src in ranked:
        sx, sy = pos_map[src]
        for dst in sorted(import_graph.get(src, ())):
            if dst in ranked_set and src != dst:
                dx, dy = pos_map[dst]
                if sx == dx:
                    from_side, to_side = ("bottom", "top") if sy < dy else ("top", "bottom")
                elif sx < dx:
                    from_side, to_side = "right", "left"
                else:
                    from_side, to_side = "left", "right"
                edges.append(
                    {
                        "id": f"e_{len(edges) + 1}",
                        "fromNode": id_map[src],
                        "toNode": id_map[dst],
                        "fromSide": from_side,
                        "toSide": to_side,
                    }
                )

    return {"nodes": nodes, "edges": edges}


PR_WORKFLOW_TEMPLATE = """name: codelore PR Intelligence

on:
  pull_request:
    branches: [main, master]

jobs:
  codelore-review:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Install codelore
        run: pip install codelore
      - name: Run PR Blast-Radius, Health & Review Gate
        run: |
          codelore review . --base origin/${{ github.base_ref }} -o codelore-review.md
          cat codelore-review.md >> "$GITHUB_STEP_SUMMARY"
          codelore pr-report . --base origin/${{ github.base_ref }} --fail-on-secrets -o codelore-pr.md
          cat codelore-pr.md >> "$GITHUB_STEP_SUMMARY"
"""


def install_github_pr_workflow(workspace: str | Path, *, overwrite: bool = False) -> Path:
    """Write ``.github/workflows/codelore-pr.yml`` inside ``workspace``."""
    ws = Path(workspace).resolve()
    target = ws / ".github" / "workflows" / "codelore-pr.yml"
    if target.is_file() and not overwrite:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(PR_WORKFLOW_TEMPLATE, encoding="utf-8")
    return target


def _obsidian_note_rel(relpath: str) -> str:
    """Map a workspace source path to a clean relative .md path inside the Obsidian vault."""
    clean = relpath.strip().replace("\\", "/").lstrip("/")
    return f"Files/{clean}.md"


def _obsidian_wikilink(relpath: str) -> str:
    note = _obsidian_note_rel(relpath)[:-3]  # strip .md for clean Obsidian wikilink
    label = relpath.rsplit("/", 1)[-1]
    return f"[[{note}|{label}]]"


def export_obsidian_vault(workspace: str | Path, output_dir: str | Path) -> dict[str, Any]:
    """Export an entire repository as a native Obsidian Vault (.md notes + YAML + .canvas).

    Opening the exported folder in Obsidian Desktop gives instant Graph View,
    Properties/Bases tables, Backlinks, Lore Notes, and JSON Canvas 1.0 whiteboard.
    """
    ws = Path(workspace).resolve()
    out = Path(output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)

    router = CodeloreRouter(ws, enable_embeddings=False)
    router.ast.scan()
    skels = router.ast.all_skeletons()
    graph = router._build_import_graph(skels)
    idx = SymbolIndex.from_skeletons(skels)
    ref_graph = idx.reference_graph()
    pr = router._graph_scores(skels, dict.fromkeys(skels, 1.0)) if any(graph.values()) else {}
    health = architecture_health(ws, skels, graph, ref_graph=ref_graph, pagerank=pr, include_secrets=False)
    wiki = build_deep_wiki(ws, skels, graph, idx, pagerank=pr, health=health)

    # Load any existing codelore Lore Notes & Bookmarks from .codelore_cache/vault.json
    vault_notes: dict[str, str] = {}
    vault_bookmarks: set[str] = set()
    vault_file = ws / ".codelore_cache" / "vault.json"
    if vault_file.is_file():
        try:
            vdata = json.loads(vault_file.read_text(encoding="utf-8"))
            if isinstance(vdata, dict):
                vault_notes = {str(k): str(v) for k, v in (vdata.get("notes") or {}).items()}
                vault_bookmarks = {str(x) for x in (vdata.get("bookmarks") or [])}
        except (OSError, json.JSONDecodeError):
            pass

    layers = health.get("layers", {})
    hotspot_map = {h["path"]: h for h in health.get("hotspots", [])}
    rev_graph: dict[str, set[str]] = {p: set() for p in skels}
    for src, dsts in graph.items():
        for dst in dsts:
            if dst in rev_graph:
                rev_graph[dst].add(src)

    # 1. Write per-file Markdown notes with authentic Obsidian YAML Properties & [[wikilinks]]
    notes_written = 0
    for rel in sorted(skels):
        sk = skels[rel]
        lang = str(sk.get("language") or "code")
        lyr = int(layers.get(rel, 0))
        hs = hotspot_map.get(rel, {})
        hs_score = hs.get("score", 0)
        outgoing = sorted(graph.get(rel, ()))
        incoming = sorted(rev_graph.get(rel, ()))
        tags = ["codelore", lang]
        if _is_test_path(rel):
            tags.append("tests")
        if hs_score >= 55:
            tags.append("hotspot")
        if rel in vault_bookmarks:
            tags.append("bookmarked")
        if rel in vault_notes:
            tags.append("noted")

        syms = [s for s in idx.by_path.get(rel, ()) if s.kind not in ("variable", "key")]
        doc = str(sk.get("module_doc") or "").strip()
        line_count = int(sk.get("lines") or 0)
        if not line_count:
            try:
                line_count = (ws / rel).read_bytes().count(b"\n") + 1
            except OSError:
                line_count = 0

        lines = [
            "---",
            f"path: {json.dumps(rel)}",
            f"language: {lang}",
            f"layer: {lyr}",
            f"lines: {line_count}",
            f"symbols: {len(syms)}",
            f"backlinks: {len(incoming)}",
            f"outgoing: {len(outgoing)}",
            f"hotspot_score: {hs_score}",
            f"bookmarked: {'true' if rel in vault_bookmarks else 'false'}",
            "tags:",
            *[f"  - {t}" for t in tags],
            "---",
            "",
            f"# {rel.rsplit('/', 1)[-1]}",
            "",
        ]
        if doc:
            lines.extend([doc, ""])
        if rel in vault_notes and vault_notes[rel].strip():
            lines.extend(["## Lore Note", "", vault_notes[rel].strip(), ""])

        if syms:
            lines.extend(["## Public Symbols", "", "| Symbol | Kind | Line |", "| --- | --- | ---: |"])
            for s in syms[:30]:
                lines.append(f"| `{s.qualname}` | {s.kind} | {s.lineno} |")
            lines.append("")

        if outgoing:
            lines.extend(["## Outgoing Imports", ""])
            for dst in outgoing:
                lines.append(f"- {_obsidian_wikilink(dst)}")
            lines.append("")

        if incoming:
            lines.extend(["## Backlinks (Imported By)", ""])
            for src in incoming:
                lines.append(f"- {_obsidian_wikilink(src)}")
            lines.append("")

        note_path = out / _obsidian_note_rel(rel)
        note_path.parent.mkdir(parents=True, exist_ok=True)
        note_path.write_text("\n".join(lines), encoding="utf-8")
        notes_written += 1

    # 2. Write Architecture.canvas (standard JSON Canvas 1.0 linked to exported .md notes!)
    board = auto_architecture_canvas(skels, graph, pr, layers, max_nodes=12)
    obsidian_canvas = {
        "nodes": [
            {
                "id": n["id"],
                "type": "file",
                "file": _obsidian_note_rel(n["file"]),
                "x": n["x"],
                "y": n["y"],
                "width": n["width"],
                "height": n["height"],
            }
            for n in board["nodes"]
            if n.get("type") == "file"
        ],
        "edges": board["edges"],
    }
    canvas_path = out / "Architecture.canvas"
    canvas_path.write_text(json.dumps(obsidian_canvas, indent=2) + "\n", encoding="utf-8")

    # 3. Write Home.md Map of Content (MOC)
    home_lines = [
        "---",
        f"workspace: {json.dumps(ws.name)}",
        f"health_score: {health['score']}",
        f"health_grade: {health['grade']}",
        f"files: {notes_written}",
        "tags:",
        "  - codelore",
        "  - moc",
        "---",
        "",
        f"# {ws.name} -- Codebase Vault",
        "",
        "> Generated deterministically by **codelore**. Open [[Architecture.canvas]] for the spatial board, or press `Ctrl+G` in Obsidian for the full dependency Graph View.",
        "",
        f"**Health:** `{health['score']}/100 ({health['grade']})` | **Files:** `{notes_written}` | **Cycles:** `{health['summary']['cycles']}`",
        "",
        "## Start Reading Here",
        "",
    ]
    for st in wiki.get("reading_path", []):
        home_lines.append(
            f"{st['step']}. {_obsidian_wikilink(st['path'])} ({st['role']}, {st['dependents']} backlinks) -- {st['summary']}"
        )
    home_lines.extend(
        [
            "",
            "## Architecture Diagram",
            "",
            "```mermaid",
            health["architecture"]["mermaid"],
            "```",
            "",
        ]
    )
    home_path = out / "Home.md"
    home_path.write_text("\n".join(home_lines), encoding="utf-8")

    return {
        "output_dir": str(out),
        "notes_written": notes_written,
        "home_path": str(home_path),
        "canvas_path": str(canvas_path),
        "health_score": health["score"],
    }


def install_git_hooks(
    workspace: str | Path,
    *,
    hook: str = "pre-push",
    strict: bool = False,
    force: bool = False,
) -> Path:
    """Install a local Git ``pre-push`` or ``pre-commit`` hook running ``codelore review``."""
    import contextlib
    import stat

    ws = Path(workspace).resolve()
    hook_name = hook.strip().lower()
    if hook_name not in ("pre-commit", "pre-push"):
        raise ValueError(f"unsupported hook {hook!r}; expected 'pre-commit' or 'pre-push'")
    git_dir = ws / ".git"
    if not git_dir.is_dir():
        raise ValueError(f"not a git repository: {ws}")
    hooks_dir = git_dir / "hooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)
    target = hooks_dir / hook_name
    if target.exists() and not force:
        raise FileExistsError(f"{target} already exists (pass --force to overwrite)")
    strict_flag = " --strict" if strict else ""
    script = (
        "#!/bin/sh\n"
        "# Installed by codelore install-hooks (zero-LLM deterministic pre-PR guard)\n"
        "if command -v codelore >/dev/null 2>&1; then\n"
        f"  codelore review .{strict_flag}\n"
        "else\n"
        f"  python3 -m codelore review .{strict_flag}\n"
        "fi\n"
    )
    target.write_text(script, encoding="utf-8", newline="\n")
    with contextlib.suppress(OSError):
        mode = target.stat().st_mode
        target.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return target


def export_standalone_report(
    workspace: str | Path,
    output_file: str | Path | None = None,
) -> dict[str, Any]:
    """Export a single-file, zero-dependency interactive HTML architecture & health report."""
    import html as html_mod

    from .vault import load_vault

    ws = Path(workspace).resolve()
    out_path = Path(output_file).resolve() if output_file else (ws / "codelore-report.html")
    router = CodeloreRouter(ws, enable_embeddings=False)
    router.ast.scan(force=False)
    skels = router.ast.all_skeletons()
    graph = router._build_import_graph(skels)
    idx = SymbolIndex.from_skeletons(skels)
    ref_graph = idx.reference_graph()
    combined: dict[str, set[str]] = {p: set(graph.get(p, ())) for p in skels}
    for s, ds in ref_graph.items():
        if s in combined:
            combined[s].update(d for d in ds if d in combined and d != s)
    pr = router._graph_scores(skels, dict.fromkeys(skels, 1.0)) if any(combined.values()) else {}
    health = architecture_health(ws, skels, graph, ref_graph=ref_graph, pagerank=pr, include_secrets=True)
    vault = load_vault(ws)
    notes: dict[str, str] = vault.get("notes") or {}

    in_deg: dict[str, int] = dict.fromkeys(skels, 0)
    for dsts in combined.values():
        for dst in dsts:
            if dst in in_deg:
                in_deg[dst] += 1

    hotspot_map = {h["path"]: h for h in health.get("hotspots", [])}
    rows_data = [
        {
            "path": p,
            "lang": str(skels[p].get("language") or "code"),
            "layer": int(health.get("layers", {}).get(p, 0)),
            "in_deg": in_deg.get(p, 0),
            "out_deg": len(combined.get(p, ())),
            "hotspot": float((hotspot_map.get(p) or {}).get("score", 0.0)),
            "note": notes.get(p, "")[:160],
        }
        for p in sorted(skels)
    ]
    title = html_mod.escape(ws.name)
    score = int(health["score"])
    grade = html_mod.escape(str(health["grade"]))
    mermaid = html_mod.escape(str(health["architecture"]["mermaid"]))
    rows_json = json.dumps(rows_data, ensure_ascii=False).replace("</", "<\\/")

    doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>{title} -- codelore Architecture Report</title>
<style>
  body{{margin:0;background:#0b0e14;color:#e2e8f0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;line-height:1.55}}
  .wrap{{max-width:1080px;margin:0 auto;padding:36px 24px 64px}}
  h1{{font-size:28px;margin:0 0 6px;letter-spacing:-.02em}}
  .sub{{color:#94a3b8;font-size:14px;margin:0 0 24px}}
  .grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin-bottom:24px}}
  .card{{background:#131822;border:1px solid #222a38;border-radius:10px;padding:14px 16px}}
  .cv{{font-size:24px;font-weight:700;color:#38bdf8;font-family:ui-monospace,monospace}}
  .ck{{font-size:12px;color:#94a3b8;margin-top:2px}}
  input{{width:100%;max-width:360px;padding:8px 12px;background:#131822;color:#e2e8f0;border:1px solid #263042;border-radius:8px;font-size:13px;margin-bottom:12px}}
  table{{width:100%;border-collapse:collapse;font-size:13px}}
  th,td{{text-align:left;padding:8px 10px;border-bottom:1px solid #1e2533}}
  th{{color:#94a3b8;font-size:11.5px;text-transform:uppercase;letter-spacing:.04em}}
  .mono{{font-family:ui-monospace,monospace;font-size:12px}}
  pre{{background:#11151e;border:1px solid #222a38;border-radius:8px;padding:14px;overflow:auto;font-size:12px;color:#cbd5e1}}
</style>
</head>
<body>
<div class="wrap">
  <h1>{title} — Architecture &amp; Health Report</h1>
  <p class="sub">Generated deterministically by <strong>codelore</strong> (zero-dependency standalone HTML report).</p>
  <div class="grid">
    <div class="card"><div class="cv">{score}/100 ({grade})</div><div class="ck">Architecture Health</div></div>
    <div class="card"><div class="cv">{len(skels)}</div><div class="ck">Indexed Files</div></div>
    <div class="card"><div class="cv">{health['summary']['cycles']}</div><div class="ck">Circular Deps</div></div>
    <div class="card"><div class="cv">{health['summary']['secrets']}</div><div class="ck">Secret Findings</div></div>
    <div class="card"><div class="cv">{len(notes)}</div><div class="ck">Shared Lore Notes</div></div>
  </div>
  <h2>Module Inventory</h2>
  <input id="q" placeholder="Filter files, language, or lore notes..." />
  <table><thead><tr><th>File</th><th>Lang</th><th>Tier</th><th>Backlinks</th><th>Imports</th><th>Hotspot</th><th>Lore Note</th></tr></thead><tbody id="tb"></tbody></table>
  <h2 style="margin-top:28px">Mermaid Architecture Map</h2>
  <pre>{mermaid}</pre>
</div>
<script>
const ROWS = {rows_json};
const tb = document.getElementById('tb'), inp = document.getElementById('q');
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c]));
function render(f) {{
  const q = (f || '').trim().toLowerCase();
  const list = ROWS.filter(r => !q || r.path.toLowerCase().includes(q) || r.lang.toLowerCase().includes(q) || r.note.toLowerCase().includes(q));
  tb.innerHTML = list.map(r => `<tr><td class="mono">${{esc(r.path)}}</td><td>${{esc(r.lang)}}</td><td>L${{r.layer}}</td><td>${{r.in_deg}}</td><td>${{r.out_deg}}</td><td>${{r.hotspot}}</td><td>${{esc(r.note)}}</td></tr>`).join('');
}}
inp.addEventListener('input', () => render(inp.value));
render('');
</script>
</body>
</html>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(doc, encoding="utf-8")
    return {
        "output_file": str(out_path),
        "files": len(skels),
        "health_score": score,
        "health_grade": str(health["grade"]),
        "bytes": len(doc.encode("utf-8")),
    }
