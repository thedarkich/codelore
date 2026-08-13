"""Phase 2a: Ollama REST API client (pure ``requests``).

Targets Ollama's native ``/api/generate`` endpoint (non-streaming), with a
health probe, structured error reporting, and retry-friendly read timeouts.
No streaming (keeps interface call/response simple); VRAM residency is left
to the caller via ``OLLAMA_MAX_VRAM`` / ``OLLAMA_NUM_PARALLEL``.
"""
from __future__ import annotations

import json
import os
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

import requests

DEFAULT_BASE_URL = "http://localhost:11434"
DEFAULT_TIMEOUT_S = 600
DEFAULT_RETRIES = 2
RETRY_BACKOFF_S = 1.5

ENV_ENCODER_MODEL = "CODELORE_ENCODER_MODEL"
ENV_DECODER_MODEL = "CODELORE_DECODER_MODEL"
ENV_OLLAMA_URL = "CODELORE_OLLAMA_URL"
ENV_EMBED_MODEL = "CODELORE_EMBED_MODEL"
ENV_OFFLINE = "CODELORE_OFFLINE"
DEFAULT_ENCODER_MODEL = "qwen3:0.6b"
DEFAULT_DECODER_MODEL = "qwen3:8b"

# Hosts considered "local". Anything else is blocked when CODELORE_OFFLINE=1.
_LOCAL_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})


def _offline_enforced() -> bool:
    return os.environ.get(ENV_OFFLINE, "").strip().lower() in ("1", "true", "yes", "on")


def _assert_local(base_url: str) -> None:
    """Hard-fail if base_url is not localhost while CODELORE_OFFLINE=1.

    codelore's privacy promise is "no external network calls". This guard turns
    that promise into an auditable invariant: set CODELORE_OFFLINE=1 and any
    attempt to target a non-localhost Ollama endpoint raises immediately.
    """
    host = (urlparse(base_url).hostname or "").lower()
    if host and host not in _LOCAL_HOSTS:
        raise OllamaError(
            f"CODELORE_OFFLINE=1 forbids non-local Ollama URL "
            f"{base_url!r} (host {host!r}). Unset CODELORE_OFFLINE to allow it."
        )

# Preferred dedicated embedding models (probed in order via `ollama list`).
# Any generate-capable model also works via its internal embedding path, but a
# dedicated model is smaller, faster, and keeps encoder VRAM free.
PREFERRED_EMBED_MODELS: tuple[str, ...] = (
    "nomic-embed-text",
    "mxbai-embed-large",
    "bge-m3",
    "all-minilm",
)


class OllamaError(RuntimeError):
    """Raised when the inference call fails deterministically."""


@dataclass
class GenerateResult:
    """Non-streaming generation result with call telemetry."""

    text: str
    model: str
    done: bool = True
    total_duration_ms: float = 0.0
    eval_count: int = 0
    prompt_eval_count: int = 0
    eval_duration_ms: float = 0.0
    raw: dict[str, Any] = field(default_factory=dict, repr=False)


