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
