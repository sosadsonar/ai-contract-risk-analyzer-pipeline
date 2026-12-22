"""Regression tests for the 4 N2/376 wording and regional-rate cases."""

from types import SimpleNamespace

import pytest
from app.result.drafts import _draft
from app.risk.regional import wrong_regional_rate


def _wording(text: str, label: str, refs: dict[str, str], role: str = "EMPLOYEE"):
    risk = dict(
        risk_labels=[label],
        risk_basis=[dict(label=label, basis_type="LEGAL_VIOLATION")],
        citation_ids=list(refs),
        severity="HIGH",
        evidence_status="SUPPORTED",
    )
    sources = {}
    for key, body in refs.items():
        _, art, *cl = key.split(":")
        sources[key] = dict(
            article=art[3:],
            clause=cl[0][2:] if cl else None,
            content=body,
            document_name="Bộ luật Lao động 2019",
        )
    return _draft(role, risk, text, sources)


@pytest.mark.parametrize("role", ["EMPLOYEE", "EMPLOYER"])
def test_explicit_probation_wage_passive(role: str):
    refs = {"BLLD2019:art26": "Tiền lương thử việc ít nhất phải bằng 85% mức lương của công việc đó."}
    clause = "4.2. Trong thời gian thử việc, Bên B chỉ được trả 78% mức lương của công việc."
    result = _wording(clause, "PROBATION", refs, role)
    assert result is not None and "85%" in result["suggested_text"]
    assert _wording(clause.replace("78", "90"), "PROBATION", refs, role) is None
    assert _wording(clause.replace("chỉ", "không"), "PROBATION", refs, role) is None
    assert _wording(clause.replace("78%", "78% phụ cấp và 100%"), "PROBATION", refs, role) is None
    assert _wording(clause + " Có ngoại lệ.", "PROBATION", refs, role) is None


def test_weekly_cap_two_sources():
    refs = {
        "BLLD2019:art105:cl1": (
            "1. Thời giờ làm việc bình thường không quá 08 giờ trong 01 ngày "
            "và không quá 48 giờ trong 01 tuần."
        ),
        "BLLD2019:art105:cl2": (
            "2. Trường hợp theo tuần thì thời giờ làm việc bình thường không quá 10 giờ "
            "trong 01 ngày và không quá 48 giờ trong 01 tuần."
        ),
    }
    clause = "3.2. Nhân viên làm việc bình thường 52 giờ mỗi tuần."
    result = _wording(clause, "WORKING_HOURS_OVERTIME", refs)
    assert result is not None and "48 giờ" in result["suggested_text"]
    assert _wording(clause.replace("52", "48"), "WORKING_HOURS_OVERTIME", refs) is None
    assert _wording(clause.replace("52", "không quá 52"), "WORKING_HOURS_OVERTIME", refs) is None
    assert _wording(clause.replace("bình thường", "bao gồm cả làm thêm"), "WORKING_HOURS_OVERTIME", refs) is None
    bad_refs = dict(refs, **{"BLLD2019:art105:cl2": "Không xác định giới hạn"})
    assert _wording(clause, "WORKING_HOURS_OVERTIME", bad_refs) is None


def test_parenthesized_rate_mismatch(monkeypatch):
    monkeypatch.setattr("app.risk.regional.regional_rates", lambda ids, effective: {"i": (5000000, 24000)})
    item = SimpleNamespace(
        risk_labels=["WAGE_AMOUNT_COMPONENTS"],
        citation_ids=["table"],
        explanation="Mức tối thiểu vùng I (5.000.000 đồng/giờ) bị áp sai.",
    )
    assert wrong_regional_rate(item, {})
    item.explanation = item.explanation.replace("/giờ", "/tháng")
    assert not wrong_regional_rate(item, {})
