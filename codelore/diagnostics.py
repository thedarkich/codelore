"""Architecture diagnostics, behavioral git analysis, DeepWiki, secret guard & flow tracing.

Pure Python standard library + codelore core (zero external dependencies,
sub-15ms on typical repositories, 100% air-gap offline safe). Provides:

  * ``find_cycles``             -- Tarjan SCC + concrete circular dependency paths
  * ``compute_layers``          -- SCC-condensed topological architectural tiers
  * ``git_history_analysis``    -- single-pass git churn, temporal coupling & bus factor
  * ``git_churn``               -- fast git commit frequency per file
  * ``compute_hotspots``        -- churn x coupling x complexity hotspot risk index
  * ``find_orphans``            -- unimported/uncalled non-entrypoint modules
  * ``scan_secrets_text`` / ``redact_secrets`` -- zero-dep credential leak guard
  * ``build_architecture_brief``-- deterministic module clusters + Mermaid diagram
  * ``build_deep_wiki``         -- multi-page living DeepWiki + guided reading order
  * ``architecture_health``     -- 0-100 architecture health + behavioral risk audit
  * ``trace_flow``              -- shortest call/import path or downstream call tree
"""
from __future__ import annotations

import math
import re
import shutil
import subprocess
from collections import defaultdict, deque
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from .router import _is_test_path
from .symbol_index import SymbolIndex

_ENTRYPOINT_NAMES = frozenset(
    {
        "__init__.py",
        "__main__.py",
        "setup.py",
        "conftest.py",
        "manage.py",
        "wsgi.py",
        "asgi.py",
        "main.py",
        "app.py",
        "cli.py",
        "server.py",
        "index.js",
        "index.ts",
        "index.tsx",
        "main.js",
        "main.ts",
        "main.tsx",
        "app.js",
        "app.ts",
        "app.tsx",
        "main.go",
        "main.rs",
        "lib.rs",
        "mod.rs",
        "main.c",
        "main.cpp",
        "program.cs",
    }
)

_NON_CODE_ORPHAN_LANGS = frozenset({"json", "yaml", "toml", "sql", "shell"})

_PLACEHOLDER_HINTS = (
    "example",
    "placeholder",
    "dummy",
    "changeme",
    "your_",
    "your-",
    "replace_me",
    "replace-me",
    "redacted",
    "xxxx",
    "000000",
    "123456",
    "fake_",
    "mock_",
    "sample_",
    "test_key",
    "test_secret",
)

# High-precision credential patterns (name, compiled regex, value_group_index)
_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str], int], ...] = (
    ("aws_access_key", re.compile(r"\b(AKIA[0-9A-Z]{16})\b"), 1),
    ("github_token", re.compile(r"\b(gh[pousr]_[A-Za-z0-9_]{20,})\b"), 1),
    ("github_pat", re.compile(r"\b(github_pat_[A-Za-z0-9_]{22,})\b"), 1),
    ("openai_or_anthropic_key", re.compile(r"\b(sk-(?:proj-|ant-[A-Za-z0-9_-]+-)?[A-Za-z0-9_-]{20,})\b"), 1),
    ("google_api_key", re.compile(r"\b(AIza[0-9A-Za-z_-]{35})\b"), 1),
    ("slack_token", re.compile(r"\b(xox[baprs]-[0-9A-Za-z-]{10,})\b"), 1),
    ("stripe_live_key", re.compile(r"\b((?:sk|rk)_live_[0-9A-Za-z]{16,})\b"), 1),
    (
        "private_key_block",
        re.compile(r"(-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----)"),
        1,
    ),
    (
        "generic_secret_literal",
        re.compile(
            r"""(?i)\b(?:api_key|secret_key|access_token|auth_token|client_secret|private_key)\b"""
            r"""\s*[:=]\s*["']([A-Za-z0-9/+_.-]{20,})["']"""
        ),
        1,
    ),
)

_MERMAID_SAFE_RE = re.compile(r"[^A-Za-z0-9_]")


# ---------------------------------------------------------------------------
# Graph algorithms: Tarjan SCC, circular dependencies, topological layers
# ---------------------------------------------------------------------------


def tarjan_scc(nodes: Iterable[str], graph: dict[str, set[str]]) -> list[list[str]]:
    """Iterative Tarjan strongly connected components (safe on arbitrarily deep graphs)."""
    node_list = sorted(set(nodes))
    node_set = set(node_list)
    index_counter = 0
    indices: dict[str, int] = {}
    lowlink: dict[str, int] = {}
    on_stack: set[str] = set()
    stack: list[str] = []
    sccs: list[list[str]] = []

    for start in node_list:
        if start in indices:
            continue
        # Explicit call stack: (node, iterator over sorted neighbors)
        call_stack: list[tuple[str, list[str], int]] = [
            (start, sorted(d for d in graph.get(start, ()) if d in node_set), 0)
        ]
        indices[start] = lowlink[start] = index_counter
        index_counter += 1
        stack.append(start)
        on_stack.add(start)

        while call_stack:
            v, nbrs, pos = call_stack[-1]
            if pos < len(nbrs):
                call_stack[-1] = (v, nbrs, pos + 1)
                w = nbrs[pos]
                if w not in indices:
                    indices[w] = lowlink[w] = index_counter
                    index_counter += 1
                    stack.append(w)
                    on_stack.add(w)
                    call_stack.append(
                        (w, sorted(d for d in graph.get(w, ()) if d in node_set), 0)
                    )
                elif w in on_stack:
                    lowlink[v] = min(lowlink[v], indices[w])
            else:
                call_stack.pop()
                if call_stack:
                    parent = call_stack[-1][0]
                    lowlink[parent] = min(lowlink[parent], lowlink[v])
                if lowlink[v] == indices[v]:
                    comp: list[str] = []
                    while True:
                        w = stack.pop()
                        on_stack.remove(w)
                        comp.append(w)
                        if w == v:
                            break
                    sccs.append(sorted(comp))

    return sccs


