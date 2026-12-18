import unicodedata

import pytest
from app.ai.risk_adapter import RiskItemOut
from app.risk.citation_validator import validate_citations

_JOB = "Người lao động làm công việc kiểm kê tại kho của công ty."
_TERM = "CONTRACT_TERM_TYPE"


def check(text, *, links=(), labels=(_TERM,), refs=(), local=True, review=False, basis="UNFAVORABLE"):
    item = RiskItemOut("job", basis, list(labels), list(refs),
                       "SUPPORTED" if refs else "INSUFFICIENT_EVIDENCE", "Phải rà soát", list(links), need_review=review)
    return validate_citations([item], {"job": refs}, dict.fromkeys(refs), masked_clause_texts={"job": text},
                              local_scope=local)


@pytest.mark.parametrize("refs", [(), ("BLLD2019:art16:cl1",), ("BLLD2019:art24:cl2",),
                                  ("TT10_2020:art3:cl3", "BLLD2019:art24:cl2")])
@pytest.mark.parametrize("text", [
    "Điều 1. Công việc\n" + _JOB,
    "NLĐ làm công việc đóng gói tại nhà máy.",
    unicodedata.normalize("NFD", "NGƯỜI LAO ĐỘNG LÀM CÔNG VIỆC KẾ TOÁN  TẠI VĂN PHÒNG."),
])
def test_isolated_duties_are_not_term_evidence(text, refs):
    rows, stats = check(text, refs=refs)
    assert not rows and stats.contradicted_by_clause == 1


@pytest.mark.parametrize("text", [
    _JOB + " Hợp đồng tự động gia hạn.",
    "Điều 1. Hợp đồng không xác định thời hạn\n" + _JOB,
    "NLĐ làm công việc thời vụ tại nhà máy.",
    "NLĐ làm công việc theo mùa tại kho.",
    "NLĐ làm công việc kiểm kê tại kho trong 48 tháng.",
    "NLĐ làm công việc kiểm kê tại kho đến khi hết dự án.",
    "NLĐ làm công việc kiểm kê tại kho hoặc bất kỳ nơi nào theo phân công.",
    "NLĐ làm công việc xử lý hóa chất tại nơi độc hại.",
])
def test_keep_nontrivial_terms(text):
    assert check(text)[0]


def test_scope():
    assert check(_JOB, links=("other",))[0]
    assert check(_JOB, labels=(_TERM, "UNILATERAL_CHANGE"))[0]
    assert check(_JOB, labels=("OSH_OBLIGATION",))[0]
    assert check(_JOB, basis="LEGAL_VIOLATION")[0]
    assert check(_JOB, local=False)[0]
    assert check(_JOB, review=True)[0]


@pytest.mark.parametrize("text", [
    "NLĐ làm công việc đóng gói tại nhà máy theo hợp đồng xác định thời hạn 48 tháng.",
    _JOB + " Công ty có quyền tự động gia hạn hợp đồng nhiều lần.",
])
def test_do_not_confuse_contract_duration_with_probation(text):
    for basis in ("LEGAL_VIOLATION", "UNFAVORABLE"):
        rows, stats = check(text, refs=("BLLD2019:art25:cl1",), basis=basis)
        assert len(rows) == 1 and rows[0].need_review and not rows[0].citation_ids
        assert rows[0].evidence_status == "INSUFFICIENT_EVIDENCE"
        assert stats.downgraded_to_insufficient == 1
        direct = ("BLLD2019:art20:cl1:ptb",)
        assert check(text, refs=direct, basis=basis)[0][0].citation_ids == list(direct)
