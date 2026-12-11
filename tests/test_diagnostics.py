"""Tests for codelore.diagnostics, secret redaction in pack, MCP #11/#12, and CLI health/trace."""
from __future__ import annotations

import json
from pathlib import Path

from codelore.__main__ import build_parser, main
from codelore.ast_engine import ASTEngine
from codelore.diagnostics import (
    architecture_health,
    compute_layers,
    find_cycles,
    find_orphans,
    redact_secrets,
    scan_secrets_text,
    trace_flow,
)
from codelore.mcp_server import MCPServer
from codelore.pack import pack_workspace
from codelore.router import CodeloreRouter
from codelore.symbol_index import SymbolIndex


def _make_cyclic_repo(root: Path) -> None:
    (root / "a.py").write_text(
        '"""Module A."""\nfrom b import func_b\n\ndef func_a():\n    return func_b()\n',
        encoding="utf-8",
    )
    (root / "b.py").write_text(
        '"""Module B."""\nfrom a import func_a\n\ndef func_b():\n    return func_a()\n',
        encoding="utf-8",
    )
    (root / "entry.py").write_text(
        '"""Entrypoint."""\nfrom a import func_a\n\ndef start():\n    return func_a()\n',
        encoding="utf-8",
    )
    (root / "orphan_mod.py").write_text(
        '"""Unreferenced helper."""\n\ndef unused_helper():\n    return 42\n',
        encoding="utf-8",
    )
    (root / "secrets_demo.py").write_text(
        '"""Demo with realistic-shaped credential."""\n'
        'AWS_KEY = "AKIAQWERTY7892MNOPQR"\n'
        'PLACEHOLDER_KEY = "api_key_example_placeholder_12345"\n',
        encoding="utf-8",
    )


def test_find_cycles_and_layers() -> None:
    graph = {
        "entry.py": {"a.py"},
        "a.py": {"b.py"},
        "b.py": {"a.py", "leaf.py"},
        "leaf.py": set(),
    }
    cycles = find_cycles(graph)
    assert cycles == [["a.py", "b.py", "a.py"]]

    layers = compute_layers(graph.keys(), graph)
    assert layers["entry.py"] == 0
    assert layers["a.py"] == layers["b.py"] == 1
    assert layers["leaf.py"] == 2


def test_secret_scan_and_redaction() -> None:
    sample = (
        'aws = "AKIAQWERTY7892MNOPQR"\n'
        'gh = "ghp_AbCdEfGhIjKlMnOpQrStUvWxYz1234"\n'
        'fake = "AKIA0000000000000000"\n'
        'ignored = "AKIAZXCVBN4567LKJHGF"  # codelore:ignore-secret\n'
    )
    hits = scan_secrets_text(sample, relpath="cfg.py")
    kinds = {h["kind"] for h in hits}
    assert "aws_access_key" in kinds
    assert "github_token" in kinds
    assert len(hits) == 2
    assert all("QWERTY7892" not in h["preview"] for h in hits)

    redacted, count = redact_secrets(sample)
    assert count == 2
    assert "[REDACTED:aws_access_key]" in redacted
    assert "[REDACTED:github_token]" in redacted
    assert "AKIAQWERTY7892MNOPQR" not in redacted
    assert "AKIAZXCVBN4567LKJHGF" in redacted


def test_health_orphans_trace_and_pack_redaction(tmp_path: Path) -> None:
    _make_cyclic_repo(tmp_path)
    engine = ASTEngine(tmp_path)
    engine.scan()
    skels = engine.all_skeletons()
    router = CodeloreRouter(tmp_path, enable_embeddings=False)
    graph = router._build_import_graph(skels)
    idx = SymbolIndex.from_skeletons(skels)

    orphans = find_orphans(skels, graph)
    assert "orphan_mod.py" in orphans

    health = architecture_health(tmp_path, skels, graph)
    assert health["summary"]["cycles"] == 1
    assert health["summary"]["secrets"] >= 1
    assert health["score"] < 100
    assert "flowchart LR" in health["architecture"]["mermaid"]
    assert health["hotspots"]

    # Path trace: entry.py -> b.py via a.py
    tr = trace_flow(graph, idx, "entry.py", target="b.py")
    assert tr["found"] is True
    assert tr["hops"] == 2
    assert tr["paths"][0] == ["entry.py", "a.py", "b.py"]

    # Downstream tree trace from symbol name
    tr_down = trace_flow(graph, idx, "start")
    assert tr_down["mode"] == "downstream"
    assert "b.py" in tr_down["subgraph_nodes"]

    # Pack automatically redacts secrets by default
    pk = pack_workspace(tmp_path, query="AWS_KEY", budget_tokens=4000, fmt="xml", redact=True)
    assert pk.secrets_redacted >= 1
    assert "AKIAQWERTY7892MNOPQR" not in pk.content
    assert "[REDACTED:aws_access_key]" in pk.content


def test_mcp_health_trace_and_cli(tmp_path: Path, capsys) -> None:
    _make_cyclic_repo(tmp_path)
    srv = MCPServer(tmp_path)
    listed = srv.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert listed is not None
    names = {t["name"] for t in listed["result"]["tools"]}
    assert "codelore_health" in names
    assert "codelore_trace" in names
    assert len(names) == 12

    h_res = srv.call_tool("codelore_health", {})
    assert not h_res["isError"]
    h_data = json.loads(h_res["content"][0]["text"])
    assert h_data["summary"]["cycles"] == 1

    t_res = srv.call_tool("codelore_trace", {"source": "entry.py", "target": "b.py"})
    assert not t_res["isError"]
    t_data = json.loads(t_res["content"][0]["text"])
    assert t_data["found"] is True
    assert t_data["hops"] == 2

    # CLI parser & execution
    parser = build_parser()
    assert parser.parse_args(["health", str(tmp_path), "--json"]).cmd == "health"
    assert parser.parse_args(["trace", str(tmp_path), "entry.py", "b.py"]).cmd == "trace"

    rc_h = main(["health", str(tmp_path), "--json"])
    assert rc_h == 0
    out_h = json.loads(capsys.readouterr().out)
    assert "score" in out_h

    rc_t = main(["trace", str(tmp_path), "entry.py", "b.py", "--json"])
    assert rc_t == 0
    out_t = json.loads(capsys.readouterr().out)
    assert out_t["paths"][0] == ["entry.py", "a.py", "b.py"]
