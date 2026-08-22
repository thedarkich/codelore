"""Improved benchmark metric: semantic similarity + grounding + compression.

Instead of regex for gold keywords, we score each answer on 3 axes:

1. CORRECTNESS (0-1)
   Cosine similarity between the model's answer and a human-written reference
   answer, using nomic-embed-text. Captures synonymy ("QueuePool" == "pool.py")
   that regex can't.

2. GROUNDING (0-1)
   Fraction of (syntactically plausible) symbol/file references in the answer
   that actually exist in the codebase. Penalizes hallucination.

3. COMPRESSION (0-1)
   Ratio of useful answer tokens to prompt tokens spent. Efficiency signal.

Final score = 0.5 * correctness + 0.4 * grounding + 0.1 * compression.

Usage:
    python eval_with_better_metric.py [repo_name ...]
Reads cached answers from benchmarks/{codelore,baseline}_{repo}_{qid}.txt and
evaluates both paths symmetrically.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from codelore import OllamaClient
from codelore.ast_engine import ASTEngine
from codelore.embed import EmbeddingEngine

REPO_ROOT = Path(os.environ.get("CODELORE_BENCH_REPOS", "$HOME"))

# ----------------------------------------------------------------------------
# Reference answers (human-written, based on reading the repos)
# ----------------------------------------------------------------------------

REFERENCES: dict[str, dict[str, str]] = {
    "click": {
        "q1_decorator": (
            "@click.command() returns a Command object. Subcommands attach via "
            "Group.add_command() or @group.command(). During invocation, "
            "Command.invoke() creates a child Context via Context.new(ctx), "
            "linking parent/child so subcommands inherit obj/params. "
            "Mechanism lives in click/core.py (Command, Context) and "
            "click/decorators.py (@command decorator)."
        ),
        "q2_type_int": (
            "Conversion happens in Parameter.type_cast_value() at processing "
            "time. For click.INT (an IntParamType), ParamType.convert() calls "
            "int(value) inside a try/except. Triggered by "
            "Parameter.process_value() during parser consume. Lives in "
            "click/types.py (IntParamType) and click/core.py "
            "(Parameter.type_cast_value)."
        ),
        "q3_color": (
            "Use click.secho() or click.echo(text, color=True) with click.style() "
            "to apply ANSI codes; on Windows, colorama strips/translates ANSI. "
            "Lives in click/termui.py (secho/style/echo) with implementation "
            "details in click/_termui_impl.py and click/_winconsole.py."
        ),
    },
    "flask": {
        "q1_routing": (
            "Flask registers URL rules via Flask.add_url_rule(), which adds a "
            "Rule to a Werkzeug Map on the app (Flask.url_map). When a request "
            "arrives, MapAdapter.match() resolves the URL to a view function. "
            "Lives in flask/app.py (add_url_rule) and werkzeug/routing."
        ),
        "q2_g_object": (
            "flask.g is an AppContext-attached namespace object. Created in "
            "AppContext.push() during request setup, destroyed in "
            "AppContext.pop() on teardown. Implemented in flask/ctx.py "
            "(AppContext) with storage in flask/appctx_globals.py."
        ),
        "q3_sessions": (
            "Flask uses SecureCookieSessionInterface with itsdangerous.URLSafeSerializer "
            "to sign a dict of session data into a cookie. No server storage вЂ” "
            "data round-trips through the client. Lives in flask/sessions.py "
            "(SecureCookieSessionInterface, SecureCookieSession)."
        ),
    },
    "requests": {
        "q1_redirect": (
            "Session.send() calls resolve_redirects() which loops while "
            "Response.is_redirect builds new PreparedRequest and yields. "
            "Max redirect limit enforced. Lives in requests/sessions.py "
            "(resolve_redirects, SessionRedirectMixin)."
        ),
        "q2_sessions_persist": (
            "Session holds a requests.cookies.RequestsCookieJar. Each response "
            "calls extract_cookies_to_jar(self.cookies, ...) so subsequent "
            "requests reuse them. Lives in requests/sessions.py and "
            "requests/cookies.py."
        ),
        "q3_streaming": (
            "Pass stream=True to requests.get(); iterate with "
            "Response.iter_content(chunk_size=8192). Lives in requests/models.py "
            "(Response.iter_content)."
        ),
    },
    "rich": {
        "q1_console_print": (
            "Console.print() tokenizes the input, renders through a Theme, "
            "splits into Segment objects, and writes to the terminal via "
            "Console.file. Styles handled by Style class. Lives in "
            "rich/console.py and rich/segment.py."
        ),
        "q2_progress": (
            "rich.Progress uses Live display which uses ANSI escape codes to "
            "rewrite in place вЂ” cursor up, clear line, redraw. Refresh rate "
            "throttled. Lives in rich/progress.py and rich/live.py."
        ),
        "q3_markup": (
            "Wrap text in [bold red]...[/] tags. Console.print parses markup via "
            "Text.from_markup() which converts BBCode-ish tags into Styles. "
            "Lives in rich/markup.py and rich/text.py."
        ),
    },
    "fastapi": {
        "q1_dep_injection": (
            "Depends() creates a Dependant node. solve_dependencies() in "
            "fastapi/dependencies/utils.py walks the dependency tree sequentially, "
            "caches results in dependency_cache per request."
        ),
        "q2_pydantic_validation": (
            "APIRoute.get_route_handler() calls request_body_to_args or "
            "solves via dependencies. Pydantic ModelField validates against "
            "type annotations. Lives in fastapi/routing.py and "
            "fastapi/dependencies/utils.py."
        ),
        "q3_openapi_schema": (
            "fastapi/openapi/utils.py's get_openapi() walks app.routes, "
            "extracts path/operation metadata, generates JSON schema from "
            "Pydantic models via model_json_schema()."
        ),
    },
    "sqlalchemy": {
        "q1_lazy_load": (
            "lazy=True (default) on relationship() installs a LazyLoader strategy "
            "(orm/strategies.py). On attribute access, InstrumentedAttribute."
            "__get__ fires, ActiveHistory / Session emits a SELECT based on "
            "the relationship's primaryjoin condition."
        ),
        "q2_connection_pool": (
            "Engine uses QueuePool by default (pool.py). Connections checked out "
            "via Pool.checkout(), returned via Pool.checkin(). pool_recycle "
            "closes stale connections after N seconds."
        ),
        "q3_expression_language": (
            "Column Operators override __eq__ to return a BinaryExpression "
            "(sql/sqltypes.py + sql/operators.py). Compiled by dialect-specific "
            "SQLCompiler into a WHERE clause string."
        ),
    },
}


# ----------------------------------------------------------------------------
# Symbolextraction for grounding check
# ----------------------------------------------------------------------------

# Symbol patterns:
# - func() with parens (high-confidence function reference)
# - file.py with .py extension (high-confidence file)
# - `backticked_name` (author wrote it as code)
# - snake_case_with_underscore (likely a function/variable)
# - multi_identifier with . separator (module.path)
# Note: bare CamelCase words are NOT counted вЂ” too many English false positives
# like "This", "When", "The".
SYMBOL_RE = re.compile(
    r"(?:`([A-Za-z_][A-Za-z0-9_.]*(?:\(\))?)`)"        # `name` or `name()`
    r"|\b([a-z_][a-z0-9_]*\(\))\b"                     # bare func()
    r"|\b([a-z_][a-z0-9_/]*\.py)\b"                    # bare file.py
)


def extract_claimed_symbols(text: str) -> list[tuple[str, str]]:
    """Pull out things that look like symbol/file references.

    Returns list of (kind, symbol) where kind is 'code', 'func', or 'file'.
    Avoids false positives from capitalized English words (This, When, Or).
    """
    out = []
    for match in SYMBOL_RE.finditer(text):
        bt, func, file = match.groups()
        if bt:
            # backticked вЂ” could be ClassName, name, or name()
            if bt.endswith("()"):
                out.append(("func", bt[:-2]))
            elif bt.endswith(".py"):
                out.append(("file", bt))
            elif "." in bt and not bt.startswith("."):
                # module.attr like os.path
                out.append(("code", bt.split(".")[-1]))
            else:
                out.append(("code", bt))
        elif func:
            out.append(("func", func[:-2]))
        elif file:
            out.append(("file", file))
    return out


def symbol_exists(sym: str, kind: str, skeletons: dict) -> bool:
    """Check symbol against the AST index."""
    IGNORABLE = {
        # python builtins
        "True", "False", "None", "Exception", "ValueError", "TypeError", "str",
        "int", "list", "dict", "set", "tuple", "bytes", "bool",
        # common acronyms / buzzwords
        "API", "CLI", "HTTP", "URL", "JSON", "SQL", "ORM", "ANSI", "UTF",
        "TODO", "NOTE", "BBCode", "ASCII", "HTML", "CSS", "XML",
        # common external libs that are dependencies, not claimed to be local
        "itsdangerous", "pydantic", "werkzeug", "jinja2", "colorama",
        "uvicorn", "starlette", "typing_extensions",
        # standard library modules
        "os", "sys", "re", "io", "json", "typing", "datetime", "functools",
        "itertools", "collections", "threading", "sqlite3", "urllib3",
    }
    if sym in IGNORABLE or len(sym) < 2:
        return True  # not a scored claim

    for path, skel in skeletons.items():
        if kind == "file":
            # match by suffix: "pool.py" matches "engine/pool.py"
            if path.endswith("/" + sym) or path == sym:
                return True
            # also accept when the basename matches
            if Path(path).name == sym:
                return True
            continue
        # symbol lookup (func, class, code)
        for cls in skel.get("classes", []):
            if cls.get("name") == sym:
                return True
            for m in cls.get("methods", []):
                if m.get("name") == sym:
                    return True
        for fn in skel.get("functions", []):
            if fn.get("name") == sym:
                return True
        for var in skel.get("variables", []):
            if var.get("name") == sym:
                return True
        for imp in skel.get("imports", []):
            if imp.get("name") == sym:
                return True
    return False


# ----------------------------------------------------------------------------
# Evaluator
# ----------------------------------------------------------------------------

def embed_text(engine: EmbeddingEngine, text: str) -> list[float] | None:
    """Embed a single text string via the engine's chosen model."""
    if not engine.enabled or not engine.embed_model:
        return None
    return engine.client.embed(text, model=engine.embed_model)


