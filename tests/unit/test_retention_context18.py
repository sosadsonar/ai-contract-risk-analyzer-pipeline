"""A quoted, conditional or withdrawn duty cannot justify an affirmative rewrite."""

import pytest
from app.ai.risk_adapter import RiskItemOut
from app.result.drafts import project
from app.risk.citation_validator import validate_citations

KEY = "BLLD2019:art17:cl1"
LABEL = "DEPOSIT_DOCUMENT_HELD"
FACT = "Công ty giữ bản chính bằng tốt nghiệp của người lao động trong thời gian làm việc."


def draft(text):
    risk = dict(clause_id="c", risk_labels=[LABEL], severity="HIGH", evidence_status="SUPPORTED",
                risk_basis=[dict(label=LABEL, basis_type="LEGAL_VIOLATION")], citation_ids=[KEY])
    law = dict(citation_id=KEY, document_name="Bộ luật Lao động 2019", article="17", clause="1",
               content="Giữ bản chính giấy tờ tùy thân, văn bằng, chứng chỉ của người lao động.")
    result = project(dict(role="EMPLOYEE", risks=[risk], citations=[law],
                          clauses=[dict(clause_id="c", original_text=text)]))
    assert risk == {k: v for k, v in result["risks"][0].items() if k != "recommendation"}
    return result["risks"][0].get("recommendation")


def validate(text):
    item = RiskItemOut("c", "LEGAL_VIOLATION", [LABEL], [KEY], "SUPPORTED", "Giữ bản chính")
    rows, _ = validate_citations([item], {"c": [KEY]}, {KEY: None},
                                masked_clause_texts={"c": text}, local_scope=True)
    return rows[0]


@pytest.mark.parametrize("prefix", [
    "Điều 7. Ví dụ bị cấm\n", "Điều 7. Nếu có thỏa thuận riêng, ",
    "Điều 7. Không áp dụng quy định sau:\n", "Điều 7. Nội dung đã bị hủy\n",
])
def test_qualified_heading_requires_review(prefix):
    result = validate(prefix + FACT)
    assert result.need_review and not result.citation_ids
    assert result.evidence_status == "INSUFFICIENT_EVIDENCE"


@pytest.mark.parametrize("text", [
    "Ví dụ: " + FACT, "Giả sử " + FACT, "Điều 7. Nội dung đã bị hủy\n" + FACT,
    FACT + " Quy định này đã được bãi bỏ.", FACT + " Bản chính được trả ngay sau khi đối chiếu.",
])
def test_no_rewrite_for_nonoperative_or_mixed_clause(text):
    assert not draft(text)


@pytest.mark.parametrize("prefix", ["", "Điều 7. Hồ sơ\n", "Điều 7. "])
def test_standalone_affirmative_retention(prefix):
    assert validate(prefix + FACT).evidence_status == "SUPPORTED"
    assert draft(prefix + FACT)


def test_article_with_inline_diploma_fact():
    assert draft("Điều 1. Công ty giữ bản chính văn bằng của người lao động trong suốt thời hạn hợp đồng.")


@pytest.mark.parametrize("masked", [True, False])
def test_withdrawn_retention_is_not_supported_outside_local_mode(masked):
    key = "masked_clause_texts" if masked else "clause_texts"
    text = "Điều 7. Không áp dụng quy định sau:\n" + FACT
    item = RiskItemOut("c", "LEGAL_VIOLATION", [LABEL], [KEY], "SUPPORTED", "Giữ bản chính")
    rows, _ = validate_citations([item], {"c": [KEY]}, {KEY: None}, **{key: {"c": text}})
    assert rows[0].need_review and not rows[0].citation_ids
