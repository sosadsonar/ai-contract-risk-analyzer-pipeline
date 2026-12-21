"""Regression on anonymous, unseen contract terms, never file IDs."""
from dataclasses import replace
from types import SimpleNamespace

import pytest
from app.ai.local_review import confirms_span, evidence_check, span_messages
from app.ai.risk_adapter import RelatedClause, RiskItemIn, RiskItemOut
from app.risk.citation_validator import validate_citations

TERM = "BLLD2019:art20:cl1:ptb"
SHORT = "BLLD2019:art24:cl3"
LIMIT = "BLLD2019:art25:cl2"
DELAY = "BLLD2019:art97:cl4"
LAW = {
    SHORT: SimpleNamespace(content="3. Không áp dụng thử việc đối với người lao động giao kết hợp đồng lao động có thời hạn dưới 01 tháng."),
    TERM: SimpleNamespace(content="b) Hợp đồng lao động xác định thời hạn là hợp đồng mà trong đó hai bên xác định thời hạn, "
                          "thời điểm chấm dứt hiệu lực của hợp đồng trong thời gian không quá 36 tháng kể từ thời điểm có hiệu lực của hợp đồng."),
    LIMIT: SimpleNamespace(content="2. Không quá 60 ngày đối với công việc có chức danh nghề nghiệp cần trình độ cao đẳng trở lên;"),
    "BLLD2019:art25:cl4": SimpleNamespace(content="4. Không quá 06 ngày làm việc đối với công việc khác."),
    DELAY: SimpleNamespace(content="4. Trường hợp vì lý do bất khả kháng không thể trả lương đúng hạn thì không được chậm quá 30 ngày."),
}
DAYS = "Điều 7. Thời hạn hợp đồng\n1. Hợp đồng lao động có thời hạn 19 ngày."
TRIAL = "Điều 8. Thử việc\n1. Bên B phải thử việc 05 ngày."
PAY = "Điều 9. Thanh toán\n1. Bên A trả lương vào ngày 09 hàng tháng qua số tài khoản <BANK>______ tại Ngân hàng <ORG>____."
A, B = "cl_0007", "cl_0008"


def pair(term=DAYS, target=TRIAL):
    source = RiskItemIn(A, term, ["CONTRACT_TERM"], [TERM])
    item = RiskItemIn(B, target, ["CONTRACT_TERM"], [SHORT, LIMIT], [RelatedClause(A, "PREVIOUS", term)])
    return source, item


def validated(issue, source, term=DAYS, law=LAW, role="EMPLOYEE", extra=None):
    texts = {A: term, B: source, **(extra or {})}
    return validate_citations([issue], {B: list(LAW)}, law, masked_clause_texts=texts, role=role, local_scope=True)[0]


@pytest.mark.parametrize("role", ["EMPLOYEE", "EMPLOYER"])
def test_short_contract_requires_two_real_spans_and_current_source(role):
    a, b = pair()
    check = evidence_check(b, role, LAW, contract=[a, b])
    assert check and check.ids == (SHORT,) and check.link == A
    assert "19 ngày" in str(span_messages(check, b))
    assert confirms_span(check, b, {"quote": "thử việc 05 ngày", "previous": "19 ngày"})
    for wrong in ("", "19", "9 ngày", "19 tháng", "20 ngày"):
        assert not confirms_span(check, b, {"quote": "05 ngày", "previous": wrong})
    assert not confirms_span(check, b, {"quote": "5 ngày", "previous": "19 ngày"})
    [issue] = check.resolve(True, b)
    [row] = validated(issue, TRIAL, role=role)
    assert row.evidence_status == "SUPPORTED" and row.citation_ids == [SHORT] and row.related_clause_ids == [A]
    assert "19 ngày" in row.explanation and "05 ngày" in row.explanation
    for bad in (replace(issue, explanation="Phạt 90 triệu."), replace(issue, sanitized=False), replace(issue, related_clause_ids=[B])):
        assert validated(bad, TRIAL, role=role)[0].need_review
    for options in (dict(term=DAYS.replace("ngày", "tháng")), dict(law={}), dict(extra={"cl_0009": "Hợp đồng có thời hạn 12 tháng."})):
        assert validated(issue, TRIAL, role=role, **options)[0].need_review


