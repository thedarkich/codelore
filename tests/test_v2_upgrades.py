"""Tests for codelore v2.0 upgrades:
- BM25F + camelCase/snake_case identifier splitting + single-symbol co-occurrence
- Polyglot imports (Python relative, TypeScript, Go, Rust) & PageRank
- cAST-style AST-boundary chunking & late-file edit mode
- Cross-file SymbolIndex (find_symbol, find_callers, file_dependencies, reference_graph)
- .gitignore & modern build directory ignores
- patch.py fuzzy sliding-window slice bugfix + multi-language root filenames
- codelore pack (XML / Markdown / JSON)
- Zero-dependency MCP stdio server (JSON-RPC 2.0 protocol + all 8 tools)
- CLI subcommands: find, callers, pack, mcp
"""
from __future__ import annotations

import ast
import io
import json
from pathlib import Path

from codelore.__main__ import build_parser, main
from codelore.ast_engine import ASTEngine
from codelore.mcp_server import MCPServer
from codelore.pack import pack_workspace
from codelore.patch import FilePatch, Hunk, apply_patch, parse_patch
from codelore.router import CodeloreRouter
from codelore.symbol_index import SymbolIndex

# ---------------------------------------------------------------------------
# 1. Polyglot imports + Python relative imports + .gitignore
# ---------------------------------------------------------------------------


def test_python_relative_imports_build_graph_edges(tmp_path: Path) -> None:
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "pkg" / "sessions.py").write_text("def open_session():\n    return 1\n", encoding="utf-8")
    (tmp_path / "pkg" / "sub").mkdir()
    (tmp_path / "pkg" / "sub" / "__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "pkg" / "sub" / "worker.py").write_text(
        "from .. import sessions\n\ndef run():\n    return sessions.open_session()\n",
        encoding="utf-8",
    )
    (tmp_path / "pkg" / "entry.py").write_text(
        "from . import sessions\n\ndef start():\n    return sessions.open_session()\n",
        encoding="utf-8",
    )

    router = CodeloreRouter(tmp_path)
    router.ast.scan(force=True)
    graph = router._build_import_graph(router.ast.all_skeletons())
    assert "pkg/sessions.py" in graph["pkg/entry.py"]
    assert "pkg/sessions.py" in graph["pkg/sub/worker.py"]


def test_polyglot_imports_ts_go_rust(tmp_path: Path) -> None:
    (tmp_path / "web").mkdir()
    (tmp_path / "web" / "limiter.ts").write_text(
        "export class TokenBucket { consumeQuota(n: number) { return n > 0; } }\n",
        encoding="utf-8",
    )
    (tmp_path / "web" / "gateway.ts").write_text(
        'import { TokenBucket } from "./limiter";\n'
        "export function handleReq() { return new TokenBucket().consumeQuota(1); }\n",
        encoding="utf-8",
    )
    (tmp_path / "sched" / "cron").mkdir(parents=True)
    (tmp_path / "sched" / "cron" / "wheel.go").write_text(
        "package cron\ntype TimingWheel struct{}\nfunc (w *TimingWheel) Tick() {}\n",
        encoding="utf-8",
    )
    (tmp_path / "sched" / "worker").mkdir(parents=True)
    (tmp_path / "sched" / "worker" / "pool.go").write_text(
        'package worker\nimport (\n  "sched/cron"\n)\nfunc Start() {}\n',
        encoding="utf-8",
    )
    (tmp_path / "store" / "src").mkdir(parents=True)
    (tmp_path / "store" / "src" / "wal.rs").write_text(
        "pub struct WriteAheadLog {}\npub fn append_crc_frame() {}\n",
        encoding="utf-8",
    )
    (tmp_path / "store" / "src" / "compactor.rs").write_text(
        "use crate::wal::WriteAheadLog;\npub fn compact() {}\n",
        encoding="utf-8",
    )

    router = CodeloreRouter(tmp_path)
    router.ast.scan(force=True)
    graph = router._build_import_graph(router.ast.all_skeletons())
    assert "web/limiter.ts" in graph["web/gateway.ts"]
    assert "sched/cron/wheel.go" in graph["sched/worker/pool.go"]
    assert "store/src/wal.rs" in graph["store/src/compactor.rs"]


