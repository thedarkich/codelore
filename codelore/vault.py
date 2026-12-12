"""Shared Git-tracked Human <-> AI Lore Vault (``.codelore/notes/`` & ``.codelore/bookmarks.json``).

Stores one clean Markdown file per annotated source file under
``.codelore/notes/<relpath>.md`` with YAML frontmatter (``path``, ``source_sha``,
``updated_at``) so architectural invariants are committed, diffed, and reviewed
alongside code in Git.

Automatically migrates legacy ``.codelore_cache/vault.json`` entries on first load
and tracks source-file fingerprints for deterministic stale-lore detection.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

LORE_DIR_REL = Path(".codelore")
NOTES_DIR_REL = LORE_DIR_REL / "notes"
BOOKMARKS_REL = LORE_DIR_REL / "bookmarks.json"
LEGACY_VAULT_REL = Path(".codelore_cache") / "vault.json"
# Kept for backwards compatibility with callers importing VAULT_REL
VAULT_REL = LEGACY_VAULT_REL


def _normalize_relpath(relpath: str) -> str:
    norm = relpath.strip().replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    norm = norm.lstrip("/")
    if not norm or "\x00" in norm:
        raise ValueError("path is required")
    parts = [p for p in norm.split("/") if p]
    if not parts or any(p in (".", "..") for p in parts):
        raise ValueError(f"invalid workspace path: {relpath!r}")
    return "/".join(parts)


def _notes_root(workspace: str | Path) -> Path:
    return Path(workspace).resolve() / NOTES_DIR_REL


def _bookmarks_path(workspace: str | Path) -> Path:
    return Path(workspace).resolve() / BOOKMARKS_REL


def _legacy_vault_path(workspace: str | Path) -> Path:
    return Path(workspace).resolve() / LEGACY_VAULT_REL


def _note_file_path(workspace: str | Path, relpath: str) -> Path:
    norm = _normalize_relpath(relpath)
    root = _notes_root(workspace).resolve()
    target = (root / f"{norm}.md").resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"lore path escapes .codelore/notes: {relpath!r}") from exc
    return target


def _source_fingerprint(workspace: str | Path, relpath: str) -> str:
    """Return a 16-char SHA-256 fingerprint of the target source file, or '' if missing."""
    ws = Path(workspace).resolve()
    try:
        norm = _normalize_relpath(relpath)
    except ValueError:
        return ""
    target = (ws / norm).resolve()
    try:
        target.relative_to(ws)
    except ValueError:
        return ""
    if not target.is_file():
        return ""
    try:
        return hashlib.sha256(target.read_bytes()).hexdigest()[:16]
    except OSError:
        return ""


def _parse_frontmatter(raw: str) -> tuple[dict[str, str], str]:
    """Parse optional YAML frontmatter header from a Markdown Lore Note."""
    text = raw.lstrip("\ufeff")
    if not text.startswith("---\n") and not text.startswith("---\r\n"):
        return {}, text.strip()
    lines = text.splitlines()
    end_idx = -1
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end_idx = i
            break
    if end_idx == -1:
        return {}, text.strip()
    meta: dict[str, str] = {}
    for line in lines[1:end_idx]:
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        key = k.strip()
        val = v.strip().strip('"').strip("'")
        if key:
            meta[key] = val
    body = "\n".join(lines[end_idx + 1 :]).strip()
    return meta, body


def _render_note_markdown(relpath: str, body: str, source_sha: str, updated_at: str) -> str:
    lines = [
        "---",
        f"path: {relpath}",
        f"source_sha: {source_sha}",
        f"updated_at: {updated_at}",
        "---",
        "",
        body.strip(),
        "",
    ]
    return "\n".join(lines)


def _prune_empty_dirs(start_dir: Path, stop_root: Path) -> None:
    cur = start_dir
    root = stop_root.resolve()
    while cur.resolve() != root and root in cur.resolve().parents:
        try:
            cur.rmdir()
        except OSError:
            break
        cur = cur.parent


def _write_note_file(
    workspace: str | Path,
    relpath: str,
    note: str,
    *,
    source_sha: str | None = None,
    updated_at: str | None = None,
) -> tuple[Path, str]:
    norm = _normalize_relpath(relpath)
    target = _note_file_path(workspace, norm)
    sha = _source_fingerprint(workspace, norm) if source_sha is None else source_sha
    ts = updated_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(_render_note_markdown(norm, note, sha, ts), encoding="utf-8")
    return target, sha


def _write_bookmarks(workspace: str | Path, bookmarks: list[str]) -> Path:
    bm_path = _bookmarks_path(workspace)
    deduped: list[str] = []
    seen: set[str] = set()
    for raw in bookmarks:
        try:
            norm = _normalize_relpath(str(raw))
        except ValueError:
            continue
        if norm not in seen:
            seen.add(norm)
            deduped.append(norm)
    if deduped:
        bm_path.parent.mkdir(parents=True, exist_ok=True)
        bm_path.write_text(
            json.dumps({"bookmarks": deduped}, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    elif bm_path.is_file():
        bm_path.unlink()
    return bm_path


def _migrate_legacy_vault_if_needed(workspace: str | Path) -> None:
    """One-shot transparent migration from ``.codelore_cache/vault.json`` to ``.codelore/``."""
    legacy = _legacy_vault_path(workspace)
    if not legacy.is_file():
        return
    try:
        raw = json.loads(legacy.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return
    if not isinstance(raw, dict):
        return

    notes_raw = raw.get("notes")
    if isinstance(notes_raw, dict):
        for k, v in notes_raw.items():
            body = str(v).strip()
            if not body:
                continue
            try:
                norm = _normalize_relpath(str(k))
                target = _note_file_path(workspace, norm)
            except ValueError:
                continue
            if not target.is_file():
                _write_note_file(workspace, norm, body)

    bms_raw = raw.get("bookmarks")
    if isinstance(bms_raw, list) and bms_raw:
        existing_bms: list[str] = []
        bm_path = _bookmarks_path(workspace)
        if bm_path.is_file():
            try:
                parsed = json.loads(bm_path.read_text(encoding="utf-8"))
                if isinstance(parsed, dict) and isinstance(parsed.get("bookmarks"), list):
                    existing_bms = [str(x) for x in parsed["bookmarks"]]
            except (OSError, json.JSONDecodeError):
                pass
        _write_bookmarks(workspace, existing_bms + [str(x) for x in bms_raw])

    with contextlib.suppress(OSError):
        legacy.unlink()


def load_vault(workspace: str | Path) -> dict[str, Any]:
    """Load Git-tracked bookmarks, Markdown Lore Notes, metadata, and staleness info."""
    ws = Path(workspace).resolve()
    _migrate_legacy_vault_if_needed(ws)

    bookmarks: list[str] = []
    bm_path = _bookmarks_path(ws)
    if bm_path.is_file():
        try:
            parsed = json.loads(bm_path.read_text(encoding="utf-8"))
            raw_bms = parsed.get("bookmarks") if isinstance(parsed, dict) else parsed
            if isinstance(raw_bms, list):
                bookmarks = [str(x) for x in raw_bms if str(x).strip()]
        except (OSError, json.JSONDecodeError):
            pass

    notes: dict[str, str] = {}
    meta: dict[str, dict[str, Any]] = {}
    stale_notes: list[dict[str, str]] = []
    notes_root = _notes_root(ws)
    if notes_root.is_dir():
        for md_file in sorted(notes_root.rglob("*.md")):
            if not md_file.is_file():
                continue
            try:
                raw_text = md_file.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            fm, body = _parse_frontmatter(raw_text)
            if not body:
                continue
            rel_from_notes = md_file.relative_to(notes_root).as_posix()
            inferred_path = rel_from_notes[:-3] if rel_from_notes.endswith(".md") else rel_from_notes
            relpath = fm.get("path") or inferred_path
            try:
                relpath = _normalize_relpath(relpath)
            except ValueError:
                continue
            recorded_sha = fm.get("source_sha", "")
            current_sha = _source_fingerprint(ws, relpath)
            stale = bool(recorded_sha) and (current_sha != recorded_sha)
            reason = ""
            if stale:
                reason = "deleted" if not current_sha else "modified"
                stale_notes.append(
                    {
                        "path": relpath,
                        "recorded_sha": recorded_sha,
                        "current_sha": current_sha,
                        "reason": reason,
                    }
                )
            notes[relpath] = body
            meta[relpath] = {
                "note_file": md_file.relative_to(ws).as_posix(),
                "source_sha": recorded_sha,
                "current_sha": current_sha,
                "updated_at": fm.get("updated_at", ""),
                "stale": stale,
                "stale_reason": reason,
            }

    return {
        "bookmarks": bookmarks,
        "notes": notes,
        "meta": meta,
        "stale_notes": stale_notes,
        "storage": NOTES_DIR_REL.as_posix(),
    }


def save_vault(workspace: str | Path, data: dict[str, Any]) -> Path:
    """Persist bookmarks and per-file Markdown Lore Notes into ``.codelore/``."""
    ws = Path(workspace).resolve()
    _migrate_legacy_vault_if_needed(ws)

    # Preserve existing metadata/fingerprints for unchanged notes so save_vault
    # (e.g. toggling a bookmark) never resets source_sha on untouched notes.
    existing = load_vault(ws)
    existing_notes: dict[str, str] = existing["notes"]
    existing_meta: dict[str, dict[str, Any]] = existing["meta"]

    raw_bookmarks = data.get("bookmarks")
    bookmarks = [str(x) for x in raw_bookmarks] if isinstance(raw_bookmarks, list) else []
    _write_bookmarks(ws, bookmarks)

    raw_notes = data.get("notes")
    desired: dict[str, str] = {}
    if isinstance(raw_notes, dict):
        for k, v in raw_notes.items():
            body = str(v).strip()
            if not body:
                continue
            norm = _normalize_relpath(str(k))
            desired[norm] = body

    notes_root = _notes_root(ws)
    # Remove deleted notes
    for old_path in set(existing_notes) - set(desired):
        try:
            old_file = _note_file_path(ws, old_path)
            if old_file.is_file():
                old_file.unlink()
                _prune_empty_dirs(old_file.parent, notes_root)
        except ValueError:
            continue

    # Write new or updated notes
    for norm, body in desired.items():
        if existing_notes.get(norm) == body and _note_file_path(ws, norm).is_file():
            # Unchanged note body; keep existing frontmatter intact
            continue
        prev_m = existing_meta.get(norm, {})
        # Fresh save updates source_sha to the current source file hash
        _write_note_file(
            ws,
            norm,
            body,
            source_sha=None if existing_notes.get(norm) != body else str(prev_m.get("source_sha") or ""),
        )

    return ws / LORE_DIR_REL


def get_lore_note(workspace: str | Path, relpath: str) -> str:
    """Return the saved Lore Note body for ``relpath`` (or empty string)."""
    try:
        norm = _normalize_relpath(relpath)
    except ValueError:
        return ""
    vault = load_vault(workspace)
    notes: dict[str, str] = vault["notes"]
    return notes.get(norm, "")


def set_lore_note(workspace: str | Path, relpath: str, note: str) -> dict[str, Any]:
    """Create, update, or delete (when empty) the Markdown Lore Note for ``relpath``."""
    ws = Path(workspace).resolve()
    norm = _normalize_relpath(relpath)
    _migrate_legacy_vault_if_needed(ws)

    trimmed = note.strip()
    note_file = _note_file_path(ws, norm)
    notes_root = _notes_root(ws)
    sha = ""
    if trimmed:
        note_file, sha = _write_note_file(ws, norm, trimmed)
    else:
        if note_file.is_file():
            note_file.unlink()
            _prune_empty_dirs(note_file.parent, notes_root)

    vault = load_vault(ws)
    notes: dict[str, str] = vault["notes"]
    return {
        "path": norm,
        "note": trimmed,
        "note_file": note_file.relative_to(ws).as_posix() if trimmed else "",
        "source_sha": sha,
        "total_notes": len(notes),
    }


def check_lore_staleness(workspace: str | Path) -> list[dict[str, str]]:
    """Return Lore Notes whose underlying source file changed or was deleted."""
    vault = load_vault(workspace)
    stale: list[dict[str, str]] = vault.get("stale_notes") or []
    return stale


def list_lore_notes(workspace: str | Path) -> dict[str, Any]:
    """Return all saved Lore Notes, Bookmarks, and stale-lore diagnostics."""
    vault = load_vault(workspace)
    notes: dict[str, str] = vault["notes"]
    bookmarks: list[str] = vault["bookmarks"]
    stale_notes: list[dict[str, str]] = vault["stale_notes"]
    return {
        "bookmarks": bookmarks,
        "notes": notes,
        "meta": vault["meta"],
        "stale_notes": stale_notes,
        "stale_count": len(stale_notes),
        "note_count": len(notes),
        "bookmark_count": len(bookmarks),
        "storage": NOTES_DIR_REL.as_posix(),
    }
