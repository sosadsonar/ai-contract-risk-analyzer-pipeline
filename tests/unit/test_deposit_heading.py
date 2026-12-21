from types import SimpleNamespace

import pytest
from app.ai.risk_adapter import RiskItemOut
from app.risk.citation_validator import validate_citations
from app.risk.local_obligations import obligation, target_key

KEY = "BLLD2019:art17:cl2"
LAW = ("2. Yêu cầu người lao động phải thực hiện biện pháp bảo đảm bằng tiền hoặc tài sản khác "
       "cho việc thực hiện hợp đồng lao động.")
TERM = "Bên B phải đặt cọc 7.500.000 đồng để bảo đảm thực hiện hợp đồng lao động."
TITLE = "Điều 9. Tiếp nhận công việc\n1. "


def checked(text, reason, *, accepted=False, law=LAW):
    item = RiskItemOut("cl_5", "LEGAL_VIOLATION", ["DEPOSIT_DOCUMENT_HELD"], [KEY], "SUPPORTED", reason, sanitized=accepted)
    return validate_citations([item], {"cl_5": [KEY]}, {KEY: SimpleNamespace(content=law)},
                              masked_clause_texts={"cl_5": text}, local_scope=True)[0][0]


@pytest.mark.parametrize("title", [TITLE, "Điều 6. Nhận việc\n6.2. ", "Điều 3. Bảo đảm thực hiện hợp đồng\n2) "])
def test_ordinary_heading_keeps_the_same_evidence_check(title):
    text = title + TERM
    assert target_key(text) == KEY
    duty = obligation(text, KEY, LAW)
    assert duty and duty.matches(text, {"quote": "phải đặt cọc", "previous": ""})
    result = checked(text, duty.reason, accepted=True)
    assert result.citation_ids == [KEY] and "không được" in result.explanation
    assert checked(text, duty.reason, accepted=True, law="Khác").need_review


@pytest.mark.parametrize("text", [TITLE+TERM, TITLE+TERM.replace("phải", "không phải"),
                                  "Điều 6. Không áp dụng nội dung sau\n1. "+TERM, TITLE+TERM+" Trừ khi có thỏa thuận."])
def test_false_exception_never_survives_without_grounded_span(text):
    result = checked(text, "Điều 17 chỉ cho phép yêu cầu bảo đảm bằng tiền khi có thỏa thuận cụ thể.")
    assert result.need_review and not result.citation_ids and "cho phép" not in result.explanation
