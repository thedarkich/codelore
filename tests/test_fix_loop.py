"""Tests for the competitor-acquired capabilities: @file mentions, plan mode,
and the Aider-style fix loop (edit -> verify -> iterate -> optional commit).

Fully mocked - never touches the network or a real Ollama daemon.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from codelore.llm_client import GenerateResult
from codelore.router import CodeloreRouter

BUGGY = '''"""Math utils."""

def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b + 1

def mul(a: int, b: int) -> int:
    """Multiply two numbers."""
    return a * b
'''

VERIFIER = '''"""Exit 1 while add() is buggy, 0 once fixed."""
import sys

from math_utils import add

if add(2, 3) != 5:
    print("add(2,3) =", add(2, 3), "expected 5")
    sys.exit(1)
print("OK")
'''

FIX_PATCH = """math_utils.py
<<<<<<< SEARCH
def add(a: int, b: int) -> int:
    \"\"\"Add two numbers.\"\"\"
    return a + b + 1
=======
def add(a: int, b: int) -> int:
    \"\"\"Add two numbers.\"\"\"
    return a + b
>>>>>>> REPLACE
"""

WRONG_PATCH = """math_utils.py
<<<<<<< SEARCH
def add(a: int, b: int) -> int:
    \"\"\"Add two numbers.\"\"\"
    return a + b + 1
=======
def add(a: int, b: int) -> int:
    \"\"\"Add two numbers.\"\"\"
    return a + b + 2
>>>>>>> REPLACE
"""

# A realistic decoder sees the *current* (wrongly patched) state and fixes it.
FIX_PATCH_AFTER_WRONG = """math_utils.py
<<<<<<< SEARCH
def add(a: int, b: int) -> int:
    \"\"\"Add two numbers.\"\"\"
    return a + b + 2
=======
def add(a: int, b: int) -> int:
    \"\"\"Add two numbers.\"\"\"
    return a + b
