"""Phase 1 (AST Engine) — parsing, caching, invalidation.

Pure-stdlib smoke test, no network. Originally standalone; wrapped for pytest.
"""
from __future__ import annotations

import tempfile
import time
from pathlib import Path

from codelore.ast_engine import CACHE_DIR_NAME, ASTEngine, extract_skeleton

SAMPLE_A = '''"""Sample module doc."""
import os
from pathlib import Path as P

MAX_WORKERS = 4
debug_flag = True
_config: dict = {}

def greet(name: str, punct: str = "!") -> str:
    return f"Hello {name}{punct}"

async def fetch(url: str) -> bytes:
    ...

class Base: ...

class Worker(Base):
    """Worker class doc."""
    def __init__(self, wid: int):
        self.wid = wid
    async def run(self, task: str = "default") -> None:
        pass
'''

SAMPLE_BROKEN = "def broken(:\n"

def _build_workspace() -> Path:
    root = Path(tempfile.mkdtemp(prefix="codelore_p1_"))
    (root / "src").mkdir()
    (root / "src" / "a.py").write_text(SAMPLE_A, encoding="utf-8")
    (root / "src" / "pkg").mkdir()
    (root / "src" / "pkg" / "b.py").write_text("x = 1\n", encoding="utf-8")
    (root / "broken.py").write_text(SAMPLE_BROKEN, encoding="utf-8")
    (root / "__pycache__").mkdir()
    (root / "__pycache__" / "c.py").write_text("y = 2\n", encoding="utf-8")
    return root

class TestASTEngine:
    def test_full_scan_and_skeleton(self):
        root = _build_workspace()
        engine = ASTEngine(root)

        r1 = engine.scan()
        assert (root / CACHE_DIR_NAME / "ast_cache.json").is_file()
        assert r1.parsed == 2
        assert r1.errors == 1
        assert r1.cached == 0

        skel = engine.get_skeleton("src/a.py")
        assert skel is not None
        imp_modules = [i["module"] for i in skel["imports"]]
        assert "os" in imp_modules and "pathlib" in imp_modules
        fnames = [f["name"] for f in skel["functions"]]
        assert fnames == ["greet", "fetch"]
        assert skel["functions"][1]["type"] == "async_function"
        cnames = [c["name"] for c in skel["classes"]]
        assert cnames == ["Base", "Worker"]
        worker = skel["classes"][1]
        assert worker["doc"] == "Worker class doc."
        mnames = [m["name"] for m in worker["methods"]]
        assert mnames == ["__init__", "run"]
        assert worker["methods"][1]["type"] == "async_method"
        vnames = [v["name"] for v in skel["variables"]]
        assert vnames == ["MAX_WORKERS", "debug_flag", "_config"]

        broken = engine.get_skeleton("broken.py")
        assert broken and broken["parse_error"]

    def test_cache_hit_path(self):
        root = _build_workspace()
        engine = ASTEngine(root)
        engine.scan()

        t0 = time.perf_counter()
        r2 = engine.scan()
        elapsed_ms = (time.perf_counter() - t0) * 1000
        assert r2.parsed == 0
        assert r2.cached == 3
        broken2 = engine.get_skeleton("broken.py")
        assert broken2 and broken2["parse_error"]
        # cached pass must be fast: generous bound for CI machines
        assert elapsed_ms < 500, f"cache rescan too slow: {elapsed_ms:.1f} ms"

    def test_modification_triggers_reparse(self):
        root = _build_workspace()
        engine = ASTEngine(root)
        engine.scan()

        time.sleep(0.01)
        (root / "src" / "pkg" / "b.py").write_text("x = 2\ny = 3\n", encoding="utf-8")
        r3 = engine.scan()
        assert r3.parsed == 1
        assert r3.cached == 2

    def test_force_rescan_ignores_cache(self):
        root = _build_workspace()
        engine = ASTEngine(root)
        engine.scan()

        r4 = engine.scan(force=True)
        assert r4.cached == 0
        assert r4.parsed == 2
        assert r4.errors == 1

    def test_signature_annotation_rendering(self):
        sk = extract_skeleton(
            "def f(a: int, b: str = 'x') -> str: ...\n", "t.py", "h", 0, 0
        )
        sig = sk["functions"][0]["signature"]
        assert "a: int" in sig and "-> str" in sig