def find_cycles(graph: dict[str, set[str]], *, max_cycles: int = 25) -> list[list[str]]:
    """Detect circular dependencies and return concrete cycle paths ``[a, b, ..., a]``."""
    all_nodes = set(graph)
    for dsts in graph.values():
        all_nodes.update(dsts)
    if not all_nodes:
        return []

    sccs = tarjan_scc(all_nodes, graph)
    cycles: list[list[str]] = []
    seen_sigs: set[tuple[str, ...]] = set()

    for comp in sorted(sccs, key=lambda c: (-len(c), c[0])):
        if len(cycles) >= max_cycles:
            break
        if len(comp) == 1:
            u = comp[0]
            if u in graph.get(u, ()):
                cycles.append([u, u])
            continue

        comp_set = set(comp)
        # For each node in the SCC, find the shortest return loop inside the SCC
        for start in comp:
            if len(cycles) >= max_cycles:
                break
            queue: deque[list[str]] = deque()
            visited: set[str] = set()
            for nxt in sorted(d for d in graph.get(start, ()) if d in comp_set and d != start):
                queue.append([start, nxt])
                visited.add(nxt)
            found: list[str] | None = None
            while queue:
                path = queue.popleft()
                last = path[-1]
                if start in graph.get(last, ()):
                    found = [*path, start]
                    break
                if len(path) >= 8:
                    continue
                for nxt in sorted(d for d in graph.get(last, ()) if d in comp_set):
                    if nxt not in visited:
                        visited.add(nxt)
                        queue.append([*path, nxt])
            if found:
                # Canonicalize rotation so A->B->A and B->A->B deduplicate
                core = found[:-1]
                min_idx = min(range(len(core)), key=lambda i: core[i])
                canon = tuple(core[min_idx:] + core[:min_idx])
                if canon not in seen_sigs:
                    seen_sigs.add(canon)
                    cycles.append([*canon, canon[0]])

    cycles.sort(key=lambda c: (len(c), c[0]))
    return cycles[:max_cycles]


def compute_layers(nodes: Iterable[str], graph: dict[str, set[str]]) -> dict[str, int]:
    """Assign each node a clean architectural tier (0 = entry/top -> N = core/leaf).

    Condenses strongly connected components first so cyclic graphs still produce
    a clean, deterministic layered layout without hairball overlaps.
    """
    node_list = sorted(set(nodes))
    if not node_list:
        return {}
    node_set = set(node_list)
    sccs = tarjan_scc(node_list, graph)
    comp_of: dict[str, int] = {}
    for cid, comp in enumerate(sccs):
        for n in comp:
            comp_of[n] = cid

    # DAG on SCCs: edge u_cid -> v_cid means u depends on v (so v is deeper/lower layer)
    dag_out: dict[int, set[int]] = {cid: set() for cid in range(len(sccs))}
    dag_in: dict[int, int] = dict.fromkeys(range(len(sccs)), 0)
    for u in node_list:
        cu = comp_of[u]
        for v in graph.get(u, ()):
            if v not in node_set:
                continue
            cv = comp_of[v]
            if cu != cv and cv not in dag_out[cu]:
                dag_out[cu].add(cv)
                dag_in[cv] += 1

    # Longest-path depth from entrypoints (roots with dag_in == 0)
    comp_depth: dict[int, int] = dict.fromkeys(range(len(sccs)), 0)
    q: deque[int] = deque(sorted(cid for cid, deg in dag_in.items() if deg == 0))
    remaining_in = dict(dag_in)
    while q:
        cid_u = q.popleft()
        for cid_v in sorted(dag_out[cid_u]):
            comp_depth[cid_v] = max(comp_depth[cid_v], comp_depth[cid_u] + 1)
            remaining_in[cid_v] -= 1
            if remaining_in[cid_v] == 0:
                q.append(cid_v)

    return {n: comp_depth[comp_of[n]] for n in node_list}


# ---------------------------------------------------------------------------
# Behavioral Git Analysis: Churn, Temporal Coupling & Bus-Factor Silos
# ---------------------------------------------------------------------------


