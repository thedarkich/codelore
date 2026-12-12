"""Tests for codelore v3.0.0 engineering upgrades:

1. Polyglot import resolution: tsconfig.json path aliases + index.ts barrels,
   go.mod module prefix stripping, and Rust mod.rs resolution.
2. TypeScript/JavaScript arrow function extraction & parser_backend_info().
3. Scope-aware caller disambiguation (high/medium/low confidence + exclude_ambiguous).
4. Shared Human <-> AI Lore Memory Loop: vault.py, MCP Tool #18 codelore_lore,
   automatic Lore injection into codelore_search and pack_workspace, and CLI `lore`.
5. Debounced Observatory live-sync polling & parser_backend overview metadata.
"""
from __future__ import annotations

import json
from pathlib import Path

from codelore.__main__ import main as cli_main
from codelore.ast_engine import ASTEngine, parser_backend_info
from codelore.mcp_server import MCPServer
from codelore.pack import pack_workspace
from codelore.router import CodeloreRouter
from codelore.symbol_index import SymbolIndex
from codelore.vault import get_lore_note, list_lore_notes, set_lore_note
from codelore.web_ui import ObservatoryState


def test_tsconfig_path_alias_and_barrel_resolution(tmp_path: Path) -> None:
    (tmp_path / "tsconfig.json").write_text(
        """
        {
          // JSONC comment should be stripped cleanly
          "compilerOptions": {
            "baseUrl": ".",
            "paths": {
              "@/*": ["src/*"],
              "@ui/*": ["src/components/*"],
            }
          }
        }
        """,
        encoding="utf-8",
    )
    (tmp_path / "src" / "lib").mkdir(parents=True)
    (tmp_path / "src" / "lib" / "auth.ts").write_text(
        "export const verifyJwt = (token: string): boolean => token.length > 0;\n",
        encoding="utf-8",
    )
    (tmp_path / "src" / "components" / "Button").mkdir(parents=True)
    (tmp_path / "src" / "components" / "Button" / "index.ts").write_text(
        "export const PrimaryButton = () => '<button />';\n",
        encoding="utf-8",
    )
    (tmp_path / "src" / "app.ts").write_text(
        "import { verifyJwt } from '@/lib/auth';\n"
        "import { PrimaryButton } from '@ui/Button';\n"
        "export const bootApp = (tok: string) => (verifyJwt(tok) ? PrimaryButton() : '');\n",
        encoding="utf-8",
    )

    router = CodeloreRouter(tmp_path, enable_embeddings=False)
    router.ast.scan(force=True)
    skels = router.ast.all_skeletons()
    graph = router._build_import_graph(skels)

    assert "src/lib/auth.ts" in graph["src/app.ts"]
    assert "src/components/Button/index.ts" in graph["src/app.ts"]

    # Arrow functions extracted in TS skeletons
    auth_funcs = {f["name"] for f in skels["src/lib/auth.ts"]["functions"]}
    app_funcs = {f["name"] for f in skels["src/app.ts"]["functions"]}
    assert "verifyJwt" in auth_funcs
    assert "bootApp" in app_funcs


def test_gomod_and_rust_mod_rs_resolution(tmp_path: Path) -> None:
    (tmp_path / "go.mod").write_text("module github.com/acme/payments\n\ngo 1.22\n", encoding="utf-8")
    (tmp_path / "internal" / "ledger").mkdir(parents=True)
    (tmp_path / "internal" / "ledger" / "ledger.go").write_text(
        "package ledger\n\nfunc PostEntry() bool { return true }\n",
        encoding="utf-8",
    )
    (tmp_path / "cmd").mkdir()
    (tmp_path / "cmd" / "main.go").write_text(
        'package main\n\nimport "github.com/acme/payments/internal/ledger"\n\n'
        "func main() { _ = ledger.PostEntry() }\n",
        encoding="utf-8",
    )

    (tmp_path / "crate" / "crypto").mkdir(parents=True)
    (tmp_path / "crate" / "crypto" / "mod.rs").write_text(
        "pub fn hash_bytes() -> u64 { 42 }\n",
        encoding="utf-8",
    )
    (tmp_path / "crate" / "main.rs").write_text(
        "use crate::crypto::hash_bytes;\nfn main() { let _ = hash_bytes(); }\n",
        encoding="utf-8",
    )

    router = CodeloreRouter(tmp_path, enable_embeddings=False)
    router.ast.scan(force=True)
    skels = router.ast.all_skeletons()
    graph = router._build_import_graph(skels)

    assert "internal/ledger/ledger.go" in graph["cmd/main.go"]
    assert "crate/crypto/mod.rs" in graph["crate/main.rs"]


