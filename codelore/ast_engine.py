"""codelore Phase 1: Native AST Extractor & Caching Engine.

Walks a workspace directory, extracts the structural skeleton of every Python
file (imports, classes, functions, assignments) using the :mod:`ast` module,
and persists the result as a JSON *sidecar* in a hidden ``.codelore_cache``
directory. Hash-based invalidation (SHA-256 over mtime+size, verified against
stored value) guarantees zero-latency retrieval for unchanged files.

Standard library only — pure Python 3.10+, Windows-native.
"""

from __future__ import annotations

import ast
import contextlib
import fnmatch
import hashlib
import json
import os
import re
import tempfile
import time
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

CACHE_DIR_NAME = ".codelore_cache"
AST_CACHE_FILENAME = "ast_cache.json"
SCHEMA_VERSION = "codelore.ast.v2"
SIGNATURE_ARG_BUDGET = 40  # max members in a function signature before trimming
SYNTAX_ERROR_PREVIEW_CHARS = 400

# Directories that are never scanned (VCS, envs, build artifacts, our own cache)
DEFAULT_IGNORED_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".idea",
        ".vscode",
        "node_modules",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".venv",
        "venv",
        "env",
        "dist",
        "build",
        "site-packages",
        ".tox",
        CACHE_DIR_NAME,
    }
)


@dataclass
class FileResult:
    """Per-file outcome of a scan pass."""

    path: str
    status: str  # "cached" | "parsed" | "error"
    hash: str
    symbol_count: int = 0
    error: str | None = None


@dataclass
class ScanReport:
    """Aggregate outcome of a workspace scan."""

    workspace: str
    cache_path: str
    parsed: int = 0
    cached: int = 0
    errors: int = 0
    files: list[FileResult] = field(default_factory=list)

    @property
    def total(self) -> int:
        return self.parsed + self.cached + self.errors


# ---------------------------------------------------------------------------
# Skeleton extraction
# ---------------------------------------------------------------------------


def _unparse(node: ast.AST | None) -> str:
    """Best-effort source reconstruction for annotations/defaults."""
    if node is None:
        return ""
    try:
        return ast.unparse(node)
    except Exception:
        return type(node).__name__


def _format_args(args: ast.arguments) -> str:
    """Rebuild a compact signature string, trimming huge signatures."""
    parts: list[str] = []
    pos = [a.arg for a in args.posonlyargs] + [a.arg for a in args.args]
    defaults = [None] * (len(pos) - len(args.defaults)) + list(args.defaults)

    for p, default in zip(pos, defaults, strict=True):
        s = p
        if default is not None:
            s += f"={_unparse(default)}"
        parts.append(s)
    if args.vararg:
        parts.append(f"*{args.vararg.arg}")
    if args.kwonlyargs:
        if not args.vararg:
            parts.append("*")
        for kw, default in zip(args.kwonlyargs, args.kw_defaults, strict=True):
            s = kw.arg
            if default is not None:
                s += f"={_unparse(default)}"
            parts.append(s)
    if args.kwarg:
        parts.append(f"**{args.kwarg.arg}")

    sig = ", ".join(parts)
    if len(parts) > SIGNATURE_ARG_BUDGET:
        kept = ", ".join(parts[:SIGNATURE_ARG_BUDGET])
        sig = f"{kept}, ... (+{len(parts) - SIGNATURE_ARG_BUDGET} more)"
    return sig


def _annotation_suffix(args: ast.arguments, returns: ast.AST | None) -> str:
    """Attach annotations if present: (a: int, b) -> str."""
    ann = ""

    def mark(name: str, ann_map: dict[str, str]) -> str:
        return f"{name}: {ann_map[name]}" if name in ann_map else name

    ann_map: dict[str, str] = {}
    for a in list(args.posonlyargs) + list(args.args) + list(args.kwonlyargs):
        if a.annotation is not None:
            ann_map[a.arg] = _unparse(a.annotation)
    if args.vararg and args.vararg.annotation is not None:
        ann_map[args.vararg.arg] = _unparse(args.vararg.annotation)
    if args.kwarg and args.kwarg.annotation is not None:
        ann_map[args.kwarg.arg] = _unparse(args.kwarg.annotation)

    if ann_map or returns is not None:
        inner = ", ".join(f"{k}: {v}" for k, v in ann_map.items())
        ret = f" -> {_unparse(returns)}" if returns is not None else ""
        ann = f" # ({inner}){ret}"
    return ann


