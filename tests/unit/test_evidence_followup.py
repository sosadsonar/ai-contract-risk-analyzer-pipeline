from dataclasses import replace
from types import SimpleNamespace

import pytest
from app.ai.provider import InMemoryLedger, LLMResponse
from app.ai.risk_adapter import RiskItemOut
from app.risk.evidence_followup import supplement

KEY = "BLLD2019:art20:cl1:ptb"
LAW = "trong thời gian không quá 36 tháng"


@pytest.mark.parametrize("mode", ["ok", "outside", "expired", "wrong_quote", "supported", "review"])
async def test_only_missing_and_verified(mode):
    row = RiskItemOut("cl_0001", "LEGAL_VIOLATION", ["CONTRACT_TERM_TYPE"], [], "INSUFFICIENT_EVIDENCE",
                      "Có dấu hiệu vượt giới hạn thời hạn hợp đồng.", need_review=mode == "review")
    if mode == "supported":
        row = replace(row, citation_ids=[KEY], evidence_status="SUPPORTED")

    async def generate(**kwargs):
        assert mode not in {"supported", "expired", "review"}
        return LLMResponse({"items": [dict(clause_id=row.clause_id, citation_id="other" if mode == "outside" else KEY,
                                           quote="không có trong văn bản" if mode == "wrong_quote" else LAW,
                                           explanation="Thời hạn vượt giới hạn, gây rủi ro tranh chấp cho doanh nghiệp.")]}, "test")

    deps = SimpleNamespace(provider=SimpleNamespace(generate_structured=generate), ledger=InMemoryLedger(),
                           cfg=SimpleNamespace(GEMINI_MODEL_ID="test", LLM_TIMEOUT_SECONDS=10))
    pools, catalog = {row.clause_id: []}, {}
    active = {} if mode == "expired" else {KEY: SimpleNamespace(content=LAW, article="20", document_name="BLLĐ")}
    result, = await supplement([row], {row.clause_id: "Hợp đồng xác định thời hạn 48 tháng."}, active, pools, catalog, "EMPLOYER", deps, None)
    if mode == "ok":
        assert result.citation_ids == [KEY] and KEY in pools[row.clause_id] and KEY in catalog
        assert result.risk_labels == row.risk_labels and result.basis_type == row.basis_type
    else:
        assert result is row and not catalog
