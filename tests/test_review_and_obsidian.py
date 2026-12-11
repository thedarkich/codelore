"""Tests for codelore v2.5 deterministic PR reviewer, native Obsidian vault exporter, and install-ci."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from codelore.__main__ import main
from codelore.integrations import export_obsidian_vault, install_github_pr_workflow
from codelore.mcp_server import MCPServer
from codelore.review import review_changes


def test_deterministic_review_catches_secret_api_callers_and_missing_cochange(
    tmp_path: Path, capsys
) -> None:
    (tmp_path / "billing.py").write_text(
        '"""Billing core."""\ndef charge_card(amount: int) -> int:\n    return amount\n',
        encoding="utf-8",
    )
    (tmp_path / "receipt.py").write_text(
        '"""Receipt formatter."""\ndef format_receipt(amount: int) -> str:\n    return f"${amount}"\n',
        encoding="utf-8",
    )
    (tmp_path / "checkout.py").write_text(
        '"""Checkout service."""\nfrom billing import charge_card\n\ndef run_checkout(n: int) -> int:\n    return charge_card(n)\n',
        encoding="utf-8",
    )
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_checkout.py").write_text(
        "from checkout import run_checkout\n\ndef test_ok():\n    assert run_checkout(5) == 5\n",
        encoding="utf-8",
    )

    if shutil.which("git") is None:
        rep = review_changes(tmp_path)
        assert rep["verdict"] == "APPROVE"
        return

    def _git(*args: str) -> None:
        subprocess.run(
            ["git", "-C", str(tmp_path), *args],
            capture_output=True,
            text=True,
            check=True,
        )

    _git("init")
    _git("config", "user.email", "lead@example.com")
    _git("config", "user.name", "Lead Dev")

    # Build 3 co-changed commits between billing.py and receipt.py so temporal coupling = 100%
    for i in range(3):
        (tmp_path / "billing.py").write_text(
            f'"""Billing v{i}."""\ndef charge_card(amount: int) -> int:\n    return amount + {i}\n',
            encoding="utf-8",
        )
        (tmp_path / "receipt.py").write_text(
            f'"""Receipt v{i}."""\ndef format_receipt(amount: int) -> str:\n    return f"v{i}:${{amount}}"\n',
            encoding="utf-8",
        )
        _git("add", "-A")
        _git("commit", "-m", f"update billing and receipt {i}")

    # Now modify ONLY billing.py (changing public signature + adding secret + omitting receipt.py!)
    (tmp_path / "billing.py").write_text(
        '"""Billing v4."""\n'
        'STRIPE_KEY = "AKIAQWERTY7892MNOPQR"\n'
        "def charge_card(amount: int, currency: str = 'USD') -> int:\n"
        "    return amount + 4\n",
        encoding="utf-8",
    )

    rep = review_changes(tmp_path)
    assert rep["verdict"] == "BLOCK"
    assert rep["ok"] is False
    assert rep["new_secrets"]
    assert any(mc["missing"] == "receipt.py" for mc in rep["missing_cochanges"])
    assert any(br["symbol"] == "charge_card" and "checkout.py" in br["untouched_callers"] for br in rep["breaking_risks"])
    assert rep["suggested_reviewers"] and rep["suggested_reviewers"][0]["author"] == "Lead Dev"
    assert "## codelore Deterministic Review" in rep["markdown"]

    # CLI exit code is 1 when BLOCKED
    assert main(["review", str(tmp_path), "--json"]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["verdict"] == "BLOCK"

    # MCP #16 codelore_review
    srv = MCPServer(tmp_path)
    mres = srv.call_tool("codelore_review", {"format": "json"})
    assert not mres["isError"]
    assert json.loads(mres["content"][0]["text"])["verdict"] == "BLOCK"


def test_export_native_obsidian_vault_and_install_ci(tmp_path: Path, capsys) -> None:
    (tmp_path / "engine.py").write_text(
        '"""Core engine."""\ndef compute(x: int) -> int:\n    return x * 2\n',
        encoding="utf-8",
    )
    (tmp_path / "cli.py").write_text(
        '"""CLI entry."""\nfrom engine import compute\n\ndef run() -> int:\n    return compute(21)\n',
        encoding="utf-8",
    )
    # Seed a saved Lore Note & Bookmark to verify it exports into Obsidian frontmatter & Markdown
    cache = tmp_path / ".codelore_cache"
    cache.mkdir()
    (cache / "vault.json").write_text(
        json.dumps({"bookmarks": ["engine.py"], "notes": {"engine.py": "Critical invariant: pure function."}}),
        encoding="utf-8",
    )

    out_dir = tmp_path / "obsidian_out"
    res = export_obsidian_vault(tmp_path, out_dir)
    assert res["notes_written"] == 2
    assert (out_dir / "Home.md").is_file()
    assert (out_dir / "Architecture.canvas").is_file()

    eng_note = (out_dir / "Files" / "engine.py.md").read_text(encoding="utf-8")
    assert "bookmarked: true" in eng_note
    assert "Critical invariant: pure function." in eng_note
    assert "[[Files/cli.py|cli.py]]" in eng_note

    canvas_data = json.loads((out_dir / "Architecture.canvas").read_text(encoding="utf-8"))
    assert len(canvas_data["nodes"]) == 2
    assert canvas_data["nodes"][0]["file"].endswith(".md")

    # CLI export-obsidian + install-ci
    assert main(["export-obsidian", str(tmp_path), "-o", str(tmp_path / "vault2"), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["notes_written"] == 2

    wf = install_github_pr_workflow(tmp_path)
    assert wf.is_file()
    assert "codelore review" in wf.read_text(encoding="utf-8")

    # MCP #17 codelore_export_obsidian
    srv = MCPServer(tmp_path)
    mres = srv.call_tool("codelore_export_obsidian", {"output_dir": ".vault_mcp"})
    assert not mres["isError"]
    assert (tmp_path / ".vault_mcp" / "Home.md").is_file()