def _extract_import(node: ast.Import | ast.ImportFrom, imports: list[dict[str, Any]]) -> None:
    if isinstance(node, ast.Import):
        for alias in node.names:
            imports.append(
                {"kind": "import", "module": alias.name, "name": alias.asname or "", "line": node.lineno}
            )
    else:
        module = node.module or ("." * node.level)
        for alias in node.names:
            imports.append(
                {
                    "kind": "from",
                    "module": module,
                    "name": alias.name,
                    "asname": alias.asname or "",
                    "line": node.lineno,
                }
            )


def _target_name(target: ast.AST) -> str | None:
    if isinstance(target, ast.Name):
        return target.id
    if isinstance(target, ast.Attribute):
        # module-level self.attr is not top-level, but keep attribute for completeness
        return target.attr
    return None


def _classify_var(value: ast.AST | None) -> str:
    literal_types = (ast.Constant, ast.List, ast.Tuple, ast.Dict, ast.Set)
    return "constant" if isinstance(value, literal_types) else "expression"


def _extract_function(node: ast.FunctionDef | ast.AsyncFunctionDef) -> dict[str, Any]:
    decorators = [_unparse(d) for d in node.decorator_list]
    return {
        "name": node.name,
        "type": "async_function" if isinstance(node, ast.AsyncFunctionDef) else "function",
        "signature": f"({_format_args(node.args)}){_annotation_suffix(node.args, node.returns)}",
        "decorators": decorators,
        "doc": (ast.get_docstring(node) or "")[:200] or None,
        "lineno": node.lineno,
        "end_lineno": node.end_lineno or node.lineno,
    }


def _extract_class(node: ast.ClassDef) -> dict[str, Any]:
    bases = [_unparse(b) for b in node.bases]
    methods: list[dict[str, Any]] = []
    for child in node.body:
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
            m = _extract_function(child)
            m["type"] = "method" if m["type"] == "function" else "async_method"
            methods.append(m)
    return {
        "name": node.name,
        "bases": bases,
        "doc": (ast.get_docstring(node) or "")[:200] or None,
        "methods": methods,
        "lineno": node.lineno,
        "end_lineno": node.end_lineno or node.lineno,
    }


def extract_skeleton(
    source: str,
    relpath: str,
    file_hash: str,
    mtime: float,
    size: int,
    encoding: str = "utf-8",
) -> dict[str, Any]:
    """Parse Python source and return the deterministic AST sidecar dict.

    Never raises on invalid Python — returns a skeleton with ``parse_error``
    set so the cache can still record the state of the file on disk.
    """
    skeleton = _empty_skeleton(relpath, file_hash, mtime, size, encoding, "python")

    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError) as exc:
        skeleton["parse_error"] = f"{type(exc).__name__}: {exc}"
        skeleton["raw_preview"] = source[:SYNTAX_ERROR_PREVIEW_CHARS]
        return skeleton

    skeleton["module_doc"] = (ast.get_docstring(tree) or "")[:500] or None

    for node in tree.body:  # top-level only — this is the deterministic surface
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            _extract_import(node, skeleton["imports"])
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            skeleton["functions"].append(_extract_function(node))
        elif isinstance(node, ast.ClassDef):
            skeleton["classes"].append(_extract_class(node))
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                name = _target_name(t)
                if name:
                    skeleton["variables"].append(
                        {
                            "name": name,
                            "type": _classify_var(node.value),
                            "line": node.lineno,
                        }
                    )
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            skeleton["variables"].append(
                {
                    "name": node.target.id,
                    "type": "annotated",
                    "annotation": _unparse(node.annotation),
                    "line": node.lineno,
                }
            )
    return skeleton