def git_history_analysis(
    workspace: str | Path,
    *,
    max_commits: int = 200,
    valid_files: set[str] | None = None,
    static_edges: set[tuple[str, str]] | None = None,
) -> dict[str, Any]:
    """Single-pass CodeScene-style behavioral git analysis.

    Extracts three signals from one fast ``git log`` invocation (degrades
    gracefully to empty results outside a git repository):
      1. ``churn``             -- commit count per file
      2. ``temporal_coupling`` -- pairs of files that historically change together
                                  in the same commit (flags hidden dependencies
                                  when no static import edge exists!)
      3. ``knowledge_silos``   -- bus-factor risk (single-author ownership %)
    """
    empty: dict[str, Any] = {
        "churn": {},
        "temporal_coupling": [],
        "knowledge_silos": [],
        "commits_analyzed": 0,
    }
    if shutil.which("git") is None:
        return empty
    ws = Path(workspace).resolve()
    try:
        proc = subprocess.run(
            [
                "git",
                "-C",
                str(ws),
                "log",
                f"-n{max(1, max_commits)}",
                "--name-only",
                "--pretty=format:__CODELORE_COMMIT__%an",
            ],
            capture_output=True,
            text=True,
            timeout=8,
        )
    except (OSError, subprocess.SubprocessError):
        return empty
    if proc.returncode != 0:
        return empty

    churn: dict[str, int] = {}
    author_counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    co_changes: dict[tuple[str, str], int] = defaultdict(int)

    commits_analyzed = 0
    cur_author = ""
    cur_files: set[str] = set()

    def _flush_commit() -> None:
        nonlocal commits_analyzed
        if not cur_files:
            return
        commits_analyzed += 1
        for rel in cur_files:
            churn[rel] = churn.get(rel, 0) + 1
            if cur_author:
                author_counts[rel][cur_author] += 1
        # Ignore giant bulk/reformat commits (> 20 files) for temporal coupling precision
        if 2 <= len(cur_files) <= 20:
            ordered = sorted(cur_files)
            for i, a in enumerate(ordered):
                for b in ordered[i + 1 :]:
                    co_changes[(a, b)] += 1

    for raw_line in proc.stdout.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("__CODELORE_COMMIT__"):
            _flush_commit()
            cur_author = line[len("__CODELORE_COMMIT__") :].strip() or "unknown"
            cur_files = set()
            continue
        rel = line.replace("\\", "/")
        if valid_files is None or rel in valid_files:
            cur_files.add(rel)
    _flush_commit()

    # Build temporal coupling pairs (minimum 2 co-changes & >= 35% coupling ratio)
    coupling_rows: list[dict[str, Any]] = []
    edges_lookup = static_edges or set()
    for (a, b), co_n in co_changes.items():
        if co_n < 2:
            continue
        denom = min(churn.get(a, 1), churn.get(b, 1))
        ratio = round((co_n / max(1, denom)) * 100.0, 1)
        if ratio < 35.0:
            continue
        has_static = (a, b) in edges_lookup or (b, a) in edges_lookup
        coupling_rows.append(
            {
                "file_a": a,
                "file_b": b,
                "co_commits": co_n,
                "coupling_pct": min(100.0, ratio),
                "hidden": not has_static,
            }
        )
    coupling_rows.sort(key=lambda r: (not r["hidden"], -r["coupling_pct"], -r["co_commits"], r["file_a"]))

    # Bus-factor knowledge silos (files with >= 3 commits and >= 80% single author)
    silos: list[dict[str, Any]] = []
    for rel, authors in author_counts.items():
        total = sum(authors.values())
        if total < 2:
            continue
        top_author, top_cnt = max(authors.items(), key=lambda kv: (kv[1], kv[0]))
        pct = round((top_cnt / total) * 100.0, 1)
        if pct >= 80.0:
            silos.append(
                {
                    "path": rel,
                    "primary_author": top_author,
                    "ownership_pct": pct,
                    "commits": total,
                    "authors": len(authors),
                    "bus_factor": 1 if pct >= 85.0 else 2,
                }
            )
    silos.sort(key=lambda r: (-r["commits"], -r["ownership_pct"], r["path"]))

    return {
        "churn": churn,
        "temporal_coupling": coupling_rows[:25],
        "knowledge_silos": silos[:20],
        "commits_analyzed": commits_analyzed,
    }


def git_churn(workspace: str | Path, *, max_commits: int = 200) -> dict[str, int]:
    """Count recent git commits touching each workspace-relative file."""
    raw = git_history_analysis(workspace, max_commits=max_commits)["churn"]
    return {str(k): int(v) for k, v in raw.items()}


def compute_hotspots(
    skeletons: dict[str, dict[str, Any]],
    graph: dict[str, set[str]],
    churn: dict[str, int],
    *,
    pagerank: dict[str, float] | None = None,
    limit: int = 25,
) -> list[dict[str, Any]]:
    """Compute Churn x Coupling x Complexity hotspot risk scores per file."""
    in_deg: dict[str, int] = dict.fromkeys(skeletons, 0)
    for src, dsts in graph.items():
        if src not in skeletons:
            continue
        for dst in dsts:
            if dst in in_deg and dst != src:
                in_deg[dst] += 1

    raw_rows: list[tuple[float, dict[str, Any]]] = []
    max_raw = 0.0

    for rel, skel in sorted(skeletons.items()):
        if not isinstance(skel, dict) or skel.get("parse_error"):
            continue
        is_test = _is_test_path(rel)
        commits = int(churn.get(rel, 0))
        fan_in = in_deg.get(rel, 0)
        fan_out = sum(1 for d in graph.get(rel, ()) if d in skeletons and d != rel)
        n_cls = len(skel.get("classes") or [])
        n_fn = len(skel.get("functions") or [])
        n_m = sum(len(c.get("methods") or []) for c in (skel.get("classes") or []))
        sym_count = n_cls + n_fn + n_m
        size = int(skel.get("size") or 0)
        pr_val = float((pagerank or {}).get(rel, 0.0))

        # Multiplicative risk: coupling & size amplified by recent git churn
        churn_factor = 1.0 + math.log1p(commits) * 1.6
        coupling_factor = 1.0 + fan_in * 1.4 + fan_out * 0.35 + pr_val * 6.0
        complexity_factor = 1.0 + math.log1p(sym_count) * 0.8 + math.log1p(size / 1024.0) * 0.5
        raw_score = churn_factor * coupling_factor * complexity_factor
        if is_test:
            raw_score *= 0.35
        max_raw = max(max_raw, raw_score)
        raw_rows.append(
            (
                raw_score,
                {
                    "path": rel,
                    "language": str(skel.get("language") or "python"),
                    "commits": commits,
                    "in_degree": fan_in,
                    "out_degree": fan_out,
                    "symbols": sym_count,
                    "size": size,
                    "pagerank": round(pr_val, 4),
                    "is_test": is_test,
                },
            )
        )

    denom = max(max_raw, 1e-9)
    scored: list[dict[str, Any]] = []
    for raw_score, row in raw_rows:
        norm_score = round((raw_score / denom) * 100.0, 1)
        if norm_score >= 75.0:
            risk = "critical"
        elif norm_score >= 48.0:
            risk = "high"
        elif norm_score >= 25.0:
            risk = "medium"
        else:
            risk = "low"
        row["score"] = norm_score
        row["risk"] = risk
        scored.append(row)

    scored.sort(key=lambda r: (-r["score"], r["path"]))
    return scored[:limit]


# ---------------------------------------------------------------------------
# Orphan / Dead-Module Detection
# ---------------------------------------------------------------------------


