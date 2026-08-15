"""OpenAIResponsesClient: payload shape, SSE streaming, errors, routing.

Uses the fake ``requests.Session`` from test_openai_client.py — no network.
"""
from __future__ import annotations

import json
from typing import Any

import pytest

from codelore.config import CodeloreConfig, ServerSpec
from codelore.llm_client import OllamaError, OpenAIResponsesClient, create_client
from test_openai_client import FakeResponse, FakeSession, Handling  # type: ignore[import-not-found]


def _client(
    handling: Handling,
    responses: dict[tuple[str, str], Any],
    **kwargs: Any,
) -> OpenAIResponsesClient:
    return OpenAIResponsesClient(
        base_url="https://api.example.com",
        api_key="sk-123",
        timeout=60,
        retries=0,
        session=FakeSession(handling, responses),  # type: ignore[arg-type]
        **kwargs,
    )


def _responses_response(text: str, model: str = "gpt-5.5") -> FakeResponse:
    return FakeResponse(
        status=200,
        json_body={
            "id": "resp_1",
            "model": model,
            "output": [
                {"id": "rs_1", "type": "reasoning", "content": []},
                {
                    "id": "msg_1",
                    "type": "message",
                    "role": "assistant",
                    "content": [{"type": "output_text", "text": text}],
                },
            ],
            "usage": {"input_tokens": 11, "output_tokens": 17, "total_tokens": 28},
        },
    )


class TestOpenAiResponsesClient:
    def test_healthy_and_list_models(self) -> None:
        handling = Handling()
        client = _client(
            handling,
            responses={
                ("GET", "https://api.example.com/v1/models"): FakeResponse(
                    200, {"data": [{"id": "gpt-5.5"}, {"id": "kimi-k3"}]}
                )
            },
        )
        assert client.healthy() is True
        assert client.list_models() == ["gpt-5.5", "kimi-k3"]

    def test_generate_payload_and_result(self) -> None:
        handling = Handling()
        client = _client(
            handling,
            responses={
                ("POST", "https://api.example.com/v1/responses"): _responses_response("hello")
            },
        )
        result = client.generate("hi", model="gpt-5.5", num_predict=64, temperature=0.3)
        assert result.text == "hello"
        assert result.model == "gpt-5.5"
        assert result.eval_count == 17
        assert result.prompt_eval_count == 11
        method, url, payload = handling.log[-1]
        assert (method, url) == ("POST", "https://api.example.com/v1/responses")
        assert payload["model"] == "gpt-5.5"
        assert payload["input"] == "hi"
        assert payload["max_output_tokens"] == 64
        assert payload["stream"] is False
        assert "temperature" not in payload  # reasoning models reject it

    def test_generate_system_becomes_instructions(self) -> None:
        handling = Handling()
        client = _client(
            handling,
            responses={("POST", "https://api.example.com/v1/responses"): _responses_response("ok")},
            extra={"top_p": 0.9, "max_output_tokens": 999},
        )
        client.generate("q", model="gpt-5.5", system="be brief")
        payload = handling.log[-1][2]
        assert payload["instructions"] == "be brief"
        assert payload["top_p"] == 0.9
        assert payload["max_output_tokens"] == 512  # caller-owned wins

    def test_stream_collects_deltas_until_completed(self) -> None:
        def events() -> list[str]:
            raw: list[dict[str, Any]] = [
                {"type": "response.created"},
                {"type": "response.output_text.delta", "delta": "Hel", "output_index": 0},
                {"type": "response.output_text.delta", "delta": "lo", "output_index": 0},
                {"type": "response.completed", "usage": {"input_tokens": 9, "output_tokens": 12}},
            ]
            return ["data: " + json.dumps(e) for e in raw]

        handling = Handling()
        client = _client(
            handling,
            responses={
                ("POST", "https://api.example.com/v1/responses"): FakeResponse(200, lines=events())
            },
        )
        chunks = list(client.generate_stream("q", model="gpt-5.5"))
        assert [c["response"] for c in chunks if c.get("response")] == ["Hel", "lo"]
        assert chunks[-1]["done"] is True
        assert chunks[-1]["eval_count"] == 12

    def test_errors_mapped(self, monkeypatch) -> None:
        monkeypatch.setattr("codelore.llm_client.RATE_LIMIT_WAIT_BUDGET_S", 0.0)
        for status, match in ((401, "401"), (404, "not found"), (429, "429")):
            handling = Handling()
            client = _client(
                handling,
                responses={
                    ("POST", "https://api.example.com/v1/responses"): FakeResponse(status)
                },
            )
            with pytest.raises(OllamaError, match=match):
                client.generate("q", model="gpt-5.5")

    def test_rate_limit_429_retried_generate(self, monkeypatch) -> None:
        monkeypatch.setattr("codelore.llm_client.RETRY_BACKOFF_S", 0.0)
        handling = Handling()
        client = _client(handling, responses={})
        client._session.sequences = {
            ("POST", "https://api.example.com/v1/responses"): [
                FakeResponse(429),
                _responses_response("ok"),
            ]
        }
        result = client.generate("q", model="gpt-5.5")
        assert result.text == "ok"
        assert len(handling.log) == 2

    def test_rate_limit_429_retried_stream(self, monkeypatch) -> None:
        monkeypatch.setattr("codelore.llm_client.RETRY_BACKOFF_S", 0.0)

        def events() -> list[str]:
            raw: list[dict[str, Any]] = [
                {"type": "response.created"},
                {"type": "response.output_text.delta", "delta": "Hel", "output_index": 0},
                {"type": "response.completed", "usage": {"input_tokens": 9, "output_tokens": 3}},
            ]
            return ["data: " + json.dumps(e) for e in raw]

        handling = Handling()
        client = _client(handling, responses={})
        client._session.sequences = {
            ("POST", "https://api.example.com/v1/responses"): [
                FakeResponse(429),
                FakeResponse(200, lines=events()),
            ]
        }
        chunks = list(client.generate_stream("q", model="gpt-5.5"))
        assert [c["response"] for c in chunks if c.get("response")] == ["Hel"]
        assert chunks[-1]["eval_count"] == 3
        assert len(handling.log) == 2

    def test_embed_unsupported(self) -> None:
        handling = Handling()
        client = _client(handling, responses={})
        assert client.embed("text", "model") is None

    def test_create_client_routes_openai_response_backend(self) -> None:
        cfg = CodeloreConfig(
            backend="openai-response",
            base_url="https://api.example.com",
            decoder_model="openai/gpt-5.5",
        )
        client = create_client(cfg, role="decoder")
        assert isinstance(client, OpenAIResponsesClient)
        assert client.base_url == "https://api.example.com"

    def test_create_client_role_override(self) -> None:
        cfg = CodeloreConfig(
            backend="openai",
            base_url="https://x/v1",
            decoder_model="m",
            decoder_server=ServerSpec(backend="openai-response", base_url="https://y/v1"),
        )
        client = create_client(cfg, role="decoder")
        assert isinstance(client, OpenAIResponsesClient)
        assert client.base_url == "https://y/v1"
