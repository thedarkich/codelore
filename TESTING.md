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
pytest tests/test_phase1.py -v             # AST extraction, caching
pytest tests/test_phase2.py -v             # semantic compressor (mock + live)
pytest tests/test_phase34.py -v            # router + REPL (mock + live)
pytest tests/test_phase5.py -v             # streaming, embeddings, edit intent
pytest tests/test_patch.py -v              # hunks, apply_patch, atomicity
pytest tests/test_graph_rank.py -v         # import graph + PageRank
pytest tests/test_config.py -v             # config resolution, bring-your-own-model
pytest tests/test_openai_client.py -v      # OpenAI-compatible backends (mock + live)
pytest tests/test_anthropic_client.py -v   # Anthropic-compatible backends
pytest tests/test_responses_client.py -v   # OpenAI Responses API backend
```

## Stress battery

```bash
python benchmarks/stress_test.py
```

Runs the full battery (sections A-F): synthetic unseen repo (68 files, invented
domain), cold-start throughput (AST scan / semantic pass / embeddings),
rank-latency percentiles (hybrid vs lexical, n=100), PageRank microbench,
pathological queries, patch stress (exact / whitespace / typo / garbage /
path-escape / atomicity / file creation / throughput), and the E2E shootout of
codelore vs a naive paste baseline on the unseen repo. Writes a machine-readable
report to `benchmarks/output/stress_results.json`.

Bring your own models — pick any chat model installed in your server:

```bash
CODELORE_DECODER_MODEL=qwen3:4b  python benchmarks/stress_test.py   # chat / code-gen
CODELORE_ENCODER_MODEL=qwen3:0.6b python benchmarks/stress_test.py  # semantic compressor
CODELORE_EMBED_MODEL=nomic-embed-text python benchmarks/stress_test.py  # embeddings
CODELORE_OUT_DIR=results         python benchmarks/stress_test.py   # output location
```

The models used are printed at section B and recorded in the results JSON.

## Where results live

- `benchmarks/output/` — machine-readable benchmark reports (gitignored)
- `docs/session_reports/<YYYY-MM-DD>_test_run.txt` — raw stdout
- `docs/session_reports/<YYYY-MM-DD>_test_run_REPORT.md` — analyzed breakdown

## What green means

When you see `130 passed` from `pytest`:

- AST engine correctly extracts functions/classes/imports/variables
- Cache hits/dirty logic round-trips safely
- Semantic pass generates prose and skips parse-errored files
- Router assembles prompt with AST + semantic + history + (optional) raw
- Streaming decoder emits chunks whose concatenation matches the final text
- Embedding engine detects and uses `nomic-embed-text` if installed
- REPL can build a prompt, answer a query, and survive stray input
- Backends resolve per-role (ollama / openai / anthropic / responses)

When the stress battery exits 0 with all sections green:

- Cold start stays fast (AST scan in ms; semantic pass ~0.6 s/file)
- Hybrid and lexical ranking stay in the few-ms p50 band
- All 6 pathological query shapes return ranked results without crashing
- Patches: 100/100 exact apply, whitespace drift tolerated, garbage and
  path-escapes rejected with zero writes, multi-file sets stay atomic
- The unseen-repo shootout beats the paste baseline on gold markers
