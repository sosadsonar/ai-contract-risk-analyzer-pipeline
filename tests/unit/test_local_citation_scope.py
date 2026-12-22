import pytest
from app.ai.risk_adapter import RiskItemOut
from app.risk.citation_validator import validate_citations

JOB = "Người lao động làm chuyên viên vận hành theo phân công của công ty."
TRIAL = "Thời gian thử việc là 60 ngày với mức lương 85% lương chính."
HOLD = "Công ty giữ bản chính văn bằng tốt nghiệp của người lao động trong thời gian làm việc."
DOC = "art17:cl1"


def check(text, label, refs, claim, available=True):
    ids = ["BLLD2019:" + ref for ref in refs]
    item = RiskItemOut("c", "LEGAL_VIOLATION", [label], ids, "SUPPORTED", claim)
    rows, _ = validate_citations(
        [item], {"c": ids}, dict.fromkeys(ids) if available else {},
        masked_clause_texts={"c": text}, local_scope=True,
    )
    return rows[0]


@pytest.mark.parametrize("text,label,ref,claim", [
    (JOB, "PROBATION", "art13:cl1", "Thử việc quá 3 tháng"),
    (JOB, "UNILATERAL_CHANGE", "art17:cl3", "Vi phạm quy định trả nợ"),
    (TRIAL, "PROBATION", "art21:cl1:ptđ", "Tối đa 36 ngày"),
    (TRIAL, "PROBATION", "art25:cl2", "Tối đa 36 ngày"),
    (TRIAL, "PROBATION", "art25:cl2", "Thử việc 60 ngày trái luật"),
    ("Công ty không giữ bản chính văn bằng.", "DEPOSIT_DOCUMENT_HELD", DOC, "Giữ bản chính"),
])
def test_unjustified(text, label, ref, claim):
    result = check(text, label, [ref], claim)
    assert result.evidence_status == "INSUFFICIENT_EVIDENCE"
    assert result.need_review and not result.citation_ids and claim not in result.explanation


def test_diploma():
    result = check(HOLD, "DEPOSIT_DOCUMENT_HELD", [DOC, "art17:cl3"], "Ngoại lệ du học")
    assert result.citation_ids == ["BLLD2019:" + DOC]
    assert result.evidence_status == "SUPPORTED" and "du học" not in result.explanation


def test_expired():
    assert not check(HOLD, "DEPOSIT_DOCUMENT_HELD", [DOC], "Sai", False).citation_ids


def test_debt_control():
    result = check("Buộc làm việc để trả nợ.", "DEPOSIT_DOCUMENT_HELD", ["art17:cl3"], "Trả nợ")
    assert result.evidence_status == "SUPPORTED"


def test_valid_duration():
    result = check("Công việc yêu cầu cao đẳng. Thử việc 90 ngày.", "PROBATION",
                   ["art25:cl2"], "Thử việc vượt 60 ngày.")
    assert result.evidence_status == "SUPPORTED"


@pytest.mark.parametrize("limit", [6, 30, 36, 60, 90, 180])
def test_cited_college_limit(limit):
    row = check("Công việc yêu cầu cao đẳng. Thử việc 90 ngày.", "PROBATION",
                ["art25:cl2"], f"Thử việc vượt {limit} ngày.")
    assert (row.evidence_status == "SUPPORTED") == (limit == 60)
    if limit != 60:
        assert row.need_review and not row.citation_ids


@pytest.mark.parametrize("text,refs,claim,ok", [
    ("Yêu cầu trung cấp. Thử việc 42 ngày.", ["art25:cl3"], "42 ngày vượt mức tối đa 30 ngày.", True),
    ("Yêu cầu cao đẳng. Thử việc 90 ngày.", ["art25:cl3"], "Thử việc vượt 30 ngày.", False),
    ("Yêu cầu cao đẳng. Thử việc 90 ngày.", ["art25:cl2", "art25:cl3"], "Vượt 30 ngày.", False),
    ("Yêu cầu cao đẳng. Thử việc 60 ngày.", ["art25:cl2"], "Thử việc vượt 60 ngày.", False),
    ("Yêu cầu cao đẳng. Thử việc 90 ngày.", ["art25:cl2"], "90 ngày vượt 60 ngày.", True),
    ("Yêu cầu cao đẳng. Thử việc 90 ngày.", ["art25:cl2"], "90 ngày vượt 60 ngày làm việc.", False),
    ("Yêu cầu cao đẳng. Thử việc 90 ngày.", ["art25:cl2"], "Thử việc vượt 3 tháng.", False),
    ("Yêu cầu cao đẳng. Thử việc 90 ngày.", ["art25:cl2"], "Thử việc 60 ngày vượt ngưỡng 90 ngày.", False),
    ("Người quản lý doanh nghiệp thử việc 200 ngày.", ["art25:cl1"], "Vượt 180 ngày.", True),
])
def test_duration_claim_scope(text, refs, claim, ok):
    assert (check(text, "PROBATION", refs, claim).evidence_status == "SUPPORTED") == ok


