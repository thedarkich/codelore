"""Tests for Phase 3 (CodeloreRouter) and Phase 4 (REPL commands).

Part A вЂ” mock client, fully deterministic: ranking, prompt shape, caching, answer path.
Part B вЂ” live Ollama end-to-end query against a real encoder (qwen3:0.6b default).
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from codelore.llm_client import OllamaClient
from codelore.router import CodeloreRouter
from codelore.semantic import SemanticEngine

CALC = '''"""Calculator domain service."""
import sqlite3

class Calculator:
    """Performs arithmetic and persists history to sqlite."""

    def __init__(self, db_path: str = ":memory:"):
        self.conn = sqlite3.connect(db_path)

    def add(self, a: float, b: float) -> float:
        """Add two numbers and record the operation."""
        result = a + b
        self.conn.execute("INSERT INTO history(op, result) VALUES (?, ?)", ("add", result))
        return result

    def total_saved(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM history").fetchone()[0]
'''

HELPER = '''"""String helpers."""

def slugify(text: str) -> str:
    """Lowercases and replaces spaces with dashes."""
    return text.strip().lower().replace(" ", "-")
'''

BROKEN = "def broken(:\n"

MOCK_SUMMARY = "Calculator service: sqlite-backed arithmetic recorder, in-memory history table, total_saved counts stored operations; side-effectful writes on every add()."

class ScriptedClient:
    """Deterministic test-double whose generate() depends on input.

    * Encoder (semantic compression) в†’ returns MOCK_SUMMARY (no think blocks).
    * Decoder (routing)               в†’ returns an answer that ECHOES the prompt.
    """

    def __init__(self, reachable: bool = True):
        self.reachable = reachable
        self.calls: list[tuple[str, str]] = []  # (model, prompt)

    def healthy(self, timeout: float = 3.0) -> bool:
        return self.reachable

    def generate(self, prompt, model=None, **kwargs):
        from codelore.llm_client import GenerateResult

        self.calls.append((model or "", prompt))
        if "semantic compressor" in prompt or "Summarize the following Python module" in prompt:
            text = MOCK_SUMMARY
        else:
            text = f"MOCK ANSWER about: {prompt[:60]}..."
        return GenerateResult(text=text, model=model or "mock", eval_count=len(prompt) // 4)

def _fresh_workspace() -> Path:
    root = Path(tempfile.mkdtemp(prefix="CODELORE_p34_"))
    shutil.rmtree(root / ".CODELORE_cache", ignore_errors=True)
    (root / "calculator.py").write_text(CALC, encoding="utf-8")
    (root / "helper.py").write_text(HELPER, encoding="utf-8")
    (root / "broken.py").write_text(BROKEN, encoding="utf-8")
    return root

def test_part_A_mock_router() -> None:
    root = _fresh_workspace()
    router = CodeloreRouter(root)
    mock = ScriptedClient()
    router.client = mock
    router.semantic.client = mock  # keep both engines on the same scripted transport

    s_report = router.ast.scan()
    assert s_report.parsed == 2 and s_report.errors == 1, f"unexpected AST report: {s_report}"
    e_report = router.semantic.process()
    assert e_report.generated == 2, f"two valid files should generate summaries, got {e_report}"
    assert e_report.skipped == 1 and e_report.errors == 0, f"broken.py must be skipped, got {e_report}"

    # --- Ranking ---
    ranked = router.rank("calculator sqlite add")
    paths = [r.path for r in ranked]
    assert paths[0] == "calculator.py", f"ranking should put calculator.py first, got {paths}"
    assert ranked[0].score > ranked[1].score

    ranked2 = router.rank("slugify lowercase dashes")
    assert ranked2[0].path == "helper.py", f"helper.py should rank first for slugify, got {ranked2[0].path}"

    # --- Prompt structure --- (Phase 5 API: build_prompt returns (prompt, ranked_paths))
    query = "add a multiply method"
    prompt, ranked = router.build_prompt(query)
    assert isinstance(ranked, list), "ranked list returned alongside prompt"
    assert "<ast_structure>" in prompt and "</ast_structure>" in prompt, f"missing ast tag in prompt"
    assert "<semantic_logic>" in prompt and "</semantic_logic>" in prompt, "missing semantic tag"
    assert "<user_query>" in prompt and query in prompt, "missing user query"
    assert "class Calculator" in prompt, "AST block must contain class signature"
    assert "add(" in prompt, "AST block must contain method signature"
    assert "Calculator service: sqlite-backed arithmetic" in prompt, "semantic block must be injected verbatim"

    # --- Answer path (mock) ---
    ans2 = router.answer("Where does add() persist results?")
    assert "calculator.py" in ans2.ranked_files_used
    assert ans2.prompt_length > 0 and ans2.prompt_length == len(ans2.prompt)
    assert "<ast_structure>" in ans2.prompt, "answer prompt must use the Phase-5 schema"
    print(f"[A] router prompt ({ans2.prompt_length} chars) -> {ans2.text[:70]}")

    # --- Cache consistency: touching a file rebuilds only that semantic ---
    assert len(mock.calls) == 3, f"expected 2 semantic gens + 1 answer call, got {len(mock.calls)}"
    (root / "helper.py").write_text(HELPER + "\n# touched\n", encoding="utf-8")
    router.ast.scan()
    r2 = router.semantic.process()
    assert r2.generated == 1, "only touched file should re-generate"
    assert r2.cached == 1, f"calculator.py should now be cache-hit, got {r2}"
    assert len(mock.calls) == 4, f"one new generate call expected, got {len(mock.calls)} calls"
    print("[A] Phase 3 routing + caching checks PASSED")
import pytest

@pytest.mark.integration
def test_part_B_live_ollama() -> None:
    live = OllamaClient()
    if not live.healthy():
        print("[B] Ollama not reachable вЂ” skipping live Phase 3 tests")
    models = live.list_models()
    if not any(m.startswith("qwen3:0.6b") for m in models):
        print(f"[B] qwen3:0.6b not in models {models} вЂ” will use first available")
    encoder = next((m for m in models if m.startswith("qwen3:0.6b")), models[0])
    decoder_candidates = [m for m in models if m.startswith(("qwen3:8b", "qwen3:4b", "llama3"))]
    decoder = decoder_candidates[0] if decoder_candidates else encoder
    print(f"[B] encoder={encoder}  decoder={decoder}")

    # Sanity probe with think=False
    probe = live.generate("Reply with exactly: ok", model=encoder, temperature=0.0, num_predict=8, think=False)
    print(f"[B] probe: {probe.text!r} ({probe.eval_count} tok)")
    assert probe.text, "probe returned empty text"
    assert "<think>" not in probe.text.lower()

    # End-to-end routed answer
    root = _fresh_workspace()
    import os
    os.environ["CODELORE_ENCODER_MODEL"] = encoder
    os.environ["CODELORE_DECODER_MODEL"] = decoder

    router = CodeloreRouter(root, decoder_model=decoder)
    router.ast.scan()
    router.semantic.process(verbose=True)

    ans = router.answer("Describe what add() does besides arithmetic.")
    print(f"[B] LIVE decoder answer ({ans.evaluated_tokens} tok, {ans.duration_s:.1f}s):")
    print("-" * 70)
    print(ans.text)
    print("-" * 70)
    assert len(ans.text) > 10, "live answer was empty"
    print("[B] Phase 3 live end-to-end PASSED")
def test_part_C_repl_importable() -> None:
    """Ensure REPL module imports and command dispatch doesn't blow up.

    We don't drive input(); instead we check the module imports without syntax
    errors and exposes the expected public symbols.
    """
    import importlib

    import codelore.repl as repl_mod

    assert hasattr(repl_mod, "Repl") and hasattr(repl_mod, "main")
    print("[C] REPL module imports cleanly")
if __name__ == "__main__":
    import traceback

    for fn in (test_part_A_mock_router, test_part_B_live_ollama, test_part_C_repl_importable):
        try:
            fn()
        except Exception:
            traceback.print_exc()
            sys.exit(1)
    print("\nALL PHASE 3+4 TESTS PASSED")
    sys.exit(0)
