"""Zero-dependency Model Context Protocol (MCP) stdio server for codelore.

Exposes codelore's AST sidecar, BM25F + PageRank search, cross-file symbol
graph, AST-boundary chunk reader, query-focused packer, and atomic patch
engine to any MCP client (Claude Code, Cursor, Codex, Windsurf, Cline,
Antigravity) over standard JSON-RPC 2.0 stdio transport.

Usage:
    codelore mcp [workspace]
    python -m codelore mcp /path/to/repo

Pure Python standard library + codelore core. Zero external SDK dependencies,
zero Docker, zero vector DB, zero telemetry.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, TextIO

from . import __version__
from .diagnostics import architecture_health, build_deep_wiki, git_history_analysis, trace_flow
from .integrations import export_vault, generate_pr_report
from .pack import pack_workspace
from .patch import FilePatch, Hunk, apply_patch, parse_patch
from .review import review_changes
from .router import CodeloreRouter
from .symbol_index import SymbolIndex
from .vault import get_lore_note, list_lore_notes, load_vault, set_lore_note

MCP_PROTOCOL_VERSION = "2024-11-05"

TOOLS_SPEC: list[dict[str, Any]] = [
    {
        "name": "codelore_map",
        "description": (
            "Return a PageRank-prioritized symbol map of the workspace "
            "(files -> classes, functions, variables) at minimal token cost. "
            "Optionally bias ordering toward a query."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Optional query to prioritize relevant files at the top of the map.",
                },
                "budget_chars": {
                    "type": "integer",
                    "description": "Maximum characters to return (default 6000).",
                    "default": 6000,
                },
                "rescan": {
                    "type": "boolean",
                    "description": "Force incremental AST rescan before building the map.",
                    "default": False,
                },
            },
        },
    },
    {
        "name": "codelore_search",
        "description": (
            "Rank workspace files for a natural-language or symbol query using "
            "codelore's hybrid BM25F + Import/Reference PageRank (+ optional embeddings) "
            "engine. Returns top files, scores, match reasons, and AST outlines."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Question, feature description, or symbol name to search for.",
                },
                "top_k": {
                    "type": "integer",
                    "description": "Number of files to return (default 5, max 20).",
                    "default": 5,
                },
                "rescan": {
                    "type": "boolean",
                    "description": "Run incremental AST rescan first.",
                    "default": False,
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "codelore_symbol",
        "description": (
            "Locate class, function, method, or variable definitions across all "
            "indexed languages with file path, line range, signature, docstring, and callees."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Symbol name or qualified name (e.g. 'apply_patch' or 'CodeloreRouter.rank').",
                },
                "exact": {
                    "type": "boolean",
                    "description": "Require exact name match (default false).",
                    "default": False,
                },
                "kind": {
                    "type": "string",
                    "description": "Optional filter: class, function, method, async_function, variable, etc.",
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum results (default 20).",
                    "default": 20,
                },
            },
            "required": ["name"],
        },
    },
    {
        "name": "codelore_callers",
        "description": (
            "Find callers, subclasses, imports, and cross-file references to a symbol "
            "across the workspace with scope-aware confidence ranking (high/medium/low)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "symbol": {
                    "type": "string",
                    "description": "Function, method, or class name to find callers for.",
                },
                "defined_in": {
                    "type": "string",
                    "description": "Optional workspace-relative defining file to disambiguate same-name symbols via the import graph.",
                },
                "exclude_ambiguous": {
                    "type": "boolean",
                    "description": "Drop low-confidence same-name collisions in unrelated modules when defined_in is given (default false).",
                    "default": False,
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum references to return (default 30).",
                    "default": 30,
                },
            },
            "required": ["symbol"],
        },
    },
    {
        "name": "codelore_read_chunks",
        "description": (
            "Read AST-boundary-complete code chunks from a file targeted to a query or "
            "symbol name, preserving module imports and complete function/class definitions "
            "within a strict character budget."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Workspace-relative path (e.g. 'codelore/router.py').",
                },
                "query": {
                    "type": "string",
                    "description": "Query or symbol name to select the most relevant code blocks.",
                    "default": "",
                },
                "symbol": {
                    "type": "string",
                    "description": "Optional exact symbol name to extract verbatim with line numbers.",
                },
                "budget_chars": {
                    "type": "integer",
                    "description": "Maximum characters to return (default 6000).",
                    "default": 6000,
                },
            },
            "required": ["path"],
        },
    },
    {
        "name": "codelore_deps",
        "description": (
            "Inspect a file's outgoing workspace imports and incoming reverse-importers "
            "(blast radius) from the import graph."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Workspace-relative file path.",
                },
            },
            "required": ["path"],
        },
    },
    {
        "name": "codelore_pack",
        "description": (
            "Generate a query-focused, token-budgeted context pack (XML or Markdown) "
            "combining the repo map and AST-chunked source of the highest-ranked files."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Task or question to focus the pack on (empty = structural overview).",
                    "default": "",
                },
                "budget_tokens": {
                    "type": "integer",
                    "description": "Target token ceiling (~4 chars/token, default 8000).",
                    "default": 8000,
                },
                "max_files": {
                    "type": "integer",
                    "description": "Maximum source files to include (default 6).",
                    "default": 6,
                },
                "format": {
                    "type": "string",
                    "enum": ["xml", "md", "json"],
                    "description": "Output format (default 'xml').",
                    "default": "xml",
                },
            },
        },
    },
    {
        "name": "codelore_patch",
        "description": (
            "Atomically apply SEARCH/REPLACE patch hunks to workspace files with exact + "
            "fuzzy alignment, CRLF preservation, path-escape protection, and automatic "
            "AST sidecar refresh. Either every hunk succeeds or zero files are modified."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "patch_text": {
                    "type": "string",
                    "description": (
                        "SEARCH/REPLACE patch text (path header followed by "
                        "<<<<<<< SEARCH / ======= / >>>>>>> REPLACE blocks)."
                    ),
                },
                "path": {
                    "type": "string",
                    "description": "Single-file shorthand: target relpath (use with search + replace).",
                },
                "search": {
                    "type": "string",
                    "description": "Single-file shorthand: verbatim lines to replace (empty to create/append).",
                },
                "replace": {
                    "type": "string",
                    "description": "Single-file shorthand: replacement lines.",
                },
                "dry_run": {
                    "type": "boolean",
                    "description": "Validate all hunks without writing to disk (default false).",
                    "default": False,
                },
            },
        },
    },
    {
        "name": "codelore_impact",
        "description": (
            "Compute multi-hop blast-radius impact analysis for a file path or symbol "
            "name (direct callers, transitive dependents up to N hops, affected test "
            "files to run, and risk rating) with zero LLM calls."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "target": {
                    "type": "string",
                    "description": "Workspace-relative file path (e.g. 'codelore/patch.py') or symbol name (e.g. 'apply_patch').",
                },
                "max_depth": {
                    "type": "integer",
                    "description": "Maximum reverse-dependency traversal hops (default 3, max 5).",
                    "default": 3,
                },
            },
            "required": ["target"],
        },
    },
    {
        "name": "codelore_diff_context",
        "description": (
            "Inspect current git working-tree changes (staged + unstaged), mapping "
            "modified files to their defined symbols, reverse dependents, and affected "
            "test files for instant PR review or bugfix context."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "base_ref": {
                    "type": "string",
                    "description": "Optional git ref to diff against (e.g. 'main' or 'HEAD~1'). Defaults to working tree vs HEAD.",
                },
            },
        },
    },
    {
        "name": "codelore_health",
        "description": (
            "Run a zero-LLM architecture health audit: 0-100 score & grade, Tarjan circular "
            "dependency detection, git churn x coupling hotspots, orphan modules, secret "
            "leak scan, module cluster summary, and a Mermaid architecture diagram."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "include_secrets": {
                    "type": "boolean",
                    "description": "Scan production source files for hardcoded credentials (default true).",
                    "default": True,
                },
                "rescan": {
                    "type": "boolean",
                    "description": "Run incremental AST rescan first (default false).",
                    "default": False,
                },
            },
        },
    },
    {
        "name": "codelore_trace",
        "description": (
            "Trace the shortest call/import execution path between two files or symbols "
            "(source -> target), or trace the full downstream dependency/call tree from "
            "an entry file or symbol, returning steps, subgraph, and Mermaid diagram."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {
                    "type": "string",
                    "description": "Starting workspace-relative file path or symbol name.",
                },
                "target": {
                    "type": "string",
                    "description": "Optional destination file path or symbol name (omit to trace downstream tree).",
                },
                "max_depth": {
                    "type": "integer",
                    "description": "Maximum hop depth (default 5, max 8).",
                    "default": 5,
                },
            },
            "required": ["source"],
        },
    },
    {
        "name": "codelore_wiki",
        "description": (
            "Generate a deterministic, zero-LLM multi-page DeepWiki for the workspace: "
            "guided 'Start Here' reading path, module cluster pages, top public APIs, "
            "and a Mermaid architecture diagram."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown"],
                    "description": "Output structured JSON wiki (default) or Markdown brief.",
                    "default": "json",
                },
            },
        },
    },
    {
        "name": "codelore_coupling",
        "description": (
            "CodeScene-style behavioral git analysis: detect hidden temporal coupling "
            "(files that change together in git commits without static imports) and "
            "bus-factor knowledge silos (single-author ownership hotspots)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "max_commits": {
                    "type": "integer",
                    "description": "Number of recent git commits to analyze (default 200).",
                    "default": 200,
                },
            },
        },
    },
    {
        "name": "codelore_pr_report",
        "description": (
            "Generate a CI-ready PR Blast-Radius, Architecture Health, Circular Dep & "
            "Secret Gate report (Markdown or JSON) with the minimal pytest verification command."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "base_ref": {
                    "type": "string",
                    "description": "Optional git ref to diff against (e.g. 'origin/main').",
                    "default": "",
                },
                "format": {
                    "type": "string",
                    "enum": ["markdown", "json"],
                    "description": "Output Markdown PR comment (default) or structured JSON.",
                    "default": "markdown",
                },
            },
        },
    },
    {
        "name": "codelore_review",
        "description": (
            "Deterministic zero-LLM pre-PR code review over git diff: detects newly added secrets, "
            "missing CodeScene temporal co-change partners, modified public API symbols with untouched "
            "callers, untested high-blast edits, circular deps, and suggested human reviewers."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "base_ref": {
                    "type": "string",
                    "description": "Optional git base ref (default: working tree + staged diff).",
                    "default": "",
                },
                "strict": {
                    "type": "boolean",
                    "description": "If true, treat warning-level findings as BLOCK verdict.",
                    "default": False,
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown"],
                    "description": "Output structured JSON (default) or Markdown review comment.",
                    "default": "json",
                },
            },
        },
    },
    {
        "name": "codelore_export_vault",
        "description": (
            "Export the entire repository as a portable Markdown Knowledge Vault (.md file notes with "
            "YAML properties, [[wikilinks]], Lore Notes, Home.md MOC, and Architecture.canvas JSON Canvas 1.0)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "output_dir": {
                    "type": "string",
                    "description": "Target directory inside workspace (default '.codelore_vault').",
                    "default": ".codelore_vault",
                },
            },
        },
    },
    {
        "name": "codelore_lore",
        "description": (
            "Shared Git-tracked Human <-> AI Lore Vault (.codelore/notes/<path>.md). "
            "List, read, or write persistent Markdown Lore Notes (supporting [[file.py]] wikilinks "
            "and source-hash staleness detection) so humans and AI agents share architectural invariants across sessions."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["list", "get", "set", "delete"],
                    "description": "Operation: list all notes/bookmarks, get one note, set/update a note, or delete.",
                    "default": "list",
                },
                "path": {
                    "type": "string",
                    "description": "Workspace-relative file path (required for get/set/delete).",
                },
                "note": {
                    "type": "string",
                    "description": "Markdown Lore Note text (for action='set').",
                },
            },
        },
    },
]


CORE_TOOL_NAMES: frozenset[str] = frozenset(
    {
        "codelore_map",
        "codelore_search",
        "codelore_symbol",
        "codelore_callers",
        "codelore_read_chunks",
        "codelore_impact",
        "codelore_lore",
        "codelore_patch",
    }
)


def tools_spec_for(toolset: str = "full") -> list[dict[str, Any]]:
    """Return MCP tool definitions for ``'core'`` (8 lean tools) or ``'full'`` (all 18)."""
    mode = (toolset or "full").strip().lower()
    if mode == "core":
        return [t for t in TOOLS_SPEC if t["name"] in CORE_TOOL_NAMES]
    if mode == "full":
        return list(TOOLS_SPEC)
    raise ValueError(f"unsupported toolset {toolset!r}; expected 'core' or 'full'")


class MCPServer:
    """In-process MCP JSON-RPC 2.0 server backed by a single workspace router."""

    def __init__(
        self,
        workspace: str | Path,
        *,
        toolset: str = "full",
        freshness_interval: float = 2.0,
    ):
        self.workspace = Path(workspace).resolve()
        self.toolset = (toolset or "full").strip().lower()
        if self.toolset not in ("core", "full"):
            raise ValueError(f"unsupported toolset {toolset!r}; expected 'core' or 'full'")
        has_embed_cache = (self.workspace / ".codelore_cache" / "embeddings.json").is_file()
        self.router = CodeloreRouter(self.workspace, enable_embeddings=has_embed_cache)
        self._indexed = False
        self._freshness_interval = max(0.0, float(freshness_interval))
        self._last_freshness_check: float = 0.0
        self._cached_rev: int = -1
        self._cached_graph: dict[str, set[str]] | None = None
        self._cached_sym_index: SymbolIndex | None = None

    def _ensure_index(self, rescan: bool = False) -> None:
        now = time.monotonic()
        stale_window = (
            self._indexed
            and self._freshness_interval >= 0.0
            and (now - self._last_freshness_check) >= self._freshness_interval
        )
        if rescan or not self._indexed or stale_window or not self.router.ast.all_skeletons():
            self.router.ast.scan(force=False)
            self._indexed = True
            self._last_freshness_check = now

    def _graph_and_index(
        self, *, rescan: bool = False
    ) -> tuple[dict[str, dict[str, Any]], dict[str, set[str]], SymbolIndex]:
        """Return revision-cached ``(skeletons, import_graph, SymbolIndex)``."""
        self._ensure_index(rescan=rescan)
        rev = self.router.ast.cache_revision()
        skels = self.router.ast.all_skeletons()
        if (
            self._cached_rev == rev
            and self._cached_graph is not None
            and self._cached_sym_index is not None
        ):
            return skels, self._cached_graph, self._cached_sym_index
        graph = self.router._build_import_graph(skels)
        idx = SymbolIndex.from_skeletons(skels)
        self._cached_rev = rev
        self._cached_graph = graph
        self._cached_sym_index = idx
        return skels, graph, idx

    def _symbol_index(self) -> SymbolIndex:
        _, _, idx = self._graph_and_index()
        return idx

    # ------------------------------------------------------------------
    # Tool implementations
    # ------------------------------------------------------------------

    def _tool_map(self, args: dict[str, Any]) -> str:
        rescan = bool(args.get("rescan", False))
        self._ensure_index(rescan=rescan)
        query = str(args.get("query") or "").strip()
        budget = max(500, min(50_000, int(args.get("budget_chars", 6000))))
        ranked_order: list[str] | None = None
        if query:
            ranked_order = [r.path for r in self.router.rank(query)]
        text = self.router._project_map(ranked_order=ranked_order, budget_chars=budget)
        return text or "(empty workspace index)"

    def _tool_search(self, args: dict[str, Any]) -> str:
        query = str(args.get("query") or "").strip()
        if not query:
            raise ValueError("query is required")
        self._ensure_index(rescan=bool(args.get("rescan", False)))
        top_k = max(1, min(20, int(args.get("top_k", 5))))
        ranked = self.router.rank(query)[:top_k]
        vault_notes: dict[str, str] = load_vault(self.workspace).get("notes") or {}
        payload = {
            "query": query,
            "ranking_mode": self.router.ranking_mode,
            "results": [
                {
                    "path": r.path,
                    "score": round(r.score, 4),
                    "graph_score": round(r.graph_score, 4) if r.graph_score is not None else None,
                    "embed_score": round(r.embed_score, 4) if r.embed_score is not None else None,
                    "matches": r.matches[:10],
                    "language": r.skeleton.get("language", "python"),
                    "summary": r.semantic.get("summary") if r.semantic else None,
                    "lore_note": vault_notes.get(r.path) or None,
                    "classes": [c.get("name") for c in (r.skeleton.get("classes") or [])[:15]],
                    "functions": [f.get("name") for f in (r.skeleton.get("functions") or [])[:20]],
                }
                for r in ranked
            ],
        }
        return json.dumps(payload, indent=2, ensure_ascii=False)

    def _tool_symbol(self, args: dict[str, Any]) -> str:
        name = str(args.get("name") or "").strip()
        if not name:
            raise ValueError("name is required")
        exact = bool(args.get("exact", False))
        kind = str(args.get("kind") or "").strip() or None
        limit = max(1, min(100, int(args.get("limit", 20))))
        idx = self._symbol_index()
        defs = idx.find_symbol(name, exact=exact, kind=kind, limit=limit)
        return json.dumps(
            {"query": name, "count": len(defs), "definitions": [d.to_dict() for d in defs]},
            indent=2,
            ensure_ascii=False,
        )

    def _tool_callers(self, args: dict[str, Any]) -> str:
        symbol = str(args.get("symbol") or "").strip()
        if not symbol:
            raise ValueError("symbol is required")
        limit = max(1, min(100, int(args.get("limit", 30))))
        defined_in = str(args.get("defined_in") or "").strip() or None
        exclude_ambiguous = bool(args.get("exclude_ambiguous", False))
        _, graph, idx = self._graph_and_index()
        refs = idx.find_callers(
            symbol,
            limit=limit,
            defined_in=defined_in,
            import_graph=graph,
            exclude_ambiguous=exclude_ambiguous,
        )
        return json.dumps(
            {"symbol": symbol, "count": len(refs), "callers": [r.to_dict() for r in refs]},
            indent=2,
            ensure_ascii=False,
        )

    def _tool_read_chunks(self, args: dict[str, Any]) -> str:
        relpath = str(args.get("path") or "").replace("\\", "/").strip()
        if not relpath:
            raise ValueError("path is required")
        target = (self.workspace / relpath).resolve()
        try:
            target.relative_to(self.workspace)
        except ValueError as exc:
            raise ValueError(f"path escapes workspace: {relpath}") from exc
        if not target.is_file():
            raise ValueError(f"file not found: {relpath}")

        self._ensure_index()
        text = target.read_text(encoding="utf-8", errors="replace").lstrip("\ufeff")
        budget = max(400, min(50_000, int(args.get("budget_chars", 6000))))
        skel = self.router.ast.get_skeleton(relpath)

        symbol = str(args.get("symbol") or "").strip()
        if symbol:
            idx = self._symbol_index()
            matches = [
                d for d in idx.find_symbol(symbol, exact=False, limit=10)
                if d.path == relpath
            ]
            if matches:
                lines = text.splitlines()
                blocks: list[str] = []
                for m in matches:
                    s = max(1, m.lineno)
                    e = min(len(lines), max(m.end_lineno, s))
                    snippet = "\n".join(lines[s - 1 : e])
                    blocks.append(f"# {relpath}:{s}-{e} ({m.qualname})\n{snippet}")
                combined = "\n\n".join(blocks)
                return combined[:budget]

        query = str(args.get("query") or "").strip()
        if len(text) <= budget:
            return f"# {relpath} (full file, {len(text.splitlines())} lines)\n{text}"
        tokens = self.router._query_tokens(query) if query else []
        return self.router._relevant_chunks(text, tokens, budget, skeleton=skel)

    def _tool_deps(self, args: dict[str, Any]) -> str:
        relpath = str(args.get("path") or "").replace("\\", "/").strip()
        if not relpath:
            raise ValueError("path is required")
        _, graph, _ = self._graph_and_index()
        deps = SymbolIndex.file_dependencies(relpath, graph)
        return json.dumps({"path": relpath, **deps}, indent=2, ensure_ascii=False)

    def _tool_pack(self, args: dict[str, Any]) -> str:
        query = str(args.get("query") or "")
        budget_tokens = max(500, min(100_000, int(args.get("budget_tokens", 8000))))
        max_files = max(1, min(30, int(args.get("max_files", 6))))
        fmt = str(args.get("format") or "xml")
        res = pack_workspace(
            self.workspace,
            query=query,
            budget_tokens=budget_tokens,
            max_files=max_files,
            fmt=fmt,
            rescan=not self._indexed,
        )
        self._indexed = True
        return res.content

    def _tool_patch(self, args: dict[str, Any]) -> str:
        dry_run = bool(args.get("dry_run", False))
        patches: list[FilePatch]
        if args.get("patch_text"):
            patches = parse_patch(str(args["patch_text"]))
        elif args.get("path"):
            patches = [
                FilePatch(
                    relpath=str(args["path"]),
                    hunks=[
                        Hunk(
                            search=str(args.get("search") or ""),
                            replace=str(args.get("replace") or ""),
                        )
                    ],
                )
            ]
        else:
            raise ValueError("provide either 'patch_text' or ('path', 'search', 'replace')")

        res = apply_patch(self.workspace, patches, dry_run=dry_run)
        if res.ok and not dry_run:
            self.router.ast.scan()
            self._indexed = True
        return json.dumps(
            {
                "ok": res.ok,
                "dry_run": dry_run,
                "applied": res.applied,
                "failed": [{"path": p, "reason": r} for p, r in res.failed],
                "details": res.details,
            },
            indent=2,
            ensure_ascii=False,
        )

    def _tool_impact(self, args: dict[str, Any]) -> str:
        target = str(args.get("target") or "").strip()
        if not target:
            raise ValueError("target is required")
        max_depth = max(1, min(5, int(args.get("max_depth", 3))))
        _, graph, idx = self._graph_and_index()
        report = idx.impact_analysis(target, graph, max_depth=max_depth)
        return json.dumps(report, indent=2, ensure_ascii=False)

    def _tool_diff_context(self, args: dict[str, Any]) -> str:
        if shutil.which("git") is None:
            raise RuntimeError("git binary not found on PATH")
        base_ref = str(args.get("base_ref") or "").strip()
        ws = str(self.workspace)
        changed: set[str] = set()
        if base_ref:
            proc = subprocess.run(
                ["git", "-C", ws, "diff", "--name-only", base_ref],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if proc.returncode != 0:
                raise RuntimeError(proc.stderr.strip() or f"git diff {base_ref} failed")
            changed.update(ln.strip().replace("\\", "/") for ln in proc.stdout.splitlines() if ln.strip())
        else:
            for cmd in (
                ["git", "-C", ws, "diff", "--name-only"],
                ["git", "-C", ws, "diff", "--cached", "--name-only"],
            ):
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
                if proc.returncode == 0:
                    changed.update(
                        ln.strip().replace("\\", "/") for ln in proc.stdout.splitlines() if ln.strip()
                    )

        skels, graph, idx = self._graph_and_index(rescan=True)

        file_reports: list[dict[str, Any]] = []
        all_tests: set[str] = set()
        all_dependents: set[str] = set()
        for rel in sorted(changed):
            if rel not in skels:
                continue
            imp = idx.impact_analysis(rel, graph, max_depth=2)
            all_tests.update(imp["affected_tests"])
            all_dependents.update(imp["direct_dependents"])
            defs = [d.qualname for d in idx.by_path.get(rel, ()) if d.kind not in ("variable", "key", "field")]
            file_reports.append(
                {
                    "path": rel,
                    "symbols": defs[:25],
                    "direct_dependents": imp["direct_dependents"],
                    "risk_level": imp["risk_level"],
                }
            )
        return json.dumps(
            {
                "base_ref": base_ref or "working-tree",
                "changed_files": sorted(changed),
                "indexed_changes": file_reports,
                "all_direct_dependents": sorted(all_dependents - changed),
                "recommended_tests": sorted(all_tests),
            },
            indent=2,
            ensure_ascii=False,
        )

    def _tool_health(self, args: dict[str, Any]) -> str:
        skels, graph, idx = self._graph_and_index(rescan=bool(args.get("rescan", False)))
        ref_graph = idx.reference_graph()
        pr = self.router._graph_scores(skels, dict.fromkeys(skels, 1.0)) if any(graph.values()) else {}
        report = architecture_health(
            self.workspace,
            skels,
            graph,
            ref_graph=ref_graph,
            pagerank=pr,
            include_secrets=bool(args.get("include_secrets", True)),
        )
        return json.dumps(report, indent=2, ensure_ascii=False)

    def _tool_trace(self, args: dict[str, Any]) -> str:
        source = str(args.get("source") or "").strip()
        if not source:
            raise ValueError("source is required")
        target = str(args.get("target") or "").strip() or None
        max_depth = max(1, min(8, int(args.get("max_depth", 5))))
        _, graph, idx = self._graph_and_index()
        report = trace_flow(graph, idx, source, target=target, max_depth=max_depth)
        return json.dumps(report, indent=2, ensure_ascii=False)

    def _tool_wiki(self, args: dict[str, Any]) -> str:
        skels, graph, idx = self._graph_and_index()
        ref_graph = idx.reference_graph()
        pr = self.router._graph_scores(skels, dict.fromkeys(skels, 1.0)) if any(graph.values()) else {}
        hl = architecture_health(self.workspace, skels, graph, ref_graph=ref_graph, pagerank=pr)
        wiki = build_deep_wiki(self.workspace, skels, graph, idx, pagerank=pr, health=hl)
        if str(args.get("format") or "json").lower() == "markdown":
            return str(wiki["markdown"])
        return json.dumps(wiki, indent=2, ensure_ascii=False)

    def _tool_coupling(self, args: dict[str, Any]) -> str:
        skels, graph, idx = self._graph_and_index()
        static_edges = {(s, d) for s, ds in graph.items() for d in ds if s != d}
        for s, ds in idx.reference_graph().items():
            for d in ds:
                if s != d:
                    static_edges.add((s, d))
        max_commits = max(10, min(1000, int(args.get("max_commits", 200))))
        report = git_history_analysis(
            self.workspace,
            max_commits=max_commits,
            valid_files=set(skels),
            static_edges=static_edges,
        )
        return json.dumps(report, indent=2, ensure_ascii=False)

    def _tool_pr_report(self, args: dict[str, Any]) -> str:
        base_ref = str(args.get("base_ref") or "").strip()
        rep = generate_pr_report(self.workspace, base_ref=base_ref)
        if str(args.get("format") or "markdown").lower() == "json":
            return json.dumps(rep, indent=2, ensure_ascii=False)
        return str(rep["markdown"])

    def _tool_review(self, args: dict[str, Any]) -> str:
        base_ref = str(args.get("base_ref") or "").strip()
        strict = bool(args.get("strict", False))
        rep = review_changes(self.workspace, base_ref=base_ref, strict=strict)
        if str(args.get("format") or "json").lower() == "markdown":
            return str(rep["markdown"])
        return json.dumps(rep, indent=2, ensure_ascii=False)

    def _tool_export_vault(self, args: dict[str, Any]) -> str:
        raw_out = str(args.get("output_dir") or ".codelore_vault").strip()
        target = (self.workspace / raw_out).resolve()
        try:
            target.relative_to(self.workspace)
        except ValueError as exc:
            raise ValueError(f"output_dir must stay inside workspace: {raw_out}") from exc
        res = export_vault(self.workspace, target)
        return json.dumps(res, indent=2, ensure_ascii=False)

    # Backward-compatible alias
    _tool_export_obsidian = _tool_export_vault

    def _tool_lore(self, args: dict[str, Any]) -> str:
        action = str(args.get("action") or "list").strip().lower()
        relpath = str(args.get("path") or "").strip().replace("\\", "/")
        if action == "list":
            return json.dumps(list_lore_notes(self.workspace), indent=2, ensure_ascii=False)
        if not relpath:
            raise ValueError(f"path is required for action={action!r}")
        if action == "get":
            return json.dumps(
                {"path": relpath, "note": get_lore_note(self.workspace, relpath)},
                indent=2,
                ensure_ascii=False,
            )
        if action == "set":
            note = str(args.get("note") or "")
            return json.dumps(set_lore_note(self.workspace, relpath, note), indent=2, ensure_ascii=False)
        if action == "delete":
            return json.dumps(set_lore_note(self.workspace, relpath, ""), indent=2, ensure_ascii=False)
        raise ValueError(f"unsupported action {action!r}; expected list, get, set, or delete")

    def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Dispatch one MCP tools/call invocation."""
        handlers = {
            "codelore_map": self._tool_map,
            "codelore_search": self._tool_search,
            "codelore_symbol": self._tool_symbol,
            "codelore_callers": self._tool_callers,
            "codelore_read_chunks": self._tool_read_chunks,
            "codelore_deps": self._tool_deps,
            "codelore_pack": self._tool_pack,
            "codelore_patch": self._tool_patch,
            "codelore_impact": self._tool_impact,
            "codelore_diff_context": self._tool_diff_context,
            "codelore_health": self._tool_health,
            "codelore_trace": self._tool_trace,
            "codelore_wiki": self._tool_wiki,
            "codelore_coupling": self._tool_coupling,
            "codelore_pr_report": self._tool_pr_report,
            "codelore_review": self._tool_review,
            "codelore_export_vault": self._tool_export_vault,
            "codelore_export_obsidian": self._tool_export_vault,  # backward-compatible alias
            "codelore_lore": self._tool_lore,
        }
        handler = handlers.get(name)
        if handler is None:
            return {
                "content": [{"type": "text", "text": f"Unknown tool: {name}"}],
                "isError": True,
            }
        try:
            text = handler(arguments or {})
            return {"content": [{"type": "text", "text": text}], "isError": False}
        except Exception as exc:
            return {
                "content": [{"type": "text", "text": f"Error: {exc}"}],
                "isError": True,
            }

    # ------------------------------------------------------------------
    # JSON-RPC 2.0 protocol loop
    # ------------------------------------------------------------------

    def handle_message(self, msg: dict[str, Any]) -> dict[str, Any] | None:
        """Process one JSON-RPC 2.0 request/notification dict."""
        if not isinstance(msg, dict):
            return {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32600, "message": "Invalid Request"},
            }
        req_id = msg.get("id")
        method = msg.get("method")
        params = msg.get("params") or {}

        # Notifications have no id and must not receive a response.
        if req_id is None and isinstance(method, str) and method.startswith("notifications/"):
            return None

        if method == "initialize":
            client_proto = (
                params.get("protocolVersion")
                if isinstance(params, dict) and isinstance(params.get("protocolVersion"), str)
                else MCP_PROTOCOL_VERSION
            )
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": client_proto,
                    "capabilities": {
                        "tools": {},
                        "resources": {},
                        "prompts": {},
                    },
                    "serverInfo": {"name": "codelore", "version": __version__},
                },
            }

        if method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}

        if method == "tools/list":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"tools": tools_spec_for(self.toolset)},
            }

        if method == "tools/call":
            if not isinstance(params, dict) or not params.get("name"):
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": "Missing tool name"},
                }
            tool_name = str(params["name"])
            tool_args = params.get("arguments")
            if tool_args is None:
                tool_args = {}
            if not isinstance(tool_args, dict):
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": "Tool arguments must be an object"},
                }
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": self.call_tool(tool_name, tool_args),
            }

        if method == "resources/list":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "resources": [
                        {
                            "uri": "codelore://map",
                            "name": "Repository Symbol Map",
                            "description": "PageRank-prioritized project symbol map across all indexed languages.",
                            "mimeType": "text/plain",
                        },
                        {
                            "uri": "codelore://lore",
                            "name": "Shared Human <-> AI Lore Notes",
                            "description": "Persistent Git-tracked architectural invariants and bookmarks from .codelore/notes/.",
                            "mimeType": "application/json",
                        },
                        {
                            "uri": "codelore://health",
                            "name": "Architecture Health Audit",
                            "description": "Zero-LLM 0-100 health score, cycles, hotspots, orphans, and secret findings.",
                            "mimeType": "application/json",
                        },
                    ]
                },
            }

        if method == "resources/read":
            uri = str(params.get("uri") or "") if isinstance(params, dict) else ""
            if uri == "codelore://map":
                text = self._tool_map({"budget_chars": 8000})
                mime = "text/plain"
            elif uri == "codelore://lore":
                text = self._tool_lore({"action": "list"})
                mime = "application/json"
            elif uri == "codelore://health":
                text = self._tool_health({"include_secrets": True})
                mime = "application/json"
            else:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": f"Unknown resource URI: {uri}"},
                }
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"contents": [{"uri": uri, "mimeType": mime, "text": text}]},
            }

        if method == "prompts/list":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "prompts": [
                        {
                            "name": "investigate_bug",
                            "description": "Grounded bug investigation with BM25F+PageRank candidate files and attached Lore Notes.",
                            "arguments": [
                                {
                                    "name": "query",
                                    "description": "Bug symptom, error message, or feature area to investigate.",
                                    "required": True,
                                }
                            ],
                        },
                        {
                            "name": "pre_pr_review",
                            "description": "Deterministic zero-LLM pre-PR review including AST breaking-signature checks & missing co-changes.",
                            "arguments": [
                                {
                                    "name": "base_ref",
                                    "description": "Optional git base ref (default: working tree + staged).",
                                    "required": False,
                                }
                            ],
                        },
                        {
                            "name": "onboard_repo",
                            "description": "Generate the Living DeepWiki 'Start Here' reading path and architectural overview.",
                            "arguments": [],
                        },
                    ]
                },
            }

        if method == "prompts/get":
            p_name = str(params.get("name") or "") if isinstance(params, dict) else ""
            raw_p_args = params.get("arguments") if isinstance(params, dict) else None
            p_args: dict[str, Any] = raw_p_args if isinstance(raw_p_args, dict) else {}
            if p_name == "investigate_bug":
                q = str(p_args.get("query") or "").strip()
                if not q:
                    return {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "error": {"code": -32602, "message": "query argument is required"},
                    }
                hits_json = self._tool_search({"query": q, "top_k": 5})
                prompt_txt = (
                    f"Investigate the following issue using codelore's ranked candidates and Lore Notes:\n\n"
                    f"Query: {q}\n\nRanked files:\n```json\n{hits_json}\n```\n\n"
                    f"Use `codelore_read_chunks` and `codelore_callers` to confirm root cause before proposing a patch."
                )
            elif p_name == "pre_pr_review":
                base_ref = str(p_args.get("base_ref") or "")
                md = self._tool_review({"base_ref": base_ref, "format": "markdown"})
                prompt_txt = (
                    "Review these deterministic pre-PR findings (secrets, AST breaking signatures, "
                    "missing temporal co-changes, and test gaps) and advise how to resolve every critical/warning item:\n\n"
                    + md
                )
            elif p_name == "onboard_repo":
                wiki_md = self._tool_wiki({"format": "markdown"})
                prompt_txt = (
                    "Use this deterministic codelore Living DeepWiki to guide onboarding and explain the codebase architecture:\n\n"
                    + wiki_md[:12000]
                )
            else:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": f"Unknown prompt: {p_name}"},
                }
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "description": f"codelore prompt: {p_name}",
                    "messages": [
                        {"role": "user", "content": {"type": "text", "text": prompt_txt}}
                    ],
                },
            }

        if req_id is None:
            return None

        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    def serve_stdio(
        self,
        stdin: TextIO | None = None,
        stdout: TextIO | None = None,
    ) -> int:
        """Serve JSON-RPC 2.0 over newline-delimited stdio (standard MCP transport)."""
        in_stream = stdin or sys.stdin
        out_stream = stdout or sys.stdout

        while True:
            raw = in_stream.readline()
            if not raw:
                break
            line = raw.strip()
            if not line:
                continue

            # Tolerate LSP-style Content-Length headers if a client sends them.
            if line.lower().startswith("content-length:"):
                try:
                    length = int(line.split(":", 1)[1].strip())
                except ValueError:
                    continue
                # Consume header terminator line(s)
                while True:
                    hdr = in_stream.readline()
                    if not hdr or not hdr.strip():
                        break
                body = in_stream.read(length)
                if not body:
                    break
                line = body.strip()

            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                err = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": "Parse error"},
                }
                out_stream.write(json.dumps(err, ensure_ascii=False) + "\n")
                out_stream.flush()
                continue

            resp = self.handle_message(msg)
            if resp is not None:
                out_stream.write(json.dumps(resp, ensure_ascii=False) + "\n")
                out_stream.flush()

        return 0
