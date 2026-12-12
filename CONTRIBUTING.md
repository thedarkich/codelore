# Contributing to codelore

Thanks for helping make local codebase intelligence faster, safer, and sharper!

## Quick Dev Setup

```bash
git clone https://github.com/thedarkich/codelore.git
cd codelore
python -m venv .venv
# Activate your venv, then:
pip install -e ".[dev,treesitter]"
```

## Verification Before Opening a PR

CI enforces all four checks on Ubuntu, macOS, and Windows across Python 3.10–3.13:

```bash
ruff check codelore tests
mypy --strict codelore
pytest -m "not integration and not e2e" -q
codelore review --strict
```

If you touch `codelore/static/` or `codelore/web_ui.py`, also run the headless Playwright UI tests:

```bash
pip install playwright && playwright install chromium
pytest tests/test_ui_e2e.py -q
```

## Design Principles

1. **Zero external daemons or cloud requirements** — core indexing, search, graph, review, and Observatory UI must stay 100% local and air-gap safe.
2. **Evidence over claims** — retrieval or performance changes should include reproducible numbers from `benchmarks/oss_benchmark.py` and `benchmarks/scale_benchmark.py`.
3. **Strict typing & security** — maintain `mypy --strict` at 0 errors, validate all workspace paths against traversal, and protect localhost HTTP write endpoints with `Host`, `Origin`, and `X-Codelore-Token`.
