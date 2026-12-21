import json
from types import SimpleNamespace

import pytest
from app.ai import clause_adapter as ca
from app.ai import risk_adapter as ra
from app.ai.dev_local_client import DevLocalClient
from app.ai.provider import InMemoryLedger
from app.domain.errors import AiProviderError, StageCancelled

MARKER = "PII-CANARY-08@example.invalid"
OVER = "request (7701 tokens) exceeds the available context size (6144 tokens), try increasing it"
CFG = SimpleNamespace(GEMINI_MODEL_ID="qwen3.5:4b", LLM_PARALLELISM=1, CLAUSE_BATCH_SIZE=4, LLM_TIMEOUT_SECONDS=3, LLM_AUTO_RETRY=1)


@pytest.mark.parametrize(
    "adapter,source",
    [
        (ca, {MARKER: []}),
        (ca, {"items": [{MARKER: ""}]}),
        (ca, {"items": [{"clause_id": "cl_0001", "clause_labels": [MARKER]}]}),
        (ra, {MARKER: []}),
        (ra, {"schema_version": "risk_output_v2", "items": [{MARKER: ""}]}),
    ],
)
def test_validation_errors_do_not_echo_model_fields(adapter, source):
    with pytest.raises(ValueError) as caught:
        adapter.validate_batch_response(source, ["cl_0001"] if adapter is ca else [])
    assert MARKER not in str(caught.value)


def client(limit=1, error=OVER):
    sent = []

    def transport(url, body, timeout):
        data = json.loads(body["messages"][1]["content"])["items"]
        sent.append([i["clause_id"] for i in data])
        if len(data) > limit:
            return 400, {"error": error}
        assert body.get("truncate") is False
        answer = {"items": [dict(clause_id=i["clause_id"], clause_labels=["OTHER"]) for i in data]}
        return 200, dict(message={"content": json.dumps(answer)}, prompt_eval_count=512, eval_count=22, done=True, done_reason="stop")

    return DevLocalClient(app_env="dev", transport=transport, low_memory=True), sent


def batch(n):
    return [ca.ClauseMasked(f"cl_{i:04d}", f"Trách nhiệm {i}") for i in range(1, n + 1)]


@pytest.mark.asyncio
async def test_repartition_without_holding_semaphore():
    import asyncio

    backend, sent = client()
    ledger = InMemoryLedger()
    result = await asyncio.wait_for(ca.classify_clauses(batch(4), backend, ledger, CFG), 3)
    assert [c.clause_id for c in result.items] == [i.clause_id for i in batch(4)]
    assert len(sent) == ledger.calls == 7
    assert ledger.in_tokens == 4 * 512 and ledger.errors == ["local_context:400"] * 3
    assert [j[0] for j in sent if len(j) == 1] == sent[0]


@pytest.mark.parametrize("n,error", [(1, OVER), (2, "invalid input " + MARKER), (2, OVER + " " + MARKER)])
@pytest.mark.asyncio
async def test_no_retry_other_400_or_oversized_clause(n, error):
    backend, sent = client(0, error)
    with pytest.raises(AiProviderError) as exc:
        await ca.classify_clauses(batch(n), backend, InMemoryLedger(), CFG)
    assert exc.value.status == 400 and MARKER not in str(exc.value)
    assert len(sent) == 1


@pytest.mark.asyncio
async def test_stop_split_at_end_and_quota():
    backend, sent = client()
    with pytest.raises(StageCancelled):
        await ca.classify_clauses(batch(2), backend, InMemoryLedger(), CFG, cancel=lambda: bool(sent))
    assert len(sent) == 1
    backend, sent = client()
    with pytest.raises(AiProviderError, match="QUOTA_EXHAUSTED"):
        await ca.classify_clauses(batch(2), backend, InMemoryLedger(max_calls=2), CFG)
    assert len(sent) == 2
