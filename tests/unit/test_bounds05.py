from types import SimpleNamespace as NS

import pytest
from app.ai.local_review import false_comparison
from app.risk.closed_clause_controls import holds_diploma_until_exit
from app.risk.local_bounds import bound, refine, returned

WEEK = "BLLD2019:art105:cl1"
SHIFT = "BLLD2019:art110"
RATE = "BLLD2019:art98:cl1:ptb"
CAP = "Thời giờ làm việc bình thường không quá 8 giờ trong 1 ngày và không quá 48 giờ trong 01 tuần."
REST = "Người lao động làm việc theo ca được nghỉ ít nhất 12 giờ trước khi chuyển sang ca làm việc khác."
FLOOR = "b) Vào ngày nghỉ hằng tuần, ít nhất bằng 200%;"
PAY = "Giờ làm thêm ban ngày vào ngày nghỉ hàng tuần được trả 183% tiền lương giờ thực trả của công việc đang làm vào ngày thường."


@pytest.mark.parametrize(
    "key,text,law,quote,violates",
    [
        (WEEK, "Thời gian làm việc bình thường là 48 giờ/tuần.", CAP, "48 giờ", False),
        (WEEK, "Thời giờ làm việc bình thường 49 giờ một tuần.", CAP, "49 giờ", True),
        (SHIFT, "3.2. Người lao động được nghỉ 11 giờ trước khi chuyển sang ca khác.", REST, "11 giờ", True),
        (SHIFT, "Công nhân được nghỉ 12 giờ trước khi chuyển ca.", REST, "12 giờ", False),
        (RATE, PAY, FLOOR, "183%", True),
        (RATE, PAY, FLOOR.replace("200", "175"), "183%", False),
        (RATE, PAY.replace("183", "200"), FLOOR, "200%", False),
    ],
)
def test_compare(key, text, law, quote, violates):
    fact = bound(text, key, law)
    assert fact and fact.violation is violates
    assert fact.matches(text, {"quote": quote, "previous": ""})
    assert not fact.matches(text, {"quote": "3%", "previous": ""})
    assert not fact.matches(text, {"quote": quote, "previous": quote})
    assert not fact.matches(text, {"quote": quote + " sai", "previous": ""})
    assert not bound("Ví dụ " + text, key, law)
    assert not bound(text + " Trừ trường hợp khác.", key, law)
    assert not bound(text, key, "Theo quy định.")


@pytest.mark.parametrize(
    "text",
    [
        PAY.replace("ngày nghỉ hàng tuần", "ngày lễ"),
        PAY.replace("ban ngày", "ban đêm"),
        PAY.replace("trả 183", "trả thêm 183"),
        PAY.replace("183", "183,5"),
    ],
)
def test_mixed(text):
    assert not bound(text, RATE, FLOOR)


def test_specific_child_only_same_source():
    parent = NS(citation_id=RATE[:-4], document_id="A", version="v1", content="Người lao động làm thêm giờ được trả lương")
    child = NS(citation_id=RATE, document_id="A", version="v1", content=FLOOR)
    db = {RATE: child, parent.citation_id: parent}
    assert list(refine([parent], PAY, db)) == [child]
    assert list(refine([parent, child], PAY, db)) == [parent, child]
    assert list(refine([], PAY, db)) == []
    assert list(refine([parent], "không " + PAY, db)) == [parent]
    child.version = "v2"
    assert list(refine([parent], PAY, db)) == [parent]


def test_return_not_custody():
    text = "Bên A chỉ đối chiếu chứng chỉ nghề rồi trả lại bản chính ngay cho bên B."
    assert returned(text)
    assert not returned(text + " Bên B vẫn phải đặt cọc.")
    assert not holds_diploma_until_exit(text)
    assert holds_diploma_until_exit("Bên A giữ bản chính chứng chỉ nghề của bên B đến khi hợp đồng chấm dứt.")


def test_reject_inverted_rate_without_mixing_units():
    assert false_comparison("Mức 202% tiền lương, thấp hơn mức tối thiểu 200%")
    assert not false_comparison("Mức 102% tiền lương, thấp hơn mức tối thiểu 200%")
    assert not false_comparison("Mức 202% cho ban ngày. Lương đêm thấp hơn mức tối thiểu 300%")
    assert not false_comparison("Mức 200,5% cao hơn mức 200%")


