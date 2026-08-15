"""Phase 2: Ollama connector + Semantic Compressor.

- ``TestSemanticMock``: pure-mock; runs anywhere.
- ``test_live_ollama_semantic``: integration; requires running Ollama.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from codelore.ast_engine import ASTEngine
from codelore.llm_client import GenerateResult, OllamaClient
from codelore.semantic import SemanticEngine, _extract_summary

SAMPLE = '''"""Inventory service."""
import sqlite3

DB_PATH = "inventory.db"

def init_schema(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS items(id INTEGER PRIMARY KEY, name TEXT, qty INTEGER)")

def add_item(conn, name: str, qty: int) -> int:
    cur = conn.execute("INSERT INTO items(name, qty) VALUES (?, ?)", (name, qty))
    return cur.lastrowid

def total_qty(conn) -> int:
    return conn.execute("SELECT COALESCE(SUM(qty),0) FROM items").fetchone()[0]
'''

BROKEN = "def broken(:\n"

class MockClient:
    """Stand-in for OllamaClient with the same surface SemanticEngine uses."""

    def __init__(self, reachable: bool = True):
        self._reachable = reachable
        self.calls: list[str] = []

    def healthy(self, timeout: float = 3.0) -> bool:
        return self._reachable

    def generate(self, prompt, model=None, **kwargs) -> GenerateResult:
        assert model
        self.calls.append(prompt)
        assert "<raw_code>" in prompt, "template lost its code fence"
        assert "prose" in prompt.lower(), "template lost its prose-only constraint"
        assert "120" in prompt, "template must declare the 120-word budget"
        filename = prompt.split("File: ", 1)[1].split("\n", 1)[0]
        return GenerateResult(
            text=f"MOCK SUMMARY for {filename}: manages sqlite-backed inventory "
                 f"with init/add/total_qty; in-memory side effects on a sqlite connection.",
            model=model,
            eval_count=42,
            prompt_eval_count=len(prompt) // 4,
            eval_duration_ms=123.0,
        )

def _workspace() -> Path:
    root = Path(tempfile.mkdtemp(prefix="codelore_p2_"))
    (root / "mod.py").write_text(SAMPLE, encoding="utf-8")
    (root / "broken.py").write_text(BROKEN, encoding="utf-8")
    return root

class TestSemanticMock:
    def test_generates_summary_and_skips_broken(self):
        root = _workspace()
        ASTEngine(root).scan()
        mock = MockClient()
        sem = SemanticEngine(root, encoder_model="mock-encoder")
        sem.client = mock  # type: ignore[assignment]

        r1 = sem.process()
        assert r1.generated == 1
        assert r1.skipped == 1
        assert mock.calls and "mod.py" in mock.calls[0]

    def test_cache_hit_avoids_llm_call(self):
        root = _workspace()
        ASTEngine(root).scan()
        mock = MockClient()
        sem = SemanticEngine(root, encoder_model="mock-encoder")
        sem.client = mock  # type: ignore[assignment]

        sem.process()
        r2 = sem.process()
        assert r2.cached == 1
        assert len(mock.calls) == 1, "no new LLM call expected on cache hit"

    def test_stored_payload_is_wellformed(self):
        root = _workspace()
        ASTEngine(root).scan()
        mock = MockClient()
        sem = SemanticEngine(root, encoder_model="mock-encoder")
        sem.client = mock  # type: ignore[assignment]
        sem.process()

        block = sem.get_semantic("mod.py")
        assert block is not None
        assert block["model"] == "mock-encoder"
        assert block["chars"] > 0
        assert block["summary"].startswith("MOCK SUMMARY")
        assert "generated_at" in block

    def test_file_modification_triggers_regeneration(self):
        root = _workspace()
        engine = ASTEngine(root)
        engine.scan()
        mock = MockClient()
        sem = SemanticEngine(root, encoder_model="mock-encoder")
        sem.client = mock  # type: ignore[assignment]
        sem.process()

        (root / "mod.py").write_text(SAMPLE + "\n# touched\n", encoding="utf-8")
        engine.scan()
        r3 = sem.process()
        assert r3.generated == 1
        assert len(mock.calls) == 2

    def test_unreachable_server_skips_gracefully(self):
        root = _workspace()
        ASTEngine(root).scan()
        sem = SemanticEngine(root, encoder_model="mock-encoder")
        sem.client = MockClient(reachable=False)  # type: ignore[assignment]

        r = sem.process(force=True)
        assert r.generated == 0
        assert r.errors == 0
        assert r.skipped == r.total

    def test_cache_hit_when_server_normalizes_model_name(self):
        """Regression: TokenRouter returns 'kimi-k3' for 'moonshotai/kimi-k3',
        which used to invalidate the semantic cache on every run."""
        root = _workspace()
        ASTEngine(root).scan()

        class Normalizing(MockClient):
            def generate(self, prompt, model=None, **kwargs) -> GenerateResult:
                res = super().generate(prompt, model=model, **kwargs)
                return GenerateResult(
                    text=res.text,
                    model="kimi-k3",  # server-side normalized id
                    eval_count=res.eval_count,
                    prompt_eval_count=res.prompt_eval_count,
                    eval_duration_ms=res.eval_duration_ms,
                )

        normalizing = Normalizing(reachable=True)
        sem = SemanticEngine(root, encoder_model="moonshotai/kimi-k3")
        sem.client = normalizing  # type: ignore[assignment]
        sem.process()
        r2 = sem.process()
        assert r2.cached == 1
        assert len(normalizing.calls) == 1, "no new LLM call expected on cache hit"

def test_extract_summary_prefers_tags():
    noisy = (
        "The user wants a prose summary of the module, at most 120 words, no code.\n\n"
        "<summary>This module keeps inventory in sqlite.</summary>\n\n"
        "Count words: Let me count roughly..."
    )
    assert _extract_summary(noisy) == "This module keeps inventory in sqlite."

def test_extract_summary_fallback_truncates_noise():
    body = "word " * 400
    out = _extract_summary(body)
    assert len(out.split()) <= 180

def test_extract_summary_fallback_strips_think_blocks():
    out = _extract_summary("pre   thinkinghidden reasoning response after words")
    assert "hidden reasoning" not in out
    assert "after" in out

def test_extract_summary_takes_longest_quote_before_fallback():
    noisy = (
        "The user wants a prose summary of this Python module, at most 120 words, no code.\n"
        'Let me draft: "This module keeps inventory in sqlite, exposing init_schema, '
        'add_item and total_qty for a small CLI tool."\n'
        'Count words: "This module keeps inventory in sqlite, exposing " = This(1) module(2)'
    )
    out = _extract_summary(noisy)
    assert out.startswith("This module keeps inventory in sqlite, exposing init_schema")
    assert "user wants" not in out
    assert "Count words" not in out

def test_extract_summary_short_quote_falls_through():
    out = _extract_summary('plain prose "short quote" tail')
    assert out == 'plain prose "short quote" tail'  # no crash; fallback path used

def test_extract_summary_cuts_kimi_echo_without_quotes():
    noisy = (
        "The user wants a prose summary of this Python module, at most 120 words, no "
        "code, no markdown, no bullet lists. Must name 1-3 of the public API functions "
        "(hr(), main()) explicitly, and explain what the module does and what user-facing "
        "task someone uses it for. The module is a demo/benchmark script that runs five "
        "showcase tasks against a synthetic codebase to demonstrate codelore's "
        "retrieval-augmented ranking end to end."
    )
    out = _extract_summary(noisy)
    assert out.startswith("The module is a demo/benchmark script")
    assert "user wants" not in out

def test_extract_summary_clean_prose_untouched():
    clean = "Router implementations dispatch queries through local and cloud backends."
    assert _extract_summary(clean) == clean

def test_extract_summary_trims_redraft_tail():
    noisy = (
        "The module walks a workspace directory and parses each file with the ast "
        "module to extract a structural skeleton.\n\n"
        'Draft: "The module: walks a workspace directory, parses each Python file '
        'with the ast module to extract a structural skeleton (imports, classes, '
        'functions, variables)."\n\n'
        "Word count check: Let me count."
    )
    out = _extract_summary(noisy)
    assert "Draft:" not in out
    assert "Word count" not in out
    assert out.startswith("The module")

def test_extract_summary_strips_kimi_open_close_tags():
    noisy = (
        "<|open|>The user wants a prose summary of this module, at most 120 words. "
        "I will outline the API surface first.<|close|> "
        "The module maps file paths to structural skeletons and keeps them cached."
    )
    out = _extract_summary(noisy)
    assert "<|open|>" not in out
    assert "<|close|>" not in out
    assert out.startswith("The module maps file paths")

@pytest.mark.integration
def test_live_ollama_semantic():
    root = _workspace()
    ASTEngine(root).scan()

    live = OllamaClient()
    assert live.healthy(), "Ollama daemon expected by integration marker"

    models = live.list_models()
    encoder = (
        next((m for m in models if m.startswith("qwen3:0.6b")), None)
        or next((m for m in models if m.startswith("qwen3")), None)
        or (models[0] if models else None)
    )
    assert encoder, f"no models reported by Ollama: {models}"

    sem_live = SemanticEngine(root, encoder_model=encoder)
    r5 = sem_live.process(force=True, verbose=True)
    assert r5.generated >= 1, "live pass should generate at least one summary"

    s = sem_live.get_semantic("mod.py")
    assert s and s["chars"] > 0
