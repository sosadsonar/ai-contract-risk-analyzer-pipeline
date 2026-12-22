"""Unit tests for the opt-in OpenRouterClient."""

import asyncio

import pytest
from app.ai.openrouter_client import OpenRouterClient
from app.ai.provider import ProviderFailure


def test_openrouter_client_success():
    seen = {}

    def transport(url, headers, body, timeout_s):
        seen["url"] = url
        seen["headers"] = headers
        seen["body"] = body
        return 200, {
            "choices": [{"message": {"content": '{"items": []}'}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 120, "completion_tokens": 15},
        }

    client = OpenRouterClient("sk-or-test", transport=transport)
    resp = asyncio.run(
        client.generate_structured(
            model_id="google/gemini-3.5-flash-lite",
            messages=[{"role": "system", "content": "sys"}, {"role": "user", "content": "usr"}],
            response_schema={"type": "object", "required": ["items"], "properties": {"items": {"type": "array"}}},
            timeout_s=30,
        )
    )
    assert seen["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert seen["headers"]["Authorization"] == "Bearer sk-or-test"
    assert seen["body"]["model"] == "google/gemini-3.5-flash-lite"
    assert resp.data == {"items": []}
    assert resp.in_tokens == 120 and resp.out_tokens == 15


def test_openrouter_client_http_error():
    client = OpenRouterClient("sk-or-test", transport=lambda *a: (429, None))
    with pytest.raises(ProviderFailure) as ei:
        asyncio.run(
            client.generate_structured(
                model_id="google/gemini-3.5-flash-lite",
                messages=[{"role": "user", "content": "hi"}],
                response_schema={"type": "object"},
                timeout_s=10,
            )
        )
    assert ei.value.kind == "http" and ei.value.status == 429


def test_openrouter_normalizes_clause_quirks_and_retry_temp():
    from app.ai.prompts.clause_v1 import RESPONSE_SCHEMA as CLAUSE_SCHEMA

    seen = {}

    def transport(url, headers, body, timeout_s):
        seen["temp"] = body["temperature"]
        return 200, {
            "choices": [{
                "message": {
                    "content": 'Here is JSON:\n{"schema_version":"v3","items":[{"clause_id":"cl_0001","clause_labels":["OTHER","TERMINATION","LEAVE","TRAINING","WORKING_TIME"],"extra":1}]}'
                },
                "finish_reason": "stop",
            }],
        }

    client = OpenRouterClient("sk-or-test", temperature=0.0, transport=transport)
    resp = asyncio.run(
        client.generate_structured(
            model_id="google/gemini-3-flash-preview",
            messages=[
                {"role": "system", "content": "sys"},
                {"role": "user", "content": "usr"},
                {"role": "user", "content": "retry feedback"},
            ],
            response_schema=CLAUSE_SCHEMA,
            timeout_s=30,
        )
    )
    assert seen["temp"] == 0.15
    assert resp.data == {"items": [{"clause_id": "cl_0001", "clause_labels": ["TERMINATION", "LEAVE", "TRAINING"]}]}