def _empty_skeleton(
    relpath: str,
    file_hash: str,
    mtime: float,
    size: int,
    encoding: str,
    language: str,
) -> dict[str, Any]:
    return {
        "path": relpath,
        "hash": file_hash,
        "mtime": mtime,
        "size": size,
        "extracted_at": datetime.now(timezone.utc).isoformat(),
        "language": language,
        "schema": SCHEMA_VERSION,
        "encoding": encoding,
        "module_doc": None,
        "imports": [],
        "functions": [],
        "classes": [],
        "variables": [],
        "parse_error": None,
    }


# --- Multi-language support (zero external deps) -----------------------------
# Python gets the real AST module; every other language gets a deterministic
# regex outline (top-level classes / functions / variables). Good enough for
# routing, semantic summaries and the project map - the decoder reads real
# source chunks for the details.

LANGUAGE_EXTENSIONS: dict[str, str] = {
    ".py": "python",
    ".pyi": "python",
    ".json": "json",
    ".js": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".java": "java",
    ".kt": "kotlin",
    ".kts": "kotlin",
    ".c": "c",
    ".h": "c",
    ".cc": "cpp",
    ".cpp": "cpp",
    ".cxx": "cpp",
    ".hpp": "cpp",
    ".hh": "cpp",
    ".cs": "csharp",
    ".go": "go",
    ".rs": "rust",
    ".swift": "swift",
    ".lua": "lua",
    ".rb": "ruby",
    ".php": "php",
    ".sh": "shell",
    ".sql": "sql",
}

_BRACE_LANG_MODIFIERS = (
    r"public|private|protected|internal|export|default|abstract|static|final|"
    r"override|open|sealed|async|await|synchronized|pub|func|fn|def|sub|function|local"
)
_BRACE_LANG_FUNC_RE = re.compile(
    r"^[ \t]*"
    + rf"(?:(?:{_BRACE_LANG_MODIFIERS})\s+)*"
    + r"(?:\([^{}]*\)\s+)?"
    + r"(?:[A-Za-z_$][\w$<>\[\],?&.:]*\s+)?"
    + r"([A-Za-z_$]\w*)\s*(\([^;{}]*\))\s*(?::[^{=;]*)?\s*\{",
    re.MULTILINE,
)
_BRACE_LANG_CLASS_RE = re.compile(
    r"^[ \t]*(?:export\s+|abstract\s+|final\s+|open\s+|sealed\s+|pub\s+)*"
    r"(?<!-)\b(class|interface|struct|type|enum|trait|protocol|object|namespace)\s+"
    r"([A-Za-z_$]\w*)",
    re.MULTILINE,
)
_BRACE_LANG_VAR_RE = re.compile(
    r"^[ \t]*(?:export\s+|local\s+)*(?:const\s+|let\s+|var\s+|val\s+|local\s+|dim\s+)"
    r"([A-Za-z_$]\w*)\s*(?::[^=;{]*)?=",
    re.MULTILINE,
)
# Languages with `end`-terminated bodies (Lua, Ruby) have no opening brace on
# the declaration line; catch their functions separately.
_END_LANG_FUNC_RE = re.compile(
    r"^[ \t]*(?:local\s+)?(?:function\s+|def\s+)(?:self\.|cls\.)?([A-Za-z_]\w*)",
    re.MULTILINE,
)
_END_BODY_LANGUAGES = frozenset({"lua", "ruby", "shell"})
_BRACE_LANG_KEYWORDS = frozenset(
    {
        "if", "for", "while", "switch", "catch", "else", "elif", "try", "do",
        "using", "lock", "with", "then", "begin", "end", "loop", "foreach",
        "finally", "match", "when", "unless", "case", "new", "return",
        "print", "throw", "const", "import", "from", "class", "struct",
        "enum", "trait", "type", "fn", "func", "def", "function", "sub",
    }
)


