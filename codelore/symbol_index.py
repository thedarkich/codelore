"""Cross-file Symbol Graph & Reference Index (zero external deps).

Built deterministically from the AST sidecar cache (no LSP daemons, no
vector DB, sub-millisecond lookups on typical workspaces). Provides:

  * ``find_symbol(name)``      -- locate class/function/method/variable definitions
  * ``find_callers(name)``     -- find callers, importers, and subclasses across files
  * ``file_dependencies(path)``-- outgoing imports and reverse importers
  * ``reference_graph()``      -- file -> file edges from cross-file calls/inheritance
"""
from __future__ import annotations

import re
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Any

_TEST_FILE_RE = re.compile(
    r"(?:^|/)(?:tests?|__tests__|spec|specs)/|(?:^|/)test_[^/]+$|_(?:test|spec)\.[^/]+$|\.(?:test|spec)\.[^/]+$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class SymbolDef:
    """A symbol definition extracted from the AST sidecar."""

    name: str
    qualname: str
    kind: str  # class | function | async_function | method | async_method | variable | ...
    path: str
    lineno: int
    end_lineno: int
    signature: str = ""
    doc: str = ""
    bases: tuple[str, ...] = ()
    decorators: tuple[str, ...] = ()
    calls: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "name": self.name,
            "qualname": self.qualname,
            "kind": self.kind,
            "path": self.path,
            "lineno": self.lineno,
            "end_lineno": self.end_lineno,
        }
        if self.signature:
            out["signature"] = self.signature
        if self.doc:
            out["doc"] = self.doc
        if self.bases:
            out["bases"] = list(self.bases)
        if self.decorators:
            out["decorators"] = list(self.decorators)
        if self.calls:
            out["calls"] = list(self.calls)
        return out


@dataclass(frozen=True)
class CallerRef:
    """A cross-file or intra-file reference to a symbol."""

    path: str
    caller: str  # enclosing qualname or "<module>"
    lineno: int
    kind: str  # call | reference | import | subclass
    confidence: str = "high"  # high | medium | low

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "caller": self.caller,
            "lineno": self.lineno,
            "kind": self.kind,
            "confidence": self.confidence,
        }


def _safe_int(value: Any, default: int = 1) -> int:
    try:
        return int(value) if value is not None else default
    except (TypeError, ValueError):
        return default


