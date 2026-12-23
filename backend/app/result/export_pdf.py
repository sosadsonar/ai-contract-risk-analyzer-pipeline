"""Export PDF từ ReportModel (tùy chọn bật qua PDF_EXPORT_ENABLED=true).

Dùng PyMuPDF (fitz.Story) + font Unicode tiếng Việt hệ thống để tạo báo cáo PDF nhiều trang trong RAM
(không ghi đĩa), giữ đầy đủ disclaimer, data notice, tóm tắt, từng rủi ro, căn cứ và đề xuất sửa.
"""

from __future__ import annotations

import html
import io
from datetime import datetime, timezone
from pathlib import Path

import fitz

from app.result.export_docx import RISK_NAMES
from app.result.report_model import ReportModel

PDF_MEDIA_TYPE = "application/pdf"
EXPORT_PDF_VERSION = "export_pdf_v1"
_VERSION_KEYS = (
    "extraction_version", "clause_taxonomy_version", "risk_taxonomy_version",
    "corpus_version", "risk_prompt_version", "model_id", "app_commit",
)
_FONT_CANDIDATES = (
    Path(r"C:\Windows\Fonts\arial.ttf"),
    Path(r"C:\Windows\Fonts\segoeui.ttf"),
    Path(r"C:\Windows\Fonts\times.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    Path("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"),
)
_BOLD_CANDIDATES = (
    Path(r"C:\Windows\Fonts\arialbd.ttf"),
    Path(r"C:\Windows\Fonts\segoeuib.ttf"),
    Path(r"C:\Windows\Fonts\timesbd.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
)
_ITALIC_CANDIDATES = (
    Path(r"C:\Windows\Fonts\ariali.ttf"),
    Path(r"C:\Windows\Fonts\segoeuii.ttf"),
    Path(r"C:\Windows\Fonts\timesi.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf"),
)


def _e(text: str | None) -> str:
    return html.escape(text or "").replace("\n", "<br/>")


def _font_archive() -> tuple[fitz.Archive | None, str]:
    reg = next((p for p in _FONT_CANDIDATES if p.is_file()), None)
    if reg is None:
        return None, "sans-serif"
    dirs = {str(reg.parent)}
    bold = next((p for p in _BOLD_CANDIDATES if p.is_file()), None)
    italic = next((p for p in _ITALIC_CANDIDATES if p.is_file()), None)
    rules = [f"@font-face {{ font-family: 'ACRAFont'; src: url('{reg.name}'); font-weight: normal; font-style: normal; }}"]
    if bold is not None:
        dirs.add(str(bold.parent))
        rules.append(f"@font-face {{ font-family: 'ACRAFont'; src: url('{bold.name}'); font-weight: bold; font-style: normal; }}")
    if italic is not None:
        dirs.add(str(italic.parent))
        rules.append(f"@font-face {{ font-family: 'ACRAFont'; src: url('{italic.name}'); font-weight: normal; font-style: italic; }}")
    return fitz.Archive(list(dirs)), "\n".join(rules)


def export_pdf(
    model: ReportModel,
    *,
    processing_notice: str | None = None,
    completed_at: datetime | None = None,
) -> bytes:
    """Render ReportModel to multi-page Vietnamese Unicode PDF bytes in memory."""
    archive, font_css = _font_archive()
    font_family = "'ACRAFont', sans-serif" if archive is not None else "sans-serif"

    info = model.general_info
    parts: list[str] = [f"<h1>{_e(model.title)}</h1>"]
    meta_rows = [
        f"<b>Vai trò phân tích:</b> {_e(info.role_label)}",
        f"<b>Ngày phân tích:</b> {_e(info.analysis_date)}",
    ]
    if completed_at is not None:
        meta_rows.append(
            f"<b>Hoàn tất phân tích:</b> {completed_at.astimezone(timezone.utc):%H:%M:%S %d/%m/%Y} UTC"
        )
    parts.append("<p class='meta'>" + " &nbsp;|&nbsp; ".join(meta_rows) + "</p>")

    pins = ", ".join(f"{k}={info.version_pins[k]}" for k in _VERSION_KEYS if k in info.version_pins)
    if pins:
        parts.append(f"<p class='pins'>Phiên bản: {_e(pins)}</p>")

    parts.append("<h2>Lưu ý quan trọng</h2>")
    parts.append(f"<div class='notice'><p>{_e(model.disclaimer)}</p><p>{_e(model.data_notice)}</p>")
    if processing_notice:
        parts.append(f"<p>{_e(processing_notice)}</p>")
    parts.append("</div>")

    if model.legal_context:
        lc = model.legal_context

        def _fmt_vn(iso_s: str | None) -> str:
            if not iso_s or len(iso_s) != 10 or iso_s.count("-") != 2:
                return iso_s or ""
            y, m, d = iso_s.split("-")
            return f"{d}/{m}/{y}"

        source_map = {
            "contract_signed_date": "tự động nhận diện từ ngày ký hợp đồng",
            "contract_effective_from": "tự động nhận diện từ ngày bắt đầu hiệu lực hợp đồng",
            "manual_override": "mốc ngày do người dùng chọn",
            "fallback_analysis_date": "ngày phân tích mặc định",
        }
        src_label = source_map.get(str(lc.get("date_source", "")), str(lc.get("date_source", "")))
        parts.append("<h2>Khung pháp lý áp dụng &amp; Đối chiếu hiện tại</h2>")
        parts.append("<div class='notice'>")
        parts.append(
            f"<p><b>Mốc pháp lý áp dụng:</b> {_e(_fmt_vn(str(lc.get('analysis_date', info.analysis_date))))} "
            f"({_e(src_label)})</p>"
        )
        applied_docs = lc.get("applied_documents") or []
        expired_docs = [d for d in applied_docs if d.get("status") == "EXPIRED_SINCE"]
        active_docs = [d for d in applied_docs if d.get("status") != "EXPIRED_SINCE"]
        if expired_docs:
            parts.append("<p><b>Văn bản có hiệu lực tại mốc hợp đồng nhưng đã hết hiệu lực ở hiện tại:</b></p>")
            for d in expired_docs:
                repl = d.get("replaced_by")
                line = f"{d.get('document_name', '')} (hiệu lực đến {_fmt_vn(d.get('effective_to'))})"
                if repl:
                    line += f" → Hiện nay thay bằng: {repl.get('document_name', '')} (từ {_fmt_vn(repl.get('effective_from'))})"
                parts.append(f"<p>• {_e(line)}</p>")
        if active_docs:
            names = "; ".join(str(d.get("document_name", "")) for d in active_docs)
            parts.append(f"<p><b>Văn bản vẫn còn hiệu lực đến hiện tại:</b> {_e(names)}.</p>")
        milestones = lc.get("crossed_milestones") or []
        if milestones:
            parts.append("<p><b>Thay đổi pháp luật trong thời gian thực hiện hợp đồng:</b></p>")
            for m in milestones:
                dt = _fmt_vn(m.get("date"))
                title = str(m.get("title") or m.get("summary") or "")
                summary = str(m.get("summary") or "")
                head = f"Từ {dt} — {title}" if dt else title
                body = f"{head}: {summary}" if summary and summary != title else head
                parts.append(f"<p>• {_e(body)}</p>")
        newer = lc.get("newer_laws_now") or []
        if newer:
            parts.append("<p><b>Quy định mới ở hiện tại (chưa có tại mốc hợp đồng):</b></p>")
            for item in newer:
                parts.append(
                    f"<p>• <b>Từ {_e(_fmt_vn(item.get('effective_from')))} — {_e(str(item.get('title', '')))}:</b> "
                    f"{_e(str(item.get('summary', '')))}</p>"
                )
        parts.append("</div>")

    if model.summary is not None:
        s = model.summary
        parts.append("<h2>Tóm tắt kết quả</h2>")
        parts.append(
            f"<p class='summary'>Số điều khoản: <b>{s.clause_count}</b> &nbsp;·&nbsp; "
            f"Có rủi ro: <b>{s.risky_clause_count}</b> &nbsp;·&nbsp; "
            f"Cao: <b>{s.high}</b>, Trung bình: <b>{s.medium}</b>, Thấp: <b>{s.low}</b> &nbsp;·&nbsp; "
            f"Chưa đủ căn cứ: <b>{s.insufficient}</b> &nbsp;·&nbsp; Cần xem xét: <b>{s.needs_review}</b></p>"
        )

    parts.append("<h2>Kết quả theo điều khoản</h2>")
    if model.no_risk_message:
        parts.append(f"<p>{_e(model.no_risk_message)}</p>")

    for risk in model.risks:
        parts.append("<div class='card'>")
        parts.append(f"<h3>{_e(risk.clause_display)}</h3>")
        parts.append(f"<blockquote>{_e(risk.clause_quote)}</blockquote>")
        if risk.needs_review:
            parts.append(f"<p class='badge warn'>{_e(risk.status_message or 'Cần xem xét')}</p>")
        else:
            labels = ", ".join(
                f"{RISK_NAMES.get(b.label, b.label)} ({b.basis_type_label})"
                for b in risk.risk_basis if risk.show_severity_badge
            ) or ", ".join(RISK_NAMES.get(label, label) for label in risk.risk_labels)
            parts.append(f"<p><b>Rủi ro:</b> {_e(labels)}</p>")
            if risk.show_severity_badge:
                parts.append(f"<p><b>Mức độ:</b> {_e(risk.severity_label)}</p>")
            else:
                sev_line = f"{risk.severity_label}. {risk.status_message or ''}".strip()
                parts.append(f"<p><b>Mức độ:</b> {_e(sev_line)}</p>")
        heading = "Giải thích" if risk.show_severity_badge or risk.needs_review else "Nhận định cần kiểm chứng"
        parts.append(f"<p><b>{heading}:</b> {_e(risk.explanation)}</p>")
        if risk.related_displays:
            parts.append(f"<p><b>Liên quan:</b> {_e(', '.join(risk.related_displays))}</p>")
        for c in risk.citations:
            if c.missing:
                parts.append(f"<p class='cite'><b>Căn cứ:</b> {_e(c.citation_id)} (không tìm thấy nội dung)</p>")
            else:
                parts.append(f"<p class='cite'><b>Căn cứ:</b> {_e(c.heading)}</p>")
                parts.append(f"<p class='law'>{_e(c.content)}</p>")
        if risk.recommendation:
            parts.append("<div class='rec'>")
            parts.append("<p><b>Đề xuất sửa tham khảo</b></p>")
            parts.append(f"<p>{_e(risk.recommendation['action'])}</p>")
            parts.append(f"<blockquote>{_e(risk.recommendation['suggested_text'])}</blockquote>")
            parts.append("</div>")
        parts.append("</div>")

    css = f"""
    {font_css}
    body {{ font-family: {font_family}; font-size: 9.8pt; line-height: 1.45; color: #1c2428; }}
    h1 {{ font-size: 16pt; color: #19343e; margin: 0 0 6pt 0; border-bottom: 1.5pt solid #96550e; padding-bottom: 4pt; }}
    h2 {{ font-size: 12pt; color: #19343e; margin: 12pt 0 5pt 0; }}
    h3 {{ font-size: 10.5pt; color: #96550e; margin: 0 0 4pt 0; }}
    p {{ margin: 0 0 4.5pt 0; }}
    .meta {{ font-size: 9pt; color: #47555b; }}
    .pins {{ font-size: 7.5pt; color: #647278; }}
    .notice {{ background-color: #fbfaf7; border: 0.8pt solid #d8d1c5; padding: 6pt 8pt; margin-bottom: 8pt; font-size: 8.8pt; }}
    .summary {{ background-color: #f4efe6; padding: 6pt 8pt; border-left: 2.5pt solid #96550e; }}
    .card {{ border: 0.7pt solid #d8d1c5; padding: 7pt 9pt; margin-bottom: 9pt; page-break-inside: avoid; break-inside: avoid; }}
    blockquote {{ margin: 4pt 0 6pt 8pt; padding: 4pt 8pt; border-left: 2pt solid #c4b59d; background-color: #faf8f4; color: #2b3438; }}
    .law {{ font-style: italic; color: #3b474d; margin-left: 8pt; font-size: 9pt; }}
    .rec {{ margin-top: 5pt; padding-top: 4pt; border-top: 0.6pt dashed #c4b59d; page-break-inside: avoid; break-inside: avoid; }}
    """
    html_doc = f"<html><head><meta charset='utf-8'/></head><body>{''.join(parts)}</body></html>"
    story = fitz.Story(html=html_doc, user_css=css, archive=archive)

    page_rect = fitz.paper_rect("a4")
    margin = 42
    content_rect = fitz.Rect(margin, margin, page_rect.width - margin, page_rect.height - margin)

    buf = io.BytesIO()
    writer = fitz.DocumentWriter(buf)
    try:
        while True:
            dev = writer.begin_page(page_rect)
            more, _ = story.place(content_rect)
            story.draw(dev)
            writer.end_page()
            if not more:
                break
    finally:
        writer.close()
    raw_pdf = buf.getvalue()
    # Subset embedded Unicode system fonts so reports stay compact (~50 KB instead of ~3 MB).
    doc = fitz.open(stream=raw_pdf, filetype="pdf")
    try:
        doc.subset_fonts()
        return doc.tobytes(garbage=3, deflate=True)
    finally:
        doc.close()
