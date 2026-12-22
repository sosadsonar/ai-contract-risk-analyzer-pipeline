from types import SimpleNamespace as Obj

import pytest
from app.ai.risk_adapter import RiskItemOut
from app.risk.citation_validator import validate_citations


@pytest.mark.parametrize("status", ["manual_review", "verify_unit", "unresolved"])
def test_wage_area_hold_cannot_be_bypassed_by_a_mixed_paragraph(status):
    key = "ND293_2025:art3:cl1"
    text = "Mức lương theo chức danh là 4.610.000 đồng/tháng. Ngày nhận việc: 20/12/2025."
    risk = RiskItemOut("cl_0001", "LEGAL_VIOLATION", ["WAGE_AMOUNT_COMPONENTS"], [key], "SUPPORTED",
                      "Lương thấp hơn lương tối thiểu.")
    rows, _ = validate_citations([risk], {"cl_0001": [key]}, {key: Obj(content="Bảng lương tối thiểu")},
                                 local_scope=True, role="EMPLOYEE", masked_clause_texts={"cl_0001": text},
                                 wage_area={"status": status})
    row, = rows
    assert row.need_review and row.evidence_status == "INSUFFICIENT_EVIDENCE" and not row.citation_ids
