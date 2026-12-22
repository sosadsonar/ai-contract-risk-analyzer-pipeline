"""C-21 (b): export DOCX qua ReportModel — đủ quote, mức độ / chưa đủ căn cứ / cần xem xét, liên quan, căn cứ
(nguyên văn Khoản), disclaimer + data notice; không rủi ro ⇒ câu cố định, không chữ "an toàn"."""

import copy
import io
import json
from pathlib import Path

import pytest
from app.result.export_docx import export_docx
from app.result.report_model import INSUFFICIENT_MESSAGE, NEEDS_REVIEW_MESSAGE, NO_RISK_MESSAGE, build_report_model
from docx import Document

FIXTURE = Path(__file__).resolve().parents[2] / "backend/app/session/fixtures/mock_final_result_v1.json"


def _text(data: bytes) -> str:
    return "\n".join(p.text for p in Document(io.BytesIO(data)).paragraphs)


def _fixture():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


@pytest.mark.parametrize(("cid", "article", "clause", "title", "prefix"), [
    ("BLLD2019:art107:cl2:pta", "107", "2", "Bộ luật Lao động số 45/2019/QH14", "Điểm a "),
    ("BLLD2019:art107:cl2:pta", "107", "2", "Bộ luật Lao động 2019", "Điểm a "),
    ("BLLD2019:art11:cl4:ptđ", "11", "4", "Bộ luật Lao động 2019", "Điểm đ "),
    ("BHXH2024:art31:cl1:ptđ", "31", "1", "Luật Bảo hiểm xã hội số 41/2024/QH15", "Điểm đ "),
    ("ATVSLD2015:art23:cl3:ptb", "23", "3", "Luật An toàn, vệ sinh lao động số 84/2015/QH13", "Điểm b "),
    ("BLDS2015:art117:cl1:ptc", "117", "1", "Bộ luật Dân sự số 91/2015/QH13", "Điểm c "),
    ("ND2832026:art23:cl5:pta", "23", "5", "Nghị định số 283/2026/NĐ-CP", "Điểm a "),
    ("ND2832026:art23:cl5:pta", "23", "5", "Bộ luật Lao động 2019", ""),
    ("BHXH2024:art31:cl1:ptđ", "31", "2", "Luật Bảo hiểm xã hội số 41/2024/QH15", ""),
    ("OTHER:art107:cl2:pta", "107", "2", "Bộ luật Lao động 2019", ""),
    ("BLLD2019:art107:cl2:pta", "107", "2", "Văn bản khác", ""),
    ("BLLD2019:art107:cl2:pta", "108", "2", "Bộ luật Lao động 2019", ""),
    ("BLLD2019:art107:cl2:pta", "107", "3", "Bộ luật Lao động 2019", ""),
    ("BLLD2019:art107:cl2:ptab", "107", "2", "Bộ luật Lao động 2019", ""),
])
def test_docx_point_requires_matching_source(cid, article, clause, title, prefix):
    result = _fixture()
    result["citations"][0].update(citation_id=cid, document_name=title, article=article, clause=clause, content="Trích đoạn giả lập.")
    result["risks"][0]["citation_ids"] = [cid]
    text = _text(export_docx(build_report_model(result)))
    assert f"Căn cứ: {prefix}Khoản {clause} Điều {article} {title}" in text


def test_export_contains_required_sections():
    result = _fixture()
    result["citations"][0]["clause"] = "1"
    text = _text(export_docx(build_report_model(result)))
    assert result["disclaimer"] in text and result["data_notice"] in text
    assert "Điều 1" in text and "Mức độ: Cao" in text
    assert result["clauses"][0]["original_text"].strip() in text
    assert "Căn cứ: Khoản 1 Điều 17" in text and result["citations"][0]["content"] in text
    assert "Tóm tắt" in text and "cl_0001" not in text
    assert "Hoàn tất phân tích:" not in text  # A standalone result has no completion timestamp.


@pytest.mark.parametrize(("quote", "expected"), [
    ("2.2: Nội dung", "Khoản 2.2"),
    ("100.1. Nội dung", "Khoản 100.1"),
    ("Khoản 4.123.1) Nội dung", "Khoản 4.123.1"),
    ("Khoa\u0309n 12.3:Nội dung", "Khoản 12.3"),
    ("7.4a Nội dung", "Điều khoản số 1"),
])
def test_numbered_docx_heading_matches_the_reader(quote, expected):
    result = _fixture()
    result["clauses"][0]["original_text"] = quote
    data = export_docx(build_report_model(result))
    headings = [p.text for p in Document(io.BytesIO(data)).paragraphs if p.style.name == "Heading 2"]
    assert headings == [expected]


def test_insufficient_docx_keeps_the_finding_without_asserting_a_violation():
    result = _fixture()
    supported = _text(export_docx(build_report_model(result)))
    assert "Đặt cọc, giữ giấy tờ (Vi phạm pháp luật)" in supported
    assert "Nhận định cần kiểm chứng" not in supported

    risk = result["risks"][0]
    risk.update(evidence_status="INSUFFICIENT_EVIDENCE", severity=None, citation_ids=[])
    result["citations"] = []
    text = _text(export_docx(build_report_model(result)))
    assert "Rủi ro: Đặt cọc, giữ giấy tờ" in text
    assert "(Vi phạm pháp luật)" not in text
    assert INSUFFICIENT_MESSAGE in text
    assert f"Nhận định cần kiểm chứng: {risk['explanation']}" in text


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