def test_gitignore_and_modern_build_dirs_excluded(tmp_path: Path) -> None:
    (tmp_path / ".gitignore").write_text("generated/\n*.gen.py\n", encoding="utf-8")
    (tmp_path / "generated").mkdir()
    (tmp_path / "generated" / "auto.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "schema.gen.py").write_text("y = 2\n", encoding="utf-8")
    (tmp_path / "target").mkdir()
    (tmp_path / "target" / "debug.rs").write_text("fn main() {}\n", encoding="utf-8")
    (tmp_path / ".next").mkdir()
    (tmp_path / ".next" / "chunk.js").write_text("function x() {}\n", encoding="utf-8")
    (tmp_path / "real.py").write_text("def keep_me():\n    return 42\n", encoding="utf-8")

    engine = ASTEngine(tmp_path)
    engine.scan(force=True)
    skels = engine.all_skeletons()
    assert list(skels.keys()) == ["real.py"]


# ---------------------------------------------------------------------------
# 2. BM25F identifier splitting + cAST chunking + generalized @mentions
# ---------------------------------------------------------------------------


def test_bm25f_splits_camel_and_snake_identifiers(tmp_path: Path) -> None:
    (tmp_path / "rateLimiter.ts").write_text(
        "// API rate limiting.\nexport class TokenBucketLimiter {\n"
        "  consumeQuota(cost: number): boolean { return cost > 0; }\n}\n",
        encoding="utf-8",
    )
    (tmp_path / "noise.ts").write_text(
        "// Generic helper.\n"
        + "\n".join(f"export function helperFn{i}(x: number) {{ return x; }}" for i in range(30)),
        encoding="utf-8",
    )
    router = CodeloreRouter(tmp_path)
    router.ast.scan(force=True)
    ranked = router.rank("how does token bucket rate limiter consume quota?")
    assert ranked[0].path == "rateLimiter.ts"


def test_ast_boundary_chunking_keeps_valid_python_syntax() -> None:
    header = '"""TLS helper."""\nimport ssl\n\n'
    filler = "".join(
        f"def filler_{i}(x: int) -> int:\n    y = x + {i}\n    return y * 2\n\n"
        for i in range(60)
    )
    target = (
        "def negotiate_tls_alpn(sock, protocols):\n"
        '    """Negotiate ALPN protocol."""\n'
        "    ctx = ssl.create_default_context()\n"
        "    ctx.set_alpn_protocols(protocols)\n"
        "    # end_marker\n"
        "    return ctx\n"
    )
    src = header + filler + target
    tokens = CodeloreRouter._query_tokens("how does negotiate_tls_alpn work?")
    chunk = CodeloreRouter._relevant_chunks(src, tokens, budget_chars=1200)
    assert "def negotiate_tls_alpn(" in chunk
    assert "# end_marker" in chunk
    assert "import ssl" in chunk  # compact module header preserved
    ast.parse(chunk)  # must be syntactically valid Python


def test_at_mention_supports_non_python_extensions(tmp_path: Path) -> None:
    (tmp_path / "app.ts").write_text("export function bootApp() { return 1; }\n", encoding="utf-8")
    (tmp_path / "other.py").write_text("def other():\n    return 2\n", encoding="utf-8")
    router = CodeloreRouter(tmp_path)
    router.ast.scan(force=True)
    prompt, ranked = router.build_prompt("explain @app.ts startup")
    assert ranked[0] == "app.ts"
    assert "```typescript" in prompt or "app.ts" in prompt


# ---------------------------------------------------------------------------
# 3. Cross-file SymbolIndex (definitions, callers, dependencies)
# ---------------------------------------------------------------------------


def test_symbol_index_find_and_callers(tmp_path: Path) -> None:
    (tmp_path / "crypto.py").write_text(
        "class HmacSigner:\n"
        '    """Signs webhook payloads."""\n'
        "    def verify_signature(self, payload: bytes) -> bool:\n"
        "        return bool(payload)\n",
        encoding="utf-8",
    )
    (tmp_path / "handler.py").write_text(
        "from crypto import HmacSigner\n\n"
        "class StrictSigner(HmacSigner):\n"
        "    pass\n\n"
        "def handle_webhook(body: bytes) -> bool:\n"
        "    signer = HmacSigner()\n"
        "    return signer.verify_signature(body)\n",
        encoding="utf-8",
    )
    engine = ASTEngine(tmp_path)
    engine.scan(force=True)
    idx = SymbolIndex.from_skeletons(engine.all_skeletons())

    defs = idx.find_symbol("verify_signature")
    assert len(defs) == 1
    assert defs[0].qualname == "HmacSigner.verify_signature"
    assert defs[0].path == "crypto.py"

    callers = idx.find_callers("verify_signature")
    assert any(c.path == "handler.py" and c.caller == "handle_webhook" and c.kind == "call" for c in callers)

    cls_refs = idx.find_callers("HmacSigner")
    assert any(c.kind == "subclass" and c.caller == "StrictSigner" for c in cls_refs)
    assert any(c.kind == "import" and c.path == "handler.py" for c in cls_refs)


# ---------------------------------------------------------------------------
# 4. patch.py regression: fuzzy window length + polyglot root filenames
# ---------------------------------------------------------------------------


def test_patch_fuzzy_window_does_not_duplicate_or_drop_lines(tmp_path: Path) -> None:
    """Regression: when fuzzy match selects an (n+1)-line window, _apply_hunk
    must replace the full matched window rather than slicing by len(search_lines)."""
    original = (
        "def compute(x):\n"
        "    step_one = x + 1\n"
        "    # extra comment line in real file\n"
        "    step_two = step_one * 2\n"
        "    step_three = step_two + 3\n"
        "    step_four = step_three + 4\n"
        "    return step_four\n"
        "AFTER_SENTINEL = 999\n"
    )
    (tmp_path / "calc.py").write_text(original, encoding="utf-8")

    # Search omits the comment line (6 lines vs 7 lines in file -> n+1 window wins!)
    search = (
        "def compute(x):\n"
        "    step_one = x + 1\n"
        "    step_two = step_one * 2\n"
        "    step_three = step_two + 3\n"
        "    step_four = step_three + 4\n"
        "    return step_four"
    )
    replace = (
        "def compute(x):\n"
        "    return (x + 1) * 2 + 7"
    )
    res = apply_patch(tmp_path, [FilePatch("calc.py", [Hunk(search=search, replace=replace)])])
    assert res.ok, res.failed
    updated = (tmp_path / "calc.py").read_text(encoding="utf-8")
    # Previously, slicing by len(search_lines)=6 left "    return step_four" orphaned!
    assert "return step_four" not in updated
    assert "return (x + 1) * 2 + 7" in updated
    assert "AFTER_SENTINEL = 999" in updated


def test_parse_patch_accepts_polyglot_root_filenames() -> None:
    text = (
        "server.ts\n"
        "<<<<<<< SEARCH\n"
        "const port = 3000;\n"
        "=======\n"
        "const port = 8080;\n"
        ">>>>>>> REPLACE\n"
    )
    patches = parse_patch(text)
    assert len(patches) == 1
    assert patches[0].relpath == "server.ts"


# ---------------------------------------------------------------------------
# 5. codelore pack (XML, MD, JSON)
# ---------------------------------------------------------------------------


def test_pack_workspace_formats_and_budget(tmp_path: Path) -> None:
    (tmp_path / "billing.py").write_text(
        '"""Invoice billing calculations."""\n\n'
        "def calculate_invoice_tax(subtotal: float, rate: float) -> float:\n"
        "    return round(subtotal * rate, 2)\n",
        encoding="utf-8",
    )
    (tmp_path / "readme_helper.py").write_text("def noop():\n    return None\n", encoding="utf-8")

    xml_res = pack_workspace(tmp_path, query="invoice tax", budget_tokens=4000, fmt="xml")
    assert "<codelore_pack" in xml_res.content
    assert "calculate_invoice_tax" in xml_res.content
    assert xml_res.files_included[0] == "billing.py"

    md_res = pack_workspace(tmp_path, query="invoice tax", budget_tokens=4000, fmt="md")
    assert "# Codelore Context Pack" in md_res.content
    assert "```python" in md_res.content

    json_res = pack_workspace(tmp_path, query="", budget_tokens=4000, fmt="json")
    parsed = json.loads(json_res.content)
    assert parsed["total_workspace_files"] == 2


# ---------------------------------------------------------------------------
# 6. Zero-dependency MCP stdio server + CLI wiring
# ---------------------------------------------------------------------------


def test_mcp_server_full_protocol_and_tools(tmp_path: Path) -> None:
    (tmp_path / "auth.py").write_text(
        '"""Token auth."""\n\n'
        "def verify_token(tok: str) -> bool:\n"
        "    return tok.startswith('ok_')\n",
        encoding="utf-8",
    )
    (tmp_path / "api.py").write_text(
        "from auth import verify_token\n\n"
        "def handle_request(tok: str) -> int:\n"
        "    return 200 if verify_token(tok) else 401\n",
        encoding="utf-8",
    )

    server = MCPServer(tmp_path)

    # 1. initialize + notification + ping + tools/list
    init_resp = server.handle_message(
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}}
    )
    assert init_resp is not None
    assert init_resp["result"]["serverInfo"]["name"] == "codelore"
    assert server.handle_message({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    assert server.handle_message({"jsonrpc": "2.0", "id": 2, "method": "ping"}) == {
        "jsonrpc": "2.0",
        "id": 2,
        "result": {},
    }

    tools_resp = server.handle_message({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
    assert tools_resp is not None
    tool_names = {t["name"] for t in tools_resp["result"]["tools"]}
    assert {
        "codelore_map",
        "codelore_search",
        "codelore_symbol",
        "codelore_callers",
        "codelore_read_chunks",
        "codelore_deps",
        "codelore_pack",
        "codelore_patch",
        "codelore_impact",
        "codelore_diff_context",
    } <= tool_names

    # 2. Call every tool
    def _call(name: str, arguments: dict) -> tuple[str, bool]:
        resp = server.handle_message(
            {"jsonrpc": "2.0", "id": 10, "method": "tools/call", "params": {"name": name, "arguments": arguments}}
        )
        assert resp is not None
        res = resp["result"]
        return res["content"][0]["text"], bool(res["isError"])

    map_txt, err = _call("codelore_map", {})
    assert not err and "auth.py" in map_txt and "verify_token" in map_txt

    search_txt, err = _call("codelore_search", {"query": "verify token", "top_k": 2})
    assert not err
    assert json.loads(search_txt)["results"][0]["path"] == "auth.py"

    sym_txt, err = _call("codelore_symbol", {"name": "verify_token"})
    assert not err
    assert json.loads(sym_txt)["definitions"][0]["path"] == "auth.py"

    callers_txt, err = _call("codelore_callers", {"symbol": "verify_token"})
    assert not err
    assert any(c["path"] == "api.py" for c in json.loads(callers_txt)["callers"])

    chunk_txt, err = _call("codelore_read_chunks", {"path": "auth.py", "symbol": "verify_token"})
    assert not err and "def verify_token" in chunk_txt

    deps_txt, err = _call("codelore_deps", {"path": "auth.py"})
    assert not err
    assert "api.py" in json.loads(deps_txt)["imported_by"]

    pack_txt, err = _call("codelore_pack", {"query": "verify token", "budget_tokens": 2000})
    assert not err and "<codelore_pack" in pack_txt

    # 3. Atomic patch via MCP (dry_run + real apply)
    dry_txt, err = _call(
        "codelore_patch",
        {
            "path": "auth.py",
            "search": "    return tok.startswith('ok_')",
            "replace": "    return tok.startswith('v2_')",
            "dry_run": True,
        },
    )
    assert not err and json.loads(dry_txt)["ok"] is True
    assert "ok_" in (tmp_path / "auth.py").read_text(encoding="utf-8")

    apply_txt, err = _call(
        "codelore_patch",
        {
            "path": "auth.py",
            "search": "    return tok.startswith('ok_')",
            "replace": "    return tok.startswith('v2_')",
        },
    )
    assert not err and json.loads(apply_txt)["ok"] is True
    assert "v2_" in (tmp_path / "auth.py").read_text(encoding="utf-8")

    # 4. Path escape guard on read_chunks
    _, is_err = _call("codelore_read_chunks", {"path": "../outside.py"})
    assert is_err is True

    # 5. stdio round-trip
    req_lines = (
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"}) + "\n"
        + json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}) + "\n"
    )
    out = io.StringIO()
    assert server.serve_stdio(stdin=io.StringIO(req_lines), stdout=out) == 0
    responses = [json.loads(line) for line in out.getvalue().splitlines() if line.strip()]
    assert len(responses) == 2 and responses[0]["id"] == 1 and responses[1]["id"] == 2


def test_new_cli_subcommands(tmp_path: Path, capsys) -> None:
    (tmp_path / "mod.py").write_text("def hello_world():\n    return 'hi'\n", encoding="utf-8")
    (tmp_path / "caller.py").write_text(
        "from mod import hello_world\n\ndef run():\n    return hello_world()\n",
        encoding="utf-8",
    )

    assert main(["find", str(tmp_path), "hello_world"]) == 0
    assert "mod.py" in capsys.readouterr().out

    assert main(["callers", str(tmp_path), "hello_world"]) == 0
    assert "caller.py" in capsys.readouterr().out

    assert main(["pack", str(tmp_path), "-q", "hello", "--format", "xml"]) == 0
    assert "<codelore_pack" in capsys.readouterr().out

    parser = build_parser()
    assert parser.parse_args(["mcp", str(tmp_path)]).cmd == "mcp"
    assert parser.parse_args(["impact", str(tmp_path), "mod.py"]).cmd == "impact"
    assert parser.parse_args(["setup", "cursor", "--workspace", str(tmp_path)]).cmd == "setup"


# ---------------------------------------------------------------------------
# 7. Blast-radius impact, diff_context, setup CLI, test de-boost, incremental embed
# ---------------------------------------------------------------------------


def test_impact_analysis_multi_hop_and_affected_tests(tmp_path: Path) -> None:
    (tmp_path / "core.py").write_text("def verify_sig(x):\n    return bool(x)\n", encoding="utf-8")
    (tmp_path / "service.py").write_text(
        "from core import verify_sig\n\ndef handle(x):\n    return verify_sig(x)\n",
        encoding="utf-8",
    )
    (tmp_path / "api.py").write_text(
        "from service import handle\n\ndef endpoint(x):\n    return handle(x)\n",
        encoding="utf-8",
    )
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_service.py").write_text(
        "from service import handle\n\ndef test_ok():\n    assert handle(1)\n",
        encoding="utf-8",
    )

    router = CodeloreRouter(tmp_path, enable_embeddings=False)
    router.ast.scan(force=True)
    skels = router.ast.all_skeletons()
    idx = SymbolIndex.from_skeletons(skels)
    report = idx.impact_analysis("verify_sig", router._build_import_graph(skels), max_depth=3)

    assert report["target_kind"] == "symbol"
    assert report["seed_files"] == ["core.py"]
    assert "service.py" in report["direct_dependents"]
    trans_paths = {item["path"] for item in report["transitive_dependents"]}
    assert {"api.py", "tests/test_service.py"} <= trans_paths
    assert "tests/test_service.py" in report["affected_tests"]

    # Also test via MCP tool
    server = MCPServer(tmp_path)
    res = server.call_tool("codelore_impact", {"target": "core.py"})
    assert not res["isError"]
    payload = json.loads(res["content"][0]["text"])
    assert "service.py" in payload["direct_dependents"]


def test_mcp_diff_context_in_git_repo(tmp_path: Path) -> None:
    import subprocess

    (tmp_path / "auth.py").write_text("def check_jwt(t):\n    return True\n", encoding="utf-8")
    (tmp_path / "routes.py").write_text(
        "from auth import check_jwt\n\ndef login(t):\n    return check_jwt(t)\n",
        encoding="utf-8",
    )
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_auth.py").write_text(
        "from auth import check_jwt\n\ndef test_jwt():\n    assert check_jwt('a')\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "config", "user.email", "t@example.com"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "config", "user.name", "t"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-qm", "init"], check=True)

    # Modify auth.py in working tree
    (tmp_path / "auth.py").write_text("def check_jwt(t):\n    return bool(t)\n", encoding="utf-8")
    server = MCPServer(tmp_path)
    res = server.call_tool("codelore_diff_context", {})
    assert not res["isError"], res["content"]
    data = json.loads(res["content"][0]["text"])
    assert "auth.py" in data["changed_files"]
    assert "routes.py" in data["all_direct_dependents"]
    assert "tests/test_auth.py" in data["recommended_tests"]


