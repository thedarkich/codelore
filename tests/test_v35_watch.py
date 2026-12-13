"""Tests for codelore v3.5.0 standalone file watcher (`codelore watch`)."""
from __future__ import annotations

import threading
import time
from pathlib import Path

from codelore.__main__ import main, main_mcp_entry
from codelore.ast_engine import ASTEngine, watch_workspace


def test_watch_workspace_detects_add_modify_and_delete(tmp_path: Path) -> None:
    app = tmp_path / "app.py"
    app.write_text("def greet() -> str:\n    return 'hi'\n", encoding="utf-8")

    events: list[dict[str, object]] = []

    def _mutate() -> None:
        time.sleep(0.08)
        (tmp_path / "extra.py").write_text("def added_fn() -> int:\n    return 42\n", encoding="utf-8")
        time.sleep(0.12)
        app.write_text("def greet(name: str) -> str:\n    return f'hi {name}'\n", encoding="utf-8")
        time.sleep(0.12)
        (tmp_path / "extra.py").unlink()

    t = threading.Thread(target=_mutate, daemon=True)
    t.start()
    summary = watch_workspace(
        tmp_path,
        interval=0.05,
        max_cycles=12,
        on_change=events.append,
        quiet=True,
    )
    t.join(timeout=5)

    assert summary["cycles"] == 12
    assert summary["updates"] >= 2
    assert events

    # Verify final SQLite WAL index reflects the updated app.py and pruned extra.py
    skels = ASTEngine(tmp_path).all_skeletons()
    assert "app.py" in skels
    assert "extra.py" not in skels


def test_cli_watch_bounded_and_mcp_entry_alias(tmp_path: Path) -> None:
    (tmp_path / "mod.py").write_text("def ping() -> int:\n    return 1\n", encoding="utf-8")
    assert main(["watch", str(tmp_path), "--interval", "0.02", "--max-cycles", "2", "--quiet"]) == 0
    assert main_mcp_entry(["watch", str(tmp_path), "--interval", "0.02", "--max-cycles", "1", "--quiet"]) == 0