def _generic_outline(
    skeleton: dict[str, Any], source: str, relpath: str, language: str
) -> None:
    """Deterministic brace-language outline: functions, classes, variables."""
    seen_functions: set[str] = set()
    for line_no, name, signature in (
        (m.start(0), m.group(1), m.group(2))
        for m in _BRACE_LANG_FUNC_RE.finditer(source)
    ):
        if name in _BRACE_LANG_KEYWORDS:
            continue
        if name in seen_functions:
            continue
        seen_functions.add(name)
        skeleton["functions"].append(
            {
                "name": name,
                "signature": signature.strip(),
                "doc": "",
                "line": source.count("\n", 0, line_no) + 1,
                "type": "function",
            }
        )
    if language in _END_BODY_LANGUAGES:
        for line_no, name in (
            (m.start(0), m.group(1)) for m in _END_LANG_FUNC_RE.finditer(source)
        ):
            if name in _BRACE_LANG_KEYWORDS or name in seen_functions:
                continue
            seen_functions.add(name)
            skeleton["functions"].append(
                {
                    "name": name,
                    "signature": "(...)",
                    "doc": "",
                    "line": source.count("\n", 0, line_no) + 1,
                    "type": "function",
                }
            )
    for line_no, _kind, name in (
        (m.start(0), m.group(1), m.group(2))
        for m in _BRACE_LANG_CLASS_RE.finditer(source)
    ):
        skeleton["classes"].append(
            {
                "name": name,
                "doc": "",
                "line": source.count("\n", 0, line_no) + 1,
                "type": "class",
                "methods": [],
            }
        )
    for line_no, name in (
        (m.start(0), m.group(1)) for m in _BRACE_LANG_VAR_RE.finditer(source)
    ):
        if name in _BRACE_LANG_KEYWORDS:
            continue
        skeleton["variables"].append(
            {
                "name": name,
                "type": "declared",
                "line": source.count("\n", 0, line_no) + 1,
            }
        )
    # Leading comment block doubles as the module doc.
    doc_lines: list[str] = []
    for raw in source.splitlines()[:40]:
        line = raw.strip()
        if not line:
            continue
        if line.startswith(("//", "#", "/*", "*", "--", ";;", "!")):
            doc_lines.append(line.lstrip("/*#!-; ").strip())
            if line.endswith("*/"):
                break
            continue
        break
    if doc_lines:
        skeleton["module_doc"] = " ".join(doc_lines)[:500]


def _json_outline(skeleton: dict[str, Any], source: str) -> None:
    try:
        data = json.loads(source)
    except ValueError as exc:
        skeleton["parse_error"] = f"ValueError: {exc}"
        return
    if isinstance(data, dict):
        for key in list(data.keys())[:200]:
            skeleton["variables"].append(
                {"name": str(key), "type": "key", "line": 1}
            )
    elif isinstance(data, list) and data:
        first = data[0]
        if isinstance(first, dict):
            for key in list(first.keys())[:200]:
                skeleton["variables"].append(
                    {"name": str(key), "type": "field", "line": 1}
                )


_SQL_OBJECT_RE = re.compile(
    r"^\s*CREATE\s+(OR\s+REPLACE\s+)?(TABLE|VIEW|INDEX|TRIGGER|FUNCTION|PROCEDURE|SCHEMA|SEQUENCE)"
    r"\s+(?:IF\s+NOT\s+EXISTS\s+)?([A-Za-z_][\w.]*)",
    re.IGNORECASE | re.MULTILINE,
)


def _sql_outline(skeleton: dict[str, Any], source: str) -> None:
    """SQL: tables/views/etc become classes; functions/procedures get functions."""
    for m in _SQL_OBJECT_RE.finditer(source):
        kind = m.group(2).upper() if m.group(2) else ""
        name = m.group(3)
        line_no = source.count("\n", 0, m.start(0)) + 1
        if kind in ("FUNCTION", "PROCEDURE", "TRIGGER"):
            skeleton["functions"].append(
                {
                    "name": name,
                    "signature": kind.lower(),
                    "doc": "",
                    "line": line_no,
                    "type": "function",
                }
            )
        else:
            skeleton["classes"].append(
                {
                    "name": name,
                    "doc": "",
                    "line": line_no,
                    "type": kind.lower(),
                    "methods": [],
                }
            )