def test_setup_cli_writes_mcp_json_safely(tmp_path: Path, capsys) -> None:
    assert main(["setup", "cursor", "--workspace", str(tmp_path), "--use-python", "--write"]) == 0
    cfg_path = tmp_path / ".cursor" / "mcp.json"
    assert cfg_path.is_file()
    data = json.loads(cfg_path.read_text(encoding="utf-8"))
    assert "codelore" in data["mcpServers"]
    assert "-m" in data["mcpServers"]["codelore"]["args"]
    assert main(["setup", "codex", "--workspace", str(tmp_path)]) == 0
    assert "[mcp_servers.codelore]" in capsys.readouterr().out


def test_production_source_beats_test_file_unless_query_asks_for_tests(tmp_path: Path) -> None:
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "patch.py").write_text(
        '"""Patch engine."""\ndef apply_fuzzy_window(lines):\n    return lines\n',
        encoding="utf-8",
    )
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_patch.py").write_text(
        "def test_apply_fuzzy_window_matches():\n    pass\n"
        "def test_apply_fuzzy_window_rejects():\n    pass\n",
        encoding="utf-8",
    )
    router = CodeloreRouter(tmp_path, enable_embeddings=False)
    router.ast.scan(force=True)
    ranked_prod = router.rank("how does apply_fuzzy_window work?")
    assert ranked_prod[0].path == "pkg/patch.py"


