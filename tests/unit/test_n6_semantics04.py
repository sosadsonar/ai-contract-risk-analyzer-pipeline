"""Closed claims on new inputs must keep factual limits and exceptions."""

from types import SimpleNamespace

from app.ai.risk_adapter import RiskItemOut
from app.risk.citation_validator import validate_citations
from app.risk.closed_clause_controls import holds_diploma_until_exit, probation_shortfall


def test_trial_pay_wording():
    sentence = "Trong giai đoạn thử việc, nhân viên chỉ nhận 63% mức lương của công việc."
    law = "Lương thử việc ít nhất bằng 85% mức lương của công việc."
    assert probation_shortfall(sentence, law) == 85
    assert not probation_shortfall(sentence.replace("63", "89"), law)
    assert not probation_shortfall(sentence.replace("chỉ", "không chỉ"), law)


def test_custody_variants():
    sentence = "4.5. Bên A giữ bản chính bằng tốt nghiệp của người lao động cho đến khi hợp đồng lao động chấm dứt."
    assert holds_diploma_until_exit(sentence)
    assert not holds_diploma_until_exit(sentence.replace("giữ", "không giữ"))
    assert not holds_diploma_until_exit(sentence.replace("chấm dứt", "được đối chiếu"))


def test_bank_fees_cannot_be_inferred_from_identity():
    key = "BLLD2019:art96:cl2"
    sentence = "4.2. Tài khoản nhận lương số <BANK>_____ đứng tên <NAME>____ tại Ngân hàng <ORG>____."
    law = "Người sử dụng lao động phải trả các loại phí liên quan đến việc mở tài khoản và chuyển tiền lương."

    def check(source):
        item = RiskItemOut("cl_0008", "UNFAVORABLE", ["PAYMENT_TIMING_METHOD"], [key], "SUPPORTED", "Chưa ghi rõ bên chịu phí chuyển tiền.")
        return validate_citations(
            [item], {"cl_0008": [key]}, {key: SimpleNamespace(content=law)}, masked_clause_texts={"cl_0008": source}, local_scope=True
        )[0]

    assert not check(sentence)
    assert check(sentence + " Bên B chịu phí chuyển tiền.")
    assert check(sentence.replace("<ORG>____", "của Bên A"))


def test_direct_deposit_check_requires_amount_and_matching_source():
    from app.ai.local_review import confirms_span, evidence_check
    from app.ai.risk_adapter import RiskItemIn

    key = "BLLD2019:art17:cl2"
    law = "Yêu cầu người lao động phải thực hiện biện pháp bảo đảm bằng tiền hoặc tài sản khác cho việc thực hiện hợp đồng lao động."
    catalog = {key: SimpleNamespace(content=law)}
    text = "Bên B phải đặt cọc 950.000 đồng để bảo đảm thực hiện hợp đồng."

    def probe(t, ids):
        return RiskItemIn("cl_0003", t, ["OTHER"], ids)

    item = probe(text, [key])
    check = evidence_check(item, "EMPLOYER", catalog)
    assert check and check.ids == (key,)
    assert confirms_span(check, item, dict(quote="phải đặt cọc", previous=""))
    assert not confirms_span(check, item, dict(quote="bảo đảm", previous=""))
    assert not evidence_check(probe(text.replace("phải", "không phải"), [key]), "EMPLOYEE", catalog)
    assert not evidence_check(probe(text, []), "EMPLOYEE", catalog)


def test_ordinal_is_not_contract_number():
    key = "BLLD2019:art127:cl2"
    source = "8.1. Mỗi lần đi muộn, công ty phạt tiền 35.000 đồng thay cho xử lý kỷ luật."
    rule = SimpleNamespace(content="Phạt tiền, cắt lương thay việc xử lý kỷ luật lao động.")
    item = RiskItemOut(
        "cl_0005", "LEGAL_VIOLATION", ["PENALTY_DEDUCTION_DAMAGES"], [key], "SUPPORTED", "Điều khoản số 5 của hợp đồng quy định phạt tiền."
    )
    [r], _ = validate_citations([item], {"cl_0005": [key]}, {key: rule}, masked_clause_texts={"cl_0005": source}, local_scope=True)
    assert r.explanation == "Điều khoản này quy định phạt tiền."
