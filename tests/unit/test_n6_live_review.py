import pytest
from app.ai.risk_adapter import RiskItemOut
from app.result.drafts import _draft
from app.risk.citation_validator import _local_scope

HELD = "BLLD2019:art17:cl1"
FINE = "BLLD2019:art127:cl2"
PEN = "PENALTY_DEDUCTION_DAMAGES"
HR = "3.9. Phòng nhân sự lưu giữ bản chính bằng tốt nghiệp của người lao động trong suốt thời hạn hợp đồng."
LATE = (
    "9.8. Mỗi lần đi làm muộn quá 20 phút không có lý do chính đáng, "
    "công ty áp dụng hình thức phạt tiền 150.000 đồng thay cho việc xử lý kỷ luật lao động."
)


def item(key):
    labels = ["DEPOSIT_DOCUMENT_HELD"] if key == HELD else [PEN, "DISCIPLINE_OBLIGATION"]
    return RiskItemOut("cl_0002", "LEGAL_VIOLATION", labels, [key], "SUPPORTED", "Hình thức xử lý chưa phù hợp.")


@pytest.mark.parametrize(
    "key,text,article,clause,content",
    [
        (HELD, HR, "17", "1", "Giữ bản chính văn bằng."),
        (FINE, LATE, "127", "2", "Phạt tiền thay việc xử lý kỷ luật."),
    ],
)
def test_validated_issue_and_draft(key, text, article, clause, content):
    source = item(key)
    checked = _local_scope(source, text, [key], {}, "EMPLOYEE")
    assert checked and checked.citation_ids == [key] and checked.risk_labels == source.risk_labels[:1]
    law = dict(article=article, clause=clause, document_name="Bộ luật Lao động 2019", content=content)
    risk = dict(checked.to_dict(), severity="HIGH", risk_basis=[dict(label=checked.risk_labels[0], basis_type=checked.basis_type)])
    assert _draft("EMPLOYEE", risk, text, {key: law})
    assert not _draft("EMPLOYEE", risk, text.replace("phạt tiền", "không phạt tiền").replace("lưu giữ", "không giữ"), {key: law})


@pytest.mark.parametrize(
    "text",
    [
        HR.replace("lưu giữ", "không giữ"),
        HR.replace("Phòng nhân sự", "Người lao động"),
        HR + " Công ty trả lại ngay.",
        HR.replace("lưu giữ", "chỉ đối chiếu"),
    ],
)
def test_no_overclaim(text):
    assert _local_scope(item(HELD), text, [HELD], {}, "EMPLOYEE") is None


def test_no_synthetic_cites_or_mixed_drops():
    assert _local_scope(item(HELD), HR, [], {}, "EMPLOYEE") is None
    for text in [LATE + " Ngoài ra áp dụng khiển trách.", LATE.replace("phạt tiền", "không phạt tiền")]:
        assert len(_local_scope(item(FINE), text, [FINE], {}, "EMPLOYEE").risk_labels) == 2


def test_invalid_cross_reference_requires_review():
    from dataclasses import replace

    from app.risk.citation_validator import validate_citations

    issue = replace(item(FINE), related_clause_ids=["cl_0003"])
    [checked], _ = validate_citations([issue], {issue.clause_id: [FINE]}, {FINE: None}, local_scope=True)
    assert checked.need_review and not checked.related_clause_ids and not checked.citation_ids
    assert checked.evidence_status == "INSUFFICIENT_EVIDENCE"
    [ambiguous], _ = validate_citations([replace(issue, basis_type="AMBIGUOUS")], {issue.clause_id: [FINE]}, {FINE: None}, local_scope=True)
    assert ambiguous.related_clause_ids == ["cl_0003"]


def test_probation_rate_with_salary_reference():
    from dataclasses import replace
    from types import SimpleNamespace

    key = "BLLD2019:art26"
    text = "2.4. Trong thời gian thử việc, Bên B nhận 70% mức lương của công việc quy định tại khoản 5.2, tương ứng 7.000.000 đồng/tháng."
    law = dict(article="26", document_name="Bộ luật Lao động 2019", content="Tiền lương thử việc ít nhất phải bằng 85% mức lương của công việc đó.")
    source = replace(item(FINE), risk_labels=["PROBATION", "WAGE_AMOUNT_COMPONENTS"], citation_ids=[key])
    checked = _local_scope(source, text, [key], {key: SimpleNamespace(**law)}, "EMPLOYER")
    assert checked.risk_labels == ["PROBATION"]
    risk = dict(checked.to_dict(), severity="HIGH", risk_basis=[dict(label="PROBATION", basis_type="LEGAL_VIOLATION")])
    assert "85%" in _draft("EMPLOYER", risk, text, {key: law})["suggested_text"]
    for other in [text.replace("70%", "85%"), text + " Phụ cấp bị khấu trừ.", text.replace("của công việc", "cơ sở")]:
        assert not _draft("EMPLOYEE", risk, other, {key: law})
    assert not _draft("EMPLOYEE", risk, text, {key: dict(law, content="Không nêu tỷ lệ.")})


@pytest.mark.parametrize("size,end,review", [(599, "đ", True), (600, "<", True), (600, ".", False), (250, "a", False)])
def test_near_limit_partial_explanation(size, end, review):
    from dataclasses import replace

    from app.risk.citation_validator import validate_citations

    issue = replace(item(FINE), explanation="a" * (size - 1) + end)
    [checked], _ = validate_citations([issue], {issue.clause_id: [FINE]}, {FINE: None}, local_scope=True)
    assert checked.need_review is review
    if review:
        assert not checked.citation_ids and checked.explanation != issue.explanation


def test_fee_claim_cannot_turn_delay_into_a_calendar_deadline():
    from dataclasses import replace
    from types import SimpleNamespace

    fee, delay = "BLLD2019:art96:cl2", "BLLD2019:art97:cl4"
    text = (
        "1.7. Công ty chuyển lương hằng tháng vào tài khoản cá nhân của người lao động vào ngày 08 của tháng kế tiếp. "
        "Người lao động chịu toàn bộ phí mở tài khoản nhận lương và phí chuyển tiền lương hằng tháng."
    )
    law = "Người sử dụng lao động phải trả các loại phí liên quan đến việc mở tài khoản và chuyển tiền lương."
    effective = {fee: SimpleNamespace(content=law)}
    issue = replace(
        item(FINE),
        risk_labels=["PAYMENT_TIMING_METHOD", "WAGE_AMOUNT_COMPONENTS"],
        citation_ids=[delay, fee],
        explanation="Hạn trả lương là ngày 15 của tháng sau. Phí mở tài khoản do người lao động trả.",
    )
    result = _local_scope(issue, text, [delay, fee], effective, "EMPLOYEE")
    assert result.citation_ids == [fee] and result.risk_labels == ["PAYMENT_TIMING_METHOD"]
    assert "ngày 15" not in result.explanation and "phí" in result.explanation
    source = dict(article="96", clause="2", document_name="Bộ luật Lao động 2019", content=law)
    risk = dict(result.to_dict(), severity="HIGH", risk_basis=[dict(label=result.risk_labels[0], basis_type="LEGAL_VIOLATION")])
    assert _draft("EMPLOYER", risk, text, {fee: source})
    assert not _draft("EMPLOYEE", risk, text.replace("chịu toàn bộ", "được hoàn toàn bộ"), {fee: source})
    for ids, catalog in [([delay], effective), ([fee], {})]:
        assert _local_scope(issue, text, ids, catalog, "EMPLOYEE") is None
