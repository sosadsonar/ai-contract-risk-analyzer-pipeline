"""C-21 (b): export DOCX qua ReportModel — đủ quote, mức độ / chưa đủ căn cứ / cần xem xét, liên quan, căn cứ
(nguyên văn Khoản), disclaimer + data notice; không rủi ro ⇒ câu cố định, không chữ "an toàn"."""

import copy
import io
import json
from pathlib import Path

from app.result.export_docx import export_docx
from app.result.report_model import INSUFFICIENT_MESSAGE, NEEDS_REVIEW_MESSAGE, NO_RISK_MESSAGE, build_report_model
from docx import Document

FIXTURE = Path(__file__).resolve().parents[2] / "backend/app/session/fixtures/mock_final_result_v1.json"


def _text(data: bytes) -> str:
    return "\n".join(p.text for p in Document(io.BytesIO(data)).paragraphs)


def _fixture():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_export_contains_required_sections():
    result = _fixture()
    result["citations"][0]["clause"] = "1"
    text = _text(export_docx(build_report_model(result)))
    assert result["disclaimer"] in text and result["data_notice"] in text
    assert "Điều 1" in text and "Mức độ: Cao" in text
    assert result["clauses"][0]["original_text"].strip() in text
    assert "Căn cứ: Khoản 1 Điều 17" in text and result["citations"][0]["content"] in text
    assert "Tóm tắt" in text and "cl_0001" not in text


def test_insufficient_needs_review_and_related():
    result = _fixture()
    risk = result["risks"][0]
    insufficient = dict(risk, evidence_status="INSUFFICIENT_EVIDENCE", severity=None, citation_ids=[])
    review = dict(copy.deepcopy(risk), clause_id="cl_0002", evidence_status="INSUFFICIENT_EVIDENCE", severity=None,
                  citation_ids=[], needs_review=True, related_clause_ids=["cl_0001"])
    result["risks"] = [insufficient, review]
    model = build_report_model(result)
    assert model.summary.insufficient == 1 and model.summary.needs_review == 1
    text = _text(export_docx(model))
    assert INSUFFICIENT_MESSAGE in text and NEEDS_REVIEW_MESSAGE in text
    assert "Liên quan: Điều 1" in text
    assert text.count("Mức độ:") == 1  # bản ghi cần xem xét không có mức độ


def test_no_risk_message_without_safe_wording():
    result = _fixture()
    result["risks"], result["citations"] = [], []
    text = _text(export_docx(build_report_model(result)))
    assert NO_RISK_MESSAGE in text and "an toàn" not in text


def test_export_displays_vietnamese_once_and_hides_unresolved_ids():
    result = _fixture()
    result["risks"][0]["related_clause_ids"] = ["cl_unknown", "cl_0002"]
    text = _text(export_docx(build_report_model(result)))
    assert "Đặt cọc, giữ giấy tờ" in text and "DEPOSIT_DOCUMENT_HELD" not in text
    assert "cl_unknown" not in text and "Điều 2" in text
    assert text.count("Lưu ý") == text.count(result["disclaimer"]) == 1
    assert text.count(result["data_notice"]) == 1


def test_export_labels_match_taxonomy_and_work_without_basis():
    from app.result.export_docx import RISK_NAMES
    from app.risk.taxonomy import RISK_LABEL_SET

    assert set(RISK_NAMES) == RISK_LABEL_SET
    model = build_report_model(_fixture())
    model.risks[0].risk_basis.clear()
    text = _text(export_docx(model))
    assert "Đặt cọc, giữ giấy tờ" in text and "DEPOSIT_DOCUMENT_HELD" not in text


def test_review_does_not_infer_a_cause_from_retained_labels():
    result = _fixture()
    risk = result["risks"][0]
    assert risk["risk_labels"]
    for explanation in ("Cần kiểm tra phân loại.", "Chưa đủ căn cứ phù hợp để kết luận về điều khoản này."):
        result["risks"] = [dict(risk, evidence_status="INSUFFICIENT_EVIDENCE", severity=None,
                                citation_ids=[], needs_review=True, explanation=explanation)]
        text = _text(export_docx(build_report_model(result)))
        assert "Nghi ngờ, cần xem xét: hệ thống chưa thể xác nhận cảnh báo này." in text
        assert explanation in text
        assert "Mức độ:" not in text
