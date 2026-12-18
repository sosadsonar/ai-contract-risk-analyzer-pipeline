import pytest

from app.ai.risk_adapter import RiskItemOut
from app.risk.citation_validator import validate_citations

JOB = "Người lao động làm chuyên viên vận hành theo phân công của công ty."
TRIAL = "Thời gian thử việc là 60 ngày với mức lương 85% lương chính."
HOLD = "Công ty giữ bản chính văn bằng tốt nghiệp của người lao động trong thời gian làm việc."
DOC = "art17:cl1"


def check(text, label, refs, claim, available=True):
    ids = ["BLLD2019:" + ref for ref in refs]
    item = RiskItemOut("c", "LEGAL_VIOLATION", [label], ids, "SUPPORTED", claim)
    rows, _ = validate_citations(
        [item], {"c": ids}, dict.fromkeys(ids) if available else {},
        masked_clause_texts={"c": text}, local_scope=True,
    )
    return rows[0]


@pytest.mark.parametrize("text,label,ref,claim", [
    (JOB, "PROBATION", "art13:cl1", "Thử việc quá 3 tháng"),
    (JOB, "UNILATERAL_CHANGE", "art17:cl3", "Vi phạm quy định trả nợ"),
    (TRIAL, "PROBATION", "art21:cl1:ptđ", "Tối đa 36 ngày"),
    (TRIAL, "PROBATION", "art25:cl2", "Tối đa 36 ngày"),
    (TRIAL, "PROBATION", "art25:cl2", "Thử việc 60 ngày trái luật"),
    ("Công ty không giữ bản chính văn bằng.", "DEPOSIT_DOCUMENT_HELD", DOC, "Giữ bản chính"),
])
def test_unjustified(text, label, ref, claim):
    result = check(text, label, [ref], claim)
    assert result.evidence_status == "INSUFFICIENT_EVIDENCE"
    assert result.need_review and not result.citation_ids and claim not in result.explanation


def test_diploma():
    result = check(HOLD, "DEPOSIT_DOCUMENT_HELD", [DOC, "art17:cl3"], "Ngoại lệ du học")
    assert result.citation_ids == ["BLLD2019:" + DOC]
    assert result.evidence_status == "SUPPORTED" and "du học" not in result.explanation


def test_expired():
    assert not check(HOLD, "DEPOSIT_DOCUMENT_HELD", [DOC], "Sai", False).citation_ids


def test_debt_control():
    result = check("Buộc làm việc để trả nợ.", "DEPOSIT_DOCUMENT_HELD", ["art17:cl3"], "Trả nợ")
    assert result.evidence_status == "SUPPORTED"


def test_valid_duration():
    result = check("Công việc yêu cầu cao đẳng. Thử việc 90 ngày.", "PROBATION",
                   ["art25:cl2"], "Thử việc vượt 60 ngày.")
    assert result.evidence_status == "SUPPORTED"
