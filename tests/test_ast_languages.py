"""Multi-language extraction tests: regex outlines for brace languages,
JSON keys, and the extension registry used by the scanner."""
from __future__ import annotations

import tempfile
from pathlib import Path

from codelore.ast_engine import (
    LANGUAGE_EXTENSIONS,
    ASTEngine,
    extract_skeleton_for_language,
)

JS_SOURCE = """// Cache service for the web app.
export class CacheService {
  async get(key) {
    return this.store.get(key);
  }
}

export function normalizeKey(key) {
  return key.trim().toLowerCase();
}

const DEFAULT_TTL = 3600;
let activeEntries = 0;
"""

TS_SOURCE = """interface CacheEntry {
  key: string;
  value: unknown;
}

export async function loadEntry(key: string): Promise<CacheEntry | null> {
  return cache.get(key);
}
"""

GO_SOURCE = """// Package store manages the cache.
package store

type Cache struct {
    keyspace map[string]string
}

func (c *Cache) Lookup(key string) (string, bool) {
    v, ok := c.keyspace[key]
    return v, ok
}
"""

JSON_SOURCE = """{
  "name": "codelore",
  "version": "1.2.0",
  "license": "MIT"
}
"""


def _skel(source: str, path: str, lang: str) -> dict:
    return extract_skeleton_for_language(
        source=source,
        relpath=path,
        file_hash="x" * 64,
        mtime=0.0,
        size=len(source),
        language=lang,
    )


def test_js_outline_detects_class_function_variables() -> None:
    skel = _skel(JS_SOURCE, "cache.js", "javascript")
    assert skel["language"] == "javascript"
    assert not skel["parse_error"]
    names = {fn["name"] for fn in skel["functions"]}
    assert {"get", "normalizeKey"} <= names
    classes = {c["name"] for c in skel["classes"]}
    assert "CacheService" in classes
    vars_ = {v["name"] for v in skel["variables"]}
    assert {"DEFAULT_TTL", "activeEntries"} <= vars_
    assert skel["module_doc"] and "Cache service" in skel["module_doc"]


def test_ts_outline_interface_and_async_fn() -> None:
    skel = _skel(TS_SOURCE, "store.ts", "typescript")
    assert not skel["parse_error"]
    classes = {c["name"] for c in skel["classes"]}
    assert "CacheEntry" in classes
    assert any(fn["name"] == "loadEntry" for fn in skel["functions"])


def test_go_outline_struct_and_method() -> None:
    skel = _skel(GO_SOURCE, "store.go", "go")
    assert not skel["parse_error"]
    classes = {c["name"] for c in skel["classes"]}
    assert "Cache" in classes
    assert any(fn["name"] == "Lookup" for fn in skel["functions"])


def test_json_outline_top_level_keys() -> None:
    skel = _skel(JSON_SOURCE, "meta.json", "json")
    assert not skel["parse_error"]
    vars_ = {v["name"] for v in skel["variables"]}
    assert {"name", "version", "license"} <= vars_


def test_keyword_lines_are_not_functions() -> None:
    control = "if (ready) {\n  console.log('x');\n}\nfor (let i = 0; i < 3; i++) {\n  tick();\n}\n"
    skel = _skel(control, "flow.js", "javascript")
    assert not skel["functions"], f"control structures leaked: {skel['functions']}"


def test_scanner_indexes_multiple_languages() -> None:
    root = Path(tempfile.mkdtemp(prefix="codelore_langs_"))
    (root / "app.py").write_text("def run():\n    pass\n", encoding="utf-8")
    (root / "ui.js").write_text(JS_SOURCE, encoding="utf-8")
    (root / "data.json").write_text(JSON_SOURCE, encoding="utf-8")
    (root / "README.md").write_text("# docs", encoding="utf-8")
    engine = ASTEngine(root)
    rep = engine.scan(force=True)
    assert rep.parsed == 3 and rep.total == 3
    skels = engine.all_skeletons()
    assert skels["app.py"]["language"] == "python"
    assert skels["ui.js"]["language"] == "javascript"
    assert skels["data.json"]["language"] == "json"
    # signature() must also cover all languages (drives GUI watch mode)
    sig_paths = {p for p, _m, _s in engine.signature()}
    assert {"app.py", "ui.js", "data.json"} <= sig_paths


