"""AnthropicClient: payload shape, SSE streaming, errors, backend routing.

Uses a fake ``requests.Session`` so no network or new dependencies are needed.
"""
from __future__ import annotations

import json
from typing import Any

import pytest

from codelore.config import CodeloreConfig
from codelore.llm_client import AnthropicClient, OllamaError, create_client

# Reuse the fake session infrastructure from test_openai_client.py.
from test_openai_client import FakeResponse, FakeSession, Handling  # type: ignore[import-not-found]


def _client(
    handling: Handling,
    responses: dict[tuple[str, str], Any],
    **kwargs: Any,
) -> AnthropicClient:
    return AnthropicClient(
        base_url="https://api.anthropic.com",
        api_key="sk-ant-123",
        timeout=60,
        retries=0,
        session=FakeSession(handling, responses),  # type: ignore[arg-type]
        **kwargs,
    )


def _messages_response(text: str, model: str = "claude-test") -> FakeResponse:
    return FakeResponse(
        status=200,
        json_body={
            "content": [{"type": "text", "text": text}],
            "model": model,
            "usage": {"input_tokens": 12, "output_tokens": 7},
        },
    )


class TestAnthropicClient:
    def test_healthy(self) -> None:
        handling = Handling()
        client = _client(handling, responses={("GET", "https://api.anthropic.com/v1/models"): FakeResponse(200)})
        assert client.healthy() is True

    def test_healthy_false_on_401(self) -> None:
        handling = Handling()
        client = _client(handling, responses={("GET", "https://api.anthropic.com/v1/models"): FakeResponse(401)})
        assert client.healthy() is False

    def test_list_models(self) -> None:
        handling = Handling()
        client = _client(
            handling,
            responses={
                ("GET", "https://api.anthropic.com/v1/models"): FakeResponse(
                    200, {"data": [{"id": "claude-haiku"}, {"id": "claude-sonnet"}]}
                )
            },
        )
        assert client.list_models() == ["claude-haiku", "claude-sonnet"]

    def test_generate_payload_and_result(self) -> None:
        handling = Handling()
        client = _client(
            handling,
            responses={
                ("POST", "https://api.anthropic.com/v1/messages"): _messages_response("hello world")
            },
        )
        result = client.generate("hi", model="claude-test", temperature=0.3, num_predict=64)
        assert result.text == "hello world"
        assert result.model == "claude-test"
        assert result.eval_count == 7
        assert result.prompt_eval_count == 12

        method, url, payload = handling.log[-1]
        assert (method, url) == ("POST", "https://api.anthropic.com/v1/messages")
        assert payload["model"] == "claude-test"
        assert payload["max_tokens"] == 64
        assert payload["temperature"] == 0.3
        assert payload["stream"] is False
        assert payload["messages"] == [{"role": "user", "content": "hi"}]
        assert payload.get("system") is None

    def test_generate_system_and_extra_merge(self) -> None:
        handling = Handling()
        client = _client(
            handling,
            responses={("POST", "https://api.anthropic.com/v1/messages"): _messages_response("ok")},
            extra={"top_p": 0.9, "model": "override-me", "max_tokens": 999},
        )
        client.generate("q", model="claude-test", system="be brief", options={"thinking": "off"})
        payload = handling.log[-1][2]
        assert payload["system"] == "be brief"
        assert payload["top_p"] == 0.9
        assert payload["model"] == "claude-test"
        assert payload["max_tokens"] == 512
        assert payload["thinking"] == "off"

    def test_stream_collects_deltas_until_message_stop(self) -> None:
        def events() -> list[str]:
            raw: list[dict[str, Any]] = [
                {"type": "message_start", "message": {"model": "claude-test"}},
                {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "Hel"}},
                {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "lo"}},
                {"type": "message_delta", "usage": {"output_tokens": 5}},
                {"type": "message_stop"},
            ]
            return ["data: " + json.dumps(e) for e in raw]

        handling = Handling()
        client = _client(
            handling,
            responses={
                ("POST", "https://api.anthropic.com/v1/messages"): FakeResponse(200, lines=events())
            },
        )
        chunks = list(client.generate_stream("q", model="claude-test", num_predict=32))
        texts = [c["response"] for c in chunks if c.get("response")]
        assert texts == ["Hel", "lo"]
        assert chunks[-1]["done"] is True
        assert chunks[-1]["eval_count"] == 5

    def test_generate_requires_model_and_key(self) -> None:
        handling = Handling()
        client = _client(handling, responses={})
        with pytest.raises(OllamaError, match="explicit model"):
            client.generate("q")
        no_key = AnthropicClient(api_key="", retries=0, session=FakeSession(handling, {}))
        with pytest.raises(OllamaError, match="API key"):
            no_key.generate("q", model="claude-test")

    def test_generate_error_mapping(self, monkeypatch) -> None:
        handling = Handling()
        client = _client(
            handling,
            responses={("POST", "https://api.anthropic.com/v1/messages"): FakeResponse(401)},
        )
        with pytest.raises(OllamaError, match="401"):
            client.generate("q", model="claude-test")
        handling2 = Handling()
        client2 = _client(
            handling2,
            responses={("POST", "https://api.anthropic.com/v1/messages"): FakeResponse(429)},
        )
        monkeypatch.setattr("codelore.llm_client.RATE_LIMIT_WAIT_BUDGET_S", 0.0)
        with pytest.raises(OllamaError, match="429"):
            client2.generate("q", model="claude-test")

    def test_rate_limit_429_retried_generate(self, monkeypatch) -> None:
        monkeypatch.setattr("codelore.llm_client.RETRY_BACKOFF_S", 0.0)
        handling = Handling()
        client = _client(handling, responses={})
        client._session.sequences = {
            ("POST", "https://api.anthropic.com/v1/messages"): [
                FakeResponse(429),
                _messages_response("ok"),
            ]
        }
        result = client.generate("q", model="claude-test")
        assert result.text == "ok"
        assert len(handling.log) == 2

    def test_rate_limit_429_retried_stream(self, monkeypatch) -> None:
        monkeypatch.setattr("codelore.llm_client.RETRY_BACKOFF_S", 0.0)

        def events() -> list[str]:
            raw: list[dict[str, Any]] = [
                {"type": "message_start", "message": {"model": "claude-test"}},
                {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "Hel"}},
                {"type": "message_delta", "usage": {"output_tokens": 3}},
                {"type": "message_stop"},
            ]
            return ["data: " + json.dumps(e) for e in raw]

        handling = Handling()
        client = _client(handling, responses={})
        client._session.sequences = {
            ("POST", "https://api.anthropic.com/v1/messages"): [
                FakeResponse(429),
                FakeResponse(200, lines=events()),
            ]
        }
        chunks = list(client.generate_stream("q", model="claude-test"))
        assert [c["response"] for c in chunks if c.get("response")] == ["Hel"]
        assert chunks[-1]["eval_count"] == 3
        assert len(handling.log) == 2

    def test_embed_unsupported(self) -> None:
        handling = Handling()
        client = _client(handling, responses={})
        assert client.embed("text", "model") is None

    def test_temperature_deprecated_dropped_on_generate(self) -> None:
        handling = Handling()
        client = AnthropicClient(
            base_url="https://api.anthropic.com",
            api_key="sk-ant-123",
            timeout=60,
            retries=0,
            session=FakeSession(
                handling,
                {},
                sequences={
                    ("POST", "https://api.anthropic.com/v1/messages"): [
                        FakeResponse(400, {"error": {"message": "`temperature` is deprecated"}}),
                        _messages_response("fine"),
                    ]
                },
            ),  # type: ignore[arg-type]
        )
        result = client.generate("q", model="claude-test", temperature=0.2, num_predict=32)
        assert result.text == "fine"
        payloads = [kwargs[2] for kwargs in handling.log]
        assert "temperature" in payloads[0]
        assert "temperature" not in payloads[1]

    def test_temperature_deprecated_dropped_on_stream(self) -> None:
        handling = Handling()
        client = AnthropicClient(
            base_url="https://api.anthropic.com",
            api_key="sk-ant-123",
            timeout=60,
            retries=0,
            session=FakeSession(
                handling,
                {},
                sequences={
                    ("POST", "https://api.anthropic.com/v1/messages"): [
                        FakeResponse(400, {"error": {"message": "`temperature` is deprecated"}}),
                        FakeResponse(
                            200,
                            lines=[
                                "data: " + json.dumps({"type": "content_block_delta", "delta": {"type": "text_delta", "text": "hi"}}),
                                "data: " + json.dumps({"type": "message_stop"}),
                            ],
                        ),
                    ]
                },
            ),  # type: ignore[arg-type]
        )
        chunks = list(client.generate_stream("q", model="claude-test", temperature=0.2, num_predict=32))
        assert [c.get("response") for c in chunks if c.get("response")] == ["hi"]
        payloads = [kwargs[2] for kwargs in handling.log]
        assert "temperature" in payloads[0]
        assert "temperature" not in payloads[1]

    def test_create_client_routes_anthropic(self) -> None:
        cfg = CodeloreConfig(
            backend="anthropic",
            api_key="sk-ant-1",
            decoder_model="claude-test",
        )
        client = create_client(cfg, role="decoder")
        assert isinstance(client, AnthropicClient)
        assert client.api_key == "sk-ant-1"
        assert client.base_url == "https://api.anthropic.com"

    def test_create_client_role_override(self) -> None:
        from codelore.config import ServerSpec

        cfg = CodeloreConfig(
            backend="openai",
            base_url="https://x/v1",
            decoder_model="m",
            decoder_server=ServerSpec(backend="anthropic", api_key="sk-ant-2"),
        )
        client = create_client(cfg, role="decoder")
        assert isinstance(client, AnthropicClient)
        assert client.api_key == "sk-ant-2"
