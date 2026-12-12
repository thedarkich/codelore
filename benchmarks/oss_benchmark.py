"""Real-world OSS Git-commit localization benchmark for codelore (SWE-bench style).

Mines real historical bug-fix/feature commits from any Git repository (or shallow-
cloned famous OSS repositories such as pallets/flask, pallets/click, psf/requests)
with ZERO hand-written queries and ZERO synthetic bias:
  - Query: the real Git commit subject line
  - Ground truth: the 1--3 non-test source files actually modified in that commit
  - Comparison: codelore (BM25F + Polyglot PageRank) vs. a naive token-overlap baseline

Usage:
    python benchmarks/oss_benchmark.py --repo /path/to/repo
    python benchmarks/oss_benchmark.py --clone flask click requests --max-tasks 25
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from codelore.ast_engine import LANGUAGE_EXTENSIONS  # noqa: E402
from codelore.router import CodeloreRouter, _is_test_path  # noqa: E402

OSS_REPOS: dict[str, str] = {
    "flask": "https://github.com/pallets/flask.git",
    "click": "https://github.com/pallets/click.git",
    "requests": "https://github.com/psf/requests.git",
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


def _naive_token_baseline(
    repo: Path,
    valid_files: list[str],
) -> dict[str, set[str]]:
    """Pre-tokenize each file's path + raw text for a simple grep/keyword baseline."""
    bag: dict[str, set[str]] = {}
    for rel in valid_files:
        try:
            text = (repo / rel).read_text(encoding="utf-8", errors="replace")[:40_000]
        except OSError:
            text = ""
        bag[rel] = {w.lower() for w in _WORD_RE.findall(rel + " " + text)}
    return bag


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
        top1 = ranked_paths[:1]
        top3 = ranked_paths[:3]
        top5 = ranked_paths[:5]
        if any(p in gold for p in top1):
            r1 += 1
        if any(p in gold for p in top3):
            r3 += 1
        if any(p in gold for p in top5):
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
    # Warm BM25F + PageRank cache once
    if tasks:
        router.rank(tasks[0].query)

    codelore_metrics = _eval_rankings(
        tasks,
        lambda q: [r.path for r in router.rank(q) if not _is_test_path(r.path)],
    )

    prod_files = sorted(f for f in valid_files if not _is_test_path(f))
    bag = _naive_token_baseline(repo, prod_files)

    def _baseline_rank(q: str) -> list[str]:
        qtoks = {w.lower() for w in _WORD_RE.findall(q)}
        scored = [(len(qtoks & bag[p]), p) for p in prod_files]
        scored.sort(key=lambda item: (-item[0], item[1]))
        return [p for _, p in scored]

    baseline_metrics = _eval_rankings(tasks, _baseline_rank)

    return {
        "repo": name,
        "files": scan_rep.total,
        "cold_scan_ms": scan_ms,
        "tasks": len(tasks),
        "codelore": codelore_metrics,
        "baseline": baseline_metrics,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Real OSS Git-commit localization benchmark")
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
        with tempfile.TemporaryDirectory(prefix="codelore_oss_bench_") as tmp:
            for key in args.clone:
                dst = Path(tmp) / key
                subprocess.run(
                    ["git", "clone", "--depth", "150", "--quiet", OSS_REPOS[key], str(dst)],
                    check=True,
                    timeout=90,
                )
                results.append(evaluate_repo(key, dst, max_tasks=args.max_tasks))

    if not results:
        results.append(evaluate_repo(ROOT.name, ROOT, max_tasks=args.max_tasks))

    if args.as_json:
        print(json.dumps(results, indent=2))
        return 0

    print("| Repository | Files | Cold Scan | Mined Commits | Baseline R@1 / R@3 / MRR | codelore R@1 / R@3 / R@5 / MRR | Query p50 |")
    print("| --- | ---: | ---: | ---: | :---: | :---: | ---: |")
    for r in results:
        cl = r["codelore"]
        bl = r["baseline"]
        assert isinstance(cl, dict) and isinstance(bl, dict)
        print(
            f"| **{r['repo']}** | {r['files']} | {r['cold_scan_ms']} ms | {r['tasks']} | "
            f"{bl['r1']}% / {bl['r3']}% / {bl['mrr']} | "
            f"**{cl['r1']}% / {cl['r3']}% / {cl['r5']}% / {cl['mrr']}** | {cl['p50_ms']} ms |"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
