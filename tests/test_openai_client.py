"""OpenAICompatibleClient: payload shape, SSE streaming, /v1 fallback, errors.

Uses a fake ``requests.Session`` so no network or new dependencies are needed.
"""
from __future__ import annotations

import json
from typing import Any

import pytest
import requests

from codelore.config import CodeloreConfig
from codelore.llm_client import OllamaError, OpenAICompatibleClient, create_client


class FakeResponse:
    def __init__(self, status: int = 200, json_body: Any = None, lines: list[str] | None = None):
        self.status_code = status
        self._json = json_body
        self._lines = lines
        self.text = json.dumps(json_body) if json_body is not None else ""

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} error", response=self)

    def json(self):
        return self._json

    @property
    def content(self) -> bytes:
        if self._json is not None:
            return json.dumps(self._json).encode()
        if self._lines:
            return "\n".join(self._lines).encode()
        return b""

    def iter_lines(self, decode_unicode=True):  # noqa: ARG001
        return iter(self._lines or [])


class Handling:
    """Status/response routing for FakeSession."""

    def __init__(self) -> None:
        self.log: list[tuple[str, str, dict[str, Any]]] = []
        self.with_v1_fallback: dict[tuple[str, str], Any] = {}
        self.empty_v1_fallback: dict[tuple[str, str], Any] = {}
        self.error_for: dict[tuple[str, str], int] = {}

    def handle(self, method: str, url: str, **kwargs):
        self.log.append((method, url, kwargs.get("json") or {}))
        key = (method, url)
        if key in self.error_for:
            return FakeResponse(status=self.error_for[key])
        if key in self.empty_v1_fallback:
            return FakeResponse(status=200)
        if self.with_v1_fallback.get(key):
            return FakeResponse(status=404)
        return None


class FakeSession:
    def __init__(
        self,
        handling: Handling,
        responses: dict[tuple[str, str], Any],
        sequences: dict[tuple[str, str], list[Any]] | None = None,
    ):
        self.handling = handling
        self.responses = responses
        self.sequences = sequences or {}
        self.last_kwargs: dict[str, Any] = {}

    def request(self, method: str, url: str, **kwargs):
        self.last_kwargs = kwargs
        handled = self.handling.handle(method, url, **kwargs)
        if handled is not None:
            return handled
        key = (method, url)
        if key in self.sequences:
            queue = self.sequences[key]
            assert queue, f"sequence exhausted for {method} {url}"
            return queue.pop(0)
        if key in self.responses:
            return self.responses[key]
        raise requests.ConnectionError(f"no fake route for {method} {url}")


def _client(handling: Handling, responses, **kwargs) -> OpenAICompatibleClient:
    return OpenAICompatibleClient(
        base_url="http://localhost:8000",
        api_key="sk-123",
        timeout=60,
        retries=0,
        session=FakeSession(handling, responses),  # type: ignore[arg-type]
        **kwargs,
    )


def _route(body: dict[str, Any]) -> FakeResponse:
    return FakeResponse(status=200, json_body=body)