def test_parser_backend_info_reports_valid_mode() -> None:
    info = parser_backend_info()
    assert info["python"] == "stdlib.ast"
    assert isinstance(info["polyglot"], str) and info["polyglot"]
    assert isinstance(info["tree_sitter_available"], bool)


def test_scope_aware_caller_disambiguation(tmp_path: Path) -> None:
    (tmp_path / "user.py").write_text(
        "class User:\n    def save(self) -> bool:\n        return True\n",
        encoding="utf-8",
    )
    (tmp_path / "order.py").write_text(
        "class Order:\n    def save(self) -> bool:\n        return True\n",
        encoding="utf-8",
    )
    (tmp_path / "user_service.py").write_text(
        "from user import User\n\n"
        "def persist_user(u: User) -> bool:\n"
        "    return u.save()\n",
        encoding="utf-8",
    )
    (tmp_path / "order_service.py").write_text(
        "from order import Order\n\n"
        "def persist_order(o: Order) -> bool:\n"
        "    return o.save()\n",
        encoding="utf-8",
    )

    router = CodeloreRouter(tmp_path, enable_embeddings=False)
    router.ast.scan(force=True)
    skels = router.ast.all_skeletons()
    graph = router._build_import_graph(skels)
    idx = SymbolIndex.from_skeletons(skels)

    # All callers ranked by confidence when defined_in='user.py'
    ranked = idx.find_callers("save", defined_in="user.py", import_graph=graph)
    by_path = {c.path: c.confidence for c in ranked}
    assert by_path["user_service.py"] == "high"
    assert by_path["order_service.py"] == "low"

    # Strict mode drops unrelated same-name collisions
    strict = idx.find_callers(
        "save",
        defined_in="user.py",
        import_graph=graph,
        exclude_ambiguous=True,
    )
    strict_paths = {c.path for c in strict}
    assert "user_service.py" in strict_paths
    assert "order_service.py" not in strict_paths


def test_shared_lore_memory_loop_mcp_search_pack_and_cli(tmp_path: Path, capsys) -> None:
    (tmp_path / "billing.py").write_text(
        '"""Billing settlement module."""\n\n'
        "def charge_card(amount_cents: int) -> bool:\n"
        "    return amount_cents > 0\n",
        encoding="utf-8",
    )

    # 1. MCP Tool #18 codelore_lore set -> get -> list
    srv = MCPServer(tmp_path)
    res_set = srv.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "codelore_lore",
                "arguments": {
                    "action": "set",
                    "path": "billing.py",
                    "note": "INVARIANT: Always pass integer cents, never floats.",
                },
            },
        }
    )
    assert res_set is not None
    set_payload = json.loads(res_set["result"]["content"][0]["text"])
    assert set_payload["path"] == "billing.py"
    assert set_payload["total_notes"] == 1
    assert "integer cents" in get_lore_note(tmp_path, "billing.py")

    res_list = srv.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "codelore_lore", "arguments": {"action": "list"}},
        }
    )
    assert res_list is not None
    list_payload = json.loads(res_list["result"]["content"][0]["text"])
    assert list_payload["note_count"] == 1
    assert "billing.py" in list_payload["notes"]

    # 2. codelore_search automatically injects lore_note into hits
    res_search = srv.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "codelore_search",
                "arguments": {"query": "charge_card billing", "top_k": 3},
            },
        }
    )
    assert res_search is not None
    search_payload = json.loads(res_search["result"]["content"][0]["text"])
    assert search_payload["results"][0]["path"] == "billing.py"
    assert "integer cents" in search_payload["results"][0]["lore_note"]

    # 3. pack_workspace automatically injects Lore notes in XML, MD & JSON
    xml_pack = pack_workspace(tmp_path, query="charge_card", fmt="xml")
    assert "<lore_note>INVARIANT: Always pass integer cents, never floats.</lore_note>" in xml_pack.content
    md_pack = pack_workspace(tmp_path, query="charge_card", fmt="md")
    assert "> **Lore note:** INVARIANT: Always pass integer cents, never floats." in md_pack.content
    json_pack = pack_workspace(tmp_path, query="charge_card", fmt="json")
    jp = json.loads(json_pack.content)
    assert jp["files"][0]["lore_note"] == "INVARIANT: Always pass integer cents, never floats."

    # 4. CLI `codelore lore` reads, updates, and deletes notes
    rc = cli_main(["lore", "get", "billing.py", "-w", str(tmp_path)])
    assert rc == 0
    assert "integer cents" in capsys.readouterr().out

    rc_del = cli_main(["lore", "delete", "billing.py", "-w", str(tmp_path)])
    assert rc_del == 0
    capsys.readouterr()
    assert list_lore_notes(tmp_path)["notes"] == {}

    # Direct vault helper sanity check
    set_lore_note(tmp_path, "billing.py", "Keep idempotency key on retries.")
    assert get_lore_note(tmp_path, "billing.py") == "Keep idempotency key on retries."


