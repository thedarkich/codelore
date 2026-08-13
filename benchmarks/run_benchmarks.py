"""Multi-repo benchmark: codelore vs baseline across 6 popular repos.

For each repo, asks 3 archetypes: mechanism / where-does-X-happen / paraphrase.
Compares codelore (routed via AST + semantic summaries) vs naive baseline
(paste first N .py files sorted alphabetically).
"""

import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, r"C:\projects\project2")

from codelore import CodeloreRouter, OllamaClient

# ---------------------------------------------------------------------------
# Repo configurations: source root + 3 questions per repo
# ---------------------------------------------------------------------------

BENCH_DIR = Path(r"C:\projects")
OUT_DIR = Path(r"C:\projects\project2\benchmarks")
OUT_DIR.mkdir(exist_ok=True)

REPOS = [
    {
        "name": "click",
        "root": BENCH_DIR / "benchmark_click" / "src" / "click",
        "questions": [
            {
                "id": "q1_decorator",
                "q": "How does @click.command() propagate context to subcommands?",
                "gold_re": [r"decorators\.py", r"core\.py", r"pass_context|Context"],
            },
            {
                "id": "q2_type_int",
                "q": "When a CLI option has type=click.INT, where exactly does the string-to-int conversion happen?",
                "gold_re": [r"types\.py", r"type_cast_value|convert"],
            },
            {
                "id": "q3_color",
                "q": "How can the library print colored messages to the terminal in a portable way?",
                "gold_re": [r"termui\.py", r"secho|echo|style"],
            },
        ],
    },
    {
        "name": "flask",
        "root": BENCH_DIR / "benchmark_flask" / "src" / "flask",
        "questions": [
            {
                "id": "q1_routing",
                "q": "How does Flask map a URL like /user/<id> to a view function?",
                "gold_re": [r"routing|url_map|Map", r"Rule"],
            },
            {
                "id": "q2_g_object",
                "q": "What is flask.g and when does it get created and destroyed?",
                "gold_re": [r"app_ctx_globals|g", r"AppContext|app_context"],
            },
            {
                "id": "q3_sessions",
                "q": "How does Flask implement signed client-side sessions without server storage?",
                "gold_re": [r"sessions\.py", r"SecureCookie|itsdangerous|sign"],
            },
        ],
    },
    {
        "name": "requests",
        "root": BENCH_DIR / "benchmark_requests" / "src" / "requests",
        "questions": [
            {
                "id": "q1_redirect",
                "q": "When requests.get() follows a redirect, where in the code does that happen?",
                "gold_re": [r"sessions\.py", r"resolve_redirects|redirect"],
            },
            {
                "id": "q2_sessions_persist",
                "q": "How does a requests.Session persist cookies across multiple requests?",
                "gold_re": [r"sessions\.py|cookies\.py", r"CookieJar|cookiejar"],
            },
            {
                "id": "q3_streaming",
                "q": "How can I download a large file without loading it all into memory?",
                "gold_re": [r"iter_content|stream", r"models\.py"],
            },
        ],
    },
    {
        "name": "rich",
        "root": BENCH_DIR / "benchmark_rich" / "rich",
        "questions": [
            {
                "id": "q1_console_print",
                "q": "How does rich's Console.print() render styled text to the terminal?",
                "gold_re": [r"console\.py", r"Segment|render"],
            },
            {
                "id": "q2_progress",
                "q": "How does rich's Progress bar redraw itself in place without scrolling?",
                "gold_re": [r"progress\.py|live\.py", r"refresh|Live"],
            },
            {
                "id": "q3_markup",
                "q": "How can I use BBCode-like markup like [bold red]text[/] in my print statements?",
                "gold_re": [r"markup\.py|console\.py", r"Text\.from_markup|markup"],
            },
        ],
    },
    {
        "name": "fastapi",
        "root": BENCH_DIR / "benchmark_fastapi" / "fastapi",
        "questions": [
            {
                "id": "q1_dep_injection",
                "q": "How does FastAPI's Depends() system resolve and cache dependencies?",
                "gold_re": [r"dependencies", r"dependant|sub_dependant"],
            },
            {
                "id": "q2_pydantic_validation",
                "q": "Where does FastAPI validate incoming request bodies against Pydantic models?",
                "gold_re": [r"routing\.py|dependencies", r"validate|BodyField|ModelField"],
            },
            {
                "id": "q3_openapi_schema",
                "q": "How does FastAPI auto-generate the OpenAPI schema from my route decorators?",
                "gold_re": [r"openapi", r"get_openapi|schema"],
            },
        ],
    },
    {
        "name": "sqlalchemy",
        "root": BENCH_DIR / "benchmark_sqlalchemy" / "lib" / "sqlalchemy",
        "questions": [
            {
                "id": "q1_lazy_load",
                "q": "How does SQLAlchemy lazy-load a relationship attribute like user.posts on first access?",
                "gold_re": [r"orm", r"lazyload|RelationshipProperty|LoaderStrategy"],
            },
            {
                "id": "q2_connection_pool",
                "q": "Where in SQLAlchemy does connection pooling happen and how are connections recycled?",
                "gold_re": [r"pool", r"QueuePool|checkout|checkin"],
            },
            {
                "id": "q3_expression_language",
                "q": "How does SQLAlchemy translate Python expressions like User.name == 'x' into SQL WHERE clauses?",
                "gold_re": [r"sql", r"ClauseElement|__eq__|compiler"],
            },
        ],
    },
]


def gold_hits(text: str, patterns: list[str]) -> int:
    found = 0
    for pat in patterns:
        # pattern can contain | alternation
        if re.search(pat, text, re.IGNORECASE):
            found += 1
    return found


