"""The recorded delay must survive the validator and report unchanged."""
from types import SimpleNamespace

import pytest
from app.ai.risk_adapter import RiskItemOut
from app.risk.citation_validator import validate_citations


@pytest.mark.parametrize("role", ["EMPLOYEE", "EMPLOYER"])
@pytest.mark.parametrize("reported", [39, 45])
@pytest.mark.parametrize("exit_phrase", [" và cấm nhân viên nghỉ ngang", " và cấm nhân viên nghỉ   ngang", " và cấm nghỉ ngang", ""])
def test_exit_delay_must_match_source(role, reported, exit_phrase):
    source = f"Do bất khả kháng, công ty có thể chậm trả lương 39 ngày{exit_phrase}."
    ref = "BLLD2019:art97:cl4"
    law = ("Vì lý do bất khả kháng đã tìm mọi biện pháp khắc phục nhưng không thể trả lương đúng hạn "
           "thì không được chậm quá 30 ngày;")
    claim = f"Chậm trả lương {reported} ngày vượt giới hạn tối đa 30 ngày."
    item = RiskItemOut("c", "LEGAL_VIOLATION", ["PAYMENT_TIMING_METHOD"], [ref], "SUPPORTED", claim)
    rows, _ = validate_citations([item], {"c": [ref]}, {ref: SimpleNamespace(content=law)},
                                 masked_clause_texts={"c": source}, local_scope=True, role=role)
    row, = rows
    assert row.evidence_status == ("SUPPORTED" if reported == 39 else "INSUFFICIENT_EVIDENCE")
    assert row.citation_ids == ([ref] if reported == 39 else [])
    assert row.need_review == (reported != 39)
    assert "45 ngày" not in row.explanation
    if reported == 39:
        assert "39 ngày" in row.explanation