@pytest.mark.parametrize("text", [
    "Công việc yêu cầu trình độ cao đẳng. Không áp dụng thử việc 90 ngày.",
    "Công việc không yêu cầu trình độ cao đẳng. Thử việc 90 ngày.",
    "Công việc yêu cầu cao đẳng. Không được thử việc 90 ngày.",
    "Công việc yêu cầu cao đẳng. Thử việc không quá 90 ngày.",
])
def test_negative_or_unconfirmed_trial_is_not_an_agreed_duration(text):
    row = check(text, "PROBATION", ["art25:cl2"], "Thời gian thử việc 90 ngày vượt giới hạn 60 ngày.")
    assert row.need_review and row.evidence_status == "INSUFFICIENT_EVIDENCE"
    assert not row.citation_ids


def test_repeating_limit_as_the_agreed_duration_does_not_prove_a_violation():
    row = check("Yêu cầu cao đẳng. Thử việc 90 ngày.", "PROBATION",
                ["art25:cl2"], "Thời gian thử việc 60 ngày vượt giới hạn 60 ngày.")
    assert row.need_review and not row.citation_ids


def test_duration_reads_current_provision():
    from types import SimpleNamespace

    ref = "BLLD2019:art25:cl2"
    item = RiskItemOut("c", "LEGAL_VIOLATION", ["PROBATION"], [ref], "SUPPORTED", "Vượt 60 ngày.")
    for provision, expected in [("2. Không quá 60 ngày đối với công việc...", True),
                                 ("2. Không quá 50 ngày đối với công việc...", False),
                                 ("Không có ngưỡng.", False)]:
        rows, _ = validate_citations(
            [item], {"c": [ref]}, {ref: SimpleNamespace(content=provision)},
            masked_clause_texts={"c": "Công việc yêu cầu cao đẳng. Thử việc 90 ngày."}, local_scope=True,
        )
        assert (rows[0].evidence_status == "SUPPORTED") == expected


@pytest.mark.parametrize("source,claim", [
    ("Thử việc theo thỏa thuận. Sau đó làm việc 90 ngày.", "Thử việc vượt 60 ngày."),
    ("Thử việc 90 ngày.", "Thử việc 60 ngày vượt 90 ngày."),
    ("Thử việc 90 ngày.", "Thử việc vượt ba mươi ngày."),
    ("Thử việc 90 ngày.", "Thời gian thử việc tối đa 90 ngày, cao hơn 60 ngày."),
    ("Thử việc 90 ngày.", "Thử việc 90 ngày, vượt giới hạn 30 ngày thay vì 60 ngày."),
    ("Thử việc 90 ngày.", "Thử việc vượt 60 ngày theo khoản 3 Điều 25."),
])
def test_duration_conflicts(source, claim):
    row = check("Yêu cầu cao đẳng. " + source, "PROBATION", ["art25:cl2"], claim)
    assert row.need_review and not row.citation_ids


@pytest.mark.parametrize("ref,claim,ok", [
    ("art20:cl2:ptb", "Thời hạn tối đa là 24 tháng.", False),
    ("art20:cl2", "Thời hạn không được quá 36 tháng.", False),
    ("art20:cl2:ptc", "Hợp đồng không được vượt quá 36 tháng.", False),
    ("art20:cl2:ptb", "Thời hạn tối đa của hợp đồng là 36 tháng.", False),
    ("art20:cl2:ptb", "Thời hạn sau gia hạn là 12 tháng.", True),
    ("art20:cl2:pta", "Thời hạn hợp đồng không quá 36 tháng.", False),
    ("art20:cl2:ptc", "Thời hạn bị giới hạn 18 tháng.", False),
    ("art20:cl1:ptb", "Thời hạn hợp đồng tối đa 36 tháng.", True),
    ("art20:cl2:ptb", "Sau 30 ngày không ký mới thì chuyển sang không xác định thời hạn.", True),
])
def test_renewal_does_not_establish_month_cap(ref, claim, ok):
    result = check("Hợp đồng xác định thời hạn 42 tháng, hết hạn vẫn tiếp tục làm việc.",
                   "CONTRACT_TERM_TYPE", [ref], claim)
    assert (result.evidence_status == "SUPPORTED") == ok
    if not ok:
        assert result.need_review and not result.citation_ids