class TestOpenAiClient:
    def test_healthy_and_list_models(self):
        h = Handling()
        client = _client(
            h,
            {
                ("GET", "http://localhost:8000/models"): _route(
                    {"data": [{"id": "llama-3"}, {"id": "bge-m3"}]}
                )
            },
        )
        assert client.healthy()
        assert client.list_models() == ["llama-3", "bge-m3"]
        assert all(url == "http://localhost:8000/models" for _, url, _ in h.log)

    def test_unreachable_healthy_false(self):
        client = _client(Handling(), {})
        assert client.healthy() is False
        assert client.list_models() == []

    def test_generate_payload_and_result(self):
        responses = {
            ("POST", "http://localhost:8000/chat/completions"): _route(
                {
                    "model": "my-model",
                    "choices": [{"message": {"content": "hello world"}}],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 5},
                }
            )
        }
        h = Handling()
        client = _client(h, responses)
        res = client.generate("ask this", model="my-model", system="be terse", num_predict=200)

        assert res.text == "hello world"
        assert res.done
        assert res.prompt_eval_count == 10
        assert res.eval_count == 5

        _, url, body = h.log[0]
        assert url == "http://localhost:8000/chat/completions"
        assert body["model"] == "my-model"
        assert body["stream"] is False
        assert body["max_tokens"] == 200
        assert body["messages"] == [
            {"role": "system", "content": "be terse"},
            {"role": "user", "content": "ask this"},
        ]
        auth = client._session.last_kwargs["headers"]["Authorization"]  # noqa: SLF001
        assert auth == "Bearer sk-123"

    def test_extra_options_merged(self):
        responses = {
            ("POST", "http://localhost:8000/chat/completions"): _route(
                {"choices": [{"message": {"content": "ok"}}]}
            )
        }
        client = _client(
            Handling(), responses, extra={"num_ctx": 8192, "top_p": 0.9}
        )
        client.generate("hi", model="m")
        _, _, body = client._session.handling.log[0]  # noqa: SLF001
        assert body["num_ctx"] == 8192
        assert body["top_p"] == 0.9

    def test_v1_fallback_on_404(self):
        h = Handling()
        h.with_v1_fallback = {("POST", "http://localhost:8000/chat/completions"): True}
        client = OpenAICompatibleClient(
            base_url="http://localhost:8000",
            api_key="",
            retries=0,
            session=FakeSession(
                h,
                {("POST", "http://localhost:8000/v1/chat/completions"): FakeResponse(status=404)},
            ),  # type: ignore[arg-type]
        )
        with pytest.raises(OllamaError, match="not found"):
            client.generate("hi", model="m")
        urls = [u for _, u, _ in h.log]
        assert urls == [
            "http://localhost:8000/chat/completions",
            "http://localhost:8000/v1/chat/completions",
        ]

    def test_v1_served_url_used_verbatim(self):
        responses = {
            ("POST", "http://localhost:8000/v1/chat/completions"): _route(
                {"choices": [{"message": {"content": "ok"}}]}
            )
        }
        h = Handling()
        client = OpenAICompatibleClient(
            base_url="http://localhost:8000/v1",
            retries=0,
            session=FakeSession(h, responses),  # type: ignore[arg-type]
        )
        res = client.generate("hi", model="m")
        assert res.text == "ok"
        assert len(h.log) == 1  # no /v1 double-try for already-/v1 URLs

    def test_v1_fallback_on_empty_200_body(self):
        # Some gateways answer the un-suffixed endpoint with 200 + empty body
        # instead of 404 (observed on TokenRouter). Must fall back to /v1.
        responses = {
            ("POST", "http://localhost:8000/v1/chat/completions"): _route(
                {"choices": [{"message": {"content": "via v1"}}]}
            )
        }
        h = Handling()
        h.empty_v1_fallback = {("POST", "http://localhost:8000/chat/completions"): True}
        client = OpenAICompatibleClient(
            base_url="http://localhost:8000",
            retries=0,
            session=FakeSession(h, responses),  # type: ignore[arg-type]
        )
        res = client.generate("hi", model="m")
        assert res.text == "via v1"
        urls = [u for _, u, _ in h.log]
        assert urls == [
            "http://localhost:8000/chat/completions",
            "http://localhost:8000/v1/chat/completions",
        ]

    def test_v1_fallback_still_available_after_healthy(self):
        # Regression: the /v1 fallback must survive prior calls (e.g. the
        # healthy() probe). Previously a one-shot flag was consumed on the
        # first _request, so every later generate() hit the bare endpoint
        # only and broke on gateways answering 200-empty or 404 without /v1.
        responses = {
            ("GET", "http://localhost:8000/v1/models"): FakeResponse(200, {"data": []}),
            ("POST", "http://localhost:8000/v1/chat/completions"): _route(
                {"choices": [{"message": {"content": "via v1 after healthy"}}]}
            ),
        }
        h = Handling()
        h.empty_v1_fallback = {("POST", "http://localhost:8000/chat/completions"): True}
        client = OpenAICompatibleClient(
            base_url="http://localhost:8000",
            retries=0,
            session=FakeSession(h, responses),  # type: ignore[arg-type]
        )
        assert client.healthy() is True
        res = client.generate("hi", model="m")
        assert res.text == "via v1 after healthy"

    def test_generate_error_codes(self, monkeypatch):
        monkeypatch.setattr("codelore.llm_client.RATE_LIMIT_WAIT_BUDGET_S", 0.0)
        for status in (401, 429):
            h = Handling()
            h.error_for = {("POST", "http://localhost:8000/chat/completions"): status}
            client = _client(h, {})
            with pytest.raises(OllamaError):
                client.generate("hi", model="m")

    def test_rate_limit_429_retried_generate(self, monkeypatch):
        monkeypatch.setattr("codelore.llm_client.RETRY_BACKOFF_S", 0.0)
        h = Handling()
        key = ("POST", "http://localhost:8000/chat/completions")
        client = _client(h, {})
        client._session.sequences = {
            key: [FakeResponse(429), _route({"choices": [{"message": {"content": "ok"}}]})]
        }
        result = client.generate("hi", model="m")
        assert result.text == "ok"
        assert len(h.log) == 2

    def test_rate_limit_429_retried_stream(self, monkeypatch):
        monkeypatch.setattr("codelore.llm_client.RETRY_BACKOFF_S", 0.0)
        h = Handling()
        key = ("POST", "http://localhost:8000/chat/completions")
        client = _client(h, {})
        client._session.sequences = {
            key: [
                FakeResponse(429),
                FakeResponse(
                    200,
                    lines=[
                        'data: {"choices": [{"delta": {"content": "hel"}}]}',
                        "data: [DONE]",
                    ],
                ),
            ]
        }
        chunks = list(client.generate_stream("hi", model="m"))
        assert [c["response"] for c in chunks if c.get("response")] == ["hel"]
        assert len(h.log) == 2

    def test_streaming_sse_chunks(self):
        sse_lines = [
            'data: {"choices": [{"delta": {"content": "hel"}}]}',
            'data: {"choices": [{"delta": {"content": "lo"}}]}',
            'data: {"choices": [{"delta": {}}]}',
            "data: [DONE]",
        ]
        responses = {
            ("POST", "http://localhost:8000/chat/completions"): FakeResponse(
                status=200, lines=sse_lines
            )
        }
        client = _client(Handling(), responses)
        chunks = list(client.generate_stream("hi", model="m"))
        text = "".join(c.get("response", "") for c in chunks if not c.get("done"))
        assert text == "hello"
        assert chunks[-1]["done"] is True
        body = client._session.last_kwargs["json"]
        assert body["stream"] is True

    def test_embed(self):
        responses = {
            ("POST", "http://localhost:8000/embeddings"): _route(
                {"data": [{"embedding": [0.1, 0.2, 0.3]}]}
            )
        }
        client = _client(Handling(), responses)
        vec = client.embed("some text", "bge-m3")
        assert vec == [0.1, 0.2, 0.3]

    def test_embed_404_returns_none(self):
        h = Handling()
        h.error_for = {("POST", "http://localhost:8000/embeddings"): 404}
        client = _client(h, {})
        assert client.embed("x", "nope") is None

    def test_embed_garbage_returns_none(self):
        client = _client(
            Handling(), {("POST", "http://localhost:8000/embeddings"): _route({"data": []})}
        )
        assert client.embed("x", "m") is None


