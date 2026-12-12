"""Zero-dependency local web workbench (``codelore ui``).

Serves an interactive Codebase Observatory over ``127.0.0.1`` using Python's
standard library :mod:`http.server` -- zero Node, zero npm, zero external CDN,
100% air-gap safe.

Endpoints (JSON API + self-contained single-page HTML):
    GET  /              Observatory SPA (HTML/CSS/JS, offline-capable)
    GET  /api/overview  Workspace stats, PageRank/layered/hotspot/coupling graph
    GET  /api/wiki      Deterministic multi-page living DeepWiki & reading path
    GET  /api/ask       Instant zero-LLM grounded Q&A with BM25F + symbol + cAST citations
    GET  /api/health    Architecture health, cycles, hotspots, temporal coupling & silos
    GET  /api/trace     Shortest execution/import path or downstream call tree
    GET  /api/search    Live inverted BM25F + PageRank search + cAST previews
    GET  /api/file      AST skeleton, cAST chunks, dependencies, blast radius & lore note
    GET  /api/preview   Lightweight Hover Page Preview for any file
    GET  /api/vault     Persistent bookmarks & file-attached Markdown lore notes
    POST /api/vault/bookmark  Toggle bookmark on a workspace file
    POST /api/vault/note      Save/update Markdown lore note for a workspace file
    GET  /api/symbols   Cross-file SymbolIndex search + callers
    GET  /api/impact    Multi-hop blast-radius impact analysis
    GET  /api/pack      Query-focused or custom-file context pack with secret redaction
    GET  /api/diff      Git working-tree diff impact (when in a git repo)
    GET  /api/poll      Lightweight debounced live-sync file watcher check
    GET  /api/canvas    Load JSON Canvas 1.0 spatial architecture board
    POST /api/canvas    Save spatial architecture board to .codelore_cache/canvas.json
    GET  /api/clients   Detect installed local CLIs/editors and list 10 supported clients
    GET  /api/bases     Vault Bases sortable/filterable properties table for all files
    GET  /api/review    Deterministic zero-LLM pre-PR code review over git diff
    POST /api/export-vault     Export portable Markdown Vault (.md + YAML + .canvas)
    POST /api/rescan    Incremental AST rescan
    POST /api/mcp/call  Invoke any of the 18 MCP tools live against workspace
    POST /api/setup     Generate or write native MCP config for any of 10 clients
"""
from __future__ import annotations

import json
import secrets
import threading
import time
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from . import __version__
from .ast_engine import parser_backend_info
from .diagnostics import architecture_health, build_deep_wiki, redact_secrets, trace_flow
from .integrations import (
    SUPPORTED_CLIENTS,
    auto_architecture_canvas,
    build_client_config,
    detect_installed_tools,
    export_vault,
)
from .mcp_server import TOOLS_SPEC, MCPServer
from .pack import pack_workspace
from .review import review_changes
from .router import CodeloreRouter, _is_test_path
from .symbol_index import SymbolIndex
from .vault import load_vault, save_vault
from .web_ui_html import OBSERVATORY_HTML

DEFAULT_UI_HOST = "127.0.0.1"
DEFAULT_UI_PORT = 8765


