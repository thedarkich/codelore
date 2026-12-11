"""Safe patch parsing and application for edit-intent decoder output.

Format (aider-inspired, marker-based):

    path/to/file.py
    <<<<<<< SEARCH
    [exact lines to replace]
    =======
    [replacement lines]
    >>>>>>> REPLACE

Multiple hunks per file and multiple files per answer are supported. An
empty SEARCH section means "append to file" (or create it if it doesn't
exist); a file-path line followed by ``=======`` only means full overwrite
and is treated as a search-empty hunk for simplicity.

Application strategy per hunk, in order:
  1. exact match
  2. line-normalized match (strip trailing whitespace, unify indentation)
  3. fuzzy match via difflib.SequenceMatcher on a sliding window (threshold)

The patch is rejected wholesale if any hunk fails - we never apply a subset.
Nothing is written until every hunk has been located successfully.
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field
from pathlib import Path

from .ast_engine import LANGUAGE_EXTENSIONS

SEARCH_MARKER = "<<<<<<< SEARCH"
DIVIDER_MARKER = "======="
REPLACE_MARKER = ">>>>>>> REPLACE"
FUZZY_THRESHOLD = 0.85

_FENCE_RE = re.compile(r"```(?:[a-zA-Z0-9_-]*)\r?\n")


@dataclass
class Hunk:
    """One SEARCH/REPLACE pair for a single file."""

    search: str
    replace: str


@dataclass
class FilePatch:
    """All hunks targeting one workspace-relative file."""

    relpath: str
    hunks: list[Hunk] = field(default_factory=list)


@dataclass
class ApplyResult:
    """Outcome of applying a patch set to the workspace."""

    ok: bool
    applied: list[str] = field(default_factory=list)      # files written
    failed: list[tuple[str, str]] = field(default_factory=list)  # (file, reason)
    details: str = ""


def _strip_code_fences(text: str) -> str:
    """Remove markdown fences the decoder insists on adding anyway."""
    out: list[str] = []
    skip_next_after_open = False
    for line in text.splitlines(keepends=True):
        stripped = line.rstrip("\r\n")
        if not skip_next_after_open and _FENCE_RE.match(stripped + "\n"):
            skip_next_after_open = True
            continue
        if skip_next_after_open and stripped == "```":
            skip_next_after_open = False
            continue
        out.append(line)
    return "".join(out)


def parse_patch(text: str) -> list[FilePatch]:
    """Extract FilePatch structs from decoder output. Silent if none found."""
    cleaned = _strip_code_fences(text)
    lines = cleaned.splitlines()
    # Group hunks per preceding path line.
    paths: dict[str, FilePatch] = {}
    order: list[str] = []
    current_path: str | None = None
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if _looks_like_path(stripped) and i + 1 < len(lines) \
                and lines[i + 1].strip() == SEARCH_MARKER:
            # Tentative path; only "commit" to it if followed by a search marker.
            current_path = stripped.replace("\\", "/")
            if current_path not in paths:
                paths[current_path] = FilePatch(relpath=current_path)
                order.append(current_path)
            i += 1
            continue
        if stripped == SEARCH_MARKER and current_path is not None:
            search_lines: list[str] = []
            replace_lines: list[str] = []
            j = i + 1
            while j < len(lines) and lines[j].strip() != DIVIDER_MARKER:
                search_lines.append(lines[j])
                j += 1
            if j >= len(lines):
                return [paths[p] for p in order]  # incomplete hunk - bail
            j += 1  # skip divider
            while j < len(lines) and lines[j].strip() != REPLACE_MARKER:
                replace_lines.append(lines[j])
                j += 1
            if j >= len(lines):
                return [paths[p] for p in order]
            j += 1  # skip replace marker
            paths[current_path].hunks.append(
                Hunk(search="\n".join(search_lines), replace="\n".join(replace_lines))
            )
            i = j
            continue
        i += 1
    return [paths[p] for p in order]


_PATCH_FILE_EXTS: tuple[str, ...] = tuple(
    sorted(
        set(LANGUAGE_EXTENSIONS)
        | {".md", ".txt", ".toml", ".yaml", ".yml", ".cfg", ".ini", ".xml", ".html", ".css", ".scss"}
    )
)


def _looks_like_path(s: str) -> bool:
    if not s or " " in s or s.startswith("<"):
        return False
    if "/" in s or "\\" in s:
        return True
    return s.lower().endswith(_PATCH_FILE_EXTS)


def _normalize_lines(text: str) -> list[str]:
    return [ln.rstrip() for ln in text.splitlines()]


def _detect_eol(path: Path) -> str:
    """Preserve the file's dominant line ending (Windows repos are CRLF)."""
    try:
        head = path.read_bytes()[:16384]
    except OSError:
        return "\n"
    return "\r\n" if b"\r\n" in head else "\n"