@pytest.mark.parametrize("term", ["28 ngày", "01 tháng", "21 tháng", "04 tuần", "00 ngày", "13 ngày nếu cần thiết"])
def test_uncertain_or_longer_duration_is_not_proof(term):
    a, b = pair(DAYS.replace("19 ngày", term))
    assert evidence_check(b, "EMPLOYEE", LAW, contract=[a, b]) is None


def test_exception_source_and_context_required():
    a, b = pair()
    for bad in (replace(b, candidate_ids=[]), replace(b, related_clauses=[]), replace(b, qualified_parent=True),
                replace(b, masked_text=TRIAL.replace("phải", "không phải")), replace(b, masked_text=TRIAL+" Có thể gia hạn.")):
        assert evidence_check(bad, "EMPLOYEE", LAW, contract=[a, bad]) is None
    for law in ({}, {SHORT: SimpleNamespace(content="Không có dữ kiện.")}):
        assert evidence_check(b, "EMPLOYEE", law, contract=[a, b]) is None


@pytest.mark.parametrize("source,label,key,claim", [
    (DAYS, "CONTRACT_TERM_TYPE", TERM, "19 ngày vi phạm quy định về giới hạn tối đa 36 tháng."),
    (DAYS.replace("ngày", "tháng"), "CONTRACT_TERM_TYPE", SHORT, "19 tháng vi phạm quy định về thử việc dưới 01 tháng."),
    (TRIAL, "PROBATION", LIMIT, "05 ngày vi phạm quy định không quá 60 ngày."),
    (PAY, "PAYMENT_TIMING_METHOD", DELAY, "Ngày 09 có thể gây bất lợi nếu ngân hàng chậm chuyển tiền."),
])
def test_no_spurious_maximum_or_speculative_pay_delay(source, label, key, claim):
    basis = "UNFAVORABLE" if key == DELAY else "LEGAL_VIOLATION"
    issue = RiskItemOut(B, basis, [label], [key], "SUPPORTED", claim)
    assert not validated(issue, source, term=DAYS.replace("ngày", "tháng"))
    assert validated(issue, source+" Bên B chịu phí và phải thử việc lần thứ hai.")


def test_do_not_suppress_long_term_or_ambiguous_trial():
    issue = RiskItemOut(B, "LEGAL_VIOLATION", ["CONTRACT_TERM_TYPE"], [TERM], "SUPPORTED", "40 tháng vượt giới hạn tối đa 36 tháng.")
    assert validated(issue, DAYS.replace("19 ngày", "40 tháng"))
    issue = replace(issue, risk_labels=["PROBATION"], citation_ids=[LIMIT], explanation="05 ngày vượt giới hạn 60 ngày.")
    assert validated(issue, TRIAL)[0].need_review


@pytest.mark.parametrize("term,trial", [("40 tháng", "05 ngày"), ("12 tháng", "20 ngày")])
def test_wrong_citation_must_not_hide_potential_violation(term, trial):
    if term.startswith("40"):
        row = RiskItemOut(B, "LEGAL_VIOLATION", ["CONTRACT_TERM_TYPE"], [SHORT], "SUPPORTED", "40 tháng vi phạm điều kiện thử việc.")
        source = DAYS.replace("19 ngày", term)
    else:
        row = RiskItemOut(B, "LEGAL_VIOLATION", ["PROBATION"], [LIMIT], "SUPPORTED", "20 ngày vượt mức tối đa 60 ngày.")
        source = TRIAL.replace("05 ngày", trial)
    assert validated(row, source, term=DAYS.replace("19 ngày", term))[0].need_review


def test_short_pair_refuses_context_override_and_stale_related_text():
    a, b = pair()
    assert not evidence_check(b, "EMPLOYEE", LAW, contract=[replace(a, masked_text="Đã thay thế."), b])
    assert not evidence_check(b, "EMPLOYEE", LAW, contract=[a, b, RiskItemIn("c", "Phụ lục điều chỉnh.", [])])
    c = evidence_check(b, "EMPLOYEE", LAW, contract=[a, b])
    [row] = c.resolve(True, b)
    [bad], _ = validate_citations([row], {B: []}, LAW, masked_clause_texts={A: DAYS, B: TRIAL}, role="EMPLOYEE", local_scope=True)
    assert bad.need_review and not bad.citation_ids


