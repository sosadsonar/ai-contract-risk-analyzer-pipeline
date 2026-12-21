from types import SimpleNamespace as NS

import pytest
from app.ai.local_review import evidence_check
from app.risk.lint import lint_explanation

ID = "BLLD2019:art26"
LAW = "Điều 26. Tiền lương thử việc\nTrong thời gian thử việc tiền lương ít nhất phải bằng 85% mức lương của công việc đó."
BASE = "8.4. Mức lương của công việc Lập trình viên là 18.000.000 đồng/tháng (mười tám triệu đồng)."
PAY = "3.2. Trong thời gian thử việc, Bên B nhận 70% mức lương của công việc quy định tại khoản 8.4, tương ứng 12.600.000 đồng/tháng."
TITLE = "Bên B thử việc một lần trong 30 ngày kể từ ngày nhận việc, hưởng 85% mức lương theo chức danh tại khoản 8.4."
SALARY = "8.4. Mức lương theo chức danh là 16.000.000 đồng/tháng. Bên A hỗ trợ tiền ăn 700.000 đồng/tháng."


def explain(text=PAY, *lines, role="EMPLOYEE", law=LAW):
    def entry(i, s):
        return NS(clause_id=str(i), masked_text=s, related_clauses=[], qualified_parent=False, candidate_ids=[ID])
    contract = [entry(i, s) for i, s in enumerate((text, *lines))]
    check = evidence_check(contract[0], role, {ID: NS(content=law)}, contract=contract)
    if check:
        from app.risk.citation_validator import validate_citations
        catalog = {ID: NS(content=law)}
        verified, _ = validate_citations(
            check.resolve(True, contract[0]), {"0": [ID]}, catalog,
            masked_clause_texts={c.clause_id: c.masked_text for c in contract}, local_scope=True, role=role,
        )
        result, = verified
        assert result.evidence_status == "SUPPORTED"
        assert not lint_explanation(result.explanation, [ID])
        return result.explanation
    return ""


def test_role_and_monthly_difference():
    employee = explain(PAY, BASE)
    employer = explain(PAY, BASE, role="EMPLOYER")
    assert "Bạn" in employee and "Doanh nghiệp" in employer
    for message in [employee, employer]:
        assert all(part in message for part in ("8.4", "18.000.000", "12.600.000", "15.300.000", "2.700.000"))
    changed = explain(PAY, BASE, law=LAW.replace("85%", "80%"))
    assert "14.400.000" in changed and "1.800.000" in changed


def test_equal_floor_does_not_claim_unpaid_wage_or_count_allowance():
    msg = explain(TITLE, SALARY)
    assert "13.600.000" in msg and "2.400.000" in msg
    assert "thiếu" not in msg and "700.000" not in msg
    assert not explain(TITLE, SALARY, role="EMPLOYER")


@pytest.mark.parametrize("lines", [
    (), (BASE, BASE), (BASE, "8.4. Câu khác."), (BASE.replace("8.4", "8.40"),),
    (BASE.replace("18.", "19."),), (BASE.replace("tám", "chín"),), (BASE.replace("tháng", "tuần"),),
    (BASE + " Lương thực nhận tùy theo sản lượng.",), (BASE.replace("của công việc", "theo chức danh"),),
    (BASE, "Phụ lục sửa mức lương tại khoản 8.4 thành 21.000.000 đồng/tháng."),
])
def test_no_unsupported_amounts(lines):
    assert "đồng" not in explain(PAY, *lines)


def test_disagreeing_stated_pay_never_used_for_arithmetic():
    assert "đồng" not in explain(PAY.replace("12.600", "12.800"), BASE)
