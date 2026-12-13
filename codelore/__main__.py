"""codelore top-level CLI.

Subcommands:
    init          - one-shot first-run warmup (AST + semantic + embeddings)
    scan          - run Phase 1 (AST extraction & caching)
    semantic      - run Phase 2 (encoder compression & caching)
    show          - print cached skeleton for one file
    semantic-show - print cached semantic summary for one file
    find          - locate symbol definitions across all indexed languages
    callers       - find callers, subclasses, and imports of a symbol
    impact        - compute multi-hop blast-radius impact for a file or symbol
    health        - architecture health score, circular deps, hotspots, secret scan
    trace         - trace call/import execution paths between files or symbols
    wiki          - generate a zero-LLM living DeepWiki & guided onboarding guide
    coupling      - detect hidden git temporal coupling & bus-factor knowledge silos
    pr-report     - CI/GitHub Actions PR blast-radius, health & secret gate report
    wrap          - pipe AST-ranked, secret-redacted codebase context into any CLI
    pack          - build a query-focused, token-budgeted context pack
    setup         - configure MCP for VS Code, Claude, Cursor, Codex, Gemini, Zed, etc.
    mcp           - start the zero-dep MCP stdio server (Claude Code / Cursor / Codex)
    ui            - launch the zero-dep local Observatory web UI (graph, search, pack, MCP)
    status        - list available models on the configured backend
    chat          - start the interactive REPL (Phase 3+4)
    gui           - launch the desktop app
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from .ast_engine import ASTEngine
from .config import CodeloreConfig
from .llm_client import create_client
from .semantic import SemanticEngine


def _resolve_workspace(value: str) -> str:
    try:
        engine = ASTEngine(value)
        return str(engine.workspace)
    except (NotADirectoryError, FileNotFoundError) as exc:
        raise SystemExit(f"ERROR: {exc}") from exc


def _load_config(args: argparse.Namespace) -> CodeloreConfig:
    try:
        workspace = getattr(args, "workspace", None) or os.getcwd()
        return CodeloreConfig.load(workspace, config_file=args.config)
    except ValueError as exc:
        raise SystemExit(f"ERROR: {exc}") from exc


def _cmd_scan(args: argparse.Namespace) -> int:
    engine = ASTEngine(_resolve_workspace(args.workspace))
    r = engine.scan(force=args.force)
    print(f"Workspace : {r.workspace}")
    print(f"Cache     : {r.cache_path}")
    print(f"  parsed : {r.parsed}")
    print(f"  cached : {r.cached}")
    print(f"  errors : {r.errors}")
    print(f"  total  : {r.total}")
    if r.errors:
        print("\nFiles with errors:")
        for f in r.files:
            if f.status == "error":
                print(f"  - {f.path}: {f.error}")
        return 1
    return 0


def _cmd_semantic(args: argparse.Namespace) -> int:
    config = _load_config(args)
    engine = SemanticEngine(
        _resolve_workspace(args.workspace),
        encoder_model=args.model,
        timeout_s=args.timeout,
        config=config,
    )
    if args.verbose:
        print(f"[semantic] encoder={engine.model}  backend={config.backend}  workspace={engine.ast.workspace}")
    r = engine.process(force=args.force, verbose=args.verbose)
    print(r.as_text())
    return 1 if r.errors else 0


def _cmd_show(args: argparse.Namespace) -> int:
    engine = ASTEngine(_resolve_workspace(args.workspace))
    skel = engine.get_skeleton(args.relpath.replace("\\", "/"))
    if skel is None:
        print(f"No cached skeleton found for '{args.relpath}'. Run 'scan' first.", file=sys.stderr)
        return 1
    print(json.dumps(skel, indent=2, ensure_ascii=False))
    return 0


def _cmd_semantic_show(args: argparse.Namespace) -> int:
    config = _load_config(args)
    engine = SemanticEngine(_resolve_workspace(args.workspace), encoder_model=args.model, config=config)
    sem = engine.get_semantic(args.relpath.replace("\\", "/"))
    if sem is None:
        print(
            f"No cached semantic summary found for '{args.relpath}'. Run 'semantic' first.",
            file=sys.stderr,
        )
        return 1
    print(json.dumps(sem, indent=2, ensure_ascii=False))
    return 0


def _cmd_init(args: argparse.Namespace) -> int:
    """One-shot warmup: AST scan -> semantic encode -> embeddings.

    This is the first-run fast path so `codelore chat` opens fully indexed.
    Every stage degrades gracefully if the backend or a given model is absent.
    """
    from .router import CodeloreRouter  # deferred: heavier imports

    ws = _resolve_workspace(args.workspace)
    config = _load_config(args)
    router = CodeloreRouter(ws, config=config)

    print(f"Workspace : {router.ast.workspace}")

    r = router.ast.scan(force=args.force)
    print(f"[ast]      parsed={r.parsed} cached={r.cached} errors={r.errors} total={r.total}")
    if r.errors:
        for f in r.files:
            if f.status == "error":
                print(f"  - {f.path}: {f.error}")

    if not router.client.healthy():
        print(f"[init] {config.backend} unreachable - skipping semantic + embeddings.")
        print(
            "[init] start your model server, then `codelore init --force` to complete indexing."
        )
        return 1 if r.errors else 0

    s = router.semantic.process(force=args.force, verbose=args.verbose)
    print(f"[semantic] generated={s.generated} cached={s.cached} "
          f"skipped={s.skipped} errors={s.errors}")

    if router.embedder and router.embedder.enabled:
        router.embedder.ensure_embeddings(verbose=False)
        print(f"[embed]    {router.ranking_mode} ranking active ({router.embedder.embed_model})")
    else:
        print("[embed]    no embedding model detected - lexical ranking only")

    print("[init] done. Run: codelore chat")
    return 1 if (r.errors or s.errors) else 0


def _cmd_status(args: argparse.Namespace) -> int:
    config = _load_config(args)
    client = create_client(config)
    healthy = client.healthy()
    print(f"{config.backend} : {'reachable' if healthy else 'UNREACHABLE'} @ {client.base_url}")
    if healthy:
        models = client.list_models()
        print(f"Models available ({len(models)}):")
        for name in sorted(models):
            print(f"  - {name}")
        return 0
    print("Start your model server (e.g. `ollama serve`), then retry.")
    return 1


def _cmd_ui(args: argparse.Namespace) -> int:
    from .web_ui import serve_ui

    ws = _resolve_workspace(args.workspace or os.getcwd())
    return serve_ui(ws, host=args.host, port=args.port, open_browser=not args.no_open)


def _cmd_gui(args: argparse.Namespace) -> int:
    from .gui import main as gui_main  # deferred: tkinter only needed for `gui`

    return gui_main()


def _cmd_chat(args: argparse.Namespace) -> int:
    ws = _resolve_workspace(args.workspace or os.getcwd())
    config = _load_config(args)
    try:
        from .repl import Repl  # deferred so other subcommands don't import it unnecessarily
    except ImportError as exc:
        print(f"ERROR: REPL dependencies unavailable: {exc}", file=sys.stderr)
        return 2
    app = Repl(ws, config=config)
    return app.run()


def _cmd_find(args: argparse.Namespace) -> int:
    from .symbol_index import SymbolIndex

    ws = _resolve_workspace(args.workspace)
    engine = ASTEngine(ws)
    if args.rescan or not engine.all_skeletons():
        engine.scan()
    idx = SymbolIndex.from_skeletons(engine.all_skeletons())
    defs = idx.find_symbol(args.symbol, exact=args.exact, kind=args.kind, limit=args.limit)
    if args.json:
        print(json.dumps([d.to_dict() for d in defs], indent=2, ensure_ascii=False))
        return 0 if defs else 1
    if not defs:
        print(f"No definitions found for '{args.symbol}'.")
        return 1
    for d in defs:
        sig = d.signature if d.signature else ""
        print(f"  {d.path}:{d.lineno}-{d.end_lineno}  [{d.kind}]  {d.qualname}{sig}")
    return 0


def _cmd_callers(args: argparse.Namespace) -> int:
    from .symbol_index import SymbolIndex

    ws = _resolve_workspace(args.workspace)
    engine = ASTEngine(ws)
    if args.rescan or not engine.all_skeletons():
        engine.scan()
    idx = SymbolIndex.from_skeletons(engine.all_skeletons())
    refs = idx.find_callers(args.symbol, limit=args.limit)
    if args.json:
        print(json.dumps([r.to_dict() for r in refs], indent=2, ensure_ascii=False))
        return 0 if refs else 1
    if not refs:
        print(f"No callers/references found for '{args.symbol}'.")
        return 1
    for r in refs:
        print(f"  {r.path}:{r.lineno}  [{r.kind}]  {r.caller} -> {args.symbol}")
    return 0


def _cmd_pack(args: argparse.Namespace) -> int:
    from pathlib import Path

    from .pack import pack_workspace

    ws = _resolve_workspace(args.workspace or os.getcwd())
    res = pack_workspace(
        ws,
        query=args.query or "",
        budget_tokens=args.budget,
        max_files=args.top,
        fmt=args.format,
        include_map=not args.no_map,
        redact=not args.no_redact,
    )
    redact_note = f", {res.secrets_redacted} secret(s) redacted" if res.secrets_redacted else ""
    if args.output:
        Path(args.output).write_text(res.content, encoding="utf-8")
        print(
            f"[pack] wrote {args.output} ({len(res.files_included)}/{res.total_workspace_files} files, "
            f"~{res.estimated_tokens} tok vs ~{res.workspace_tokens} tok full, "
            f"{res.compression_ratio:.1f}x smaller{redact_note})"
        )
    else:
        print(res.content)
        if args.stats:
            print(
                f"[pack] {len(res.files_included)}/{res.total_workspace_files} files | "
                f"~{res.estimated_tokens} tok (~{res.compression_ratio:.1f}x compression{redact_note})",
                file=sys.stderr,
            )
    return 0


def _cmd_mcp(args: argparse.Namespace) -> int:
    from .mcp_server import MCPServer

    ws = _resolve_workspace(args.workspace or os.getcwd())
    server = MCPServer(ws, toolset=getattr(args, "toolset", "full"))
    return server.serve_stdio()


def _cmd_impact(args: argparse.Namespace) -> int:
    from .router import CodeloreRouter
    from .symbol_index import SymbolIndex

    ws = _resolve_workspace(args.workspace)
    router = CodeloreRouter(ws, enable_embeddings=False)
    if args.rescan or not router.ast.all_skeletons():
        router.ast.scan()
    skels = router.ast.all_skeletons()
    graph = router._build_import_graph(skels)
    idx = SymbolIndex.from_skeletons(skels)
    report = idx.impact_analysis(args.target, graph, max_depth=args.depth)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    print(f"Target   : {report['target']} ({report['target_kind']})")
    print(f"Seeds    : {', '.join(report['seed_files']) or '(none)'}")
    print(f"Risk     : {report['risk_level']} ({report['total_impacted_files']} impacted file(s))")
    if report["direct_dependents"]:
        print("Direct dependents (hop 1):")
        for p in report["direct_dependents"]:
            print(f"  - {p}")
    if report["transitive_dependents"]:
        print("Transitive dependents:")
        for item in report["transitive_dependents"]:
            print(f"  - {item['path']} (hop {item['hops']})")
    if report["affected_tests"]:
        print("Affected tests:")
        for t in report["affected_tests"]:
            print(f"  - {t}")
    return 0


def _cmd_health(args: argparse.Namespace) -> int:
    from .diagnostics import architecture_health
    from .router import CodeloreRouter
    from .symbol_index import SymbolIndex

    ws = _resolve_workspace(args.workspace or os.getcwd())
    router = CodeloreRouter(ws, enable_embeddings=False)
    if args.rescan or not router.ast.all_skeletons():
        router.ast.scan()
    skels = router.ast.all_skeletons()
    graph = router._build_import_graph(skels)
    idx = SymbolIndex.from_skeletons(skels)
    ref_graph = idx.reference_graph()
    pr = router._graph_scores(skels, dict.fromkeys(skels, 1.0)) if any(graph.values()) else {}
    report = architecture_health(
        ws, skels, graph, ref_graph=ref_graph, pagerank=pr, include_secrets=not args.no_secrets
    )
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    if args.mermaid:
        print(report["architecture"]["mermaid"])
        return 0
    s = report["summary"]
    print(f"Architecture Health : {report['score']}/100 (Grade {report['grade']})")
    print(
        f"Summary             : {s['files']} files, {s['edges']} edges, "
        f"{s['layers']} layers, {s['cycles']} cycle(s), {s['orphans']} orphan(s), {s['secrets']} secret(s)"
    )
    if report["cycles"]:
        print("\nCircular dependencies:")
        for cyc in report["cycles"][:10]:
            print("  - " + " -> ".join(cyc))
    if report["hotspots"]:
        print("\nTop hotspots (churn x coupling x complexity):")
        for h in report["hotspots"][:8]:
            print(
                f"  - {h['path']}  score={h['score']} [{h['risk']}]  "
                f"commits={h['commits']} in={h['in_degree']} out={h['out_degree']}"
            )
    if report["secrets"]:
        print("\nPotential hardcoded secrets:")
        for sec in report["secrets"][:10]:
            print(f"  - {sec['path']}:{sec['line']}  [{sec['kind']}]  {sec['preview']}")
    return 0


def _cmd_trace(args: argparse.Namespace) -> int:
    from .diagnostics import trace_flow
    from .router import CodeloreRouter
    from .symbol_index import SymbolIndex

    ws = _resolve_workspace(args.workspace)
    router = CodeloreRouter(ws, enable_embeddings=False)
    if args.rescan or not router.ast.all_skeletons():
        router.ast.scan()
    skels = router.ast.all_skeletons()
    graph = router._build_import_graph(skels)
    idx = SymbolIndex.from_skeletons(skels)
    report = trace_flow(graph, idx, args.source, target=args.target, max_depth=args.depth)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0 if report.get("found") else 1
    if args.mermaid:
        print(report["mermaid"])
        return 0
    if not report.get("found"):
        print(f"No trace path found from '{args.source}'" + (f" to '{args.target}'." if args.target else "."))
        return 1
    if report["mode"] == "path":
        print(f"Shortest path ({report['hops']} hop(s)):")
        for path in report["paths"]:
            print("  " + " -> ".join(path))
    else:
        print(f"Downstream flow from {report['source']} ({len(report['subgraph_nodes'])} files):")
        for lvl, nodes in report["levels"].items():
            print(f"  hop {lvl}: {', '.join(nodes)}")
    return 0


def _cmd_wiki(args: argparse.Namespace) -> int:
    from pathlib import Path

    from .diagnostics import architecture_health, build_deep_wiki
    from .router import CodeloreRouter
    from .symbol_index import SymbolIndex

    ws = _resolve_workspace(args.workspace or os.getcwd())
    router = CodeloreRouter(ws, enable_embeddings=False)
    if args.rescan or not router.ast.all_skeletons():
        router.ast.scan()
    skels = router.ast.all_skeletons()
    graph = router._build_import_graph(skels)
    idx = SymbolIndex.from_skeletons(skels)
    pr = router._graph_scores(skels, dict.fromkeys(skels, 1.0)) if any(graph.values()) else {}
    hl = architecture_health(ws, skels, graph, ref_graph=idx.reference_graph(), pagerank=pr)
    wiki = build_deep_wiki(ws, skels, graph, idx, pagerank=pr, health=hl)
    text = json.dumps(wiki, indent=2, ensure_ascii=False) if args.json else str(wiki["markdown"])
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"[wiki] wrote {args.output} ({len(wiki['pages'])} cluster page(s))")
    else:
        print(text)
    return 0


def _cmd_coupling(args: argparse.Namespace) -> int:
    from .diagnostics import git_history_analysis
    from .router import CodeloreRouter
    from .symbol_index import SymbolIndex

    ws = _resolve_workspace(args.workspace or os.getcwd())
    router = CodeloreRouter(ws, enable_embeddings=False)
    if args.rescan or not router.ast.all_skeletons():
        router.ast.scan()
    skels = router.ast.all_skeletons()
    graph = router._build_import_graph(skels)
    idx = SymbolIndex.from_skeletons(skels)
    static_edges = {(s, d) for s, ds in graph.items() for d in ds if s != d}
    for s, ds in idx.reference_graph().items():
        for d in ds:
            if s != d:
                static_edges.add((s, d))
    rep = git_history_analysis(
        ws, max_commits=args.commits, valid_files=set(skels), static_edges=static_edges
    )
    if args.json:
        print(json.dumps(rep, indent=2, ensure_ascii=False))
        return 0
    print(f"Commits analyzed    : {rep['commits_analyzed']}")
    print(f"Temporal couplings  : {len(rep['temporal_coupling'])}")
    for c in rep["temporal_coupling"][:12]:
        tag = "HIDDEN" if c["hidden"] else "static"
        print(f"  - {c['file_a']} <-> {c['file_b']}  ({c['coupling_pct']}%, {c['co_commits']} commits) [{tag}]")
    if rep["knowledge_silos"]:
        print("\nBus-factor knowledge silos:")
        for s in rep["knowledge_silos"][:10]:
            print(f"  - {s['path']}  {s['primary_author']} ({s['ownership_pct']}%, {s['commits']} commits)")
    return 0


def _cmd_setup(args: argparse.Namespace) -> int:
    """Detect installed CLIs/editors or print/write native MCP config for 10 clients."""
    from .integrations import build_client_config, detect_installed_tools

    ws = _resolve_workspace(args.workspace or os.getcwd())
    client = args.client
    if client == "detect":
        found = detect_installed_tools(ws)
        if not found:
            print("No supported AI CLIs or editors detected on PATH.")
            print("Supported clients: vscode, claude, cursor, codex, gemini, windsurf, zed, cline, opencode, antigravity")
            return 0
        print(f"Detected {len(found)} tool(s) for workspace {ws}:")
        for item in found:
            status = "configured" if item["configured"] else "ready"
            print(f"  - {item['name']:<12} [{status}]  ->  {item['setup_cmd']}")
        return 0

    try:
        res = build_client_config(
            ws,
            client,
            use_python=args.use_python,
            write=args.write,
            toolset=getattr(args, "toolset", "full"),
        )
    except ValueError as exc:
        print(f"[setup] {exc}", file=sys.stderr)
        return 1

    if client == "claude":
        print("Claude Code (CLI one-liner):")
        print(f"  {res['claude_cli']}")
        print("\nOr workspace .mcp.json:")
        print(res["snippet"])
    elif client == "vscode":
        print("VS Code Copilot (.vscode/mcp.json):")
        print(res["snippet"])
    elif client == "cursor":
        print("Cursor (.cursor/mcp.json):")
        print(res["snippet"])
    elif client == "gemini":
        print("Gemini CLI (.gemini/settings.json):")
        print(res["snippet"])
    elif client == "codex":
        print("Codex (~/.codex/config.toml):")
        print(res["snippet"], end="")
    else:
        print(f"{client.capitalize()} MCP config:")
        print(res["snippet"])

    if res["written_path"]:
        print(f"\n[setup] wrote MCP server entry to {res['written_path']}")
    return 0


def _cmd_pr_report(args: argparse.Namespace) -> int:
    from pathlib import Path

    from .integrations import generate_pr_report

    ws = _resolve_workspace(args.workspace or os.getcwd())
    rep = generate_pr_report(
        ws,
        base_ref=args.base or "",
        fail_on_secrets=args.fail_on_secrets,
        fail_on_cycles=args.fail_on_cycles,
        min_health=args.min_health,
    )
    out_text = json.dumps(rep, indent=2, ensure_ascii=False) if args.json else str(rep["markdown"])
    if args.output:
        Path(args.output).write_text(out_text, encoding="utf-8")
        print(f"[pr-report] wrote {args.output} (health={rep['health_score']}/100, ok={rep['ok']})")
    else:
        print(out_text)
    return 0 if rep["ok"] else 1


def _cmd_wrap(args: argparse.Namespace) -> int:
    """Pipe AST-ranked, secret-redacted codebase context into any external CLI via stdin."""
    import subprocess

    from .pack import pack_workspace

    cmd = list(args.command or [])
    if cmd and cmd[0] == "--":
        cmd = cmd[1:]
    if not cmd:
        print("ERROR: provide a target command after -- (e.g. codelore wrap -q 'auth' -- claude)", file=sys.stderr)
        return 2
    ws = _resolve_workspace(args.workspace or os.getcwd())
    pack = pack_workspace(
        ws,
        query=args.query or "",
        budget_tokens=args.budget,
        max_files=args.top,
        fmt=args.format,
        redact=not args.no_redact,
    )
    prompt_prefix = f"Question/Task: {args.query}\n\n" if args.query else ""
    payload = prompt_prefix + pack.content
    proc = subprocess.run(cmd, input=payload, text=True)
    return int(proc.returncode)


def _cmd_review(args: argparse.Namespace) -> int:
    from pathlib import Path

    from .review import review_changes

    ws = _resolve_workspace(args.workspace or os.getcwd())
    rep = review_changes(ws, base_ref=args.base or "", strict=args.strict)
    text = json.dumps(rep, indent=2, ensure_ascii=False) if args.json else str(rep["markdown"])
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"[review] wrote {args.output} (verdict={rep['verdict']}, findings={len(rep['findings'])})")
    else:
        print(text)
    return 0 if rep["ok"] else 1


def _cmd_export_vault(args: argparse.Namespace) -> int:
    from pathlib import Path

    from .integrations import export_vault

    ws = _resolve_workspace(args.workspace or os.getcwd())
    default_name = ".codelore_obsidian_vault" if args.cmd == "export-obsidian" else ".codelore_vault"
    out_dir = args.output or str(Path(ws) / default_name)
    res = export_vault(ws, out_dir)
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(f"[vault] exported {res['notes_written']} notes + Architecture.canvas -> {res['output_dir']}")
        print("[vault] start at Home.md or Architecture.canvas")
    return 0


def _cmd_watch(args: argparse.Namespace) -> int:
    from .ast_engine import watch_workspace

    ws = _resolve_workspace(args.workspace or os.getcwd())
    watch_workspace(
        ws,
        interval=args.interval,
        max_cycles=args.max_cycles,
        quiet=args.quiet,
    )
    return 0


def _cmd_search(args: argparse.Namespace) -> int:
    from .router import CodeloreRouter

    ws = _resolve_workspace(args.workspace or os.getcwd())
    router = CodeloreRouter(ws, enable_embeddings=False)
    if args.rescan or not router.ast.all_skeletons():
        router.ast.scan()
    hits = router.rank(args.query)[: max(1, int(args.top))]
    if args.json:
        payload = [
            {
                "path": h.path,
                "score": round(h.score, 4),
                "graph_score": round(h.graph_score, 4) if h.graph_score is not None else None,
                "matches": list(h.matches),
            }
            for h in hits
        ]
        print(json.dumps({"query": args.query, "workspace": str(ws), "results": payload}, indent=2, ensure_ascii=False))
        return 0
    if not hits:
        print(f"No matching files found for {args.query!r}.")
        return 0
    for i, h in enumerate(hits, 1):
        match_str = f"  ({', '.join(h.matches[:4])})" if h.matches else ""
        print(f"  {i:2d}. {h.path}  [{h.score:.3f}]{match_str}")
    return 0


def _cmd_install_ci(args: argparse.Namespace) -> int:
    from .integrations import install_github_pr_workflow

    ws = _resolve_workspace(args.workspace or os.getcwd())
    path = install_github_pr_workflow(ws, overwrite=args.force)
    print(f"[ci] wrote GitHub PR workflow -> {path}")
    return 0


def _cmd_install_hooks(args: argparse.Namespace) -> int:
    from .integrations import install_git_hooks

    ws = _resolve_workspace(args.workspace or os.getcwd())
    try:
        path = install_git_hooks(ws, hook=args.hook, strict=args.strict, force=args.force)
    except (ValueError, FileExistsError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"[hooks] installed git {args.hook} guard -> {path}")
    return 0


def _cmd_export_report(args: argparse.Namespace) -> int:
    from .integrations import export_standalone_report

    ws = _resolve_workspace(args.workspace or os.getcwd())
    res = export_standalone_report(ws, output_file=args.output)
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(
            f"[report] wrote standalone HTML report -> {res['output_file']} "
            f"({res['files']} files, health {res['health_score']}/100 {res['health_grade']})"
        )
    return 0


def _cmd_lore(args: argparse.Namespace) -> int:
    from .vault import get_lore_note, list_lore_notes, set_lore_note

    ws = _resolve_workspace(args.workspace or os.getcwd())
    action = args.action
    if action == "list":
        data = list_lore_notes(ws)
        if args.json:
            print(json.dumps(data, indent=2, ensure_ascii=False))
        elif data["notes"]:
            stale_set = {s["path"] for s in (data.get("stale_notes") or [])}
            for p, txt in sorted(data["notes"].items()):
                first = txt.splitlines()[0][:90]
                tag = " [STALE]" if p in stale_set else ""
                print(f"  {p}{tag} -> {first}")
        else:
            print("No Lore Notes saved yet. Run: codelore lore set <file> '<note>'")
        return 0
    if not args.path:
        print("ERROR: path is required for get/set/delete", file=sys.stderr)
        return 2
    if action == "get":
        note = get_lore_note(ws, args.path)
        if args.json:
            print(json.dumps({"path": args.path, "note": note}, indent=2, ensure_ascii=False))
        else:
            print(note or "(no note)")
        return 0
    note_val = args.note or "" if action == "set" else ""
    res = set_lore_note(ws, args.path, note_val)
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(f"[lore] {'saved' if res['note'] else 'cleared'} note for {res['path']}")
    return 0


def _add_config_flag(sp: argparse.ArgumentParser) -> None:
    sp.add_argument(
        "--config",
        default=None,
        help="Config file (TOML/JSON). Default: $CODELORE_CONFIG or ./codelore.toml/json",
    )


def build_parser() -> argparse.ArgumentParser:
    from . import __version__

    p = argparse.ArgumentParser(prog="codelore", description="codelore — Local Codebase Knowledge Vault & MCP Server")
    p.add_argument("-V", "--version", action="version", version=f"codelore {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("search", help="Hybrid SQLite FTS5 BM25F + PageRank codebase search")
    sp.add_argument("query", help="Natural-language query or symbol/concept to search")
    sp.add_argument("workspace", nargs="?", default=".", help="Workspace directory (default: cwd)")
    sp.add_argument("-k", "--top", "--limit", dest="top", type=int, default=10, help="Max results (default: 10)")
    sp.add_argument("--rescan", action="store_true", help="Force incremental AST rescan before search")
    sp.add_argument("--json", action="store_true", help="Output structured JSON")
    sp.set_defaults(fn=_cmd_search)

    sp = sub.add_parser("init", help="First-run warmup: scan + semantic + embeddings")
    sp.add_argument("workspace")
    sp.add_argument("--force", action="store_true", help="Recompute even if unchanged")
    sp.add_argument("--verbose", action="store_true", help="Print one line per file as it is processed")
    _add_config_flag(sp)
    sp.set_defaults(fn=_cmd_init)

    sp = sub.add_parser("scan", help="Phase 1: extract AST skeletons")
    sp.add_argument("workspace")
    sp.add_argument("--force", action="store_true")
    _add_config_flag(sp)
    sp.set_defaults(fn=_cmd_scan)

    sp = sub.add_parser("semantic", help="Phase 2: encode semantics via the model backend")
    sp.add_argument("workspace")
    sp.add_argument("--model", default=None, help="Encoder model name (default: config / env / qwen3:0.6b)")
    sp.add_argument("--force", action="store_true", help="Recompute all summaries even if unchanged")
    sp.add_argument("--timeout", type=int, default=300, help="Per-request read timeout in seconds")
    sp.add_argument("--verbose", action="store_true", help="Print one line per file as it is processed")
    _add_config_flag(sp)
    sp.set_defaults(fn=_cmd_semantic)

    sp = sub.add_parser("show", help="Print cached AST skeleton for one file")
    sp.add_argument("workspace")
    sp.add_argument("relpath", help="Workspace-relative file path (forward or back slashes)")
    _add_config_flag(sp)
    sp.set_defaults(fn=_cmd_show)

    sp = sub.add_parser("semantic-show", help="Print cached semantic summary for one file")
    sp.add_argument("workspace")
    sp.add_argument("relpath", help="Workspace-relative file path")
    sp.add_argument("--model", default=None, help="(only for parity; not changed by lookup)")
    _add_config_flag(sp)
    sp.set_defaults(fn=_cmd_semantic_show)

    sp = sub.add_parser("status", help="Check backend health and list models")
    _add_config_flag(sp)
    sp.set_defaults(fn=_cmd_status)

    sp = sub.add_parser("chat", help="Phase 4: interactive REPL (chat with your codebase)")
    sp.add_argument("workspace", nargs="?", help="Workspace path (default: cwd)")
    _add_config_flag(sp)
    sp.set_defaults(fn=_cmd_chat)

    sp = sub.add_parser("find", help="Find symbol definitions across all indexed languages")
    sp.add_argument("workspace", help="Workspace directory")
    sp.add_argument("symbol", help="Symbol or qualified name to locate")
    sp.add_argument("--exact", action="store_true", help="Require exact symbol name match")
    sp.add_argument("--kind", default=None, help="Filter by kind (class, function, method, ...)")
    sp.add_argument("--limit", type=int, default=20, help="Maximum definitions to print")
    sp.add_argument("--rescan", action="store_true", help="Refresh AST index before lookup")
    sp.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    sp.set_defaults(fn=_cmd_find)

    sp = sub.add_parser("callers", help="Find callers, subclasses, and imports of a symbol")
    sp.add_argument("workspace", help="Workspace directory")
    sp.add_argument("symbol", help="Symbol name to find callers for")
    sp.add_argument("--limit", type=int, default=30, help="Maximum references to print")
    sp.add_argument("--rescan", action="store_true", help="Refresh AST index before lookup")
    sp.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    sp.set_defaults(fn=_cmd_callers)

    sp = sub.add_parser("pack", help="Pack query-ranked, token-budgeted codebase context (XML/MD/JSON)")
    sp.add_argument("workspace", nargs="?", default=".", help="Workspace directory (default: cwd)")
    sp.add_argument("-q", "--query", default="", help="Focus query (empty = PageRank structural overview)")
    sp.add_argument("--budget", type=int, default=12000, help="Target token budget (~4 chars/token)")
    sp.add_argument("--top", type=int, default=10, help="Max source files to embed")
    sp.add_argument("--format", choices=("xml", "md", "json"), default="xml", help="Output format")
    sp.add_argument("--no-map", action="store_true", help="Omit the project symbol map")
    sp.add_argument("--no-redact", action="store_true", help="Disable automatic secret redaction")
    sp.add_argument("-o", "--output", default=None, help="Write pack to file instead of stdout")
    sp.add_argument("--stats", action="store_true", help="Print compression stats to stderr")
    sp.set_defaults(fn=_cmd_pack)

    sp = sub.add_parser("mcp", help="Start zero-dependency MCP stdio server for AI coding agents")
    sp.add_argument("workspace", nargs="?", default=".", help="Workspace directory (default: cwd)")
    sp.add_argument(
        "--toolset",
        choices=("core", "full"),
        default="full",
        help="Tool profile: 'core' (8 surgical tools, ~58%% fewer schema tokens) or 'full' (all 18 tools)",
    )
    sp.set_defaults(fn=_cmd_mcp)

    sp = sub.add_parser("impact", help="Compute multi-hop blast-radius impact for a file or symbol")
    sp.add_argument("workspace", help="Workspace directory")
    sp.add_argument("target", help="Workspace-relative file path or symbol name")
    sp.add_argument("--depth", type=int, default=3, help="Max traversal hops (default: 3)")
    sp.add_argument("--rescan", action="store_true", help="Refresh AST index before analysis")
    sp.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    sp.set_defaults(fn=_cmd_impact)

    sp = sub.add_parser("health", help="Audit architecture health, circular deps, hotspots, and secrets")
    sp.add_argument("workspace", nargs="?", default=".", help="Workspace directory (default: cwd)")
    sp.add_argument("--no-secrets", action="store_true", help="Skip hardcoded credential scan")
    sp.add_argument("--rescan", action="store_true", help="Refresh AST index before audit")
    sp.add_argument("--mermaid", action="store_true", help="Print Mermaid architecture diagram only")
    sp.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    sp.set_defaults(fn=_cmd_health)

    sp = sub.add_parser("trace", help="Trace shortest call/import paths or downstream execution tree")
    sp.add_argument("workspace", help="Workspace directory")
    sp.add_argument("source", help="Source file path or symbol name")
    sp.add_argument("target", nargs="?", default=None, help="Optional target file path or symbol name")
    sp.add_argument("--depth", type=int, default=5, help="Max traversal hops (default: 5)")
    sp.add_argument("--rescan", action="store_true", help="Refresh AST index before tracing")
    sp.add_argument("--mermaid", action="store_true", help="Print Mermaid flowchart only")
    sp.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    sp.set_defaults(fn=_cmd_trace)

    sp = sub.add_parser("wiki", help="Generate zero-LLM DeepWiki architecture guide & onboarding path")
    sp.add_argument("workspace", nargs="?", default=".", help="Workspace directory (default: cwd)")
    sp.add_argument("-o", "--output", default=None, help="Write wiki output to file")
    sp.add_argument("--rescan", action="store_true", help="Refresh AST index first")
    sp.add_argument("--json", action="store_true", help="Output structured JSON wiki")
    sp.set_defaults(fn=_cmd_wiki)

    sp = sub.add_parser("coupling", help="Detect hidden git temporal coupling & bus-factor knowledge silos")
    sp.add_argument("workspace", nargs="?", default=".", help="Workspace directory (default: cwd)")
    sp.add_argument("--commits", type=int, default=200, help="Recent git commits to analyze (default: 200)")
    sp.add_argument("--rescan", action="store_true", help="Refresh AST index first")
    sp.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    sp.set_defaults(fn=_cmd_coupling)

    sp = sub.add_parser("setup", help="Detect or write MCP config for VS Code, Claude, Cursor, Codex, Gemini, Zed, etc.")
    sp.add_argument(
        "client",
        nargs="?",
        default="detect",
        choices=(
            "detect",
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
        ),
        help="Target AI coding client or 'detect' to scan installed tools (default: detect)",
    )
    sp.add_argument("--workspace", default=".", help="Workspace directory (default: cwd)")
    sp.add_argument(
        "--use-python",
        action="store_true",
        help="Emit absolute sys.executable -m codelore (avoids PATH issues in GUI apps)",
    )
    sp.add_argument(
        "--toolset",
        choices=("core", "full"),
        default="full",
        help="MCP tool profile to wire: 'core' (8 surgical tools) or 'full' (all 18 tools)",
    )
    sp.add_argument(
        "--write",
        action="store_true",
        help="Write/merge into workspace MCP config (.vscode/mcp.json, .mcp.json, .cursor/mcp.json, etc.)",
    )
    sp.set_defaults(fn=_cmd_setup)

    sp = sub.add_parser("pr-report", help="Generate CI/PR blast-radius, health & secret gate Markdown/JSON report")
    sp.add_argument("workspace", nargs="?", default=".", help="Workspace directory (default: cwd)")
    sp.add_argument("--base", default="", help="Git base ref to diff against (e.g. origin/main)")
    sp.add_argument("--fail-on-secrets", action="store_true", help="Exit 1 if hardcoded secrets are detected")
    sp.add_argument("--fail-on-cycles", action="store_true", help="Exit 1 if circular dependencies exist")
    sp.add_argument("--min-health", type=int, default=0, help="Exit 1 if architecture health score is below N")
    sp.add_argument("-o", "--output", default=None, help="Write report to file instead of stdout")
    sp.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    sp.set_defaults(fn=_cmd_pr_report)

    sp = sub.add_parser("wrap", help="Pipe AST-ranked, secret-redacted codebase context into any external CLI")
    sp.add_argument("-w", "--workspace", default=".", help="Workspace directory (default: cwd)")
    sp.add_argument("-q", "--query", default="", help="Focus query for AST ranking")
    sp.add_argument("--budget", type=int, default=8000, help="Target token budget (default: 8000)")
    sp.add_argument("--top", type=int, default=8, help="Max source files to include")
    sp.add_argument("--format", choices=("xml", "md", "json"), default="xml", help="Context format")
    sp.add_argument("--no-redact", action="store_true", help="Disable automatic secret redaction")
    sp.add_argument("command", nargs=argparse.REMAINDER, help="External CLI command after --")
    sp.set_defaults(fn=_cmd_wrap)

    sp = sub.add_parser("review", help="Deterministic zero-LLM pre-PR code review over git diff")
    sp.add_argument("workspace", nargs="?", default=".", help="Workspace directory (default: cwd)")
    sp.add_argument("--base", default="", help="Git base ref to diff against (default: working tree + staged)")
    sp.add_argument("--strict", action="store_true", help="Exit 1 on warning-level findings as well as critical")
    sp.add_argument("-o", "--output", default=None, help="Write review Markdown/JSON to file")
    sp.add_argument("--json", action="store_true", help="Output structured JSON")
    sp.set_defaults(fn=_cmd_review)

    sp = sub.add_parser(
        "export-vault",
        aliases=["export-obsidian"],
        help="Export repo as a portable Markdown Knowledge Vault (.md + YAML + JSON Canvas 1.0)",
    )
    sp.add_argument("workspace", nargs="?", default=".", help="Workspace directory (default: cwd)")
    sp.add_argument("-o", "--output", default=None, help="Target vault directory (default: .codelore_vault)")
    sp.add_argument("--json", action="store_true", help="Output structured JSON")
    sp.set_defaults(fn=_cmd_export_vault)

    sp = sub.add_parser("install-ci", help="Write .github/workflows/codelore-pr.yml PR review & secret gate")
    sp.add_argument("workspace", nargs="?", default=".", help="Workspace directory (default: cwd)")
    sp.add_argument("--force", action="store_true", help="Overwrite existing workflow file")
    sp.set_defaults(fn=_cmd_install_ci)

    sp = sub.add_parser("install-hooks", help="Install local Git pre-push/pre-commit hook running zero-LLM codelore review")
    sp.add_argument("workspace", nargs="?", default=".", help="Workspace directory (default: cwd)")
    sp.add_argument("--hook", choices=("pre-push", "pre-commit"), default="pre-push")
    sp.add_argument("--strict", action="store_true", help="Fail hook on warning findings as well as critical")
    sp.add_argument("--force", action="store_true", help="Overwrite an existing hook script")
    sp.set_defaults(fn=_cmd_install_hooks)

    sp = sub.add_parser("export-report", help="Export a single-file shareable HTML architecture & health report")
    sp.add_argument("workspace", nargs="?", default=".", help="Workspace directory (default: cwd)")
    sp.add_argument("-o", "--output", default=None, help="Output HTML file path (default: codelore-report.html)")
    sp.add_argument("--json", action="store_true", help="Output JSON summary")
    sp.set_defaults(fn=_cmd_export_report)

    sp = sub.add_parser("lore", help="Read/write Git-tracked Human <-> AI Markdown Lore Notes (.codelore/notes/)")
    sp.add_argument("action", nargs="?", default="list", choices=("list", "get", "set", "delete"))
    sp.add_argument("path", nargs="?", default="", help="Workspace-relative file path")
    sp.add_argument("note", nargs="?", default="", help="Lore Note text (for set)")
    sp.add_argument("-w", "--workspace", default=".", help="Workspace directory (default: cwd)")
    sp.add_argument("--json", action="store_true", help="Output JSON")
    sp.set_defaults(fn=_cmd_lore)

    sp = sub.add_parser("watch", help="Continuously watch workspace and incrementally refresh SQLite WAL + FTS5")
    sp.add_argument("workspace", nargs="?", default=".", help="Workspace directory (default: cwd)")
    sp.add_argument("--interval", type=float, default=1.0, help="Poll interval in seconds (default: 1.0)")
    sp.add_argument("--max-cycles", type=int, default=None, help="Stop after N poll cycles (useful for scripts/CI)")
    sp.add_argument("--quiet", action="store_true", help="Suppress stdout status lines")
    sp.set_defaults(fn=_cmd_watch)

    sp = sub.add_parser("ui", help="Launch zero-dep local Observatory web UI (graph, search, impact, MCP)")
    sp.add_argument("workspace", nargs="?", default=".", help="Workspace directory (default: cwd)")
    sp.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    sp.add_argument("--port", type=int, default=8765, help="Bind port (default: 8765, auto-fallback if busy)")
    sp.add_argument("--no-open", action="store_true", help="Do not auto-open the system browser")
    sp.set_defaults(fn=_cmd_ui)

    sp = sub.add_parser("gui", help="[Deprecated: use 'codelore ui'] Launch legacy Tkinter desktop app")
    sp.set_defaults(fn=_cmd_gui)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    result = args.fn(args)
    return int(result) if result is not None else 0


_KNOWN_SUBCOMMANDS: frozenset[str] = frozenset(
    {
        "init", "scan", "semantic", "show", "semantic-show", "status", "chat",
        "search", "find", "callers", "pack", "mcp", "impact", "health", "trace",
        "wiki", "coupling", "setup", "pr-report", "wrap", "review",
        "export-vault", "export-obsidian", "install-ci", "install-hooks",
        "export-report", "lore", "watch", "ui", "gui", "-h", "--help", "-V", "--version",
    }
)


def main_mcp_entry(argv: list[str] | None = None) -> int:
    """Entry point for ``codelore-mcp`` (enables ``uvx codelore-mcp``).

    - ``uvx codelore-mcp`` or ``uvx codelore-mcp --toolset core`` -> starts MCP stdio server
    - ``uvx codelore-mcp ui .`` / ``search ...`` / ``--version`` -> delegates to full CLI
    """
    raw = list(sys.argv[1:] if argv is None else argv)
    if not raw or raw[0] not in _KNOWN_SUBCOMMANDS:
        return main(["mcp", *raw])
    return main(raw)


if __name__ == "__main__":
    raise SystemExit(main())