def test_mixed_term_and_trial_citations_are_not_an_independent_second_risk():
    issue = RiskItemOut(B, "LEGAL_VIOLATION", ["CONTRACT_TERM_TYPE"], [SHORT, TERM], "SUPPORTED",
                        "19 tháng vượt quá mức tối đa 36 tháng, nhưng không thuộc trường hợp miễn áp dụng thử việc.")
    assert not validated(issue, DAYS.replace("ngày", "tháng"))
    assert validated(replace(issue, citation_ids=[SHORT, TERM, LIMIT]), DAYS.replace("ngày", "tháng"))


@pytest.mark.parametrize("reverse", [False, True])
def test_only_confirmed_trial_consumes_duplicate_on_its_term(reverse):
    a, b = pair()
    [trial] = evidence_check(b, "EMPLOYEE", LAW, contract=[a, b]).resolve(True, b)
    duplicate = RiskItemOut(A, "LEGAL_VIOLATION", ["PROBATION"], [TERM], "SUPPORTED", "Thời hạn thử việc 05 ngày trái quy định.")

    def checked(items):
        return validate_citations(
            iter(items[::-1] if reverse else items), {A: [TERM], B: [SHORT]}, LAW,
            masked_clause_texts={A: DAYS, B: TRIAL}, role="EMPLOYEE", local_scope=True,
        )[0]

    assert checked([trial, duplicate]) == [trial]
    assert len(checked([duplicate])) == 1
    assert len(checked([replace(trial, sanitized=False), duplicate])) == 2
    assert len(checked([trial, replace(duplicate, risk_labels=["OTHER"])])) == 2


@pytest.mark.parametrize("other", ["Thời hạn HĐLĐ là 12 tháng.", "Thời hạn HĐLĐ: 15 tháng.", "HĐLĐ có thời hạn 17 ngày."])
def test_competing_abbreviated_term_blocks_a_definitive_judgment(other):
    a, b = pair()
    check = evidence_check(b, "EMPLOYEE", LAW, contract=[a, b])
    competing = RiskItemIn("c", other, ["CONTRACT_TERM"])
    assert evidence_check(b, "EMPLOYEE", LAW, contract=[a, b, competing]) is None
    [row] = check.resolve(True, b)
    assert validated(row, TRIAL, extra={"c": other})[0].need_review


@pytest.mark.parametrize("claim", [
    "16 tháng vượt giới hạn 36 tháng.",
    "1,6 tháng vượt giới hạn 36 tháng.",
    "6 tháng vượt giới hạn 136 tháng.",
    "Vượt giới hạn 36 tháng.",
])
def test_distinct_term_or_limit_must_not_be_consumed_as_a_numeric_suffix(claim):
    issue = RiskItemOut(B, "LEGAL_VIOLATION", ["CONTRACT_TERM_TYPE"], [TERM], "SUPPORTED", claim)
    assert validated(issue, DAYS.replace("19 ngày", "6 tháng"))


def test_trial_duration_is_not_a_suffix_of_a_longer_duration():
    issue = RiskItemOut(B, "LEGAL_VIOLATION", ["PROBATION"], [LIMIT], "SUPPORTED", "25 ngày vượt mức tối đa 60 ngày.")
    assert validated(issue, TRIAL.replace("05 ngày", "5 ngày"), term=DAYS.replace("ngày", "tháng"))


@pytest.mark.parametrize("claim", ["16 tháng vượt 36 tháng.", "6 tháng vượt 136 tháng.", "6 tháng vượt 36 tháng."])
def test_fixed_term_compares_both_complete_numbers(claim):
    from app.risk.local_contradictions import contradicted

    issue = RiskItemOut(B, "LEGAL_VIOLATION", ["CONTRACT_TERM_TYPE"], [TERM], "SUPPORTED", claim)
    assert contradicted(issue, "Hợp đồng xác định thời hạn 6 tháng.", LAW) == (claim == "6 tháng vượt 36 tháng.")