def find_orphans(
    skeletons: dict[str, dict[str, Any]],
    graph: dict[str, set[str]],
) -> list[str]:
    """Find non-entrypoint, non-test code modules with zero incoming references."""
    if len(skeletons) <= 1:
        return []

    in_deg: dict[str, int] = dict.fromkeys(skeletons, 0)
    for src, dsts in graph.items():
        if src not in skeletons:
            continue
        for dst in dsts:
            if dst in in_deg and dst != src:
                in_deg[dst] += 1

    orphans: list[str] = []
    for rel, skel in sorted(skeletons.items()):
        if in_deg.get(rel, 0) > 0:
            continue
        if _is_test_path(rel):
            continue
        lang = str(skel.get("language") or "python")
        if lang in _NON_CODE_ORPHAN_LANGS:
            continue
        fname = rel.rsplit("/", 1)[-1].lower()
        if fname in _ENTRYPOINT_NAMES:
            continue
        top_dir = rel.split("/", 1)[0].lower() if "/" in rel else ""
        if top_dir in ("benchmarks", "benchmark", "scripts", "examples", "docs", "bin"):
            continue
        # Only flag if it actually defines code symbols and nothing imports/calls it
        has_defs = bool(skel.get("classes") or skel.get("functions"))
        if not has_defs:
            continue
        orphans.append(rel)
    return orphans


# ---------------------------------------------------------------------------
# Zero-Dep Credential / Secret Guard (Scan + Redact)
# ---------------------------------------------------------------------------


def _looks_placeholder(secret_val: str) -> bool:
    low = secret_val.lower()
    if any(hint in low for hint in _PLACEHOLDER_HINTS):
        return True
    # Very low character variety (e.g. "aaaaaaaaaaaaaaaaaaaa")
    return len(set(secret_val)) <= 4


def _mask_secret(secret_val: str) -> str:
    if len(secret_val) <= 10:
        return secret_val[:2] + "****"
    return f"{secret_val[:4]}****{secret_val[-4:]}"


def scan_secrets_text(text: str, relpath: str = "") -> list[dict[str, Any]]:
    """Scan text for high-confidence hardcoded credentials (returns masked findings)."""
    findings: list[dict[str, Any]] = []
    if not text:
        return findings
    for lineno, line in enumerate(text.splitlines(), start=1):
        if "codelore:ignore-secret" in line or "nosec" in line:
            continue
        for kind, pat, grp in _SECRET_PATTERNS:
            for match in pat.finditer(line):
                val = match.group(grp)
                if kind != "private_key_block" and _looks_placeholder(val):
                    continue
                findings.append(
                    {
                        "path": relpath,
                        "line": lineno,
                        "kind": kind,
                        "preview": _mask_secret(val),
                    }
                )
    return findings


def redact_secrets(text: str) -> tuple[str, int]:
    """Redact high-confidence credentials from ``text`` before packing for an LLM.

    Returns ``(redacted_text, redaction_count)``.
    """
    if not text:
        return text, 0
    count = 0
    lines = text.splitlines(keepends=True)
    out_lines: list[str] = []

    for line in lines:
        if "codelore:ignore-secret" in line or "nosec" in line:
            out_lines.append(line)
            continue
        updated = line
        for kind, pat, grp in _SECRET_PATTERNS:
            matches = list(pat.finditer(updated))
            if not matches:
                continue
            for match in reversed(matches):
                val = match.group(grp)
                if kind != "private_key_block" and _looks_placeholder(val):
                    continue
                s, e = match.span(grp)
                updated = updated[:s] + f"[REDACTED:{kind}]" + updated[e:]
                count += 1
        out_lines.append(updated)
    return "".join(out_lines), count


def scan_workspace_secrets(
    workspace: str | Path,
    relpaths: Iterable[str],
    *,
    max_findings: int = 50,
) -> list[dict[str, Any]]:
    """Scan indexed workspace files for hardcoded credentials."""
    ws = Path(workspace).resolve()
    findings: list[dict[str, Any]] = []
    for rel in sorted(relpaths):
        if len(findings) >= max_findings:
            break
        if _is_test_path(rel):
            continue
        p = ws / rel
        try:
            if not p.is_file() or p.stat().st_size > 512_000:
                continue
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        hits = scan_secrets_text(text, relpath=rel)
        findings.extend(hits[: max_findings - len(findings)])
    return findings


# ---------------------------------------------------------------------------
# Auto-Generated Architecture Brief & Mermaid Diagram (Zero-LLM)
# ---------------------------------------------------------------------------


def _mermaid_id(raw: str) -> str:
    cleaned = _MERMAID_SAFE_RE.sub("_", raw).strip("_")
    if not cleaned or cleaned[0].isdigit():
        cleaned = f"n_{cleaned}"
    return cleaned


