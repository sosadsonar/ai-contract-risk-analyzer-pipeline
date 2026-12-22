from dataclasses import replace
from types import SimpleNamespace

import pytest
from app.ai.local_review import evidence_check
from app.ai.risk_adapter import RiskItemIn, RiskItemOut
from app.result.drafts import _draft
from app.risk.citation_validator import validate_citations
from app.risk.taxonomy import severity_for

KEY = "BLLD2019:art104:cl1"
RULE = "BLLD2019:art104:cl2"
SOURCE = dict(content="Thưởng căn cứ vào mức độ hoàn thành công việc.", article="104", clause="1", document_name="Bộ luật Lao động 2019")
LABEL = "BONUS_BENEFITS"
VAGUE = "Thưởng khi kết quả đáp ứng kỳ vọng của công ty."
MEASURED = "Thưởng khi đạt kỳ vọng của công ty là bán đủ 50 sản phẩm mỗi tháng."


@pytest.mark.parametrize("role", ["EMPLOYER", "EMPLOYEE"])
def test_bonus_criterion(role):
    catalog = {KEY: SimpleNamespace(**SOURCE)}
    item = RiskItemIn("cl_0001", VAGUE, ["COMPENSATION_BENEFITS"], [KEY])
    check = evidence_check(item, role, catalog)
    assert check and check.ids == (KEY,) and check.label == LABEL and check.basis == "AMBIGUOUS"
    assert ("Doanh nghiệp" if role == "EMPLOYER" else "Bạn") in check.reason
    risk = dict(
        risk_basis=[dict(label=LABEL, basis_type=check.basis)],
        risk_labels=[LABEL],
        citation_ids=[KEY],
        evidence_status="SUPPORTED",
        severity=severity_for(LABEL, check.basis, role).value,
    )
    assert _draft(role, risk, VAGUE, {KEY: SOURCE})["action"].startswith("Ghi rõ" if role == "EMPLOYER" else "Đề nghị")
    assert not _draft(role, dict(risk, needs_review=True), VAGUE, {KEY: SOURCE})
    assert not evidence_check(item, role, {})
    item = replace(item, masked_text=MEASURED)
    assert not evidence_check(item, role, catalog)
    assert not _draft(role, risk, MEASURED, {KEY: SOURCE})


@pytest.mark.parametrize("role", ["EMPLOYER", "EMPLOYEE"])
@pytest.mark.parametrize("ids", [[KEY, RULE], [RULE], [KEY]])
def test_bonus_scope(ids, role):
    row = RiskItemOut("c", "AMBIGUOUS", [LABEL], ids, "SUPPORTED", "Kỳ vọng chưa có thước đo rõ ràng.")
    rows, _ = validate_citations([row], {"c": ids}, dict.fromkeys(ids), masked_clause_texts={"c": VAGUE}, role=role)
    assert rows[0].citation_ids == ([KEY] if KEY in ids else [])
    if KEY not in ids:
        assert rows[0].evidence_status == "INSUFFICIENT_EVIDENCE" and rows[0].need_review


@pytest.mark.parametrize("role", ["EMPLOYEE", "EMPLOYER"])
def test_publication_cannot_be_inferred_from_a_subjective_target(role):
    row = RiskItemOut("c", "AMBIGUOUS", [LABEL], [KEY, RULE], "SUPPORTED", "Công ty chưa công bố quy chế thưởng.")
    rows, _ = validate_citations([row], {"c": [KEY, RULE]}, {KEY: SOURCE, RULE: SOURCE}, masked_clause_texts={"c": VAGUE}, role=role)
    assert rows[0].evidence_status == "INSUFFICIENT_EVIDENCE"
    assert rows[0].citation_ids == [] and "công bố" not in rows[0].explanation
    explicit = VAGUE + " Quy chế thưởng chưa được công bố."
    rows, _ = validate_citations([row], {"c": [KEY, RULE]}, {KEY: SOURCE, RULE: SOURCE}, masked_clause_texts={"c": explicit}, role=role)
    assert RULE in rows[0].citation_ids
