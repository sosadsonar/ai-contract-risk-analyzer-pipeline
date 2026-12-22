from pathlib import Path

import pytest
from app.ai.risk_adapter import RiskItemOut
from app.legal.corpus_loader import load_corpus
from app.risk.citation_validator import validate_citations


@pytest.fixture(scope="module")
def laws():
    folder = Path(__file__).resolve().parents[2] / "data/legal_corpus_n2_372_draft"
    return {p.citation_id: p for p in load_corpus(folder, allow_draft=True).provisions}


def check(laws, label, key, text, claim):
    row = RiskItemOut("c", "LEGAL_VIOLATION", [label], [key], "SUPPORTED", claim)
    return validate_citations(
        [row],
        {"c": [key]},
        laws,
        n2_claim_checks=True,
        local_scope=True,
        role="EMPLOYEE",
        masked_clause_texts={"c": text, "h": "Bên A là người sử dụng lao động."},
    )[0]


@pytest.mark.parametrize(
    "label,key,good,bad,claim",
    [
        ("CONTRACT_TERM_TYPE", "BLLD2019:art20:cl1:ptb", "Thời hạn hợp đồng là 2 năm.", "Thời hạn hợp đồng là 4 năm.", "Thời hạn vượt quá 36 tháng."),
        (
            "PAYMENT_TIMING_METHOD",
            "BLLD2019:art96:cl2",
            "Bên A trả toàn bộ phí ngân hàng khi mở tài khoản và chuyển lương.",
            "Bên B trả toàn bộ phí ngân hàng khi mở tài khoản và chuyển lương.",
            "Nghĩa vụ trả phí ngân hàng trái quy định.",
        ),
        (
            "TERMINATION_GROUNDS_NOTICE",
            "BLLD2019:art35:cl2:ptb",
            "Người lao động được nghỉ việc không báo trước khi công ty không trả đủ lương và không thuộc trường hợp ngoại lệ.",
            "Người lao động không được nghỉ việc không báo trước khi công ty không trả đủ lương và không thuộc trường hợp ngoại lệ.",
            "Nghỉ việc không báo trước khi không trả đủ lương trái quy định.",
        ),
    ],
)
def test_disproved_only(laws, label, key, good, bad, claim):
    assert not check(laws, label, key, good, claim)
    assert check(laws, label, key, bad, claim)
    assert check(laws, label, key, good + " Tuy nhiên người lao động phải bồi thường.", claim)


def test_unsupported_numeric_cap_needs_review(laws):
    rows = check(
        laws, "TRAINING_COMMITMENT", "TT10_2020:art3:cl10", "Thời gian đào tạo là 18 tháng.", "Thời gian đào tạo vượt quá mức tối đa 9 tháng."
    )
    assert len(rows) == 1 and rows[0].need_review and not rows[0].citation_ids
    assert rows[0].evidence_status == "INSUFFICIENT_EVIDENCE"


@pytest.mark.parametrize("header", ["", "Bên B là người sử dụng lao động.", "Bên B là người lao động nếu được chỉ định."])
def test_notice_requires_explicit_employee(laws, header):
    key = "BLLD2019:art35:cl2:ptb"
    row = RiskItemOut(
        "c", "LEGAL_VIOLATION", ["TERMINATION_GROUNDS_NOTICE"], [key], "SUPPORTED", "Nghỉ việc không báo trước khi không trả đủ lương là sai."
    )
    text = "Bên B được nghỉ việc không báo trước khi công ty không trả đủ lương và không thuộc trường hợp ngoại lệ."
    assert validate_citations(
        [row], {"c": [key]}, laws, n2_claim_checks=True, local_scope=True, role="EMPLOYEE", masked_clause_texts={"h": header, "c": text}
    )[0]


@pytest.mark.parametrize(
    "header",
    [
        "Nếu Bên A là người sử dụng lao động.",
        "Bên A là người sử dụng lao động. Bên A là người lao động.",
        "Bên A là người sử dụng lao động theo đề nghị.",
    ],
)
def test_no_conditional_or_conflicting_alias(laws, header):
    key = "BLLD2019:art96:cl2"
    row = RiskItemOut("c", "LEGAL_VIOLATION", ["PAYMENT_TIMING_METHOD"], [key], "SUPPORTED", "Trả phí ngân hàng sai quy định.")
    text = "Bên A trả toàn bộ phí ngân hàng khi mở tài khoản và chuyển lương."
    assert validate_citations(
        [row], {"c": [key]}, laws, n2_claim_checks=True, local_scope=True, role="EMPLOYER", masked_clause_texts={"h": header, "c": text}
    )[0]


