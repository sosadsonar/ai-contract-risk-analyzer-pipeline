import json
from types import SimpleNamespace

import pytest
from app.ai.dev_local_client import DevLocalClient, _requests_transport
from app.ai.provider import ProviderFailure


@pytest.mark.parametrize(
    "url",
    [
        "http://example.invalid:11434",
        "http://user@localhost:11434",
        "http://localhost:11434?log=1",
        "http://localhost:0",
        "http://localhost:11434/v1",
    ],
)
def test_local_only_rejects_inconsistent_endpoint(url):
    with pytest.raises(ValueError):
        DevLocalClient(app_env="dev", base_url=url)


def test_transport_disables_ambient_proxy_and_redirect(monkeypatch):
    import requests

    seen = []

    def observe(self, method, url, **opts):
        seen.append((self.trust_env, opts.get("allow_redirects", True)))
        return SimpleNamespace(status_code=307, json=lambda: {})

    monkeypatch.setattr(requests.Session, "request", observe)
    assert _requests_transport("http://127.0.0.1:12345/api/chat", {}, 1)[0] == 307
    assert seen == [(False, False)]


@pytest.mark.parametrize("bad", [{"done": False}, {"done_reason": "length"}, {"message": {"content": '{"items":[],"items":[1]}'}}])
async def test_reject_incomplete_or_duplicate_fields(bad):
    response = {
        "done": True,
        "done_reason": "stop",
        "message": {"content": json.dumps({"items": []})},
        "prompt_eval_count": 27,
        "eval_count": 5,
        **bad,
    }
    c = DevLocalClient(app_env="dev", transport=lambda *_: (200, response))
    with pytest.raises(ProviderFailure) as exc:
        await c.generate_structured(model_id="qwen3.5:4b", messages=[], response_schema={}, timeout_s=2)
    assert exc.value.kind == "invalid_json"
    assert exc.value.in_tokens == 27 and exc.value.out_tokens == 5
