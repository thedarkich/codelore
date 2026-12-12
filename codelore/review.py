"""Deterministic zero-LLM Code Review & Pre-PR Guard (``codelore review``).

Inspects the current working-tree diff (or any git base ref) in milliseconds
without calling any LLM or external service, flagging high-signal risks:
  1. New hardcoded secrets introduced in added ``+`` diff lines
  2. Missing CodeScene temporal co-change partners (files that historically
     change together with a modified file, yet are untouched in this diff)
  3. Changed public symbol definitions whose cross-file callers were not updated
  4. High-blast-radius changes with zero corresponding test updates
  5. Newly introduced circular dependencies
  6. Suggested human reviewers derived from git ownership history
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from .ast_engine import LANGUAGE_EXTENSIONS, extract_skeleton_for_language
from .diagnostics import (
    architecture_health,
    git_history_analysis,
    scan_secrets_text,
)
from .router import CodeloreRouter, _is_test_path
from .symbol_index import SymbolIndex
from .vault import check_lore_staleness

_HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")
_DEF_RE = re.compile(
    r"^\s*(?:async\s+def|def|class|export\s+(?:async\s+)?function|export\s+class|func|pub\s+fn|pub\s+struct)\s+([A-Za-z_][A-Za-z0-9_]*)"
)


def _parse_sig_params(sig: str) -> tuple[list[str], int, bool]:
    """Parse ``(a: int, b: str = 'x', *args)`` -> ``(param_names, required_count, has_varargs)``."""
    raw = sig.strip()
    if raw.startswith("("):
        # Extract matching outer paren content
        depth = 0
        end_idx = -1
        for i, ch in enumerate(raw):
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    end_idx = i
                    break
        inner = raw[1:end_idx] if end_idx > 0 else raw[1:]
    else:
        inner = raw

    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    for ch in inner:
        if ch in "([{":
            depth += 1
            buf.append(ch)
        elif ch in ")]}":
            depth = max(0, depth - 1)
            buf.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)

    names: list[str] = []
    req_count = 0
    has_varargs = False
    for p in parts:
        if not p or p in ("/", "*"):
            continue
        if p.startswith("*") or p.startswith("..."):
            has_varargs = True
            continue
        has_default = "=" in p or "?:" in p or p.endswith("?")
        head = p.split("=", 1)[0].split(":", 1)[0].strip().rstrip("?")
        if not head or head in ("self", "cls"):
            continue
        names.append(head)
        if not has_default:
            req_count += 1
    return names, req_count, has_varargs


def _public_sig_map(skel: dict[str, Any]) -> dict[str, tuple[str, list[str], int, bool, int]]:
    """Map public function/method qualname -> ``(raw_sig, param_names, req_count, has_varargs, line)``."""
    out: dict[str, tuple[str, list[str], int, bool, int]] = {}
    for fn in skel.get("functions") or ():
        name = str(fn.get("name") or "")
        if not name or name.startswith("_"):
            continue
        sig = str(fn.get("signature") or "()")
        names, req, var = _parse_sig_params(sig)
        out[name] = (sig, names, req, var, int(fn.get("lineno") or fn.get("line") or 1))
    for cls in skel.get("classes") or ():
        cname = str(cls.get("name") or "")
        if not cname or cname.startswith("_"):
            continue
        for m in cls.get("methods") or ():
            mname = str(m.get("name") or "")
            if not mname or mname.startswith("_"):
                continue
            sig = str(m.get("signature") or "()")
            names, req, var = _parse_sig_params(sig)
            out[f"{cname}.{mname}"] = (sig, names, req, var, int(m.get("lineno") or m.get("line") or 1))
    return out


def _detect_breaking_ast_changes(
    ws: Path,
    rel: str,
    cur_skel: dict[str, Any],
    base_ref: str,
) -> list[dict[str, Any]]:
    """Compare base-ref AST signatures against current working-tree AST signatures."""
    ext = os.path.splitext(rel)[1].lower()
    lang = LANGUAGE_EXTENSIONS.get(ext)
    if not lang:
        return []
    ref = base_ref.strip() or "HEAD"
    base_src = _run_git(ws, ["show", f"{ref}:{rel}"])
    if not base_src:
        return []
    base_skel = extract_skeleton_for_language(
        source=base_src,
        relpath=rel,
        file_hash="base",
        mtime=0.0,
        size=len(base_src),
        language=lang,
    )
    if base_skel.get("parse_error"):
        return []

    base_map = _public_sig_map(base_skel)
    cur_map = _public_sig_map(cur_skel)
    breaks: list[dict[str, Any]] = []
    for qname, (b_sig, b_names, b_req, _b_var, b_line) in base_map.items():
        if qname not in cur_map:
            breaks.append(
                {
                    "kind": "deleted_symbol",
                    "symbol": qname,
                    "short_name": qname.split(".")[-1],
                    "line": b_line,
                    "old_sig": b_sig,
                    "new_sig": "(removed)",
                    "reason": f"Public symbol `{qname}` was deleted",
                }
            )
            continue
        c_sig, c_names, c_req, c_var, c_line = cur_map[qname]
        removed_params = [p for p in b_names if p not in c_names]
        if c_req > b_req:
            breaks.append(
                {
                    "kind": "breaking_signature",
                    "symbol": qname,
                    "short_name": qname.split(".")[-1],
                    "line": c_line,
                    "old_sig": b_sig,
                    "new_sig": c_sig,
                    "reason": f"Added required parameter(s): {b_sig} -> {c_sig}",
                }
            )
        elif removed_params and not c_var:
            breaks.append(
                {
                    "kind": "breaking_signature",
                    "symbol": qname,
                    "short_name": qname.split(".")[-1],
                    "line": c_line,
                    "old_sig": b_sig,
                    "new_sig": c_sig,
                    "reason": f"Removed/renamed parameter(s) {', '.join(removed_params)}: {b_sig} -> {c_sig}",
                }
            )
    return breaks


def _run_git(workspace: Path, args: list[str], timeout: int = 15) -> str:
    if shutil.which("git") is None:
        return ""
    try:
        proc = subprocess.run(
            ["git", "-C", str(workspace), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        return proc.stdout if proc.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def _parse_unified_diff(diff_text: str) -> dict[str, dict[str, Any]]:
    """Extract added/removed lines and changed line ranges per file from unified git diff."""
    files: dict[str, dict[str, Any]] = {}
    cur_file: str | None = None
    cur_line = 0

    for raw in diff_text.splitlines():
        if raw.startswith("+++ b/"):
            cur_file = raw[6:].strip().replace("\\", "/")
            files.setdefault(
                cur_file,
                {"added": [], "removed": [], "added_count": 0, "removed_count": 0},
            )
            continue
        if raw.startswith("--- ") or raw.startswith("diff --git "):
            continue
        if cur_file is None:
            continue
        hm = _HUNK_RE.match(raw)
        if hm:
            cur_line = int(hm.group(1))
            continue
        if raw.startswith("+") and not raw.startswith("+++"):
            entry = files[cur_file]
            entry["added"].append((cur_line, raw[1:]))
            entry["added_count"] += 1
            cur_line += 1
        elif raw.startswith("-") and not raw.startswith("---"):
            entry = files[cur_file]
            entry["removed"].append(raw[1:])
            entry["removed_count"] += 1
        elif raw.startswith(" "):
            cur_line += 1

    return files


def _review_size_label(total_lines: int) -> str:
    if total_lines <= 25:
        return "XS"
    if total_lines <= 100:
        return "S"
    if total_lines <= 350:
        return "M"
    if total_lines <= 900:
        return "L"
    return "XL"


def review_changes(
    workspace: str | Path,
    *,
    base_ref: str = "",
    strict: bool = False,
) -> dict[str, Any]:
    """Run a deterministic pre-PR engineering review against git diff."""
    ws = Path(workspace).resolve()
    router = CodeloreRouter(ws, enable_embeddings=False)
    router.ast.scan()
    skels = router.ast.all_skeletons()
    graph = router._build_import_graph(skels)
    idx = SymbolIndex.from_skeletons(skels)
    ref_graph = idx.reference_graph()
    pr = router._graph_scores(skels, dict.fromkeys(skels, 1.0)) if any(graph.values()) else {}
    health = architecture_health(ws, skels, graph, ref_graph=ref_graph, pagerank=pr, include_secrets=True)

    # Collect unified diff
    if base_ref.strip():
        diff_text = _run_git(ws, ["diff", "--unified=0", base_ref.strip()])
    else:
        unstaged = _run_git(ws, ["diff", "--unified=0"])
        staged = _run_git(ws, ["diff", "--cached", "--unified=0"])
        diff_text = "\n".join(part for part in (staged, unstaged) if part)

    parsed = _parse_unified_diff(diff_text)
    changed_files = sorted(parsed)
    changed_set = set(changed_files)
    changed_tests = {f for f in changed_files if _is_test_path(f)}

    total_added = sum(v["added_count"] for v in parsed.values())
    total_removed = sum(v["removed_count"] for v in parsed.values())
    size_label = _review_size_label(total_added + total_removed)

    findings: list[dict[str, Any]] = []

    # 1. Secret scan ONLY on newly added `+` lines (high precision, zero noise)
    new_secrets: list[dict[str, Any]] = []
    for rel, info in parsed.items():
        if not info["added"]:
            continue
        for lineno, text_line in info["added"]:
            hits = scan_secrets_text(text_line, relpath=rel)
            for h in hits:
                item = {
                    "path": rel,
                    "line": lineno,
                    "kind": h["kind"],
                    "preview": h["preview"],
                }
                new_secrets.append(item)
                findings.append(
                    {
                        "severity": "critical",
                        "category": "secret",
                        "path": rel,
                        "line": lineno,
                        "title": f"Potential {h['kind']} added in diff",
                        "detail": f"Line {lineno} introduces a credential-like token ({h['preview']}).",
                    }
                )

    # 2. Blast radius, changed public API callers & untested high-impact edits
    impacts: list[dict[str, Any]] = []
    all_rec_tests: set[str] = set()
    breaking_risks: list[dict[str, Any]] = []

    for rel in changed_files:
        if rel not in skels:
            continue
        imp = idx.impact_analysis(rel, graph, max_depth=3)
        all_rec_tests.update(imp["affected_tests"])
        impacts.append(
            {
                "path": rel,
                "risk": imp["risk_level"],
                "direct": len(imp["direct_dependents"]),
                "transitive": len(imp["transitive_dependents"]),
                "tests": len(imp["affected_tests"]),
                "added": parsed[rel]["added_count"],
                "removed": parsed[rel]["removed_count"],
            }
        )

        # Untested high-blast production edit warning
        if (
            not _is_test_path(rel)
            and len(imp["direct_dependents"]) >= 2
            and imp["affected_tests"]
            and not (set(imp["affected_tests"]) & changed_tests)
        ):
            findings.append(
                {
                    "severity": "warning",
                    "category": "test_gap",
                    "path": rel,
                    "line": 1,
                    "title": f"High-impact file modified without test updates ({len(imp['direct_dependents'])} dependents)",
                    "detail": "Run affected tests: " + ", ".join(imp["affected_tests"][:4]),
                }
            )

        # 2a. AST-diff breaking-signature & deleted-symbol detection (CRITICAL when external callers exist)
        ast_breaks = _detect_breaking_ast_changes(ws, rel, skels[rel], base_ref)
        reported_break_syms: set[str] = set()
        for br in ast_breaks:
            sym_q = str(br["symbol"])
            short_n = str(br["short_name"])
            callers = idx.find_callers(
                sym_q,
                defined_in=rel,
                import_graph=graph,
                exclude_ambiguous=True,
            )
            ext_callers = sorted(
                {c.path for c in callers if c.path != rel and c.path not in changed_set}
            )
            if ext_callers:
                reported_break_syms.add(short_n)
                breaking_risks.append(
                    {
                        "symbol": sym_q,
                        "path": rel,
                        "kind": br["kind"],
                        "old_sig": br["old_sig"],
                        "new_sig": br["new_sig"],
                        "untouched_callers": ext_callers[:8],
                        "caller_count": len(ext_callers),
                    }
                )
                findings.append(
                    {
                        "severity": "critical",
                        "category": "breaking_api",
                        "path": rel,
                        "line": int(br["line"]),
                        "title": f"Breaking API change on `{sym_q}` ({len(ext_callers)} broken caller file(s))",
                        "detail": f"{br['reason']}. Untouched callers: {', '.join(ext_callers[:5])}",
                    }
                )

        # 2b. Detect modified public symbol definitions with external callers not touched in diff
        touched_defs: set[str] = set()
        for line in parsed[rel]["removed"]:
            m = _DEF_RE.match(line)
            if m and not m.group(1).startswith("_"):
                touched_defs.add(m.group(1))
        for _ln, line in parsed[rel]["added"]:
            m = _DEF_RE.match(line)
            if m and not m.group(1).startswith("_"):
                touched_defs.add(m.group(1))

        for sym_name in sorted(touched_defs - reported_break_syms):
            callers = idx.find_callers(
                sym_name,
                defined_in=rel,
                import_graph=graph,
                exclude_ambiguous=True,
            )
            ext_callers = sorted(
                {c.path for c in callers if c.path != rel and c.path not in changed_set}
            )
            if ext_callers:
                breaking_risks.append(
                    {
                        "symbol": sym_name,
                        "path": rel,
                        "untouched_callers": ext_callers[:8],
                        "caller_count": len(ext_callers),
                    }
                )
                findings.append(
                    {
                        "severity": "info" if len(ext_callers) < 3 else "warning",
                        "category": "api_surface",
                        "path": rel,
                        "line": 1,
                        "title": f"Public symbol `{sym_name}` changed ({len(ext_callers)} untouched caller file(s))",
                        "detail": "Verify callers in: " + ", ".join(ext_callers[:5]),
                    }
                )

    # 3. Missing CodeScene temporal co-change partners
    static_edges = {(s, d) for s, dsts in graph.items() for d in dsts}
    beh = git_history_analysis(ws, valid_files=set(skels), static_edges=static_edges, max_commits=200)
    missing_cochanges: list[dict[str, Any]] = []
    for pair in beh.get("temporal_coupling", []):
        fa, fb = pair["file_a"], pair["file_b"]
        if fa in changed_set and fb not in changed_set:
            missing_cochanges.append(
                {
                    "changed": fa,
                    "missing": fb,
                    "coupling_pct": pair["coupling_pct"],
                    "co_commits": pair["co_commits"],
                }
            )
        elif fb in changed_set and fa not in changed_set:
            missing_cochanges.append(
                {
                    "changed": fb,
                    "missing": fa,
                    "coupling_pct": pair["coupling_pct"],
                    "co_commits": pair["co_commits"],
                }
            )

    for mc in missing_cochanges[:6]:
        findings.append(
            {
                "severity": "warning",
                "category": "temporal_coupling",
                "path": mc["changed"],
                "line": 1,
                "title": f"Missing historical co-change partner: `{mc['missing']}`",
                "detail": (
                    f"`{mc['changed']}` and `{mc['missing']}` changed together in "
                    f"{mc['co_commits']} commits ({mc['coupling_pct']}% coupling), "
                    f"but `{mc['missing']}` is not in this diff."
                ),
            }
        )

    # 4. Cycles touching changed files
    touched_cycles = [c for c in health.get("cycles", []) if set(c) & changed_set]
    for cyc in touched_cycles[:5]:
        findings.append(
            {
                "severity": "warning",
                "category": "cycle",
                "path": cyc[0],
                "line": 1,
                "title": "Modified file participates in a circular dependency",
                "detail": " -> ".join(cyc),
            }
        )

    # 4b. Stale Lore Notes touching changed files
    stale_lore = [s for s in check_lore_staleness(ws) if s["path"] in changed_set]
    for sl in stale_lore[:8]:
        findings.append(
            {
                "severity": "warning",
                "category": "stale_lore",
                "path": sl["path"],
                "line": 1,
                "title": f"Lore Note may be stale after changes to `{sl['path']}`",
                "detail": (
                    f"Source fingerprint changed (`{sl['recorded_sha']}` -> `{sl['current_sha'] or 'deleted'}`). "
                    f"Review `.codelore/notes/{sl['path']}.md` or update via `codelore lore set`."
                ),
            }
        )

    # 5. Suggested human reviewers from git ownership of changed files
    reviewer_scores: dict[str, int] = {}
    for silo in beh.get("knowledge_silos", []):
        if silo["path"] in changed_set and silo.get("primary_author"):
            author = str(silo["primary_author"])
            reviewer_scores[author] = reviewer_scores.get(author, 0) + int(silo.get("commits") or 1)
    suggested_reviewers = [
        {"author": a, "score": s}
        for a, s in sorted(reviewer_scores.items(), key=lambda kv: (-kv[1], kv[0]))[:3]
    ]

    # Verdict computation
    has_critical = any(f["severity"] == "critical" for f in findings)
    has_warning = any(f["severity"] == "warning" for f in findings)
    if has_critical or (strict and has_warning):
        verdict = "BLOCK"
        ok = False
    elif has_warning:
        verdict = "REVIEW_CAREFULLY"
        ok = True
    else:
        verdict = "APPROVE"
        ok = True

    rec_tests = sorted(all_rec_tests)
    pytest_cmd = f"pytest {' '.join(rec_tests)}" if rec_tests else ""

    # Clean GitHub PR Review Markdown
    md_lines = [
        f"## codelore Deterministic Review -- `{verdict}` (Size `{size_label}`)",
        "",
        f"**Diff:** `+{total_added} / -{total_removed}` across `{len(changed_files)}` file(s) | "
        f"**Health:** `{health['score']}/100 ({health['grade']})` | "
        f"**Findings:** `{len(findings)}`",
        "",
    ]
    if findings:
        md_lines.extend(["### Review Findings", ""])
        for f in findings:
            md_lines.append(
                f"- **[{f['severity'].upper()}]** `{f['path']}:{f['line']}` -- {f['title']}  \n  _{f['detail']}_"
            )
        md_lines.append("")
    else:
        md_lines.append("_No architectural, secret, co-change, or API-surface risks detected._\n")

    if suggested_reviewers:
        rev_str = ", ".join(f"**{r['author']}**" for r in suggested_reviewers)
        md_lines.extend([f"**Suggested Reviewers (git ownership):** {rev_str}", ""])

    if pytest_cmd:
        md_lines.extend(["### Minimal Verification", "", "```bash", pytest_cmd, "```", ""])

    return {
        "ok": ok,
        "verdict": verdict,
        "size": size_label,
        "base_ref": base_ref or "working-tree",
        "added_lines": total_added,
        "removed_lines": total_removed,
        "changed_files": changed_files,
        "health_score": health["score"],
        "health_grade": health["grade"],
        "findings": findings,
        "new_secrets": new_secrets,
        "breaking_risks": breaking_risks,
        "missing_cochanges": missing_cochanges,
        "touched_cycles": touched_cycles,
        "impacts": impacts,
        "suggested_reviewers": suggested_reviewers,
        "recommended_tests": rec_tests,
        "pytest_cmd": pytest_cmd,
        "markdown": "\n".join(md_lines),
    }