def extract_skeleton_for_language(
    source: str,
    relpath: str,
    file_hash: str,
    mtime: float,
    size: int,
    encoding: str = "utf-8",
    language: str = "python",
) -> dict[str, Any]:
    """Dispatch skeleton extraction by language (see LANGUAGE_EXTENSIONS)."""
    if language == "python":
        return extract_skeleton(source, relpath, file_hash, mtime, size, encoding)
    skeleton = _empty_skeleton(relpath, file_hash, mtime, size, encoding, language)
    if language == "json":
        _json_outline(skeleton, source)
        return skeleton
    if language == "sql":
        _sql_outline(skeleton, source)
        return skeleton
    _generic_outline(skeleton, source, relpath, language)
    # An empty outline is a valid file (stub, config, comments-only) - never
    # mark it errored; only real parse failures get parse_error.
    return skeleton


# ---------------------------------------------------------------------------
# Cache I/O
# ---------------------------------------------------------------------------


def _atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    """Write JSON atomically (tmp-file + os.replace) — safe against crashes."""
    text = json.dumps(data, ensure_ascii=False, indent=2)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=".codelore_", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        # os.replace can fail with WinError 5 on Windows when a concurrent
        # reader has the destination open. Retry with exponential backoff.
        max_attempts = 5
        for attempt in range(max_attempts):
            try:
                os.replace(tmp_name, path)
                break
            except OSError:
                if attempt == max_attempts - 1:
                    raise
                time.sleep(0.01 * (2 ** attempt))
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp_name)
        raise


def load_cache(cache_path: Path) -> dict[str, Any]:
    """Load the AST cache JSON; return empty structure if missing/corrupt."""
    if not cache_path.is_file():
        return {"version": SCHEMA_VERSION, "files": {}}
    try:
        with open(cache_path, encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict) or not isinstance(data.get("files"), dict):
            raise ValueError("bad cache shape")
        return data
    except (OSError, ValueError, json.JSONDecodeError):
        return {"version": SCHEMA_VERSION, "files": {}}


def save_cache(cache_path: Path, cache: dict[str, Any]) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    _atomic_write_json(cache_path, cache)


def _hash_file(path: Path) -> str:
    """SHA-256 over abs-path + mtime_ns + size + first/last 4KB of content.

    Cheap (no full content read), deterministic per file state, and
    sufficient for change detection even when size+mtime collide (Windows
    NTFS has ~15.6ms mtime granularity — two same-size writes inside that
    window would otherwise be missed).
    """
    st = path.stat()
    h = hashlib.sha256()
    h.update(str(path.resolve()).encode("utf-8"))
    h.update(str(st.st_mtime_ns).encode("ascii"))
    h.update(str(st.st_size).encode("ascii"))
    try:
        with open(path, "rb") as fh:
            head = fh.read(4096)
            if st.st_size > 4096:
                fh.seek(max(0, st.st_size - 4096))
                tail = fh.read(4096)
            else:
                tail = b""
        h.update(head)
        h.update(tail)
    except OSError:
        pass  # unreadable file: path+mtime+size still give a stable hash
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------


