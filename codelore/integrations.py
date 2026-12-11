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

from .diagnostics import architecture_health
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
) -> dict[str, Any]:
    """Generate (and optionally merge/write) native MCP config for any supported client."""
    ws = Path(workspace).resolve()
    ws_str = str(ws)
    key = client.strip().lower()
    if key not in SUPPORTED_CLIENTS:
        raise ValueError(f"unsupported client {client!r}; expected one of {', '.join(SUPPORTED_CLIENTS)}")

    command = sys.executable if use_python else "codelore"
    cmd_args = ["-m", "codelore", "mcp", ws_str] if use_python else ["mcp", ws_str]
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

    # Place nodes cleanly in up to 3 compact architectural columns for crisp readability
    sorted_layers = sorted({int(layers.get(p, 0)) for p in ranked})
    max_cols = min(3, max(1, len(sorted_layers)))
    col_buckets: dict[int, list[str]] = {}
    for p in ranked:
        lyr = int(layers.get(p, 0))
        idx_pos = sorted_layers.index(lyr)
        col = min(max_cols - 1, (idx_pos * max_cols) // max(1, len(sorted_layers)))
        col_buckets.setdefault(col, []).append(p)

    nodes: list[dict[str, Any]] = []
    id_map: dict[str, str] = {}
    col_x = 40
    for col in sorted(col_buckets):
        row_y = 40
        for rel in col_buckets[col]:
            nid = f"file_{len(nodes) + 1}"
            id_map[rel] = nid
            sk = skeletons[rel]
            doc = str(sk.get("module_doc") or "").strip().splitlines()
            nodes.append(
                {
                    "id": nid,
                    "type": "file",
                    "file": rel,
                    "x": col_x,
                    "y": row_y,
                    "width": 236,
                    "height": 100,
                    "label": rel.rsplit("/", 1)[-1],
                    "subtitle": doc[0][:84] if doc else str(sk.get("language") or "code"),
                }
            )
            row_y += 126
        col_x += 310

    edges: list[dict[str, Any]] = []
    for src in ranked:
        for dst in sorted(import_graph.get(src, ())):
            if dst in ranked_set and src != dst:
                edges.append(
                    {
                        "id": f"e_{len(edges) + 1}",
                        "fromNode": id_map[src],
                        "toNode": id_map[dst],
                        "fromSide": "right",
                        "toSide": "left",
                    }
                )

    return {"nodes": nodes, "edges": edges}
