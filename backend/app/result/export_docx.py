"""Export DOCX từ ReportModel (C-21 b, TDD §16, FR-19/FR-25, BR-02). PDF là cut item 4 (cần chủ BRD duyệt).

Nội dung: tiêu đề, thông tin chung (vai trò, ngày phân tích, version tóm tắt), disclaimer + data notice (bắt
buộc), tóm tắt số liệu, từng rủi ro theo thứ tự xuất hiện: số Điều, trích nguyên văn (original_text), mức độ
hoặc "chưa đủ căn cứ" / "cần xem xét", loại căn cứ, giải thích, "Liên quan: Điều X", căn cứ pháp lý kèm
nguyên văn Khoản. Không có rủi ro ⇒ câu cố định, không dùng chữ "an toàn".
File chỉ tạo trong RAM (bytes), không ghi đĩa.
"""

from __future__ import annotations

import io
import json
from datetime import datetime, timezone
from pathlib import Path

from docx import Document
from docx.shared import Pt

from app.result.report_model import ReportModel

RISK_NAMES = json.loads(Path(__file__).with_name("risk_names.json").read_bytes())

EXPORT_VERSION = "export_docx_v1"
DOCX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
_VERSION_KEYS = ("extraction_version", "clause_taxonomy_version", "risk_taxonomy_version", "corpus_version",
                 "risk_prompt_version", "model_id", "app_commit")


