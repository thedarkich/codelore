"""Real-world OSS Git-commit localization & token-savings benchmark for codelore.

Mines real historical bug-fix/feature commits from any Git repository (or shallow-
cloned famous OSS / SWE-bench repositories such as pallets/flask, pallets/click,
psf/requests, pallets/werkzeug, pytest-dev/pytest, fastapi/fastapi) with ZERO
hand-written queries and ZERO synthetic bias:
  - Query: the real Git commit subject line
  - Ground truth: the 1--3 non-test source files actually modified in that commit
  - Head-to-head baselines:
      1. Token-Overlap Grep baseline (raw text set intersection)
      2. Okapi Raw-Text BM25 baseline (standard BM25 without AST or PageRank)
      3. PageRank-Only RepoMap baseline (static import centrality only)
      4. codelore Full Hybrid (SQLite FTS5 + BM25F + PageRank + Symbol Graph)
  - Context efficiency:
      Full-repo raw token count vs. codelore targeted cAST context pack tokens.

Usage:
    python benchmarks/oss_benchmark.py --repo /path/to/repo
    python benchmarks/oss_benchmark.py --clone flask click requests werkzeug pytest --max-tasks 20
"""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import subprocess
import sys
import tempfile
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from codelore.ast_engine import LANGUAGE_EXTENSIONS  # noqa: E402
from codelore.pack import pack_workspace  # noqa: E402
from codelore.router import CodeloreRouter, _is_test_path  # noqa: E402

OSS_REPOS: dict[str, str] = {
    "flask": "https://github.com/pallets/flask.git",
    "click": "https://github.com/pallets/click.git",
    "requests": "https://github.com/psf/requests.git",
    "werkzeug": "https://github.com/pallets/werkzeug.git",
    "pytest": "https://github.com/pytest-dev/pytest.git",
    "fastapi": "https://github.com/fastapi/fastapi.git",
    "sympy": "https://github.com/sympy/sympy.git",
}

_SKIP_SUBJECT_RE = re.compile(
    r"^(?:merge |bump |release |revert |chore:|ci:|docs:|style:|build:|typing:|pre-commit|update changelog|version )",
    re.IGNORECASE,
)
_WORD_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}")


@dataclass(frozen=True)
class CommitTask:
    sha: str
    query: str
    gold_files: tuple[str, ...]


def mine_commit_tasks(
    repo: Path,
    valid_files: set[str],
    *,
    max_commits: int = 180,
    max_tasks: int = 25,
) -> list[CommitTask]:
    """Extract objective localization tasks from real Git commit history."""
    proc = subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "log",
            "--no-merges",
            f"-n{max_commits}",
            "--pretty=format:@@@%H|%s",
            "--name-only",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    if proc.returncode != 0:
        return []

    tasks: list[CommitTask] = []
    cur_sha = ""
    cur_subj = ""
    cur_files: list[str] = []

    def _flush() -> None:
        if not cur_sha or len(cur_subj) < 18 or _SKIP_SUBJECT_RE.search(cur_subj):
            return
        prod_hits = sorted(
            {
                f
                for f in cur_files
                if f in valid_files
                and not _is_test_path(f)
                and Path(f).suffix.lower() in LANGUAGE_EXTENSIONS
            }
        )
        if 1 <= len(prod_hits) <= 3:
            tasks.append(CommitTask(sha=cur_sha[:8], query=cur_subj, gold_files=tuple(prod_hits)))

    for raw in proc.stdout.splitlines():
        line = raw.strip()
        if line.startswith("@@@"):
            _flush()
            if len(tasks) >= max_tasks:
                break
            header = line[3:]
            cur_sha, _, cur_subj = header.partition("|")
            cur_subj = cur_subj.strip()
            cur_files = []
        elif line:
            cur_files.append(line.replace("\\", "/"))
    if len(tasks) < max_tasks:
        _flush()
    return tasks[:max_tasks]


