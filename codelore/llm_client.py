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
RATE_LIMIT_WAIT_BUDGET_S = 90.0  # total wall time spent sleeping on 429s
RATE_LIMIT_WAIT_MAX_S = 30.0  # per-attempt cap for a rate-limit wait

ENV_ENCODER_MODEL = "CODELORE_ENCODER_MODEL"
ENV_DECODER_MODEL = "CODELORE_DECODER_MODEL"
ENV_OLLAMA_URL = "CODELORE_OLLAMA_URL"
ENV_EMBED_MODEL = "CODELORE_EMBED_MODEL"
ENV_OFFLINE = "CODELORE_OFFLINE"
DEFAULT_ENCODER_MODEL = "qwen3:0.6b"
DEFAULT_DECODER_MODEL = "qwen3:8b"

# Hosts considered "local". Anything else is blocked when CODELORE_OFFLINE=1.
_LOCAL_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})


def _offline_enforced(override: bool | None = None) -> bool:
    if override is not None:
        return override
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


def _rate_limit_wait(response: requests.Response, attempt: int, deadline: float) -> float | None:
    """Sleep time (seconds) for a 429, or ``None`` when the budget is spent.

    Cloud gateways (OpenAI, Moonshot, TokenRouter, ...) enforce per-minute
    request ceilings; blasting past them is a normal transient. Honors a
    ``Retry-After`` header when present, otherwise grows by attempt, capped at
    ``RATE_LIMIT_WAIT_MAX_S`` per attempt.
    """
    if time.monotonic() >= deadline:
        return None
    raw = getattr(response, "headers", None)
    raw = raw.get("Retry-After") if raw else ""
    retry_after = 0.0
    if raw:
        try:
            retry_after = float(raw)
        except ValueError:
            retry_after = 0.0
    wait = min(max(retry_after, RETRY_BACKOFF_S * 3.0 * (attempt + 1)), RATE_LIMIT_WAIT_MAX_S)
    return min(wait, max(1.0, deadline - time.monotonic()))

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
        offline: bool | None = None,
    ):
        self.base_url = os.environ.get(ENV_OLLAMA_URL, base_url).rstrip("/")
        self.offline = _offline_enforced(offline)
        if self.offline:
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