def test_cap_with_duration_provision_retained():
    refs = ["art20:cl1:ptb", "art20:cl2:ptb"]
    result = check("Hợp đồng 42 tháng.", "CONTRACT_TERM_TYPE", refs, "Thời hạn tối đa là 36 tháng.")
    assert result.evidence_status == "SUPPORTED"


@pytest.mark.parametrize("refs,claim,ok", [
    (["art35:cl2:ptb", "art97:cl4"], "Quyền nghỉ việc khi nợ lương có ngoại lệ bất khả kháng.", True),
    (["art35:cl2:ptb"], "Điều 35 đặt trần chậm trả lương là 30 ngày.", False),
    (["art97:cl4"], "Khi bị nợ lương được nghỉ việc không báo trước.", False),
    (["art35:cl2:ptb", "art41:cl1", "art97:cl4"], "Điều 41 cho phép nợ lương khi bất khả kháng.", False),
    (["art35:cl2:ptb", "art97:cl4"], "Điều 35 cho phép chậm trả lương 30 ngày.", False),
    (["art35:cl2:ptb", "art97:cl4"], "Có thể chậm trả lương 50 ngày do bất khả kháng.", False),
    (["art35:cl2:ptb", "art97:cl4"], "Khi đủ điều kiện, Điều 97 giới hạn chậm trả lương 30 ngày.", True),
])
def test_pay_exit_false_support(refs, claim, ok):
    row = check("Người lao động không được nghỉ việc khi công ty nợ lương dù có bất khả kháng.",
                "TERMINATION_GROUNDS_NOTICE", refs, claim)
    assert (row.evidence_status == "SUPPORTED") == ok
    if not ok:
        assert row.need_review and not row.citation_ids


@pytest.mark.parametrize("claim,refs,ok", [
    ("Điều khoản số 2 của hợp đồng hạn chế quyền nghỉ việc khi chậm trả lương.", ["art35:cl2:ptb"], True),
    ("Điều khoản số 2 của hợp đồng hạn chế quyền nghỉ việc.", ["art97:cl4"], False),
    ("Có thể nghỉ ngay cả khi chậm trả lương do bất khả kháng.", ["art35:cl2:ptb", "art97:cl4"], False),
    ("Người lao động được nghỉ ngay, trừ trường hợp bất khả kháng.", ["art35:cl2:ptb", "art97:cl4"], False),
    ("Điều 41 cho phép nghỉ việc không báo trước.", ["art35:cl2:ptb"], False),
    ("Nghị định 145/2020/NĐ-CP cho phép nghỉ việc.", ["art35:cl2:ptb"], False),
    ("Điều 35 giới hạn chậm trả lương 30 ngày.", ["art35:cl2:ptb", "art97:cl4"], False),
])
def test_pay_exit_grounding(claim, refs, ok):
    row = check("Công ty cấm nhân viên nghỉ việc khi nợ lương dù không do bất khả kháng.",
                "TERMINATION_GROUNDS_NOTICE", refs, claim)
    assert (row.evidence_status == "SUPPORTED") == ok
    if ok:
        assert row.sanitized and row.explanation == "Điều khoản hạn chế quyền nghỉ việc khi chậm trả lương."
    else:
        assert row.need_review and not row.citation_ids


def test_invoked_exception_needs_source():
    row = check("Công ty viện dẫn bất khả kháng để nợ lương vô thời hạn và cấm nhân viên nghỉ việc.",
                "TERMINATION_GROUNDS_NOTICE", ["art35:cl2:ptb"], "Điều 35 cho phép nghỉ việc ngay.")
    assert row.need_review and not row.citation_ids


@pytest.mark.parametrize("ending,ok", [
    ("trừ trường hợp ngoại lệ theo pháp luật.", False),
    ("trừ trường hợp ngoại lệ và phải được công ty đồng ý.", True),
])
def test_no_inferred_restriction_from_exception(ending, ok):
    row = check("Nhân viên có quyền nghỉ việc không báo trước khi bị nợ lương, " + ending,
                "TERMINATION_GROUNDS_NOTICE", ["art35:cl2:ptb"],
                "Điều này làm hạn chế quyền đơn phương chấm dứt hợp đồng.")
    assert (row.evidence_status == "SUPPORTED") == ok


