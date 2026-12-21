import pytest
from app.ai.risk_adapter import RiskItemOut
from app.risk.citation_validator import validate_citations


def check(source, other, claim, refs, linked=True, label="PAYMENT_TIMING_METHOD", basis="AMBIGUOUS"):
    item = RiskItemOut("a", basis, [label], refs, "SUPPORTED", claim, related_clause_ids=["b"] if linked else [])
    return validate_citations([item], {"a": refs}, dict.fromkeys(refs),
                              masked_clause_texts={"a": source, "b": other})


DATE = "BLLD2019:art97:cl2"
FEE = "BLLD2019:art96:cl2"
A = "Bên A trả lương vào ngày 12 của tháng kế tiếp."
B = "Bên A chuyển lương hằng tháng vào ngày 07 của tháng kế tiếp. Bên B chịu phí chuyển tiền lương."
CLAIM = "Ngày trả lương mâu thuẫn giữa ngày 07 và ngày 12 của tháng kế tiếp."


def test_equal_paydays_remove_only_the_disproved_contradiction():
    out, stats = check(A.replace("12", "7"), B, CLAIM, [DATE])
    assert not out and stats.contradicted_by_clause == 1
    out, _ = check(B, A, "Người lao động phải chịu phí chuyển tiền lương.", [FEE], False,
                   basis="LEGAL_VIOLATION")
    assert out[0].citation_ids == [FEE]


@pytest.mark.parametrize("source,claim,refs,linked,ok", [
    (A, CLAIM, [DATE], True, True),
    (A, CLAIM, [FEE], True, False),
    (A, CLAIM, [DATE], False, False),
    (A, CLAIM.replace("12", "13"), [DATE], True, False),
    (A, CLAIM, [DATE, FEE], True, True),
    ("Không trả lương vào ngày 07 của tháng kế tiếp.", CLAIM, [DATE], True, False),
    ("Trả lương vào ngày 07 của tháng kế tiếp hoặc vào ngày 14.", CLAIM, [DATE], True, False),
])
def test_date_claim_has_two_linked_days_and_appropriate_support(source, claim, refs, linked, ok):
    out, _ = check(source, B, claim, refs, linked)
    assert len(out) == 1
    assert out[0].citation_ids == ([DATE] if ok else [])
    assert out[0].need_review == (not ok)
    if not ok:
        assert out[0].evidence_status == "INSUFFICIENT_EVIDENCE" and claim not in out[0].explanation


@pytest.mark.parametrize("clause,keep", [(1, False), (2, True)])
def test_cash_security_is_not_document_retention(clause, keep):
    source = "Người lao động phải đặt cọc 8 triệu đồng để bảo đảm thực hiện hợp đồng lao động."
    out, _ = check(source, "", "Yêu cầu đặt cọc bằng tiền.", [f"BLLD2019:art17:cl{clause}"],
                   False, "DEPOSIT_DOCUMENT_HELD", "LEGAL_VIOLATION")
    assert bool(out[0].citation_ids) == keep


@pytest.mark.parametrize("claim", [
    "Lương ghi ngày 07 ở khoản này nhưng ngày 12 ở khoản kia.",
    "Khoản 8.2 ghi ngày 07, còn khoản 9.1 ghi ngày 12. Hai mốc có thể khiến kế toán hiểu khác nhau.",
    "Một khoản hẹn ngày 07, nhưng khoản kia ghi ngày 12. Chưa rõ thời hạn thanh toán.",
])
def test_equal_days_with_indirect_wording(claim):
    assert check(A.replace("12", "7"), B, claim, [DATE])[0] == []


def test_unrelated_in_pool_document_is_not_payment_evidence():
    refs = ["BVDLCN2025:art19:cl1"]
    assert check(A, B, CLAIM, refs)[0][0].need_review
    source = "Bên B phải đặt cọc 6 triệu đồng để bảo đảm thực hiện hợp đồng lao động."
    assert check(source, "", "Đặt cọc tiền.", refs, False, "DEPOSIT_DOCUMENT_HELD",
                 "LEGAL_VIOLATION")[0][0].need_review