def test_observatory_poll_debounce_and_parser_metadata(tmp_path: Path) -> None:
    (tmp_path / "app.py").write_text("def run() -> int:\n    return 1\n", encoding="utf-8")
    eng = ASTEngine(tmp_path)
    eng.scan(force=True)
    state = ObservatoryState(tmp_path)

    ov = state.overview()
    assert "parser_backend" in ov
    assert len(ov["mcp_tools"]) == 18

    first = state.poll_changes(min_interval_sec=10.0)
    assert first["changed"] is False
    second = state.poll_changes(min_interval_sec=10.0)
    assert second["changed"] is False
    assert second.get("debounced") is True


def test_sqlite_wal_store_revision_caching_and_core_toolset(tmp_path: Path) -> None:
    from codelore.__main__ import build_parser
    from codelore.integrations import build_client_config
    from codelore.mcp_server import CORE_TOOL_NAMES
    from codelore.web_ui_html import OBSERVATORY_HTML, render_observatory_html

    (tmp_path / "alpha.py").write_text("def compute() -> int:\n    return 7\n", encoding="utf-8")
    (tmp_path / "beta.py").write_text("from alpha import compute\n\ndef run() -> int:\n    return compute()\n", encoding="utf-8")

    eng = ASTEngine(tmp_path)
    eng.scan(force=True)
    assert eng.sqlite_cache_file.is_file()
    rev1 = eng.cache_revision()
    assert rev1 >= 1

    # Unchanged rescan does not bump revision
    eng.scan(force=False)
    assert eng.cache_revision() == rev1

    # Revision-cached SymbolIndex returns exact same instance across MCP calls
    srv_core = MCPServer(tmp_path, toolset="core")
    idx1 = srv_core._symbol_index()
    idx2 = srv_core._symbol_index()
    assert idx1 is idx2

    # Mutating 1 file bumps SQLite revision and invalidates cached SymbolIndex
    (tmp_path / "alpha.py").write_text("def compute() -> int:\n    return 42\n", encoding="utf-8")
    srv_core.router.ast.scan(force=False)
    assert srv_core.router.ast.cache_revision() > rev1
    idx3 = srv_core._symbol_index()
    assert idx3 is not idx1

    # Core toolset exposes exactly 8 lean surgical tools
    listed = srv_core.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert listed is not None
    core_names = {t["name"] for t in listed["result"]["tools"]}
    assert core_names == CORE_TOOL_NAMES
    assert len(core_names) == 8

    # Setup & CLI accept --toolset core
    cfg = build_client_config(tmp_path, "claude", toolset="core")
    assert "--toolset" in cfg["snippet"] and "core" in cfg["snippet"]
    parser = build_parser()
    assert parser.parse_args(["mcp", str(tmp_path), "--toolset", "core"]).toolset == "core"
    assert parser.parse_args(["setup", "vscode", "--toolset", "core"]).toolset == "core"

    # Split static UI assets assemble cleanly
    assert "graphCanvas" in render_observatory_html()
    assert "qtBuild" in OBSERVATORY_HTML