def _tokenize_raw_corpus(
    repo: Path,
    valid_files: list[str],
) -> tuple[dict[str, set[str]], dict[str, Counter[str]], int]:
    """Pre-tokenize each file's path + raw text for Grep and Okapi BM25 baselines."""
    bag: dict[str, set[str]] = {}
    tf: dict[str, Counter[str]] = {}
    total_chars = 0
    for rel in valid_files:
        try:
            full_text = (repo / rel).read_text(encoding="utf-8", errors="replace")
        except OSError:
            full_text = ""
        total_chars += len(full_text)
        toks = [w.lower() for w in _WORD_RE.findall(rel + " " + full_text[:40_000])]
        bag[rel] = set(toks)
        tf[rel] = Counter(toks)
    return bag, tf, total_chars


def _build_raw_bm25_ranker(
    prod_files: list[str],
    tf: dict[str, Counter[str]],
):
    """Standard Okapi BM25 over raw source text (zero AST, zero PageRank)."""
    n_docs = max(1, len(prod_files))
    doc_lens = {p: sum(tf[p].values()) for p in prod_files}
    avgdl = max(1.0, sum(doc_lens.values()) / n_docs)
    df: Counter[str] = Counter()
    for p in prod_files:
        for term in tf[p]:
            df[term] += 1
    k1 = 1.5
    b = 0.75

    def _rank(q: str) -> list[str]:
        qtoks = [w.lower() for w in _WORD_RE.findall(q)]
        scored: list[tuple[float, str]] = []
        for p in prod_files:
            dl = doc_lens[p]
            counts = tf[p]
            score = 0.0
            for term in qtoks:
                f = counts.get(term, 0)
                if not f:
                    continue
                idf = math.log(1.0 + (n_docs - df[term] + 0.5) / (df[term] + 0.5))
                score += idf * (f * (k1 + 1.0)) / (f + k1 * (1.0 - b + b * dl / avgdl))
            scored.append((score, p))
        scored.sort(key=lambda item: (-item[0], item[1]))
        return [p for _, p in scored]

    return _rank


def _eval_rankings(
    tasks: list[CommitTask],
    rank_fn: object,
) -> dict[str, float]:
    """Compute Recall@1, Recall@3, Recall@5, MRR, and p50 latency (ms)."""
    if not tasks:
        return {"tasks": 0.0, "r1": 0.0, "r3": 0.0, "r5": 0.0, "mrr": 0.0, "p50_ms": 0.0}
    r1 = r3 = r5 = 0
    mrr_sum = 0.0
    latencies: list[float] = []
    for task in tasks:
        t0 = time.perf_counter()
        ranked_paths: list[str] = rank_fn(task.query)  # type: ignore[operator]
        latencies.append((time.perf_counter() - t0) * 1000.0)
        gold = set(task.gold_files)
        if any(p in gold for p in ranked_paths[:1]):
            r1 += 1
        if any(p in gold for p in ranked_paths[:3]):
            r3 += 1
        if any(p in gold for p in ranked_paths[:5]):
            r5 += 1
        rr = 0.0
        for idx, p in enumerate(ranked_paths[:20], 1):
            if p in gold:
                rr = 1.0 / idx
                break
        mrr_sum += rr
    n = len(tasks)
    return {
        "tasks": float(n),
        "r1": round(100.0 * r1 / n, 1),
        "r3": round(100.0 * r3 / n, 1),
        "r5": round(100.0 * r5 / n, 1),
        "mrr": round(mrr_sum / n, 4),
        "p50_ms": round(statistics.median(latencies), 2),
    }


