from types import SimpleNamespace

import pytest
from app.ai.local_review import routine_question

OLD = "ND293_2025:art3:cl1"
NEW = "ND399_2026:art3:cl1"


def table(highest):
    rows = [f"Vùng {name} | {value} | 22.000" for name, value in
            zip(("I", "II", "III", "IV"), (highest, "5.000.000", "4.800.000", "4.200.000"))]
    header = "Vùng | Mức lương tối thiểu tháng (Đơn vị: đồng/tháng) | Mức lương tối thiểu giờ (Đơn vị: đồng/giờ)"
    return SimpleNamespace(content="\n".join([header, *rows]))


def check(keys, amount="6.050.000", extra="", rules=None):
    if rules is None:
        rules = {OLD: table("5.300.000"), NEW: table("6.000.000")}
    text = f"2) Mức lương của công việc là {amount} đồng/tháng trước khi trừ thuế và bảo hiểm." + extra
    return routine_question(SimpleNamespace(masked_text=text, candidate_ids=keys), rules)


def test_only_retrieved_table_controls_gross_salary_check():
    assert check([NEW])
    assert check([OLD], "5.400.000")
    assert not check([NEW], "5.400.000")
    assert not check([NEW], rules={NEW: table("6.100.000")})
    assert not check([OLD, NEW])
    assert not check([])


@pytest.mark.parametrize("extra", [" Sau đó hạ lương còn 900.000 đồng.", " Khấu trừ 4.000.000 đồng tiền đồng phục."])
def test_routine_question_never_clears_another_pay_obligation(extra):
    assert not check([OLD], extra=extra)


def test_do_not_treat_four_copies_of_one_zone_as_four_regions():
    bad = SimpleNamespace(content=table("6.000.000").content.splitlines()[0] + "\n" + "Vùng IV | 4.200.000 | 22.000\n" * 4)
    assert not check([OLD], rules={OLD: bad})


def test_independently_disprove_a_floor_claim_without_clearing_the_whole_clause():
    from app.ai.risk_adapter import RiskItemOut
    from app.risk.citation_validator import validate_citations

    text = ("1.3. Mức lương theo chức danh là 14.000.000 đồng/tháng (mười bốn triệu đồng), "
            "trước khi trừ các khoản bảo hiểm và thuế thu nhập cá nhân. Công ty hỗ trợ đi lại 250.000 đồng/tháng.")
    claim = "Lương 14.000.000 đồng/tháng thấp hơn mức tối thiểu vùng I là 6.000.000 đồng/giờ."
    rules = {NEW: table("6.000.000")}

    def verify(source, statement, catalog=rules):
        item = RiskItemOut("cl_0001", "UNFAVORABLE", ["WAGE_AMOUNT_COMPONENTS"], [NEW], "SUPPORTED", statement)
        return validate_citations([item], {"cl_0001": [NEW]}, catalog, masked_clause_texts={"cl_0001": source}, local_scope=True)[0]

    assert not verify(text, claim)
    assert not routine_question(SimpleNamespace(masked_text=text, candidate_ids=[NEW]), rules)
    assert verify(text, claim.replace("14.000.000", "1.400.000"))[0].need_review
    assert verify(text, claim + " Công ty còn khấu trừ lương.")[0].need_review
    assert verify(text.replace("14.000.000", "1.400.000"), claim.replace("14.000.000", "1.400.000"))[0].need_review
    valid = claim.replace("14.000.000", "1.400.000").replace("đồng/giờ", "đồng/tháng")
    assert verify("Lương tháng vùng I là 1.400.000 đồng/tháng.", valid)[0].evidence_status == "SUPPORTED"
    assert verify(text, claim, {})[0].evidence_status != "SUPPORTED"


def test_isolate_an_affirmative_fine_after_a_gross_salary_sentence():
    from app.result.drafts import project

    key = "BLLD2019:art127:cl2"
    law = dict(citation_id=key, document_name="Bộ luật Lao động số 45/2019/QH14", article="127", clause="2",
               content="2. Phạt tiền, cắt lương thay việc xử lý kỷ luật lao động.")
    label = "PENALTY_DEDUCTION_DAMAGES"
    risk = dict(clause_id="c", citation_ids=[key], risk_labels=[label], evidence_status="SUPPORTED", severity="HIGH",
                risk_basis=[dict(label=label, basis_type="LEGAL_VIOLATION")])
    salary = "2. Mức lương theo công việc là 12.000.000 đồng/tháng trước khi trừ bảo hiểm. "
    duty = "Bên A áp dụng phạt tiền thay vì xử lý kỷ luật lao động."

    def suggestion(text, citation=law):
        data = dict(role="EMPLOYER", clauses=[dict(clause_id="c", original_text=text)], risks=[risk], citations=[citation])
        return project(data)["risks"][0].get("recommendation")

    proposed = suggestion(salary + duty)
    assert "không phạt tiền" in proposed["suggested_text"].lower()
    assert "12.000.000" not in str(proposed) and "chỉ" in proposed["action"].lower()
    assert not suggestion(salary + duty.replace("áp dụng", "không được áp dụng"))
    assert not suggestion(salary + duty + " Quy định này đã bị bãi bỏ.")
    assert not suggestion("Ví dụ: " + salary + duty)
    assert not suggestion(salary + duty, dict(law, content="Quy định khác."))


def test_uncertain_work_site_cannot_make_a_provably_false_comparison_possible():
    from app.ai.risk_adapter import RiskItemOut
    from app.risk.citation_validator import validate_citations

    def verify(amount, tail="", keys=(NEW,)):
        text = f"Mức lương theo chức danh là {amount} đồng/tháng trước khi trừ thuế và bảo hiểm." + tail
        claim = f"Lương {amount} đồng/tháng thấp hơn mức tối thiểu vùng I là 6.000.000 đồng/giờ."
        item = RiskItemOut("a", "LEGAL_VIOLATION", ["WAGE_AMOUNT_COMPONENTS"], [NEW], "SUPPORTED", claim)
        return validate_citations([item], {"a": keys}, {NEW: table("6.000.000")}, masked_clause_texts={"a": text},
                                  local_scope=True, wage_area={"status": "manual_review"})[0]

    assert not verify("15.200.000")
    assert verify("5.500.000")[0].need_review
    assert verify("15.200.000", " Công ty hạ lương sau 2 tháng.")[0].need_review
    assert verify("15.200.000", keys=())[0].need_review