def test_aliased_imports_barrel_reexports_and_mcp_auto_freshness(tmp_path: Path) -> None:
    # 1. TypeScript aliased import + 2-hop barrel re-export
    (tmp_path / "lib").mkdir()
    (tmp_path / "lib" / "auth.ts").write_text(
        "export const verifyJwt = (tok: string): boolean => tok.length > 4;\n",
        encoding="utf-8",
    )
    (tmp_path / "lib" / "index.ts").write_text(
        "export { verifyJwt } from './auth';\n",
        encoding="utf-8",
    )
    (tmp_path / "consumer.ts").write_text(
        "import { verifyJwt as checkToken } from './lib';\n"
        "export const runGuard = (t: string): boolean => checkToken(t);\n",
        encoding="utf-8",
    )

    router = CodeloreRouter(tmp_path, enable_embeddings=False)
    router.ast.scan(force=True)
    skels = router.ast.all_skeletons()
    graph = router._build_import_graph(skels)
    idx = SymbolIndex.from_skeletons(skels)

    assert "lib/index.ts" in graph["consumer.ts"]
    assert "lib/auth.ts" in graph["lib/index.ts"]

    callers = idx.find_callers(
        "verifyJwt",
        defined_in="lib/auth.ts",
        import_graph=graph,
        exclude_ambiguous=True,
    )
    consumer_hits = [c for c in callers if c.path == "consumer.ts"]
    assert consumer_hits, f"Expected aliased/barrel caller in consumer.ts, got {callers}"
    assert all(c.confidence == "high" for c in consumer_hits)

    # 2. MCPServer automatic disk-freshness picks up external edits without rescan=True
    srv = MCPServer(tmp_path, freshness_interval=0.0)
    srv._ensure_index()
    (tmp_path / "newly_added.py").write_text(
        "def brand_new_entrypoint() -> int:\n    return 123\n",
        encoding="utf-8",
    )
    res = srv.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 9,
            "method": "tools/call",
            "params": {
                "name": "codelore_symbol",
                "arguments": {"name": "brand_new_entrypoint"},
            },
        }
    )
    assert res is not None
    payload = json.loads(res["result"]["content"][0]["text"])
    assert payload["count"] == 1
    assert payload["definitions"][0]["path"] == "newly_added.py"


def test_sqlite_fts5_config_literals_and_nested_monorepo(tmp_path: Path) -> None:
    # 1. Config keys & error literals indexed in both SQLite FTS5 and BM25F
    (tmp_path / "cookies.py").write_text(
        'def resolve_cookie_domain(cfg: dict) -> str:\n'
        '    dom = cfg["SESSION_COOKIE_DOMAIN"]\n'
        '    if not dom:\n'
        '        raise InvalidCookieDomainError("Cookie domain cannot contain port")\n'
        '    return dom\n',
        encoding="utf-8",
    )
    (tmp_path / "other.py").write_text("def unrelated_helper() -> int:\n    return 1\n", encoding="utf-8")

    # 2. Nested monorepo: two separate tsconfig.json files both defining "@/*"
    (tmp_path / "apps" / "web" / "src").mkdir(parents=True)
    (tmp_path / "apps" / "web" / "tsconfig.json").write_text(
        '{"compilerOptions": {"baseUrl": ".", "paths": {"@/*": ["src/*"]}}}',
        encoding="utf-8",
    )
    (tmp_path / "apps" / "web" / "src" / "auth.ts").write_text(
        "export const webAuth = () => true;\n",
        encoding="utf-8",
    )
    (tmp_path / "apps" / "web" / "src" / "page.ts").write_text(
        "import { webAuth } from '@/auth';\nexport const render = () => webAuth();\n",
        encoding="utf-8",
    )

    (tmp_path / "packages" / "ui" / "src").mkdir(parents=True)
    (tmp_path / "packages" / "ui" / "tsconfig.json").write_text(
        '{"compilerOptions": {"baseUrl": ".", "paths": {"@/*": ["src/*"]}}}',
        encoding="utf-8",
    )
    (tmp_path / "packages" / "ui" / "src" / "auth.ts").write_text(
        "export const uiAuth = () => false;\n",
        encoding="utf-8",
    )
    (tmp_path / "packages" / "ui" / "src" / "btn.ts").write_text(
        "import { uiAuth } from '@/auth';\nexport const Btn = () => uiAuth();\n",
        encoding="utf-8",
    )

    # Nested Go module under services/pay/go.mod
    (tmp_path / "services" / "pay" / "ledger").mkdir(parents=True)
    (tmp_path / "services" / "pay" / "go.mod").write_text(
        "module github.com/acme/pay\n\ngo 1.22\n",
        encoding="utf-8",
    )
    (tmp_path / "services" / "pay" / "ledger" / "ledger.go").write_text(
        "package ledger\nfunc Post() {}\n",
        encoding="utf-8",
    )
    (tmp_path / "services" / "pay" / "main.go").write_text(
        'package main\nimport "github.com/acme/pay/ledger"\nfunc main() { ledger.Post() }\n',
        encoding="utf-8",
    )

    router = CodeloreRouter(tmp_path, enable_embeddings=False)
    router.ast.scan(force=True)
    skels = router.ast.all_skeletons()

    assert "SESSION_COOKIE_DOMAIN" in skels["cookies.py"].get("literals", [])
    fts_hits = router.ast.fts_candidates(["SESSION_COOKIE_DOMAIN"])
    assert fts_hits and fts_hits[0][0] == "cookies.py"
    ranked = router.rank("SESSION_COOKIE_DOMAIN InvalidCookieDomainError")
    assert ranked[0].path == "cookies.py"

    graph = router._build_import_graph(skels)
    assert "apps/web/src/auth.ts" in graph["apps/web/src/page.ts"]
    assert "packages/ui/src/auth.ts" not in graph["apps/web/src/page.ts"]
    assert "packages/ui/src/auth.ts" in graph["packages/ui/src/btn.ts"]
    assert "services/pay/ledger/ledger.go" in graph["services/pay/main.go"]


