from types import SimpleNamespace

import pytest
from app.ai.risk_adapter import RiskItemOut
from app.risk.citation_validator import validate_citations
from app.risk.local_obligations import obligation, target_key

KEY = "BLLD2019:art22:cl2"
LIMIT = "BLLD2019:art20:cl1:ptb"
RULE = ("2. Phụ lục hợp đồng lao động quy định chi tiết, sửa đổi, bổ sung một số điều, khoản "
        "của hợp đồng lao động nhưng không được sửa đổi thời hạn của hợp đồng lao động.")
TERM = "Hai bên thỏa thuận dùng phụ lục hợp đồng lao động để sửa đổi thời hạn hợp đồng lao động từ 9 tháng thành 13 tháng."


@pytest.mark.parametrize("text", [TERM, "Điều 7. Thời hạn hợp đồng\n1. "+TERM,
                                  "Hai bên dùng phụ lục sửa thời hạn hợp đồng từ 2 tháng thành 4 tháng."])
def test_typed_obligation_requires_the_prohibition_and_contract_span(text):
    assert target_key(text) == KEY
    duty = obligation(text, KEY, RULE)
    assert duty and duty.violation
    assert duty.matches(text, {"quote":text, "previous":""})
    assert not duty.matches(text, {"quote":"thời hạn", "previous":""})
    assert not obligation(text, KEY, RULE.replace("không được", "được"))
    assert not obligation(text, LIMIT, RULE)


@pytest.mark.parametrize("text", [TERM.replace("dùng", "không dùng"), TERM.replace("13 tháng", "9 tháng"),
                                  TERM.replace("thời hạn", "tiền lương"), TERM+" Trừ trường hợp khác."])
def test_not_a_closed_extension(text):
    assert not obligation(text, KEY, RULE)


@pytest.mark.parametrize("role", ["EMPLOYER","EMPLOYEE"])
def test_duration_limit_does_not_support_a_claim_about_annexes(role):
    item = RiskItemOut("c", "LEGAL_VIOLATION", ["CONTRACT_TERM_TYPE"], [LIMIT], "SUPPORTED",
                       "Không được sửa thời hạn hợp đồng bằng phụ lục.")
    catalog = {KEY: SimpleNamespace(content=RULE), LIMIT: SimpleNamespace(content="Không quá 36 tháng.")}
    for text in [TERM, "Các bên sẽ gia hạn thời hạn hợp đồng bằng phụ lục."]:
        result = validate_citations([item], {"c":[LIMIT]}, catalog, masked_clause_texts={"c":text}, local_scope=True, role=role)[0][0]
        assert result.need_review and not result.citation_ids
