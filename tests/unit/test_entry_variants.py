from types import SimpleNamespace as NS

import pytest
from app.ai.risk_adapter import RiskItemOut
from app.risk.citation_validator import _local_scope
from app.risk.local_obligations import obligation, target_key

HELD = "BLLD2019:art17:cl1"
DEPOSIT = "BLLD2019:art17:cl2"
FINE = "BLLD2019:art127:cl2"
SOURCE = {
    HELD: "Giữ bản chính giấy tờ tùy thân, văn bằng, chứng chỉ của người lao động.",
    DEPOSIT: "Yêu cầu người lao động phải thực hiện biện pháp bảo đảm bằng tiền hoặc tài sản khác cho việc thực hiện hợp đồng lao động.",
    FINE: "Phạt tiền, cắt lương thay việc xử lý kỷ luật lao động.",
}


@pytest.mark.parametrize("text,key,fragment", [
    ("Trong thời gian làm việc, doanh nghiệp lưu giữ bản gốc chứng chỉ nghề của nhân viên.", HELD, "lưu giữ bản gốc chứng chỉ nghề"),
    ("Bên A yêu cầu giao bản chính văn bằng để bên A giữ đến khi nghỉ việc.", HELD, "giao bản chính văn bằng để bên A giữ"),
    ("Người lao động phải giao tiền bảo đảm 2.300.000 đồng để được ký hợp đồng.", DEPOSIT, "phải giao tiền bảo đảm"),
    ("Bên B phải nộp khoản tiền bảo đảm sáu triệu đồng để ký hợp đồng lao động.", DEPOSIT, "phải nộp khoản tiền bảo đảm"),
])
def test_single_entry_fact(text, key, fragment):
    for line in [text, "Điều 3. Điều khoản thỏa thuận\n" + text]:
        duty = obligation(line, key, SOURCE[key])
        assert target_key(line) == key and duty and duty.matches(line, {"quote": fragment, "previous": ""})
        assert duty.basis == ("AMBIGUOUS" if key == DEPOSIT else "LEGAL_VIOLATION")
        if key == DEPOSIT:
            assert "Nếu" in duty.explanation("EMPLOYEE") and "Nếu" in duty.explanation("EMPLOYER")
        assert not obligation(line + " Không áp dụng khi có yêu cầu khác.", key, SOURCE[key])
        assert not obligation("Điều 6. Hành vi bị cấm\n" + text, key, SOURCE[key])
        negative = line.replace("lưu giữ", "không lưu giữ").replace("yêu cầu", "không yêu cầu").replace("phải", "không phải")
        assert not obligation(negative, key, SOURCE[key])


def test_deposit_never_certified_by_unrelated_insurance_source():
    key = "BHXH2024:art13:cl4"
    item = RiskItemOut("c", "LEGAL_VIOLATION", ["DEPOSIT_DOCUMENT_HELD"], [key], "SUPPORTED", "Công ty yêu cầu nộp tiền trái luật.")
    assert not _local_scope(item, "Khi tuyển dụng công ty thu tiền ký quỹ 1 triệu đồng.", [key], {key: NS(content="Đóng bảo hiểm.")}, "EMPLOYEE")


def test_fine_with_indirect_object_does_not_invent_second_disciplinary_measure():
    text = "Điều 3. Điều khoản thỏa thuận\nMỗi lần đi trễ doanh nghiệp phạt tiền người lao động 120.000 đồng thay cho kỷ luật."
    labels = ["PENALTY_DEDUCTION_DAMAGES", "DISCIPLINE_OBLIGATION"]
    item = RiskItemOut("c", "LEGAL_VIOLATION", labels, [FINE], "SUPPORTED", "Phạt tiền và áp dụng đồng thời hai biện pháp kỷ luật.")
    result = _local_scope(item, text, [FINE], {FINE: NS(content=SOURCE[FINE])}, "EMPLOYER")
    assert result.risk_labels == labels[:1] and "120.000" in result.explanation and "đồng thời" not in result.explanation


@pytest.mark.parametrize("title", ["Điều 3. Hồ sơ nhân sự\n", "Điều 4. Giấy tờ\n", "Điều 8: "])
def test_explicit_retention_for_contract_duration(title):
    text = title + ("Công ty yêu cầu nhân viên giao bản gốc chứng chỉ để công ty giữ "
                    "trong suốt thời gian\nthực hiện hợp đồng lao động.")
    assert target_key(text) == HELD
    assert obligation(text, HELD, SOURCE[HELD])
    for changed in (text.replace("để công ty", "để nhân viên"), text.replace("giữ", "đối chiếu"),
                    text.replace("bản gốc", "bản sao"), text.replace("yêu cầu", "không yêu cầu"),
                    text + " Sau đó trả ngay trong ngày."):
        assert not obligation(changed, HELD, SOURCE[HELD])