def test_delay_guidance_separates_notice_and_roles():
    from app.ai.risk_adapter import _delay_guidance

    text = "Công ty cho phép chậm trả lương 37 ngày do bất khả kháng và cấm nhân viên nghỉ việc."
    emp = _delay_guidance(text, "EMPLOYEE")
    org = _delay_guidance(text, "EMPLOYER")
    assert "37 ngày" in emp and "37 ngày" in org and "nhận lương" in emp and "nghĩa vụ" in org
    assert "45 ngày" not in _delay_guidance(text + " Báo trước 45 ngày.", "EMPLOYEE")
    assert not _delay_guidance("Nhân viên phải báo trước 45 ngày khi nghỉ việc vì nợ lương.", "EMPLOYEE")
    assert not _delay_guidance("Chậm trả 15 ngày trở lên thì phải đền bù.", "EMPLOYER")


PAY_REF = "BLLD2019:art97:cl4"
PAY_TEXT = "Do bất khả kháng, công ty có thể chậm trả lương 39 ngày và cấm nhân viên nghỉ việc ngay."
PAY_CLAIM = "Chậm trả lương 39 ngày vượt giới hạn tối đa 30 ngày."
LAW = ("Vì lý do bất khả kháng đã tìm mọi biện pháp khắc phục nhưng không thể trả lương đúng hạn "
       "thì không được chậm quá 30 ngày;")


def pay_item(role, text=PAY_TEXT, claim=PAY_CLAIM, content=LAW, refs=(PAY_REF,), scope=True):
    from types import SimpleNamespace

    row = RiskItemOut("c", "LEGAL_VIOLATION", ["PAYMENT_TIMING_METHOD"], list(refs), "SUPPORTED", claim)
    rows, _ = validate_citations(
        [row], {"c": [PAY_REF]}, {PAY_REF: SimpleNamespace(content=content)},
        masked_clause_texts={"c": text}, local_scope=scope, role=role,
    )
    return rows[0]


def test_verified_delay_keeps_same_law_and_explains_distinct_impacts():
    worker, firm = [pay_item(r) for r in ("EMPLOYEE", "EMPLOYER")]
    for row in (worker, firm):
        assert row.evidence_status == "SUPPORTED" and row.citation_ids == [PAY_REF]
        assert row.sanitized and "39 ngày" in row.explanation and "30 ngày" in row.explanation
        assert "báo trước" not in row.explanation
    assert "nhận lương" in worker.explanation and "nghĩa vụ" in firm.explanation
    assert pay_item("EMPLOYEE", scope=False).explanation == PAY_CLAIM


@pytest.mark.parametrize("kwargs", [
    {"text": PAY_TEXT.replace("có thể", "không được")},
    {"text": PAY_TEXT.replace("39", "30")},
    {"text": PAY_TEXT.replace("39", "15")},
    {"text": PAY_TEXT.replace("39 ngày", "và báo trước 39 ngày")},
    {"claim": "Thời hạn báo trước 39 ngày vượt tối đa 30 ngày."},
    {"claim": PAY_CLAIM.replace("39", "45")},
    {"claim": PAY_CLAIM.replace("30", "15")},
    {"refs": ("BLLD2019:art35:cl2:ptb",)},
    {"content": LAW.replace("30", "40")},
    {"content": ""},
])
def test_unverified_delay_not_supported(kwargs):
    row = pay_item("EMPLOYER", **kwargs)
    assert row.evidence_status != "SUPPORTED" and not row.citation_ids


@pytest.mark.parametrize("role", ["EMPLOYEE", "EMPLOYER"])
@pytest.mark.parametrize("ending", [" và cấm nghỉ ngang", " và cấm nghỉ việc ngay", ""])
def test_pay_cap_is_checked_without_expanding_the_query(role, ending):
    source = f"Do bất khả kháng, công ty có thể chậm trả lương 39 ngày{ending}."
    row = pay_item(role, text=source, claim=PAY_CLAIM.replace("30", "15"))
    assert row.evidence_status == "INSUFFICIENT_EVIDENCE" and row.need_review
    assert not row.citation_ids and "tối đa 15 ngày" not in row.explanation
    assert pay_item(role, text=source).evidence_status == "SUPPORTED"
    for wrong in ("Chậm 39 ngày vượt trần 15 ngày.", "Chậm trả lương 39 ngày vượt giới hạn 20 ngày."):
        assert pay_item(role, text=source, claim=wrong).evidence_status == "INSUFFICIENT_EVIDENCE"
    valid = "Chậm trả lương tối đa 39 ngày vượt giới hạn tối đa 30 ngày."
    assert pay_item(role, text=source, claim=valid).evidence_status == "SUPPORTED"


