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
import re
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SQLITE_CACHE_FILENAME = "ast_cache.sqlite"
JSON_MIRROR_MAX_FILES = 250
_FTS_CAMEL_RE = re.compile(r"([a-z0-9])([A-Z])")
_FTS_TOKEN_RE = re.compile(r"[A-Za-z0-9_]{2,}")


def _split_fts_tokens(text: str) -> str:
    """Expand camelCase/snake_case identifiers into space-separated FTS5 tokens."""
    if not text:
        return ""
    out: list[str] = []
    for raw in _FTS_TOKEN_RE.findall(text):
        low = raw.lower()
        out.append(low)
        split = _FTS_CAMEL_RE.sub(r"\1 \2", raw).replace("_", " ").lower()
        for part in split.split():
            if len(part) >= 2 and part != low:
                out.append(part)
    return " ".join(out)


def _fts_row_from_skeleton(relpath: str, skel: dict[str, Any]) -> tuple[str, str, str, str, str]:
    """Build `(relpath, path_text, symbol_text, doc_text, literal_text)` for FTS5."""
    syms: list[str] = []
    docs: list[str] = []
    if skel.get("module_doc"):
        docs.append(str(skel["module_doc"]))
    for cls in skel.get("classes") or ():
        if cls.get("name"):
            syms.append(str(cls["name"]))
        if cls.get("doc"):
            docs.append(str(cls["doc"]))
        for m in cls.get("methods") or ():
            if m.get("name"):
                syms.append(str(m["name"]))
            if m.get("doc"):
                docs.append(str(m["doc"]))
    for fn in skel.get("functions") or ():
        if fn.get("name"):
            syms.append(str(fn["name"]))
        if fn.get("doc"):
            docs.append(str(fn["doc"]))
    for var in skel.get("variables") or ():
        if var.get("name"):
            syms.append(str(var["name"]))
    sem = skel.get("semantic")
    if isinstance(sem, dict) and sem.get("summary"):
        docs.append(str(sem["summary"]))
    lits = [str(x) for x in (skel.get("literals") or ()) if x]
    return (
        relpath,
        _split_fts_tokens(relpath),
        _split_fts_tokens(" ".join(syms)),
        _split_fts_tokens(" ".join(docs)),
        _split_fts_tokens(" ".join(lits)),
    )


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
        self._fts5_enabled = False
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
            try:
                conn.execute(
                    """
                    CREATE VIRTUAL TABLE IF NOT EXISTS fts_files USING fts5(
                        relpath UNINDEXED,
                        path_text,
                        symbol_text,
                        doc_text,
                        literal_text,
                        tokenize='unicode61'
                    )
                    """
                )
                self._fts5_enabled = True
            except sqlite3.OperationalError:
                self._fts5_enabled = False

    @property
    def fts5_enabled(self) -> bool:
        return self._fts5_enabled

    def fts_search(self, query_tokens: Sequence[str], *, limit: int = 300) -> list[tuple[str, float]]:
        """Run compiled-C SQLite FTS5 BM25 pre-ranking over indexed files."""
        if not self._fts5_enabled or not query_tokens:
            return []
        clean_terms: list[str] = []
        seen: set[str] = set()
        for raw in query_tokens:
            tok = re.sub(r"[^A-Za-z0-9_]", "", str(raw).lower())
            if len(tok) >= 2 and tok not in seen:
                seen.add(tok)
                clean_terms.append(f'"{tok}"*')
        if not clean_terms:
            return []
        match_expr = " OR ".join(clean_terms[:24])
        try:
            with contextlib.closing(self._connect()) as conn:
                rows = conn.execute(
                    """
                    SELECT relpath, bm25(fts_files, 0.0, 3.5, 3.4, 2.2, 1.9) AS score
                    FROM fts_files
                    WHERE fts_files MATCH ?
                    ORDER BY score ASC
                    LIMIT ?
                    """,
                    (match_expr, max(1, int(limit))),
                ).fetchall()
                return [(str(r[0]), -float(r[1])) for r in rows]
        except sqlite3.OperationalError:
            return []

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
                if self._fts5_enabled:
                    conn.executemany(
                        "DELETE FROM fts_files WHERE relpath = ?",
                        [(u[0],) for u in upserts],
                    )
                    fts_rows: list[tuple[str, str, str, str, str]] = []
                    for u in upserts:
                        with contextlib.suppress(ValueError):
                            parsed = json.loads(u[6])
                            if isinstance(parsed, dict):
                                fts_rows.append(_fts_row_from_skeleton(u[0], parsed))
                    if fts_rows:
                        conn.executemany(
                            """
                            INSERT INTO fts_files
                            (relpath, path_text, symbol_text, doc_text, literal_text)
                            VALUES (?, ?, ?, ?, ?)
                            """,
                            fts_rows,
                        )
            if mtime_updates:
                conn.executemany(
                    "UPDATE files SET mtime_ns = ? WHERE relpath = ?",
                    mtime_updates,
                )
            if deletes:
                conn.executemany("DELETE FROM files WHERE relpath = ?", [(d,) for d in deletes])
                if self._fts5_enabled:
                    conn.executemany("DELETE FROM fts_files WHERE relpath = ?", [(d,) for d in deletes])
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
            if self._fts5_enabled:
                conn.execute("DELETE FROM fts_files")
            if rows:
                conn.executemany(
                    """
                    INSERT OR REPLACE INTO files
                    (relpath, schema, hash, mtime_ns, size, symbol_count, skeleton_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    rows,
                )
                if self._fts5_enabled:
                    fts_all = [
                        _fts_row_from_skeleton(str(rel), skel)
                        for rel, skel in files.items()
                        if isinstance(skel, dict)
                    ]
                    if fts_all:
                        conn.executemany(
                            """
                            INSERT INTO fts_files
                            (relpath, path_text, symbol_text, doc_text, literal_text)
                            VALUES (?, ?, ?, ?, ?)
                            """,
                            fts_all,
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
