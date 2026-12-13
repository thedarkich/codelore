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
import concurrent.futures
import contextlib
import fnmatch
import hashlib
import json
import os
import re
import tempfile
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .storage import JSON_MIRROR_MAX_FILES, SQLiteCacheStore, db_path_for

CACHE_DIR_NAME = ".codelore_cache"
AST_CACHE_FILENAME = "ast_cache.json"
SCHEMA_VERSION = "codelore.ast.v3"
SIGNATURE_ARG_BUDGET = 40  # max members in a function signature before trimming
SYNTAX_ERROR_PREVIEW_CHARS = 400
MAX_CALLS_PER_FUNC = 40
MAX_REFS_PER_FILE = 120

# Builtins excluded from call/reference graphs to keep symbol edges high-signal
_PY_BUILTIN_CALLS: frozenset[str] = frozenset(
    {
        "abs", "all", "any", "ascii", "bin", "bool", "breakpoint", "bytearray",
        "bytes", "callable", "chr", "classmethod", "compile", "complex", "delattr",
        "dict", "dir", "divmod", "enumerate", "eval", "exec", "filter", "float",
        "format", "frozenset", "getattr", "globals", "hasattr", "hash", "help",
        "hex", "id", "input", "int", "isinstance", "issubclass", "iter", "len",
        "list", "locals", "map", "max", "memoryview", "min", "next", "object",
        "oct", "open", "ord", "pow", "print", "property", "range", "repr",
        "reversed", "round", "set", "setattr", "slice", "sorted", "staticmethod",
        "str", "sum", "super", "tuple", "type", "vars", "zip",
        "ValueError", "TypeError", "KeyError", "RuntimeError", "OSError",
        "AttributeError", "IndexError", "NotImplementedError", "Exception",
        "append", "extend", "get", "items", "keys", "values", "strip", "lstrip",
        "rstrip", "split", "rsplit", "splitlines", "join", "replace", "lower",
        "upper", "startswith", "endswith", "update", "pop", "add", "clear",
        "copy", "sort", "setdefault", "encode", "decode", "read", "write",
        "close", "count", "index", "find",
    }
)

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
        "out",
        "target",
        ".next",
        ".nuxt",
        ".turbo",
        "coverage",
        "htmlcov",
        "vendor",
        "eggs",
        ".eggs",
        "*.egg-info",
        "site-packages",
        ".tox",
        ".codelore",
        ".codelore_vault",
        ".codelore_obsidian_vault",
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
                {
                    "kind": "import",
                    "module": alias.name,
                    "name": alias.asname or "",
                    "level": 0,
                    "line": node.lineno,
                }
            )
    else:
        level = int(node.level or 0)
        module = node.module or ("." * level)
        for alias in node.names:
            imports.append(
                {
                    "kind": "from",
                    "module": module,
                    "name": alias.name,
                    "asname": alias.asname or "",
                    "level": level,
                    "line": node.lineno,
                }
            )


def _extract_calls(node: ast.AST, limit: int = MAX_CALLS_PER_FUNC) -> list[str]:
    """Collect deduplicated non-builtin callee names invoked inside ``node``."""
    seen: set[str] = set()
    calls: list[str] = []
    for child in ast.walk(node):
        if not isinstance(child, ast.Call):
            continue
        func = child.func
        callee = ""
        if isinstance(func, ast.Name):
            callee = func.id
        elif isinstance(func, ast.Attribute):
            callee = func.attr
        if not callee or len(callee) < 2 or callee in _PY_BUILTIN_CALLS or callee in seen:
            continue
        seen.add(callee)
        calls.append(callee)
        if len(calls) >= limit:
            break
    return calls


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
        "calls": _extract_calls(node),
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


_CONFIG_KEY_RE = re.compile(r"^[A-Z][A-Z0-9_]{3,40}$")
_POLY_CONFIG_KEY_RE = re.compile(r"""['"]([A-Z][A-Z0-9_]{3,40})['"]""")
_POLY_ERROR_STR_RE = re.compile(
    r"""(?:throw\s+new\s+\w+|errors\.New|fmt\.Errorf|panic!)\s*\(\s*['"]([^'"\n]{6,80})['"]"""
)
MAX_LITERALS_PER_FILE = 64


def _extract_python_literals(tree: ast.AST) -> list[str]:
    """Extract uppercase config keys, raised exception names, and error message strings."""
    found: list[str] = []
    seen: set[str] = set()

    def _add(val: str) -> None:
        cleaned = " ".join(val.strip().split())
        if len(cleaned) < 4 or cleaned in seen or len(found) >= MAX_LITERALS_PER_FILE:
            return
        seen.add(cleaned)
        found.append(cleaned[:90])

    for node in ast.walk(tree):
        if len(found) >= MAX_LITERALS_PER_FILE:
            break
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            s = node.value.strip()
            if _CONFIG_KEY_RE.match(s):
                _add(s)
        elif isinstance(node, ast.Raise) and node.exc is not None:
            exc = node.exc
            if isinstance(exc, ast.Call):
                if isinstance(exc.func, ast.Name):
                    _add(exc.func.id)
                elif isinstance(exc.func, ast.Attribute):
                    _add(exc.func.attr)
                for arg in exc.args[:2]:
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                        _add(arg.value)
            elif isinstance(exc, ast.Name):
                _add(exc.id)
        elif isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, str):
            s = node.slice.value.strip()
            if 4 <= len(s) <= 40 and ("_" in s or s.isupper()):
                _add(s)
    return found