class OllamaClient:
    """Minimal sync client for Ollama's ``/api/generate`` endpoint."""

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        timeout: int = DEFAULT_TIMEOUT_S,
        retries: int = DEFAULT_RETRIES,
        session: requests.Session | None = None,
    ):
        self.base_url = os.environ.get(ENV_OLLAMA_URL, base_url).rstrip("/")
        if _offline_enforced():
            _assert_local(self.base_url)
        self.timeout = timeout
        self.retries = max(0, retries)
        self._session = session or requests.Session()

    # ---------------- public API ----------------

    @property
    def generate_url(self) -> str:
        return f"{self.base_url}/api/generate"

    @property
    def tags_url(self) -> str:
        return f"{self.base_url}/api/tags"

    @property
    def embed_url(self) -> str:
        return f"{self.base_url}/api/embed"

    def healthy(self, timeout: float = 3.0) -> bool:
        try:
            r = self._session.get(self.tags_url, timeout=timeout)
            return r.status_code == 200
        except requests.RequestException:
            return False

    def list_models(self, timeout: float = 10.0) -> list[str]:
        try:
            r = self._session.get(self.tags_url, timeout=timeout)
            r.raise_for_status()
            return [m.get("name", "") for m in r.json().get("models", []) if m.get("name")]
        except (requests.RequestException, ValueError):
            return []

    def generate(
        self,
        prompt: str,
        model: str | None = None,
        system: str | None = None,
        temperature: float = 0.0,
        num_predict: int = 512,
        options: dict[str, Any] | None = None,
        timeout: float | None = None,
        think: bool | None = None,
    ) -> GenerateResult:
        """Call ``/api/generate`` (JSON, stream=False) with retries.

        Args:
            prompt: user/context prompt body.
            model: override model name; defaults to env or built-in encoder.
            system: optional system prompt.
            temperature: defaults to 0.0 for deterministic compression.
            num_predict: max tokens to generate (options.num_predict).
            options: extra Ollama options merged into the request.
            timeout: per-call read timeout override.
            think: when True/False, toggles Ollama's chain-of-thought (qwen3-style).
                   None (default) leaves server-side default behavior untouched.

        Raises:
            OllamaError: on curl-level failure, HTTP error, or JSON decode error.
        """
        model = model or os.environ.get(ENV_ENCODER_MODEL, DEFAULT_ENCODER_MODEL)
        payload = self._payload(model, prompt, system, temperature, num_predict, options, think, stream=False)

        deadline = time.monotonic() + self.timeout
        last_err: OllamaError | None = None
        for attempt in range(self.retries + 1):
            try:
                t0 = time.perf_counter()
                r = self._session.post(
                    self.generate_url,
                    json=payload,
                    timeout=timeout if timeout is not None else max(1.0, deadline - time.monotonic()),
                )
                elapsed_ms = (time.perf_counter() - t0) * 1000.0

                if r.status_code == 404:
                    raise OllamaError(f"model '{model}' not found (404) - run `ollama pull {model}`")
                if r.status_code >= 500:
                    raise OllamaError(f"server error {r.status_code}: {r.text[:200]}")
                r.raise_for_status()

                try:
                    data = r.json()
                except ValueError as exc:
                    raise OllamaError(f"invalid JSON from Ollama: {exc}") from exc

                # Thinking-style models (qwen3, deepseek-r1) may emit `<think>...</think>`
                # into a separate `thinking` field and leave `response` empty; prefer the
                # actual response, fall back to thinking so callers can decide.
                text = data.get("response", "") or data.get("thinking", "") or ""

                return GenerateResult(
                    text=text,
                    model=data.get("model", model),
                    done=bool(data.get("done", True)),
                    total_duration_ms=elapsed_ms,
                    eval_count=int(data.get("eval_count", 0) or 0),
                    prompt_eval_count=int(data.get("prompt_eval_count", 0) or 0),
                    eval_duration_ms=float(data.get("eval_duration", 0) or 0) / 1e6,
                    raw=data,
                )
            except requests.ReadTimeout as exc:
                last_err = OllamaError(f"read timeout after {self.timeout}s (attempt {attempt + 1})")
                if attempt < self.retries:
                    time.sleep(RETRY_BACKOFF_S * (attempt + 1))
                    continue
                raise last_err from exc
            except OllamaError as exc:
                # deterministic client-side errors (404, 5xx) are not retried
                raise exc
            except requests.ConnectionError as exc:
                last_err = OllamaError(f"connection failed: {exc}")
                if attempt < self.retries:
                    time.sleep(RETRY_BACKOFF_S * (attempt + 1))
                    continue
                raise last_err from exc
            except requests.RequestException as exc:
                last_err = OllamaError(f"request failed: {exc}")
                raise last_err from exc
        raise last_err or OllamaError("unknown failure")

    # ---------------- streaming ----------------

    @staticmethod
    def _payload(
        model: str,
        prompt: str,
        system: str | None,
        temperature: float,
        num_predict: int,
        options: dict[str, Any] | None,
        think: bool | None,
        stream: bool,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": model,
            "prompt": prompt,
            "stream": stream,
            "options": {
                "temperature": float(temperature),
                "num_predict": int(num_predict),
                **(options or {}),
            },
        }
        if system:
            payload["system"] = system
        if think is not None:
            payload["think"] = bool(think)
        return payload

    def generate_stream(
        self,
        prompt: str,
        model: str | None = None,
        system: str | None = None,
        temperature: float = 0.2,
        num_predict: int = 768,
        options: dict[str, Any] | None = None,
        timeout: float | None = None,
        think: bool | None = None,
    ) -> Iterator[dict[str, Any]]:
        """Yield raw NDJSON line payloads from ``api/generate`` (stream=true).

        Each yielded dict contains at least ``response`` (text fragment) and
        ``done``; the final chunk carries token telemetry exactly as Ollama
        reports it. Callers stitch fragments and may ignore ``thinking``.
        """
        model = model or os.environ.get(ENV_DECODER_MODEL, DEFAULT_DECODER_MODEL)
        payload = self._payload(model, prompt, system, temperature, num_predict, options, think, stream=True)
        try:
            with self._session.post(
                self.generate_url,
                json=payload,
                timeout=timeout if timeout is not None else self.timeout,
                stream=True,
            ) as r:
                if r.status_code == 404:
                    raise OllamaError(f"model '{model}' not found (404) - run `ollama pull {model}`")
                r.raise_for_status()
                for raw_line in r.iter_lines(decode_unicode=True):
                    if not raw_line:
                        continue
                    try:
                        yield json.loads(raw_line)
                    except ValueError:
                        continue  # tolerate heartbeat / partial lines
        except requests.RequestException as exc:
            raise OllamaError(f"streaming request failed: {exc}") from exc

    # ---------------- embeddings ----------------

    def embed(self, text: str, model: str) -> list[float] | None:
        """Return the embedding vector for ``text``, or ``None`` if unsupported.

        Tries ``/api/embed`` (Ollama ≥0.4) first, then the legacy
        ``/api/embeddings``. Returns ``None`` (never raises) so callers can
        gracefully degrade to lexical ranking on hosts without embedding
        support.
        """
        probes: tuple[tuple[str, dict[str, Any]], ...] = (
            (
                f"{self.base_url}/api/embed",
                {"model": model, "input": text},
            ),
            (
                f"{self.base_url}/api/embeddings",
                {"model": model, "prompt": text},
            ),
        )
        for url, payload in probes:
            try:
                r = self._session.post(url, json=payload, timeout=60.0)
                if r.status_code == 404:
                    return None  # model missing
                r.raise_for_status()
                data = r.json()
                if "embeddings" in data and data["embeddings"]:
                    vec = data["embeddings"][0]
                    if isinstance(vec, list) and vec:
                        return [float(v) for v in vec]
                if "embedding" in data:
                    vec = data["embedding"]
                    if isinstance(vec, list) and vec:
                        return [float(v) for v in vec]
            except (requests.RequestException, ValueError, TypeError):
                continue
        return None