@pytest.mark.parametrize("months", ["35 tháng", "36 tháng", "3 năm"])
def test_gate_and_negated_comparison(laws, months):
    key = "BLLD2019:art20:cl1:ptb"
    text = f"Thời hạn hợp đồng là {months}."
    row = RiskItemOut("c", "LEGAL_VIOLATION", ["CONTRACT_TERM_TYPE"], [key], "SUPPORTED", "Thời hạn vượt quá 36 tháng.")
    from unittest.mock import patch

    from app.risk.claim_checks import assess

    with patch("app.risk.claim_checks.assess", side_effect=AssertionError("disabled guard ran")):
        for flag, local in [(False, True), (True, False)]:
            validate_citations([row], {"c": [key]}, laws, n2_claim_checks=flag, local_scope=local, role="EMPLOYEE", masked_clause_texts={"c": text})
    assert assess(row, text, laws[key], {}) == "drop"
    assert assess(row, text + " Nhưng có thể gia hạn.", laws[key], {}) is None
    row = RiskItemOut("c", "LEGAL_VIOLATION", ["CONTRACT_TERM_TYPE"], [key], "SUPPORTED", "Không hề vượt quá 36 tháng, cần kiểm tra việc gia hạn.")
    assert assess(row, text, laws[key], {}) is None

@pytest.mark.parametrize("scope", ["mục đích khác chưa xác định", "thời hạn sẽ xác định sau"])
def test_unresolved_privacy_scope(laws, scope):
    keys = ["BVDLCN2025:art25:cl1", "BVDLCN2025:art25:cl2"]
    row = RiskItemOut("c", "LEGAL_VIOLATION", ["PERSONAL_DATA_PRIVACY"], keys, "SUPPORTED", "Vi phạm luật.")
    def validate(t):
        return validate_citations([row], {"c": keys}, laws, n2_claim_checks=True, local_scope=True,
                                  role="EMPLOYER", masked_clause_texts={"c": t})[0][0]
    result = validate(f"Hồ sơ cá nhân được lưu với {scope}.")
    assert result.need_review and result.basis_type == "AMBIGUOUS" and not result.citation_ids
    assert result.evidence_status == "INSUFFICIENT_EVIDENCE"
    assert validate("Công ty bán hồ sơ cá nhân không cần sự đồng ý.").basis_type == "LEGAL_VIOLATION"


def test_do_not_drop_same_party_payment(laws):
    assert check(laws, "PAYMENT_TIMING_METHOD", "BLLD2019:art96:cl2",
                 "Bên A trả toàn bộ phí ngân hàng khi mở tài khoản và chuyển lương cho Bên A.",
                 "Người lao động chịu phí.")


@pytest.mark.parametrize("basis", ["UNFAVORABLE", "AMBIGUOUS"])
def test_privacy_explanation_must_not_assert_violation(laws, basis):
    keys = ["BVDLCN2025:art25:cl2"]
    def validate(claim):
        row = RiskItemOut("c", basis, ["PERSONAL_DATA_PRIVACY"], keys, "SUPPORTED", claim)
        return validate_citations([row], {"c": keys}, laws, n2_claim_checks=True, local_scope=True,
                                  role="EMPLOYEE", masked_clause_texts={
                                      "c": "Hồ sơ cá nhân được giữ trong thời hạn sẽ xác định sau."})[0][0]
    assert validate("Việc lưu trữ trái với quy định pháp luật.").need_review
    assert not validate("Thời hạn lưu chưa rõ.").need_review
    assert not validate("Chưa thể kết luận là trái với quy định.").need_review


@pytest.mark.parametrize("role", ["EMPLOYER", "EMPLOYEE"])
def test_negated_discipline_with_multiple_sources(laws, role):
    keys = ["BLLD2019:art127:cl2", "BLLD2019:art124:cl1"]
    claim = "Hợp đồng cho phép áp dụng đồng thời hai hình thức xử lý kỷ luật."
    item = RiskItemOut("c", "LEGAL_VIOLATION", ["DISCIPLINE_OBLIGATION"], keys, "SUPPORTED", claim)

    def review(text, enabled=True):
        return validate_citations([item], {"c": keys}, laws, n2_claim_checks=enabled, local_scope=True,
                                  role=role, masked_clause_texts={"c": text})[0][0]

    text = "Đơn vị không được áp dụng đồng thời hai hình thức kỷ luật cho cùng một lỗi."
    out = review(text)
    assert out.need_review and out.evidence_status == "INSUFFICIENT_EVIDENCE" and not out.citation_ids
    assert "cho phép" not in out.explanation
    assert not review(text, False).need_review
    assert not review(text.replace("không được", "được")).need_review
    assert not review(text[:-1] + ", trừ khi tái phạm.").need_review