def _extract_polyglot_literals(source: str) -> list[str]:
    """Extract uppercase config keys & thrown error strings for non-Python files."""
    found: list[str] = []
    seen: set[str] = set()
    for m in _POLY_CONFIG_KEY_RE.finditer(source):
        v = m.group(1)
        if v not in seen:
            seen.add(v)
            found.append(v)
            if len(found) >= MAX_LITERALS_PER_FILE:
                return found
    for m in _POLY_ERROR_STR_RE.finditer(source):
        v = " ".join(m.group(1).strip().split())
        if len(v) >= 6 and v not in seen:
            seen.add(v)
            found.append(v[:90])
            if len(found) >= MAX_LITERALS_PER_FILE:
                return found
    return found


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
    skeleton["references"] = _extract_calls(tree, limit=MAX_REFS_PER_FILE)
    literals = _extract_python_literals(tree)
    if literals:
        skeleton["literals"] = literals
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
        "references": [],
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


# Polyglot import extractors (zero external deps)
_JS_IMPORT_FROM_RE = re.compile(
    r"""^\s*(import|export)\s+(?:type\s+)?([\s\S]*?)\s+from\s+['"]([^'"]+)['"]""",
    re.MULTILINE,
)
_JS_SIDE_EFFECT_IMPORT_RE = re.compile(
    r"""^\s*import\s+['"]([^'"]+)['"]""",
    re.MULTILINE,
)
_JS_NAMED_BLOCK_RE = re.compile(r"\{([^}]*)\}")
_JS_REQUIRE_RE = re.compile(r"""\brequire\s*\(\s*['"]([^'"]+)['"]\s*\)""")
_GO_SINGLE_IMPORT_RE = re.compile(r"""^\s*import\s+(?:[A-Za-z_.]\w*\s+)?"([^"]+)" """, re.MULTILINE | re.VERBOSE)
_GO_BLOCK_IMPORT_RE = re.compile(r"""^\s*import\s*\(([\s\S]*?)\)""", re.MULTILINE)
_GO_QUOTED_SPEC_RE = re.compile(r'"([^"]+)"')
_RUST_USE_RE = re.compile(r"^\s*(?:pub\s+)?use\s+([A-Za-z_][\w:*{},\s]*?);", re.MULTILINE)
_RUST_MOD_RE = re.compile(r"^\s*(?:pub\s+)?mod\s+([A-Za-z_]\w*)\s*;", re.MULTILINE)
_JAVA_IMPORT_RE = re.compile(r"^\s*import\s+(?:static\s+)?([A-Za-z_][\w.]*)\s*;?", re.MULTILINE)
_C_INCLUDE_RE = re.compile(r'^\s*#\s*include\s+"([^"]+)"', re.MULTILINE)
_GENERIC_CALL_RE = re.compile(r"\b([A-Za-z_]\w{2,})\s*\(")
_JS_ARROW_FUNC_RE = re.compile(
    r"^[ \t]*(?:export\s+)?(?:const|let|var)\s+([A-Za-z_]\w*)\s*(?::[^=\n]+)?=\s*(?:async\s+)?(\([^)]*\))\s*(?::[^=>\n]+)?=>",
    re.MULTILINE,
)

_TS_BACKEND_CACHE: dict[str, Any] = {"checked": False, "get_parser": None}


def parser_backend_info() -> dict[str, Any]:
    """Report active AST parsing backend (stdlib ast + optional tree-sitter)."""
    if not _TS_BACKEND_CACHE["checked"]:
        _TS_BACKEND_CACHE["checked"] = True
        errors: list[str] = []
        ts_parser_cls: Any = None
        try:
            import tree_sitter as _ts_mod

            ts_parser_cls = getattr(_ts_mod, "Parser", None)
        except Exception as exc:
            errors.append(f"tree_sitter: {exc}")

        for mod_name in ("tree_sitter_language_pack", "tree_sitter_languages"):
            try:
                mod = __import__(mod_name)
                get_lang = getattr(mod, "get_language", None)
                get_parser_fn = getattr(mod, "get_parser", None)
                if callable(get_lang) and ts_parser_cls is not None:

                    def _make_parser(
                        lang: str,
                        _gl: Any = get_lang,
                        _pcls: Any = ts_parser_cls,
                    ) -> Any:
                        return _pcls(_gl(lang))

                    _TS_BACKEND_CACHE["get_parser"] = _make_parser
                    _TS_BACKEND_CACHE["provider"] = mod_name
                    break
                if callable(get_parser_fn):
                    _TS_BACKEND_CACHE["get_parser"] = get_parser_fn
                    _TS_BACKEND_CACHE["provider"] = mod_name
                    break
            except Exception as exc:
                errors.append(f"{mod_name}: {exc}")
                continue
        if errors and _TS_BACKEND_CACHE.get("get_parser") is None:
            _TS_BACKEND_CACHE["error"] = "; ".join(errors)
    has_ts = _TS_BACKEND_CACHE.get("get_parser") is not None
    out: dict[str, Any] = {
        "python": "stdlib.ast",
        "polyglot": f"tree-sitter ({_TS_BACKEND_CACHE.get('provider')})" if has_ts else "builtin-outline",
        "tree_sitter_available": has_ts,
    }
    if not has_ts and _TS_BACKEND_CACHE.get("error"):
        out["diagnostics"] = str(_TS_BACKEND_CACHE["error"])
    return out