def test_clear_return_verdict():
    from app.risk.local_contradictions import contradicted

    key = "BLLD2019:art17:cl1"
    law = {key: NS(content="Giữ bản chính giấy tờ tùy thân, văn bằng, chứng chỉ của người lao động.")}
    text = "Bên A chỉ đối chiếu chứng chỉ rồi trả lại bản chính ngay cho bên B."
    item = NS(
        need_review=False,
        related_clause_ids=[],
        labels_dropped=[],
        risk_labels=["DEPOSIT_DOCUMENT_HELD"],
        explanation="Công ty giữ bản chính",
        citation_ids=[key],
        basis_type="LEGAL_VIOLATION",
    )
    assert contradicted(item, text, law)
    assert not contradicted(item, text + " Bên A giữ bản chính khác.", law)
    assert not contradicted(item, text, {})


def test_duration_draft():
    from app.result.drafts import _draft

    key = "BLLD2019:art20:cl1:ptb"
    law = {
        key: dict(
            content="Hợp đồng lao động xác định thời hạn không quá 31 tháng kể từ thời điểm có hiệu lực của hợp đồng.",
            article="20",
            clause="1",
            document_name="Bộ luật Lao động 2019",
        )
    }
    risk = dict(
        risk_labels=["CONTRACT_TERM_TYPE"],
        citation_ids=[key],
        severity="MEDIUM",
        evidence_status="SUPPORTED",
        risk_basis=[dict(label="CONTRACT_TERM_TYPE", basis_type="LEGAL_VIOLATION")],
    )
    text = "Hợp đồng lao động xác định thời hạn 33 tháng kể từ ngày có hiệu lực."
    assert "31 tháng" in _draft("EMPLOYEE", risk, text, law)["suggested_text"]
    assert not _draft("EMPLOYER", risk, text.replace("33", "30"), law)
    assert not _draft("EMPLOYEE", risk, text + " Trừ trường hợp khác.", law)


def test_work_period_custody():
    clause = "Công ty giữ bản chính bằng tốt nghiệp của người lao động trong thời gian làm việc."
    assert holds_diploma_until_exit(clause)
    assert not holds_diploma_until_exit(clause + " Chỉ để xem rồi trả.")
    assert not holds_diploma_until_exit(clause.replace("giữ", "không giữ"))


def test_wrong_basis_cannot_bypass_numeric_scope():
    from app.risk.citation_validator import _local_scope

    clause = "Thời giờ làm việc bình thường là 53 giờ mỗi tuần."
    from app.ai.risk_adapter import RiskItemOut

    item = RiskItemOut(
        clause_id="t",
        risk_labels=["WORKING_HOURS_OVERTIME"],
        explanation="Phải có sự đồng ý.",
        basis_type="LEGAL_VIOLATION",
        citation_ids=["BLLD2019:art107:cl2:pta"],
        evidence_status="SUPPORTED",
        related_clause_ids=[],
        need_review=False,
    )
    assert _local_scope(item, clause, item.citation_ids, {WEEK: NS(content=CAP)}, "EMPLOYEE") is None
    from dataclasses import replace

    item = replace(item, citation_ids=[WEEK])
    assert _local_scope(item, clause, [WEEK], {WEEK: NS(content=CAP)}, "EMPLOYEE") is None
    item = replace(item, explanation=bound(clause, WEEK, CAP).reason)
    assert _local_scope(item, clause, [WEEK], {WEEK: NS(content=CAP)}, "EMPLOYEE") is not None


def test_review05_percent():
    from app.ai.local_review import Check, confirms_span

    check = Check("Trích tỷ lệ lương thử việc.", "PROBATION", "LEGAL_VIOLATION", ("BLLD2019:art26",), "")

    text = "Trong thời gian thử việc, người lao động nhận 84,5% mức lương của công việc."
    assert confirms_span(check, NS(masked_text=text), {"quote": "84,5%", "previous": ""})
    assert not confirms_span(check, NS(masked_text=text), {"quote": "5%", "previous": ""})


def test_review05_negation():
    assert not false_comparison("Mức 85% không thấp hơn mức tối thiểu 85%.")


def test_review05_canonical_weekly_query():
    from app.pipeline import _dev_retrieval_query

    cfg = NS(APP_ENV="dev", DEV_LLM_PROVIDER="local")
    q, _, weekday = _dev_retrieval_query(cfg, PAY, ["WORKING_TIME", "COMPENSATION_BENEFITS"])
    assert "ngày nghỉ hằng tuần" in q and not weekday
    mixed = PAY + " Trừ ngày lễ."
    assert _dev_retrieval_query(cfg, mixed, ["WORKING_TIME"])[0] == mixed
