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


@pytest.mark.parametrize("limit", [6, 30, 36, 60, 90, 180])
def test_cited_college_limit(limit):
    row = check("Công việc yêu cầu cao đẳng. Thử việc 90 ngày.", "PROBATION",
                ["art25:cl2"], f"Thử việc vượt {limit} ngày.")
    assert (row.evidence_status == "SUPPORTED") == (limit == 60)
    if limit != 60:
        assert row.need_review and not row.citation_ids


@pytest.mark.parametrize("text,refs,claim,ok", [
    ("Yêu cầu trung cấp. Thử việc 42 ngày.", ["art25:cl3"], "42 ngày vượt mức tối đa 30 ngày.", True),
    ("Yêu cầu cao đẳng. Thử việc 90 ngày.", ["art25:cl3"], "Thử việc vượt 30 ngày.", False),
    ("Yêu cầu cao đẳng. Thử việc 90 ngày.", ["art25:cl2", "art25:cl3"], "Vượt 30 ngày.", False),
    ("Yêu cầu cao đẳng. Thử việc 60 ngày.", ["art25:cl2"], "Thử việc vượt 60 ngày.", False),
    ("Yêu cầu cao đẳng. Thử việc 90 ngày.", ["art25:cl2"], "90 ngày vượt 60 ngày.", True),
    ("Yêu cầu cao đẳng. Thử việc 90 ngày.", ["art25:cl2"], "90 ngày vượt 60 ngày làm việc.", False),
    ("Yêu cầu cao đẳng. Thử việc 90 ngày.", ["art25:cl2"], "Thử việc vượt 3 tháng.", False),
    ("Yêu cầu cao đẳng. Thử việc 90 ngày.", ["art25:cl2"], "Thử việc 60 ngày vượt ngưỡng 90 ngày.", False),
    ("Người quản lý doanh nghiệp thử việc 200 ngày.", ["art25:cl1"], "Vượt 180 ngày.", True),
])
def test_duration_claim_scope(text, refs, claim, ok):
    assert (check(text, "PROBATION", refs, claim).evidence_status == "SUPPORTED") == ok


@pytest.mark.parametrize("text", [
    "Công việc yêu cầu trình độ cao đẳng. Không áp dụng thử việc 90 ngày.",
    "Công việc không yêu cầu trình độ cao đẳng. Thử việc 90 ngày.",
    "Công việc yêu cầu cao đẳng. Không được thử việc 90 ngày.",
    "Công việc yêu cầu cao đẳng. Thử việc không quá 90 ngày.",
])
def test_negative_or_unconfirmed_trial_is_not_an_agreed_duration(text):
    row = check(text, "PROBATION", ["art25:cl2"], "Thời gian thử việc 90 ngày vượt giới hạn 60 ngày.")
    assert row.need_review and row.evidence_status == "INSUFFICIENT_EVIDENCE"
    assert not row.citation_ids


def test_repeating_limit_as_the_agreed_duration_does_not_prove_a_violation():
    row = check("Yêu cầu cao đẳng. Thử việc 90 ngày.", "PROBATION",
                ["art25:cl2"], "Thời gian thử việc 60 ngày vượt giới hạn 60 ngày.")
    assert row.need_review and not row.citation_ids


def test_duration_reads_current_provision():
    from types import SimpleNamespace

    ref = "BLLD2019:art25:cl2"
    item = RiskItemOut("c", "LEGAL_VIOLATION", ["PROBATION"], [ref], "SUPPORTED", "Vượt 60 ngày.")
    for provision, expected in [("2. Không quá 60 ngày đối với công việc...", True),
                                 ("2. Không quá 50 ngày đối với công việc...", False),
                                 ("Không có ngưỡng.", False)]:
        rows, _ = validate_citations(
            [item], {"c": [ref]}, {ref: SimpleNamespace(content=provision)},
            masked_clause_texts={"c": "Công việc yêu cầu cao đẳng. Thử việc 90 ngày."}, local_scope=True,
        )
        assert (rows[0].evidence_status == "SUPPORTED") == expected


@pytest.mark.parametrize("source,claim", [
    ("Thử việc theo thỏa thuận. Sau đó làm việc 90 ngày.", "Thử việc vượt 60 ngày."),
    ("Thử việc 90 ngày.", "Thử việc 60 ngày vượt 90 ngày."),
    ("Thử việc 90 ngày.", "Thử việc vượt ba mươi ngày."),
    ("Thử việc 90 ngày.", "Thời gian thử việc tối đa 90 ngày, cao hơn 60 ngày."),
    ("Thử việc 90 ngày.", "Thử việc 90 ngày, vượt giới hạn 30 ngày thay vì 60 ngày."),
    ("Thử việc 90 ngày.", "Thử việc vượt 60 ngày theo khoản 3 Điều 25."),
])
def test_duration_conflicts(source, claim):
    row = check("Yêu cầu cao đẳng. " + source, "PROBATION", ["art25:cl2"], claim)
    assert row.need_review and not row.citation_ids


@pytest.mark.parametrize("ref,claim,ok", [
    ("art20:cl2:ptb", "Thời hạn tối đa là 24 tháng.", False),
    ("art20:cl2", "Thời hạn không được quá 36 tháng.", False),
    ("art20:cl2:ptc", "Hợp đồng không được vượt quá 36 tháng.", False),
    ("art20:cl2:ptb", "Thời hạn tối đa của hợp đồng là 36 tháng.", False),
    ("art20:cl2:ptb", "Thời hạn sau gia hạn là 12 tháng.", True),
    ("art20:cl2:pta", "Thời hạn hợp đồng không quá 36 tháng.", False),
    ("art20:cl2:ptc", "Thời hạn bị giới hạn 18 tháng.", False),
    ("art20:cl1:ptb", "Thời hạn hợp đồng tối đa 36 tháng.", True),
    ("art20:cl2:ptb", "Sau 30 ngày không ký mới thì chuyển sang không xác định thời hạn.", True),
])
def test_renewal_does_not_establish_month_cap(ref, claim, ok):
    result = check("Hợp đồng xác định thời hạn 42 tháng, hết hạn vẫn tiếp tục làm việc.",
                   "CONTRACT_TERM_TYPE", [ref], claim)
    assert (result.evidence_status == "SUPPORTED") == ok
    if not ok:
        assert result.need_review and not result.citation_ids

def test_cap_with_duration_provision_retained():
    refs = ["art20:cl1:ptb", "art20:cl2:ptb"]
    result = check("Hợp đồng 42 tháng.", "CONTRACT_TERM_TYPE", refs, "Thời hạn tối đa là 36 tháng.")
    assert result.evidence_status == "SUPPORTED"