def _try_treesitter_outline(skeleton: dict[str, Any], source: str, language: str) -> bool:
    """Use optional tree-sitter CST extraction when installed; return False to use builtin outline."""
    info = parser_backend_info()
    get_parser = _TS_BACKEND_CACHE.get("get_parser") if info["tree_sitter_available"] else None
    if not callable(get_parser):
        return False
    lang_map = {
        "typescript": "typescript",
        "javascript": "javascript",
        "go": "go",
        "rust": "rust",
        "java": "java",
        "c": "c",
        "cpp": "cpp",
    }
    ts_lang = lang_map.get(language)
    if not ts_lang:
        return False
    src_bytes = source.encode("utf-8", errors="replace")
    try:
        parser = get_parser(ts_lang)
        tree = parser.parse(src_bytes)
        root = tree.root_node
    except Exception:
        return False

    def _node_text(nd: Any) -> str:
        return src_bytes[int(nd.start_byte) : int(nd.end_byte)].decode("utf-8", errors="replace").strip()

    def _extract_name(nd: Any) -> str:
        name_nd = nd.child_by_field_name("name")
        if name_nd is not None:
            return _node_text(name_nd)
        # C/C++ function_definition stores name inside declarator -> function_declarator -> identifier
        decl = nd.child_by_field_name("declarator")
        while decl is not None:
            dtype = str(getattr(decl, "type", ""))
            if dtype in ("identifier", "field_identifier", "qualified_identifier"):
                return _node_text(decl)
            inner = decl.child_by_field_name("declarator")
            if inner is None:
                break
            decl = inner
        return ""

    def _extract_sig(nd: Any) -> str:
        params = nd.child_by_field_name("parameters")
        if params is None:
            decl = nd.child_by_field_name("declarator")
            if decl is not None:
                params = decl.child_by_field_name("parameters")
        if params is not None:
            raw = " ".join(_node_text(params).split())
            return raw[:120] if raw else "()"
        return "()"

    func_types = {
        "function_declaration",
        "function_definition",
        "method_declaration",
        "method_definition",
        "function_item",
    }
    class_types = {
        "class_declaration",
        "class_definition",
        "interface_declaration",
        "type_alias_declaration",
        "type_spec",
        "struct_item",
        "enum_item",
        "trait_item",
        "struct_specifier",
    }
    call_types = {"call_expression", "method_invocation"}

    seen_fn: set[str] = set()
    seen_cls: set[str] = set()
    calls_out: list[str] = []
    seen_calls: set[str] = set()

    stack: list[Any] = [root]
    while stack:
        node = stack.pop()
        ntype = str(getattr(node, "type", ""))

        # TS/JS arrow function bindings: `export const verifyJwt = (tok: string) => ...`
        if ntype == "variable_declarator" and language in ("typescript", "javascript"):
            val = node.child_by_field_name("value")
            vtype = str(getattr(val, "type", "")) if val is not None else ""
            if vtype in ("arrow_function", "function_expression", "function"):
                name = _extract_name(node)
                if name and name not in seen_fn and name not in _BRACE_LANG_KEYWORDS:
                    seen_fn.add(name)
                    s_line = int(node.start_point[0]) + 1
                    e_line = int(node.end_point[0]) + 1
                    skeleton["functions"].append(
                        {
                            "name": name,
                            "signature": _extract_sig(val),
                            "doc": "",
                            "line": s_line,
                            "lineno": s_line,
                            "end_lineno": e_line,
                            "type": "function",
                        }
                    )

        elif ntype in func_types:
            name = _extract_name(node)
            if name and name not in seen_fn and name not in _BRACE_LANG_KEYWORDS:
                seen_fn.add(name)
                s_line = int(node.start_point[0]) + 1
                e_line = int(node.end_point[0]) + 1
                skeleton["functions"].append(
                    {
                        "name": name,
                        "signature": _extract_sig(node),
                        "doc": "",
                        "line": s_line,
                        "lineno": s_line,
                        "end_lineno": e_line,
                        "type": "function",
                    }
                )

        elif ntype in class_types:
            name = _extract_name(node)
            if name and name not in seen_cls and name not in _BRACE_LANG_KEYWORDS:
                seen_cls.add(name)
                s_line = int(node.start_point[0]) + 1
                e_line = int(node.end_point[0]) + 1
                skeleton["classes"].append(
                    {
                        "name": name,
                        "doc": "",
                        "line": s_line,
                        "lineno": s_line,
                        "end_lineno": e_line,
                        "bases": [],
                        "methods": [],
                        "type": "class",
                    }
                )

        elif ntype in call_types and len(calls_out) < MAX_REFS_PER_FILE:
            fn_nd = node.child_by_field_name("function") or node.child_by_field_name("name")
            if fn_nd is not None:
                raw_call = _node_text(fn_nd)
                # Keep trailing identifier for `obj.method` or `pkg::fn`
                ident = raw_call.rsplit(".", 1)[-1].rsplit("::", 1)[-1].strip()
                if (
                    len(ident) >= 3
                    and ident.isidentifier()
                    and ident not in seen_calls
                    and ident not in _BRACE_LANG_KEYWORDS
                ):
                    seen_calls.add(ident)
                    calls_out.append(ident)

        for child in reversed(getattr(node, "children", ())):
            stack.append(child)

    skeleton["imports"] = _extract_polyglot_imports(source, language)
    if calls_out:
        skeleton["calls"] = calls_out
    skeleton["parser_backend"] = "tree-sitter"
    return bool(skeleton["functions"] or skeleton["classes"])


