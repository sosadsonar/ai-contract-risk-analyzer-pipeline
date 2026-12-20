from types import SimpleNamespace

import pytest
from app.ai.risk_adapter import RiskItemOut
from app.risk.citation_validator import validate_citations

PAY = "BLLD2019:art26"
MID = "BLLD2019:art25:cl3"
CO = "BLLD2019:art25:cl2"
E = {
    PAY: SimpleNamespace(content="Ít nhất phải bằng 85% mức lương của công việc đó."),
    MID: SimpleNamespace(content="Không quá 30 ngày đối với công việc cần trình độ trung cấp."),
    CO: SimpleNamespace(content="Không quá 60 ngày đối với công việc cần trình độ cao đẳng trở lên."),
}


def apply(text, cid=PAY, effective=None, allowed=None, basis="LEGAL_VIOLATION"):
    item = RiskItemOut("cl_0001", basis, ["PROBATION"], [cid], "SUPPORTED", "Điều khoản có rủi ro thử việc.")
    return validate_citations(
        [item], {"cl_0001": allowed if allowed is not None else [cid]}, E if effective is None else effective, masked_clause_texts={"cl_0001": text}
    )


@pytest.mark.parametrize(
    "text,cid",
    [
        ("Lương thử việc bằng 88% mức lương của chính công việc đã thỏa thuận.", PAY),
        ("Lương thử việc được thanh toán bằng 100% mức lương của công việc đã thỏa thuận.", PAY),
        ("Tiền lương thử việc bằng 85,5% mức lương của công việc đó.", PAY),
        ("Công việc yêu cầu trình độ trung cấp được thử việc một lần trong 18 ngày.", MID),
        ("Công việc yêu cầu trình độ trung cấp, thử việc một lần trong 30 ngày.", MID),
        ("Chuyên viên có công việc yêu cầu trình độ đại học thử việc một lần trong 40 ngày.", CO),
    ],
)
def test_closed_compliant_fact_does_not_retain_legal_violation(text, cid):
    out, stats = apply(text, cid)
    assert out == [] and stats.contradicted_by_clause == 1


@pytest.mark.parametrize(
    "text,cid",
    [
        ("Lương thử việc bằng 75% mức lương của chính công việc đã thỏa thuận.", PAY),
        ("Lương thử việc bằng 88% mức lương cơ bản.", PAY),
        ("Lương thử việc bằng 88% mức lương của công việc đó nếu đạt KPI.", PAY),
        ("Lương thử việc bằng 88% mức lương của công việc đó sau khi trừ tiền bảo hộ.", PAY),
        ("Công việc yêu cầu trình độ trung cấp thử việc hai lần trong 18 ngày.", MID),
        ("Công việc yêu cầu trình độ trung cấp thử việc một lần trong 45 ngày.", MID),
        ("Công việc yêu cầu trình độ trung cấp thử việc một lần trong 18 ngày và phải nộp tiền bảo đảm.", MID),
    ],
)
def test_conditions_or_noncompliance_are_not_silently_removed(text, cid):
    assert len(apply(text, cid)[0]) == 1


def test_scope_proof_must_be_supplied_effective_and_compatible():
    text = "Lương thử việc bằng 88% mức lương của công việc đã thỏa thuận."
    assert len(apply(text, effective={})[0]) == 1
    assert len(apply(text, allowed=[])[0]) == 1
    assert len(apply(text, effective={PAY: SimpleNamespace(content="Chưa xác định mức áp dụng.")})[0]) == 1
    assert len(apply(text, basis="UNFAVORABLE")[0]) == 1


def test_changed_provision_bound_is_not_replaced_by_a_hardcoded_number():
    text = "Lương thử việc bằng 88% mức lương của công việc đó."
    proof = {PAY: SimpleNamespace(content="Ít nhất phải bằng 95% mức lương của công việc đó.")}
    assert len(apply(text, effective=proof)[0]) == 1


def test_discarding_a_warning_does_not_hide_invalid_citation_counts():
    item = RiskItemOut("cl_0001", "LEGAL_VIOLATION", ["PROBATION"], ["UNKNOWN:art1"], "SUPPORTED", "Điều khoản có rủi ro thử việc.")
    out, stats = validate_citations(
        [item], {"cl_0001": [PAY]}, E, masked_clause_texts={"cl_0001": "Lương thử việc bằng 88% mức lương của công việc đó."}
    )
    assert len(out) == 1 and stats.outside_candidate == 1 and stats.contradicted_by_clause == 0


