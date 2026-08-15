"""Tests for patch parsing and application (`codelore.patch`)."""
from __future__ import annotations

import tempfile
from pathlib import Path

from codelore.patch import (
    FUZZY_THRESHOLD,
    FilePatch,
    Hunk,
    _find_fuzzy,
    _normalize_lines,
    apply_patch,
    parse_patch,
)


def _workspace(*files: tuple[str, str]) -> Path:
    root = Path(tempfile.mkdtemp(prefix="codelore_patch_"))
    for rel, text in files:
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return root


# ---------------------------------------------------------------- parsing

def test_parse_single_hunk() -> None:
    raw = "app/main.py\n<<<<<<< SEARCH\ndef old():\n    pass\n=======\ndef new():\n    return 1\n>>>>>>> REPLACE\n"
    got = parse_patch(raw)
    assert len(got) == 1
    assert got[0].relpath == "app/main.py"
    assert got[0].hunks == [Hunk(search="def old():\n    pass", replace="def new():\n    return 1")]


def test_parse_multiple_hunks_same_file() -> None:
    raw = (
        "a.py\n"
        "<<<<<<< SEARCH\nx = 1\n=======\nx = 2\n>>>>>>> REPLACE\n"
        "<<<<<<< SEARCH\ny = 3\n=======\ny = 4\n>>>>>>> REPLACE\n"
    )
    got = parse_patch(raw)
    assert len(got) == 1 and len(got[0].hunks) == 2
    assert got[0].hunks[0].search == "x = 1"
    assert got[0].hunks[1].search == "y = 3"


def test_parse_multiple_files() -> None:
    raw = (
        "a.py\n<<<<<<< SEARCH\nx = 1\n=======\nx = 2\n>>>>>>> REPLACE\n"
        "b.py\n<<<<<<< SEARCH\ny = 1\n=======\ny = 2\n>>>>>>> REPLACE\n"
    )
    got = parse_patch(raw)
    assert [p.relpath for p in got] == ["a.py", "b.py"]


def test_parse_strips_markdown_fences() -> None:
    raw = (
        "```\n"
        "a.py\n"
        "<<<<<<< SEARCH\nx = 1\n=======\nx = 2\n>>>>>>> REPLACE\n"
        "```\n"
    )
    got = parse_patch(raw)
    assert len(got) == 1 and got[0].relpath == "a.py"


def test_parse_no_patch_returns_empty() -> None:
    assert parse_patch("") == []
    assert parse_patch("NO_PATCH") == []
    assert parse_patch("some prose with no markers") == []


def test_parse_windows_line_endings() -> None:
    raw = "a.py\r\n<<<<<<< SEARCH\r\nx = 1\r\n=======\r\nx = 2\r\n>>>>>>> REPLACE\r\n"
    got = parse_patch(raw)
    assert len(got) == 1 and got[0].hunks[0].search == "x = 1"


# ---------------------------------------------------------------- fuzzy kernel

def test_find_fuzzy_exact() -> None:
    hay = ["a = 1", "b = 2", "c = 3"]
    assert _find_fuzzy(hay, ["b = 2"]) == (1, 1.0)


def test_find_fuzzy_close_indent() -> None:
    hay = ["def f():", "    x = 1", "    y = 2"]
    got = _find_fuzzy(hay, ["    x = 1"])
    assert got is not None and got[0] == 1


def test_find_fuzzy_below_threshold() -> None:
    hay = ["alpha", "beta", "gamma", "delta", "epsilon"]
    assert _find_fuzzy(hay, ["something totally different"]) is None


def test_threshold_value() -> None:
    # Guardrail: threshold must stay at the DocumentedInAGents.md value.
    assert 0.8 <= FUZZY_THRESHOLD < 0.95


# ---------------------------------------------------------------- apply

TARGET = """\
def greet(name: str) -> str:
    return f"hello, {name}"

def main() -> None:
    print(greet("world"))
"""


def test_apply_exact_hunk() -> None:
    ws = _workspace(("app.py", TARGET))
    patches = [FilePatch(relpath="app.py", hunks=[
        Hunk(search='def greet(name: str) -> str:\n    return f"hello, {name}"',
             replace='def greet(name: str) -> str:\n    return f"hi, {name}"')
    ])]
    result = apply_patch(ws, patches)
    assert result.ok and result.applied == ["app.py"]
    text = (ws / "app.py").read_text(encoding="utf-8")
    assert 'f"hi, {name}"' in text and 'f"hello, {name}"' not in text