def test_export_preserves_printed_numbers_quotes_and_related_order():
    first = "  12.6. Thay đổi địa điểm làm việc. 📄\n"
    second = "12.7 Thời gian thông báo khi điều chuyển."
    result = _fixture()
    result["canonical_text"] = first + second
    result["clauses"][0].update(original_text=first, end_char=len(first))
    result["clauses"][1].update(original_text=second, start_char=len(first), end_char=len(first + second))
    risk = result["risks"][0]
    risk.update(related_clause_ids=["cl_0002"], explanation="Nội dung thử nghiệm thứ nhất.")
    result["risks"].insert(0, dict(risk, clause_id="cl_0002", related_clause_ids=[],
                                   evidence_status="INSUFFICIENT_EVIDENCE", severity=None, citation_ids=[],
                                   explanation="Nội dung thử nghiệm thứ hai."))
    result["citations"][0].update(document_name="Văn bản giả lập", article="23", clause="8", content="Trích đoạn giả lập.")
    data = export_docx(build_report_model(result))
    paragraphs = [p.text for p in Document(io.BytesIO(data)).paragraphs]
    assert "Khoản 12.6" in paragraphs and "Khoản 12.7" in paragraphs
    assert paragraphs.index(first) < paragraphs.index(second)
    assert "Liên quan: Khoản 12.7" in paragraphs
    assert "Căn cứ: Khoản 8 Điều 23 Văn bản giả lập" in paragraphs and "Trích đoạn giả lập." in paragraphs
    assert "Chưa đủ căn cứ: 1" in " ".join(paragraphs)


def test_export_refuses_duplicate_risk_for_the_same_clause():
    result = _fixture()
    risk = result["risks"][0]
    result["risks"].append(dict(risk, needs_review=True, evidence_status="INSUFFICIENT_EVIDENCE",
                                severity=None, citation_ids=[]))
    with pytest.raises(ValueError, match="duplicate"):
        build_report_model(result)


@pytest.mark.parametrize("second", ["2", "02", "２"])
def test_repeated_heading_selects_occurrence_not_system_index(second):
    result = _fixture()
    texts = ["Điều 1. A", "1. Mục thứ nhất", "2. Mục trước", f"{second}. Mục sau", "Điều 2. B", "1. Mục A", "2. Mục B"]
    result["clauses"] = [dict(clause_id=f"cl_{i:04d}", original_text=t, start_char=i * 60, end_char=i * 60 + len(t)) for i, t in enumerate(texts, 1)]
    result["risks"] = [dict(result["risks"][0], clause_id="cl_0004", related_clause_ids=["cl_0003", "cl_0007"])]
    model = build_report_model(result)
    text = _text(export_docx(model))
    assert f"Khoản {second} Điều 1 (lần 2)" in text
    assert "Liên quan: Khoản 2 Điều 1 (lần 1), Khoản 2 Điều 2" in text
    assert model.risks[0].clause_quote == texts[3]


def test_printed_scope_does_not_invent_a_parent():
    result = _fixture()
    result["clauses"][0]["original_text"] = "1. Tên công ty"
    assert build_report_model(result).risks[0].clause_display == "Điều khoản số 1"


def test_repeated_decimal_numbers():
    result = _fixture()
    result["clauses"][0]["original_text"] = "4.02. Trước"
    result["clauses"][1]["original_text"] = "4.2. Sau"
    risk = result["risks"][0]
    risk["related_clause_ids"] = ["cl_0002"]
    first = build_report_model(result).risks[0]
    assert first.clause_display == "Khoản 4.02 (lần 1)"
    assert first.related_displays == ["Khoản 4.2 (lần 2)"]


@pytest.mark.parametrize("article", ["Điều", "DIEU"])
def test_nested_printed_numbers(article):
    result = _fixture()
    texts = [article+" 1. Mục", "1. Một", "2. Hai", "a) Mục A", "b) Mục B", "2. Hai tiếp"]
    result["clauses"] = [
        dict(clause_id=f"cl_{i:04d}", original_text=t, start_char=i*60, end_char=i*60+len(t)) for i,t in enumerate(texts,1)
    ]
    result["risks"] = [dict(result["risks"][0],clause_id="cl_0006",related_clause_ids=["cl_0003"])]
    row=build_report_model(result).risks[0]
    assert row.clause_display=="Khoản 2 Điều 1 (lần 2)"
    assert row.related_displays==["Khoản 2 Điều 1 (lần 1)"]


def test_citation_and_suggestion_labels_stay_with_their_content():
    model = build_report_model(_fixture())
    risk = next(r for r in model.risks if r.citations)
    risk.recommendation = {"action": "Kiểm tra nội dung.", "suggested_text": "Câu sửa minh họa."}
    paragraphs = Document(io.BytesIO(export_docx(model))).paragraphs
    headings = [p for p in paragraphs if p.text.startswith("Căn cứ: ")]
    assert headings
    i = next(i for i, p in enumerate(paragraphs) if p.text == "Đề xuất sửa tham khảo")
    assert all(p.paragraph_format.keep_with_next for p in [*headings, paragraphs[i], paragraphs[i + 1]])
    assert paragraphs[i + 2].paragraph_format.keep_together