def test_sql_outline_objects() -> None:
    src = (
        "CREATE TABLE users (id INT PRIMARY KEY, email TEXT);\n"
        "CREATE VIEW active_users AS SELECT * FROM users;\n"
        "CREATE FUNCTION touch_user(uid INT) RETURNS VOID AS $$ BEGIN NULL; END $$;\n"
    )
    skel = _skel(src, "schema.sql", "sql")
    assert not skel["parse_error"]
    classes = {c["name"]: c["type"] for c in skel["classes"]}
    assert classes.get("users") == "table"
    assert classes.get("active_users") == "view"
    assert any(fn["name"] == "touch_user" for fn in skel["functions"])


def test_empty_non_python_files_are_not_errors() -> None:
    for lang, src in (
        ("javascript", "// just a comment\n"),
        ("shell", "#!/bin/bash\n"),
        ("go", "// Package stub\npackage stub\n"),
    ):
        skel = _skel(src, "stub", lang)
        assert skel["parse_error"] is None, f"{lang}: {skel['parse_error']}"


def test_cpp_namespace_and_class() -> None:
    src = (
        "namespace codelore {\n"
        "class Router {\n"
        "public:\n"
        "  void answer(int q) {}\n"
        "};\n"
        "}  // namespace codelore\n"
    )
    skel = _skel(src, "router.hpp", "cpp")
    assert not skel["parse_error"]
    classes = {c["name"] for c in skel["classes"]}
    assert {"codelore", "Router"} <= classes
    assert any(fn["name"] == "answer" for fn in skel["functions"])


def test_lua_local_function_and_var() -> None:
    src = (
        "local DEFAULT_TIMEOUT = 30\n"
        "local function fetchData(url)\n"
        "  return url\n"
        "end\n"
    )
    skel = _skel(src, "api.lua", "lua")
    assert not skel["parse_error"]
    assert any(fn["name"] == "fetchData" for fn in skel["functions"])
    assert any(v["name"] == "DEFAULT_TIMEOUT" for v in skel["variables"])


def test_ruby_def_and_self_method() -> None:
    src = (
        "class Vault\n"
        "  def unlock(key)\n"
        "    true\n"
        "  end\n"
        "  def self.default_key\n"
        "    'main'\n"
        "  end\n"
        "end\n"
    )
    skel = _skel(src, "vault.rb", "ruby")
    assert not skel["parse_error"]
    names = {fn["name"] for fn in skel["functions"]}
    assert {"unlock", "default_key"} <= names
    assert "Vault" in {c["name"] for c in skel["classes"]}


def test_bom_files_parse_cleanly() -> None:
    import tempfile

    root = Path(tempfile.mkdtemp(prefix="codelore_bom_"))
    (root / "app.py").write_bytes(b"\xef\xbb\xbfdef main():\n    return 1\n")
    (root / "ui.js").write_bytes(b"\xef\xbb\xbfexport function onLoad() {}\n")
    engine = ASTEngine(root)
    rep = engine.scan(force=True)
    assert rep.parsed == 2 and rep.errors == 0, f"parsed={rep.parsed} errors={rep.errors}"
    assert engine.all_skeletons()["app.py"]["functions"][0]["name"] == "main"
    assert engine.all_skeletons()["ui.js"]["functions"][0]["name"] == "onLoad"


def test_force_rescan_preserves_valid_semantic_summaries() -> None:
    import tempfile

    root = Path(tempfile.mkdtemp(prefix="codelore_sempreserve_"))
    (root / "app.py").write_text("def main():\n    return 1\n", encoding="utf-8")
    engine = ASTEngine(root)
    engine.scan(force=True)
    cache = engine.cache_file
    import json

    data = json.loads(cache.read_text(encoding="utf-8"))
    data["files"]["app.py"]["semantic"] = {"hash": data["files"]["app.py"]["hash"], "model": "m", "summary": "s"}
    cache.write_text(json.dumps(data), encoding="utf-8")

    engine.scan(force=True)  # unchanged file, forced re-parse
    fresh = engine.all_skeletons()["app.py"]
    assert fresh.get("semantic", {}).get("summary") == "s", "summary must survive a forced rescan"
    # and a CHANGED file drops the stale summary
    (root / "app.py").write_text("def main():\n    return 2\n", encoding="utf-8")
    engine.scan(force=True)
    assert "semantic" not in engine.all_skeletons()["app.py"], "stale summary must be dropped on change"


def test_language_extension_registry_covers_common_languages() -> None:
    for ext in (".py", ".js", ".ts", ".tsx", ".java", ".go", ".rs", ".cs",
                ".cpp", ".c", ".json", ".rb", ".php", ".lua", ".swift", ".sql"):
        assert ext in LANGUAGE_EXTENSIONS, f"{ext} missing from registry"
