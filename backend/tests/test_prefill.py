import asyncio

import pytest
from app.ai.factory import make_provider
from app.core.config import Settings
from pydantic import ValidationError


@pytest.mark.parametrize("override, expected", [({}, 128), ({"DEV_QWEN_BATCH": 512}, 512)])
def test_local_prefill_keeps_full_input(override, expected):
    cfg = Settings(APP_ENV="dev", DEV_LLM_PROVIDER="local", DEV_QWEN_LOW_MEMORY=True, **override)
    provider = make_provider(cfg).for_risk_analysis()

    def inspect_request(url, body, timeout):
        assert body["options"]["num_batch"] == expected
        assert body["options"]["num_ctx"] == 6144
        assert body["truncate"] is False
        assert body["keep_alive"] == ("45s" if expected == 128 else "180s")
        raise StopIterationCheck

    provider._transport = inspect_request
    with pytest.raises(StopIterationCheck):
        asyncio.run(provider.generate_structured(model_id="qwen3.5:4b", messages=[], response_schema={}, timeout_s=5))


class StopIterationCheck(Exception):
    pass


def test_batch_limit():
    with pytest.raises(ValidationError):
        Settings(DEV_QWEN_BATCH=513)


def test_release_before_risk_and_reload_for_next_session(monkeypatch):
    from threading import Lock
    from types import SimpleNamespace

    from app.legal import protected_retriever as runtime
    from app.pipeline import _prepare_retrieval

    engine = object.__new__(runtime.ProtectedRetriever)
    engine._lock = Lock()
    engine._encoder = SimpleNamespace(encode=lambda batch: batch)
    engine.device = "cpu"
    engine.error = None
    engine.batch_size = 1
    engine.release_between_stages = True
    engine.prepare = lambda texts, day: (engine._encode(texts), {})
    reloads = []

    def reload(cuda):
        reloads.append(cuda)
        engine._encoder = SimpleNamespace(encode=lambda batch: batch)
        return True

    monkeypatch.setattr(engine, "_load", reload)
    for _ in range(2):
        assert asyncio.run(_prepare_retrieval(engine, ["a", "b"], None, lambda: False)) == (["a", "b"], {})
        assert engine._encoder is None
    assert reloads == [False]
