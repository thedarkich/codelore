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

    def iter_lines(self, decode_unicode=True):  # noqa: ARG001
        return iter(self._lines or [])


class Handling:
    """Status/response routing for FakeSession."""

    def __init__(self) -> None:
        self.log: list[tuple[str, str, dict[str, Any]]] = []
        self.with_v1_fallback: dict[tuple[str, str], Any] = {}
        self.error_for: dict[tuple[str, str], int] = {}

    def handle(self, method: str, url: str, **kwargs):
        self.log.append((method, url, kwargs.get("json") or {}))
        key = (method, url)
        if key in self.error_for:
            return FakeResponse(status=self.error_for[key])
        if self.with_v1_fallback.get(key):
            return FakeResponse(status=404)
        return None


class FakeSession:
    def __init__(self, handling: Handling, responses: dict[tuple[str, str], Any]):
        self.handling = handling
        self.responses = responses
        self.last_kwargs: dict[str, Any] = {}

    def request(self, method: str, url: str, **kwargs):
        self.last_kwargs = kwargs
        handled = self.handling.handle(method, url, **kwargs)
        if handled is not None:
            return handled
        key = (method, url)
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
        assert len(h.log) == 1  # no double-try for already-v1 URLs

    def test_generate_error_codes(self):
        for status in (401, 429):
            h = Handling()
            h.error_for = {("POST", "http://localhost:8000/chat/completions"): status}
            client = _client(h, {})
            with pytest.raises(OllamaError):
                client.generate("hi", model="m")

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
