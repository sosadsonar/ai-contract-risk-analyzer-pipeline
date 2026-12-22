from dataclasses import replace
from types import SimpleNamespace

import pytest
from app.ai.risk_adapter import RiskItemOut
from app.result.drafts import _draft
from app.risk.citation_validator import validate_citations
from app.risk.local_obligations import obligation

HELD = "BLLD2019:art17:cl1"
SECURITY = "BLLD2019:art17:cl2"
DOC = "Bộ luật Lao động 2019"
LAW = {
    HELD: SimpleNamespace(content="1. Giữ bản chính giấy tờ tùy thân, văn bằng, chứng chỉ của người lao động."),
    SECURITY: SimpleNamespace(content="2. Yêu cầu người lao động phải thực hiện biện pháp bảo đảm bằng tiền hoặc tài sản khác "
                                     "cho việc thực hiện hợp đồng lao động."),
}
HOLD = "3.4. Bên A yêu cầu nhân viên nộp bản gốc hộ chiếu và giữ lại trong hồ sơ nhân sự."
DEPOSIT = "Trước khi nhận việc, người lao động phải nộp tiền đặt cọc cho doanh nghiệp."
CID = "cl_0007"


def validate(item, source, role="EMPLOYEE", law=LAW, ids=None):
    return validate_citations([item], {CID: list(law) if ids is None else ids}, law,
                              masked_clause_texts={CID: source}, role=role, local_scope=True)[0]


@pytest.mark.parametrize("text,key,basis,excerpt", [
    (HOLD, HELD, "LEGAL_VIOLATION", "nộp bản gốc hộ chiếu và giữ lại"),
    ("Công ty yêu cầu nộp bản chính thẻ căn cước để lưu giữ trong hồ sơ.", HELD, "LEGAL_VIOLATION",
     "nộp bản chính thẻ căn cước để lưu giữ"),
    (DEPOSIT, SECURITY, "AMBIGUOUS", "phải nộp tiền đặt cọc"),
    ("Nhân viên phải chuyển khoản tiền đặt cọc cho bên A khi nhận việc.", SECURITY, "AMBIGUOUS", "phải chuyển khoản tiền đặt cọc"),
])
def test_new_entry_obligations_require_evidence_at_every_boundary(text, key, basis, excerpt):
    duty = obligation(text, key, LAW[key].content)
    assert duty and duty.matches(text, {"quote": excerpt, "previous": ""})
    assert not duty.matches(text, {"quote": excerpt.split()[-1], "previous": ""})
    assert not duty.matches(text, {"quote": excerpt, "previous": "autre"})
    assert not obligation(text, key, "Không áp dụng.")
    item = RiskItemOut(CID, basis, ["DEPOSIT_DOCUMENT_HELD"], [key], "SUPPORTED", duty.reason, sanitized=True)
    results = []
    for role in ("EMPLOYEE", "EMPLOYER"):
        [row] = validate(item, text, role)
        assert row.citation_ids == [key] and not row.need_review
        assert ("Bạn" if role == "EMPLOYEE" else "Doanh nghiệp") in row.explanation
        risk = {"risk_labels": row.risk_labels, "risk_basis": [{"label": row.risk_labels[0], "basis_type": basis}],
                "severity": "MEDIUM" if basis == "AMBIGUOUS" else "HIGH", "citation_ids": row.citation_ids,
                "evidence_status": row.evidence_status}
        sources = {key: dict(content=LAW[key].content, article="17", clause=key[-1], document_name=DOC)}
        assert _draft(role, risk, text, sources)
        results.append(row.explanation)
    assert results[0] != results[1]
    for bad in (replace(item, explanation="Được giữ."), replace(item, sanitized=False),
                replace(item, basis_type="LEGAL_VIOLATION" if basis == "AMBIGUOUS" else "AMBIGUOUS")):
        assert validate(bad, text)[0].need_review
    assert validate(item, text, ids=[])[0].need_review
    assert validate(item, text, law={})[0].need_review


@pytest.mark.parametrize("text", [
    HOLD.replace("bản gốc", "bản sao"), HOLD.replace("giữ lại", "trả lại"), HOLD.replace("yêu cầu", "không yêu cầu"),
    HOLD.replace("nhân viên", "nhân viên tự"), HOLD + " Nếu người lao động đề nghị.",
    DEPOSIT.replace("phải", "không phải"), DEPOSIT.replace("phải ", ""), DEPOSIT.replace("cho doanh nghiệp", "thuê nhà"),
    DEPOSIT + " Tiền này dùng để thuê xe.", DEPOSIT.replace("nộp", "nhận lại"),
])
def test_entry_does_not_certify_negation_ambiguity_or_extra_purposes(text):
    for cid in LAW:
        assert not obligation(text, cid, LAW[cid].content)


def test_agreed_schedule_does_not_establish_coercion():
    claim = RiskItemOut(CID, "UNFAVORABLE", ["WORKING_HOURS_OVERTIME"], ["BLLD2019:art107:cl2:pta"], "SUPPORTED",
                        "Lịch làm thêm không yêu cầu sự đồng ý của người lao động.")
    law = {claim.citation_ids[0]: SimpleNamespace(content="a) Phải được sự đồng ý của người lao động;")}
    text = "3.2. Thời giờ làm việc và tăng ca được thống nhất theo lịch của tổ sản xuất."
    assert not validate(claim, text, law=law)
    assert validate(claim, text + " Phải làm thêm kể cả khi từ chối.", law=law)
    assert validate(claim, text.replace("được thống nhất", "bắt buộc"), law=law)
    assert validate(claim, text, law={})