def test_compensation_threshold_is_not_a_second_delay_cap():
    text = "Do bất khả kháng, công ty được nợ lương vô thời hạn và nhân viên không được nghỉ việc ngay."
    claim = "Nợ lương vô thời hạn trái với mức tối đa 30 ngày và nghĩa vụ đền bù khi chậm trả từ 15 ngày trở lên."
    law = LAW + " nếu trả lương chậm từ 15 ngày trở lên thì người sử dụng lao động phải đền bù"
    result = pay_item("EMPLOYER", text=text, claim=claim, content=law)
    assert result.sanitized and result.evidence_status == "SUPPORTED" and "15 ngày" not in result.explanation
    assert pay_item("EMPLOYER", text=text, claim=claim, content=LAW).need_review
    assert pay_item("EMPLOYER", text=text, claim=claim.replace("từ", "quá"), content=law).need_review


@pytest.mark.parametrize("denial", ["không được", "không cho phép", "cấm"])
def test_delay_guidance_respects_prohibition(denial):
    from app.ai.risk_adapter import _delay_guidance

    text = f"Công ty {denial} chậm trả lương 42 ngày dù bất khả kháng. Nhân viên được nghỉ việc."
    note = _delay_guidance(text, "EMPLOYEE")
    assert "phủ định" in note and "Thời gian chậm lương trong hợp đồng là" not in note


@pytest.mark.parametrize("role", ["EMPLOYEE", "EMPLOYER"])
@pytest.mark.parametrize("denial", ["không bao giờ được", "không hề được", "chưa từng được", "không được phép"])
def test_negated_delay_is_not_permission(role, denial):
    from app.ai.risk_adapter import _delay_guidance

    text = PAY_TEXT.replace("có thể", denial)
    row = pay_item(role, text=text)
    assert row.evidence_status == "INSUFFICIENT_EVIDENCE" and row.need_review
    assert not row.citation_ids
    assert "phủ định" in _delay_guidance(text, role)
    assert pay_item(role, text=text, scope=False).explanation == PAY_CLAIM


@pytest.mark.parametrize("role", ["EMPLOYEE", "EMPLOYER"])
def test_prohibition_with_multiple_labels(role):
    from types import SimpleNamespace

    labels = ["WAGE_AMOUNT_COMPONENTS", "PAYMENT_TIMING_METHOD"]
    item = RiskItemOut("c", "LEGAL_VIOLATION", labels, [PAY_REF], "SUPPORTED",
                       "Cấm chậm trả lương 39 ngày vi phạm quy định tối đa 30 ngày của Điều 97.")
    rows, _ = validate_citations(
        [item], {"c": [PAY_REF]}, {PAY_REF: SimpleNamespace(content=LAW)},
        masked_clause_texts={"c": PAY_TEXT.replace("có thể", "không bao giờ được")},
        local_scope=True, role=role,
    )
    assert rows[0].need_review and not rows[0].citation_ids
    assert rows[0].evidence_status == "INSUFFICIENT_EVIDENCE"


@pytest.mark.parametrize("role", ["EMPLOYEE", "EMPLOYER"])
@pytest.mark.parametrize("claim", [PAY_CLAIM.replace("30", "15"), PAY_CLAIM.replace("39", "45"), PAY_CLAIM])
def test_delay_does_not_certify_second_label(role, claim):
    from types import SimpleNamespace

    labels = ["WAGE_AMOUNT_COMPONENTS", "PAYMENT_TIMING_METHOD"]
    item = RiskItemOut("c", "LEGAL_VIOLATION", labels, [PAY_REF], "SUPPORTED", claim)
    rows, _ = validate_citations(
        [item], {"c": [PAY_REF]}, {PAY_REF: SimpleNamespace(content=LAW)},
        masked_clause_texts={"c": PAY_TEXT}, local_scope=True, role=role,
    )
    assert rows[0].evidence_status == "INSUFFICIENT_EVIDENCE"
    assert rows[0].need_review and not rows[0].citation_ids
    assert pay_item(role).evidence_status == "SUPPORTED"


