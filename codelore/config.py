"""codelore configuration: bring your own models.

Precedence (lowest to highest):
    1. built-in defaults
    2. config file (TOML when ``tomllib`` is available, else JSON):
       - explicit path via ``CODELORE_CONFIG``
       - else ``./codelore.toml`` / ``./codelore.json`` in the workspace
    3. environment variables (unchanged from v1.0)
    4. explicit values passed by the caller (CLI flags)

Everything from v1.0 keeps working: with no config file present the
effective settings are identical to the previous env-var behaviour, and
the default backend remains local Ollama.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any

from .llm_client import (
    DEFAULT_BASE_URL,
    DEFAULT_DECODER_MODEL,
    DEFAULT_ENCODER_MODEL,
    ENV_DECODER_MODEL,
    ENV_EMBED_MODEL,
    ENV_ENCODER_MODEL,
    ENV_OFFLINE,
    ENV_OLLAMA_URL,
)

ENV_CONFIG_PATH = "CODELORE_CONFIG"
CONFIG_FILE_CANDIDATES = ("codelore.toml", "codelore.json")


@dataclass
class ServerSpec:
    """Resolved server settings for one role (backend/base_url/api_key)."""

    backend: str = "ollama"
    base_url: str = ""
    api_key: str = ""

try:  # Python 3.11+
    import tomllib

    _TOML_LOAD: Any = tomllib.loads
    _TOML_DECODE_ERROR: Any = tomllib.TOMLDecodeError
except ImportError:  # Python 3.10: use the tomli backport (declared in pyproject)
    try:
        import tomli

        _TOML_LOAD = tomli.loads
        _TOML_DECODE_ERROR = tomli.TOMLDecodeError
    except ImportError:  # pragma: no cover - vendored elsewhere
        _TOML_LOAD = None
        _TOML_DECODE_ERROR = None


@dataclass
class CodeloreConfig:
    """Resolved model/backend settings.

    Attributes:
        backend: ``"ollama"`` (native API, default) or ``"openai"``
            (OpenAI-compatible: vLLM, llama.cpp, LM Studio, DeepSeek, ...).
        base_url: server root URL (host + port, no API path).
        api_key: bearer token for openai backends; unused for ollama.
        encoder_model: model used for semantic summaries.
        decoder_model: model used for chat/edits.
        embed_model: embedding model; empty means auto-detect.
        offline: hard air-gap guard (non-localhost URLs fail).
        extra: passthrough options merged into every request (e.g.
            ``num_ctx``, ``num_predict``) for openai backends.
    """

    backend: str = "ollama"
    base_url: str = DEFAULT_BASE_URL
    api_key: str = ""
    encoder_model: str = DEFAULT_ENCODER_MODEL
    decoder_model: str = DEFAULT_DECODER_MODEL
    embed_model: str = ""
    offline: bool = False
    extra: dict[str, Any] = field(default_factory=dict)
    encoder_server: ServerSpec | None = None
    decoder_server: ServerSpec | None = None
    embed_server: ServerSpec | None = None

    # ------------------------------------------------------------------

    @classmethod
    def defaults(cls) -> CodeloreConfig:
        return cls()

    @classmethod
    def from_file(cls, path: str | Path) -> CodeloreConfig:
        """Load a TOML or JSON config file into a CodeloreConfig."""
        p = Path(path)
        try:
            text = p.read_text(encoding="utf-8-sig")
        except OSError as exc:
            raise ValueError(f"cannot read config file {p}: {exc}") from exc

        if p.suffix.lower() == ".json":
            try:
                data = json.loads(text)
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSON in config file {p}: {exc}") from exc
        else:
            if _TOML_LOAD is None:
                raise ValueError(
                    f"TOML config ({p}) requires Python 3.11+; use codelore.json instead"
                )
            try:
                data = _TOML_LOAD(text)
            except _TOML_DECODE_ERROR as exc:
                raise ValueError(f"invalid TOML in config file {p}: {exc}") from exc

        if not isinstance(data, dict):
            raise ValueError(f"config file {p} must contain a table")

        model = data.get("model") or {}
        server = data.get("server") or {}
        cfg = cls(
            backend=str(server.get("backend", cls.backend)).lower(),
            base_url=str(server.get("base_url", cls.base_url)),
            api_key=str(server.get("api_key", cls.api_key)),
            encoder_model=str(model.get("encoder", cls.encoder_model)),
            decoder_model=str(model.get("decoder", cls.decoder_model)),
            embed_model=str(model.get("embed", cls.embed_model)),
            offline=bool(server.get("offline", cls.offline)),
            extra=dict(model.get("extra") or {}),
        )
        for key in ("encoder_server", "decoder_server", "embed_server"):
            role_data = data.get(key)
            if not role_data:
                continue
            if not isinstance(role_data, dict):
                raise ValueError(f"config file {p}: {key} must be a table")
            setattr(cfg, key, ServerSpec(
                backend=str(role_data.get("backend", cfg.backend)).lower(),
                base_url=str(role_data.get("base_url", cfg.base_url)),
                api_key=str(role_data.get("api_key", "")),
            ))
        cfg.validate()
        return cfg

    @classmethod
    def from_env(cls) -> CodeloreConfig:
        """Start from defaults, then overlay environment variables."""
        cfg = cls.defaults()
        if os.environ.get(ENV_OLLAMA_URL):
            cfg.base_url = os.environ[ENV_OLLAMA_URL]
        if os.environ.get(ENV_ENCODER_MODEL):
            cfg.encoder_model = os.environ[ENV_ENCODER_MODEL]
        if os.environ.get(ENV_DECODER_MODEL):
            cfg.decoder_model = os.environ[ENV_DECODER_MODEL]
        if os.environ.get(ENV_EMBED_MODEL):
            cfg.embed_model = os.environ[ENV_EMBED_MODEL]
        cfg.offline = os.environ.get(ENV_OFFLINE, "").strip().lower() in (
            "1", "true", "yes", "on",
        )
        return cfg

    @classmethod
    def find(cls, workspace: str | Path = ".") -> CodeloreConfig | None:
        """Return the config file that applies to ``workspace``, if any."""
        explicit = os.environ.get(ENV_CONFIG_PATH)
        if explicit:
            return cls.from_file(explicit)
        ws = Path(workspace)
        for name in CONFIG_FILE_CANDIDATES:
            candidate = ws / name
            if candidate.is_file():
                return cls.from_file(candidate)
        return None

    @classmethod
    def load(
        cls,
        workspace: str | Path = ".",
        *,
        config_file: str | Path | None = None,
    ) -> CodeloreConfig:
        """Resolve settings: file < env < caller-supplied config_file.

        The config file is looked up in the workspace (or via
        ``CODELORE_CONFIG``) when no explicit ``config_file`` is given.
        """
        cfg = cls.defaults()
        path = config_file or os.environ.get(ENV_CONFIG_PATH)
        if path:
            cfg = cls.from_file(path)
        else:
            discovered = cls.find(workspace)
            if discovered is not None:
                cfg = discovered
        env_cfg = cls.from_env()
        for f in fields(cfg):
            if f.name == "extra":
                continue
            env_val = getattr(env_cfg, f.name)
            if env_val != getattr(cls.defaults(), f.name):
                setattr(cfg, f.name, env_val)
        cfg.validate()
        return cfg

    # ------------------------------------------------------------------

    def validate(self) -> None:
        if self.backend not in ("ollama", "openai", "openai-response", "anthropic"):
            raise ValueError(
                f"unknown backend {self.backend!r}; expected 'ollama', 'openai', "
                "'openai-response' or 'anthropic'"
            )
        if self.backend == "openai" and not self.base_url:
            raise ValueError("openai backend requires a base_url")
        if self.backend == "anthropic" and not self.api_key:
            raise ValueError("anthropic backend requires an api_key")
        for label, value in (
            ("encoder", self.encoder_model),
            ("decoder", self.decoder_model),
        ):
            if not value.strip():
                raise ValueError(f"{label} model must not be empty")
        for label, spec in (
            ("encoder", self.encoder_server),
            ("decoder", self.decoder_server),
            ("embed", self.embed_server),
        ):
            if spec is None:
                continue
            if spec.backend not in ("ollama", "openai", "openai-response", "anthropic"):
                raise ValueError(
                    f"unknown backend {spec.backend!r} in {label}_server; "
                    "expected 'ollama', 'openai', 'openai-response' or 'anthropic'"
                )
            if spec.backend in ("openai", "openai-response") and not spec.base_url:
                raise ValueError(f"{spec.backend} {label}_server requires a base_url")
            if spec.backend == "anthropic" and not spec.api_key:
                raise ValueError(f"anthropic {label}_server requires an api_key")

    @property
    def is_ollama(self) -> bool:
        return self.backend == "ollama"

    def _base_spec(self) -> ServerSpec:
        return ServerSpec(
            backend=self.backend,
            base_url=self.base_url,
            api_key=self.api_key,
        )

    def server_for(self, role: str = "decoder") -> ServerSpec:
        """Resolve the server settings for one role.

        ``role`` is one of ``"encoder"`` / ``"decoder"`` / ``"embed"`` and
        resolves per-role overrides (``[encoder_server]`` etc.), falling
        back to the default ``[server]`` table. The embed role defaults to
        the encoder server when no explicit embed server is configured
        (index-time work belongs on the local backend).
        """
        if role == "encoder":
            return self.encoder_server or self._base_spec()
        if role == "decoder":
            return self.decoder_server or self._base_spec()
        if role == "embed":
            return self.embed_server or self.encoder_server or self._base_spec()
        raise ValueError(f"unknown role {role!r}; expected encoder/decoder/embed")

    @property
    def resolved_embed_model(self) -> str | None:
        return self.embed_model.strip() or None

    def to_dict(self) -> dict[str, Any]:
        """Config as a plain dict (for the ``/models`` REPL command etc.)."""
        out: dict[str, Any] = {
            "backend": self.backend,
            "base_url": self.base_url,
            "encoder_model": self.encoder_model,
            "decoder_model": self.decoder_model,
            "offline": self.offline,
        }
        if self.embed_model:
            out["embed_model"] = self.embed_model
        if self.api_key:
            out["api_key"] = "***"
        if self.extra:
            out["extra"] = self.extra
        for label, spec in (
            ("encoder_server", self.encoder_server),
            ("decoder_server", self.decoder_server),
            ("embed_server", self.embed_server),
        ):
            if spec is None:
                continue
            section: dict[str, Any] = {
                "backend": spec.backend,
                "base_url": spec.base_url,
            }
            if spec.api_key:
                section["api_key"] = "***"
            out[label] = section
        return out
