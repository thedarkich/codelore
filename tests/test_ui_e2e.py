"""Headless Chromium Playwright E2E tests for the `codelore ui` Observatory SPA.

Locally skips cleanly when `playwright` is not installed; in the dedicated CI
`ui-e2e` job (`CODELORE_REQUIRE_E2E=1`), launches a live `codelore ui` server
and verifies Global Graph, Spatial Canvas v3 + Undo, Vault Bases, and persistent
Lore Notes with zero JS console or uncaught page errors.
"""
from __future__ import annotations

import os
import threading
from pathlib import Path

import pytest

from codelore.vault import get_lore_note
from codelore.web_ui import create_ui_server

_REQUIRE_E2E = os.environ.get("CODELORE_REQUIRE_E2E", "") in ("1", "true", "yes")

try:
    from playwright.sync_api import sync_playwright
except Exception:
    if _REQUIRE_E2E:
        raise
    pytest.skip("playwright not installed locally (runs in CI ui-e2e job)", allow_module_level=True)


pytestmark = pytest.mark.e2e


def _make_sample_repo(root: Path) -> None:
    (root / "core.py").write_text(
        '"""Core auth primitives."""\n\n'
        "def verify_token(tok: str) -> bool:\n"
        "    return tok.startswith('tok_')\n",
        encoding="utf-8",
    )
    (root / "gateway.py").write_text(
        '"""API request gateway."""\n'
        "from core import verify_token\n\n"
        "def handle_request(tok: str) -> int:\n"
        "    return 200 if verify_token(tok) else 401\n",
        encoding="utf-8",
    )
    (root / "tests").mkdir()
    (root / "tests" / "test_gateway.py").write_text(
        "from gateway import handle_request\n\n"
        "def test_ok() -> None:\n"
        "    assert handle_request('tok_1') == 200\n",
        encoding="utf-8",
    )


def test_observatory_spa_headless_chromium_e2e(tmp_path: Path) -> None:
    _make_sample_repo(tmp_path)
    server, _state = create_ui_server(tmp_path, host="127.0.0.1", port=0)
    port = int(server.server_address[1])
    base = f"http://127.0.0.1:{port}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    console_errors: list[str] = []
    page_errors: list[str] = []

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.on(
                "console",
                lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
            )
            page.on("pageerror", lambda exc: page_errors.append(str(exc)))

            # 1. Global Graph renders cleanly with Barnes-Hut physics
            page.goto(base, wait_until="networkidle")
            page.wait_for_function(
                "() => document.getElementById('sbCounts').textContent.includes('3 files')",
                timeout=10_000,
            )
            box = page.locator("#graphCanvas").bounding_box()
            assert box is not None and box["width"] > 400 and box["height"] > 300

            # 2. Spatial Canvas v3 renders cards + SVG edges, + Note adds card, Undo/Redo works
            page.locator('.rib-icon[data-view="canvas"]').click()
            page.wait_for_selector(".canvas-card", timeout=10_000)
            initial_cards = page.locator(".canvas-card").count()
            assert initial_cards >= 2
            page.locator("#btnCanvasAddNote").click()
            assert page.locator(".canvas-card").count() == initial_cards + 1
            page.locator("#btnCanvasUndo").click()
            assert page.locator(".canvas-card").count() == initial_cards
            page.locator("#btnCanvasRedo").click()
            assert page.locator(".canvas-card").count() == initial_cards + 1
            page.locator("#btnCanvasUndo").click()
            assert page.locator(".canvas-card").count() == initial_cards

            # 3. Vault Bases renders sortable property database
            page.locator('.rib-icon[data-view="bases"]').click()
            page.wait_for_selector("#basesTableWrap tbody tr", timeout=10_000)
            assert page.locator("#basesTableWrap tbody tr").count() == 3

            # 4. Open core.py, write & save a Lore Note, verify disk persistence + reload
            page.locator('.nav-file[data-open-file="core.py"]').first.click()
            page.wait_for_selector("[data-lore-view]", timeout=10_000)
            page.locator("[data-lore-view]").click()
            note_text = "INVARIANT: verify signature before decoding payload."
            page.locator("[data-lore-ta]").fill(note_text)
            page.locator("[data-save-lore]").click()
            page.wait_for_function(
                "() => document.getElementById('sbNotes').textContent.includes('1 notes')",
                timeout=10_000,
            )
            assert get_lore_note(tmp_path, "core.py") == note_text

            # Reload directly on core.py and verify note renders from vault.json
            page.goto(f"{base}/?file=core.py", wait_until="networkidle")
            page.wait_for_selector("[data-lore-view]", timeout=10_000)
            assert "INVARIANT: verify signature" in page.locator("[data-lore-view]").inner_text()
            assert page.locator("#vhPrompt").is_visible()

            # 5. Split-Right Dual Pane opens secondary leaf cleanly
            page.locator("#btnSplitRight").click()
            page.wait_for_selector("#secondaryLeaf.open", timeout=5_000)
            page.locator("#btnCloseSplit").click()

            # 6. Command Palette (Ctrl+K) opens and filters commands
            page.keyboard.press("Control+k")
            page.wait_for_selector("#promptModal.open", timeout=5_000)
            page.locator("#promptInput").fill("Spatial Canvas")
            assert page.locator(".prompt-item").count() >= 1
            page.keyboard.press("Escape")

            # 7. Live file-watcher (/api/poll) auto-syncs a newly created file on disk
            (tmp_path / "extra_live.py").write_text(
                "def live_helper() -> int:\n    return 99\n",
                encoding="utf-8",
            )
            page.wait_for_function(
                "() => document.getElementById('sbCounts').textContent.includes('4 files')",
                timeout=10_000,
            )

            browser.close()

        assert not console_errors, f"Browser console errors: {console_errors}"
        assert not page_errors, f"Uncaught page errors: {page_errors}"
    finally:
        server.shutdown()
        server.server_close()
