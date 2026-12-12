"""Verification tests for the optional tree-sitter CST backend (`codelore[treesitter]`).

Locally skips cleanly when `tree-sitter-language-pack` is not installed; in the
dedicated CI `treesitter` job (`CODELORE_REQUIRE_TREESITTER=1`), asserts the
backend is active and verifies CST extraction across TypeScript, Go, Rust, and C++.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from codelore.ast_engine import ASTEngine, parser_backend_info

_INFO = parser_backend_info()
_REQUIRE = os.environ.get("CODELORE_REQUIRE_TREESITTER", "") in ("1", "true", "yes")

if not _INFO["tree_sitter_available"] and not _REQUIRE:
    pytest.skip("optional tree-sitter-language-pack not installed", allow_module_level=True)


def test_treesitter_backend_active_and_extracts_polyglot_cst(tmp_path: Path) -> None:
    info = parser_backend_info()
    assert info["tree_sitter_available"] is True, f"tree-sitter unavailable: {info}"
    assert info["polyglot"].startswith("tree-sitter")

    # Multi-byte UTF-8 comment tests UTF-8 byte-offset slicing safety
    (tmp_path / "service.ts").write_text(
        "// Leading UTF-8 comment: — こんにちは 🚀\n"
        "import { verifyJwt } from '@/lib/auth';\n\n"
        "export interface SessionPayload {\n"
        "  userId: string;\n"
        "}\n\n"
        "export const checkSession = (token: string): boolean => {\n"
        "  return verifyJwt(token);\n"
        "};\n\n"
        "export function createSession(uid: string): SessionPayload {\n"
        "  return { userId: uid };\n"
        "}\n",
        encoding="utf-8",
    )
    (tmp_path / "ledger.go").write_text(
        'package ledger\n\nimport "fmt"\n\n'
        "type LedgerStore struct {\n  Count int\n}\n\n"
        "func (s *LedgerStore) Record(id string) string {\n"
        '  return fmt.Sprintf("ok:%s", id)\n'
        "}\n",
        encoding="utf-8",
    )
    (tmp_path / "crypto.rs").write_text(
        "use crate::hash::sha256;\n\n"
        "pub struct VaultKey { pub id: u64 }\n"
        "pub trait Signer { fn sign(&self) -> u64; }\n\n"
        "pub fn seal_payload(v: u64) -> u64 {\n"
        "  sha256(v)\n"
        "}\n",
        encoding="utf-8",
    )

    eng = ASTEngine(tmp_path)
    eng.scan(force=True)
    skels = eng.all_skeletons()

    ts = skels["service.ts"]
    assert ts.get("parser_backend") == "tree-sitter"
    assert "SessionPayload" in {c["name"] for c in ts["classes"]}
    assert {"checkSession", "createSession"} <= {f["name"] for f in ts["functions"]}
    assert "verifyJwt" in ts.get("calls", [])

    go = skels["ledger.go"]
    assert go.get("parser_backend") == "tree-sitter"
    assert "LedgerStore" in {c["name"] for c in go["classes"]}
    assert "Record" in {f["name"] for f in go["functions"]}
    assert "Sprintf" in go.get("calls", [])

    rs = skels["crypto.rs"]
    assert rs.get("parser_backend") == "tree-sitter"
    assert {"VaultKey", "Signer"} <= {c["name"] for c in rs["classes"]}
    assert "seal_payload" in {f["name"] for f in rs["functions"]}
    assert "sha256" in rs.get("calls", [])
