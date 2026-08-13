"""Thin CLI wrapper kept for backwards compatibility.

The AST engine can still be invoked directly with:
    python -m codelore.ast_module <workspace> [--force] [--show RELPATH]

Preferred: top-level CLI ``python -m codelore`` with subcommands.
"""
from __future__ import annotations

import argparse
import json
import sys

from .ast_engine import ASTEngine


def main() -> int:
    p = argparse.ArgumentParser(description="codelore AST Extractor (legacy CLI)")
    p.add_argument("workspace", help="Workspace directory")
    p.add_argument("--force", action="store_true")
    p.add_argument("--show", metavar="RELPATH")
    args = p.parse_args()

    try:
        engine = ASTEngine(args.workspace)
    except (NotADirectoryError, FileNotFoundError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.show:
        skel = engine.get_skeleton(args.show)
        if skel is None:
            print(f"No cached skeleton found for '{args.show}'. Run a scan first.", file=sys.stderr)
            return 1
        print(json.dumps(skel, indent=2, ensure_ascii=False))
        return 0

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


if __name__ == "__main__":
    raise SystemExit(main())
