# TESTING.md

How to run the test suite.

## Fast (offline-safe)

```bash
pip install -e .[dev]
pytest
```

Runs all unit + mocked integration tests. Tests marked `@pytest.mark.integration`
are auto-skipped when no Ollama daemon is reachable at `http://localhost:11434`.

## Full (live)

```bash
# assume ollama is running with qwen3:8b + qwen3:0.6b + (optionally) nomic-embed-text
pytest -m integration
```

## Individually

```bash
pytest tests/test_phase1.py -v       # AST extraction, caching
pytest tests/test_phase2.py -v       # semantic compressor (mock + live)
pytest tests/test_phase34.py -v      # router + REPL (mock + live)
pytest tests/test_phase5.py -v       # streaming, embeddings, edit intent
```

## Stress battery

```bash
python stress_test.py
```

Runs 17 stress scenarios (500-file scale, concurrent writes, malformed input,
decoder load, unicode). Writes a machine-readable report to `stress_report.json`.

## Where results live

- `docs/session_reports/<YYYY-MM-DD>_test_run.txt` — raw stdout
- `docs/session_reports/<YYYY-MM-DD>_test_run_REPORT.md` — analyzed breakdown

## What green means

When you see `19 passed` from `pytest`:

- AST engine correctly extracts functions/classes/imports/variables
- Cache hits/dirty logic round-trips safely
- Semantic pass generates prose and skips parse-errored files
- Router assembles prompt with AST + semantic + history + (optional) raw
- Streaming decoder emits chunks whose concatenation matches the final text
- Embedding engine detects and uses `nomic-embed-text` if installed
- REPL can build a prompt, answer a query, and survive stray input

When you see `17 passed` from `stress_test.py`:

- Scale (500 files), concurrency (8 threads), encoding (UTF-8/Latin-1/BOM/CRLF),
  and sustained decoder load all stay within sane resource budgets
