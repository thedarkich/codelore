"""codelore top-level CLI.

Subcommands:
    init        - one-shot first-run warmup (AST + semantic + embeddings)
    scan        - run Phase 1 (AST extraction & caching)
    semantic    - run Phase 2 (encoder compression & caching)
    show        - print cached skeleton for one file
    semantic-show - print cached semantic summary for one file
    status      - list available models on the configured backend
    chat        - start the interactive REPL (Phase 3+4)

Configuration (lowest to highest priority):
    built-in defaults < config file (codelore.toml/json or $CODELORE_CONFIG)
    < environment variables < CLI flags

Usage:
    python -m codelore scan <workspace> [--force]
    python -m codelore semantic <workspace> [--force] [--model NAME]
    python -m codelore chat [workspace]
    python -m codelore status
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


def _add_config_flag(sp: argparse.ArgumentParser) -> None:
    sp.add_argument(
        "--config",
        default=None,
        help="Config file (TOML/JSON). Default: $CODELORE_CONFIG or ./codelore.toml/json",
    )


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="codelore", description="codelore framework CLI")
    sub = p.add_subparsers(dest="cmd", required=True)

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

    sp = sub.add_parser("gui", help="Launch the desktop app (pick a folder, configure models)")
    sp.set_defaults(fn=_cmd_gui)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    result = args.fn(args)
    return int(result) if result is not None else 0


if __name__ == "__main__":
    raise SystemExit(main())