class OpenAICompatibleClient:
    """OpenAI-compatible backend: vLLM, llama.cpp, LM Studio, DeepSeek, ...

    Implements the same duck-typed surface as :class:`OllamaClient`
    (``healthy`` / ``list_models`` / ``generate`` / ``generate_stream`` /
    ``embed``) so the rest of codelore can use either interchangeably.

    Endpoints used:
        GET  {base}/models                     (health + model list)
        POST {base}/chat/completions           (generate, stream or not)
        POST {base}/embeddings                 (embed)

    If the base URL does not already end in ``/v1`` and the un-suffixed
    endpoint 404s, calls retry once against ``{base}/v1``. This makes both
    ``https://api.deepseek.com`` (no /v1) and
    ``http://localhost:8000/v1`` (vLLM) work verbatim.
    """

    def __init__(
        self,
        base_url: str,
        api_key: str = "",
        timeout: int = DEFAULT_TIMEOUT_S,
        retries: int = DEFAULT_RETRIES,
        session: requests.Session | None = None,
        extra: dict[str, Any] | None = None,
        offline: bool | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.offline = _offline_enforced(offline)
        if self.offline:
            _assert_local(self.base_url)
        self.api_key = api_key
        self.timeout = timeout
        self.retries = max(0, retries)
        self._session = session or requests.Session()
        self.extra: dict[str, Any] = dict(extra or {})

    # ---------------- internal helpers ----------------

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: dict[str, Any] | None = None,
        timeout: float,
        stream: bool = False,
    ) -> requests.Response:
        """One request attempt with a one-shot ``/v1`` prefix fallback."""
        if self.base_url.endswith("/v1"):
            candidates = [f"{self.base_url}{path}"]
        else:
            candidates = [f"{self.base_url}{path}", f"{self.base_url}/v1{path}"]
        last_exc: requests.RequestException | None = None
        for url in candidates:
            try:
                r = self._session.request(
                    method,
                    url,
                    json=json_body,
                    headers=self._headers(),
                    timeout=timeout,
                    stream=stream,
                )
                if url is not candidates[-1]:
                    if r.status_code == 404:
                        continue  # try the /v1 fallback
                    if r.status_code == 200 and not r.content:
                        # Some gateways answer the un-suffixed endpoint with a
                        # 200 + empty body instead of a 404 (e.g. TokenRouter).
                        # Treat it like a miss and try the /v1 fallback.
                        continue
                return r
            except requests.RequestException as exc:
                last_exc = exc
                continue
        raise last_exc or requests.RequestException(f"{method} {path} failed")

    @staticmethod
    def _merge_extra(payload: dict[str, Any], extra: dict[str, Any]) -> dict[str, Any]:
        merged = dict(payload)
        for key, value in extra.items():
            if key in ("model", "messages", "stream"):
                continue  # caller-owned fields win
            merged[key] = value
        return merged

    @staticmethod
    def _messages(prompt: str, system: str | None) -> list[dict[str, str]]:
        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        return messages

    def _build_chat_payload(
        self,
        model: str,
        prompt: str,
        system: str | None,
        temperature: float,
        num_predict: int,
        stream: bool,
        options: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Chat payload with provider-aware token-limit field.

        Reasoning-era models (OpenAI o-series/GPT-5-class, Kimi K3, DeepSeek
        V4, ...) reject ``max_tokens`` in favor of ``max_completion_tokens``;
        a value in ``extra`` or ``options`` selects that field explicitly.
        """
        payload: dict[str, Any] = {
            "model": model,
            "messages": self._messages(prompt, system),
            "temperature": float(temperature),
            "stream": stream,
        }
        merged_extra = self._merge_extra(payload, self.extra)
        if options:
            merged_extra = self._merge_extra(merged_extra, options)
        if "max_tokens" not in merged_extra and "max_completion_tokens" not in merged_extra:
            merged_extra["max_tokens"] = int(num_predict)
        return merged_extra

    @staticmethod
    def _correct_400(payload: dict[str, Any], text: str) -> dict[str, Any] | None:
        """Translate a 400 into a corrected payload, or ``None`` if not fixable.

        ``max_tokens`` -> ``max_completion_tokens`` (reasoning models), and
        drop ``temperature`` when the provider forbids it (some reasoners
        require temperature=1 or reject the field entirely).
        """
        if "max_completion_tokens" in text and "max_tokens" in payload:
            corrected = dict(payload)
            corrected["max_completion_tokens"] = corrected.pop("max_tokens")
            return corrected
        if "temperature" in text and "temperature" in payload:
            corrected = dict(payload)
            corrected.pop("temperature")
            return corrected
        return None

    # ---------------- public API ----------------

    def healthy(self, timeout: float = 3.0) -> bool:
        try:
            r = self._request("GET", "/models", timeout=timeout)
            return r.status_code == 200
        except requests.RequestException:
            return False

    def list_models(self, timeout: float = 10.0) -> list[str]:
        try:
            r = self._request("GET", "/models", timeout=timeout)
            r.raise_for_status()
            return [m.get("id", "") for m in r.json().get("data", []) if m.get("id")]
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
        """Call ``/chat/completions`` (non-streaming).

        ``think`` is ignored (OpenAI-compatible servers expose chain-of-thought
        via provider-specific flags in ``extra``). Extra top-level options (e.g.
        ``top_p``, ``reasoning_effort``, ``max_completion_tokens``) can be
        passed via ``options`` and are merged into the request body.

        A 400 that names ``max_tokens`` or ``temperature`` is corrected once
        (field renamed / dropped) and retried, so reasoning-era models work
        without manual tuning.
        """
        if model is None:
            raise OllamaError("OpenAICompatibleClient.generate requires an explicit model")
        payload = self._build_chat_payload(
            model, prompt, system, temperature, num_predict, stream=False, options=options
        )

        deadline = time.monotonic() + self.timeout
        rate_deadline = time.monotonic() + RATE_LIMIT_WAIT_BUDGET_S
        last_err: OllamaError | None = None
        for attempt in range(self.retries + 1):
            corrected_once = False
            try:
                while True:
                    t0 = time.perf_counter()
                    r = self._request(
                        "POST",
                        "/chat/completions",
                        json_body=payload,
                        timeout=timeout if timeout is not None else max(1.0, deadline - time.monotonic()),
                    )
                    if r.status_code == 400 and not corrected_once:
                        fix = self._correct_400(payload, r.text or "")
                        if fix is not None and fix != payload:
                            corrected_once = True
                            payload = fix
                            continue  # same-attempt retry with corrected payload
                    if r.status_code == 429:
                        wait = _rate_limit_wait(r, attempt, rate_deadline)
                        if wait is None:
                            raise OllamaError(f"rate limited (429): {r.text[:200]}")
                        time.sleep(wait)
                        continue  # same-attempt retry after the limit window
                    break
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                if r.status_code == 404:
                    raise OllamaError(f"model '{model}' not found (404) - check your server and config")
                if r.status_code == 401:
                    raise OllamaError("authentication failed (401) - check your API key")
                if r.status_code == 400:
                    raise OllamaError(f"bad request (400): {r.text[:300]}")
                if r.status_code >= 500:
                    raise OllamaError(f"server error {r.status_code}: {r.text[:200]}")
                r.raise_for_status()

                try:
                    data = r.json()
                except ValueError as exc:
                    raise OllamaError(f"invalid JSON from server: {exc}") from exc

                choices = data.get("choices") or []
                text = ""
                if choices:
                    message = choices[0].get("message") or {}
                    text = message.get("content") or message.get("reasoning_content") or ""
                if not text and data.get("error"):
                    raise OllamaError(f"server error: {data['error']}")

                return GenerateResult(
                    text=text,
                    model=data.get("model", model),
                    done=True,
                    total_duration_ms=elapsed_ms,
                    eval_count=int(data.get("usage", {}).get("completion_tokens", 0) or 0),
                    prompt_eval_count=int(data.get("usage", {}).get("prompt_tokens", 0) or 0),
                    raw=data,
                )
            except requests.ReadTimeout as exc:
                last_err = OllamaError(f"read timeout after {self.timeout}s (attempt {attempt + 1})")
                if attempt < self.retries:
                    time.sleep(RETRY_BACKOFF_S * (attempt + 1))
                    continue
                raise last_err from exc
            except OllamaError:
                raise
            except requests.ConnectionError as exc:
                last_err = OllamaError(f"connection failed: {exc}")
                if attempt < self.retries:
                    time.sleep(RETRY_BACKOFF_S * (attempt + 1))
                    continue
                raise last_err from exc
            except requests.RequestException as exc:
                raise OllamaError(f"request failed: {exc}") from exc
        raise last_err or OllamaError("unknown failure")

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
        """Stream ``/chat/completions`` over SSE.

        Yields dicts shaped like Ollama stream chunks (``response`` +
        ``done``) so REPL consumers are backend-agnostic. A 400 naming
        ``max_tokens``/``temperature`` is corrected once and retried.
        """
        if model is None:
            raise OllamaError("OpenAICompatibleClient.generate_stream requires an explicit model")
        payload = self._build_chat_payload(
            model, prompt, system, temperature, num_predict, stream=True, options=options
        )

        corrected_once = False
        rate_deadline = time.monotonic() + RATE_LIMIT_WAIT_BUDGET_S
        while True:
            r = self._request(
                "POST",
                "/chat/completions",
                json_body=payload,
                timeout=timeout if timeout is not None else self.timeout,
                stream=True,
            )
            if r.status_code == 400 and not corrected_once:
                fix = self._correct_400(payload, r.text or "")
                if fix is not None and fix != payload:
                    corrected_once = True
                    payload = fix
                    continue  # same-request retry with corrected payload
            if r.status_code == 429:
                wait = _rate_limit_wait(r, 0, rate_deadline)
                if wait is None:
                    raise OllamaError(f"rate limited (429): {r.text[:200]}")
                time.sleep(wait)
                continue  # same-request retry after the limit window
            break
        if r.status_code == 400:
            raise OllamaError(f"bad request (400): {r.text[:300]}")
        if r.status_code == 404:
            raise OllamaError(f"model '{model}' not found (404) - check your server and config")

        try:
            r.raise_for_status()
            for raw_line in r.iter_lines(decode_unicode=True):
                raw_line = raw_line.decode() if isinstance(raw_line, bytes) else raw_line
                if not raw_line:
                    continue
                if not raw_line.startswith("data:"):
                    continue
                data = raw_line[5:].strip()
                if not data or data == "[DONE]":
                    yield {"response": "", "done": True}
                    continue
                try:
                    chunk = json.loads(data)
                except ValueError:
                    continue
                choices = chunk.get("choices") or []
                delta = (choices[0].get("delta") or {}) if choices else {}
                frag = delta.get("content") or delta.get("reasoning_content") or ""
                if frag:
                    yield {"response": frag, "done": False}
        except requests.RequestException as exc:
            raise OllamaError(f"streaming request failed: {exc}") from exc

    def embed(self, text: str, model: str) -> list[float] | None:
        """Embedding via ``/embeddings``; ``None`` (never raises) on failure."""
        try:
            r = self._request(
                "POST",
                "/embeddings",
                json_body={"model": model, "input": text},
                timeout=60.0,
            )
            if r.status_code == 404:
                return None
            r.raise_for_status()
            data = r.json()
            for row in data.get("data") or []:
                vec = row.get("embedding")
                if isinstance(vec, list) and vec:
                    return [float(v) for v in vec]
        except (requests.RequestException, ValueError, TypeError):
            pass
        return None


DEFAULT_ANTHROPIC_URL = "https://api.anthropic.com"
ANTHROPIC_API_VERSION = "2023-06-01"


class AnthropicClient:
    """Minimal sync client for Anthropic's Messages API (``/v1/messages``).

    Mirrors the ``OllamaClient`` / ``OpenAICompatibleClient`` interfaces:
    ``healthy``, ``list_models``, ``generate``, ``generate_stream`` and
    ``embed`` (unsupported -> ``None``, so embedding-based ranking degrades
    gracefully). Streaming emits the same ``{"response", "done"}`` chunk
    shape so REPL consumers are backend-agnostic.
    """

    def __init__(
        self,
        base_url: str = DEFAULT_ANTHROPIC_URL,
        api_key: str = "",
        timeout: int = DEFAULT_TIMEOUT_S,
        retries: int = DEFAULT_RETRIES,
        session: requests.Session | None = None,
        extra: dict[str, Any] | None = None,
        offline: bool | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.offline = _offline_enforced(offline)
        if self.offline:
            _assert_local(self.base_url)
        self.api_key = api_key
        self.timeout = timeout
        self.retries = max(0, retries)
        self._session = session or requests.Session()
        self.extra: dict[str, Any] = dict(extra or {})

    # ---------------- internal helpers ----------------

    def _headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "anthropic-version": ANTHROPIC_API_VERSION,
        }
        if self.api_key:
            headers["x-api-key"] = self.api_key
        return headers

    @staticmethod
    def _merge_extra(payload: dict[str, Any], extra: dict[str, Any]) -> dict[str, Any]:
        merged = dict(payload)
        for key, value in extra.items():
            if key in ("model", "messages", "system", "stream", "max_tokens"):
                continue  # caller-owned fields win
            merged[key] = value
        return merged

    @staticmethod
    def _correct_400(payload: dict[str, Any], text: str) -> dict[str, Any] | None:
        """Drop ``temperature`` when the model deprecates it (400 naming it)."""
        if "temperature" in text and "temperature" in payload:
            corrected = dict(payload)
            corrected.pop("temperature")
            return corrected
        return None

    def _build_payload(
        self,
        model: str,
        prompt: str,
        system: str | None,
        temperature: float,
        num_predict: int,
        stream: bool,
        options: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": model,
            "max_tokens": int(num_predict),
            "messages": [{"role": "user", "content": prompt}],
            "stream": stream,
        }
        if system:
            payload["system"] = system
        if temperature:
            payload["temperature"] = float(temperature)
        merged = self._merge_extra(payload, self.extra)
        if options:
            merged = self._merge_extra(merged, options)
        return merged

    # ---------------- public API ----------------

    def healthy(self, timeout: float = 3.0) -> bool:
        try:
            r = self._session.request(
                "GET", f"{self.base_url}/v1/models", headers=self._headers(), timeout=timeout
            )
            return r.status_code == 200
        except requests.RequestException:
            return False

    def list_models(self, timeout: float = 10.0) -> list[str]:
        try:
            r = self._session.request(
                "GET", f"{self.base_url}/v1/models", headers=self._headers(), timeout=timeout
            )
            r.raise_for_status()
            return [m.get("id", "") for m in r.json().get("data", []) if m.get("id")]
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
        """Call ``/v1/messages`` (non-streaming).

        ``think`` is accepted for interface parity (Anthropic reasoning is
        configured via ``extra``/``options``, e.g. ``{"thinking": {...}}``).
        """
        if model is None:
            raise OllamaError("AnthropicClient.generate requires an explicit model")
        if not self.api_key:
            raise OllamaError("AnthropicClient requires an API key (api_key)")
        payload = self._build_payload(
            model, prompt, system, temperature, num_predict, stream=False, options=options
        )

        deadline = time.monotonic() + self.timeout
        rate_deadline = time.monotonic() + RATE_LIMIT_WAIT_BUDGET_S
        last_err: OllamaError | None = None
        for attempt in range(self.retries + 1):
            corrected_once = False
            try:
                while True:
                    t0 = time.perf_counter()
                    r = self._session.request(
                        "POST",
                        f"{self.base_url}/v1/messages",
                        json=payload,
                        headers=self._headers(),
                        timeout=timeout if timeout is not None else max(1.0, deadline - time.monotonic()),
                    )
                    if r.status_code == 400 and not corrected_once:
                        fix = self._correct_400(payload, r.text or "")
                        if fix is not None and fix != payload:
                            corrected_once = True
                            payload = fix
                            continue  # same-attempt retry with corrected payload
                    if r.status_code == 429:
                        wait = _rate_limit_wait(r, attempt, rate_deadline)
                        if wait is None:
                            raise OllamaError(f"rate limited (429): {r.text[:200]}")
                        time.sleep(wait)
                        continue  # same-attempt retry after the limit window
                    break
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                if r.status_code >= 500:
                    raise OllamaError(f"server error {r.status_code}: {r.text[:200]}")
                if r.status_code == 401:
                    raise OllamaError("authentication failed (401) - check your API key")
                if r.status_code == 404:
                    raise OllamaError(f"model '{model}' not found (404) - check your server and config")
                if r.status_code == 400:
                    raise OllamaError(f"bad request (400): {r.text[:300]}")
                r.raise_for_status()

                try:
                    data = r.json()
                except ValueError as exc:
                    raise OllamaError(f"invalid JSON from server: {exc}") from exc

                text_parts: list[str] = []
                for block in data.get("content") or []:
                    if isinstance(block, dict) and block.get("type") == "text" and block.get("text"):
                        text_parts.append(block["text"])
                if not text_parts and data.get("error"):
                    raise OllamaError(f"server error: {data['error']}")

                usage = data.get("usage") or {}
                return GenerateResult(
                    text="".join(text_parts),
                    model=data.get("model", model),
                    done=True,
                    total_duration_ms=elapsed_ms,
                    eval_count=int(usage.get("output_tokens", 0) or 0),
                    prompt_eval_count=int(usage.get("input_tokens", 0) or 0),
                    raw=data,
                )
            except requests.ReadTimeout as exc:
                last_err = OllamaError(f"read timeout after {self.timeout}s (attempt {attempt + 1})")
                if attempt < self.retries:
                    time.sleep(RETRY_BACKOFF_S * (attempt + 1))
                    continue
                raise last_err from exc
            except OllamaError:
                raise
            except requests.ConnectionError as exc:
                last_err = OllamaError(f"connection failed: {exc}")
                if attempt < self.retries:
                    time.sleep(RETRY_BACKOFF_S * (attempt + 1))
                    continue
                raise last_err from exc
            except requests.RequestException as exc:
                raise OllamaError(f"request failed: {exc}") from exc
        raise last_err or OllamaError("unknown failure")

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
        """Stream ``/v1/messages`` over SSE.

        Yields dicts shaped like Ollama stream chunks (``response`` +
        ``done``) so REPL consumers are backend-agnostic.
        """
        if model is None:
            raise OllamaError("AnthropicClient.generate_stream requires an explicit model")
        if not self.api_key:
            raise OllamaError("AnthropicClient requires an API key (api_key)")
        payload = self._build_payload(
            model, prompt, system, temperature, num_predict, stream=True, options=options
        )
        rate_deadline = time.monotonic() + RATE_LIMIT_WAIT_BUDGET_S
        corrected_once = False
        while True:
            r = self._session.request(
                "POST",
                f"{self.base_url}/v1/messages",
                json=payload,
                headers=self._headers(),
                timeout=timeout if timeout is not None else self.timeout,
                stream=True,
            )
            if r.status_code == 400 and not corrected_once:
                fix = self._correct_400(payload, r.text or "")
                if fix is not None and fix != payload:
                    corrected_once = True
                    payload = fix
                    continue  # same-attempt retry with corrected payload
            if r.status_code == 429:
                wait = _rate_limit_wait(r, 0, rate_deadline)
                if wait is None:
                    raise OllamaError(f"rate limited (429): {r.text[:200]}")
                time.sleep(wait)
                continue  # same-attempt retry after the limit window
            break
        if r.status_code == 400:
            raise OllamaError(f"bad request (400): {r.text[:300]}")
        if r.status_code == 401:
            raise OllamaError("authentication failed (401) - check your API key")
        if r.status_code == 404:
            raise OllamaError(f"model '{model}' not found (404) - check your server and config")
        if r.status_code >= 500:
            raise OllamaError(f"server error {r.status_code}: {r.text[:200]}")

        try:
            r.raise_for_status()
            eval_count = 0
            for raw_line in r.iter_lines(decode_unicode=True):
                raw_line = raw_line.decode() if isinstance(raw_line, bytes) else raw_line
                if not raw_line.startswith("data:"):
                    continue
                data = raw_line[5:].strip()
                if not data:
                    continue
                try:
                    event = json.loads(data)
                except ValueError:
                    continue
                etype = event.get("type")
                if etype == "content_block_delta":
                    delta = event.get("delta") or {}
                    frag = delta.get("text") if isinstance(delta, dict) else ""
                    if frag:
                        yield {"response": frag, "done": False}
                elif etype == "message_delta":
                    usage = event.get("usage") or {}
                    if isinstance(usage, dict) and usage.get("output_tokens"):
                        eval_count = int(usage["output_tokens"])
                elif etype == "message_stop":
                    yield {"response": "", "done": True, "eval_count": eval_count}
                    return
        except requests.RequestException as exc:
            raise OllamaError(f"streaming request failed: {exc}") from exc

    def embed(self, text: str, model: str) -> list[float] | None:
        """Embedding is unsupported on the Anthropic backend (always ``None``)."""
        return None


class OpenAIResponsesClient:
    """Minimal sync client for the OpenAI *Responses* API (``/v1/responses``).

    Some gateways serve reasoning-era models (e.g. ``openai/gpt-5.5``) only
    through the Responses endpoint. Mirrors the other clients' interface;
    ``temperature`` is omitted by default because reasoning models reject it.
    """

    def __init__(
        self,
        base_url: str,
        api_key: str = "",
        timeout: int = DEFAULT_TIMEOUT_S,
        retries: int = DEFAULT_RETRIES,
        session: requests.Session | None = None,
        extra: dict[str, Any] | None = None,
        offline: bool | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.offline = _offline_enforced(offline)
        if self.offline:
            _assert_local(self.base_url)
        self.api_key = api_key
        self.timeout = timeout
        self.retries = max(0, retries)
        self._session = session or requests.Session()
        self.extra: dict[str, Any] = dict(extra or {})

    # ---------------- internal helpers ----------------

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    @staticmethod
    def _merge_extra(payload: dict[str, Any], extra: dict[str, Any]) -> dict[str, Any]:
        merged = dict(payload)
        for key, value in extra.items():
            if key in ("model", "input", "stream", "max_output_tokens"):
                continue  # caller-owned fields win
            merged[key] = value
        return merged

    def _build_payload(
        self,
        model: str,
        prompt: str,
        system: str | None,
        num_predict: int,
        stream: bool,
        options: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": model,
            "input": prompt,
            "max_output_tokens": int(num_predict),
            "stream": stream,
        }
        if system:
            payload["instructions"] = system
        merged = self._merge_extra(payload, self.extra)
        if options:
            merged = self._merge_extra(merged, options)
        return merged

    @staticmethod
    def _extract_text(data: dict[str, Any]) -> str:
        """Join the assistant text blocks from a Responses payload."""
        parts: list[str] = []
        for item in data.get("output") or []:
            if not isinstance(item, dict) or item.get("type") != "message":
                continue
            for block in item.get("content") or []:
                if isinstance(block, dict) and block.get("type") == "output_text" and block.get("text"):
                    parts.append(block["text"])
        return "".join(parts)

    # ---------------- public API ----------------

    def healthy(self, timeout: float = 3.0) -> bool:
        try:
            r = self._session.request(
                "GET", f"{self.base_url}/v1/models", headers=self._headers(), timeout=timeout
            )
            return r.status_code == 200
        except requests.RequestException:
            return False

    def list_models(self, timeout: float = 10.0) -> list[str]:
        try:
            r = self._session.request(
                "GET", f"{self.base_url}/v1/models", headers=self._headers(), timeout=timeout
            )
            r.raise_for_status()
            return [m.get("id", "") for m in r.json().get("data", []) if m.get("id")]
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
        """Call ``/v1/responses`` (non-streaming).

        ``temperature`` and ``think`` are accepted for interface parity but
        ignored: reasoning models served via the Responses API reject
        ``temperature``, and reasoning config goes through ``options``.
        """
        if model is None:
            raise OllamaError("OpenAIResponsesClient.generate requires an explicit model")
        payload = self._build_payload(model, prompt, system, num_predict, stream=False, options=options)

        deadline = time.monotonic() + self.timeout
        rate_deadline = time.monotonic() + RATE_LIMIT_WAIT_BUDGET_S
        last_err: OllamaError | None = None
        for attempt in range(self.retries + 1):
            try:
                while True:
                    t0 = time.perf_counter()
                    r = self._session.request(
                        "POST",
                        f"{self.base_url}/v1/responses",
                        json=payload,
                        headers=self._headers(),
                        timeout=timeout if timeout is not None else max(1.0, deadline - time.monotonic()),
                    )
                    if r.status_code == 429:
                        wait = _rate_limit_wait(r, attempt, rate_deadline)
                        if wait is None:
                            raise OllamaError(f"rate limited (429): {r.text[:200]}")
                        time.sleep(wait)
                        continue  # same-attempt retry after the limit window
                    break
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                if r.status_code >= 500:
                    raise OllamaError(f"server error {r.status_code}: {r.text[:200]}")
                if r.status_code == 401:
                    raise OllamaError("authentication failed (401) - check your API key")
                if r.status_code == 404:
                    raise OllamaError(f"model '{model}' not found (404) - check your server and config")
                if r.status_code == 400:
                    raise OllamaError(f"bad request (400): {r.text[:300]}")
                r.raise_for_status()

                try:
                    data = r.json()
                except ValueError as exc:
                    raise OllamaError(f"invalid JSON from server: {exc}") from exc

                text = self._extract_text(data)
                if not text and data.get("error"):
                    raise OllamaError(f"server error: {data['error']}")

                usage = data.get("usage") or {}
                return GenerateResult(
                    text=text,
                    model=data.get("model", model),
                    done=True,
                    total_duration_ms=elapsed_ms,
                    eval_count=int(usage.get("output_tokens", 0) or 0),
                    prompt_eval_count=int(usage.get("input_tokens", 0) or 0),
                    raw=data,
                )
            except requests.ReadTimeout as exc:
                last_err = OllamaError(f"read timeout after {self.timeout}s (attempt {attempt + 1})")
                if attempt < self.retries:
                    time.sleep(RETRY_BACKOFF_S * (attempt + 1))
                    continue
                raise last_err from exc
            except OllamaError:
                raise
            except requests.ConnectionError as exc:
                last_err = OllamaError(f"connection failed: {exc}")
                if attempt < self.retries:
                    time.sleep(RETRY_BACKOFF_S * (attempt + 1))
                    continue
                raise last_err from exc
            except requests.RequestException as exc:
                raise OllamaError(f"request failed: {exc}") from exc
        raise last_err or OllamaError("unknown failure")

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
        """Stream ``/v1/responses`` over SSE.

        Yields dicts shaped like Ollama stream chunks (``response`` +
        ``done``) so REPL consumers are backend-agnostic.
        """
        if model is None:
            raise OllamaError("OpenAIResponsesClient.generate_stream requires an explicit model")
        payload = self._build_payload(model, prompt, system, num_predict, stream=True, options=options)
        rate_deadline = time.monotonic() + RATE_LIMIT_WAIT_BUDGET_S
        while True:
            r = self._session.request(
                "POST",
                f"{self.base_url}/v1/responses",
                json=payload,
                headers=self._headers(),
                timeout=timeout if timeout is not None else self.timeout,
                stream=True,
            )
            if r.status_code == 429:
                wait = _rate_limit_wait(r, 0, rate_deadline)
                if wait is None:
                    raise OllamaError(f"rate limited (429): {r.text[:200]}")
                time.sleep(wait)
                continue  # same-attempt retry after the limit window
            break
        if r.status_code == 401:
            raise OllamaError("authentication failed (401) - check your API key")
        if r.status_code == 404:
            raise OllamaError(f"model '{model}' not found (404) - check your server and config")
        if r.status_code >= 500:
            raise OllamaError(f"server error {r.status_code}: {r.text[:200]}")
        if r.status_code == 400:
            raise OllamaError(f"bad request (400): {r.text[:300]}")

        try:
            r.raise_for_status()
            for raw_line in r.iter_lines(decode_unicode=True):
                raw_line = raw_line.decode() if isinstance(raw_line, bytes) else raw_line
                if not raw_line.startswith("data:"):
                    continue
                data = raw_line[5:].strip()
                if not data:
                    continue
                try:
                    event = json.loads(data)
                except ValueError:
                    continue
                etype = event.get("type")
                if etype == "response.output_text.delta":
                    frag = event.get("delta") or ""
                    if frag:
                        yield {"response": frag, "done": False}
                elif etype == "response.completed":
                    usage = event.get("usage") or {}
                    eval_count = int(usage.get("output_tokens", 0) or 0) if isinstance(usage, dict) else 0
                    yield {"response": "", "done": True, "eval_count": eval_count}
                    return
        except requests.RequestException as exc:
            raise OllamaError(f"streaming request failed: {exc}") from exc

    def embed(self, text: str, model: str) -> list[float] | None:
        """Embedding is unsupported on the Responses backend (always ``None``)."""
        return None


def create_client(config: Any, role: str = "decoder") -> OllamaClient | OpenAICompatibleClient | AnthropicClient | OpenAIResponsesClient:
    """Build the HTTP client for one role of a CodeloreConfig.

    ``role`` is one of ``"encoder"`` / ``"decoder"`` / ``"embed"`` and
    resolves per-role server overrides (``[encoder_server]`` etc.), falling
    back to the default ``[server]`` table. The embed role defaults to the
    encoder server when no explicit embed server is configured (index-time
    work belongs on the local backend).

    Kept here (not in ``config.py``) to avoid a circular import between the
    config layer and the client layer.
    """
    spec = config.server_for(role)
    if spec.backend == "anthropic":
        base_url = spec.base_url
        if not base_url or base_url == DEFAULT_BASE_URL:
            base_url = DEFAULT_ANTHROPIC_URL
        return AnthropicClient(
            base_url=base_url,
            api_key=spec.api_key,
            extra=getattr(config, "extra", None),
            offline=getattr(config, "offline", None),
        )
    if spec.backend == "openai-response":
        return OpenAIResponsesClient(
            base_url=spec.base_url,
            api_key=spec.api_key,
            extra=getattr(config, "extra", None),
            offline=getattr(config, "offline", None),
        )
    if spec.backend == "ollama":
        return OllamaClient(
            base_url=spec.base_url or DEFAULT_BASE_URL,
            offline=getattr(config, "offline", None),
        )
    return OpenAICompatibleClient(
        base_url=spec.base_url,
        api_key=spec.api_key,
        extra=getattr(config, "extra", None),
        offline=getattr(config, "offline", None),
    )