@dataclass
class SymbolIndex:
    """In-memory cross-file symbol table and caller index."""

    definitions: list[SymbolDef] = field(default_factory=list)
    by_name: dict[str, list[SymbolDef]] = field(default_factory=lambda: defaultdict(list))
    by_lower: dict[str, list[SymbolDef]] = field(default_factory=lambda: defaultdict(list))
    by_path: dict[str, list[SymbolDef]] = field(default_factory=lambda: defaultdict(list))
    _callers_by_name: dict[str, list[CallerRef]] = field(
        default_factory=lambda: defaultdict(list)
    )

    @classmethod
    def from_skeletons(cls, skeletons: dict[str, dict[str, Any]]) -> SymbolIndex:
        """Build a SymbolIndex from ``ASTEngine.all_skeletons()``."""
        index = cls()
        for relpath, skel in skeletons.items():
            if not isinstance(skel, dict) or skel.get("parse_error"):
                continue

            # 1. Classes and their methods
            for c in skel.get("classes") or []:
                cname = str(c.get("name") or "")
                if not cname:
                    continue
                c_start = _safe_int(c.get("lineno") or c.get("line"), 1)
                c_end = _safe_int(c.get("end_lineno"), c_start)
                bases = tuple(str(b) for b in (c.get("bases") or []) if b)
                c_def = SymbolDef(
                    name=cname,
                    qualname=cname,
                    kind=str(c.get("type") or "class"),
                    path=relpath,
                    lineno=c_start,
                    end_lineno=c_end,
                    doc=str(c.get("doc") or ""),
                    bases=bases,
                )
                index._add_def(c_def)

                for base in bases:
                    base_leaf = base.split("[", 1)[0].split(".")[-1].strip()
                    if base_leaf:
                        index._callers_by_name[base_leaf].append(
                            CallerRef(
                                path=relpath,
                                caller=cname,
                                lineno=c_start,
                                kind="subclass",
                            )
                        )

                for m in c.get("methods") or []:
                    mname = str(m.get("name") or "")
                    if not mname:
                        continue
                    m_start = _safe_int(m.get("lineno") or m.get("line"), c_start)
                    m_end = _safe_int(m.get("end_lineno"), m_start)
                    calls = tuple(str(x) for x in (m.get("calls") or []) if x)
                    m_def = SymbolDef(
                        name=mname,
                        qualname=f"{cname}.{mname}",
                        kind=str(m.get("type") or "method"),
                        path=relpath,
                        lineno=m_start,
                        end_lineno=m_end,
                        signature=str(m.get("signature") or ""),
                        doc=str(m.get("doc") or ""),
                        decorators=tuple(str(d) for d in (m.get("decorators") or []) if d),
                        calls=calls,
                    )
                    index._add_def(m_def)
                    for callee in calls:
                        index._callers_by_name[callee].append(
                            CallerRef(
                                path=relpath,
                                caller=m_def.qualname,
                                lineno=m_start,
                                kind="call",
                            )
                        )

            # 2. Top-level functions
            for fn in skel.get("functions") or []:
                fname = str(fn.get("name") or "")
                if not fname:
                    continue
                f_start = _safe_int(fn.get("lineno") or fn.get("line"), 1)
                f_end = _safe_int(fn.get("end_lineno"), f_start)
                calls = tuple(str(x) for x in (fn.get("calls") or []) if x)
                f_def = SymbolDef(
                    name=fname,
                    qualname=fname,
                    kind=str(fn.get("type") or "function"),
                    path=relpath,
                    lineno=f_start,
                    end_lineno=f_end,
                    signature=str(fn.get("signature") or ""),
                    doc=str(fn.get("doc") or ""),
                    decorators=tuple(str(d) for d in (fn.get("decorators") or []) if d),
                    calls=calls,
                )
                index._add_def(f_def)
                for callee in calls:
                    index._callers_by_name[callee].append(
                        CallerRef(
                            path=relpath,
                            caller=fname,
                            lineno=f_start,
                            kind="call",
                        )
                    )

            # 3. Module-level variables / constants / keys
            for var in skel.get("variables") or []:
                vname = str(var.get("name") or "")
                if not vname:
                    continue
                v_line = _safe_int(var.get("lineno") or var.get("line"), 1)
                v_def = SymbolDef(
                    name=vname,
                    qualname=vname,
                    kind=str(var.get("type") or "variable"),
                    path=relpath,
                    lineno=v_line,
                    end_lineno=v_line,
                    signature=str(var.get("annotation") or ""),
                )
                index._add_def(v_def)

            # 4. Imports as symbol references + alias map (import { orig as local } / from m import orig as local)
            alias_map: dict[str, str] = {}
            for imp in skel.get("imports") or []:
                imp_name = str(imp.get("name") or "").strip()
                imp_alias = str(imp.get("alias") or imp.get("asname") or "").strip()
                imp_line = _safe_int(imp.get("line"), 1)
                if imp_name and imp_name != "*":
                    index._callers_by_name[imp_name].append(
                        CallerRef(
                            path=relpath,
                            caller="<module>",
                            lineno=imp_line,
                            kind="import",
                        )
                    )
                    if imp_alias and imp_alias != imp_name:
                        alias_map[imp_alias] = imp_name

            # Resolve aliased calls in functions/methods back to the original symbol name
            if alias_map:
                for d in index.by_path.get(relpath, ()):
                    for callee in d.calls:
                        orig_name = alias_map.get(callee)
                        if orig_name:
                            index._callers_by_name[orig_name].append(
                                CallerRef(
                                    path=relpath,
                                    caller=d.qualname,
                                    lineno=d.lineno,
                                    kind="call",
                                )
                            )

            # 5. File-level references & CST calls (covers non-Python & module-level calls)
            seen_call_in_file = {
                callee
                for d in index.by_path.get(relpath, [])
                for callee in d.calls
            }
            for ref in list(skel.get("references") or []) + list(skel.get("calls") or []):
                rname = str(ref)
                if not rname or rname in seen_call_in_file:
                    continue
                target_name = alias_map.get(rname, rname)
                index._callers_by_name[target_name].append(
                    CallerRef(
                        path=relpath,
                        caller="<module>",
                        lineno=1,
                        kind="call" if rname in alias_map else "reference",
                    )
                )

        return index

    def _add_def(self, sym: SymbolDef) -> None:
        self.definitions.append(sym)
        self.by_name[sym.name].append(sym)
        self.by_lower[sym.name.lower()].append(sym)
        if sym.qualname != sym.name:
            self.by_lower[sym.qualname.lower()].append(sym)
        self.by_path[sym.path].append(sym)

    def find_symbol(
        self,
        query: str,
        *,
        exact: bool = False,
        kind: str | None = None,
        limit: int = 25,
    ) -> list[SymbolDef]:
        """Search definitions by exact, case-insensitive, prefix, or substring match."""
        q = query.strip()
        if not q:
            return []
        q_low = q.lower()
        scored: list[tuple[float, SymbolDef]] = []
        seen_keys: set[tuple[str, str, int]] = set()

        def _consider(sym: SymbolDef, rank: float) -> None:
            if kind and sym.kind != kind:
                return
            key = (sym.path, sym.qualname, sym.lineno)
            if key in seen_keys:
                return
            seen_keys.add(key)
            scored.append((rank, sym))

        for sym in self.by_name.get(q, ()):
            _consider(sym, 4.0)
        for sym in self.by_lower.get(q_low, ()):
            _consider(sym, 3.5 if sym.qualname == q else 3.0)

        if not exact:
            for sym in self.definitions:
                nl = sym.name.lower()
                ql = sym.qualname.lower()
                if nl.startswith(q_low) or ql.startswith(q_low):
                    _consider(sym, 2.0)
                elif q_low in nl or q_low in ql:
                    _consider(sym, 1.0)

        scored.sort(key=lambda item: (-item[0], item[1].path, item[1].lineno))
        return [sym for _, sym in scored[:limit]]

    def find_callers(
        self,
        symbol: str,
        *,
        limit: int = 40,
        defined_in: str | None = None,
        import_graph: dict[str, set[str]] | None = None,
        exclude_ambiguous: bool = False,
    ) -> list[CallerRef]:
        """Return scope-disambiguated callers, subclasses, imports, and references to ``symbol``.

        Supports qualified queries (``ClassName.method``) or an explicit ``defined_in``
        module path together with ``import_graph`` to rank real import-connected callers
        as ``confidence="high"`` and separate ambiguous same-name collisions (``"low"``).
        """
        raw_q = symbol.strip()
        if not raw_q:
            return []
        qualifier = raw_q.rsplit(".", 1)[0] if "." in raw_q else ""
        target = raw_q.split(".")[-1]
        if not target:
            return []

        raw = self._callers_by_name.get(target, [])
        if not raw:
            low = target.lower()
            raw = [
                ref
                for name, refs in self._callers_by_name.items()
                if name.lower() == low
                for ref in refs
            ]

        # Determine target defining file(s) for scope & import disambiguation
        def_files: set[str] = set()
        if defined_in:
            def_files.add(defined_in.strip().replace("\\", "/"))
        else:
            matched_defs = self.by_lower.get(raw_q.lower(), []) or self.by_name.get(target, [])
            if qualifier:
                q_low = qualifier.lower()
                q_defs = [d for d in matched_defs if d.qualname.lower().startswith(q_low + ".")]
                if q_defs:
                    matched_defs = q_defs
            def_files = {d.path for d in matched_defs}

        all_def_files = {d.path for d in self.by_name.get(target, [])}
        is_ambiguous = len(all_def_files) > 1 or (defined_in is not None and len(all_def_files) > 1)
        def_dirs = {p.rsplit("/", 1)[0] if "/" in p else "" for p in def_files}

        def _score_confidence(ref: CallerRef) -> str:
            if ref.path in def_files:
                return "high"
            if import_graph is not None and def_files:
                imp_targets = import_graph.get(ref.path, set())
                if imp_targets & def_files:
                    return "high"
                # 2-hop barrel re-export check (e.g. app.ts -> lib/index.ts -> lib/auth.ts)
                for mid in imp_targets:
                    if import_graph.get(mid, set()) & def_files:
                        return "high"
                if is_ambiguous:
                    # Same-name method in an unrelated module that doesn't import defining file
                    return "low"
                ref_dir = ref.path.rsplit("/", 1)[0] if "/" in ref.path else ""
                return "medium" if ref_dir in def_dirs or len(all_def_files) <= 1 else "low"
            if qualifier and ref.caller.lower().startswith(qualifier.lower() + "."):
                return "high"
            return "medium" if is_ambiguous else "high"

        conf_order = {"high": 0, "medium": 1, "low": 2}
        kind_order = {"call": 0, "subclass": 1, "import": 2, "reference": 3}
        seen: set[tuple[str, str, int, str]] = set()
        ranked: list[CallerRef] = []
        for ref in raw:
            if ref.kind == "reference" and any(
                d.path == ref.path and d.name == target for d in self.by_path.get(ref.path, ())
            ):
                continue
            key = (ref.path, ref.caller, ref.lineno, ref.kind)
            if key in seen:
                continue
            seen.add(key)
            conf = _score_confidence(ref)
            if exclude_ambiguous and conf == "low":
                continue
            ranked.append(
                CallerRef(
                    path=ref.path,
                    caller=ref.caller,
                    lineno=ref.lineno,
                    kind=ref.kind,
                    confidence=conf,
                )
            )

        ranked.sort(
            key=lambda r: (
                conf_order.get(r.confidence, 9),
                kind_order.get(r.kind, 9),
                r.path,
                r.lineno,
            )
        )
        return ranked[:limit]

    @staticmethod
    def file_dependencies(
        relpath: str, import_graph: dict[str, set[str]]
    ) -> dict[str, list[str]]:
        """Return outgoing imports and incoming reverse-importers for ``relpath``."""
        norm = relpath.replace("\\", "/")
        outgoing = sorted(import_graph.get(norm, set()))
        incoming = sorted(src for src, dsts in import_graph.items() if norm in dsts)
        return {"imports": outgoing, "imported_by": incoming}

    def reference_graph(self, max_ambiguity: int = 3) -> dict[str, set[str]]:
        """Build file -> file edges from cross-file calls and subclassing.

        Only connects symbols defined in at most ``max_ambiguity`` files so
        ubiquitous method names (``get``, ``run``, ``__init__``) do not create
        dense noise edges.
        """
        # Map unambiguous symbol name -> defining file paths
        def_files: dict[str, set[str]] = defaultdict(set)
        for sym in self.definitions:
            if len(sym.name) < 3 or sym.name.startswith("__"):
                continue
            if sym.kind in ("variable", "key", "field"):
                continue
            def_files[sym.name].add(sym.path)

        graph: dict[str, set[str]] = {p: set() for p in self.by_path}
        for sym_name, targets in def_files.items():
            if len(targets) > max_ambiguity:
                continue
            for ref in self._callers_by_name.get(sym_name, ()):
                if ref.kind not in ("call", "subclass", "reference"):
                    continue
                for dst in targets:
                    if dst != ref.path:
                        graph.setdefault(ref.path, set()).add(dst)
        return graph

    def impact_analysis(
        self,
        target: str,
        import_graph: dict[str, set[str]],
        *,
        max_depth: int = 3,
    ) -> dict[str, Any]:
        """Compute multi-hop blast radius for a file path or symbol name.

        Traverses reverse imports and cross-file call/inheritance edges up to
        ``max_depth`` hops, surfacing direct callers, transitive dependents,
        affected test files, and a coarse risk rating.
        """
        norm = target.strip().replace("\\", "/")
        if not norm:
            raise ValueError("target file path or symbol name is required")

        all_files = set(import_graph) | set(self.by_path)
        seed_files: list[str] = []
        target_kind = "file"
        direct_callers: list[CallerRef] = []

        if norm in all_files:
            seed_files = [norm]
        else:
            # Suffix file path match (e.g. "patch.py" -> "codelore/patch.py")
            suffix_hits = sorted(p for p in all_files if p.endswith("/" + norm))
            if len(suffix_hits) == 1:
                seed_files = suffix_hits
            else:
                target_kind = "symbol"
                defs = self.find_symbol(norm, exact=True, limit=10)
                if not defs:
                    defs = self.find_symbol(norm, exact=False, limit=5)
                seed_files = sorted({d.path for d in defs})
                direct_callers = self.find_callers(norm, limit=50)

        # Build combined reverse adjacency: target_file -> set[dependent_files]
        rev: dict[str, set[str]] = defaultdict(set)
        for src, dsts in import_graph.items():
            for dst in dsts:
                if src != dst:
                    rev[dst].add(src)
        for src, dsts in self.reference_graph().items():
            for dst in dsts:
                if src != dst:
                    rev[dst].add(src)

        visited: dict[str, int] = dict.fromkeys(seed_files, 0)
        queue: deque[tuple[str, int]] = deque((p, 0) for p in seed_files)

        # Include explicit caller files at hop 1 even if not linked via static import
        for cref in direct_callers:
            if cref.path not in visited:
                visited[cref.path] = 1
                queue.append((cref.path, 1))

        while queue:
            cur, depth = queue.popleft()
            if depth >= max_depth:
                continue
            for dep in sorted(rev.get(cur, ())):
                if dep not in visited:
                    visited[dep] = depth + 1
                    queue.append((dep, depth + 1))

        direct_deps = sorted(p for p, d in visited.items() if d == 1)
        transitive_deps = [
            {"path": p, "hops": d}
            for p, d in sorted(visited.items(), key=lambda kv: (kv[1], kv[0]))
            if d >= 2
        ]
        affected_tests = sorted(
            p for p, d in visited.items() if d >= 1 and _TEST_FILE_RE.search(p)
        )
        non_test_deps = [p for p, d in visited.items() if d >= 1 and not _TEST_FILE_RE.search(p)]
        total_non_test = max(1, sum(1 for p in all_files if not _TEST_FILE_RE.search(p)))
        ratio = len(non_test_deps) / total_non_test
        if len(non_test_deps) >= 8 or ratio >= 0.25:
            risk = "high"
        elif len(non_test_deps) >= 3 or ratio >= 0.10:
            risk = "medium"
        else:
            risk = "low"

        return {
            "target": norm,
            "target_kind": target_kind,
            "seed_files": seed_files,
            "risk_level": risk,
            "direct_dependents": direct_deps,
            "transitive_dependents": transitive_deps,
            "affected_tests": affected_tests,
            "direct_callers": [c.to_dict() for c in direct_callers[:25]],
            "total_impacted_files": len(direct_deps) + len(transitive_deps),
        }