def test_breaking_ast_signature_detector_hooks_report_and_mcp_resources_prompts(tmp_path: Path) -> None:
    import shutil
    import subprocess

    from codelore.integrations import export_standalone_report, install_git_hooks
    from codelore.review import review_changes

    (tmp_path / "billing.py").write_text(
        "def charge_card(amount_cents: int) -> bool:\n    return amount_cents > 0\n",
        encoding="utf-8",
    )
    (tmp_path / "checkout.py").write_text(
        "from billing import charge_card\n\ndef pay() -> bool:\n    return charge_card(500)\n",
        encoding="utf-8",
    )

    # 1. MCP Resources & Prompts protocol compliance
    srv = MCPServer(tmp_path)
    init_resp = srv.handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init_resp is not None
    caps = init_resp["result"]["capabilities"]
    assert "resources" in caps and "prompts" in caps

    res_list = srv.handle_message({"jsonrpc": "2.0", "id": 2, "method": "resources/list"})
    assert res_list is not None
    uris = {r["uri"] for r in res_list["result"]["resources"]}
    assert {"codelore://map", "codelore://lore", "codelore://health"} == uris

    res_map = srv.handle_message(
        {"jsonrpc": "2.0", "id": 3, "method": "resources/read", "params": {"uri": "codelore://map"}}
    )
    assert res_map is not None
    assert "charge_card" in res_map["result"]["contents"][0]["text"]

    pr_list = srv.handle_message({"jsonrpc": "2.0", "id": 4, "method": "prompts/list"})
    assert pr_list is not None
    pnames = {p["name"] for p in pr_list["result"]["prompts"]}
    assert {"investigate_bug", "pre_pr_review", "onboard_repo"} == pnames

    pr_get = srv.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 5,
            "method": "prompts/get",
            "params": {"name": "investigate_bug", "arguments": {"query": "charge_card"}},
        }
    )
    assert pr_get is not None
    assert "billing.py" in pr_get["result"]["messages"][0]["content"]["text"]

    # 2. Standalone shareable HTML report
    rep = export_standalone_report(tmp_path, tmp_path / "arch.html")
    assert Path(rep["output_file"]).is_file()
    html_out = (tmp_path / "arch.html").read_text(encoding="utf-8")
    assert "billing.py" in html_out and "Architecture &amp; Health Report" in html_out

    # 3. Git hooks + AST-diff breaking-signature detection (when git is on PATH)
    if shutil.which("git") is None:
        return
    subprocess.run(["git", "-C", str(tmp_path), "init"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(tmp_path), "config", "user.email", "t@example.com"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(tmp_path), "config", "user.name", "Tester"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(tmp_path), "add", "billing.py", "checkout.py"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-m", "initial billing"], check=True, capture_output=True)

    hook_path = install_git_hooks(tmp_path, hook="pre-push", strict=True)
    assert hook_path.is_file() and "codelore review . --strict" in hook_path.read_text(encoding="utf-8")

    # Introduce a breaking required parameter without updating checkout.py
    (tmp_path / "billing.py").write_text(
        "def charge_card(amount_cents: int, currency: str) -> bool:\n    return amount_cents > 0 and bool(currency)\n",
        encoding="utf-8",
    )
    rev = review_changes(tmp_path)
    assert rev["verdict"] == "BLOCK"
    assert any(f["category"] == "breaking_api" and f["severity"] == "critical" for f in rev["findings"])