def _find_exact(haystack: list[str], needle: list[str]) -> int | None:
    if len(needle) > len(haystack):
        return None
    for start in range(len(haystack) - len(needle) + 1):
        if haystack[start : start + len(needle)] == needle:
            return start
    return None


def _find_fuzzy_span(
    haystack: list[str], needle: list[str], threshold: float = FUZZY_THRESHOLD
) -> tuple[int, int, float] | None:
    """Best alignment returning ``(start, window_len, ratio)``.

    Expands window by ``+1/+2/-1`` lines to tolerate off-by-one fence placement
    from a model, and returns the exact matched ``window_len`` so callers never
    drop or duplicate surrounding lines when replacing.
    """
    if not needle:
        return None
    best: tuple[int, int, float] | None = None
    n = len(needle)
    for window in (n, n + 1, n + 2, max(1, n - 1)):
        if window > len(haystack):
            continue
        for start in range(len(haystack) - window + 1):
            ratio = difflib.SequenceMatcher(
                None, haystack[start : start + window], needle
            ).ratio()
            if ratio >= threshold and (best is None or ratio > best[2]):
                best = (start, window, ratio)
        if best is not None and best[2] >= 0.97:
            break
    return best


def _find_fuzzy(
    haystack: list[str], needle: list[str], threshold: float = FUZZY_THRESHOLD
) -> tuple[int, float] | None:
    """Best alignment by SequenceMatcher over a sliding window (backwards-compat API)."""
    span = _find_fuzzy_span(haystack, needle, threshold=threshold)
    if span is None:
        return None
    return (span[0], span[2])


def _apply_hunk(
    lines: list[str], hunk: Hunk, relpath: str
) -> tuple[list[str] | None, str | None]:
    """Return (new_lines, error). new_lines is None on failure."""
    if not hunk.search.strip():
        # Append-mode hunk.
        return lines + _normalize_lines(hunk.replace), None
    search_lines = _normalize_lines(hunk.search)
    replace_lines = _normalize_lines(hunk.replace)

    idx = _find_exact(lines, search_lines)
    if idx is not None:
        return lines[:idx] + replace_lines + lines[idx + len(search_lines) :], None

    fuzzy = _find_fuzzy_span(lines, search_lines)
    if fuzzy is not None:
        idx, window, _ratio = fuzzy
        return (
            lines[:idx] + replace_lines + lines[idx + window :],
            None,
        )
    return None, f"no match (>= {FUZZY_THRESHOLD:.0%} similarity) in {relpath}"


def apply_patch(workspace: Path | str, patches: list[FilePatch], dry_run: bool = False) -> ApplyResult:
    """Apply all hunks for all files. Atomic per patch set: if any hunk fails,
    nothing is written and the result reports the failure reason."""
    if not patches:
        return ApplyResult(ok=False, failed=[("", "no patches parsed")])

    workspace = Path(workspace)
    planned: dict[str, list[str]] = {}  # relpath -> new lines
    failures: list[tuple[str, str]] = []
    for fp in patches:
        target = (workspace / fp.relpath).resolve()
        # Guard: never escape the workspace.
        try:
            target.relative_to(workspace.resolve())
        except ValueError:
            failures.append((fp.relpath, "path escapes workspace"))
            continue
        if target.is_file():
            try:
                lines = _normalize_lines(target.read_text(encoding="utf-8", errors="replace"))
            except OSError as exc:
                failures.append((fp.relpath, f"read error: {exc}"))
                continue
        else:
            lines = []
        for hunk in fp.hunks:
            new_lines, err = _apply_hunk(lines, hunk, fp.relpath)
            if err is not None:
                failures.append((fp.relpath, err))
                break
            assert new_lines is not None
            lines = new_lines
        else:
            planned[fp.relpath] = lines

    if failures:
        return ApplyResult(ok=False, failed=failures)

    if dry_run:
        return ApplyResult(ok=True, applied=list(planned), details="dry run - nothing written")

    written: list[str] = []
    for relpath, lines in planned.items():
        target = (workspace / relpath).resolve()
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            eol = _detect_eol(target)
            target.write_text(
                eol.join(lines) + eol, encoding="utf-8", newline=""
            )
            written.append(relpath)
        except OSError as exc:
            return ApplyResult(ok=False, applied=written,
                               failed=[(relpath, f"write error: {exc}")])
    return ApplyResult(ok=True, applied=written)


PATCH_FORMAT_INSTRUCTION = """You are in EDIT mode. When changing code, output ONLY patch hunks exactly in this format (no other text, no explanation):

path/to/file.py
<<<<<<< SEARCH
[verbatim lines from the file to replace]
=======
[the new lines]
>>>>>>> REPLACE

Rules:
- copy SEARCH text character-for-character from the raw_source above (whitespace included)
- one hunk per change; repeat blocks for multiple changes / files
- to add to an empty file or create a new file, use an empty SEARCH block
- if the change cannot be expressed as patches, respond with the single line: NO_PATCH
"""
