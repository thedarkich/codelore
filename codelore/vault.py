"""Shared Human <-> AI persistent Lore Notes & Bookmarks store (``.codelore_cache/vault.json``).

Bridges architectural notes written by humans in ``codelore ui`` with AI coding
agents via MCP tool #18 (``codelore_lore``), ``codelore_search``, and ``codelore pack``.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

VAULT_REL = Path(".codelore_cache") / "vault.json"


def _vault_path(workspace: str | Path) -> Path:
    return Path(workspace).resolve() / VAULT_REL


def load_vault(workspace: str | Path) -> dict[str, Any]:
    """Load persistent bookmarks and file-attached Markdown Lore Notes."""
    path = _vault_path(workspace)
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                bms = data.get("bookmarks")
                notes = data.get("notes")
                return {
                    "bookmarks": [str(x) for x in bms] if isinstance(bms, list) else [],
                    "notes": {str(k): str(v) for k, v in notes.items()} if isinstance(notes, dict) else {},
                }
        except (OSError, json.JSONDecodeError):
            pass
    return {"bookmarks": [], "notes": {}}


def save_vault(workspace: str | Path, data: dict[str, Any]) -> Path:
    """Persist bookmarks and Lore Notes cleanly inside ``.codelore_cache/vault.json``."""
    path = _vault_path(workspace)
    path.parent.mkdir(parents=True, exist_ok=True)
    clean = {
        "bookmarks": [str(x) for x in (data.get("bookmarks") or [])],
        "notes": {str(k): str(v) for k, v in (data.get("notes") or {}).items() if str(v).strip()},
    }
    path.write_text(json.dumps(clean, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def get_lore_note(workspace: str | Path, relpath: str) -> str:
    """Return the saved Lore Note for ``relpath`` (or empty string)."""
    norm = relpath.strip().replace("\\", "/")
    vault = load_vault(workspace)
    notes: dict[str, str] = vault["notes"]
    return notes.get(norm, "")


def set_lore_note(workspace: str | Path, relpath: str, note: str) -> dict[str, Any]:
    """Create, update, or clear (when empty) the Lore Note for ``relpath``."""
    norm = relpath.strip().replace("\\", "/")
    if not norm:
        raise ValueError("path is required")
    vault = load_vault(workspace)
    notes: dict[str, str] = vault["notes"]
    trimmed = note.strip()
    if trimmed:
        notes[norm] = trimmed
    else:
        notes.pop(norm, None)
    save_vault(workspace, vault)
    return {"path": norm, "note": trimmed, "total_notes": len(notes)}


def list_lore_notes(workspace: str | Path) -> dict[str, Any]:
    """Return all saved Lore Notes and Bookmarks for ``workspace``."""
    vault = load_vault(workspace)
    notes: dict[str, str] = vault["notes"]
    bookmarks: list[str] = vault["bookmarks"]
    return {
        "bookmarks": bookmarks,
        "notes": notes,
        "note_count": len(notes),
        "bookmark_count": len(bookmarks),
    }