def export_docx(model: ReportModel, *, processing_notice: str | None = None, completed_at: datetime | None = None) -> bytes:
    doc = Document()
    doc.styles["Normal"].font.size = Pt(11)
    doc.add_heading(model.title, 0)

    info = model.general_info
    doc.add_paragraph(f"Vai trò phân tích: {info.role_label}")
    doc.add_paragraph(f"Ngày phân tích: {info.analysis_date}")
    if completed_at is not None:
        doc.add_paragraph(f"Hoàn tất phân tích: {completed_at.astimezone(timezone.utc):%H:%M:%S %d/%m/%Y} UTC")
    pins = ", ".join(f"{k}={info.version_pins[k]}" for k in _VERSION_KEYS if k in info.version_pins)
    if pins:
        doc.add_paragraph(f"Phiên bản: {pins}").runs[0].font.size = Pt(8)

    doc.add_heading("Lưu ý", level=1)
    doc.add_paragraph(model.disclaimer)
    doc.add_paragraph(model.data_notice)
    if processing_notice:
        doc.add_paragraph(processing_notice)

    if model.legal_context:
        lc = model.legal_context

        def _fmt_vn(iso_s: str | None) -> str:
            if not iso_s or len(iso_s) != 10 or iso_s.count("-") != 2:
                return iso_s or ""
            y, m, d = iso_s.split("-")
            return f"{d}/{m}/{y}"

        doc.add_heading("Khung pháp lý áp dụng & Đối chiếu hiện tại", level=1)
        source_map = {
            "contract_signed_date": "tự động nhận diện từ ngày ký hợp đồng",
            "contract_effective_from": "tự động nhận diện từ ngày bắt đầu hiệu lực hợp đồng",
            "manual_override": "mốc ngày do người dùng chọn",
            "fallback_analysis_date": "ngày phân tích mặc định",
        }
        src_label = source_map.get(str(lc.get("date_source", "")), str(lc.get("date_source", "")))
        doc.add_paragraph(
            f"Mốc thời điểm pháp lý áp dụng: {_fmt_vn(str(lc.get('analysis_date', info.analysis_date)))} ({src_label})."
        )
        applied_docs = lc.get("applied_documents") or []
        expired_docs = [d for d in applied_docs if d.get("status") == "EXPIRED_SINCE"]
        active_docs = [d for d in applied_docs if d.get("status") != "EXPIRED_SINCE"]
        if expired_docs:
            doc.add_paragraph("Văn bản có hiệu lực tại mốc hợp đồng nhưng đã hết hiệu lực / được thay thế ở hiện tại:")
            for d in expired_docs:
                repl = d.get("replaced_by")
                line = f"• {d.get('document_name', '')} (hiệu lực đến {_fmt_vn(d.get('effective_to'))})"
                if repl:
                    line += f" → Hiện nay áp dụng: {repl.get('document_name', '')} (từ {_fmt_vn(repl.get('effective_from'))})"
                doc.add_paragraph(line)
        if active_docs:
            doc.add_paragraph(
                "Văn bản áp dụng vẫn còn hiệu lực đến hiện tại: "
                + "; ".join(str(d.get("document_name", "")) for d in active_docs) + "."
            )
        milestones = lc.get("crossed_milestones") or []
        if milestones:
            doc.add_paragraph("Thay đổi pháp luật trong thời gian thực hiện hợp đồng:")
            for m in milestones:
                title = m.get("title") or m.get("summary") or ""
                detail = m.get("summary") or ""
                dt = _fmt_vn(m.get("date"))
                prefix = f"Từ {dt} — " if dt else ""
                body = f"{prefix}{title}: {detail}" if detail and detail != title else f"{prefix}{title}"
                doc.add_paragraph(f"• {body}")
        newer = lc.get("newer_laws_now") or []
        if newer:
            doc.add_paragraph("Quy định mới có hiệu lực ở hiện tại (chưa áp dụng tại mốc ngày của hợp đồng):")
            for item in newer:
                doc.add_paragraph(
                    f"• Từ {_fmt_vn(item.get('effective_from'))} — {item.get('title', '')}: {item.get('summary', '')}"
                )

    if model.summary is not None:
        s = model.summary
        doc.add_heading("Tóm tắt", level=1)
        doc.add_paragraph(
            f"Số điều khoản: {s.clause_count}. Điều khoản có rủi ro: {s.risky_clause_count}. "
            f"Mức Cao: {s.high}, Trung bình: {s.medium}, Thấp: {s.low}. "
            f"Chưa đủ căn cứ: {s.insufficient}. Cần xem xét: {s.needs_review}.")

    doc.add_heading("Kết quả theo điều khoản", level=1)
    if model.no_risk_message:
        doc.add_paragraph(model.no_risk_message)
    for risk in model.risks:
        doc.add_heading(risk.clause_display, level=2)
        doc.add_paragraph(risk.clause_quote, style="Quote")
        if risk.needs_review:
            doc.add_paragraph(risk.status_message or "")
        else:
            labels = ", ".join(
                f"{RISK_NAMES.get(b.label, b.label)} ({b.basis_type_label})"
                for b in risk.risk_basis if risk.show_severity_badge
            ) or ", ".join(RISK_NAMES.get(label, label) for label in risk.risk_labels)
            doc.add_paragraph(f"Rủi ro: {labels}")
            if risk.show_severity_badge:
                doc.add_paragraph(f"Mức độ: {risk.severity_label}")
            else:
                doc.add_paragraph(f"Mức độ: {risk.severity_label}. {risk.status_message or ''}".strip())
        heading = "Giải thích" if risk.show_severity_badge or risk.needs_review else "Nhận định cần kiểm chứng"
        doc.add_paragraph(f"{heading}: {risk.explanation}")
        if risk.related_displays:
            doc.add_paragraph("Liên quan: " + ", ".join(risk.related_displays))
        for c in risk.citations:
            if c.missing:
                doc.add_paragraph(f"Căn cứ: {c.citation_id} (không tìm thấy nội dung)")
                continue
            doc.add_paragraph(f"Căn cứ: {c.heading}").paragraph_format.keep_with_next = True
            doc.add_paragraph(c.content).runs[0].italic = True

        if risk.recommendation:
            doc.add_paragraph("Đề xuất sửa tham khảo").paragraph_format.keep_with_next = True
            doc.add_paragraph(risk.recommendation["action"]).paragraph_format.keep_with_next = True
            quote = doc.add_paragraph(risk.recommendation["suggested_text"], style="Quote")
            quote.paragraph_format.keep_together = True

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
