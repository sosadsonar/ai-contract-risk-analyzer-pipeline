"""Synthetic upload regressions. No provider, corpus or held-out inputs."""

from types import SimpleNamespace

import pytest
from app.ai.risk_adapter import RiskItemOut
from app.privacy.masker import mask
from app.privacy.pii_types import PiiType
from app.risk.citation_validator import validate_citations

PAY = "BLLD2019:art26"
SINGLE = "Điều 5. Thử việc\n1. Lương thử việc bằng 90% mức lương của công việc."


def review(text=SINGLE, role="EMPLOYEE", floor="85", context="", cite=PAY, allowed=True):
    provision = SimpleNamespace(content=f"Lương thử việc ít nhất phải bằng {floor}% mức lương của công việc đó.")
    item = RiskItemOut("c", "LEGAL_VIOLATION", ["PROBATION"], [cite], "SUPPORTED",
                       "Lương thử việc thấp hơn mức tối thiểu.")
    return validate_citations(
        [item], {"c": [PAY, cite] if allowed else []}, {PAY: provision},
        masked_clause_texts={"c": text, "other": context}, local_scope=True, role=role,
    )


@pytest.mark.parametrize("role", ["EMPLOYEE", "EMPLOYER"])
@pytest.mark.parametrize("text", [SINGLE, "Điều 8. Tiền lương thử việc\n8.2. Tiền lương thử việc bằng 85,5% mức lương của công việc đó."])
def test_numbered_closed_pay_disproves_wrong_shortfall(role, text):
    rows, stats = review(text, role)
    assert not rows and stats.contradicted_by_clause == 1


@pytest.mark.parametrize("options", [
    {"text": SINGLE + " Khi không đạt chỉ tiêu, công ty trừ thêm 20%."},
    {"text": SINGLE.replace("90%", "81%")},
    {"text": SINGLE.replace("Thử việc", "Chỉ áp dụng khi đạt chỉ tiêu")},
    {"floor": "93"},
    {"floor": "70% hoặc 95"},
    {"allowed": False},
    {"cite": "BLLD2019:art25:cl2"},
    {"context": "Hợp đồng lao động có thời hạn 15 ngày."},
])
def test_numbering_cannot_bypass_evidence_or_context(options):
    rows, stats = review(**options)
    assert len(rows) == 1 and not stats.contradicted_by_clause


@pytest.mark.parametrize("header,secret,kind", [
    ("Người lao động", "Trần Lam Mẫu", PiiType.PERSON_NAME),
    ("NLĐ", "Trần Lam Mẫu", PiiType.PERSON_NAME),
    ("Địa chỉ", "17 đường Gió Mẫu, phường Bông Mẫu", PiiType.RESIDENTIAL_ADDRESS),
    ("Năm sinh", "1994", PiiType.DATE_OF_BIRTH),
    ("Số tài khoản ngân hàng", "6200 1234 5680", PiiType.BANK_ACCOUNT),
])
def test_employee_table_masks_cell_without_touching_pay(header, secret, kind):
    prefix = f"STT | {header} | Lương\n1 | "
    suffix = " | 19.354.000 đồng\nThời hạn hợp đồng 24 tháng."
    source = prefix + secret + suffix
    result = mask(source)
    assert [(s.type, source[s.start:s.end]) for s in result.pii_spans] == [(kind, secret)]
    assert len(source) == len(result.masked_text)
    assert secret not in result.masked_text
    assert result.masked_text.startswith(prefix) and result.masked_text.endswith(suffix)


def test_role_column_preserves_descriptive_text_and_city_only():
    source = "Người lao động | Địa chỉ | Lương\nĐược nghỉ 24 giờ | Hà Nội | 19.354.000 đồng"
    assert mask(source).masked_text == source


def test_local_pay_check_uses_retrieved_floor_and_checks_other_clauses():
    from app.ai.local_review import routine_question
    from app.ai.risk_adapter import RiskItemIn

    target = RiskItemIn("c", SINGLE, ["PROBATION"], [PAY])
    law = {PAY: SimpleNamespace(content="Lương thử việc ít nhất phải bằng 87% mức lương của công việc đó.")}
    question = routine_question(target, law)
    assert "90%" in question and "87%" in question
    assert not routine_question(target, {})
    for other in ("Hợp đồng lao động có thời hạn 18 ngày.", "Công ty kéo dài thử việc.", "HĐLĐ có thời hạn 2 tuần."):
        assert not routine_question(target, law, contract=[target, RiskItemIn("b", other, [])])
    law[PAY].content = law[PAY].content.replace("87%", "95%")
    assert not routine_question(target, law)


@pytest.mark.parametrize("context", [
    "HĐLĐ có thời hạn 2 tuần.",
    "Thời hạn hợp đồng lao động là hai tuần.",
    "Điều 1. Thời hạn hợp đồng\n1. Hợp đồng này có thời hạn dưới một tháng.",
])
def test_short_term_context_prevents_dismissing_warning(context):
    rows, stats = review(context=context)
    assert len(rows) == 1 and not stats.contradicted_by_clause


@pytest.mark.parametrize("address_header", ["Địa chỉ thường trú", "Nơi cư trú", "Địa chỉ liên hệ"])
def test_employee_contact_column_does_not_disable_neighbors(address_header):
    prefix = f"Mã NV | Họ tên | {address_header} | Hộ chiếu | Lương\n"
    secrets = ["NV-4", "Tạ Mây Mẫu", "19 đường Mây Mẫu, phường Tân Mẫu", "X0000002"]
    source = prefix + " | ".join(secrets) + " | 14.000.000 đồng"
    result = mask(source)
    assert [source[s.start:s.end] for s in result.pii_spans] == secrets
    assert result.masked_text.startswith(prefix) and result.masked_text.endswith(" | 14.000.000 đồng")

@pytest.mark.parametrize("label", ["Mã nhân viên", "Mã NV", "Mã số nhân viên"])
@pytest.mark.parametrize("code", ["NV-4", "QZ7_A1", "0092"])
def test_employee_code_not_passed_through(label, code):
    source = f"{label}: {code}. Thử việc 25 ngày, lương 90%."
    result = mask(source)
    assert code not in result.masked_text
    assert len(result.masked_text) == len(source)
    assert result.masked_text.endswith(". Thử việc 25 ngày, lương 90%.")
    assert result.pii_spans[0].type == PiiType.EMPLOYEE_ID


def test_employee_code_requires_explicit_identifier():
    text = "Mã nhân viên được cấp sau 3 ngày. Khoản NV-4. Mã NV: 85%."
    assert mask(text).masked_text == text
