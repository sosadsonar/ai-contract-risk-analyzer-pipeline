from types import SimpleNamespace

import pytest
from app.ai.dev_local_client import DevLocalClient
from app.ai.provider import InMemoryLedger
from app.ai.risk_adapter import LegalCandidate, RiskItemIn, analyze_risks


@pytest.mark.asyncio
@pytest.mark.parametrize("quote,count", [("92%", 1), ("85%", 2)])
async def test_worker_income_review_requires_target_span(quote, count):
    calls = []
    def transport(url, body, timeout):
        import json
        calls.append(body)
        assert set(body["format"]["properties"]) == {"quote", "previous"}
        return 200, {"message": {"content": json.dumps(dict(quote=quote, previous=""))}, "done": True,
                     "done_reason": "stop", "prompt_eval_count": 75, "eval_count": 15}
    provider = DevLocalClient(app_env="dev", transport=transport, low_memory=True)
    cfg = SimpleNamespace(APP_ENV="dev", DEV_LLM_PROVIDER="local", GEMINI_MODEL_ID="qwen3.5:4b", RISK_BATCH_SIZE=1,
                          LLM_PARALLELISM=1, LLM_TIMEOUT_SECONDS=5, LLM_AUTO_RETRY=1)
    key = "BLLD2019:art26"
    item = RiskItemIn("cl_0001", "Lương thử việc bằng 92% mức lương của công việc.", ["COMPENSATION_BENEFITS"], [key])
    result = await analyze_risks("EMPLOYEE", [item], {key: LegalCandidate(key, "Lương thử việc ít nhất phải bằng 85% mức lương của công việc đó.")},
                               provider, InMemoryLedger(), cfg)
    assert len(calls) == count
    row, = result.items
    if quote == "92%":
        assert row.basis_type == "UNFAVORABLE" and row.citation_ids == [key] and not row.need_review
    else:
        assert row.need_review and not row.citation_ids and row.evidence_status == "INSUFFICIENT_EVIDENCE"