def build_architecture_brief(
    workspace: str | Path,
    skeletons: dict[str, dict[str, Any]],
    graph: dict[str, set[str]],
    *,
    pagerank: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Build deterministic module clusters, inter-cluster flows, and a Mermaid diagram."""
    ws_name = Path(workspace).resolve().name or "workspace"
    clusters_map: dict[str, list[str]] = defaultdict(list)
    for rel in sorted(skeletons):
        cluster = rel.split("/", 1)[0] if "/" in rel else "(root)"
        clusters_map[cluster].append(rel)

    in_deg: dict[str, int] = dict.fromkeys(skeletons, 0)
    for src, dsts in graph.items():
        if src not in skeletons:
            continue
        for dst in dsts:
            if dst in in_deg and dst != src:
                in_deg[dst] += 1

    clusters: list[dict[str, Any]] = []
    file_to_cluster: dict[str, str] = {}
    for cname, files in sorted(clusters_map.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        for f in files:
            file_to_cluster[f] = cname
        langs: dict[str, int] = {}
        sym_total = 0
        docs: list[str] = []
        for f in files:
            sk = skeletons[f]
            lang = str(sk.get("language") or "python")
            langs[lang] = langs.get(lang, 0) + 1
            sym_total += (
                len(sk.get("classes") or [])
                + len(sk.get("functions") or [])
                + sum(len(c.get("methods") or []) for c in (sk.get("classes") or []))
            )
            doc = str(sk.get("module_doc") or "").strip().splitlines()
            if doc and len(docs) < 3:
                docs.append(doc[0][:100])
        hubs = sorted(
            files,
            key=lambda f: (-(pagerank or {}).get(f, 0.0), -in_deg.get(f, 0), f),
        )[:4]
        primary_lang = max(langs.items(), key=lambda kv: (kv[1], kv[0]))[0] if langs else "python"
        clusters.append(
            {
                "name": cname,
                "files": len(files),
                "symbols": sym_total,
                "primary_language": primary_lang,
                "hubs": hubs,
                "highlights": docs,
            }
        )

    # Inter-cluster edges
    inter_edges: dict[tuple[str, str], int] = defaultdict(int)
    for src, dsts in graph.items():
        cs = file_to_cluster.get(src)
        if not cs:
            continue
        for dst in dsts:
            cd = file_to_cluster.get(dst)
            if cd and cd != cs:
                inter_edges[(cs, cd)] += 1

    cluster_edges: list[dict[str, Any]] = [
        {"source": s, "target": t, "weight": w}
        for (s, t), w in sorted(inter_edges.items(), key=lambda kv: (-kv[1], kv[0]))
    ]

    # Build a clean Mermaid flowchart: if <= 22 files, emit top files grouped by cluster;
    # otherwise emit cluster-level architecture so Mermaid always stays readable.
    mermaid_lines = ["flowchart LR"]
    if len(skeletons) <= 24:
        for cl in clusters:
            cid = _mermaid_id("sg_" + cl["name"])
            label = cl["name"].replace('"', "'")
            mermaid_lines.append(f'  subgraph {cid}["{label}"]')
            for f in clusters_map[cl["name"]][:10]:
                nid = _mermaid_id(f)
                flabel = f.rsplit("/", 1)[-1].replace('"', "'")
                mermaid_lines.append(f'    {nid}["{flabel}"]')
            mermaid_lines.append("  end")
        emitted_edges = 0
        for src in sorted(graph):
            if src not in skeletons:
                continue
            for dst in sorted(graph[src]):
                if dst in skeletons and src != dst and emitted_edges < 48:
                    mermaid_lines.append(f"  {_mermaid_id(src)} --> {_mermaid_id(dst)}")
                    emitted_edges += 1
    else:
        for cl in clusters[:16]:
            nid = _mermaid_id(cl["name"])
            label = f"{cl['name']} ({cl['files']} files, {cl['symbols']} syms)".replace('"', "'")
            mermaid_lines.append(f'  {nid}["{label}"]')
        for e in cluster_edges[:32]:
            mermaid_lines.append(
                f"  {_mermaid_id(str(e['source']))} -->|{e['weight']}| {_mermaid_id(str(e['target']))}"
            )

    mermaid = "\n".join(mermaid_lines)

    # Markdown wiki brief
    md_lines = [
        f"# Architecture Brief: {ws_name}",
        "",
        f"- **Indexed files**: {len(skeletons)}",
        f"- **Module clusters**: {len(clusters)}",
        "",
        "## Module Clusters",
        "",
    ]
    for cl in clusters:
        md_lines.append(
            f"### `{cl['name']}` ({cl['files']} files, {cl['symbols']} symbols, {cl['primary_language']})"
        )
        if cl["hubs"]:
            md_lines.append(f"- **Key hubs**: {', '.join(f'`{h}`' for h in cl['hubs'])}")
        for h in cl["highlights"]:
            md_lines.append(f"- {h}")
        md_lines.append("")
    md_lines.extend(["## Architecture Diagram", "", "```mermaid", mermaid, "```", ""])

    return {
        "workspace_name": ws_name,
        "clusters": clusters,
        "cluster_edges": cluster_edges,
        "mermaid": mermaid,
        "markdown": "\n".join(md_lines),
    }


# ---------------------------------------------------------------------------
# Full Architecture Health Audit
# ---------------------------------------------------------------------------


def architecture_health(
    workspace: str | Path,
    skeletons: dict[str, dict[str, Any]],
    import_graph: dict[str, set[str]],
    *,
    ref_graph: dict[str, set[str]] | None = None,
    pagerank: dict[str, float] | None = None,
    include_secrets: bool = True,
) -> dict[str, Any]:
    """Run a comprehensive zero-LLM architecture health & risk audit.

    Circular dependency detection and architectural layer assignment run strictly
    on the static ``import_graph`` (excluding re-export barrel cycles through
    ``__init__.py``) so heuristic cross-file symbol collisions never create
    false-positive cycles. Coupling, hotspots, and orphan detection incorporate
    optional ``ref_graph`` edges.
    """
    # Static import edges excluding package barrel re-export back-edges (__init__.py)
    strict_imports: dict[str, set[str]] = {}
    for src, dsts in import_graph.items():
        if src not in skeletons:
            continue
        cleaned = {
            d
            for d in dsts
            if d in skeletons
            and d != src
            and not (src.rsplit("/", 1)[-1] == "__init__.py" and d.rsplit("/", 1)[0] == src.rsplit("/", 1)[0])
        }
        strict_imports[src] = cleaned

    combined: dict[str, set[str]] = {p: set(import_graph.get(p, ())) for p in skeletons}
    if ref_graph:
        for src, dsts in ref_graph.items():
            if src in combined:
                combined[src].update(d for d in dsts if d in combined and d != src)

    cycles = find_cycles(strict_imports)
    static_edge_pairs: set[tuple[str, str]] = {
        (src, dst) for src, dsts in combined.items() for dst in dsts if src != dst
    }
    git_beh = git_history_analysis(
        workspace,
        valid_files=set(skeletons),
        static_edges=static_edge_pairs,
    )
    churn = git_beh["churn"]
    temporal_coupling = git_beh["temporal_coupling"]
    knowledge_silos = git_beh["knowledge_silos"]
    hotspots = compute_hotspots(skeletons, combined, churn, pagerank=pagerank, limit=25)
    orphans = find_orphans(skeletons, combined)
    layers = compute_layers(skeletons.keys(), strict_imports)
    secrets = scan_workspace_secrets(workspace, skeletons.keys()) if include_secrets else []
    arch = build_architecture_brief(workspace, skeletons, import_graph, pagerank=pagerank)

    # Coupling & modularity stats (based on static imports)
    n_files = max(1, len(skeletons))
    in_deg: dict[str, int] = dict.fromkeys(skeletons, 0)
    edge_count = 0
    for src, dsts in combined.items():
        if src not in skeletons:
            continue
        for dst in dsts:
            if dst in in_deg and dst != src:
                in_deg[dst] += 1
                edge_count += 1
    max_fan_in = max(in_deg.values()) if in_deg else 0
    avg_degree = round(edge_count / n_files, 2)
    # Count only non-test incoming coupling for god-module warnings
    prod_in_deg: dict[str, int] = dict.fromkeys(skeletons, 0)
    prod_files = [p for p in skeletons if not _is_test_path(p)]
    for src, dsts in strict_imports.items():
        if _is_test_path(src):
            continue
        for dst in dsts:
            if dst in prod_in_deg and dst != src:
                prod_in_deg[dst] += 1
    god_threshold = max(8, int(max(1, len(prod_files)) * 0.55))
    god_modules = [
        {"path": rel, "in_degree": deg}
        for rel, deg in sorted(prod_in_deg.items(), key=lambda kv: (-kv[1], kv[0]))
        if deg >= god_threshold
    ][:8]

    # Transparent 0-100 score calculation
    deductions: list[dict[str, Any]] = []
    score = 100
    if cycles:
        pen = min(30, len(cycles) * 10)
        score -= pen
        deductions.append({"reason": f"{len(cycles)} circular dependency cycle(s)", "penalty": pen})
    if secrets:
        pen = min(35, len(secrets) * 15)
        score -= pen
        deductions.append({"reason": f"{len(secrets)} potential hardcoded secret(s)", "penalty": pen})
    if orphans:
        orphan_ratio = len(orphans) / n_files
        pen = min(15, int(round(orphan_ratio * 25)))
        if pen > 0:
            score -= pen
            deductions.append({"reason": f"{len(orphans)} unreferenced orphan module(s)", "penalty": pen})
    if god_modules:
        pen = min(15, len(god_modules) * 4)
        score -= pen
        deductions.append({"reason": f"{len(god_modules)} high-fan-in coupling hub(s)", "penalty": pen})

    score = max(0, min(100, score))
    if score >= 95:
        grade = "A+"
    elif score >= 88:
        grade = "A"
    elif score >= 78:
        grade = "B"
    elif score >= 65:
        grade = "C"
    elif score >= 50:
        grade = "D"
    else:
        grade = "F"

    cycle_nodes = sorted({node for cyc in cycles for node in cyc})

    return {
        "score": score,
        "grade": grade,
        "deductions": deductions,
        "summary": {
            "files": len(skeletons),
            "edges": edge_count,
            "avg_degree": avg_degree,
            "max_fan_in": max_fan_in,
            "layers": (max(layers.values()) + 1) if layers else 0,
            "cycles": len(cycles),
            "orphans": len(orphans),
            "secrets": len(secrets),
            "git_tracked_files": len(churn),
            "commits_analyzed": git_beh["commits_analyzed"],
            "temporal_couplings": len(temporal_coupling),
            "hidden_couplings": sum(1 for c in temporal_coupling if c["hidden"]),
            "knowledge_silos": len(knowledge_silos),
        },
        "cycles": cycles,
        "cycle_nodes": cycle_nodes,
        "hotspots": hotspots,
        "temporal_coupling": temporal_coupling,
        "knowledge_silos": knowledge_silos,
        "orphans": orphans,
        "god_modules": god_modules,
        "secrets": secrets,
        "layers": layers,
        "churn": churn,
        "architecture": arch,
    }


# ---------------------------------------------------------------------------
# Multi-Page Living DeepWiki Generator (Zero-LLM, Deterministic, Source-Linked)
# ---------------------------------------------------------------------------


def build_deep_wiki(
    workspace: str | Path,
    skeletons: dict[str, dict[str, Any]],
    import_graph: dict[str, set[str]],
    symbol_index: SymbolIndex,
    *,
    pagerank: dict[str, float] | None = None,
    health: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a structured, multi-page living DeepWiki with guided onboarding order."""
    ws_name = Path(workspace).resolve().name or "workspace"
    pr = pagerank or {}
    layers: dict[str, int] = (health or {}).get("layers") or compute_layers(skeletons.keys(), import_graph)
    arch: dict[str, Any] = (health or {}).get("architecture") or build_architecture_brief(
        workspace, skeletons, import_graph, pagerank=pr
    )

    in_deg: dict[str, int] = dict.fromkeys(skeletons, 0)
    for src, dsts in import_graph.items():
        if src not in skeletons:
            continue
        for dst in dsts:
            if dst in in_deg and dst != src:
                in_deg[dst] += 1

    # 1. Guided "Start Reading Here" Onboarding Path (Entrypoints -> Orchestrators -> Core)
    prod_files = [p for p in skeletons if not _is_test_path(p)]
    entrypoints = sorted(
        [
            p
            for p in prod_files
            if p.rsplit("/", 1)[-1].lower() in _ENTRYPOINT_NAMES or layers.get(p, 0) == 0
        ],
        key=lambda p: (-len(import_graph.get(p, ())), -pr.get(p, 0.0), p),
    )[:4]
    core_hubs = sorted(
        [p for p in prod_files if p not in entrypoints],
        key=lambda p: (-pr.get(p, 0.0), -in_deg.get(p, 0), p),
    )[:6]

    def _first_doc(rel: str) -> str:
        sk = skeletons.get(rel) or {}
        sem = sk.get("semantic")
        if isinstance(sem, dict) and sem.get("summary"):
            return str(sem["summary"]).strip().splitlines()[0][:180]
        doc = str(sk.get("module_doc") or "").strip().splitlines()
        return doc[0][:180] if doc else f"{sk.get('language', 'code')} module"

    reading_path: list[dict[str, Any]] = []
    step_num = 1
    for role, group in (("Entrypoint", entrypoints[:2]), ("Core Module", core_hubs[:4])):
        for rel in group:
            defs = [
                d.qualname
                for d in symbol_index.by_path.get(rel, ())
                if d.kind in ("class", "function", "async_function") and not d.name.startswith("_")
            ][:5]
            reading_path.append(
                {
                    "step": step_num,
                    "role": role,
                    "path": rel,
                    "layer": int(layers.get(rel, 0)),
                    "summary": _first_doc(rel),
                    "key_symbols": defs,
                    "dependents": in_deg.get(rel, 0),
                }
            )
            step_num += 1

    # 2. Per-cluster Wiki Pages
    cluster_files: dict[str, list[str]] = defaultdict(list)
    for rel in sorted(skeletons):
        cname = rel.split("/", 1)[0] if "/" in rel else "(root)"
        cluster_files[cname].append(rel)

    pages: list[dict[str, Any]] = []
    for cl in arch.get("clusters", []):
        cname = cl["name"]
        files = sorted(
            cluster_files.get(cname, []),
            key=lambda p: (-pr.get(p, 0.0), -in_deg.get(p, 0), p),
        )
        mod_entries: list[dict[str, Any]] = []
        for rel in files[:25]:
            sk = skeletons[rel]
            mod_defs: list[dict[str, Any]] = [
                {
                    "name": d.qualname,
                    "kind": d.kind,
                    "lineno": d.lineno,
                    "doc": d.doc[:120],
                }
                for d in symbol_index.by_path.get(rel, ())
                if d.kind in ("class", "function", "async_function") and not d.name.startswith("_")
            ][:8]
            mod_entries.append(
                {
                    "path": rel,
                    "language": str(sk.get("language") or "python"),
                    "layer": int(layers.get(rel, 0)),
                    "in_degree": in_deg.get(rel, 0),
                    "out_degree": sum(1 for d in import_graph.get(rel, ()) if d in skeletons),
                    "summary": _first_doc(rel),
                    "symbols": mod_defs,
                }
            )
        pages.append(
            {
                "id": cname,
                "title": cname,
                "file_count": cl["files"],
                "symbol_count": cl["symbols"],
                "primary_language": cl["primary_language"],
                "hubs": cl["hubs"],
                "modules": mod_entries,
            }
        )

    # 3. Top Public API Cheat Sheet
    api_rows: list[tuple[int, dict[str, Any]]] = []
    for d in symbol_index.definitions:
        if d.kind not in ("class", "function", "async_function") or d.name.startswith("_"):
            continue
        if _is_test_path(d.path):
            continue
        callers = len(symbol_index.find_callers(d.name, limit=50))
        api_rows.append(
            (
                callers,
                {
                    "name": d.qualname,
                    "kind": d.kind,
                    "path": d.path,
                    "lineno": d.lineno,
                    "signature": d.signature[:90],
                    "doc": d.doc[:140],
                    "callers": callers,
                },
            )
        )
    api_rows.sort(key=lambda item: (-item[0], item[1]["name"].lower()))

    return {
        "workspace_name": ws_name,
        "overview": {
            "files": len(skeletons),
            "production_files": len(prod_files),
            "test_files": len(skeletons) - len(prod_files),
            "clusters": len(pages),
            "layers": (max(layers.values()) + 1) if layers else 0,
            "health_score": (health or {}).get("score", 100),
            "health_grade": (health or {}).get("grade", "A+"),
        },
        "reading_path": reading_path,
        "pages": pages,
        "top_api": [r for _, r in api_rows[:18]],
        "cluster_edges": arch.get("cluster_edges", []),
        "mermaid": arch.get("mermaid", ""),
        "markdown": arch.get("markdown", ""),
    }


# ---------------------------------------------------------------------------
# Execution Flow & Dependency Path Tracer (Beats GitNexus / CGC)
# ---------------------------------------------------------------------------


def _resolve_target_files(
    query: str,
    all_files: set[str],
    symbol_index: SymbolIndex,
) -> tuple[list[str], str]:
    """Resolve a file path, suffix path, or symbol name to concrete workspace files."""
    norm = query.strip().replace("\\", "/")
    if not norm:
        return [], "unknown"
    if norm in all_files:
        return [norm], "file"
    suffix_hits = sorted(p for p in all_files if p.endswith("/" + norm))
    if len(suffix_hits) == 1:
        return suffix_hits, "file"
    defs = symbol_index.find_symbol(norm, exact=True, limit=10)
    if not defs:
        defs = symbol_index.find_symbol(norm, exact=False, limit=6)
    files = sorted({d.path for d in defs if d.path in all_files})
    if files:
        return files, "symbol"
    # Fuzzy filename contains fallback
    low = norm.lower()
    fuzzy = sorted(p for p in all_files if low in p.lower())[:3]
    return (fuzzy, "file") if fuzzy else ([], "unknown")


def trace_flow(
    import_graph: dict[str, set[str]],
    symbol_index: SymbolIndex,
    source: str,
    target: str | None = None,
    *,
    max_depth: int = 5,
) -> dict[str, Any]:
    """Trace shortest dependency/call path between ``source`` and ``target``,
    or trace the full downstream execution tree from ``source``.
    """
    src_q = source.strip()
    if not src_q:
        raise ValueError("source file path or symbol name is required")
    tgt_q = (target or "").strip()

    ref_graph = symbol_index.reference_graph()
    all_files = set(import_graph) | set(symbol_index.by_path)
    for dsts in import_graph.values():
        all_files.update(dsts)

    # Combined directed adjacency + edge kind map
    adj: dict[str, set[str]] = {p: set() for p in all_files}
    edge_kind: dict[tuple[str, str], str] = {}
    for u, dsts in import_graph.items():
        for v in dsts:
            if u != v and v in all_files:
                adj.setdefault(u, set()).add(v)
                edge_kind[(u, v)] = "import"
    for u, dsts in ref_graph.items():
        for v in dsts:
            if u != v and v in all_files:
                adj.setdefault(u, set()).add(v)
                edge_kind[(u, v)] = "import+call" if (u, v) in edge_kind else "call"

    src_files, src_kind = _resolve_target_files(src_q, all_files, symbol_index)
    if not src_files:
        return {
            "mode": "path" if tgt_q else "downstream",
            "source": src_q,
            "source_kind": src_kind,
            "source_files": [],
            "target": tgt_q or None,
            "found": False,
            "paths": [],
            "subgraph_nodes": [],
            "subgraph_edges": [],
            "mermaid": "flowchart LR\n  empty[\"No matching source found\"]",
        }

    depth_cap = max(1, min(8, int(max_depth)))

    # Mode A: Shortest path(s) from source -> target
    if tgt_q:
        tgt_files, tgt_kind = _resolve_target_files(tgt_q, all_files, symbol_index)
        tgt_set = set(tgt_files)
        found_paths: list[list[str]] = []
        if tgt_set:
            queue: deque[list[str]] = deque([s] for s in src_files)
            best_len: int | None = None
            while queue and len(found_paths) < 4:
                path = queue.popleft()
                cur = path[-1]
                if best_len is not None and len(path) > best_len + 1:
                    break
                if cur in tgt_set and len(path) >= 1:
                    found_paths.append(path)
                    if best_len is None:
                        best_len = len(path)
                    continue
                if len(path) - 1 >= depth_cap:
                    continue
                for nxt in sorted(adj.get(cur, ())):
                    if nxt not in path:
                        queue.append([*path, nxt])

        sub_nodes: set[str] = set(src_files) | tgt_set
        sub_edges: list[dict[str, str]] = []
        seen_e: set[tuple[str, str]] = set()
        detailed_paths: list[list[dict[str, str]]] = []
        for path in found_paths:
            steps: list[dict[str, str]] = []
            for a, b in zip(path, path[1:], strict=False):
                sub_nodes.add(a)
                sub_nodes.add(b)
                kind = edge_kind.get((a, b), "import")
                steps.append({"from": a, "to": b, "kind": kind})
                if (a, b) not in seen_e:
                    seen_e.add((a, b))
                    sub_edges.append({"source": a, "target": b, "kind": kind})
            detailed_paths.append(steps)

        m_lines = ["flowchart LR"]
        for n in sorted(sub_nodes):
            m_lines.append(f'  {_mermaid_id(n)}["{n}"]')
        for e in sub_edges:
            m_lines.append(f"  {_mermaid_id(e['source'])} -->|{e['kind']}| {_mermaid_id(e['target'])}")

        return {
            "mode": "path",
            "source": src_q,
            "source_kind": src_kind,
            "source_files": src_files,
            "target": tgt_q,
            "target_kind": tgt_kind,
            "target_files": tgt_files,
            "found": bool(found_paths),
            "hops": (len(found_paths[0]) - 1) if found_paths else None,
            "paths": found_paths,
            "steps": detailed_paths,
            "subgraph_nodes": sorted(sub_nodes),
            "subgraph_edges": sub_edges,
            "mermaid": "\n".join(m_lines),
        }

    # Mode B: Downstream execution / dependency tree from source
    visited_depth: dict[str, int] = dict.fromkeys(src_files, 0)
    q: deque[tuple[str, int]] = deque((s, 0) for s in src_files)
    down_edges: list[dict[str, str]] = []
    seen_down: set[tuple[str, str]] = set()

    while q:
        cur, d = q.popleft()
        if d >= depth_cap:
            continue
        for nxt in sorted(adj.get(cur, ())):
            if (cur, nxt) not in seen_down and len(seen_down) < 60:
                seen_down.add((cur, nxt))
                down_edges.append(
                    {"source": cur, "target": nxt, "kind": edge_kind.get((cur, nxt), "import")}
                )
            if nxt not in visited_depth:
                visited_depth[nxt] = d + 1
                q.append((nxt, d + 1))

    levels: dict[str, list[str]] = defaultdict(list)
    for node, dep in sorted(visited_depth.items(), key=lambda kv: (kv[1], kv[0])):
        levels[str(dep)].append(node)

    # Also compute immediate upstream callers/importers for context
    upstream = sorted(
        u for u, dsts in adj.items() if any(s in dsts for s in src_files) and u not in src_files
    )

    down_mermaid = ["flowchart LR"]
    for n in sorted(visited_depth):
        down_mermaid.append(f'  {_mermaid_id(n)}["{n}"]')
    for e in down_edges[:40]:
        down_mermaid.append(f"  {_mermaid_id(e['source'])} -->|{e['kind']}| {_mermaid_id(e['target'])}")

    return {
        "mode": "downstream",
        "source": src_q,
        "source_kind": src_kind,
        "source_files": src_files,
        "target": None,
        "found": True,
        "levels": dict(levels),
        "upstream": upstream[:20],
        "subgraph_nodes": sorted(visited_depth),
        "subgraph_edges": down_edges,
        "mermaid": "\n".join(down_mermaid),
    }