def cosine(a: list[float], b: list[float]) -> float:
    import math
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    return dot / (na * nb + 1e-9)


def evaluate_answer(
    answer: str,
    reference: str,
    engine: EmbeddingEngine,
    skeletons: dict,
    prompt_chars: int = 0,
) -> dict:
    """Score one answer on 3 axes."""

    # 1. Correctness: cosine vs reference
    a_emb = embed_text(engine, answer[:2000])
    r_emb = embed_text(engine, reference)
    correctness = cosine(a_emb, r_emb) if a_emb and r_emb else 0.0

    # 2. Grounding: % of cited symbols that exist
    symbols = extract_claimed_symbols(answer)
    if symbols:
        grounded = sum(1 for k, s in symbols if symbol_exists(s, k, skeletons))
        grounding = grounded / len(symbols)
    else:
        grounding = 1.0  # no claims to verify = vacuously grounded

    # 3. Compression: tokens_in answer / tokens_in prompt
    # Lower is better; we invert so 1 = efficient. Cap at reasonable range.
    if prompt_chars > 0:
        response_chars = len(answer)
        # sweet spot: response 10-30% the size of prompt (dense information flow)
        ratio = response_chars / prompt_chars
        compression = min(1.0, ratio / 0.25) if ratio < 0.25 else max(0.0, 1.0 - (ratio - 0.25))
    else:
        compression = 0.5  # unknown

    score = 0.5 * correctness + 0.4 * grounding + 0.1 * compression
    return {
        "correctness": round(correctness, 3),
        "grounding": round(grounding, 3),
        "compression": round(compression, 3),
        "score": round(score, 3),
        "symbols_cited": len(symbols),
        "symbols_grounded": sum(
            1 for k, s in symbols if symbol_exists(s, k, skeletons)
        ),
    }