class ObservatoryState:
    """Thread-safe workspace state backing the local Observatory HTTP API."""

    def __init__(self, workspace: str | Path):
        self.workspace = Path(workspace).resolve()
        has_embed_cache = (self.workspace / ".codelore_cache" / "embeddings.json").is_file()
        self.router = CodeloreRouter(self.workspace, enable_embeddings=has_embed_cache)
        self.mcp = MCPServer(self.workspace)
        self.mcp.router = self.router
        self._lock = threading.RLock()
        self._last_scan_ms = 0.0
        self._health_cache: dict[str, Any] | None = None
        self.session_token: str = secrets.token_hex(24)
        self._canvas_path = self.workspace / ".codelore_cache" / "canvas.json"
        self._revision = 0
        self._last_poll_ts = 0.0
        self._last_mtime_sig: dict[str, tuple[int, int]] = {}
        self._graph_cache_rev: int = -1
        self._graph_cache_tuple: (
            tuple[dict[str, set[str]], dict[str, set[str]], dict[str, set[str]], SymbolIndex] | None
        ) = None
        self.rescan(force=False)
        self._last_mtime_sig = self._snapshot_mtimes()

    def _snapshot_mtimes(self) -> dict[str, tuple[int, int]]:
        sig: dict[str, tuple[int, int]] = {}
        for p in self.router.ast._iter_source_files():
            try:
                st = p.stat()
                rel = p.relative_to(self.workspace).as_posix()
                sig[rel] = (st.st_mtime_ns, st.st_size)
            except OSError:
                continue
        return sig

    def poll_changes(self, *, min_interval_sec: float = 0.0) -> dict[str, Any]:
        """Lightweight live-sync check: rescans incrementally if files changed."""
        with self._lock:
            now = time.monotonic()
            if min_interval_sec > 0.0 and self._last_poll_ts and (now - self._last_poll_ts) < min_interval_sec:
                return {
                    "changed": False,
                    "revision": self._revision,
                    "parsed": 0,
                    "scan_ms": 0.0,
                    "debounced": True,
                }
            self._last_poll_ts = now
            cur = self._snapshot_mtimes()
            if cur != self._last_mtime_sig:
                self._last_mtime_sig = cur
                rep = self.rescan(force=False)
                self._revision += 1
                return {
                    "changed": True,
                    "revision": self._revision,
                    "parsed": rep["parsed"],
                    "scan_ms": rep["scan_ms"],
                }
            return {"changed": False, "revision": self._revision, "parsed": 0, "scan_ms": 0.0}

    def canvas_load(self, *, reset: bool = False) -> dict[str, Any]:
        with self._lock:
            if not reset and self._canvas_path.is_file():
                try:
                    loaded = json.loads(self._canvas_path.read_text(encoding="utf-8"))
                    if isinstance(loaded, dict) and isinstance(loaded.get("nodes"), list):
                        return loaded
                except (OSError, json.JSONDecodeError):
                    pass
            skels = self.router.ast.all_skeletons()
            import_graph, _, combined, _ = self._combined_graph(skels)
            pr = self.router._graph_scores(skels, dict.fromkeys(skels, 1.0)) if any(combined.values()) else {}
            hl = self.health()
            return auto_architecture_canvas(skels, import_graph, pr, hl.get("layers", {}))

    def canvas_save(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            nodes = payload.get("nodes")
            edges = payload.get("edges")
            if not isinstance(nodes, list) or not isinstance(edges, list):
                raise ValueError("canvas payload must contain 'nodes' and 'edges' lists")
            clean = {"nodes": nodes, "edges": edges}
            self._canvas_path.parent.mkdir(parents=True, exist_ok=True)
            self._canvas_path.write_text(json.dumps(clean, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            return {"ok": True, "nodes": len(nodes), "edges": len(edges), "path": str(self._canvas_path)}

    def clients_info(self) -> dict[str, Any]:
        with self._lock:
            return {
                "supported": list(SUPPORTED_CLIENTS),
                "detected": detect_installed_tools(self.workspace),
            }

    def bases_table(self) -> dict[str, Any]:
        """Return Vault Bases structured property rows for every indexed file."""
        with self._lock:
            skels = self.router.ast.all_skeletons()
            import_graph, _, combined, _ = self._combined_graph(skels)
            pr = self.router._graph_scores(skels, dict.fromkeys(skels, 1.0)) if any(combined.values()) else {}
            hl = self.health()
            vault = self._load_vault()
            bookmarks = set(vault.get("bookmarks") or [])
            notes = vault.get("notes") or {}
            vault_meta = vault.get("meta") or {}

            layers = hl.get("layers") or {}
            orphans = set(hl.get("orphans") or [])
            cycle_nodes = {p for cyc in (hl.get("cycles") or []) for p in cyc}
            hotspot_map = {h["path"]: h for h in (hl.get("hotspots") or [])}
            silo_map = {s["path"]: s for s in (hl.get("knowledge_silos") or [])}

            in_deg: dict[str, int] = dict.fromkeys(skels, 0)
            for _src, dsts in import_graph.items():
                for dst in dsts:
                    if dst in in_deg:
                        in_deg[dst] += 1

            idx = SymbolIndex.from_skeletons(skels)
            rows: list[dict[str, Any]] = []
            for rel in sorted(skels):
                sk = skels[rel]
                hs = hotspot_map.get(rel, {})
                silo = silo_map.get(rel, {})
                syms = [s for s in idx.by_path.get(rel, ()) if s.kind not in ("variable", "key")]
                note_txt = str(notes.get(rel) or "").strip()
                line_count = int(sk.get("lines") or 0)
                if not line_count:
                    try:
                        line_count = (self.workspace / rel).read_bytes().count(b"\n") + 1
                    except OSError:
                        line_count = 0
                rows.append(
                    {
                        "path": rel,
                        "name": rel.rsplit("/", 1)[-1],
                        "dir": rel.rsplit("/", 1)[0] if "/" in rel else ".",
                        "language": str(sk.get("language") or "code"),
                        "layer": int(layers.get(rel, 0)),
                        "lines": line_count,
                        "symbols": len(syms),
                        "backlinks": in_deg.get(rel, 0),
                        "outgoing": len(import_graph.get(rel, ())),
                        "pagerank": round(pr.get(rel, 0.0), 4),
                        "hotspot_score": hs.get("score", 0),
                        "commits": hs.get("commits", 0),
                        "bus_factor": silo.get("bus_factor", 0),
                        "primary_author": silo.get("primary_author", ""),
                        "is_test": _is_test_path(rel),
                        "is_orphan": rel in orphans,
                        "in_cycle": rel in cycle_nodes,
                        "bookmarked": rel in bookmarks,
                        "has_note": bool(note_txt),
                        "stale_note": bool((vault_meta.get(rel) or {}).get("stale", False)),
                        "note_preview": note_txt.splitlines()[0][:64] if note_txt else "",
                    }
                )
            return {
                "workspace_name": self.workspace.name,
                "count": len(rows),
                "rows": rows,
            }

    def review(self, base_ref: str = "") -> dict[str, Any]:
        with self._lock:
            return review_changes(self.workspace, base_ref=base_ref)

    def export_vault_dir(self, output_dir: str = ".codelore_vault") -> dict[str, Any]:
        with self._lock:
            clean = (output_dir or ".codelore_vault").strip()
            target = (self.workspace / clean).resolve()
            try:
                target.relative_to(self.workspace)
            except ValueError as exc:
                raise ValueError(f"output_dir escapes workspace: {clean}") from exc
            return export_vault(self.workspace, target)

    # Backward-compatible alias
    export_obsidian = export_vault_dir

    def _load_vault(self) -> dict[str, Any]:
        return load_vault(self.workspace)

    def _save_vault(self, data: dict[str, Any]) -> None:
        save_vault(self.workspace, data)

    def vault_state(self) -> dict[str, Any]:
        with self._lock:
            return self._load_vault()

    def toggle_bookmark(self, relpath: str) -> dict[str, Any]:
        with self._lock:
            norm = relpath.strip().replace("\\", "/")
            if not norm:
                raise ValueError("path is required")
            data = self._load_vault()
            bms: list[str] = data["bookmarks"]
            if norm in bms:
                bms.remove(norm)
                bookmarked = False
            else:
                bms.append(norm)
                bookmarked = True
            self._save_vault(data)
            return {"path": norm, "bookmarked": bookmarked, "bookmarks": bms}

    def save_note(self, relpath: str, note: str) -> dict[str, Any]:
        with self._lock:
            norm = relpath.strip().replace("\\", "/")
            if not norm:
                raise ValueError("path is required")
            data = self._load_vault()
            cleaned = note.strip()
            if cleaned:
                data["notes"][norm] = note
            else:
                data["notes"].pop(norm, None)
            self._save_vault(data)
            return {"path": norm, "note": data["notes"].get(norm, ""), "notes_count": len(data["notes"])}

    def file_preview(self, relpath: str) -> dict[str, Any]:
        """Lightweight Hover Page Preview payload."""
        with self._lock:
            norm = relpath.strip().replace("\\", "/")
            if not norm:
                raise ValueError("path is required")
            target = (self.workspace / norm).resolve()
            try:
                target.relative_to(self.workspace)
            except ValueError as exc:
                raise ValueError(f"path escapes workspace: {norm}") from exc
            if not target.is_file():
                raise FileNotFoundError(f"file not found: {norm}")

            skels = self.router.ast.all_skeletons()
            skel = skels.get(norm) or {}
            graph = self.router._build_import_graph(skels)
            idx = SymbolIndex.from_skeletons(skels)
            deps = SymbolIndex.file_dependencies(norm, graph)
            raw = target.read_text(encoding="utf-8", errors="replace").lstrip("\ufeff")
            vault = self._load_vault()
            syms = [
                d.qualname
                for d in idx.by_path.get(norm, ())
                if d.kind in ("class", "function", "async_function") and not d.name.startswith("_")
            ][:8]
            return {
                "path": norm,
                "abs_path": target.as_posix(),
                "language": str(skel.get("language") or "python"),
                "lines": len(raw.splitlines()),
                "doc": str(skel.get("module_doc") or "")[:200],
                "note": vault["notes"].get(norm, "")[:240],
                "backlinks": len(deps["imported_by"]),
                "outgoing": len(deps["imports"]),
                "symbols": syms,
                "snippet": "\n".join(raw.splitlines()[:22])[:1100],
            }

    def _combined_graph(
        self, skels: dict[str, dict[str, Any]]
    ) -> tuple[dict[str, set[str]], dict[str, set[str]], dict[str, set[str]], SymbolIndex]:
        rev = self.router.ast.cache_revision()
        if self._graph_cache_rev == rev and self._graph_cache_tuple is not None:
            return self._graph_cache_tuple
        import_graph = self.router._build_import_graph(skels)
        idx = SymbolIndex.from_skeletons(skels)
        ref_graph = idx.reference_graph()
        combined: dict[str, set[str]] = {p: set(import_graph.get(p, ())) for p in skels}
        for src, dsts in ref_graph.items():
            if src in combined:
                combined[src].update(d for d in dsts if d in combined and d != src)
        res = (import_graph, ref_graph, combined, idx)
        self._graph_cache_rev = rev
        self._graph_cache_tuple = res
        return res

    def rescan(self, force: bool = False) -> dict[str, Any]:
        with self._lock:
            t0 = time.perf_counter()
            rep = self.router.ast.scan(force=force)
            self._last_scan_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            self.mcp._indexed = True
            self._health_cache = None
            return {
                "parsed": rep.parsed,
                "cached": rep.cached,
                "errors": rep.errors,
                "total": rep.total,
                "scan_ms": self._last_scan_ms,
            }

    def health(self, *, refresh: bool = False) -> dict[str, Any]:
        with self._lock:
            if self._health_cache is not None and not refresh:
                return self._health_cache
            skels = self.router.ast.all_skeletons()
            import_graph, ref_graph, combined, _ = self._combined_graph(skels)
            pr = self.router._graph_scores(skels, dict.fromkeys(skels, 1.0)) if any(combined.values()) else {}
            report = architecture_health(
                self.workspace,
                skels,
                import_graph,
                ref_graph=ref_graph,
                pagerank=pr,
                include_secrets=True,
            )
            self._health_cache = report
            return report

    def overview(self) -> dict[str, Any]:
        with self._lock:
            skels = self.router.ast.all_skeletons()
            import_graph, ref_graph, combined, _ = self._combined_graph(skels)
            pr = self.router._graph_scores(skels, dict.fromkeys(skels, 1.0)) if any(combined.values()) else {}
            health_rep = self.health()

            in_deg: dict[str, int] = dict.fromkeys(skels, 0)
            for outs in combined.values():
                for dst in outs:
                    if dst in in_deg:
                        in_deg[dst] += 1

            hotspot_map = {h["path"]: h for h in health_rep.get("hotspots", [])}
            cycle_set = set(health_rep.get("cycle_nodes", []))
            orphan_set = set(health_rep.get("orphans", []))
            layers_map = health_rep.get("layers", {})
            churn_map = health_rep.get("churn", {})

            lang_counts: dict[str, int] = {}
            total_symbols = 0
            total_bytes = 0
            nodes: list[dict[str, Any]] = []

            for rel in sorted(skels):
                skel = skels[rel]
                lang = str(skel.get("language") or "python")
                lang_counts[lang] = lang_counts.get(lang, 0) + 1
                size = int(skel.get("size") or 0)
                total_bytes += size
                n_cls = len(skel.get("classes") or [])
                n_fn = len(skel.get("functions") or [])
                n_m = sum(len(c.get("methods") or []) for c in (skel.get("classes") or []))
                sym_count = n_cls + n_fn + n_m
                total_symbols += sym_count
                top_dir = rel.split("/", 1)[0] if "/" in rel else "."
                hs = hotspot_map.get(rel) or {}
                nodes.append(
                    {
                        "id": rel,
                        "label": rel.rsplit("/", 1)[-1],
                        "dir": top_dir,
                        "language": lang,
                        "size": size,
                        "symbols": sym_count,
                        "classes": n_cls,
                        "functions": n_fn + n_m,
                        "pagerank": round(pr.get(rel, 0.0), 4),
                        "in_degree": in_deg.get(rel, 0),
                        "out_degree": len(combined.get(rel, ())),
                        "layer": int(layers_map.get(rel, 0)),
                        "churn": int(churn_map.get(rel, 0)),
                        "hotspot_score": float(hs.get("score", 0.0)),
                        "hotspot_risk": str(hs.get("risk", "low")),
                        "in_cycle": rel in cycle_set,
                        "is_orphan": rel in orphan_set,
                        "is_test": _is_test_path(rel),
                        "has_semantic": isinstance(skel.get("semantic"), dict),
                        "doc": str(skel.get("module_doc") or "")[:160],
                    }
                )

            edges: list[dict[str, Any]] = []
            seen_edges: set[tuple[str, str]] = set()
            cycle_edge_pairs: set[tuple[str, str]] = set()
            for cyc in health_rep.get("cycles", []):
                for a, b in zip(cyc, cyc[1:], strict=False):
                    cycle_edge_pairs.add((a, b))

            for src, dsts in import_graph.items():
                for dst in sorted(dsts):
                    if dst in skels and src != dst:
                        edges.append(
                            {
                                "source": src,
                                "target": dst,
                                "kind": "import",
                                "in_cycle": (src, dst) in cycle_edge_pairs,
                            }
                        )
                        seen_edges.add((src, dst))
            for src, dsts in ref_graph.items():
                for dst in sorted(dsts):
                    if dst in skels and src != dst and (src, dst) not in seen_edges:
                        edges.append(
                            {
                                "source": src,
                                "target": dst,
                                "kind": "call",
                                "in_cycle": (src, dst) in cycle_edge_pairs,
                            }
                        )
                        seen_edges.add((src, dst))

            return {
                "version": __version__,
                "workspace": str(self.workspace),
                "workspace_name": self.workspace.name,
                "ranking_mode": self.router.ranking_mode,
                "parser_backend": parser_backend_info(),
                "stats": {
                    "files": len(skels),
                    "edges": len(edges),
                    "symbols": total_symbols,
                    "bytes": total_bytes,
                    "estimated_tokens": max(1, total_bytes // 4),
                    "scan_ms": self._last_scan_ms,
                    "health_score": health_rep["score"],
                    "health_grade": health_rep["grade"],
                    "cycles": health_rep["summary"]["cycles"],
                    "orphans": health_rep["summary"]["orphans"],
                    "secrets": health_rep["summary"]["secrets"],
                    "layers": health_rep["summary"]["layers"],
                    "hidden_couplings": health_rep["summary"].get("hidden_couplings", 0),
                },
                "languages": dict(sorted(lang_counts.items(), key=lambda kv: (-kv[1], kv[0]))),
                "mcp_tools": [{"name": t["name"], "description": t["description"]} for t in TOOLS_SPEC],
                "temporal_coupling": health_rep.get("temporal_coupling", []),
                "nodes": nodes,
                "edges": edges,
            }

    def wiki(self) -> dict[str, Any]:
        with self._lock:
            skels = self.router.ast.all_skeletons()
            import_graph, _, combined, idx = self._combined_graph(skels)
            pr = self.router._graph_scores(skels, dict.fromkeys(skels, 1.0)) if any(combined.values()) else {}
            hl = self.health()
            return build_deep_wiki(self.workspace, skels, import_graph, idx, pagerank=pr, health=hl)

    def ask(self, query: str) -> dict[str, Any]:
        """Instant zero-LLM grounded answer combining BM25F, SymbolIndex & cAST chunks."""
        with self._lock:
            q = query.strip()
            if not q:
                raise ValueError("q is required")
            sr = self.search(q, top_k=6)
            skels = self.router.ast.all_skeletons()
            idx = SymbolIndex.from_skeletons(skels)
            graph = self.router._build_import_graph(skels)

            # Match relevant symbols across query tokens
            matched_syms: list[dict[str, Any]] = []
            seen_sym: set[tuple[str, str]] = set()
            for tok in [q, *sr.get("tokens", [])[:5]]:
                if len(tok) < 3:
                    continue
                for d in idx.find_symbol(tok, exact=False, limit=4):
                    key = (d.path, d.qualname)
                    if key in seen_sym or d.kind in ("variable", "key", "field"):
                        continue
                    seen_sym.add(key)
                    matched_syms.append(
                        {
                            "name": d.qualname,
                            "kind": d.kind,
                            "path": d.path,
                            "lineno": d.lineno,
                            "signature": d.signature[:90],
                            "doc": d.doc[:140],
                            "callers": len(idx.find_callers(d.name, limit=30)),
                        }
                    )
                    if len(matched_syms) >= 8:
                        break
                if len(matched_syms) >= 8:
                    break

            top_results = sr.get("results", [])
            summary_bullets: list[str] = []
            for r in top_results[:4]:
                doc = r.get("summary") or r.get("doc") or f"{r['language']} module"
                deps = SymbolIndex.file_dependencies(r["path"], graph)
                dep_note = (
                    f" (used by {len(deps['imported_by'])} file(s))"
                    if deps["imported_by"]
                    else ""
                )
                summary_bullets.append(f"{r['path']}{dep_note}: {doc}")

            return {
                "query": q,
                "latency_ms": sr["latency_ms"],
                "ranking_mode": sr["ranking_mode"],
                "summary_bullets": summary_bullets,
                "matched_symbols": matched_syms,
                "results": top_results,
            }

    def trace(self, source: str, target: str = "", depth: int = 5) -> dict[str, Any]:
        with self._lock:
            skels = self.router.ast.all_skeletons()
            graph = self.router._build_import_graph(skels)
            idx = SymbolIndex.from_skeletons(skels)
            return trace_flow(graph, idx, source, target=target or None, max_depth=depth)

    def search(self, query: str, top_k: int = 12) -> dict[str, Any]:
        with self._lock:
            q = query.strip()
            t0 = time.perf_counter()
            ranked = self.router.rank(q) if q else []
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            q_tokens = self.router._query_tokens(q, project_name=self.workspace.name.lower() or None)

            items: list[dict[str, Any]] = []
            for idx_pos, rf in enumerate(ranked[:top_k]):
                chunk = ""
                orig_chars = 0
                if idx_pos < 5:
                    p = self.workspace / rf.path
                    try:
                        raw = p.read_text(encoding="utf-8", errors="replace").lstrip("\ufeff")
                        orig_chars = len(raw)
                        chunk = (
                            raw
                            if len(raw) <= 2800
                            else self.router._relevant_chunks(raw, q_tokens, 2800, skeleton=rf.skeleton)
                        )
                    except OSError:
                        chunk = ""
                items.append(
                    {
                        "path": rf.path,
                        "language": str(rf.skeleton.get("language") or "python"),
                        "score": round(rf.score, 4),
                        "graph_score": round(rf.graph_score, 4) if rf.graph_score is not None else None,
                        "embed_score": round(rf.embed_score, 4) if rf.embed_score is not None else None,
                        "matches": rf.matches[:10],
                        "doc": str(rf.skeleton.get("module_doc") or "")[:180],
                        "summary": str(rf.semantic.get("summary") or "") if rf.semantic else "",
                        "chunk": chunk,
                        "orig_chars": orig_chars,
                        "chunk_chars": len(chunk),
                        "savings_pct": round((1.0 - len(chunk) / max(orig_chars, 1)) * 100.0, 1)
                        if orig_chars > 0
                        else 0.0,
                    }
                )
            return {
                "query": q,
                "tokens": q_tokens,
                "latency_ms": elapsed_ms,
                "ranking_mode": self.router.ranking_mode,
                "results": items,
            }

    def file_detail(self, relpath: str, query: str = "") -> dict[str, Any]:
        with self._lock:
            norm = relpath.strip().replace("\\", "/")
            if not norm:
                raise ValueError("path is required")
            target = (self.workspace / norm).resolve()
            try:
                target.relative_to(self.workspace)
            except ValueError as exc:
                raise ValueError(f"path escapes workspace: {norm}") from exc
            if not target.is_file():
                raise FileNotFoundError(f"file not found: {norm}")

            skels = self.router.ast.all_skeletons()
            skel = skels.get(norm) or {}
            graph = self.router._build_import_graph(skels)
            idx = SymbolIndex.from_skeletons(skels)
            deps = SymbolIndex.file_dependencies(norm, graph)
            impact = idx.impact_analysis(norm, graph, max_depth=3)

            raw = target.read_text(encoding="utf-8", errors="replace").lstrip("\ufeff")
            q_tokens = self.router._query_tokens(query) if query.strip() else []
            if len(raw) <= 6000:
                excerpt = raw
                truncated = False
            elif q_tokens:
                excerpt = self.router._relevant_chunks(raw, q_tokens, 6000, skeleton=skel)
                truncated = True
            else:
                excerpt = raw[:6000]
                truncated = True

            vault = self._load_vault()
            symbols = [d.to_dict() for d in idx.by_path.get(norm, ())]
            return {
                "path": norm,
                "abs_path": target.as_posix(),
                "language": str(skel.get("language") or "python"),
                "lines": len(raw.splitlines()),
                "chars": len(raw),
                "module_doc": skel.get("module_doc"),
                "semantic": skel.get("semantic"),
                "symbols": symbols,
                "deps": deps,
                "impact": impact,
                "excerpt": excerpt,
                "truncated": truncated,
                "note": vault["notes"].get(norm, ""),
                "bookmarked": norm in vault["bookmarks"],
            }

    def symbols(self, query: str = "", kind: str | None = None, limit: int = 80) -> dict[str, Any]:
        with self._lock:
            skels = self.router.ast.all_skeletons()
            idx = SymbolIndex.from_skeletons(skels)
            q = query.strip()
            if q:
                defs = idx.find_symbol(q, exact=False, kind=kind or None, limit=limit)
                out: list[dict[str, Any]] = []
                for d in defs:
                    row = d.to_dict()
                    row["caller_count"] = len(idx.find_callers(d.name, limit=50))
                    out.append(row)
            else:
                candidates = [
                    d
                    for d in idx.definitions
                    if (not kind or d.kind == kind)
                    and d.kind in ("class", "function", "async_function", "method", "async_method")
                    and not d.name.startswith("_")
                ]
                ranked_rows: list[tuple[tuple[int, int, str], dict[str, Any]]] = []
                for d in candidates:
                    cc = len(idx.find_callers(d.name, limit=50))
                    row = d.to_dict()
                    row["caller_count"] = cc
                    ranked_rows.append(((1 if _is_test_path(d.path) else 0, -cc, d.qualname.lower()), row))
                ranked_rows.sort(key=lambda item: item[0])
                out = [row for _, row in ranked_rows[:limit]]
            return {"query": q, "count": len(out), "total_definitions": len(idx.definitions), "symbols": out}

    def impact(self, target: str, depth: int = 3) -> dict[str, Any]:
        with self._lock:
            skels = self.router.ast.all_skeletons()
            graph = self.router._build_import_graph(skels)
            idx = SymbolIndex.from_skeletons(skels)
            return idx.impact_analysis(target, graph, max_depth=max(1, min(5, depth)))

    def pack(
        self,
        query: str = "",
        budget: int = 8000,
        fmt: str = "xml",
        top: int = 8,
        redact: bool = True,
        files: list[str] | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            if files:
                skels = self.router.ast.all_skeletons()
                selected = [f.strip().replace("\\", "/") for f in files if f.strip().replace("\\", "/") in skels]
                budget_chars = max(1200, max(500, min(64_000, budget)) * 4)
                total_chars = sum(int(skels[p].get("size") or 0) for p in skels)
                per_file = max(1200, budget_chars // max(1, len(selected)))
                redacted_total = 0
                parts: list[str] = [
                    f'<codelore_pack workspace="{self.workspace.name}" files="{len(selected)}/{len(skels)}" mode="custom">'
                    if fmt == "xml"
                    else f"# Codelore Custom Pack ({self.workspace.name})\n"
                ]
                included: list[str] = []
                for rel in selected:
                    p = self.workspace / rel
                    try:
                        raw = p.read_text(encoding="utf-8", errors="replace").lstrip("\ufeff")
                    except OSError:
                        continue
                    excerpt = raw if len(raw) <= per_file else raw[:per_file] + "\n# ... truncated ..."
                    if redact:
                        excerpt, n_red = redact_secrets(excerpt)
                        redacted_total += n_red
                    lang = str(skels[rel].get("language") or "python")
                    included.append(rel)
                    if fmt == "xml":
                        parts.append(f'<file path="{rel}" language="{lang}">\n<source>\n{excerpt}\n</source>\n</file>')
                    else:
                        parts.append(f"## `{rel}`\n```{lang}\n{excerpt}\n```\n")
                if fmt == "xml":
                    parts.append("</codelore_pack>")
                content = "\n".join(parts)
                return {
                    "format": fmt,
                    "query": query or "(custom selection)",
                    "files_included": included,
                    "total_workspace_files": len(skels),
                    "estimated_tokens": max(1, len(content) // 4),
                    "workspace_tokens": max(1, total_chars // 4),
                    "compression_ratio": round(total_chars / max(len(content), 1), 2),
                    "secrets_redacted": redacted_total,
                    "content": content,
                }
            res = pack_workspace(
                self.workspace,
                query=query,
                budget_tokens=max(500, min(64_000, budget)),
                max_files=max(1, min(25, top)),
                fmt=fmt,
                rescan=False,
                redact=redact,
            )
            return {
                "format": res.fmt,
                "query": res.query,
                "files_included": res.files_included,
                "total_workspace_files": res.total_workspace_files,
                "estimated_tokens": res.estimated_tokens,
                "workspace_tokens": res.workspace_tokens,
                "compression_ratio": round(res.compression_ratio, 2),
                "secrets_redacted": res.secrets_redacted,
                "content": res.content,
            }

    def diff_context(self) -> dict[str, Any]:
        with self._lock:
            res = self.mcp.call_tool("codelore_diff_context", {})
            if res.get("isError"):
                return {"error": res["content"][0]["text"], "changed_files": []}
            parsed: dict[str, Any] = json.loads(res["content"][0]["text"])
            return parsed

    def mcp_call(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            t0 = time.perf_counter()
            res = self.mcp.call_tool(tool_name, arguments)
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return {
                "tool": tool_name,
                "latency_ms": elapsed_ms,
                "isError": bool(res.get("isError")),
                "text": res["content"][0]["text"] if res.get("content") else "",
            }

    def setup_config(self, client: str, *, use_python: bool = False, write: bool = False) -> dict[str, Any]:
        with self._lock:
            return build_client_config(self.workspace, client, use_python=use_python, write=write)


def _extract_hostname(host_header: str) -> str:
    raw = host_header.strip().lower()
    if not raw:
        return ""
    if raw.startswith("["):
        end = raw.find("]")
        return raw[1:end] if end != -1 else raw
    return raw.split(":", 1)[0]


def _make_handler(
    state: ObservatoryState,
    *,
    allowed_host: str = DEFAULT_UI_HOST,
) -> type[BaseHTTPRequestHandler]:
    allowed_hosts = frozenset({"127.0.0.1", "localhost", "::1", allowed_host.strip().lower()})

    class ObservatoryHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _is_host_allowed(self) -> bool:
            host_hdr = self.headers.get("Host", "")
            if not host_hdr:
                return True
            return _extract_hostname(host_hdr) in allowed_hosts

        def _is_origin_allowed(self) -> bool:
            origin = (self.headers.get("Origin") or "").strip()
            if not origin:
                return True
            parsed = urlparse(origin)
            if parsed.scheme not in ("http", "https"):
                return False
            hostname = (parsed.hostname or "").lower()
            if hostname not in allowed_hosts:
                return False
            addr = self.server.server_address
            server_port = int(addr[1]) if isinstance(addr, tuple) and len(addr) >= 2 else None
            return not (parsed.port is not None and server_port is not None and parsed.port != server_port)

        def _authorize_write(self) -> bool:
            if not self._is_host_allowed():
                self._send_json(
                    {"error": "forbidden: invalid Host header (DNS rebinding protection)"},
                    status=HTTPStatus.FORBIDDEN,
                )
                return False
            if not self._is_origin_allowed():
                self._send_json(
                    {"error": "forbidden: cross-origin write blocked"},
                    status=HTTPStatus.FORBIDDEN,
                )
                return False
            token = (self.headers.get("X-Codelore-Token") or "").strip()
            if not token or not secrets.compare_digest(token, state.session_token):
                self._send_json(
                    {"error": "forbidden: missing or invalid X-Codelore-Token"},
                    status=HTTPStatus.FORBIDDEN,
                )
                return False
            return True

        def _send_security_headers(self) -> None:
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")

        def _send_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self._send_security_headers()
            self.end_headers()
            self.wfile.write(body)

        def _send_html(self, html: str) -> None:
            body = html.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self._send_security_headers()
            self.end_headers()
            self.wfile.write(body)

        def _read_json_body(self) -> dict[str, Any]:
            raw_len = int(self.headers.get("Content-Length", "0") or 0)
            if raw_len <= 0:
                return {}
            raw = self.rfile.read(min(raw_len, 1_000_000))
            data = json.loads(raw.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("JSON body must be an object")
            return data

        def do_GET(self) -> None:
            if not self._is_host_allowed():
                self._send_json(
                    {"error": "forbidden: invalid Host header (DNS rebinding protection)"},
                    status=HTTPStatus.FORBIDDEN,
                )
                return
            parsed = urlparse(self.path)
            qs = parse_qs(parsed.query)
            route = parsed.path

            def _param(name: str, default: str = "") -> str:
                vals = qs.get(name)
                return vals[0] if vals else default

            try:
                if route in ("/", "/index.html"):
                    self._send_html(OBSERVATORY_HTML.replace("__CODELORE_TOKEN__", state.session_token, 1))
                    return
                if route == "/api/overview":
                    self._send_json(state.overview())
                    return
                if route == "/api/wiki":
                    self._send_json(state.wiki())
                    return
                if route == "/api/ask":
                    self._send_json(state.ask(_param("q")))
                    return
                if route == "/api/health":
                    refresh = _param("refresh", "0") in ("1", "true", "yes")
                    self._send_json(state.health(refresh=refresh))
                    return
                if route == "/api/trace":
                    depth = max(1, min(8, int(_param("depth", "5") or 5)))
                    self._send_json(state.trace(_param("source"), target=_param("target"), depth=depth))
                    return
                if route == "/api/search":
                    top_k = max(1, min(30, int(_param("top", "12") or 12)))
                    self._send_json(state.search(_param("q"), top_k=top_k))
                    return
                if route == "/api/file":
                    self._send_json(state.file_detail(_param("path"), query=_param("q")))
                    return
                if route == "/api/preview":
                    self._send_json(state.file_preview(_param("path")))
                    return
                if route == "/api/vault":
                    self._send_json(state.vault_state())
                    return
                if route == "/api/poll":
                    debounce = 1.0 if _param("debounce", "0") in ("1", "true", "yes") else 0.0
                    self._send_json(state.poll_changes(min_interval_sec=debounce))
                    return
                if route == "/api/canvas":
                    reset = _param("reset", "0") in ("1", "true", "yes")
                    self._send_json(state.canvas_load(reset=reset))
                    return
                if route == "/api/clients":
                    self._send_json(state.clients_info())
                    return
                if route == "/api/bases":
                    self._send_json(state.bases_table())
                    return
                if route == "/api/review":
                    self._send_json(state.review(base_ref=_param("base")))
                    return
                if route == "/api/symbols":
                    limit = max(1, min(200, int(_param("limit", "80") or 80)))
                    self._send_json(state.symbols(_param("q"), kind=_param("kind") or None, limit=limit))
                    return
                if route == "/api/impact":
                    depth = max(1, min(5, int(_param("depth", "3") or 3)))
                    self._send_json(state.impact(_param("target"), depth=depth))
                    return
                if route == "/api/pack":
                    budget = int(_param("budget", "8000") or 8000)
                    top = int(_param("top", "8") or 8)
                    fmt = _param("format", "xml") or "xml"
                    redact = _param("redact", "1") not in ("0", "false", "no")
                    raw_files = _param("files", "")
                    file_list = [x for x in raw_files.split(",") if x.strip()] if raw_files else None
                    self._send_json(
                        state.pack(
                            _param("q"),
                            budget=budget,
                            fmt=fmt,
                            top=top,
                            redact=redact,
                            files=file_list,
                        )
                    )
                    return
                if route == "/api/diff":
                    self._send_json(state.diff_context())
                    return
                self._send_json({"error": f"not found: {route}"}, status=HTTPStatus.NOT_FOUND)
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.NOT_FOUND)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.INTERNAL_SERVER_ERROR)

        def do_POST(self) -> None:
            if not self._authorize_write():
                return
            route = urlparse(self.path).path
            try:
                body = self._read_json_body()
                if route == "/api/rescan":
                    self._send_json(state.rescan(force=bool(body.get("force", False))))
                    return
                if route == "/api/vault/bookmark":
                    self._send_json(state.toggle_bookmark(str(body.get("path") or "")))
                    return
                if route == "/api/vault/note":
                    self._send_json(state.save_note(str(body.get("path") or ""), str(body.get("note") or "")))
                    return
                if route == "/api/canvas":
                    self._send_json(state.canvas_save(body))
                    return
                if route in ("/api/export-vault", "/api/export-obsidian"):
                    default_dir = ".codelore_obsidian_vault" if route == "/api/export-obsidian" else ".codelore_vault"
                    self._send_json(state.export_vault_dir(str(body.get("output_dir") or default_dir)))
                    return
                if route == "/api/mcp/call":
                    tool = str(body.get("name") or "").strip()
                    args = body.get("arguments") or {}
                    if not tool or not isinstance(args, dict):
                        raise ValueError("name (string) and arguments (object) are required")
                    self._send_json(state.mcp_call(tool, args))
                    return
                if route == "/api/setup":
                    client = str(body.get("client") or "claude").strip().lower()
                    self._send_json(
                        state.setup_config(
                            client,
                            use_python=bool(body.get("use_python", False)),
                            write=bool(body.get("write", False)),
                        )
                    )
                    return
                self._send_json({"error": f"not found: {route}"}, status=HTTPStatus.NOT_FOUND)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.INTERNAL_SERVER_ERROR)

    return ObservatoryHandler


def create_ui_server(
    workspace: str | Path,
    *,
    host: str = DEFAULT_UI_HOST,
    port: int = DEFAULT_UI_PORT,
) -> tuple[ThreadingHTTPServer, ObservatoryState]:
    """Create a bound localhost HTTP server for the Observatory UI."""
    state = ObservatoryState(workspace)
    handler = _make_handler(state, allowed_host=host)
    try:
        server = ThreadingHTTPServer((host, port), handler)
    except OSError:
        # Requested port busy: bind an ephemeral free localhost port automatically
        server = ThreadingHTTPServer((host, 0), handler)
    return server, state


def serve_ui(
    workspace: str | Path,
    *,
    host: str = DEFAULT_UI_HOST,
    port: int = DEFAULT_UI_PORT,
    open_browser: bool = True,
) -> int:
    """Launch ``codelore ui`` and block until Ctrl+C."""
    server, state = create_ui_server(workspace, host=host, port=port)
    actual_port = int(server.server_address[1])
    url = f"http://{host}:{actual_port}/"
    print(f"[codelore ui] Observatory v{__version__} -> {url}")
    print(f"[codelore ui] workspace: {state.workspace}")
    print("[codelore ui] press Ctrl+C to stop.")
    if open_browser:
        threading.Timer(0.25, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[codelore ui] stopped.")
    finally:
        server.server_close()
    return 0
