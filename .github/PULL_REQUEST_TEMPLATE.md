## Summary
- What changed and why?

## Verification
- [ ] `ruff check codelore tests` passes with 0 errors
- [ ] `mypy --strict codelore` passes with 0 errors
- [ ] `pytest -m "not integration and not e2e" -q` passes
- [ ] If touching `codelore/static/` or `codelore/web_ui.py`: verified Observatory UI & `tests/test_ui_e2e.py`
- [ ] If changing retrieval/indexing: included before/after numbers from `benchmarks/oss_benchmark.py` or `benchmarks/scale_benchmark.py`