class TestHardening:
    """Reasoning-model quirks: 400 -> corrected payload, retried once."""

    MAX_TOKENS_400 = FakeResponse(
        status=400,
        json_body={
            "error": {
                "message": "Unsupported parameter: 'max_tokens' is not supported "
                "with this model. Use 'max_completion_tokens' instead."
            }
        },
    )
    TEMP_400 = FakeResponse(
        status=400,
        json_body={"error": {"message": "temperature set to 0.0 but this model "
                                        "requires temperature=1"}},
    )

    def _client(self, sequences) -> OpenAICompatibleClient:
        return OpenAICompatibleClient(
            base_url="http://localhost:8000",
            api_key="",
            timeout=60,
            retries=0,
            session=FakeSession(Handling(), {}, sequences=sequences),  # type: ignore[arg-type]
        )

    def test_max_tokens_400_falls_back_to_max_completion_tokens(self):
        ok = _route({"choices": [{"message": {"content": "done"}}]})
        key = ("POST", "http://localhost:8000/chat/completions")
        client = self._client({key: [self.MAX_TOKENS_400, ok]})
        res = client.generate("hi", model="reasoner")
        assert res.text == "done"
        bodies = [b for _, _, b in client._session.handling.log]  # noqa: SLF001
        assert len(bodies) == 2
        assert bodies[0]["max_tokens"] == 512
        assert "max_tokens" not in bodies[1]
        assert bodies[1]["max_completion_tokens"] == 512

    def test_temperature_400_drops_the_field(self):
        ok = _route({"choices": [{"message": {"content": "ok"}}]})
        key = ("POST", "http://localhost:8000/chat/completions")
        client = self._client({key: [self.TEMP_400, ok]})
        res = client.generate("hi", model="reasoner")
        assert res.text == "ok"
        bodies = [b for _, _, b in client._session.handling.log]  # noqa: SLF001
        assert "temperature" in bodies[0]
        assert "temperature" not in bodies[1]
        assert bodies[1]["max_tokens"] == 512  # token field untouched

    def test_extra_max_completion_tokens_used_from_the_start(self):
        responses = {
            ("POST", "http://localhost:8000/chat/completions"): _route(
                {"choices": [{"message": {"content": "ok"}}]}
            )
        }
        h = Handling()
        client = OpenAICompatibleClient(
            base_url="http://localhost:8000",
            timeout=60,
            retries=0,
            session=FakeSession(h, responses),  # type: ignore[arg-type]
            extra={"max_completion_tokens": 256},
        )
        res = client.generate("hi", model="reasoner")
        assert res.text == "ok"
        _, _, body = h.log[0]
        assert len(h.log) == 1  # no correction round-trip needed
        assert "max_tokens" not in body
        assert body["max_completion_tokens"] == 256

    def test_unfixable_400_raises(self):
        bad = FakeResponse(status=400, json_body={"error": {"message": "nope"}})
        key = ("POST", "http://localhost:8000/chat/completions")
        client = self._client({key: [bad]})
        with pytest.raises(OllamaError, match="bad request"):
            client.generate("hi", model="m")

    def test_streaming_400_corrected_once(self):
        key = ("POST", "http://localhost:8000/chat/completions")
        sse_lines = [
            'data: {"choices": [{"delta": {"content": "yep"}}]}',
            "data: [DONE]",
        ]
        client = self._client(
            {key: [self.MAX_TOKENS_400, FakeResponse(status=200, lines=sse_lines)]}
        )
        chunks = list(client.generate_stream("hi", model="reasoner"))
        text = "".join(c.get("response", "") for c in chunks if not c.get("done"))
        assert text == "yep"
        bodies = [b for _, _, b in client._session.handling.log]  # noqa: SLF001
        assert bodies[1]["max_completion_tokens"] == 768


class TestCreateClient:
    def test_ollama_config_builds_ollama_client(self):
        cfg = CodeloreConfig()
        client = create_client(cfg)
        assert isinstance(client, OpenAICompatibleClient) is False
        assert "11434" in client.base_url

    def test_openai_config_builds_openai_client(self):
        cfg = CodeloreConfig(backend="openai", base_url="http://localhost:8000", api_key="k")
        client = create_client(cfg)
        assert isinstance(client, OpenAICompatibleClient)
        assert client.api_key == "k"

    def test_offline_openai_config_rejects_remote(self):
        cfg = CodeloreConfig(
            backend="openai", base_url="https://api.deepseek.com", offline=True
        )
        with pytest.raises(OllamaError, match="forbids non-local"):
            create_client(cfg)