class ASTEngine:
    """Scans a workspace, extracts AST sidecars, and maintains the cache."""

    def __init__(self, workspace: str | Path, extra_ignores: Iterable[str] = ()):
        self.workspace = Path(workspace).resolve()
        if not self.workspace.is_dir():
            raise NotADirectoryError(f"Workspace not found: {self.workspace}")
        self.cache_dir = self.workspace / CACHE_DIR_NAME
        self.cache_file = self.cache_dir / AST_CACHE_FILENAME
        self._ignored = DEFAULT_IGNORED_DIRS | set(extra_ignores)

    def _iter_source_files(self) -> Iterable[Path]:
        for dirpath, dirnames, filenames in os.walk(self.workspace):
            # prune ignored directories in-place
            dirnames[:] = [
                d
                for d in sorted(dirnames)
                if d not in self._ignored
                and not any(fnmatch.fnmatchcase(d, pat) for pat in self._ignored if not pat.isidentifier())
            ]
            for name in sorted(filenames):
                ext = os.path.splitext(name)[1].lower()
                if ext in LANGUAGE_EXTENSIONS:
                    yield Path(dirpath) / name

    def _iter_py_files(self) -> Iterable[Path]:
        """Backwards-compatible iterator (Python files only)."""
        for path in self._iter_source_files():
            if path.suffix.lower() in (".py", ".pyi"):
                yield path

    def _symbol_count(self, skeleton: dict[str, Any]) -> int:
        return (
            len(skeleton.get("imports", []))
            + len(skeleton.get("functions", []))
            + len(skeleton.get("classes", []))
            + len(skeleton.get("variables", []))
        )

    def signature(self) -> list[tuple[str, float, int]]:
        """Cheap change detection: (relpath, mtime, size) per source file."""
        out: list[tuple[str, float, int]] = []
        for src in self._iter_source_files():
            try:
                st = src.stat()
            except OSError:
                continue
            out.append((src.relative_to(self.workspace).as_posix(), st.st_mtime, st.st_size))
        return out

    def scan(self, force: bool = False) -> ScanReport:
        """Scan workspace, updating the cache. Returns a :class:`ScanReport`."""
        cache = load_cache(self.cache_file)
        files_map: dict[str, Any] = cache["files"]
        seen: set[str] = set()
        report = ScanReport(workspace=str(self.workspace), cache_path=str(self.cache_file))

        for src in self._iter_source_files():
            rel = src.relative_to(self.workspace).as_posix()
            seen.add(rel)
            try:
                file_hash = _hash_file(src)
                cached_entry = files_map.get(rel)
                if not force and cached_entry and cached_entry.get("hash") == file_hash:
                    report.cached += 1
                    report.files.append(
                        FileResult(path=rel, status="cached", hash=file_hash,
                                   symbol_count=self._symbol_count(cached_entry))
                    )
                    continue

                try:
                    source = src.read_text(encoding="utf-8")
                    encoding_used = "utf-8"
                except UnicodeDecodeError:
                    source = src.read_text(encoding="utf-8", errors="replace")
                    encoding_used = "utf-8-replace"
                # Windows editors sometimes save a UTF-8 BOM; ast.parse treats
                # U+FEFF as a syntax error - strip it before parsing.
                source = source.lstrip("\ufeff")
                st = src.stat()
                ext = os.path.splitext(src.name)[1].lower()
                language = LANGUAGE_EXTENSIONS[ext]
                skeleton = extract_skeleton_for_language(
                    source=source,
                    relpath=rel,
                    file_hash=file_hash,
                    mtime=st.st_mtime,
                    size=st.st_size,
                    encoding=encoding_used,
                    language=language,
                )
                files_map[rel] = skeleton
                status = "error" if skeleton["parse_error"] else "parsed"
                if status == "error":
                    report.errors += 1
                else:
                    report.parsed += 1
                if (
                    cached_entry
                    and cached_entry.get("hash") == file_hash
                    and isinstance(cached_entry.get("semantic"), dict)
                ):
                    # A forced re-parse of an unchanged file must not throw
                    # away its (still valid, hash-matched) encoder summary -
                    # otherwise fix_loop iterations would re-encode the
                    # whole workspace after every apply.
                    skeleton["semantic"] = cached_entry["semantic"]
                report.files.append(
                    FileResult(path=rel, status=status, hash=file_hash,
                               symbol_count=self._symbol_count(skeleton),
                               error=skeleton["parse_error"])
                )
            except (OSError, UnicodeError, RecursionError, MemoryError) as exc:
                # A parse-time crash (e.g. RecursionError from pathological nesting)
                # must not abort the whole scan — record the failure and continue.
                report.errors += 1
                report.files.append(FileResult(path=rel, status="error", hash="", error=str(exc)))

        # prune deleted files
        stale = [k for k in files_map if k not in seen]
        for k in stale:
            del files_map[k]

        save_cache(self.cache_file, cache)
        return report

    def get_skeleton(self, relpath: str) -> dict[str, Any] | None:
        """Retrieve a cached skeleton by workspace-relative path."""
        cache = load_cache(self.cache_file)
        files = cache["files"]
        if not isinstance(files, dict):
            return None
        skeleton = files.get(relpath.replace("\\", "/"))
        return skeleton if isinstance(skeleton, dict) else None

    def all_skeletons(self) -> dict[str, Any]:
        """Retrieve all cached skeletons keyed by relative path."""
        files = load_cache(self.cache_file)["files"]
        return files if isinstance(files, dict) else {}