def evaluate_repo(name: str, repo: Path, *, max_tasks: int = 25) -> dict[str, object]:
    router = CodeloreRouter(repo, enable_embeddings=False)
    t0 = time.perf_counter()
    scan_rep = router.ast.scan(force=True)
    scan_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    skels = router.ast.all_skeletons()
    valid_files = set(skels)

    tasks = mine_commit_tasks(repo, valid_files, max_tasks=max_tasks)
    if tasks:
        router.rank(tasks[0].query)

    codelore_metrics = _eval_rankings(
        tasks,
        lambda q: [r.path for r in router.rank(q) if not _is_test_path(r.path)],
    )

    prod_files = sorted(f for f in valid_files if not _is_test_path(f))
    bag, tf, total_chars = _tokenize_raw_corpus(repo, prod_files)

    def _grep_rank(q: str) -> list[str]:
        qtoks = {w.lower() for w in _WORD_RE.findall(q)}
        scored = [(len(qtoks & bag[p]), p) for p in prod_files]
        scored.sort(key=lambda item: (-item[0], item[1]))
        return [p for _, p in scored]

    baseline_metrics = _eval_rankings(tasks, _grep_rank)
    bm25_metrics = _eval_rankings(tasks, _build_raw_bm25_ranker(prod_files, tf))

    # PageRank-only RepoMap baseline (static import centrality, query-agnostic)
    import_graph = router._build_import_graph(skels)
    pr_scores = router._graph_scores(skels, dict.fromkeys(skels, 1.0)) if any(import_graph.values()) else {}
    pr_ranked = sorted(prod_files, key=lambda p: (-pr_scores.get(p, 0.0), p))
    repomap_metrics = _eval_rankings(tasks, lambda _q: pr_ranked)

    # Measured context token savings on up to 5 real commit queries
    raw_repo_tokens = max(1, total_chars // 4)
    pack_tokens: list[int] = []
    for task in tasks[:5]:
        pk = pack_workspace(repo, query=task.query, budget_tokens=4000, max_files=5, rescan=False)
        pack_tokens.append(max(1, pk.estimated_tokens))
    median_pack_tokens = int(statistics.median(pack_tokens)) if pack_tokens else 0
    token_savings_pct = (
        round(100.0 * (1.0 - (median_pack_tokens / raw_repo_tokens)), 1)
        if median_pack_tokens and raw_repo_tokens > median_pack_tokens
        else 0.0
    )

    return {
        "repo": name,
        "files": scan_rep.total,
        "cold_scan_ms": scan_ms,
        "tasks": len(tasks),
        "codelore": codelore_metrics,
        "baseline": baseline_metrics,
        "bm25_raw": bm25_metrics,
        "repomap_pr": repomap_metrics,
        "raw_repo_tokens": raw_repo_tokens,
        "median_pack_tokens": median_pack_tokens,
        "token_savings_pct": token_savings_pct,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Real OSS Git-commit localization & token-savings benchmark")
    parser.add_argument("--repo", action="append", default=[], help="Local Git repo path(s) to evaluate")
    parser.add_argument(
        "--clone",
        nargs="+",
        default=[],
        choices=sorted(OSS_REPOS),
        help="Shallow-clone famous OSS repos into a tempdir and evaluate real commits",
    )
    parser.add_argument("--max-tasks", type=int, default=25, help="Max mined commits per repo")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(argv)

    results: list[dict[str, object]] = []
    for raw_path in args.repo:
        p = Path(raw_path).resolve()
        results.append(evaluate_repo(p.name, p, max_tasks=args.max_tasks))

    if args.clone:
        with tempfile.TemporaryDirectory(prefix="codelore_oss_bench_", ignore_cleanup_errors=True) as tmp:
            for key in args.clone:
                dst = Path(tmp) / key
                subprocess.run(
                    ["git", "clone", "--depth", "150", "--quiet", OSS_REPOS[key], str(dst)],
                    check=True,
                    timeout=120,
                )
                results.append(evaluate_repo(key, dst, max_tasks=args.max_tasks))

    if not results:
        results.append(evaluate_repo(ROOT.name, ROOT, max_tasks=args.max_tasks))

    if args.as_json:
        print(json.dumps(results, indent=2))
        return 0

    print(
        "| Repository | Files | Commits | Grep R@1 | Raw BM25 R@1 | RepoMap PR R@1 | "
        "codelore R@1 / R@3 / R@5 / MRR | p50 | Token Savings |"
    )
    print("| --- | ---: | ---: | :---: | :---: | :---: | :---: | ---: | ---: |")
    for r in results:
        cl = r["codelore"]
        bl = r["baseline"]
        bm = r["bm25_raw"]
        pr = r["repomap_pr"]
        assert isinstance(cl, dict) and isinstance(bl, dict) and isinstance(bm, dict) and isinstance(pr, dict)
        print(
            f"| **{r['repo']}** | {r['files']} | {r['tasks']} | "
            f"{bl['r1']}% | {bm['r1']}% | {pr['r1']}% | "
            f"**{cl['r1']}% / {cl['r3']}% / {cl['r5']}% / {cl['mrr']}** | "
            f"{cl['p50_ms']} ms | {r['token_savings_pct']}% |"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
