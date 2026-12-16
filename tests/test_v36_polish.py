"""Tests for codelore v3.6.0 ecosystem, Docker/Glama, CLI polish & multi-baseline benchmark."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

from codelore.__main__ import build_parser


def _load_evaluate_repo():
    bench_path = Path(__file__).resolve().parent.parent / "benchmarks" / "oss_benchmark.py"
    spec = importlib.util.spec_from_file_location("codelore_oss_benchmark", bench_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod.evaluate_repo


def test_docker_glama_and_github_templates_present() -> None:
    root = Path(__file__).resolve().parent.parent

    dockerfile = (root / "Dockerfile").read_text(encoding="utf-8")
    assert 'ENTRYPOINT ["codelore-mcp"]' in dockerfile
    assert "USER codelore" in dockerfile
    assert (root / ".dockerignore").is_file()

    glama = json.loads((root / "glama.json").read_text(encoding="utf-8"))
    assert "thedarkich" in glama["maintainers"]

    assert (root / ".github" / "ISSUE_TEMPLATE" / "bug_report.yml").is_file()
    assert (root / ".github" / "ISSUE_TEMPLATE" / "feature_request.yml").is_file()
    assert (root / ".github" / "PULL_REQUEST_TEMPLATE.md").is_file()


def test_cli_help_hides_deprecated_commands_but_keeps_aliases_working() -> None:
    parser = build_parser()
    help_text = parser.format_help()
    # Core user-facing commands remain visible
    for cmd in ("ui", "search", "review", "watch", "mcp", "setup", "lore"):
        assert cmd in help_text
    # Deprecated / internal commands stay suppressed from top-level help...
    assert "[Deprecated" not in help_text
    # ...yet remain parseable for backward compatibility
    args = parser.parse_args(["pr-report", "."])
    assert args.cmd == "pr-report"


def test_oss_benchmark_multi_baseline_and_token_savings(tmp_path: Path) -> None:
    def _git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True, text=True)

    _git("init")
    _git("config", "user.email", "dev@example.com")
    _git("config", "user.name", "Dev")

    (tmp_path / "auth.py").write_text(
        '"""JWT authentication helpers."""\n\n'
        "def verify_jwt_signature(token: str) -> bool:\n"
        "    return len(token) > 10\n",
        encoding="utf-8",
    )
    (tmp_path / "billing.py").write_text(
        '"""Invoice billing module."""\n'
        "from auth import verify_jwt_signature\n\n"
        "def settle_invoice(token: str, cents: int) -> bool:\n"
        "    return verify_jwt_signature(token) and cents > 0\n",
        encoding="utf-8",
    )
    (tmp_path / "misc.py").write_text("def noop() -> None:\n    return None\n", encoding="utf-8")
    _git("add", ".")
    _git("commit", "-m", "chore: initial repository layout")

    (tmp_path / "auth.py").write_text(
        '"""JWT authentication helpers."""\n\n'
        "def verify_jwt_signature(token: str) -> bool:\n"
        "    return bool(token) and len(token) > 10\n",
        encoding="utf-8",
    )
    _git("add", "auth.py")
    _git("commit", "-m", "Fix empty token check in verify_jwt_signature auth")

    evaluate_repo = _load_evaluate_repo()
    res = evaluate_repo("mini", tmp_path, max_tasks=5)
    assert res["tasks"] == 1
    assert isinstance(res["codelore"], dict)
    assert isinstance(res["baseline"], dict)
    assert isinstance(res["bm25_raw"], dict)
    assert isinstance(res["repomap_pr"], dict)
    assert res["codelore"]["r1"] == 100.0
    assert isinstance(res["token_savings_pct"], float)
