from types import SimpleNamespace as Obj

import pytest
from app.ai.local_review import evidence_check, routine_question
from app.legal.workplace import _prior_hire

PAY = "BLLD2019:art26"


@pytest.mark.parametrize("percent", ["85.5", "90", "92"])
def test_worker_trial_reduction_keeps_negotiation(percent):
    text = f"Điều 2. Thử việc\n1. Lương thử việc bằng {percent}% mức lương của công việc."
    item = Obj(masked_text=text, candidate_ids=[PAY], related_clauses=[], clause_labels=["PROBATION"], qualified_parent=False)
    catalog = {PAY: Obj(content="Lương thử việc ít nhất phải bằng 85% mức lương của công việc đó.")}
    check = evidence_check(item, "EMPLOYEE", catalog)
    assert check and check.label == "PROBATION" and check.basis == "UNFAVORABLE"
    assert percent in check.reason and check.ids == (PAY,)
    assert evidence_check(item, "EMPLOYER", catalog) is None
    assert routine_question(item, catalog)


@pytest.mark.parametrize("text", [
    "Hồ sơ phải hoàn tất trước khi nhận việc.",
    "Người lao động cần đọc hướng dẫn nhận việc.",
    "Thủ tục tuyển dụng không thu phí.",
])
def test_onboarding_is_not_a_historic_hire(text):
    assert not _prior_hire(text)


@pytest.mark.parametrize("text", [
    "Người lao động được tuyển dụng từ năm 2025.",
    "Ngày nhận việc: 20/12/2025.",
    "Bên B đã vào làm trước năm 2026.",
    "Ngày nhận việc chưa xác định.",
    "Người lao động được tuyển dụng năm 2025.",
    "Ngày được tuyển dụng: 01/01/2025.",
    "Người lao động đã nhận việc ngày 20/12/2025.",
    "Người lao động được tuyển từ năm 2025.",
])
def test_prior_or_undetermined_hire_stays_review(text):
    assert _prior_hire(text)