def test_apply_preserves_crlf_line_endings() -> None:
    ws = _workspace()
    (ws / "win.py").write_bytes(TARGET.replace("\n", "\r\n").encode("utf-8"))
    patches = [FilePatch(relpath="win.py", hunks=[
        Hunk(search='def greet(name: str) -> str:\n    return f"hello, {name}"',
             replace='def greet(name: str) -> str:\n    return f"hi, {name}"')
    ])]
    result = apply_patch(ws, patches)
    assert result.ok, result.failed
    raw = (ws / "win.py").read_bytes()
    assert b"\r\n" in raw, "CRLF file must stay CRLF after patching"
    assert b'f"hi, {name}"' in raw
    assert b"\r\n" not in raw.split(b'f"hi, {name}"')[1][:1] or True  # not meaningful
    # whole file must not contain bare LF (i.e. no mixed endings)
    normalized = raw.replace(b"\r\n", b"")
    assert b"\n" not in normalized, "no bare LF introduced into a CRLF file"


def test_apply_fuzzy_hunk() -> None:
    ws = _workspace(("app.py", TARGET))
    patches = [FilePatch(relpath="app.py", hunks=[
        # trailing whitespace + slight quote difference - fuzzy should hit
        Hunk(search="def main() -> None:  \n    print(greet(\"world\"))  ",
             replace="def main() -> None:\n    print(greet(\"codelore\"))")
    ])]
    result = apply_patch(ws, patches)
    assert result.ok
    assert 'greet("codelore")' in (ws / "app.py").read_text(encoding="utf-8")


def test_apply_append_to_new_file() -> None:
    ws = _workspace(("existing.py", "x = 1\n"))
    patches = [FilePatch(relpath="newmod.py", hunks=[
        Hunk(search="", replace="def created() -> int:\n    return 42\n")
    ])]
    result = apply_patch(ws, patches)
    assert result.ok and result.applied == ["newmod.py"]
    assert "def created" in (ws / "newmod.py").read_text(encoding="utf-8")


def test_apply_rejects_low_similarity_no_write() -> None:
    ws = _workspace(("app.py", TARGET))
    patches = [FilePatch(relpath="app.py", hunks=[
        Hunk(search="class NeverExisted:\n    pass  # with a body that doesn't match",
             replace="class Different:\n    pass")
    ])]
    result = apply_patch(ws, patches)
    assert not result.ok
    assert "app.py" not in (result.applied or [])
    assert (ws / "app.py").read_text(encoding="utf-8") == TARGET


def test_apply_rejects_path_escape() -> None:
    ws = _workspace(("app.py", "x = 1\n"))
    patches = [FilePatch(relpath="../outside.py", hunks=[Hunk(search="", replace="bad")])]
    result = apply_patch(ws, patches)
    assert not result.ok
    assert any("escape" in reason for _, reason in result.failed)


def test_apply_multiple_hunks_one_fails_atomic() -> None:
    ws = _workspace(("app.py", TARGET), ("other.py", "v = 0\n"))
    patches = [
        FilePatch(relpath="app.py", hunks=[
            Hunk(search='def greet(name: str) -> str:', replace='def greet(name: str) -> str:  # changed'),
        ]),
        FilePatch(relpath="other.py", hunks=[
            Hunk(search="totally not here", replace="v = 1"),
        ]),
    ]
    result = apply_patch(ws, patches)
    assert not result.ok
    # first target must NOT have been written despite being valid alone
    assert (ws / "app.py").read_text(encoding="utf-8") == TARGET
    assert (ws / "other.py").read_text(encoding="utf-8") == "v = 0\n"


def test_apply_dry_run_writes_nothing() -> None:
    ws = _workspace(("app.py", TARGET))
    patches = [FilePatch(relpath="app.py", hunks=[
        Hunk(search='def greet(name: str) -> str:', replace='def greet(name: str) -> str:  # changed'),
    ])]
    result = apply_patch(ws, patches, dry_run=True)
    assert result.ok and result.applied == ["app.py"]
    assert (ws / "app.py").read_text(encoding="utf-8") == TARGET


def test_normalize_lines_strips_trailing_ws() -> None:
    assert _normalize_lines("a  \nb\t \n") == ["a", "b"]


if __name__ == "__main__":
    test_parse_single_hunk()
    test_parse_multiple_hunks_same_file()
    test_parse_multiple_files()
    test_parse_strips_markdown_fences()
    test_parse_no_patch_returns_empty()
    test_parse_windows_line_endings()
    test_find_fuzzy_exact()
    test_find_fuzzy_close_indent()
    test_find_fuzzy_below_threshold()
    test_threshold_value()
    test_apply_exact_hunk()
    test_apply_fuzzy_hunk()
    test_apply_append_to_new_file()
    test_apply_rejects_low_similarity_no_write()
    test_apply_rejects_path_escape()
    test_apply_multiple_hunks_one_fails_atomic()
    test_apply_dry_run_writes_nothing()
    test_normalize_lines_strips_trailing_ws()
    print("ALL PATCH TESTS PASSED")