def _extract_polyglot_imports(source: str, language: str) -> list[dict[str, Any]]:
    """Extract module import records for JS/TS, Go, Rust, Java/Kotlin, and C/C++."""
    imports: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()

    def _add(kind: str, module: str, name: str, pos: int, alias: str = "") -> None:
        mod = module.strip()
        if not mod:
            return
        key = (mod, name, alias)
        if key in seen:
            return
        seen.add(key)
        rec: dict[str, Any] = {
            "kind": kind,
            "module": mod,
            "name": name,
            "level": 0,
            "line": source.count("\n", 0, pos) + 1,
        }
        if alias and alias != name:
            rec["alias"] = alias
        imports.append(rec)

    if language in ("javascript", "typescript"):
        for m in _JS_IMPORT_FROM_RE.finditer(source):
            kw = m.group(1)
            clause = m.group(2)
            mod = m.group(3)
            kind = "reexport" if kw == "export" else "from"
            named_m = _JS_NAMED_BLOCK_RE.search(clause)
            added_named = False
            if named_m:
                for raw_item in named_m.group(1).split(","):
                    cleaned = re.sub(r"^\s*type\s+", "", raw_item.strip())
                    if not cleaned:
                        continue
                    if " as " in cleaned:
                        orig, alias = (p.strip() for p in cleaned.split(" as ", 1))
                        if orig:
                            _add(kind, mod, orig, m.start(0), alias=alias)
                            added_named = True
                    else:
                        _add(kind, mod, cleaned, m.start(0))
                        added_named = True
            if not added_named:
                _add(kind, mod, "", m.start(0))
        for m in _JS_SIDE_EFFECT_IMPORT_RE.finditer(source):
            _add("import", m.group(1), "", m.start(0))
        for m in _JS_REQUIRE_RE.finditer(source):
            _add("import", m.group(1), "", m.start(0))
    elif language == "go":
        for m in _GO_SINGLE_IMPORT_RE.finditer(source):
            _add("import", m.group(1), "", m.start(0))
        for blk in _GO_BLOCK_IMPORT_RE.finditer(source):
            base_pos = blk.start(1)
            for qm in _GO_QUOTED_SPEC_RE.finditer(blk.group(1)):
                _add("import", qm.group(1), "", base_pos + qm.start(0))
    elif language == "rust":
        for m in _RUST_USE_RE.finditer(source):
            spec = re.sub(r"\s+", "", m.group(1))
            if "{" in spec:
                prefix, rest = spec.split("{", 1)
                prefix = prefix.rstrip(":")
                for item in rest.rstrip("}").split(","):
                    leaf = item.split("as", 1)[0].strip()
                    if leaf:
                        _add("from", f"{prefix}::{leaf}" if prefix else leaf, leaf, m.start(0))
            else:
                parts = [p for p in spec.split("::") if p]
                leaf = parts[-1] if parts else ""
                _add("from", spec, leaf, m.start(0))
        for m in _RUST_MOD_RE.finditer(source):
            mod_name = m.group(1)
            _add("import", f"self::{mod_name}", mod_name, m.start(0))
    elif language in ("java", "kotlin"):
        for m in _JAVA_IMPORT_RE.finditer(source):
            spec = m.group(1)
            leaf = spec.rsplit(".", 1)[-1]
            _add("import", spec, "" if leaf == "*" else leaf, m.start(0))
    elif language in ("c", "cpp"):
        for m in _C_INCLUDE_RE.finditer(source):
            _add("import", m.group(1), "", m.start(0))

    return imports


