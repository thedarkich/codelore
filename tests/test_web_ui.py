"""Tests for the zero-dependency local Observatory web UI (codelore ui)."""
from __future__ import annotations

import json
import shutil
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from codelore.__main__ import build_parser
from codelore.web_ui import create_ui_server


def _build_fixture(root: Path) -> None:
    (root / "core.py").write_text(
        '"""Core token verifier."""\n\n'
        "def verify_jwt_signature(token: str) -> bool:\n"
        '    """Verify JWT signature."""\n'
        "    return token.startswith('jwt_')\n",
        encoding="utf-8",
    )
    (root / "gateway.py").write_text(
        '"""API gateway."""\n'
        "from core import verify_jwt_signature\n\n"
        "def authorize_request(token: str) -> int:\n"
        "    return 200 if verify_jwt_signature(token) else 401\n",
        encoding="utf-8",
    )
    (root / "tests").mkdir()
    (root / "tests" / "test_gateway.py").write_text(
        "from gateway import authorize_request\n\n"
        "def test_ok():\n"
        "    assert authorize_request('jwt_1') == 200\n",
        encoding="utf-8",
    )


def _get_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _post_json(url: str, payload: dict, *, token: str = "", extra_headers: dict[str, str] | None = None) -> dict:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["X-Codelore-Token"] = token
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def test_observatory_http_endpoints_and_security(tmp_path: Path) -> None:
    _build_fixture(tmp_path)
    server, state = create_ui_server(tmp_path, host="127.0.0.1", port=0)
    token = state.session_token
    port = int(server.server_address[1])
    base = f"http://127.0.0.1:{port}"
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()

    try:
        # 1. HTML SPA served offline-ready with injected session token & security headers
        with urllib.request.urlopen(f"{base}/", timeout=10) as resp:
            html = resp.read().decode("utf-8")
            assert resp.status == 200
            assert resp.headers.get("X-Content-Type-Options") == "nosniff"
            assert resp.headers.get("Referrer-Policy") == "no-referrer"
            assert token in html
            assert "Local Codebase Knowledge Vault" in html
            assert "graphCanvas" in html
            assert "canvasStage" in html
            assert "localGraphCanvas" in html

        # 1b. Security hardening: CSRF / missing token / foreign Origin / DNS rebinding Host must return 403
        with pytest.raises(urllib.error.HTTPError) as exc_no_tok:
            _post_json(f"{base}/api/vault/note", {"path": "core.py", "note": "injected"})
        assert exc_no_tok.value.code == 403

        with pytest.raises(urllib.error.HTTPError) as exc_bad_tok:
            _post_json(f"{base}/api/vault/note", {"path": "core.py", "note": "injected"}, token="wrong-token")
        assert exc_bad_tok.value.code == 403

        with pytest.raises(urllib.error.HTTPError) as exc_origin:
            _post_json(
                f"{base}/api/vault/note",
                {"path": "core.py", "note": "injected"},
                token=token,
                extra_headers={"Origin": "https://evil.example"},
            )
        assert exc_origin.value.code == 403

        bad_host_req = urllib.request.Request(f"{base}/api/overview", headers={"Host": "rebind.evil.example:8765"})
        with pytest.raises(urllib.error.HTTPError) as exc_host:
            urllib.request.urlopen(bad_host_req, timeout=10)
        assert exc_host.value.code == 403

        # 2. /api/overview returns graph nodes, edges, stats, health summary, and 18 MCP tools
        ov = _get_json(f"{base}/api/overview")
        assert ov["stats"]["files"] == 3
        assert ov["stats"]["edges"] >= 2
        assert ov["stats"]["health_score"] == 100
        assert len(ov["mcp_tools"]) == 18
        node_ids = {n["id"] for n in ov["nodes"]}
        assert {"core.py", "gateway.py", "tests/test_gateway.py"} == node_ids

        # 2b. /api/health, /api/wiki, /api/ask & /api/trace endpoints
        hl = _get_json(f"{base}/api/health")
        assert hl["score"] == 100
        assert "flowchart LR" in hl["architecture"]["mermaid"]

        wk = _get_json(f"{base}/api/wiki")
        assert wk["reading_path"]
        assert wk["pages"]

        ak = _get_json(f"{base}/api/ask?q=verify+jwt+signature")
        assert ak["summary_bullets"]
        assert ak["results"][0]["path"] == "core.py"

        tr = _get_json(f"{base}/api/trace?source=tests/test_gateway.py&target=core.py")
        assert tr["found"] is True
        assert tr["hops"] == 2
        assert tr["paths"][0] == ["tests/test_gateway.py", "gateway.py", "core.py"]

        # 3. /api/search runs inverted BM25F + PageRank
        sr = _get_json(f"{base}/api/search?q=verify+jwt+signature")
        assert sr["results"]
        assert sr["results"][0]["path"] == "core.py"
        assert "verify_jwt_signature" in sr["results"][0]["chunk"]

        # 4. /api/file returns AST outline, abs_path, deps, and multi-hop blast radius
        fd = _get_json(f"{base}/api/file?path=core.py")
        assert fd["path"] == "core.py"
        assert fd["abs_path"].endswith("core.py")
        assert "gateway.py" in fd["impact"]["direct_dependents"]
        assert "tests/test_gateway.py" in fd["impact"]["affected_tests"]

        # 4c. Spatial Canvas (JSON Canvas 1.0), /api/clients, and /api/poll live sync
        cv = _get_json(f"{base}/api/canvas")
        assert isinstance(cv["nodes"], list) and len(cv["nodes"]) >= 2
        assert isinstance(cv["edges"], list)
        cv["nodes"].append({"id": "note_1", "type": "text", "text": "Core boundary", "x": 10, "y": 10, "width": 200, "height": 100})
        saved = _post_json(f"{base}/api/canvas", cv, token=token)
        assert saved["ok"] is True
        cv_reloaded = _get_json(f"{base}/api/canvas")
        assert any(n.get("id") == "note_1" for n in cv_reloaded["nodes"])

        cl = _get_json(f"{base}/api/clients")
        assert "vscode" in cl["supported"] and len(cl["supported"]) == 10

        pl1 = _get_json(f"{base}/api/poll")
        assert pl1["changed"] is False
        (tmp_path / "extra.py").write_text("def extra():\n    return 1\n", encoding="utf-8")
        pl2 = _get_json(f"{base}/api/poll")
        assert pl2["changed"] is True
        assert pl2["revision"] >= 1
        (tmp_path / "extra.py").unlink()
        _post_json(f"{base}/api/rescan", {"force": True}, token=token)

        # 4b. Git-tracked Vault bookmarks, Lore notes & Hover Page Preview
        bm = _post_json(f"{base}/api/vault/bookmark", {"path": "core.py"}, token=token)
        assert bm["bookmarked"] is True
        assert "core.py" in bm["bookmarks"]

        nt = _post_json(f"{base}/api/vault/note", {"path": "core.py", "note": "Verify JWT with [[gateway.py]]"}, token=token)
        assert "gateway.py" in nt["note"]
        assert (tmp_path / ".codelore" / "notes" / "core.py.md").is_file()

        vt = _get_json(f"{base}/api/vault")
        assert "core.py" in vt["bookmarks"]
        assert "gateway.py" in vt["notes"]["core.py"]

        pv = _get_json(f"{base}/api/preview?path=core.py")
        assert pv["path"] == "core.py"
        assert pv["backlinks"] >= 1
        assert "verify_jwt_signature" in pv["symbols"]

        # 4d. Vault Bases property database, Deterministic Review & Portable Markdown Vault Export
        bs = _get_json(f"{base}/api/bases")
        assert bs["count"] == 3
        assert any(
            r["path"] == "core.py" and r["bookmarked"] is True and r["has_note"] is True and r["lines"] >= 4
            for r in bs["rows"]
        )

        rv = _get_json(f"{base}/api/review")
        assert rv["verdict"] in ("APPROVE", "REVIEW_CAREFULLY", "BLOCK")

        exp = _post_json(f"{base}/api/export-vault", {"output_dir": ".codelore_vault"}, token=token)
        assert exp["notes_written"] == 3
        assert (tmp_path / ".codelore_vault" / "Home.md").is_file()
        assert (tmp_path / ".codelore_vault" / "Architecture.canvas").is_file()
        shutil.rmtree(tmp_path / ".codelore_vault", ignore_errors=True)

        # 5. Path-escape attempt must fail with HTTP 400
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(f"{base}/api/file?path=../escape.py", timeout=10)
        assert exc_info.value.code == 400

        # 6. /api/symbols & /api/impact
        syms = _get_json(f"{base}/api/symbols?q=verify_jwt")
        assert syms["count"] == 1
        assert syms["symbols"][0]["name"] == "verify_jwt_signature"

        imp = _get_json(f"{base}/api/impact?target=verify_jwt_signature")
        assert imp["target_kind"] == "symbol"
        assert "gateway.py" in imp["direct_dependents"]

        # 7. /api/pack generates XML context bundle (query-focused + custom files)
        pk = _get_json(f"{base}/api/pack?q=jwt&budget=4000&format=xml")
        assert "<codelore_pack" in pk["content"]
        assert pk["files_included"][0] == "core.py"

        pk_custom = _get_json(f"{base}/api/pack?files=gateway.py&budget=4000&format=xml")
        assert pk_custom["files_included"] == ["gateway.py"]

        # 8. POST /api/mcp/call invokes MCP tools live
        mcp_res = _post_json(
            f"{base}/api/mcp/call",
            {"name": "codelore_callers", "arguments": {"symbol": "verify_jwt_signature"}},
            token=token,
        )
        assert not mcp_res["isError"]
        assert "gateway.py" in mcp_res["text"]

        # 9. POST /api/setup writes .mcp.json and .vscode/mcp.json safely inside workspace
        setup_res = _post_json(
            f"{base}/api/setup",
            {"client": "claude", "use_python": True, "write": True},
            token=token,
        )
        assert (tmp_path / ".mcp.json").is_file()
        assert setup_res["written_path"].endswith(".mcp.json")

        vsc_res = _post_json(
            f"{base}/api/setup",
            {"client": "vscode", "use_python": False, "write": True},
            token=token,
        )
        assert (tmp_path / ".vscode" / "mcp.json").is_file()
        vsc_cfg = json.loads((tmp_path / ".vscode" / "mcp.json").read_text(encoding="utf-8"))
        assert vsc_cfg["servers"]["codelore"]["type"] == "stdio"
        assert vsc_res["written_path"].endswith("mcp.json")

        # 10. POST /api/rescan picks up the newly written json config files incrementally
        rs = _post_json(f"{base}/api/rescan", {}, token=token)
        assert rs["total"] >= 4 and rs["parsed"] >= 1
    finally:
        server.shutdown()
        server.server_close()
        t.join(timeout=5)


def test_ui_cli_parser_registered() -> None:
    parser = build_parser()
    args = parser.parse_args(["ui", ".", "--port", "9000", "--no-open"])
    assert args.cmd == "ui"
    assert args.port == 9000
    assert args.no_open is True
