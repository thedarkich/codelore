"""Config layer: precedence (defaults < file < env), parsing, validation."""
from __future__ import annotations

import json

import pytest

from codelore.config import CodeloreConfig
from codelore.llm_client import (
    DEFAULT_BASE_URL,
    DEFAULT_DECODER_MODEL,
    DEFAULT_ENCODER_MODEL,
    ENV_DECODER_MODEL,
    ENV_ENCODER_MODEL,
    ENV_OLLAMA_URL,
)

TOML_TEXT = """
[server]
backend = "openai"
base_url = "http://localhost:8000/v1"
api_key = "sk-test"

[model]
encoder = "qwen2.5-3b-instruct"
decoder = "qwen2.5-14b-instruct"
embed = "bge-m3"
extra = { num_ctx = 8192 }
"""


def _tmp_config(tmp_path, text: str, suffix: str):
    p = tmp_path / f"codelore{suffix}"
    p.write_text(text, encoding="utf-8")
    return p


class TestDefaultsAndEnv:
    def test_defaults_preserve_v1_behavior(self):
        cfg = CodeloreConfig.defaults()
        assert cfg.backend == "ollama"
        assert cfg.base_url == DEFAULT_BASE_URL
        assert cfg.encoder_model == DEFAULT_ENCODER_MODEL
        assert cfg.decoder_model == DEFAULT_DECODER_MODEL
        assert cfg.embed_model == ""
        assert cfg.offline is False
        assert cfg.is_ollama

    def test_env_overrides_file(self, monkeypatch, tmp_path):
        p = _tmp_config(tmp_path, TOML_TEXT, ".toml")
        monkeypatch.setenv(ENV_DECODER_MODEL, "env-decoder")
        monkeypatch.setenv(ENV_OLLAMA_URL, "http://env:11434")
        cfg = CodeloreConfig.load(tmp_path, config_file=p)
        # file value for encoder stays, env wins for decoder/url
        assert cfg.encoder_model == "qwen2.5-3b-instruct"
        assert cfg.decoder_model == "env-decoder"
        assert cfg.base_url == "http://env:11434"
        # backend from file is preserved by env overlay (no env var for it)
        assert cfg.backend == "openai"

    def test_file_beats_defaults(self, tmp_path):
        p = _tmp_config(tmp_path, TOML_TEXT, ".toml")
        cfg = CodeloreConfig.load(tmp_path, config_file=p)
        assert cfg.backend == "openai"
        assert cfg.base_url == "http://localhost:8000/v1"
        assert cfg.api_key == "sk-test"
        assert cfg.encoder_model == "qwen2.5-3b-instruct"
        assert cfg.decoder_model == "qwen2.5-14b-instruct"
        assert cfg.embed_model == "bge-m3"
        assert cfg.extra == {"num_ctx": 8192}
        assert not cfg.is_ollama

    def test_offline_flag_from_file(self, tmp_path):
        text = TOML_TEXT.replace("backend = \"openai\"", "backend = \"openai\"\noffline = true")
        p = _tmp_config(tmp_path, text, ".toml")
        cfg = CodeloreConfig.load(tmp_path, config_file=p)
        assert cfg.offline is True


class TestFileLoading:
    def test_json_config(self, tmp_path):
        data = {
            "server": {"backend": "openai", "base_url": "http://localhost:1234/v1"},
            "model": {"encoder": "small-enc", "decoder": "big-dec", "embed": "emb"},
        }
        p = _tmp_config(tmp_path, json.dumps(data), ".json")
        cfg = CodeloreConfig.from_file(p)
        assert cfg.backend == "openai"
        assert cfg.encoder_model == "small-enc"
        assert cfg.decoder_model == "big-dec"
        assert cfg.embed_model == "emb"

    def test_missing_file_raises(self, tmp_path):
        with pytest.raises(ValueError, match="cannot read config file"):
            CodeloreConfig.from_file(tmp_path / "nope.toml")

    def test_bad_json_raises(self, tmp_path):
        p = _tmp_config(tmp_path, "{not json", ".json")
        with pytest.raises(ValueError, match="invalid JSON"):
            CodeloreConfig.from_file(p)

    def test_find_discovers_workspace_config(self, tmp_path):
        p = tmp_path / "codelore.json"
        p.write_text('{"model": {"decoder": "ws-dec"}}', encoding="utf-8")
        cfg = CodeloreConfig.find(tmp_path)
        assert cfg is not None
        assert cfg.decoder_model == "ws-dec"

    def test_explicit_env_path_wins_over_workspace_file(self, tmp_path, monkeypatch):
        explicit = tmp_path / "explicit.toml"
        explicit.write_text('[model]\ndecoder = "explicit-dec"\n', encoding="utf-8")
        (tmp_path / "codelore.toml").write_text('[model]\ndecoder = "ws-dec"\n', encoding="utf-8")
        monkeypatch.setenv("CODELORE_CONFIG", str(explicit))
        cfg = CodeloreConfig.find(tmp_path)
        assert cfg.decoder_model == "explicit-dec"


class TestValidation:
    def test_unknown_backend_raises(self):
        with pytest.raises(ValueError, match="unknown backend"):
            CodeloreConfig(backend="wat").validate()

    def test_empty_models_raise(self):
        with pytest.raises(ValueError, match="decoder model must not be empty"):
            CodeloreConfig(decoder_model="").validate()

    def test_openai_without_url_raises(self):
        with pytest.raises(ValueError, match="base_url"):
            CodeloreConfig(backend="openai", base_url="").validate()


class TestRoundTrip:
    def test_to_dict_hides_api_key(self, tmp_path):
        p = _tmp_config(tmp_path, TOML_TEXT, ".toml")
        cfg = CodeloreConfig.load(tmp_path, config_file=p)
        d = cfg.to_dict()
        assert d["api_key"] == "***"
        assert "sk-test" not in str(d)

    def test_env_only_load_without_file(self, monkeypatch):
        monkeypatch.setenv(ENV_ENCODER_MODEL, "my-enc")
        cfg = CodeloreConfig.load("/")
        assert cfg.encoder_model == "my-enc"
        assert cfg.decoder_model == DEFAULT_DECODER_MODEL