@pytest.mark.parametrize("basis", ["LEGAL_VIOLATION", "UNFAVORABLE"])
def test_normal_monthly_date_alone_never_establishes_late_payment(basis):
    issue = RiskItemOut(B, basis, ["PAYMENT_TIMING_METHOD"], [DELAY], "SUPPORTED",
                        "Ngày 09 vi phạm quy định về thời hạn trả lương chậm nhất là ngày 26.")
    assert bool(validated(issue, PAY)) == (basis == "UNFAVORABLE")
    assert validated(issue, PAY, extra={"c": "Công ty trả lương chậm 40 ngày."})
    assert validated(issue, PAY.replace("09", "31"))
    assert validated(issue, PAY.replace("hàng tháng", "của tháng sau"))
    assert validated(issue, PAY+" Người lao động chịu phí.")


def test_a_single_duration_does_not_establish_repeated_trials():
    issue = RiskItemOut(B, "LEGAL_VIOLATION", ["PROBATION"], [LIMIT], "SUPPORTED",
                        "Thử việc 05 ngày trái quy định chỉ cho phép thử việc một lần đối với mỗi công việc.")
    long_term = DAYS.replace("ngày", "tháng")
    assert not validated(issue, TRIAL, term=long_term)
    assert validated(issue, TRIAL, term=long_term, extra={"c": "Đây là lần thứ hai."})
    assert validated(issue, TRIAL, term=long_term, extra={"c": "Bên B đã thử việc 04 ngày."})
    assert validated(issue, TRIAL, term=DAYS)
    assert validated(issue, TRIAL+" Lần thứ hai.", term=long_term)


@pytest.mark.parametrize("pay", [
    "8.2. Trong thời gian thử việc, người lao động nhận 78% mức lương của công việc.",
    "Tiền lương thử việc bằng 93,5% mức lương của công việc.",
])
def test_separate_pay_fact_is_not_a_second_trial(pay):
    control = RiskItemOut(B, "LEGAL_VIOLATION", ["PROBATION"], [LIMIT], "SUPPORTED", "05 ngày vượt quá 60 ngày.")
    context = {"cl_0009": pay}
    assert not validated(control, TRIAL, term=DAYS.replace("ngày", "tháng"), extra=context)
    a, b = pair()
    pay_item = RiskItemIn("cl_0009", pay, [])
    check = evidence_check(b, "EMPLOYEE", LAW, contract=[a, b, pay_item])
    assert check is not None
    [item] = check.resolve(True, b)
    assert validated(item, TRIAL, extra=context)[0].citation_ids == [SHORT]
    for conflict in (" Thử việc thêm một lần.", " Thời hạn HĐLĐ là 15 tháng.", " Nếu được gia hạn."):
        extra = {"cl_0009": pay + conflict}
        assert validated(control, TRIAL, term=DAYS.replace("ngày", "tháng"), extra=extra)
        assert validated(item, TRIAL, extra=extra)[0].need_review


def test_standalone_neutral_article_headings_are_not_independent_facts():
    other = {"cl_0001": "Điều 2. Thời hạn hợp đồng", "cl_0003": "Điều 4. Thử việc",
             "cl_0010": "4.3. Trong thời gian thử việc, nhân viên nhận 80% mức lương của công việc."}
    issue = RiskItemOut(B, "LEGAL_VIOLATION", ["PROBATION"], [LIMIT], "SUPPORTED", "05 ngày vi phạm quy định không quá 60 ngày.")
    assert not validated(issue, TRIAL, term=DAYS.replace("ngày", "tháng"), extra=other)
    a, b = pair()
    [row] = evidence_check(b, "EMPLOYEE", LAW, contract=[a, b]).resolve(True, b)
    assert validated(row, TRIAL, extra=other)[0].citation_ids == [SHORT]
    for competing in ("Điều 4. Thử việc lần thứ hai", "Điều 5. Thử việc 20 ngày", "Điều 6. Gia hạn thử việc"):
        context = {**other, "cl_0003": competing}
        assert validated(issue, TRIAL, term=DAYS.replace("ngày", "tháng"), extra=context)
        assert validated(row, TRIAL, extra=context)[0].need_review
