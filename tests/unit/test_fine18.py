import json
from pathlib import Path

import pytest
from app.risk.local_obligations import obligation, target_key

KEY = "BLLD2019:art127:cl2"
SOURCE = Path(__file__).resolve().parents[2] / "data/legal_corpus_v2_draft/provisions.jsonl"
FACT = "Khi nhân viên đi trễ, công ty phạt tiền nhân viên 250.000 đồng mỗi lần vi phạm để xử lý kỷ luật."


@pytest.mark.parametrize("prefix", ["", "Điều 15. ", "3.1. "])
def test_explicit_lateness_fine_needs_quoted_action_and_source(prefix):
    law = next(p["content"] for p in map(json.loads, SOURCE.read_bytes().splitlines()) if p["citation_id"] == KEY)
    text = prefix + FACT
    assert target_key(text) == KEY
    assert not obligation(text, KEY, "")
    rule = obligation(text, KEY, law)
    assert rule and rule.is_finding
    assert rule.explanation("EMPLOYER") != rule.explanation("EMPLOYEE")
    assert rule.matches(text, dict(quote="phạt tiền nhân viên 250.000 đồng", previous=""))
    assert not rule.matches(text, dict(quote="250.000 đồng", previous=""))


@pytest.mark.parametrize("text", [
    FACT.replace("phạt", "không phạt"), "Ví dụ. " + FACT, FACT + " Quy định này đã bị hủy.",
    FACT.replace("phạt tiền", "yêu cầu bồi thường"), FACT.replace("nhân viên đi trễ", "nhân viên không đi trễ"),
])
def test_no_fine_inference(text):
    assert target_key(text) != KEY


@pytest.mark.parametrize(("clause", "unsupported"), [
    ("Mức lương của công việc kế toán là 19.000.000 đồng/tháng.", False),
    ("5.2. Mức lương của công việc kiểm toán là 18.000.000 đồng/tháng (mười tám triệu đồng).", False),
    ("Mức lương của công việc thử việc là 18.000.000 đồng/tháng.", False),
    ("Mức lương của công việc kế toán là 19.000.000 đồng/tháng. Thử việc nhận 40%.", False),
])
def test_ordinary_salary_alone_cannot_suppress_a_finding(clause, unsupported):
    from types import SimpleNamespace

    from app.risk.local_contradictions import contradicted

    item = SimpleNamespace(
        need_review=False, related_clause_ids=[], labels_dropped=[], risk_labels=["PROBATION"],
        citation_ids=["BLLD2019:art26"], explanation="Lương thử việc thấp hơn 85% lương của công việc.",
        basis_type="LEGAL_VIOLATION", evidence_status="SUPPORTED",
    )
    assert contradicted(item, clause, {}) is unsupported
    item.related_clause_ids = ["cl_0003"]
    assert not contradicted(item, clause, {})
