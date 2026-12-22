import json
from types import SimpleNamespace

import pytest
from app.ai import risk_adapter as ra
from app.ai.dev_local_client import DevLocalClient
from app.ai.provider import InMemoryLedger


@pytest.mark.parametrize(
    "heading,review",
    [
        ("Điều 1. Nghiêm cấm các hành vi sau:", True),
        ("Điều 2. Ví dụ minh họa:", True),
        ("Điều 3. Các điều khoản đã bị bãi bỏ:", True),
        ("Điều 4. Hình thức xử lý vi phạm", False),
    ],
)
@pytest.mark.asyncio
async def test_parent_scope(heading, review):
    key = "BLLD2019:art127:cl2"
    law = "2. Phạt tiền, cắt lương thay việc xử lý kỷ luật lao động."
    cfg = SimpleNamespace(
        APP_ENV="dev",
        DEV_LLM_PROVIDER="local",
        GEMINI_MODEL_ID="qwen3.5:4b",
        RISK_BATCH_SIZE=1,
        LLM_PARALLELISM=1,
        LLM_TIMEOUT_SECONDS=10,
        LLM_AUTO_RETRY=1,
    )
    item = ra.RiskItemIn(
        "cl_0002", "1. Công ty phạt tiền thay việc xử lý kỷ luật lao động.", ["OTHER"], [key], [ra.RelatedClause("cl_0001", "PARENT_OF", heading)]
    )

    def transport(*args):
        return 200, dict(done=True, done_reason="stop", message=dict(content=json.dumps(dict(quote="phạt tiền", previous=""))))

    client = DevLocalClient(app_env="dev", low_memory=True, transport=transport)
    result = await ra.analyze_risks("EMPLOYEE", [item], {key: ra.LegalCandidate(key, law)}, client, InMemoryLedger(), cfg)
    (row,) = result.items
    assert row.need_review is review
    assert bool(row.citation_ids) is not review
    if review:
        assert row.evidence_status == "INSUFFICIENT_EVIDENCE" and "cấm" not in row.explanation


def test_ancestor_scope_survives_truncation_and_stops_at_next_article():
    from app.ai.local_review import dependent_children
    from app.clause.segmenter import segment

    text = "Điều 1. Các hành vi bị cấm\n1. Mục A\na) Mục con\nb) Mục khác\n2. Mục B\nĐiều 2. Nghĩa vụ\n1. Mục C\n2. Mục D"
    clauses = segment(text, text, []).clauses
    affected = dependent_children(clauses, {c.clause_id: c.original_text for c in clauses})
    assert affected == {c.clause_id for c in clauses[1:5]}
    assert len(affected) == 4
