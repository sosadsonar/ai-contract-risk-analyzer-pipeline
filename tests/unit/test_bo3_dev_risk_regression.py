from dataclasses import dataclass

import pytest
from app.risk.citation_validator import validate_citations


@dataclass(frozen=True)
class Risk:
    clause_id: str
    risk_labels: list[str]
    basis_type: str
    evidence_status: str
    citation_ids: list[str]
    explanation: str
    related_clause_ids: tuple[str, ...] = ()
    labels_dropped: tuple[str, ...] = ()
    need_review: bool = False
    sanitized: bool = False


PROB = "BLLD2019:art26"
ENTRY = "BLLD2019:art13:cl2"


def check(item, text, *, demo=True):
    return validate_citations([item], {"cl_0001": item.citation_ids},
                              dict.fromkeys(item.citation_ids, True),
                              clause_texts={"cl_0001": text} if demo else None)[0]


def test_job_clause_with_wrong_citation_is_not_a_term_violation():
    item = Risk("cl_0001", ["CONTRACT_TERM_TYPE"], "LEGAL_VIOLATION", "SUPPORTED", [ENTRY],
                "Điều 13 khoản 2 quy định việc giao kết hợp đồng.")
    plain = "Điều 1. Công việc\nNgười lao động làm công việc kiểm kê tại kho của công ty."
    assert check(item, plain) == []
    assert check(item, plain, demo=False) == [item]
    assert check(item, plain + " Công ty có quyền ký lại hợp đồng thử việc.") == [item]
    assert check(item, plain + "\nThời hạn hợp đồng là 24 tháng.") == [item]


@pytest.mark.parametrize("role_variant", ["Khấu trừ trái luật", "Ảnh hưởng đến người lao động"])
def test_70_percent_is_one_probation_risk(role_variant):
    item = Risk("cl_0001", ["PROBATION", "WAGE_AMOUNT_COMPONENTS"], "LEGAL_VIOLATION",
                "SUPPORTED", [PROB], "Lương thử việc 70% thấp hơn 85%. " + role_variant)
    text = "Điều 2. Điều khoản thỏa thuận\nLương thử việc bằng 70% mức lương chính thức."
    final, = check(item, text)
    assert final.risk_labels == ["PROBATION"]
    assert final.citation_ids == [PROB]
    assert "70%" in final.explanation and "85%" in final.explanation
    assert check(item, text + " Áp dụng thử việc trong 999 ngày.")[0].risk_labels == item.risk_labels


def test_100_percent_is_a_control_for_pay_only():
    item = Risk("cl_0001", ["PROBATION"], "UNFAVORABLE", "SUPPORTED", [PROB],
                "Lương thử việc 100% là trên mức tối thiểu.")
    text = "Điều 2. Điều khoản thỏa thuận\nLương thử việc bằng 100% mức lương chính thức."
    assert check(item, text) == []
    assert check(item, text + " Thời gian thử việc là 999 ngày.")[0].risk_labels == ["PROBATION"]
    assert check(item, text + " Chỉ áp dụng nếu hoàn thành chỉ tiêu.")[0].risk_labels == ["PROBATION"]
