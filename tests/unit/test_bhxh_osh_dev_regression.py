from dataclasses import replace

from app.risk.citation_validator import validate_citations
from test_bo3_dev_risk_regression import Risk

ELIGIBLE = "BHXH2024:art2:cl1:pta"
REGISTER = "BHXH2024:art13:cl1"
PAY = "BHXH2024:art13:cl4"
FORM = "BLLD2019:art21:cl1:pti"
OSH = "ATVSLD2015:art23:cl3:ptb"

WORKER = ("Người lao động là công dân Việt Nam, làm việc toàn thời gian theo hợp đồng lao động 12 tháng tại "
          "Việt Nam và thuộc diện tham gia bảo hiểm xã hội bắt buộc. ")
BHXH_POS = WORKER + "Công ty không đăng ký và không đóng bảo hiểm xã hội bắt buộc cho người lao động."
BHXH_NEG = WORKER + ("Công ty đăng ký, đóng đúng phần bảo hiểm xã hội bắt buộc của người sử dụng lao động "
                     "và trích đúng phần của người lao động theo luật.")
OSH_NEG = ("Người lao động làm việc trong khu vực có bụi độc hại, cần sử dụng phương tiện bảo vệ cá nhân. "
           "Công ty trang cấp đầy đủ phương tiện bảo vệ cá nhân phù hợp và không thu tiền người lao động.")


def check(item, clause, *, candidates=None, effective=None, dev=True):
    ids = [ELIGIBLE, REGISTER, PAY, FORM, OSH]
    return validate_citations([item], {"cl_0001": ids if candidates is None else candidates},
                              dict.fromkeys(ids if effective is None else effective, True),
                              clause_texts={"cl_0001": clause} if dev else None)[0]


def test_positive_bhxh_uses_pay_obligation_only_when_retrieved_and_effective():
    item = Risk("cl_0001", ["SOCIAL_INSURANCE"], "LEGAL_VIOLATION", "SUPPORTED", [REGISTER, FORM],
                "Công ty không đăng ký và không đóng bảo hiểm xã hội theo Luật năm 2014.")
    result, = check(item, BHXH_POS)
    assert result.citation_ids == [PAY]
    assert "khoản 4 Điều 13" in result.explanation and "2014" not in result.explanation
    assert result.evidence_status == "SUPPORTED"
    assert check(item, BHXH_POS, dev=False) == [item]
    for result in (
        check(item, BHXH_POS, candidates=[ELIGIBLE, REGISTER, FORM])[0],
        check(item, BHXH_POS, effective=[ELIGIBLE, REGISTER, FORM])[0],
    ):
        assert result.citation_ids == []
        assert result.evidence_status == "INSUFFICIENT_EVIDENCE"


def test_controls_drop_only_closed_compliant_single_issue_without_related_clauses():
    bh = Risk("cl_0001", ["SOCIAL_INSURANCE"], "AMBIGUOUS", "SUPPORTED", [FORM],
              "Cảnh báo thiếu thời điểm đóng bảo hiểm.")
    osh = Risk("cl_0001", ["OSH_OBLIGATION"], "UNFAVORABLE", "SUPPORTED", [OSH],
               "Công ty không thu tiền trang bị bảo hộ.")
    for item, text in ((bh, BHXH_NEG), (osh, OSH_NEG)):
        assert check(item, text) == []
        assert check(item, text + " Quy định không áp dụng trong tháng đầu.")[0] == item
        assert check(item, text, dev=False) == [item]
        related = replace(item, related_clause_ids=("cl_0002",))
        assert check(related, text) == [related]
    assert check(bh, "Người lao động làm bán thời gian, chưa rõ tiền lương.")[0] == bh
