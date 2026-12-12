"""Zero-dependency SQLite WAL incremental sidecar storage for codelore.

Stores per-file AST skeletons in ``.codelore_cache/ast_cache.sqlite`` using
Python's standard-library :mod:`sqlite3` in WAL mode so single-file edits in
large (2,000--25,000+ file) monorepos execute one ``INSERT OR REPLACE`` row
instead of serializing and rewriting a multi-megabyte JSON file.

Maintains transparent backwards compatibility with legacy ``ast_cache.json``
readers/writers (small workspaces <= 250 files also keep a JSON mirror, and
external edits to ``ast_cache.json`` are automatically imported).
"""
from __future__ import annotations

import contextlib
import json
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SQLITE_CACHE_FILENAME = "ast_cache.sqlite"
JSON_MIRROR_MAX_FILES = 250


@dataclass(frozen=True)
class FileHeader:
    """Lightweight per-file metadata loaded without deserializing skeleton JSON."""

    relpath: str
    schema: str
    file_hash: str
    mtime_ns: int
    size: int
    symbol_count: int


def db_path_for(cache_file: Path) -> Path:
    """Derive the SQLite WAL cache path alongside ``ast_cache.json``."""
    return cache_file.with_name(SQLITE_CACHE_FILENAME)


class SQLiteCacheStore:
    """Incremental SQLite WAL backing store for :class:`ASTEngine`."""

    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA temp_store=MEMORY")
        return conn

    def _init_schema(self) -> None:
        with contextlib.closing(self._connect()) as conn, conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS files (
                    relpath TEXT PRIMARY KEY,
                    schema TEXT NOT NULL,
                    hash TEXT NOT NULL,
                    mtime_ns INTEGER NOT NULL,
                    size INTEGER NOT NULL,
                    symbol_count INTEGER NOT NULL DEFAULT 0,
                    skeleton_json TEXT NOT NULL
                )
                """
            )
            conn.execute("INSERT OR IGNORE INTO meta (key, value) VALUES ('revision', '0')")

    def get_meta(self, key: str, default: str = "") -> str:
        with contextlib.closing(self._connect()) as conn:
            row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
            return str(row[0]) if row is not None else default

    def revision(self) -> int:
        raw = self.get_meta("revision", "0")
        try:
            return int(raw)
        except ValueError:
            return 0

    def load_headers(self) -> tuple[str, dict[str, FileHeader]]:
        """Return ``(schema_version, {relpath: FileHeader})`` without JSON parsing."""
        with contextlib.closing(self._connect()) as conn:
            ver_row = conn.execute("SELECT value FROM meta WHERE key = 'version'").fetchone()
            version = str(ver_row[0]) if ver_row is not None else ""
            headers: dict[str, FileHeader] = {}
            cur = conn.execute(
                "SELECT relpath, schema, hash, mtime_ns, size, symbol_count FROM files"
            )
            for rel, schema, fhash, mtime_ns, size, sym_count in cur:
                headers[str(rel)] = FileHeader(
                    relpath=str(rel),
                    schema=str(schema),
                    file_hash=str(fhash),
                    mtime_ns=int(mtime_ns),
                    size=int(size),
                    symbol_count=int(sym_count),
                )
            return version, headers

    def get_skeleton(self, relpath: str) -> dict[str, Any] | None:
        with contextlib.closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT skeleton_json FROM files WHERE relpath = ?",
                (relpath,),
            ).fetchone()
            if row is None:
                return None
            try:
                loaded = json.loads(str(row[0]))
                return loaded if isinstance(loaded, dict) else None
            except ValueError:
                return None

    def load_all(self, default_version: str) -> dict[str, Any]:
        """Load the full ``{'version': ..., 'files': {...}}`` structure."""
        with contextlib.closing(self._connect()) as conn:
            ver_row = conn.execute("SELECT value FROM meta WHERE key = 'version'").fetchone()
            version = str(ver_row[0]) if ver_row is not None else default_version
            files: dict[str, Any] = {}
            for rel, raw_json in conn.execute("SELECT relpath, skeleton_json FROM files"):
                try:
                    parsed = json.loads(str(raw_json))
                    if isinstance(parsed, dict):
                        files[str(rel)] = parsed
                except ValueError:
                    continue
            return {"version": version, "files": files}

    def apply_delta(
        self,
        *,
        version: str,
        upserts: list[tuple[str, str, str, int, int, int, str]],
        deletes: list[str],
        mtime_updates: Sequence[tuple[int, str]] = (),
        json_sig: str | None = None,
    ) -> int:
        """Apply incremental row upserts & deletes in a single WAL transaction."""
        with contextlib.closing(self._connect()) as conn, conn:
            conn.execute(
                "INSERT OR REPLACE INTO meta (key, value) VALUES ('version', ?)",
                (version,),
            )
            if upserts:
                conn.executemany(
                    """
                    INSERT OR REPLACE INTO files
                    (relpath, schema, hash, mtime_ns, size, symbol_count, skeleton_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    upserts,
                )
            if mtime_updates:
                conn.executemany(
                    "UPDATE files SET mtime_ns = ? WHERE relpath = ?",
                    mtime_updates,
                )
            if deletes:
                conn.executemany("DELETE FROM files WHERE relpath = ?", [(d,) for d in deletes])
            if json_sig is not None:
                conn.execute(
                    "INSERT OR REPLACE INTO meta (key, value) VALUES ('json_sig', ?)",
                    (json_sig,),
                )
            rev_row = conn.execute("SELECT value FROM meta WHERE key = 'revision'").fetchone()
            cur_rev = int(rev_row[0]) if rev_row is not None else 0
            if upserts or deletes:
                cur_rev += 1
                conn.execute(
                    "INSERT OR REPLACE INTO meta (key, value) VALUES ('revision', ?)",
                    (str(cur_rev),),
                )
            return cur_rev

    def replace_all(
        self,
        version: str,
        files: dict[str, Any],
        *,
        json_sig: str | None = None,
    ) -> int:
        """Replace all stored rows from a full cache dict (used for JSON sync/save)."""
        rows: list[tuple[str, str, str, int, int, int, str]] = []
        for rel, skel in files.items():
            if not isinstance(skel, dict):
                continue
            sym_count = (
                len(skel.get("imports") or ())
                + len(skel.get("functions") or ())
                + len(skel.get("classes") or ())
                + len(skel.get("variables") or ())
            )
            rows.append(
                (
                    str(rel),
                    str(skel.get("schema") or version),
                    str(skel.get("hash") or ""),
                    int(skel.get("mtime_ns") or 0),
                    int(skel.get("size") or 0),
                    sym_count,
                    json.dumps(skel, ensure_ascii=False, separators=(",", ":")),
                )
            )
        with contextlib.closing(self._connect()) as conn, conn:
            conn.execute("DELETE FROM files")
            if rows:
                conn.executemany(
                    """
                    INSERT OR REPLACE INTO files
                    (relpath, schema, hash, mtime_ns, size, symbol_count, skeleton_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    rows,
                )
            conn.execute(
                "INSERT OR REPLACE INTO meta (key, value) VALUES ('version', ?)",
                (version,),
            )
            if json_sig is not None:
                conn.execute(
                    "INSERT OR REPLACE INTO meta (key, value) VALUES ('json_sig', ?)",
                    (json_sig,),
                )
            rev_row = conn.execute("SELECT value FROM meta WHERE key = 'revision'").fetchone()
            new_rev = (int(rev_row[0]) if rev_row is not None else 0) + 1
            conn.execute(
                "INSERT OR REPLACE INTO meta (key, value) VALUES ('revision', ?)",
                (str(new_rev),),
            )
            return new_rev

    def sync_from_json_if_modified(self, json_path: Path, default_version: str) -> bool:
        """If ``ast_cache.json`` was externally modified, import it into SQLite."""
        if not json_path.is_file():
            return False
        try:
            st = json_path.stat()
        except OSError:
            return False
        sig = f"{st.st_mtime_ns}:{st.st_size}"
        if self.get_meta("json_sig", "") == sig:
            return False
        try:
            data = json.loads(json_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False
        if not isinstance(data, dict) or not isinstance(data.get("files"), dict):
            return False
        ver = str(data.get("version") or default_version)
        self.replace_all(ver, data["files"], json_sig=sig)
        return True

    def record_json_sig(self, json_path: Path) -> None:
        with contextlib.suppress(OSError):
            st = json_path.stat()
            sig = f"{st.st_mtime_ns}:{st.st_size}"
            with contextlib.closing(self._connect()) as conn, conn:
                conn.execute(
                    "INSERT OR REPLACE INTO meta (key, value) VALUES ('json_sig', ?)",
                    (sig,),
                )
