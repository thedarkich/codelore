"""Tests for codelore v2.4 universal integrations, PR gate, JSON Canvas 1.0, and wrap CLI."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from codelore.__main__ import main
from codelore.integrations import (
    SUPPORTED_CLIENTS,
    auto_architecture_canvas,
    build_client_config,
    detect_installed_tools,
    generate_pr_report,
)
from codelore.mcp_server import MCPServer


def test_build_client_config_all_10_clients_and_safe_merge(tmp_path: Path) -> None:
    assert len(SUPPORTED_CLIENTS) == 10

    # Pre-seed an existing .vscode/mcp.json to verify safe merge preserves sibling servers
    vsc_dir = tmp_path / ".vscode"
    vsc_dir.mkdir()
    (vsc_dir / "mcp.json").write_text(
        json.dumps({"servers": {"other": {"type": "stdio", "command": "npx", "args": ["other"]}}}),
        encoding="utf-8",
    )

    for client in SUPPORTED_CLIENTS:
        can_write = client not in ("codex", "zed")
        cfg = build_client_config(tmp_path, client, write=can_write)
        assert cfg["client"] == client
        assert cfg["snippet"]
        if can_write:
            assert cfg["written_path"] and Path(cfg["written_path"]).is_file()

    # Verify VS Code native schema & preserved sibling server
    vsc_data = json.loads((vsc_dir / "mcp.json").read_text(encoding="utf-8"))
    assert "other" in vsc_data["servers"]
    assert vsc_data["servers"]["codelore"]["type"] == "stdio"

    # Verify OpenCode native schema
    oc_data = json.loads((tmp_path / "opencode.json").read_text(encoding="utf-8"))
    assert oc_data["mcp"]["codelore"]["type"] == "local"
    assert oc_data["mcp"]["codelore"]["enabled"] is True

    # Verify Zed context_servers and Codex TOML
    zed_cfg = build_client_config(tmp_path, "zed")
    assert "context_servers" in zed_cfg["snippet"]
    codex_cfg = build_client_config(tmp_path, "codex")
    assert "[mcp_servers.codelore]" in codex_cfg["snippet"]

    # Detect installed / configured workspace tools
    detected = detect_installed_tools(tmp_path)
    det_ids = {d["id"] for d in detected}
    assert {"vscode", "claude", "cursor", "gemini"}.issubset(det_ids)


def test_pr_report_blast_radius_and_ci_gates(tmp_path: Path, capsys) -> None:
    (tmp_path / "auth.py").write_text(
        '"""Auth module."""\ndef check_token(t: str) -> bool:\n    return bool(t)\n',
        encoding="utf-8",
    )
    (tmp_path / "api.py").write_text(
        '"""API handler."""\nfrom auth import check_token\n\ndef serve(t: str) -> int:\n    return 200 if check_token(t) else 401\n',
        encoding="utf-8",
    )
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_api.py").write_text(
        "from api import serve\n\ndef test_serve():\n    assert serve('ok') == 200\n",
        encoding="utf-8",
    )

    if shutil.which("git") is not None:
        subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True)
        subprocess.run(["git", "-C", str(tmp_path), "config", "user.email", "ci@example.com"], check=True)
        subprocess.run(["git", "-C", str(tmp_path), "config", "user.name", "CI"], check=True)
        subprocess.run(["git", "-C", str(tmp_path), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(tmp_path), "commit", "-qm", "init"], check=True)

        # Modify auth.py and add a realistic secret to trigger --fail-on-secrets
        (tmp_path / "auth.py").write_text(
            '"""Auth module."""\nAWS_KEY = "AKIAQWERTY7892MNOPQR"\ndef check_token(t: str) -> bool:\n    return len(t) > 0\n',
            encoding="utf-8",
        )

    rep_pass = generate_pr_report(tmp_path)
    assert rep_pass["ok"] is True
    assert "## codelore PR Intelligence" in rep_pass["markdown"]
    if shutil.which("git") is not None:
        assert "auth.py" in rep_pass["changed_files"]
        assert "tests/test_api.py" in rep_pass["recommended_tests"]

        # Gate must fail when --fail-on-secrets is enabled
        rc_fail = main(["pr-report", str(tmp_path), "--fail-on-secrets", "--json"])
        assert rc_fail == 1
        data = json.loads(capsys.readouterr().out)
        assert data["ok"] is False
        assert data["gate_failures"]

    # MCP tool #15 codelore_pr_report
    srv = MCPServer(tmp_path)
    mcp_res = srv.call_tool("codelore_pr_report", {"format": "json"})
    assert not mcp_res["isError"]
    parsed = json.loads(mcp_res["content"][0]["text"])
    assert "health_score" in parsed


def test_auto_architecture_canvas_schema() -> None:
    skels = {
        "app.py": {"language": "python", "module_doc": "App entry"},
        "core.py": {"language": "python", "module_doc": "Core logic"},
    }
    graph = {"app.py": {"core.py"}, "core.py": set()}
    board = auto_architecture_canvas(skels, graph, {"core.py": 0.8, "app.py": 0.4}, {"app.py": 0, "core.py": 1})
    assert len(board["nodes"]) == 2
    assert len(board["edges"]) == 1
    assert board["nodes"][0]["type"] == "file"
    assert {"fromNode", "toNode", "fromSide", "toSide"}.issubset(board["edges"][0])


def test_wrap_cli_and_setup_detect(tmp_path: Path, capsys) -> None:
    (tmp_path / "hello.py").write_text("def greet():\n    return 'hi'\n", encoding="utf-8")

    # codelore setup detect runs cleanly
    assert main(["setup", "detect", "--workspace", str(tmp_path)]) == 0
    _ = capsys.readouterr()

    # codelore wrap pipes packed XML context into any downstream command via stdin
    rc = main(
        [
            "wrap",
            "--workspace",
            str(tmp_path),
            "--query",
            "greet",
            "--",
            sys.executable,
            "-c",
            "import sys; data = sys.stdin.read(); assert '<codelore_pack' in data and 'greet' in data",
        ]
    )
    assert rc == 0