@pytest.mark.parametrize("duration", ["trong suốt thời hạn hợp đồng", "trong thời hạn hợp đồng lao động"])
def test_single_affirmative_retention_duration(duration):
    from types import SimpleNamespace

    from app.risk.local_obligations import obligation

    text = f"Công ty giữ bản chính bằng tốt nghiệp của người lao động {duration}."
    key = "BLLD2019:" + DOC
    law = "Giữ bản chính giấy tờ tùy thân, văn bằng, chứng chỉ của người lao động."
    duty = obligation(text, key, law)
    assert duty and duty.violation and duty.matches(text, {"quote": "giữ bản chính", "previous": ""})
    assert not duty.matches(text, {"quote": "bằng tốt nghiệp", "previous": ""})

    def validate(reason, verified, content=law):
        item = RiskItemOut("c", "LEGAL_VIOLATION", ["DEPOSIT_DOCUMENT_HELD"], [key], "SUPPORTED",
                           reason, sanitized=verified)
        [row], _ = validate_citations(
            [item], {"c": [key]}, {key: SimpleNamespace(content=content)},
            masked_clause_texts={"c": text}, local_scope=True,
        )
        return row

    row = validate(duty.reason, True)
    assert row.evidence_status == "SUPPORTED"
    assert row.citation_ids == [key] and "giữ bản chính" in row.explanation and "Ngoại lệ" not in row.explanation
    for rejected in (validate(duty.reason, False), validate(duty.reason, True, ""),
                     validate("Ngoại lệ không có căn cứ", True)):
        assert rejected.evidence_status == "INSUFFICIENT_EVIDENCE" and rejected.need_review
        assert not rejected.citation_ids and "Ngoại lệ" not in rejected.explanation
    for source in ["Không yêu cầu " + text, text + " Có thể trả ngay."]:
        assert check(source, "DEPOSIT_DOCUMENT_HELD", [DOC], "Giữ bằng").evidence_status == "INSUFFICIENT_EVIDENCE"


@pytest.mark.parametrize("heading,number,expected", [
    ("Điều 3. Làm thêm giờ", "4", "Điều khoản này"),
    ("Điều 3. Làm thêm giờ", "3", "Điều khoản số 3 của hợp đồng"),
    ("Điều 3a. Điều kiện", "4", "Điều khoản này"),
    ("Điều 3a. Điều kiện", "3", "Điều khoản này"),
])
def test_contract_ordinal_is_not_internal_segment_index(heading, number, expected):
    claim = f"Điều khoản số {number} của hợp đồng nêu Điều 107."
    row = check(heading, "WORKING_HOURS_OVERTIME", ["art107:cl2:pta"], claim)
    assert row.explanation == expected + " nêu Điều 107."


@pytest.mark.parametrize("role", ["EMPLOYEE", "EMPLOYER"])
@pytest.mark.parametrize("linked", [True, False])
@pytest.mark.parametrize("second_label,claim,valid_target", [
    (True, PAY_CLAIM.replace("39", "45"), False),
    (True, PAY_CLAIM, False),
    (False, PAY_CLAIM.replace("39", "45"), False),
    (False, PAY_CLAIM, True),
])
def test_related_job_clause_cannot_supply_pay_evidence(role, second_label, claim, valid_target, linked):
    from types import SimpleNamespace

    labels = ["PAYMENT_TIMING_METHOD"]
    if second_label:
        labels.insert(0, "WAGE_AMOUNT_COMPONENTS")
    item = RiskItemOut("cl_0002", "LEGAL_VIOLATION", labels, [PAY_REF], "SUPPORTED", claim,
                       related_clause_ids=["cl_0001"] if linked else [])
    rows, _ = validate_citations(
        [item], {"cl_0002": [PAY_REF]}, {PAY_REF: SimpleNamespace(content=LAW)},
        masked_clause_texts={"cl_0002": PAY_TEXT, "cl_0001": "Điều 1. Vị trí công việc."},
        local_scope=True, role=role,
    )
    row = rows[0]
    # FR-32 reserves cross-clause claims for AMBIGUOUS. Context alone is still allowed.
    assert not row.related_clause_ids
    if valid_target and not linked:
        assert row.evidence_status == "SUPPORTED" and row.citation_ids == [PAY_REF]
        assert row.explanation == pay_item(role).explanation
    else:
        assert row.evidence_status == "INSUFFICIENT_EVIDENCE" and row.need_review
        assert not row.citation_ids and "45 ngày" not in row.explanation