def _find_brace_end_line(source: str, open_pos: int, start_line: int) -> int:
    """Find the 1-based closing-brace line for a declaration starting near ``open_pos``."""
    brace_pos = source.find("{", open_pos)
    if brace_pos == -1:
        return start_line
    # Guard: opening brace must be close to the signature
    if source.count("\n", open_pos, brace_pos) > 8:
        return start_line
    depth = 0
    in_str: str | None = None
    escaped = False
    n = len(source)
    i = brace_pos
    while i < n:
        ch = source[i]
        if in_str is not None:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == in_str:
                in_str = None
        else:
            if ch in ('"', "'", "`"):
                in_str = ch
            elif ch == "/" and i + 1 < n and source[i + 1] == "/":
                nl = source.find("\n", i + 2)
                if nl == -1:
                    break
                i = nl
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return source.count("\n", 0, i) + 1
        i += 1
    return start_line


def _generic_outline(
    skeleton: dict[str, Any], source: str, relpath: str, language: str
) -> None:
    """Deterministic brace-language outline: optional tree-sitter CST or builtin outline."""
    literals = _extract_polyglot_literals(source)
    if literals:
        skeleton["literals"] = literals
    if _try_treesitter_outline(skeleton, source, language):
        return
    skeleton["imports"] = _extract_polyglot_imports(source, language)

    seen_functions: set[str] = set()
    for m in _BRACE_LANG_FUNC_RE.finditer(source):
        pos = m.start(0)
        name = m.group(1)
        signature = m.group(2)
        if name in _BRACE_LANG_KEYWORDS:
            continue
        if name in seen_functions:
            continue
        seen_functions.add(name)
        start_line = source.count("\n", 0, pos) + 1
        end_line = _find_brace_end_line(source, m.end(2), start_line)
        skeleton["functions"].append(
            {
                "name": name,
                "signature": signature.strip(),
                "doc": "",
                "line": start_line,
                "lineno": start_line,
                "end_lineno": end_line,
                "type": "function",
            }
        )
    if language in ("javascript", "typescript"):
        for m in _JS_ARROW_FUNC_RE.finditer(source):
            pos = m.start(0)
            name = m.group(1)
            signature = m.group(2)
            if name in _BRACE_LANG_KEYWORDS or name in seen_functions:
                continue
            seen_functions.add(name)
            start_line = source.count("\n", 0, pos) + 1
            end_line = _find_brace_end_line(source, m.end(2), start_line)
            skeleton["functions"].append(
                {
                    "name": name,
                    "signature": signature.strip(),
                    "doc": "",
                    "line": start_line,
                    "lineno": start_line,
                    "end_lineno": end_line,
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
            start_line = source.count("\n", 0, line_no) + 1
            skeleton["functions"].append(
                {
                    "name": name,
                    "signature": "(...)",
                    "doc": "",
                    "line": start_line,
                    "lineno": start_line,
                    "end_lineno": start_line,
                    "type": "function",
                }
            )
    for m in _BRACE_LANG_CLASS_RE.finditer(source):
        pos = m.start(0)
        name = m.group(2)
        start_line = source.count("\n", 0, pos) + 1
        end_line = _find_brace_end_line(source, m.end(2), start_line)
        skeleton["classes"].append(
            {
                "name": name,
                "doc": "",
                "line": start_line,
                "lineno": start_line,
                "end_lineno": end_line,
                "type": "class",
                "methods": [],
            }
        )
    for line_no, name in (
        (m.start(0), m.group(1)) for m in _BRACE_LANG_VAR_RE.finditer(source)
    ):
        if name in _BRACE_LANG_KEYWORDS:
            continue
        start_line = source.count("\n", 0, line_no) + 1
        skeleton["variables"].append(
            {
                "name": name,
                "type": "declared",
                "line": start_line,
                "lineno": start_line,
            }
        )

    # Lightweight call references for cross-file symbol graph
    refs: list[str] = []
    seen_refs: set[str] = set()
    for m in _GENERIC_CALL_RE.finditer(source):
        callee = m.group(1)
        if callee in _BRACE_LANG_KEYWORDS or callee in _PY_BUILTIN_CALLS or callee in seen_refs:
            continue
        seen_refs.add(callee)
        refs.append(callee)
        if len(refs) >= MAX_REFS_PER_FILE:
            break
    skeleton["references"] = refs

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
        for key in list(data)[:200]:
            skeleton["variables"].append(
                {"name": str(key), "type": "key", "line": 1}
            )
    elif isinstance(data, list) and data:
        first = data[0]
        if isinstance(first, dict):
            for key in list(first)[:200]:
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
    """Load the AST cache (SQLite WAL primary, JSON fallback); empty if missing/corrupt."""
    db_file = db_path_for(cache_path)
    if db_file.is_file():
        with contextlib.suppress(Exception):
            store = SQLiteCacheStore(db_file)
            store.sync_from_json_if_modified(cache_path, SCHEMA_VERSION)
            return store.load_all(SCHEMA_VERSION)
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
    """Persist cache to SQLite WAL (plus JSON mirror for small <=250-file repos)."""
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    raw_files = cache.get("files")
    files: dict[str, Any] = raw_files if isinstance(raw_files, dict) else {}
    ver = str(cache.get("version") or SCHEMA_VERSION)
    store = SQLiteCacheStore(db_path_for(cache_path))
    store.replace_all(ver, files)
    if len(files) <= JSON_MIRROR_MAX_FILES:
        _atomic_write_json(cache_path, cache)
        store.record_json_sig(cache_path)


def _hash_from_raw(abs_path_str: str, mtime_ns: int, size: int, raw: bytes) -> str:
    """Compute the same deterministic fingerprint as :func:`_hash_file` from already-read bytes."""
    h = hashlib.sha256()
    h.update(abs_path_str.encode("utf-8"))
    h.update(str(mtime_ns).encode("ascii"))
    h.update(str(size).encode("ascii"))
    if len(raw) <= 4096:
        h.update(raw)
    else:
        h.update(raw[:4096])
        h.update(raw[-4096:])
    return h.hexdigest()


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


def _load_gitignore_patterns(workspace: Path) -> tuple[str, ...]:
    """Read simple glob patterns from ``workspace/.gitignore`` if present."""
    gi = workspace / ".gitignore"
    if not gi.is_file():
        return ()
    patterns: list[str] = []
    try:
        for raw in gi.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or line.startswith("!"):
                continue
            cleaned = line.lstrip("/").rstrip("/")
            if cleaned:
                patterns.append(cleaned)
    except OSError:
        return ()
    return tuple(patterns)


class ASTEngine:
    """Scans a workspace, extracts AST sidecars, and maintains the cache."""

    def __init__(self, workspace: str | Path, extra_ignores: Iterable[str] = ()):
        self.workspace = Path(workspace).resolve()
        if not self.workspace.is_dir():
            raise NotADirectoryError(f"Workspace not found: {self.workspace}")
        self.cache_dir = self.workspace / CACHE_DIR_NAME
        self.cache_file = self.cache_dir / AST_CACHE_FILENAME
        self.sqlite_cache_file = db_path_for(self.cache_file)
        self._store: SQLiteCacheStore | None = None
        self._ignored = DEFAULT_IGNORED_DIRS | set(extra_ignores)
        self._gitignore_patterns = _load_gitignore_patterns(self.workspace)
        # revision-keyed in-memory snapshot for fast repeated rank/lookup reads
        self._mem_rev: int | None = None
        self._mem_files: dict[str, Any] | None = None

    def _get_store(self) -> SQLiteCacheStore:
        if self._store is None:
            self._store = SQLiteCacheStore(self.sqlite_cache_file)
        return self._store

    def cache_revision(self) -> int:
        """Monotonic revision number incremented whenever cached skeletons change."""
        if not self.sqlite_cache_file.is_file() and not self.cache_file.is_file():
            return 0
        store = self._get_store()
        store.sync_from_json_if_modified(self.cache_file, SCHEMA_VERSION)
        return store.revision()

    def fts_candidates(self, query_tokens: list[str], *, limit: int = 300) -> list[tuple[str, float]]:
        """Query compiled-C SQLite FTS5 index for top candidate files."""
        if not self.sqlite_cache_file.is_file():
            return []
        store = self._get_store()
        if not store.fts5_enabled:
            return []
        return store.fts_search(query_tokens, limit=limit)

    def _is_gitignored(self, rel_posix: str, name: str) -> bool:
        for pat in self._gitignore_patterns:
            if "/" in pat:
                if fnmatch.fnmatchcase(rel_posix, pat) or rel_posix.startswith(pat + "/"):
                    return True
            else:
                if fnmatch.fnmatchcase(name, pat) or fnmatch.fnmatchcase(rel_posix, pat):
                    return True
        return False

    def _iter_source_files(self) -> Iterable[Path]:
        for dirpath, dirnames, filenames in os.walk(self.workspace):
            rel_dir = Path(dirpath).relative_to(self.workspace).as_posix()
            # prune ignored directories in-place
            kept_dirs: list[str] = []
            for d in sorted(dirnames):
                if d in self._ignored:
                    continue
                if any(fnmatch.fnmatchcase(d, pat) for pat in self._ignored if not pat.isidentifier()):
                    continue
                rel_d = d if rel_dir == "." else f"{rel_dir}/{d}"
                if self._gitignore_patterns and self._is_gitignored(rel_d, d):
                    continue
                kept_dirs.append(d)
            dirnames[:] = kept_dirs
            for name in sorted(filenames):
                ext = os.path.splitext(name)[1].lower()
                if ext not in LANGUAGE_EXTENSIONS:
                    continue
                rel_f = name if rel_dir == "." else f"{rel_dir}/{name}"
                if self._gitignore_patterns and self._is_gitignored(rel_f, name):
                    continue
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

    def scan(self, force: bool = False, *, workers: int = 0) -> ScanReport:
        """Scan workspace incrementally via SQLite WAL (parallelized on large cold scans)."""
        store = self._get_store()
        store.sync_from_json_if_modified(self.cache_file, SCHEMA_VERSION)
        cached_version, headers = store.load_headers()
        schema_stale = cached_version != SCHEMA_VERSION
        seen: set[str] = set()
        upserts: list[tuple[str, str, str, int, int, int, str]] = []
        mtime_updates: list[tuple[int, str]] = []
        report = ScanReport(workspace=str(self.workspace), cache_path=str(self.sqlite_cache_file))
        now_ns = time.time_ns()

        # Pass 1: fast stat check (skip untouched files >2s old with zero file open)
        pending: list[tuple[Path, str, os.stat_result]] = []
        for src in self._iter_source_files():
            rel = src.relative_to(self.workspace).as_posix()
            seen.add(rel)
            try:
                st = src.stat()
            except OSError as exc:
                report.errors += 1
                report.files.append(FileResult(path=rel, status="error", hash="", error=str(exc)))
                continue
            hdr = headers.get(rel)
            if (
                not force
                and not schema_stale
                and hdr is not None
                and hdr.schema == SCHEMA_VERSION
                and hdr.mtime_ns == st.st_mtime_ns
                and hdr.size == st.st_size
                and (now_ns - st.st_mtime_ns) > 2_000_000_000
            ):
                report.cached += 1
                report.files.append(
                    FileResult(
                        path=rel,
                        status="cached",
                        hash=hdr.file_hash,
                        symbol_count=hdr.symbol_count,
                    )
                )
                continue
            pending.append((src, rel, st))

        def _process_one(
            item: tuple[Path, str, os.stat_result],
        ) -> tuple[
            str,
            FileResult,
            tuple[str, str, str, int, int, int, str] | None,
            tuple[int, str] | None,
            bool,
        ]:
            src, rel, st = item
            hdr = headers.get(rel)
            try:
                raw = src.read_bytes()
                file_hash = _hash_from_raw(str(src), st.st_mtime_ns, st.st_size, raw)
                if (
                    not force
                    and not schema_stale
                    and hdr is not None
                    and hdr.file_hash == file_hash
                    and hdr.schema == SCHEMA_VERSION
                ):
                    mt_upd = (st.st_mtime_ns, rel) if hdr.mtime_ns != st.st_mtime_ns else None
                    return (
                        "cached",
                        FileResult(
                            path=rel,
                            status="cached",
                            hash=file_hash,
                            symbol_count=hdr.symbol_count,
                        ),
                        None,
                        mt_upd,
                        False,
                    )

                try:
                    source = raw.decode("utf-8")
                    encoding_used = "utf-8"
                except UnicodeDecodeError:
                    source = raw.decode("utf-8", errors="replace")
                    encoding_used = "utf-8-replace"
                source = source.lstrip("\ufeff")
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
                skeleton["mtime_ns"] = st.st_mtime_ns
                status = "error" if skeleton["parse_error"] else "parsed"
                preserve_sem = hdr is not None and hdr.file_hash == file_hash
                sym_count = self._symbol_count(skeleton)
                row = (
                    rel,
                    SCHEMA_VERSION,
                    file_hash,
                    st.st_mtime_ns,
                    st.st_size,
                    sym_count,
                    json.dumps(skeleton, ensure_ascii=False, separators=(",", ":")),
                )
                return (
                    status,
                    FileResult(
                        path=rel,
                        status=status,
                        hash=file_hash,
                        symbol_count=sym_count,
                        error=skeleton["parse_error"],
                    ),
                    row,
                    None,
                    preserve_sem,
                )
            except (OSError, UnicodeError, RecursionError, MemoryError) as exc:
                return (
                    "error",
                    FileResult(path=rel, status="error", hash="", error=str(exc)),
                    None,
                    None,
                    False,
                )

        # Pass 2: overlap file I/O + AST parsing across worker threads on larger batches
        max_workers = workers if workers > 0 else min(8, os.cpu_count() or 1)
        if max_workers > 1 and len(pending) >= 64:
            with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
                outcomes = list(pool.map(_process_one, pending))
        else:
            outcomes = [_process_one(item) for item in pending]

        for status, f_res, row, mt_upd, preserve_sem in outcomes:
            if status == "cached":
                report.cached += 1
            elif status == "error":
                report.errors += 1
            else:
                report.parsed += 1
            if mt_upd is not None:
                mtime_updates.append(mt_upd)
            if row is not None:
                if preserve_sem:
                    prev_skel = store.get_skeleton(row[0])
                    if prev_skel and isinstance(prev_skel.get("semantic"), dict):
                        skel_obj = json.loads(row[6])
                        skel_obj["semantic"] = prev_skel["semantic"]
                        row = (
                            row[0],
                            row[1],
                            row[2],
                            row[3],
                            row[4],
                            row[5],
                            json.dumps(skel_obj, ensure_ascii=False, separators=(",", ":")),
                        )
                upserts.append(row)
            report.files.append(f_res)

        # prune deleted files
        stale = [k for k in headers if k not in seen]

        store.apply_delta(
            version=SCHEMA_VERSION,
            upserts=upserts,
            deletes=stale,
            mtime_updates=mtime_updates,
        )
        # Keep backwards-compatible JSON mirror for small workspaces (<= 250 files)
        if len(seen) <= JSON_MIRROR_MAX_FILES and (upserts or stale or not self.cache_file.is_file()):
            _atomic_write_json(self.cache_file, store.load_all(SCHEMA_VERSION))
            store.record_json_sig(self.cache_file)

        # Refresh in-memory read snapshot
        self._mem_rev = None
        self._mem_files = None
        return report

    def _cached_files_map(self) -> dict[str, Any]:
        """Fast revision-keyed read snapshot of cached skeletons."""
        if not self.sqlite_cache_file.is_file() and not self.cache_file.is_file():
            self._mem_rev = None
            self._mem_files = None
            return {}
        store = self._get_store()
        store.sync_from_json_if_modified(self.cache_file, SCHEMA_VERSION)
        rev = store.revision()
        if self._mem_rev == rev and self._mem_files is not None:
            return self._mem_files
        files = store.load_all(SCHEMA_VERSION)["files"]
        result = files if isinstance(files, dict) else {}
        self._mem_rev = rev
        self._mem_files = result
        return result

    def get_skeleton(self, relpath: str) -> dict[str, Any] | None:
        """Retrieve a cached skeleton by workspace-relative path."""
        files = self._cached_files_map()
        skeleton = files.get(relpath.replace("\\", "/"))
        return skeleton if isinstance(skeleton, dict) else None

    def all_skeletons(self) -> dict[str, Any]:
        """Retrieve all cached skeletons keyed by relative path."""
        return self._cached_files_map()


def _snapshot_workspace_files(engine: ASTEngine) -> dict[str, tuple[int, int]]:
    snap: dict[str, tuple[int, int]] = {}
    for p in engine._iter_source_files():
        try:
            st = p.stat()
            rel = p.relative_to(engine.workspace).as_posix()
            snap[rel] = (st.st_mtime_ns, st.st_size)
        except OSError:
            continue
    return snap


def watch_workspace(
    workspace: str | Path,
    *,
    interval: float = 1.0,
    max_cycles: int | None = None,
    on_change: Callable[[dict[str, Any]], None] | None = None,
    quiet: bool = False,
) -> dict[str, Any]:
    """Continuously watch a workspace and incrementally refresh SQLite WAL + FTS5.

    Pure stdlib polling (zero native watchdog deps). Pass ``max_cycles`` for
    bounded/testable execution.
    """
    engine = ASTEngine(workspace)
    t0 = time.perf_counter()
    init_report = engine.scan(force=False)
    init_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    prev = _snapshot_workspace_files(engine)

    if not quiet:
        print(
            f"[watch] indexed {len(prev)} files "
            f"(parsed={init_report.parsed}, cached={init_report.cached}, {init_ms} ms)"
        )
        print(f"[watch] watching {engine.workspace} every {interval:.2f}s (Ctrl+C to stop)...")

    events: list[dict[str, Any]] = []
    poll_sec = max(0.02, float(interval))
    cycles = 0
    try:
        while max_cycles is None or cycles < max_cycles:
            time.sleep(poll_sec)
            cycles += 1
            cur = _snapshot_workspace_files(engine)
            if cur == prev:
                continue
            added = sorted(set(cur) - set(prev))
            deleted = sorted(set(prev) - set(cur))
            modified = sorted(k for k in (set(cur) & set(prev)) if cur[k] != prev[k])
            prev = cur

            ts = time.perf_counter()
            rep = engine.scan(force=False)
            scan_ms = round((time.perf_counter() - ts) * 1000.0, 2)
            ev: dict[str, Any] = {
                "cycle": cycles,
                "added": added,
                "modified": modified,
                "deleted": deleted,
                "parsed": rep.parsed,
                "total_files": len(cur),
                "scan_ms": scan_ms,
            }
            events.append(ev)
            if on_change is not None:
                on_change(ev)
            if not quiet:
                print(
                    f"[watch] +{len(added)} ~{len(modified)} -{len(deleted)} "
                    f"-> rescanned {rep.parsed} file(s) in {scan_ms} ms ({len(cur)} total)"
                )
    except KeyboardInterrupt:
        if not quiet:
            print("\n[watch] stopped.")

    return {
        "workspace": str(engine.workspace),
        "cycles": cycles,
        "updates": len(events),
        "events": events,
        "total_files": len(prev),
    }