def main():
    out_dir = Path(os.environ.get("CODELORE_OUT_DIR", Path(__file__).resolve().parent / "output"))
    out_dir.mkdir(parents=True, exist_ok=True)

    client = OllamaClient()
    if not client.healthy():
        print("Ollama offline")
        return

    # Need an embedding engine for cosine. Use requests' AST so we have skeletons.
    embed_engine = EmbeddingEngine(
        REPO_ROOT / "benchmark_click" / "src" / "click",
        client,
        None,  # no AST engine needed for direct embed calls
    )
    embed_engine.detect()
    if not embed_engine.enabled:
        print("No embedding model; correctness axis will be 0")

    # Cache skeletons per repo
    repos = list(REFERENCES.keys())
    skeletons_by_repo: dict[str, dict] = {}
    for repo in repos:
        root = REPO_ROOT / f"benchmark_{repo}"
        # Find the source subdir
        for cand in ["src/click", "src/flask", "src/requests", "rich", "fastapi", "lib/sqlalchemy"]:
            p = root / cand
            if p.exists():
                ast = ASTEngine(p)
                ast.scan()
                skeletons_by_repo[repo] = ast.all_skeletons()
                break

    results = []
    for repo in repos:
        for qid, reference in REFERENCES[repo].items():
            for method in ("codelore", "baseline"):
                path = out_dir / f"{method}_{repo}_{qid}.txt"
                if not path.exists():
                    # Repeated runs (CODELORE_BENCH_REPEATS) write rep-suffixed
                    # files: evaluate the last repetition (numeric sort, so
                    # r10 correctly follows r9, not r2).
                    reps = out_dir.glob(f"{method}_{repo}_{qid}_r*.txt")

                    def _rep_num(p) -> int:
                        stem = p.name.rsplit("_r", 1)[-1].removesuffix(".txt")
                        return int(stem) if stem.isdigit() else 0

                    path = max(reps, key=_rep_num, default=path)
                if not path.exists():
                    continue
                text = path.read_text(encoding="utf-8")
                # Strip the "Q: ... Files: ..." header to get just the answer
                answer = text.split("\n\n", 2)[-1].strip()

                eval_result = evaluate_answer(
                    answer, reference, embed_engine, skeletons_by_repo[repo],
                    prompt_chars=0,  # could read from benchmark_results.json
                )
                eval_result.update({
                    "repo": repo, "qid": qid, "method": method,
                })
                results.append(eval_result)
                print(f"  {method:9s} {repo}/{qid:20s} "
                      f"corr={eval_result['correctness']:.2f} "
                      f"gnd={eval_result['grounding']:.2f} "
                      f"score={eval_result['score']:.3f}")

    # Aggregate by method
    print("\n=== AGGREGATE ===")
    for method in ("codelore", "baseline"):
        rows = [r for r in results if r["method"] == method]
        if not rows:
            continue
        n = len(rows)
        avg_corr = sum(r["correctness"] for r in rows) / n
        avg_gnd = sum(r["grounding"] for r in rows) / n
        avg_score = sum(r["score"] for r in rows) / n
        print(f"{method:9s}: correctness={avg_corr:.3f} grounding={avg_gnd:.3f} "
              f"SCORE={avg_score:.3f}  (n={n})")

    # Save
    out_file = out_dir / "benchmark_eval_better_metric.json"
    out_file.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nWrote {out_file}")


if __name__ == "__main__":
    main()