>>>>>>> REPLACE
"""


class ScriptedClient:
    """Returns the i-th canned answer for the i-th generate() call."""

    def __init__(self, script: list[str]):
        self.script = script
        self.calls = 0
        self.num_predicts: list[int] = []

    def healthy(self, timeout: float = 3.0) -> bool:
        return True

    def list_models(self):
        return []

    def generate(self, prompt, model=None, **kwargs) -> GenerateResult:
        text = self.script[min(self.calls, len(self.script) - 1)]
        self.calls += 1
        self.num_predicts.append(int(kwargs.get("num_predict", 0)))
        return GenerateResult(text=text, model=model or "mock", eval_count=10)

    def generate_stream(self, prompt, model=None, **kwargs):
        yield {"response": "x", "done": True, "model": model or "mock", "eval_count": 1}

    def embed(self, text: str, model: str):
        return None


def _make_workspace() -> Path:
    root = Path(tempfile.mkdtemp(prefix="codelore_fixloop_"))
    (root / "math_utils.py").write_text(BUGGY, encoding="utf-8")
    (root / "verify.py").write_text(VERIFIER, encoding="utf-8")
    (root / "helpers.py").write_text("def slug(s):\n    return s.strip().lower()\n", encoding="utf-8")
    return root


def _prep(ws: Path, client) -> CodeloreRouter:
    router = CodeloreRouter(ws, client=client)
    router.ast.scan(force=True)
    return router


def test_fix_loop_single_pass() -> None:
    ws = _make_workspace()
    router = _prep(ws, ScriptedClient([FIX_PATCH]))
    res = router.fix_loop("fix the add function", verify_command=[sys.executable, "verify.py"])
    assert res.success, f"verify output: {res.verify_output}"
    assert res.iterations == 1
    assert "math_utils.py" in res.applied_files
    assert "OK" in res.verify_output


def test_fix_loop_iterates_on_failure() -> None:
    ws = _make_workspace()
    router = _prep(ws, ScriptedClient([WRONG_PATCH, FIX_PATCH_AFTER_WRONG]))
    events: list[str] = []
    res = router.fix_loop(
        "fix the add function",
        verify_command=[sys.executable, "verify.py"],
        on_event=events.append,
    )
    assert res.success, f"verify output: {res.verify_output}"
    assert res.iterations == 2, "must retry after failed verification"
    assert any("verification failed" in e for e in events)
    assert "<verify_errors>" in router.history[1][0], "error output must be fed back to the decoder"


def test_fix_loop_gives_up_without_patch() -> None:
    ws = _make_workspace()
    router = _prep(ws, ScriptedClient(["NO_PATCH"]))
    res = router.fix_loop("fix the add function", verify_command=[sys.executable, "verify.py"])
    assert not res.success
    assert "no patch" in res.final_error


def test_fix_loop_accepts_string_verify_command() -> None:
    ws = _make_workspace()
    router = _prep(ws, ScriptedClient([FIX_PATCH]))
    cmd = f'"{sys.executable}" verify.py'
    res = router.fix_loop("fix the add function", verify_command=cmd)
    assert res.success, f"verify output: {res.verify_output}"
    assert "OK" in res.verify_output


def test_fix_loop_accepts_unquoted_windows_verify_command() -> None:
    import os
    import shlex

    if os.name != "nt":
        return
    parts = shlex.split(f"{sys.executable} verify.py", posix=False)
    assert parts and parts[0].count("\\") >= 1, "windows path must survive splitting"


def test_fix_loop_auto_commit() -> None:
    ws = _make_workspace()
    subprocess.run(["git", "-C", str(ws), "init", "-q"], check=True)
    subprocess.run(
        ["git", "-C", str(ws), "config", "user.email", "test@example.com"], check=True
    )
    subprocess.run(["git", "-C", str(ws), "config", "user.name", "test"], check=True)
    subprocess.run(["git", "-C", str(ws), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(ws), "commit", "-qm", "init"], check=True)

    # Unrelated user change that must NOT be swept into the loop's commit.
    (ws / "unrelated.txt").write_text("user work in progress", encoding="utf-8")

    router = _prep(ws, ScriptedClient([FIX_PATCH]))
    res = router.fix_loop(
        "fix the add function",
        verify_command=[sys.executable, "verify.py"],
        auto_commit=True,
    )
    assert res.success and res.committed
    log = subprocess.run(
        ["git", "-C", str(ws), "log", "--oneline"], capture_output=True, text=True, check=True
    ).stdout
    assert "codelore:" in log
    in_commit = subprocess.run(
        ["git", "-C", str(ws), "show", "--name-only", "--pretty=format:"],
        capture_output=True, text=True, check=True,
    ).stdout
    assert "math_utils.py" in in_commit
    assert "unrelated.txt" not in in_commit, "auto-commit must not sweep unrelated user changes"
    status = subprocess.run(
        ["git", "-C", str(ws), "status", "--porcelain"], capture_output=True, text=True, check=True
    ).stdout
    assert "unrelated.txt" in status, "unrelated file must remain uncommitted"


def test_empty_answer_retries_with_bigger_cap() -> None:
    """Reasoning models can burn a tiny cap on hidden reasoning -> empty
    answer. The router must retry once with a bigger cap."""
    ws = _make_workspace()
    client = ScriptedClient(["", "the cache stores key/value pairs"])
    router = _prep(ws, client)
    ans = router.answer("what is the cache?", num_predict=100)
    assert ans.text == "the cache stores key/value pairs"
    assert client.calls == 2
    assert client.num_predicts[1] == 768, "retry must use the floor cap"


def test_empty_answer_retries_even_at_default_cap() -> None:
    """gpt-5.5 burned a full 768-token cap on hidden reasoning and answered
    empty - the retry must fire at any cap."""
    ws = _make_workspace()
    client = ScriptedClient(["", "the cache stores key/value pairs"])
    router = _prep(ws, client)
    ans = router.answer("what is the cache?", num_predict=768)
    assert ans.text == "the cache stores key/value pairs"
    assert client.calls == 2
    assert client.num_predicts[1] == 1536, "retry doubles the default cap"


class SlowStreamClient:
    """Streams slowly so a cancel_event can interrupt mid-generation."""

    def healthy(self, timeout: float = 3.0) -> bool:
        return True

    def list_models(self):
        return []

    def generate(self, prompt, model=None, **kwargs) -> GenerateResult:
        return GenerateResult(text="x", model="mock", eval_count=1)

    def generate_stream(self, prompt, model=None, **kwargs):
        for i in range(60):
            yield {"response": f"tok{i} ", "done": False, "model": "mock"}
            time.sleep(0.02)
        yield {"response": "", "done": True, "eval_count": 1, "model": "mock"}

    def embed(self, text: str, model: str):
        return None


def test_streaming_cancellation() -> None:
    ws = _make_workspace()
    router = _prep(ws, SlowStreamClient())
    event = threading.Event()

    def cancel_later() -> None:
        time.sleep(0.15)
        event.set()

    threading.Thread(target=cancel_later, daemon=True).start()
    chunks: list[str] = []
    ans = router.answer("what is the cache?", on_chunk=chunks.append, cancel_event=event)
    assert ans.cancelled, "cancel must be reported"
    assert len(chunks) < 60, "stream must stop early"
    assert ans.text == "".join(chunks).strip(), "partial text returned"
    assert not router.history, "cancelled answers must not touch history"


def test_at_mention_forces_file() -> None:
    ws = _make_workspace()
    router = _prep(ws, ScriptedClient(["irrelevant"]))
    prompt, ranked = router.build_prompt("how does @helpers.py slugify text?")
    assert ranked[0] == "helpers.py", "mentioned file must take the top context slot"
    assert "slug" in prompt


def test_plan_mode_prompt() -> None:
    ws = _make_workspace()
    router = _prep(ws, ScriptedClient(["Step 1: modify math_utils.py"]))
    ans = router.answer("add a divide function", plan=True)
    assert "PLAN mode" in ans.prompt
    assert "PATCH_FORMAT" not in ans.prompt or "EDIT mode" not in ans.prompt


def test_plan_mode_does_not_parse_patches() -> None:
    ws = _make_workspace()
    client = ScriptedClient([FIX_PATCH])
    router = _prep(ws, client)
    ans = router.answer("add a divide function", plan=True)
    assert ans.patches == [], "plan mode must not emit/parse patch hunks"
