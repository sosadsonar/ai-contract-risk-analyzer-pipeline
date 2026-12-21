import copy

import pytest
from app.ai.dev_local_client import DevLocalClient
from app.ai.provider import InMemoryLedger, call_with_retry
from app.domain.errors import AiProviderError, StageCancelled


def setup(tokens=6350):
    sent = []

    def transport(url, body, timeout):
        sent.append(copy.deepcopy(body))
        if body["options"]["num_ctx"] == 6144:
            return 400, dict(error=f"request ({tokens} tokens) exceeds the available context size (6144 tokens), try increasing it")
        return 200, dict(done=True, done_reason="stop", message={"content": '{"items":[]}'}, prompt_eval_count=tokens, eval_count=30)

    provider = DevLocalClient(app_env="dev", transport=transport, low_memory=True)
    kwargs = dict(
        model_id="qwen3.5:4b",
        messages=[dict(role="user", content="Giữ nguyên toàn bộ điều khoản và nguồn.")],
        response_schema={"required": ["schema_version"]},
        timeout_s=4,
        allow_context_growth=True,
    )
    return sent, provider, kwargs


@pytest.mark.asyncio
async def test_fits_larger_local_window_once():
    sent, p, kw = setup()
    ledger = InMemoryLedger()
    response, _ = await call_with_retry(p, ledger, **kw)
    assert ledger.calls == 2 and ledger.errors == ["local_context:400"] and ledger.in_tokens == 6350
    assert response.data == {"items": []}
    assert [body["options"].pop("num_ctx") for body in sent] == [6144, 8192]
    assert sent[0] == sent[1] and sent[1]["truncate"] is False
    assert p.context_size == 6144


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["quota", "cancel", "disabled", "too_big", "wrong_model", "batch"])
async def test_context_guards(mode):
    sent, p, kw = setup(8300 if mode == "too_big" else 6350)
    ledger = InMemoryLedger(max_calls=1 if mode == "quota" else 4)
    if mode == "cancel":
        kw["cancel"] = lambda: True
    if mode == "disabled":
        kw["max_retries"] = 0
    if mode == "wrong_model":
        kw["model_id"] = "other"
    if mode == "batch":
        kw.pop("allow_context_growth")
    with pytest.raises(StageCancelled if mode == "cancel" else AiProviderError):
        await call_with_retry(p, ledger, **kw)
    assert len(sent) == ledger.calls == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("n", [1, 2])
@pytest.mark.parametrize("code", [200, 500])
async def test_ended_before_retry_never_sends_again(code, n):
    from types import SimpleNamespace

    from app.ai.clause_adapter import ClauseMasked, classify_clauses

    sent = []

    def transport(*args):
        sent.append(code)
        return code, dict(message={"content": "{}"}, prompt_eval_count=30, eval_count=5)

    provider = DevLocalClient(app_env="dev", transport=transport, low_memory=True)
    cfg = SimpleNamespace(GEMINI_MODEL_ID="qwen3.5:4b", LLM_PARALLELISM=1, CLAUSE_BATCH_SIZE=2, LLM_TIMEOUT_SECONDS=3, LLM_AUTO_RETRY=1)
    ledger = InMemoryLedger()
    with pytest.raises(StageCancelled):
        await classify_clauses([ClauseMasked(f"cl_{i:04d}", "Nhiệm vụ.") for i in range(1, n + 1)], provider, ledger, cfg, cancel=lambda: bool(sent))
    assert ledger.calls == len(sent) == 1


@pytest.mark.asyncio
async def test_large_single_retains_output_room():
    sent, provider, kwargs = setup(7300)
    ledger = InMemoryLedger()
    await call_with_retry(provider, ledger, **kwargs)
    assert sent[-1]["options"]["num_ctx"] == 8192
    assert 512 <= sent[-1]["options"]["num_predict"] <= 8192 - 7300
    assert sent[-1]["messages"] == sent[0]["messages"]


@pytest.mark.asyncio
async def test_risk_window_is_reused_only_until_analysis_finishes():
    from types import SimpleNamespace

    from app.ai.risk_adapter import RiskItemIn, analyze_risks

    windows = []

    def fake(url, body, timeout):
        windows.append(body["options"]["num_ctx"])
        if windows[-1] == 6144:
            return 400, {"error": "request (7300 tokens) exceeds the available context size (6144 tokens), try increasing it"}
        return 200, dict(
            message=dict(content='{"items": [], "schema_version": "risk_output_v2"}'),
            done=True,
            done_reason="stop",
            prompt_eval_count=7300,
            eval_count=22,
        )

    client = DevLocalClient(app_env="dev", transport=fake, low_memory=True)
    items = [RiskItemIn(f"cl_{i:04d}", "Nội dung cần phân tích", ["OTHER"]) for i in range(1, 4)]
    cfg = SimpleNamespace(
        APP_ENV="dev",
        DEV_LLM_PROVIDER="local",
        GEMINI_MODEL_ID="qwen3.5:4b",
        RISK_BATCH_SIZE=1,
        LLM_PARALLELISM=1,
        LLM_TIMEOUT_SECONDS=10,
        LLM_AUTO_RETRY=1,
    )
    for _ in range(2):
        ledger = InMemoryLedger()
        await analyze_risks("EMPLOYEE", items, {}, client, ledger, cfg)
        assert ledger.calls == 4 and client.context_size == 6144
    assert windows == [6144, 8192, 8192, 8192] * 2


@pytest.mark.asyncio
async def test_context_shift_not_used_as_whole_evidence():
    from app.ai.provider import ProviderFailure

    def fake(*args):
        return 200, dict(message=dict(content='{"items": []}'), done=True, done_reason="stop", prompt_eval_count=6130, eval_count=60)

    provider = DevLocalClient(app_env="dev", transport=fake, low_memory=True)
    with pytest.raises(ProviderFailure) as f:
        await provider.generate_structured(model_id="qwen3.5:4b", messages=[], response_schema={}, timeout_s=3)
    assert f.value.in_tokens == 6130 and f.value.out_tokens == 60
