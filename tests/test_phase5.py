"""Tests for Phase 5 upgrades: streaming, edit-intent raw injection, history,
embedding ranking, and REPL command regressions.

Part A вЂ” mock client (fully deterministic).
Part B вЂ” live Ollama (only if reachable): streaming + edit-intent end-to-end.
"""
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

import pytest

from codelore.embed import EmbeddingEngine
from codelore.llm_client import GenerateResult, OllamaClient
from codelore.router import CodeloreRouter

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
    return text.strip().lower().replace(" ", "-")
'''

BROKEN = "def broken(:\n"

MOCK_CALC_SEM = "Calculator service: sqlite-backed arithmetic recorder, in-memory history table."
MOCK_HELPER_SEM = "String helpers: slugify lowercases text and replaces spaces with dashes."

class StreamingMockClient:
    """Deterministic mock supporting /api/generate (stream + non-stream) and embed()."""

    def __init__(self, embeddings: dict[str, list[float]] | None = None):
        self.calls: list[tuple[str, str, bool]] = []  # (model, prompt, streaming)
        self.embeddings = embeddings or {}

    def healthy(self, timeout: float = 3.0) -> bool:
        return True

    def list_models(self):
        return list(self.embeddings.keys())

    def generate(self, prompt, model=None, **kwargs) -> GenerateResult:
        self.calls.append((model or "", prompt, False))
        if "<ast_structure>" in prompt:
            text = "Edit mode says: append `multiply` calling `self.conn.execute`."
        else:
            text = "Summary: generic semantic summary."
        return GenerateResult(text=text, model=model or "mock-decoder", eval_count=42)

    def generate_stream(self, prompt, model=None, **kwargs):
        self.calls.append((model or "", prompt, True))
        pieces = ["streamed ", "mock ", "answer", "!"]
        for i, p in enumerate(pieces):
            yield {"response": p, "done": i == len(pieces) - 1, "model": model or "mock-decoder",
                   "eval_count": len(pieces) if i == len(pieces) - 1 else 0}

    def embed(self, text: str, model: str):
        base = self.embeddings.get(model)
        if base is None:
            return None
        # crude deterministic vector based on text content
        h = hash(text.lower()) % 10_000
        return [float((h + i) % 7) for i in range(8)]

def _workspace() -> Path:
    root = Path(tempfile.mkdtemp(prefix="CODELORE_p5_"))
    (root / "calculator.py").write_text(CALC, encoding="utf-8")
    (root / "helper.py").write_text(HELPER, encoding="utf-8")
    (root / "broken.py").write_text(BROKEN, encoding="utf-8")
    return root

def _prep_router(root: Path, mock: StreamingMockClient | None = None) -> CodeloreRouter:
    router = CodeloreRouter(root)
    if mock is not None:
        router.client = mock
        router.semantic.client = mock
    router.ast.scan()
    router.semantic.process()
    return router

# ---------------------------------------------------------------- Part A

def test_streaming_and_history() -> None:
    print("== A1: streaming answer via mock ==")
    mock = StreamingMockClient()
    router = _prep_router(_workspace(), mock)

    collected: list[str] = []
    ans = router.answer("What does add() do?", on_chunk=collected.append)
    assert collected, "no streamed chunks received"
    assert ans.text.strip() == "streamed mock answer!".strip()
    assert ans.evaluated_tokens == 4
    assert len(router.history) == 1, "history recorded"
    assert any(stream for *_ , stream in mock.calls), "at least one streaming call expected"
    print(f"   chunks={collected}  ans_ok={ans.text!r}")

    ans2 = router.answer("Explain total_saved().", on_chunk=collected.append)
    assert len(router.history) == 2
    assert "<conversation_history>" in ans2.prompt, "history must be in second prompt"
    assert "USER: What does add() do?" in ans2.prompt
    print("   history correctly serialized into subsequent prompt")

def test_chunk_retrieval_prefers_dense_late_chunks() -> None:
    """Chunk selection must surface relevant code regardless of position."""
    head = "\n".join("# filler line" for _ in range(120))
    late = (
        "def resolve_redirects(self, resp):\n"
        + "\n".join("    redirect += 1" for _ in range(15))
    )
    text = head + "\n\n" + late + "\n"
    out = CodeloreRouter._relevant_chunks(text, ["redirect"], 3500)
    assert "def resolve_redirects" in out, "dense late chunk must beat the file head"
    assert "# ~line" in out, "chunks carry line markers"


def test_edit_intent_raw_injection() -> None:
    print("== A2: edit intent injects raw source ==")
    mock = StreamingMockClient()
    router = _prep_router(_workspace(), mock)

    # informational query в†’ NO raw block
    p1, ranked1 = router.build_prompt("What does add() return?")
    assert "<raw_source>" not in p1, "informational query must NOT embed raw source"
    assert router.has_edit_intent("What does the add() function do?") is False
    # 'inside __init__ add base_url' в‰  edit intent в†’ must be proven false-positive-safe
    assert router.has_edit_intent("does __init__ accept base_url?") is False

    # edit query в†’ raw block present, contains actual class code
    p2, ranked = router.build_prompt("please add a multiply method here")
    assert "<raw_source>" in p2, "edit query must embed raw source"
    assert "class Calculator:" in p2, "top file's source must be inside raw_source"
    assert "(op, result)" in p2 or "VALUES" in p2, "raw source must include the INSERT line"
    assert router.has_edit_intent("fix the off-by-one bug")
    assert not router.has_edit_intent("what is a class?")

    # explain/defect queries need raw source too; pure lookups still don't
    assert router.needs_source("how does routing work?")
    assert router.needs_source("is there a bug in throttle?")
    assert not router.needs_source("What does add() return?")
    assert not router.needs_source("does __init__ accept base_url?")
    print(f"   raw_source embedded for edit intent; top file = {ranked[0]}")

    ans = router.answer("please implement a subtract method too")
    assert ans.edit_intent is True
    assert ans.raw_injected_files, "raw_injected_files must be populated"
    assert any("raw_source" in prompt for _m, prompt, _s in mock.calls), "raw source reached decoder"

def test_embedding_engine_fallback_and_integration() -> None:
    print("== A3: embedding engine behaves correctly ==")
    root = _workspace()
    # clear the cache so semantic pass is fresh under a "no embedding" mock
    no_embed_mock = StreamingMockClient()  # embeddings dict empty в†’ always returns None
    engine = EmbeddingEngine(root, no_embed_mock)
    engine.detect()
    assert engine.enabled is False, "should be disabled with no embedding model"

    # cosine kernel sanity (pure math, no network)
    from codelore.embed import _cosine

    assert abs(_cosine([1.0, 0.0], [1.0, 0.0]) - 1.0) < 1e-9
    assert abs(_cosine([1.0, 0.0], [0.0, 1.0])) < 1e-9, "orthogonal в†’ 0"
    assert _cosine([0.0, 0.0], [1.0, 0.0]) == 0.0, "zero vector в†’ 0"
    assert _cosine([1.0], [1.0, 2.0]) == 0.0, "dim mismatch в†’ 0"
    print("   cosine kernel verified (identical=1, orthogonal=0, zero=0, mismatch=0)")

    # rank() returns None when embed model can't actually embed (disabled)
    scores = engine.rank("anything")
    assert scores is None, f"rank should not produce scores with dead embed model, got {scores}"
    print("   disabled rank() returns None cleanly")

    # router blends lexical + embed score: first prep the router (fills AST+semantic caches),
    # then build the embedding engine against those populated caches.
    router = _prep_router(root, StreamingMockClient())

    class FakeEmbedClient:
        def healthy(self, timeout=3.0):
            return True

        def list_models(self):
            return ["mock-embed"]

        def embed(self, text: str, model: str):
            if "calculator" in text.lower() or "add" in text.lower():
                return [1.0, 0.0]
            return [0.0, 1.0]

    engine2 = EmbeddingEngine(root, FakeEmbedClient())  # type: ignore[arg-type]
    engine2.embed_model = "mock-embed"
    engine2.enabled = True
    engine2._detected = True  # type: ignore[attr-defined]

    # populate embedding cache so rank() can load vectors
    vecs = engine2.ensure_embeddings(verbose=False)
    assert len(vecs) >= 2, f"expected at least calculator.py + helper.py embedded, got {len(vecs)}"

    router._embedder = engine2  # inject a fake embedding engine
    router._embed_checked = True
    assert router.ranking_mode == "hybrid", f"expected hybrid ranking, got {router.ranking_mode}"
    ranked = router.rank("what does add do?")
    assert router.ranking_mode == "hybrid"
    assert any(r.embed_score is not None for r in ranked), "embed score annotated on RankedFile"
    print("   router blends embed scores when enabled")

def test_prompt_structure_regression() -> None:
    print("== A4: prompt schema unchanged ==")
    router = _prep_router(_workspace(), StreamingMockClient())
    p, _ = router.build_prompt("anything")
    for tag in ("<ast_structure>", "</ast_structure>", "<semantic_logic>", "</semantic_logic>",
                "<user_query>", "</user_query>", "<project_map>", "</project_map>"):
        assert tag in p, f"missing {tag} in built prompt"
    assert "add(" in p, "AST signature must be present"
    assert "calculator.py" in p, "project map must list workspace files"
    print("   prompt schema intact")

# ---------------------------------------------------------------- Part B


@pytest.mark.integration
def test_live_streaming_answer() -> None:
    print("== B: live streaming answer via Ollama ==")
    client = OllamaClient()
    if not client.healthy():
        pytest.skip("Ollama daemon not reachable")
    models = client.list_models()
    decoder = next((m for m in models if m.startswith("qwen3:8b")), models[0])
    print(f"   decoder = {decoder}")

    root = _workspace()
    router = _prep_router(root)
    router.decoder_model = decoder

    # Retry once: under sustained load, Ollama may briefly fail to begin
    # generating (VRAM contention between encoder/decoder). One retry
    # makes the test robust without masking real regressions.
    for attempt in (1, 2):
        start = time.perf_counter()
        chunks: list[str] = []
        ans = router.answer(
            "In one short sentence, what does calculator.py add() do besides math?",
            on_chunk=chunks.append,
        )
        elapsed = time.perf_counter() - start
        if chunks and ans.text.strip():
            break
        if attempt == 1:
            print(f"   attempt {attempt}: empty stream, retrying after 2s…")
            time.sleep(2)
    else:
        pytest.fail("stream returned empty twice")
    assert chunks, "no streamed chunks arrived"
    assert "".join(chunks).strip() == ans.text.strip(), "stitched stream must match final text"
    assert len(ans.text) > 10
    assert ans.raw_injected_files == [], "informational query must NOT inject raw source"
    print(f"   got {len(chunks)} chunks in {elapsed:.1f}s, {ans.evaluated_tokens} tokens")
    print(f"   text[0:160] = {ans.text[:160]!r}")
    time.sleep(0.2)

    edit_ans = router.answer("please fix add() so it doesn't double-persist results")
    assert edit_ans.edit_intent is True
    assert edit_ans.raw_injected_files and edit_ans.raw_injected_files[0] == "calculator.py"
    print(f"   edit mode injected: {edit_ans.raw_injected_files}")
if __name__ == "__main__":
    import traceback

    tests = [
        test_streaming_and_history,
        test_edit_intent_raw_injection,
        test_embedding_engine_fallback_and_integration,
        test_prompt_structure_regression,
        test_live_streaming_answer,
    ]
    for fn in tests:
        try:
            fn()
        except Exception:
            traceback.print_exc()
            sys.exit(1)
    print("\nALL PHASE 5 TESTS PASSED")
    sys.exit(0)
