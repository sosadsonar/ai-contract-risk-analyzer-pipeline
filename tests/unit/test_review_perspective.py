from types import SimpleNamespace as NS

import pytest
from app.ai.local_review import evidence_check
from app.ai.risk_adapter import RiskItemOut
from app.risk.citation_validator import _local_scope
from app.risk.lint import lint_explanation


@pytest.mark.parametrize("text,key,law", [
    ("Thưởng tùy vào kỳ vọng của doanh nghiệp.", "104:cl1", "Thưởng tùy mức độ hoàn thành công việc."),
    ("Lịch nghỉ được thông báo trước một thời gian hợp lý.", "113:cl4", "Thông báo trước lịch nghỉ."),
    ("Nhân viên bắt buộc tham gia làm thêm dù đã từ chối.", "107:cl2:pta", "Phải có sự đồng ý."),
    ("Mỗi giờ làm thêm trả bằng 120% tiền lương giờ thực trả vào ngày làm việc bình thường.", "98:cl1:pta",
     "Ngày thường, ít nhất bằng 150%."),
    ("Công ty trả lương vào ngày 08 của tháng kế tiếp.", "97:cl2", "Thời điểm trả lương có tính chu kỳ."),
])
def test_implications_change_only_the_reason(text, key, law):
    catalog = {"BLLD2019:art" + key: NS(content=law), "BLLD2019:art108": NS(content="Làm thêm")}
    prev = NS(masked_text="Công ty chuyển lương vào ngày 04 của tháng kế tiếp.", clause_id="c1", relation="PREVIOUS")
    item = NS(masked_text=text, candidate_ids=list(catalog), related_clauses=[prev], qualified_parent=False, clause_id="c2")
    a, b = (evidence_check(item, role, catalog) for role in ("EMPLOYEE", "EMPLOYER"))
    assert (a.ids, a.link, a.label, a.basis) == (b.ids, b.link, b.label, b.basis)
    assert "bạn" in a.reason.casefold() and "doanh nghiệp" in b.reason.casefold() and a.reason != b.reason
    for issue in [a, b]:
        assert not lint_explanation(issue.reason, issue.ids)
        if key.startswith("98"):
            assert "30.000 đồng" in issue.reason and "ví dụ" in issue.reason.casefold()


def test_sanction_has_no_additional_disciplinary_claim():
    key = "BLLD2019:art127:cl2"
    text = "Mỗi lần đi muộn quá 12 phút, công ty phạt tiền 145.000 đồng thay cho xử lý kỷ luật."
    it = RiskItemOut("cl_0004", "LEGAL_VIOLATION", ["PENALTY_DEDUCTION_DAMAGES"], [key], "SUPPORTED", "Hai hình thức kỷ luật.")
    law = {key: NS(content="2. Phạt tiền, cắt lương thay việc xử lý kỷ luật lao động.")}
    for role in ["EMPLOYEE", "EMPLOYER"]:
        out = _local_scope(it, text, [key], law, role)
        assert "hai hình thức" not in out.explanation.lower() and "145.000 đồng" in out.explanation and "12 phút" in out.explanation
        assert "145.000" not in _local_scope(it, text, [key], {}, role).explanation