# ---------------------------------------------------------------------------
# Codelore path
# ---------------------------------------------------------------------------

def run_codelore(repo: dict, out_dir: Path) -> list[dict]:
    root = repo["root"]
    print(f"\n>>> CODELORE on {repo['name']} ({root})")
    router = CodeloreRouter(root)

    t = time.perf_counter()
    scan = router.ast.scan()
    ast_ms = (time.perf_counter() - t) * 1000
    print(f"  AST scan: {scan.parsed} files in {ast_ms:.0f}ms")

    t = time.perf_counter()
    sem = router.semantic.process(verbose=False)
    sem_s = time.perf_counter() - t
    print(f"  Semantic: {sem.generated} summaries in {sem_s:.1f}s "
          f"({sem_s/max(sem.generated,1):.2f}s/file)")

    results = []
    for spec in repo["questions"]:
        q = spec["q"]
        t = time.perf_counter()
        try:
            ans = router.answer(q)
            dt = time.perf_counter() - t
            text = ans.text
        except Exception as e:
            results.append({
                "qid": spec["id"], "method": "codelore",
                "error": str(e), "gold": 0, "gold_total": len(spec["gold_re"]),
            })
            continue

        hits = gold_hits(text, spec["gold_re"])
        results.append({
            "qid": spec["id"], "method": "codelore",
            "gold": hits, "gold_total": len(spec["gold_re"]),
            "time_s": round(dt, 1), "tokens": ans.evaluated_tokens,
            "files_used": ans.ranked_files_used,
            "ast_ms": round(ast_ms, 0), "semantic_s": round(sem_s, 1),
            "files_parsed": scan.parsed,
        })
        print(f"  {spec['id']:30s} gold={hits}/{len(spec['gold_re'])} "
              f"{dt:.1f}s tok={ans.evaluated_tokens} files={ans.ranked_files_used[:2]}")

        (out_dir / f"codelore_{repo['name']}_{spec['id']}.txt").write_text(
            f"Q: {q}\nFiles: {ans.ranked_files_used}\n\nA:\n{text}", encoding="utf-8"
        )
    return results


# ---------------------------------------------------------------------------
# Baseline: paste first N files
# ---------------------------------------------------------------------------

def run_baseline(repo: dict, client: OllamaClient, out_dir: Path, files_n: int = 6) -> list[dict]:
    root = repo["root"]
    print(f"\n>>> BASELINE on {repo['name']}")
    files = sorted(root.glob("*.py"))[:files_n]
    blob = "\n\n".join(
        f"### FILE: {f.name}\n{f.read_text(encoding='utf-8')}" for f in files
    )
    blob_chars = len(blob)
    print(f"  Pasting {len(files)} files ({blob_chars:,} chars / ~{blob_chars//4:,} tokens)")

    results = []
    for spec in repo["questions"]:
        prompt = (
            f"You are a code assistant. Here are the first {len(files)} files from a Python project:\n\n"
            f"{blob}\n\n"
            f"Question: {spec['q']}\n"
            f"Answer concisely (3-5 sentences). Reference specific files and symbols."
        )
        t = time.perf_counter()
        try:
            r = client.generate(prompt, model="qwen3:8b")
            dt = time.perf_counter() - t
            text = r.text
        except Exception as e:
            results.append({
                "qid": spec["id"], "method": "baseline",
                "error": str(e), "gold": 0, "gold_total": len(spec["gold_re"]),
            })
            continue

        hits = gold_hits(text, spec["gold_re"])
        results.append({
            "qid": spec["id"], "method": "baseline",
            "gold": hits, "gold_total": len(spec["gold_re"]),
            "time_s": round(dt, 1), "tokens": r.eval_count,
            "files_used": [f.name for f in files],
        })
        print(f"  {spec['id']:30s} gold={hits}/{len(spec['gold_re'])} "
              f"{dt:.1f}s tok={r.eval_count}")

        (out_dir / f"baseline_{repo['name']}_{spec['id']}.txt").write_text(
            f"Q: {spec['q']}\n\nA:\n{text}", encoding="utf-8"
        )
    return results


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    client = OllamaClient()
    if not client.healthy():
        print("Ollama offline")
        return

    all_results = []
    repos_to_run = sys.argv[1:] if len(sys.argv) > 1 else [r["name"] for r in REPOS]

    for repo in REPOS:
        if repo["name"] not in repos_to_run:
            continue
        try:
            all_results.extend(run_codelore(repo, OUT_DIR))
            all_results.extend(run_baseline(repo, client, OUT_DIR))
        except Exception as e:
            print(f"!!! {repo['name']} FAILED: {e}")
            import traceback
            traceback.print_exc()

    # Aggregate
    report_path = OUT_DIR / "benchmark_results.json"
    report_path.write_text(json.dumps(all_results, indent=2), encoding="utf-8")
    print(f"\nWrote {report_path}")
    print("\n=== SUMMARY ===")
    for method in ("codelore", "baseline"):
        rows = [r for r in all_results if r["method"] == method and "gold" in r]
        total_gold = sum(r["gold"] for r in rows)
        total_possible = sum(r["gold_total"] for r in rows)
        avg_t = sum(r["time_s"] for r in rows) / max(len(rows), 1)
        print(f"{method:10s}: {total_gold}/{total_possible} gold "
              f"({100*total_gold/max(total_possible,1):.0f}%), avg {avg_t:.1f}s/query, "
              f"{len(rows)} queries")


if __name__ == "__main__":
    main()
