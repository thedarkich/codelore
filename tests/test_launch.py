"""Tests for launch-readiness features: offline guard + `init` composite CLI.

All network/Ollama interaction is mocked per project conventions.
"""
from __future__ import annotations

import pytest

from codelore.llm_client import (
    ENV_OFFLINE,
    ENV_OLLAMA_URL,
    OllamaClient,
    OllamaError,
    _assert_local,
)


class TestOfflineGuard:
    def test_blocks_remote_url_when_offline(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv(ENV_OFFLINE, "1")
        monkeypatch.setenv(ENV_OLLAMA_URL, "http://example.com:11434")
        with pytest.raises(OllamaError):
            OllamaClient()

    def test_allows_localhost_when_offline(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv(ENV_OFFLINE, "1")
        monkeypatch.setenv(ENV_OLLAMA_URL, "http://localhost:11434")
        client = OllamaClient()  # must not raise
        assert client.base_url == "http://localhost:11434"

    def test_allows_127_when_offline(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv(ENV_OFFLINE, "1")
        monkeypatch.setenv(ENV_OLLAMA_URL, "http://127.0.0.1:11434")
        OllamaClient()

    def test_no_guard_when_offline_unset(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv(ENV_OFFLINE, raising=False)
        monkeypatch.setenv(ENV_OLLAMA_URL, "http://example.com:11434")
        OllamaClient()  # allowed without the env flag

    def test_assert_local_rejects_remote(self) -> None:
        with pytest.raises(OllamaError):
            _assert_local("https://192.0.2.10:11434")

    def test_assert_local_accepts_loopback(self) -> None:
        _assert_local("http://[::1]:11434")  # IPv6 loopback allowed


class TestInitCommand:
    def test_init_scans_and_reports(self, tmp_path, monkeypatch: pytest.MonkeyPatch, capsys) -> None:
        (tmp_path / "mod.py").write_text("def foo():\n    return 1\n", encoding="utf-8")
        from codelore.__main__ import main

        # Force health check to fail so init skips the LLM-dependent stages (no network).
        monkeypatch.setattr(OllamaClient, "healthy", lambda self, timeout=3.0: False)
        rc = main(["init", str(tmp_path)])
        out = capsys.readouterr().out
        assert rc == 0, out
        assert "[ast]" in out and "parsed=1" in out
        assert "ollama unreachable" in out.lower()  # semantic skipped gracefully

    def test_init_parser_registered(self) -> None:
        from codelore.__main__ import build_parser

        parser = build_parser()
        args = parser.parse_args(["init", ".", "--force"])
        assert args.cmd == "init"
        assert args.force is True


class TestStatusCommand:
    def test_status_with_config_file_does_not_crash(
        self, tmp_path, monkeypatch: pytest.MonkeyPatch, capsys
    ) -> None:
        """Regression: `status` has no positional workspace arg, so config
        resolution must not touch ``args.workspace``."""
        cfg = tmp_path / "codelore.json"
        cfg.write_text('{"model": {"decoder": "x"}}', encoding="utf-8")
        monkeypatch.setattr(OllamaClient, "healthy", lambda self, timeout=3.0: False)
        from codelore.__main__ import main

        # Backend health is mocked off; the point is that it fails
        # gracefully instead of AttributeError-ing before the health check.
        rc = main(["status", "--config", str(cfg)])
        out = capsys.readouterr().out
        assert rc == 1
        assert "unreachable" in out.lower()