def test_incremental_embeddings_only_reembed_changed_files(tmp_path: Path) -> None:
    from codelore.embed import EmbeddingEngine

    (tmp_path / "a.py").write_text("def alpha():\n    return 1\n", encoding="utf-8")
    (tmp_path / "b.py").write_text("def beta():\n    return 2\n", encoding="utf-8")
    ast_eng = ASTEngine(tmp_path)
    ast_eng.scan(force=True)
    # Seed semantic summaries in cache
    cache = json.loads(ast_eng.cache_file.read_text(encoding="utf-8"))
    cache["files"]["a.py"]["semantic"] = {"hash": cache["files"]["a.py"]["hash"], "summary": "Alpha module."}
    cache["files"]["b.py"]["semantic"] = {"hash": cache["files"]["b.py"]["hash"], "summary": "Beta module."}
    ast_eng.cache_file.write_text(json.dumps(cache), encoding="utf-8")

    class CountingEmbedClient:
        def __init__(self) -> None:
            self.calls: list[str] = []

        def list_models(self) -> list[str]:
            return ["mock-embed"]

        def embed(self, text: str, model: str) -> list[float]:
            self.calls.append(text)
            return [1.0, 0.0]

    client = CountingEmbedClient()
    emb = EmbeddingEngine(tmp_path, client, ast_eng)
    emb.embed_model = "mock-embed"
    emb.enabled = True
    emb._detected = True

    emb.ensure_embeddings(verbose=False)
    assert len(client.calls) == 2

    # Second pass with unchanged summaries: ZERO new embed calls
    emb.ensure_embeddings(verbose=False)
    assert len(client.calls) == 2

    # Change ONLY b.py summary: exactly 1 new embed call
    cache["files"]["b.py"]["semantic"]["summary"] = "Beta module v2 updated."
    ast_eng.cache_file.write_text(json.dumps(cache), encoding="utf-8")
    emb.ensure_embeddings(verbose=False)
    assert len(client.calls) == 3