@pytest.mark.parametrize(
    "text",
    [
        "Lương thử việc được trả bằng 75% mức lương của chính công việc đã thỏa thuận.",
        "Trong giai đoạn thử việc nhân viên chỉ nhận 65% mức lương của chính công việc đó.",
    ],
)
def test_single_underpaid_probation_fact_uses_specific_label_once(text):
    item = RiskItemOut(
        "cl_0001", "LEGAL_VIOLATION", ["PROBATION", "WAGE_AMOUNT_COMPONENTS"], [PAY], "SUPPORTED", "Tiền lương thử việc thấp hơn mức yêu cầu."
    )
    out, _ = validate_citations([item], {"cl_0001": [PAY]}, E, masked_clause_texts={"cl_0001": text})
    assert out[0].risk_labels == ["PROBATION"]
    assert out[0].labels_dropped == ["WAGE_AMOUNT_COMPONENTS"]
    assert item.risk_labels == ["PROBATION", "WAGE_AMOUNT_COMPONENTS"]


def test_mixed_obligation_does_not_trigger_specific_label_normalization():
    item = RiskItemOut(
        "cl_0001", "LEGAL_VIOLATION", ["PROBATION", "WAGE_AMOUNT_COMPONENTS"], [PAY], "SUPPORTED", "Tiền lương thử việc thấp hơn mức yêu cầu."
    )
    out, _ = validate_citations(
        [item],
        {"cl_0001": [PAY]},
        E,
        masked_clause_texts={"cl_0001": "Lương thử việc bằng 75% mức lương của công việc đó và lương chính thức thấp hơn mức tối thiểu vùng."},
    )
    assert out[0].risk_labels == item.risk_labels


def test_different_legal_basis_must_not_be_suppressed_by_numeric_compliance():
    item = RiskItemOut(
        "cl_0001", "LEGAL_VIOLATION", ["PROBATION"], ["BLLD2019:art24:cl3"], "SUPPORTED", "Hợp đồng ngắn hạn không được áp dụng thử việc."
    )
    effective = {**E, "BLLD2019:art24:cl3": SimpleNamespace(content="Không áp dụng thử việc với hợp đồng dưới 01 tháng.")}
    out, _ = validate_citations(
        [item],
        {"cl_0001": [MID, "BLLD2019:art24:cl3"]},
        effective,
        masked_clause_texts={"cl_0001": "Công việc yêu cầu trình độ trung cấp thử việc một lần trong 18 ngày."},
    )
    assert len(out) == 1


def test_short_contract_context_blocks_numeric_suppression():
    item = RiskItemOut("cl_0001", "LEGAL_VIOLATION", ["PROBATION"], [MID], "SUPPORTED", "Thời gian thử việc có rủi ro.")
    out, _ = validate_citations(
        [item],
        {"cl_0001": [MID]},
        E,
        masked_clause_texts={
            "cl_0001": "Công việc yêu cầu trình độ trung cấp thử việc một lần trong 18 ngày.",
            "cl_0002": "Hợp đồng lao động có thời hạn 20 ngày.",
        },
    )
    assert len(out) == 1


def test_wrong_qualification_reference_requires_review():
    text = "Chuyên viên có công việc yêu cầu trình độ đại học thử việc một lần trong 40 ngày."
    out, stats = apply(text, cid=MID)
    assert out[0].need_review and out[0].evidence_status == "INSUFFICIENT_EVIDENCE"
    assert stats.out_of_scope == 1


def test_unknown_job_or_mixed_clause_does_not_force_qualification_reference():
    text = "Thử việc 40 ngày và có nghĩa vụ làm thêm giờ theo thỏa thuận."
    out, _ = apply(text, cid=MID)
    assert out[0].citation_ids == [MID]


def test_substantive_heading_is_not_discarded_before_fact_validation():
    text = "Điều 1. Chỉ thanh toán nếu đạt KPI\nLương thử việc bằng 88% mức lương của công việc đó."
    assert len(apply(text)[0]) == 1
