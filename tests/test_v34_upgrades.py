"""Tests for codelore v3.4.0 upgrades:
- Git-tracked Markdown Lore Vault (.codelore/notes/<path>.md + .codelore/bookmarks.json)
- Transparent migration from legacy .codelore_cache/vault.json
- Stale-lore detection (source_sha mismatch & deleted files + PR review findings)
- CLI ergonomics: --version, codelore search, codelore-mcp entry point (uvx)
- Pure vault naming with backward-compatible export-obsidian aliases
- Official MCP Registry server.json integrity
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from codelore import __version__
from codelore.__main__ import main, main_mcp_entry
from codelore.mcp_server import MCPServer
from codelore.review import review_changes
from codelore.vault import (
    check_lore_staleness,
    get_lore_note,
    list_lore_notes,
    load_vault,
    set_lore_note,
)


def test_git_tracked_markdown_lore_and_staleness(tmp_path: Path) -> None:
    src = tmp_path / "pkg" / "billing.py"
    src.parent.mkdir(parents=True)
    src.write_text("def charge(cents: int) -> int:\n    return cents\n", encoding="utf-8")

    saved = set_lore_note(tmp_path, "pkg/billing.py", "INVARIANT: Always pass integer cents.")
    note_file = tmp_path / ".codelore" / "notes" / "pkg" / "billing.py.md"
    assert note_file.is_file()
    raw = note_file.read_text(encoding="utf-8")
    assert "path: pkg/billing.py" in raw
    assert f"source_sha: {saved['source_sha']}" in raw
    assert "Always pass integer cents." in raw
    assert get_lore_note(tmp_path, "pkg/billing.py") == "INVARIANT: Always pass integer cents."
    assert check_lore_staleness(tmp_path) == []

    # Mutate the source file -> stale-lore detector immediately catches the drift
    src.write_text("def charge(cents: int, fee: int = 0) -> int:\n    return cents + fee\n", encoding="utf-8")
    stale = check_lore_staleness(tmp_path)
    assert len(stale) == 1
    assert stale[0]["path"] == "pkg/billing.py"
    assert stale[0]["reason"] == "modified"
    assert stale[0]["recorded_sha"] != stale[0]["current_sha"]

    # Deleting the note cleans up file & empty subdirectories
    set_lore_note(tmp_path, "pkg/billing.py", "")
    assert not note_file.exists()
    assert get_lore_note(tmp_path, "pkg/billing.py") == ""


def test_legacy_vault_json_auto_migration_and_path_traversal_guard(tmp_path: Path) -> None:
    (tmp_path / "app.py").write_text("def run():\n    return 1\n", encoding="utf-8")
    legacy_dir = tmp_path / ".codelore_cache"
    legacy_dir.mkdir(parents=True)
    (legacy_dir / "vault.json").write_text(
        json.dumps({"bookmarks": ["app.py"], "notes": {"app.py": "Legacy invariant"}}),
        encoding="utf-8",
    )

    loaded = load_vault(tmp_path)
    assert loaded["notes"]["app.py"] == "Legacy invariant"
    assert loaded["bookmarks"] == ["app.py"]
    assert (tmp_path / ".codelore" / "notes" / "app.py.md").is_file()
    assert (tmp_path / ".codelore" / "bookmarks.json").is_file()
    assert not (legacy_dir / "vault.json").exists()

    with pytest.raises(ValueError):
        set_lore_note(tmp_path, "../../etc/passwd", "escape attempt")


def test_review_flags_stale_lore_on_modified_file(tmp_path: Path) -> None:
    def _git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True, text=True)

    _git("init")
    _git("config", "user.email", "dev@example.com")
    _git("config", "user.name", "Dev")
    (tmp_path / "auth.py").write_text("def verify(token: str) -> bool:\n    return bool(token)\n", encoding="utf-8")
    _git("add", ".")
    _git("commit", "-m", "initial")

    set_lore_note(tmp_path, "auth.py", "INVARIANT: Must validate token expiry before returning True.")
    # Edit auth.py without updating its Lore Note
    (tmp_path / "auth.py").write_text(
        "def verify(token: str) -> bool:\n    return len(token) > 3\n",
        encoding="utf-8",
    )

    rep = review_changes(tmp_path)
    categories = {f["category"] for f in rep["findings"]}
    assert "stale_lore" in categories


def test_cli_version_search_and_mcp_entry(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "auth_service.py").write_text(
        "def verify_jwt_signature(token: str) -> bool:\n    return bool(token)\n",
        encoding="utf-8",
    )
    (tmp_path / "utils.py").write_text("def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")

    # --version
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert __version__ in capsys.readouterr().out

    # codelore search
    rc = main(["search", "verify jwt signature", str(tmp_path), "--json"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert data["results"]
    assert data["results"][0]["path"] == "auth_service.py"

    # codelore-mcp entry delegates known subcommands cleanly (uvx codelore-mcp search ...)
    rc2 = main_mcp_entry(["search", "verify jwt signature", str(tmp_path), "--json"])
    assert rc2 == 0
    data2 = json.loads(capsys.readouterr().out)
    assert data2["results"][0]["path"] == "auth_service.py"


def test_export_vault_primary_and_legacy_alias(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "mod.py").write_text("def hello() -> str:\n    return 'hi'\n", encoding="utf-8")
    assert main(["export-vault", str(tmp_path), "-o", str(tmp_path / "v_new"), "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["notes_written"] == 1
    assert (tmp_path / "v_new" / "Home.md").is_file()

    # MCP primary tool name & backward-compatible alias both work
    srv = MCPServer(tmp_path)
    res_new = srv.call_tool("codelore_export_vault", {"output_dir": ".v_mcp_new"})
    assert not res_new["isError"]
    res_old = srv.call_tool("codelore_export_obsidian", {"output_dir": ".v_mcp_old"})
    assert not res_old["isError"]


def test_server_json_manifest_valid_and_synced() -> None:
    root = Path(__file__).resolve().parent.parent
    manifest = json.loads((root / "server.json").read_text(encoding="utf-8"))
    assert manifest["name"] == "io.github.thedarkich/codelore"
    assert manifest["version"] == __version__
    assert manifest["packages"][0]["identifier"] == "codelore-mcp"
    assert manifest["packages"][0]["version"] == __version__
    assert list_lore_notes(root)["storage"] == ".codelore/notes"
