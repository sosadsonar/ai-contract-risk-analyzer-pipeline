"""Build the streamlined 10-slide ACRA Multi-Era (2018-2026) Upgrade Deck
matching the exact visual language of Nhóm 6's Figma Slides
(#FAF8F5 cream paper, #162F3A dark slate, #8C5A2B legal brown, #1E6B45 emerald green,
crisp white cards with subtle borders & accent top strips).

Output:
    docs/acceptance/ACRA_Nhom6_BaoCao_CaiTien_2018_2026.pptx
    (100% editable in PowerPoint, Google Slides, and Figma Slides -> Import slides)
"""

from __future__ import annotations

import sys
from pathlib import Path

PYLIBS = Path(r"C:\Users\Admin\.gemini\antigravity\brain\8495d7af-4ddb-4cbb-8748-f49f6af2c4a8\scratch\pylibs")
if PYLIBS.is_dir() and str(PYLIBS) not in sys.path:
    sys.path.insert(0, str(PYLIBS))

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
OUT_PPTX = ROOT / "docs" / "acceptance" / "ACRA_Nhom6_BaoCao_CaiTien_2018_2026.pptx"

# Exact palette inherited from Nhóm 6 Figma Slides
BG = RGBColor(0xFA, 0xF8, 0xF5)        # Warm cream paper
WHITE = RGBColor(0xFF, 0xFF, 0xFF)     # Crisp card surface
DARK = RGBColor(0x16, 0x2F, 0x3A)      # Deep legal teal-slate
MUTED = RGBColor(0x56, 0x64, 0x6D)     # Muted body gray-slate
BROWN = RGBColor(0x8C, 0x5A, 0x2B)     # Legal gold/brown accent
GREEN = RGBColor(0x1E, 0x6B, 0x45)     # Verified green accent
GREEN_BG = RGBColor(0xEB, 0xF5, 0xEE)  # Soft emerald tint
GREEN_BD = RGBColor(0xB8, 0xDC, 0xC6)  # Soft emerald border
WARM_BG = RGBColor(0xF6, 0xF0, 0xE7)   # Soft warm beige tint
WARM_BD = RGBColor(0xE2, 0xD3, 0xBE)   # Warm card/pill border
CARD_BD = RGBColor(0xE6, 0xDF, 0xD5)   # Subtle card outline
BLUE_BG = RGBColor(0xEE, 0xF4, 0xF7)   # Subtle cool slate tint
BLUE_BD = RGBColor(0xC8, 0xDA, 0xE2)
RED_TXT = RGBColor(0x9A, 0x34, 0x22)
RED_BG = RGBColor(0xFC, 0xEE, 0xEB)
FONT = "Roboto"

TOTAL_SLIDES = 10


def new_slide(prs: Presentation, kicker: str, title: str, page_num: int, right_tag: str = ""):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    # Full warm cream canvas
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
    bg.fill.solid()
    bg.fill.fore_color.rgb = BG
    bg.line.fill.background()

    # Header kicker & title (matches team Figma Slides exact rhythm)
    add_text(slide, 0.55, 0.34, 9.5, 0.28, kicker.upper(), 10.5, bold=True, color=BROWN)
    add_text(slide, 0.55, 0.62, 10.8, 0.52, title, 23, bold=True, color=DARK)
    if right_tag:
        add_text(slide, 11.2, 0.36, 1.58, 0.28, right_tag, 10, bold=False, color=MUTED, align=PP_ALIGN.RIGHT)

    # Subtle divider line at footer
    foot_line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.55), Inches(6.95), Inches(12.23), Inches(0.012))
    foot_line.fill.solid()
    foot_line.fill.fore_color.rgb = CARD_BD
    foot_line.line.fill.background()

    add_text(slide, 0.55, 7.03, 9.5, 0.28, "ACRA · Nhóm 6 — Rà soát Rủi ro Hợp đồng Lao động Đa thời kỳ (2018–2026)", 9.5, color=MUTED)
    add_text(slide, 11.8, 7.03, 0.98, 0.28, f"{page_num} / {TOTAL_SLIDES}", 9.5, bold=True, color=MUTED, align=PP_ALIGN.RIGHT)
    return slide


def add_text(slide, x, y, w, h, text, size, *, bold=False, color=DARK, align=PP_ALIGN.LEFT, line_spacing=1.22):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for idx, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        r = p.add_run()
        r.text = line
        r.font.name = FONT
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = color
    return tb


def add_bullets(slide, x, y, w, h, items: list[tuple[str, str]], size=11.5, *, space_after=6):
    """Add clean bullets with bold lead-in + regular explanation."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.line_spacing = 1.24
        p.space_after = Pt(space_after)
        r0 = p.add_run()
        r0.text = "• "
        r0.font.name = FONT
        r0.font.size = Pt(size)
        r0.font.bold = True
        r0.font.color.rgb = BROWN
        if lead:
            r1 = p.add_run()
            r1.text = lead + (" " if body else "")
            r1.font.name = FONT
            r1.font.size = Pt(size)
            r1.font.bold = True
            r1.font.color.rgb = DARK
        if body:
            r2 = p.add_run()
            r2.text = body
            r2.font.name = FONT
            r2.font.size = Pt(size)
            r2.font.bold = False
            r2.font.color.rgb = MUTED
    return tb


def add_card(slide, x, y, w, h, *, fill=WHITE, border=CARD_BD, accent_top: RGBColor | None = None, radius=0.04):
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    card.adjustments[0] = radius
    card.fill.solid()
    card.fill.fore_color.rgb = fill
    card.line.color.rgb = border
    card.line.width = Pt(1.0)
    if accent_top is not None:
        bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x + 0.04), Inches(y), Inches(w - 0.08), Inches(0.065))
        bar.fill.solid()
        bar.fill.fore_color.rgb = accent_top
        bar.line.fill.background()
    return card


def add_pill(slide, x, y, w, h, text, *, fill=WARM_BG, border=WARM_BD, color=BROWN, size=11, bold=True, align=PP_ALIGN.LEFT):
    box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    box.adjustments[0] = 0.14
    box.fill.solid()
    box.fill.fore_color.rgb = fill
    box.line.color.rgb = border
    box.line.width = Pt(0.8)
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = Inches(0.14)
    tf.margin_right = Inches(0.14)
    tf.margin_top = Inches(0.05)
    tf.margin_bottom = Inches(0.05)
    for idx, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = 1.18
        r = p.add_run()
        r.text = line
        r.font.name = FONT
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = color
    return box


def add_table(slide, x, y, w, h, headers: list[str], rows: list[list[str]], col_widths: list[float], *, font_size=10.5, highlight_rows: set[int] | None = None):
    tbl_shape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(x), Inches(y), Inches(w), Inches(h))
    tbl = tbl_shape.table
    for ci, cw in enumerate(col_widths):
        tbl.columns[ci].width = Inches(cw)

    # Header row
    for ci, htxt in enumerate(headers):
        cell = tbl.cell(0, ci)
        cell.fill.solid()
        cell.fill.fore_color.rgb = DARK
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.margin_left = cell.margin_right = Inches(0.1)
        cell.margin_top = cell.margin_bottom = Inches(0.06)
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER
        r = p.add_run()
        r.text = htxt
        r.font.name = FONT
        r.font.size = Pt(font_size)
        r.font.bold = True
        r.font.color.rgb = WHITE

    # Data rows
    for ri, rdata in enumerate(rows):
        is_hl = bool(highlight_rows and ri in highlight_rows)
        row_fill = GREEN_BG if is_hl else (WHITE if ri % 2 == 0 else BG)
        for ci, val in enumerate(rdata):
            cell = tbl.cell(ri + 1, ci)
            cell.fill.solid()
            cell.fill.fore_color.rgb = row_fill
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = cell.margin_right = Inches(0.1)
            cell.margin_top = cell.margin_bottom = Inches(0.05)
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER
            r = p.add_run()
            r.text = val
            r.font.name = FONT
            r.font.size = Pt(font_size)
            r.font.bold = is_hl or (ci == 0)
            r.font.color.rgb = GREEN if (is_hl and ci > 0) else DARK
    return tbl_shape


def build_deck() -> Path:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    # =========================================================================
    # SLIDE 1 · COVER
    # =========================================================================
    s1 = prs.slides.add_slide(prs.slide_layouts[6])
    bg = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
    bg.fill.solid()
    bg.fill.fore_color.rgb = BG
    bg.line.fill.background()

    # Left vertical gold accent rail
    rail = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.65), Inches(1.05), Inches(0.08), Inches(5.35))
    rail.fill.solid()
    rail.fill.fore_color.rgb = BROWN
    rail.line.fill.background()

    add_text(s1, 0.98, 1.05, 8.5, 0.32, "BÁO CÁO CẢI TIẾN ĐỒ ÁN · NHÓM 6", 12, bold=True, color=BROWN)
    add_text(s1, 0.98, 1.48, 11.4, 1.5, "ACRA — Hệ thống AI Rà soát Rủi ro\nHợp đồng Lao động Đa thời kỳ (2018–2026)", 34, bold=True, color=DARK, line_spacing=1.18)
    add_text(
        s1, 0.98, 3.05, 10.6, 0.8,
        "Kế thừa nền kiến trúc pipeline an toàn của nhóm, mở rộng kho pháp lý nguyên văn gấp ~20 lần (53 văn bản · 7.576 điều khoản), tự nhận mốc thời kỳ, chống bịa luật tuyệt đối và triển khai trực tuyến 24/7 trên Azure.",
        14.5, color=MUTED, line_spacing=1.35,
    )

    # 4 Hero KPI cards
    kpis = [
        ("53 văn bản · 7.576 mục", "Kho luật đóng 2018–2026\n172 cạnh Data Graph", BROWN, WARM_BG, WARM_BD),
        ("92% / 100%", "Dev50 Exact / Article Hit@8\n50/50 đa thời kỳ (0% rò luật)", GREEN, GREEN_BG, GREEN_BD),
        ("91,89% F1", "Chấm Live LLM End-to-End\n93,33% Micro-F1 đa thời kỳ", GREEN, GREEN_BG, GREEN_BD),
        ("Live HTTPS 24/7", "Triển khai Docker trên Azure\nTự đối chiếu luật hiện hành", DARK, BLUE_BG, BLUE_BD),
    ]
    for i, (big, sub, col, fl, bd) in enumerate(kpis):
        cx = 0.98 + i * 2.95
        add_card(s1, cx, 4.18, 2.75, 1.38, fill=fl, border=bd, radius=0.07)
        add_text(s1, cx + 0.18, 4.34, 2.4, 0.44, big, 19, bold=True, color=col)
        add_text(s1, cx + 0.18, 4.82, 2.4, 0.62, sub, 10.5, color=MUTED, line_spacing=1.25)

    # Team & live link footer strip
    add_card(s1, 0.98, 5.82, 11.6, 0.66, fill=WHITE, border=CARD_BD, radius=0.12)
    add_text(
        s1, 1.2, 5.98, 7.2, 0.34,
        "Nhóm 6:  Ngọ Bùi Đức Anh · Nguyễn Huy Minh · Ngô Hoàng Nhật · Cao Khắc Phan Sang · Hoàng Phạm Anh Tú",
        10.5, bold=True, color=DARK,
    )
    add_text(
        s1, 8.45, 5.98, 3.9, 0.34,
        "Web Live: https://acra-nhom6.eastasia.cloudapp.azure.com",
        10.5, bold=True, color=BROWN, align=PP_ALIGN.RIGHT,
    )

    # =========================================================================
    # SLIDE 2 · TIẾP THU GÓP Ý & PHẠM VI NÂNG CẤP
    # =========================================================================
    s2 = new_slide(prs, "TIẾP THU GÓP Ý · TỔNG QUAN CẢI TIẾN", "Từ Kho 380 Mục Hiện Tại → Hệ Thống Đa Thời Kỳ 2018–2026", 2, "Trước vs Sau")

    # Left card: Before
    add_card(s2, 0.55, 1.32, 5.85, 5.35, fill=WHITE, border=CARD_BD, accent_top=BROWN)
    add_text(s2, 0.85, 1.56, 5.25, 0.36, "Phiên bản bảo vệ trước (Base tốt, phạm vi còn hẹp)", 15, bold=True, color=DARK)
    add_pill(s2, 0.85, 2.02, 5.25, 0.56, "9 văn bản · 380 điều khoản · chỉ xét 1 mốc hiện hành", fill=WARM_BG, border=WARM_BD, color=BROWN, size=11.5)
    add_bullets(s2, 0.85, 2.75, 5.25, 3.6, [
        ("Thiếu lịch sử & chuyển tiếp luật:", "Chưa có BLLĐ 2012, các NĐ lương tối thiểu 2018–2024, BHXH 2014, NĐ 13/2023 nên không rà được hợp đồng ký quá khứ."),
        ("Thiếu nhóm lao động đặc thù:", "Chưa đủ luật cho lao động nước ngoài, thai sản, chưa thành niên, cao tuổi, khuyết tật, giúp việc gia đình, cho thuê lại lao động."),
        ("Chưa đánh giá F1 đa thời kỳ:", "Chưa có bộ test đối kháng đa thời kỳ & đo Risk F1 end-to-end khi kho mở rộng lớn."),
        ("Chỉ chạy local & còn lỗi nhỏ:", "Sót che tên ngay sau nhãn 'Bên B:', hộp thoại xác nhận thô của trình duyệt, chưa có link web để thầy thử trực tiếp."),
    ], size=11.5, space_after=10)

    # Right card: After
    add_card(s2, 6.92, 1.32, 5.85, 5.35, fill=WHITE, border=GREEN_BD, accent_top=GREEN)
    add_text(s2, 7.22, 1.56, 5.25, 0.36, "Phiên bản nâng cấp hoàn thiện (Đa thời kỳ 2018–2026)", 15, bold=True, color=DARK)
    add_pill(s2, 7.22, 2.02, 5.25, 0.56, "53 văn bản · 7.576 điều khoản nguyên văn · 172 cạnh Graph", fill=GREEN_BG, border=GREEN_BD, color=GREEN, size=11.5)
    add_bullets(s2, 7.22, 2.75, 5.25, 3.6, [
        ("Đủ xương sống đa thời kỳ 2018–2026:", "Gom đầy đủ văn bản trung ương từ Công Báo gốc: BLLĐ 2012→2019, 7 NĐ lương vùng, 4 NĐ xử phạt, BHXH 2014→2024, BHYT, BHTN, TNCN, BVDLCN."),
        ("Phủ 6 nhóm LĐ đặc thù + chế độ mở rộng:", "Bổ sung nguyên văn Chương X–XI BLLĐ 2019, chế độ thai sản/ốm đau/hưu trí 15 năm BHXH 2024, ATVSLĐ 2015, BVDLCN 2025, NĐ 219/2025."),
        ("Lọc Thời kỳ × Phạm vi + Đối chiếu 1 bấm:", "Tự nhận ngày ký/hiệu lực, giảm ~89% nhiễu truy hồi, hiển thị rõ văn bản hết hạn và cho phép bấm 1 nút so sánh với luật 2026."),
        ("Chấm F1 thực chiến & Deploy Azure 24/7:", "Đạt 91,89% Live Risk F1, 0% rò luật sai thời kỳ, giao diện tối giản & chạy HTTPS trực tuyến trên Azure VM."),
    ], size=11.5, space_after=10)

    # Center arrow badge
    arr = s2.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(6.46), Inches(3.75), Inches(0.4), Inches(0.38))
    arr.fill.solid()
    arr.fill.fore_color.rgb = BROWN
    arr.line.fill.background()

    # =========================================================================
    # SLIDE 3 · KẾ THỪA BASE KIẾN TRÚC & 3 MODULE MỞ RỘNG
    # =========================================================================
    s3 = new_slide(prs, "KIẾN TRÚC HỆ THỐNG · BACKEND", "Kế Thừa Nền Pipeline An Toàn — Chỉ Cắm Thêm 3 Module Mới", 3, "Kiến trúc mở rộng")

    # Top strip: Pipeline 6-block visual flow
    steps = [
        ("1. Đọc & Kiểm phạm vi", "PDF chữ / DOCX\nChặn ngoài HĐLĐ", WHITE, CARD_BD, DARK),
        ("2. Che PII & Tách đoạn", "Che 100% + vá 'Bên B:'\nClause Graph giữ tọa độ", WHITE, CARD_BD, DARK),
        ("3. Định tuyến Đa thời kỳ", "[MỚI] temporal.py +\ncontext_router.py", WARM_BG, WARM_BD, BROWN),
        ("4. Hybrid + Graph", "BM25 + ONNX 1024d\n+ 172 cạnh (Top-8)", GREEN_BG, GREEN_BD, GREEN),
        ("5. LLM 2 Vai + Validator", "Chỉ chọn trong Top-8\nChặn 100% bịa/hết hạn", WHITE, CARD_BD, DARK),
        ("6. Gợi ý sửa & Xuất file", "Mẫu đóng 0% gây hại\nUI + DOCX / PDF", WHITE, CARD_BD, DARK),
    ]
    for i, (st_t, st_b, fl, bd, col) in enumerate(steps):
        sx = 0.55 + i * 2.08
        add_card(s3, sx, 1.38, 1.88, 1.35, fill=fl, border=bd, radius=0.08)
        add_text(s3, sx + 0.1, 1.48, 1.68, 0.42, st_t, 10.5, bold=True, color=col, align=PP_ALIGN.CENTER)
        add_text(s3, sx + 0.1, 1.94, 1.68, 0.72, st_b, 9.2, color=MUTED, align=PP_ALIGN.CENTER, line_spacing=1.2)
        if i < len(steps) - 1:
            a = s3.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(sx + 1.91), Inches(1.94), Inches(0.14), Inches(0.22))
            a.fill.solid()
            a.fill.fore_color.rgb = BROWN
            a.line.fill.background()

    # Bottom 2 cards: What stayed intact vs What was added/adjusted
    add_card(s3, 0.55, 3.02, 5.95, 3.65, fill=WHITE, border=CARD_BD, accent_top=DARK)
    add_text(s3, 0.82, 3.24, 5.4, 0.34, "Base kiến trúc gốc giữ nguyên 100% bất biến", 14.5, bold=True, color=DARK)
    add_bullets(s3, 0.82, 3.7, 5.4, 2.8, [
        ("Không đập đi xây lại lõi:", "Chỉ xóa 109 dòng cũ trên toàn bộ backend; toàn bộ ~2.600 test unit/integration và khóa đóng băng MS-3 giữ nguyên 100% xanh."),
        ("Bảo mật & riêng tư tuyệt đối:", "Chỉ gửi văn bản đã che PII ra LLM (INV-04); hợp đồng chỉ tồn tại trên RAM phiên, không lưu đĩa, tự xóa khi kết thúc."),
        ("Tách biệt hoàn toàn các tầng:", "Tọa độ nguyên văn giữ từ văn bản gốc; mức độ rủi ro tra bảng chuẩn; Citation Validator khóa đầu ra độc lập với LLM."),
    ], size=11.3, space_after=9)

    add_card(s3, 6.82, 3.02, 5.95, 3.65, fill=WHITE, border=GREEN_BD, accent_top=GREEN)
    add_text(s3, 7.09, 3.24, 5.4, 0.34, "3 module cắm thêm & các điểm nối dây tinh gọn", 14.5, bold=True, color=DARK)
    add_bullets(s3, 7.09, 3.7, 5.4, 2.8, [
        ("temporal.py & context_router.py (MỚI):", "Tự tách ngày ký/hiệu lực, xác định 13 mốc chuyển tiếp luật 2019–2026 và sinh tập văn bản được phép (allowed_doc_ids)."),
        ("pipeline_de.py (MỚI — Data Engineering):", "Nạp tăng dần văn bản mới, chỉ mã hóa lại vector các điều khoản mới và hoán đổi nguyên tử (atomic swap) file legal.sqlite3."),
        ("Nối lọc & mở rộng bảng danh mục:", "Truyền allowed_doc_ids xuyên suốt BM25, Vector SQLite, Data Graph; mở rộng danh mục 53 văn bản cho draft templates, validator & báo cáo DOCX/PDF."),
    ], size=11.3, space_after=9)

    # =========================================================================
    # SLIDE 4 · KHO DỮ LIỆU PHÁP LÝ 53 VĂN BẢN · 7.576 ĐIỀU KHOẢN
    # =========================================================================
    s4 = new_slide(prs, "DỮ LIỆU PHÁP LÝ · DATA ENGINEERING", "Kho Luật Đóng 2018–2026: 53 Văn Bản · 7.576 Điều Khoản Nguyên Văn", 4, "Nguồn Công Báo")

    # Left: 6 statutory pillar table
    add_table(
        s4, 0.55, 1.32, 7.95, 4.75,
        ["Nhóm văn bản trung ương (2018–2026)", "Văn bản tiêu biểu", "Số mục"],
        [
            ["1. Bộ luật Lao động & hướng dẫn", "BLLĐ 2012 (586), BLLĐ 2019 (472), NĐ 05/2015, NĐ 145/2020, NĐ 337/2025, TT 10/2020", "1.318"],
            ["2. Lương tối thiểu vùng (7 nghị định)", "NĐ 141/2017 → 157/2018 → 90/2019 → 38/2022 → 74/2024 → 293/2025 → 399/2026", "33"],
            ["3. BHXH, BHYT & Bảo hiểm thất nghiệp", "BHXH 2014 (421) → BHXH 2024 (113: ốm đau, thai sản, hưu trí 15 năm), NĐ 158/2025, BHYT 2008/2024, VL 2013/2025, NĐ 374/2025", "2.163"],
            ["4. ATVSLĐ & 6 nhóm LĐ đặc thù", "ATVSLĐ 2015 (43), NĐ 39/44/2016, NĐ 152/2020→219/2025 (LĐ nước ngoài), TT 09/2020 (<18t), NĐ 135/2020 (cao tuổi)", "733"],
            ["5. Dữ liệu cá nhân, Công đoàn & Thuế TNCN", "NĐ 13/2023 → Luật BVDLCN 2025 (62) + NĐ 356/2025; Công đoàn 2012→2024; Thuế TNCN 2007→2025 + NĐ 253/2026", "1.189"],
            ["6. Xử phạt vi phạm & Tố tụng lao động", "NĐ 95/2013 → 28/2020 → 12/2022 → 283/2026; BLDS 2015; BLTTDS 2015 (1.483 mục)", "2.140"],
        ],
        [2.75, 4.35, 0.85],
        font_size=10.2,
    )

    add_pill(
        s4, 0.55, 6.22, 7.95, 0.48,
        "100% trích nguyên văn từ nguồn Công Báo / VBHN gốc — Tuyệt đối không dùng LLM tự sinh nội dung điều luật.",
        fill=WARM_BG, border=WARM_BD, color=BROWN, size=10.8,
    )

    # Right column: 2 cards (Data Engineering + Quality checks)
    add_card(s4, 8.78, 1.32, 4.0, 2.58, fill=WHITE, border=GREEN_BD, accent_top=GREEN)
    add_text(s4, 9.02, 1.54, 3.55, 0.34, "Pipeline nạp tự động (DE)", 14, bold=True, color=DARK)
    add_bullets(s4, 9.02, 1.98, 3.55, 1.8, [
        ("Mã hóa tăng dần:", "Khi thêm 221 điều luật mới, chỉ encode 221 vector mới (~38s), tái sử dụng nguyên 7.355 vector cũ."),
        ("Hoán đổi nguyên tử:", "Ghi tệp tạm + kiểm tra SHA-256 trước khi thay legal.sqlite3 (42,6 MB)."),
        ("Chuẩn hóa hiệu lực:", "Mọi điều khoản gắn đủ effective_from / effective_to không còn khoảng trống."),
    ], size=10.5, space_after=6)

    add_card(s4, 8.78, 4.12, 4.0, 2.58, fill=WHITE, border=CARD_BD, accent_top=BROWN)
    add_text(s4, 9.02, 4.34, 3.55, 0.34, "6 nhóm LĐ đặc thù đã phủ đủ", 14, bold=True, color=DARK)
    add_bullets(s4, 9.02, 4.78, 3.55, 1.8, [
        ("Lao động nước ngoài:", "GPLĐ (NĐ 219/2025), BHXH, BHYT, Thuế TNCN, nghỉ lễ riêng."),
        ("Lao động nữ mang thai / nam:", "Thai sản 6 tháng, đi làm sớm 4 tháng, nghỉ vợ sinh (5–14 ngày)."),
        ("Chưa thành niên, cao tuổi, khuyết tật, giúp việc:", "Đủ 24/24 điều Chương X–XI BLLĐ 2019 + TT 09 + NĐ 135."),
    ], size=10.5, space_after=6)

    # =========================================================================
    # SLIDE 5 · LỌC NGỮ CẢNH ĐA THỜI KỲ & DATA GRAPH
    # =========================================================================
    s5 = new_slide(prs, "TRUY HỒI ĐA THỜI KỲ · CHỐNG NHIỄU", "Mở Rộng Gấp ~20 Lần Nhưng Không Nhiễu Nhờ Lọc Thời Kỳ × Phạm Vi", 5, "7.576 → ~829 mục")

    # Left: 3-stage funnel cards
    add_card(s5, 0.55, 1.32, 6.2, 5.35, fill=WHITE, border=CARD_BD, accent_top=BROWN)
    add_text(s5, 0.85, 1.56, 5.6, 0.34, "Bài toán: Tại sao kho 532 mục trước tụt điểm, còn 7.576 mục lại tăng?", 13.8, bold=True, color=DARK)
    add_text(
        s5, 0.85, 1.98, 5.6, 0.55,
        "Trước đây ném thẳng 532 mục trộn lẫn vào một rổ làm AI nhiễu. Ở bản mới, hệ thống lọc 2 lớp trước khi truy hồi nên mỗi hợp đồng chỉ nhìn đúng phần luật liên quan:",
        11, color=MUTED,
    )

    funnel = [
        ("Lớp 1 · Lọc Mốc Thời Gian (Temporal Filter)", "Tự nhận ngày ký/hiệu lực → loại toàn bộ văn bản hết hạn hoặc chưa có hiệu lực tại mốc đó.\nVD: HĐ 15/06/2019 chỉ mở BLLĐ 2012 + NĐ 157/2018 + BHXH 2014 + BLDS 2015.", WARM_BG, WARM_BD, BROWN),
        ("Lớp 2 · Lọc Phạm Vi Chuyên Biệt (Context Router)", "Chỉ kích hoạt nhóm luật chuyên biệt (LĐ nước ngoài, Thuế TNCN, Công đoàn, Tố tụng, Xử phạt) khi hợp đồng có tín hiệu thực tế.\n→ Thu hẹp 7.576 mục xuống ~829 mục lõi (giảm ~89% nhiễu)!", GREEN_BG, GREEN_BD, GREEN),
        ("Lớp 3 · Hybrid Retrieval + Data Graph 172 Cạnh", "BM25 + label_map + Embedding tiếng Việt (1024-d) lấy Top-3 hạt giống → mở rộng 1 bước trên 172 cạnh xác thực (nối cả BLLĐ 2012 ↔ NĐ 05/2015 và luật 2024–2026) → chốt Top-8.", BLUE_BG, BLUE_BD, DARK),
    ]
    for i, (ft, fb, fl, bd, col) in enumerate(funnel):
        fy = 2.66 + i * 1.28
        add_card(s5, 0.85, fy, 5.6, 1.14, fill=fl, border=bd, radius=0.08)
        add_text(s5, 1.03, fy + 0.1, 5.25, 0.28, ft, 11.2, bold=True, color=col)
        add_text(s5, 1.03, fy + 0.39, 5.25, 0.68, fb, 10, color=DARK, line_spacing=1.2)

    # Right: Concrete 3-era evidence card
    add_card(s5, 7.05, 1.32, 5.73, 5.35, fill=WHITE, border=GREEN_BD, accent_top=GREEN)
    add_text(s5, 7.35, 1.56, 5.15, 0.34, "Minh chứng thực tế: Cùng 1 chủ đề, đúng luật từng năm", 13.8, bold=True, color=DARK)
    add_pill(
        s5, 7.35, 2.02, 5.15, 0.48,
        "Chủ đề: Bảo vệ dữ liệu cá nhân & lương tối thiểu vùng I",
        fill=GREEN_BG, border=GREEN_BD, color=GREEN, size=11,
    )

    eras = [
        ("Mốc 15/06/2019 (HĐ lịch sử)", "Dữ liệu cá nhân → BLDS 2015 Đ38 (chưa có NĐ 13/2023)\nThử việc 120 ngày → BLLĐ 2012 Đ27 (trần 60 ngày)\nLương vùng I → NĐ 157/2018 (4,18tr + 7% đào tạo)"),
        ("Mốc 01/08/2024 (HĐ giao thời 2024–2026)", "Dữ liệu cá nhân → NĐ 13/2023 Đ9 & Đ11\nLương vùng I 5,05tr → NĐ 74/2024 (hợp lệ tại 2024)\nCảnh báo 2 mốc chuyển tiếp: 01/07/2025 & 01/01/2026"),
        ("Mốc 15/08/2026 (HĐ chuyên biệt hiện hành)", "Dữ liệu cá nhân → Luật BVDLCN 2025 Đ9 + NĐ 356/2025\nLĐ nước ngoài → BLLĐ 2019 Đ151 + NĐ 219/2025\nLương vùng I → NĐ 293/2025 (sàn 5,31tr/tháng)"),
    ]
    for i, (et, eb) in enumerate(eras):
        ey = 2.66 + i * 1.28
        add_card(s5, 7.35, ey, 5.15, 1.14, fill=BG, border=CARD_BD, radius=0.08)
        add_text(s5, 7.53, ey + 0.09, 4.8, 0.28, et, 11.2, bold=True, color=BROWN)
        add_text(s5, 7.53, ey + 0.38, 4.8, 0.7, eb, 10, color=DARK, line_spacing=1.22)

    # =========================================================================
    # SLIDE 6 · 2 VAI TRÒ, CHỐNG BỊA LUẬT & VÁ LỖI THỰC TẾ
    # =========================================================================
    s6 = new_slide(prs, "AN TOÀN PHÁP LÝ · HẬU KIỂM", "Phân Tích 2 Vai Trò, Chốt Chặn Chống Bịa Luật & Vá Lỗi Thực Tế", 6, "An toàn hệ thống")

    cols = [
        (
            "1. Phân tích 2 vai & Đối chiếu thời kỳ",
            BROWN, WARM_BG, WARM_BD,
            "NLĐ vs Doanh nghiệp độc lập\nĐối chiếu luật cũ → 2026 trong 1 bấm",
            [
                ("2 góc nhìn tách biệt:", "Vai NLĐ soi quyền lợi bị thiệt; vai Doanh nghiệp soi nguy cơ điều khoản vô hiệu, truy thu hoặc xử phạt."),
                ("Tự giải thích luật chuyển tiếp:", "Hiển thị rõ tên đầy đủ văn bản đã hết hạn và văn bản thay thế hiện hành (loại bỏ hoàn toàn mã kỹ thuật thô)."),
                ("So sánh luật hiện hành ⇄:", "Cho phép chạy lại hợp đồng ký quá khứ theo mốc hiện tại để thấy ngay điều khoản nào đổi trạng thái hợp pháp/vi phạm."),
            ],
        ),
        (
            "2. Chốt chặn chống bịa luật tuyệt đối",
            GREEN, GREEN_BG, GREEN_BD,
            "Citation Validator F1 = 100%\nDraft Safety: 0% gợi ý gây hại",
            [
                ("Kho đóng ở bước LLM:", "Mô hình chỉ được chọn mã citation_id nằm trong Top-8 ứng viên của chính điều khoản đó."),
                ("Hậu kiểm bắt buộc:", "Tự động gạt 100% trích dẫn ngoài kho hoặc hết hiệu lực tại mốc ngày phân tích; thiếu nguồn → hạ về 'Nhận định cần kiểm chứng'."),
                ("Mẫu gợi ý sửa đóng (53 văn bản):", "Chỉ bật gợi ý sửa khi khớp đúng điều luật và qua bộ chặn phủ định (không bao giờ xúi sửa điều khoản đã hợp luật)."),
            ],
        ),
        (
            "3. Minh bạch & Vá các lỗi thực tế",
            DARK, BLUE_BG, BLUE_BD,
            "PII Masking F1 = 100%\nScope Precheck F1 = 100%",
            [
                ("Đã vá sót tên sau 'Bên B:':", "Bổ sung nhận diện họ tên theo nhãn đứng trước trong detector.py, che sạch 100% PII nhưng giữ nguyên 100% số liệu pháp lý."),
                ("Từ chối sớm PDF ảnh & TCVN3:", "Cố tình không bật OCR tự động vì sai 1 chữ số (VD 85% → 35%) sẽ đảo ngược kết luận pháp lý."),
                ("Lọc chặt loại tài liệu:", "Chặn 10/10 tài liệu ngoài HĐLĐ (thuê nhà, mua bán, dịch vụ, NDA, biên bản) ngay ở vòng kiểm tra cục bộ."),
            ],
        ),
    ]
    for i, (ct, acc, pfill, pbd, ptxt, bls) in enumerate(cols):
        cx = 0.55 + i * 4.18
        add_card(s6, cx, 1.32, 3.88, 5.35, fill=WHITE, border=CARD_BD, accent_top=acc)
        add_text(s6, cx + 0.22, 1.56, 3.44, 0.36, ct, 13.2, bold=True, color=DARK)
        add_pill(s6, cx + 0.22, 2.02, 3.44, 0.64, ptxt, fill=pfill, border=pbd, color=acc, size=10.5)
        add_bullets(s6, cx + 0.22, 2.82, 3.44, 3.7, bls, size=10.8, space_after=9)

    # =========================================================================
    # SLIDE 7 · KẾT QUẢ KIỂM ĐỊNH TRUY HỒI & CÁC TẦNG KỸ THUẬT
    # =========================================================================
    s7 = new_slide(prs, "ĐÁNH GIÁ THỰC NGHIỆM · TRUY HỒI & KỸ THUẬT", "Kết Quả Đo Chuẩn Hóa Trên Kho Lớn 7.576 Điều Khoản", 7, "Offline Benchmarks")

    add_text(s7, 0.55, 1.24, 12.2, 0.3, "1. So sánh trực tiếp Truy hồi: BM25 Gốc vs Hybrid + DataGraph + Lọc Thời Kỳ (trên 7.576 mục)", 12.5, bold=True, color=DARK)
    add_table(
        s7, 0.55, 1.58, 12.23, 2.25,
        ["Bộ kiểm định", "Phương pháp", "Hit@3", "Hit@5", "Exact Hit@8", "Article Hit@8", "MRR@8", "NDCG@8"],
        [
            ["Dev50 (50 ca khóa)", "BM25 Baseline (chỉ từ khóa)", "56,00%", "64,00%", "68,00%", "74,00%", "0,5467", "0,5792"],
            ["Dev50 (50 ca khóa)", "Hybrid + Graph + Venn (Full)", "74,00%", "88,00%", "92,00% (+24%)", "100,00% (50/50)", "0,6049", "0,6829"],
            ["Test Unseen (30 ca ẩn)", "BM25 Baseline (chỉ từ khóa)", "46,67%", "53,33%", "63,33%", "66,67%", "0,4733", "0,5102"],
            ["Test Unseen (30 ca ẩn)", "Hybrid + Graph + Venn (Full)", "63,33%", "76,67%", "80,00% (+16,7%)", "100,00% (30/30)", "0,4403", "0,5303"],
        ],
        [2.25, 2.68, 0.95, 0.95, 1.55, 1.55, 1.15, 1.15],
        font_size=10.0,
        highlight_rows={1, 3},
    )

    add_text(s7, 0.55, 4.02, 12.2, 0.3, "2. Điểm Precision / Recall / F1 các tầng kỹ thuật & Kiểm tra đối kháng 50 ca đa thời kỳ", 12.5, bold=True, color=DARK)
    add_table(
        s7, 0.55, 4.36, 12.23, 2.32,
        ["Tầng kiểm định", "Tập mẫu thực nghiệm", "Precision", "Recall", "F1-Score", "Chỉ số an toàn / Ghi chú"],
        [
            ["Đối kháng 50 ca Đa thời kỳ & LĐ đặc thù", "50 ca (7 mảng × 6 mốc 2018–2026)", "100,00%", "100,00%", "100,00%", "Hit@1: 82% · Hit@3: 94% · MRR@8: 0,894 · Rò thời kỳ: 0%"],
            ["Tách điều khoản (Segmentation IoU≥0,80)", "3 HĐ đa thời kỳ (.docx)", "88,46%", "88,46%", "88,46%", "Vượt ngưỡng mục tiêu ≥ 85% (TP=23, FP=3, FN=3)"],
            ["Scope Precheck & PII Masking", "20 tài liệu & 16 thực thể PII (+Bên B:)", "100,00%", "100,00%", "100,00%", "Giữ nguyên 100% số liệu pháp lý · Chặn 10/10 ngoài HĐLĐ"],
            ["Citation Validator & Draft Safety", "17 ca đối kháng nội bộ", "100,00%", "100,00%", "100,00%", "0% lọt bịa luật · 0% gợi ý sửa gây hại"],
        ],
        [3.1, 2.55, 0.95, 0.95, 0.98, 3.7],
        font_size=9.8,
        highlight_rows={0},
    )

    # =========================================================================
    # SLIDE 8 · CHẤM ĐIỂM LIVE LLM END-TO-END RISK CLASSIFICATION F1
    # =========================================================================
    s8 = new_slide(prs, "ĐÁNH GIÁ THỰC CHIẾN · LIVE LLM END-TO-END", "Kết Quả Risk Classification F1 Thật Trên Hệ Thống 7.576 Điều Luật", 8, "Live Gemini API")

    # Top KPI strip
    live_kpis = [
        ("91,89%", "Binary Risk F1 Tổng Hợp\n(32 đơn vị · P=89,5% · R=94,4%)", GREEN, GREEN_BG, GREEN_BD),
        ("93,33%", "Micro-F1 Phân Loại Nhãn\n(26 điều khoản đa thời kỳ)", GREEN, GREEN_BG, GREEN_BD),
        ("88,89%", "Macro-F1 Theo 10 Nhãn\n(2019 · 2024 · 2026)", BROWN, WARM_BG, WARM_BD),
        ("0,00%", "Rò Rỉ Luật Sai Thời Kỳ\n(0/15 thẻ · Grounding 93,3%)", DARK, BLUE_BG, BLUE_BD),
    ]
    for i, (big, sub, col, fl, bd) in enumerate(live_kpis):
        kx = 0.55 + i * 3.12
        add_card(s8, kx, 1.3, 2.9, 1.22, fill=fl, border=bd, radius=0.08)
        add_text(s8, kx + 0.16, 1.4, 2.58, 0.42, big, 22, bold=True, color=col)
        add_text(s8, kx + 0.16, 1.86, 2.58, 0.58, sub, 9.8, color=MUTED, line_spacing=1.2)

    # Left: Breakdown table
    add_table(
        s8, 0.55, 2.74, 7.15, 3.9,
        ["Bộ kiểm định Live End-to-End", "Precision", "Recall", "F1-Score", "TP / FP / FN / TN"],
        [
            ["Tổng hợp (32 đơn vị)", "89,47%", "94,44%", "91,89%", "17 / 2 / 1 / 12"],
            ["3 HĐ đa thời kỳ (26 điều khoản)", "93,33%", "93,33%", "93,33%", "14 / 1 / 1 / 10"],
            ["  • 01_HDLD_2019 (mốc 15/06/2019)", "83,33%", "100,00%", "90,91%", "5 / 1 / 0 / 5"],
            ["  • 02_HDLD_2024 (mốc 01/08/2024)", "100,00%", "100,00%", "100,00%", "4 / 0 / 0 / 5"],
            ["  • 03_HDLD_2026 (mốc 15/08/2026)", "100,00%", "83,33%", "90,91%", "5 / 0 / 1 / 0"],
            ["6 HĐ đối chứng cặp (PEN/PROB/TERM)", "75,00%", "100,00%", "85,71%", "3 / 1 / 0 / 2"],
        ],
        [3.15, 0.95, 0.95, 0.95, 1.15],
        font_size=9.8,
        highlight_rows={0, 1, 3},
    )

    # Right: Honest error analysis card
    add_card(s8, 7.98, 2.74, 4.8, 3.9, fill=WHITE, border=CARD_BD, accent_top=BROWN)
    add_text(s8, 8.24, 2.96, 4.3, 0.34, "Phân tích minh bạch 3 ca lệch thực tế", 13.5, bold=True, color=DARK)
    add_bullets(s8, 8.24, 3.4, 4.3, 3.1, [
        ("1 FP ở HĐ 2019 (lương 4,3tr Vùng I):", "NĐ 157/2018 yêu cầu cộng +7% cho LĐ đã đào tạo đại học (= 4,47tr) → AI thực tế bắt chặt và đúng luật hơn đáp án phổ thông 4,18tr!"),
        ("1 FN ở HĐ 2026 (thử việc 60 ngày · 75%):", "Điều khoản ghép vế hợp lệ (60 ngày) + vế vi phạm (75%) khiến hệ thống hạ về 'Cần kiểm chứng' thay vì gán nhãn chính thức."),
        ("1 FP ở TERM-02 (cặp đối chứng 5/6):", "PEN-01/02, PROB-01/02, TERM-01 đạt 100%; duy nhất TERM-02 (30 ngày) bị cảnh báo thừa."),
    ], size=10.3, space_after=8)

    # =========================================================================
    # SLIDE 9 · GIAO DIỆN MỚI & TRIỂN KHAI TRỰC TUYẾN AZURE 24/7
    # =========================================================================
    s9 = new_slide(prs, "SẢN PHẨM HOÀN THIỆN · LIVE DEPLOYMENT", "Trải Nghiệm Giao Diện Tối Giản & Triển Khai Trực Tuyến Trên Azure", 9, "Sản phẩm thật")

    # Left: UX improvements card
    add_card(s9, 0.55, 1.32, 6.0, 5.35, fill=WHITE, border=CARD_BD, accent_top=BROWN)
    add_text(s9, 0.85, 1.56, 5.4, 0.36, "Nâng cấp Giao diện & Báo cáo hướng người dùng", 14.5, bold=True, color=DARK)
    add_pill(s9, 0.85, 2.02, 5.4, 0.5, "162 / 162 test Frontend PASS · 0 popup thô của trình duyệt", fill=WARM_BG, border=WARM_BD, color=BROWN, size=11)
    add_bullets(s9, 0.85, 2.72, 5.4, 3.75, [
        ("Thanh khung pháp lý 1 dòng + trượt mượt:", "Hiển thị ngay mốc ngày đối chiếu, số văn bản đã hết hạn; bấm mở ra chỉ liệt kê các thay đổi ảnh hưởng trực tiếp tới hợp đồng đang xét."),
        ("Đối chiếu luật hiện hành trong 1 bấm:", "Nút 'So sánh luật hiện hành ⇄' chạy lại theo mốc 2026 kèm hộp thoại xác nhận thiết kế riêng trong ứng dụng (thay thế hoàn toàn window.confirm)."),
        ("Không gian đọc điều khoản rộng rãi:", "Bố cục 2 cột thoáng, tô sáng nguyên văn khớp tọa độ 100%, bấm từng căn cứ mở toàn văn luật đối chiếu."),
        ("Xuất báo cáo DOCX & PDF hoàn chỉnh:", "Đóng gói đủ ngữ cảnh pháp lý, văn bản thay thế, mức rủi ro, căn cứ và gợi ý sửa — không còn mã kỹ thuật hay thuật ngữ nội bộ."),
    ], size=11.0, space_after=9)

    # Right: Azure deployment card
    add_card(s9, 6.85, 1.32, 5.93, 5.35, fill=WHITE, border=GREEN_BD, accent_top=GREEN)
    add_text(s9, 7.15, 1.56, 5.35, 0.36, "Triển khai trực tuyến 24/7 (Azure VM + Docker)", 14.5, bold=True, color=DARK)
    add_pill(
        s9, 7.15, 2.02, 5.35, 0.58,
        "https://acra-nhom6.eastasia.cloudapp.azure.com\nHTTPS Let's Encrypt tự động · Sẵn sàng cho thầy test trực tiếp",
        fill=GREEN_BG, border=GREEN_BD, color=GREEN, size=10.8,
    )
    add_bullets(s9, 7.15, 2.78, 5.35, 3.7, [
        ("Hạ tầng đơn giản, tự chủ:", "1 container Docker gom cả Frontend build tĩnh + Backend FastAPI + SQLite 7.576 vector + ONNX Vietnamese_Embedding (2,26 GB, kiểm tra SHA-256)."),
        ("Reverse Proxy HTTPS tự động:", "Caddy tự cấp & gia hạn chứng chỉ SSL miễn phí cho tên miền Azure East Asia, phản hồi nhanh từ Việt Nam."),
        ("Bộ 3 hợp đồng mẫu gửi kèm để kiểm chứng:", "• 01_HDLD_2019 (BLLĐ 2012 vs hiện hành 2026)\n• 02_HDLD_2024 (giao thời vắt qua mốc 2025 & 2026)\n• 03_HDLD_2026 (LĐ nước ngoài, Thuế TNCN, Công đoàn, BVDLCN)"),
    ], size=10.8, space_after=9)

    # =========================================================================
    # SLIDE 10 · TỔNG KẾT, GIỚI HẠN MINH BẠCH & HƯỚNG PHÁT TRIỂN
    # =========================================================================
    s10 = new_slide(prs, "TỔNG KẾT · MINH BẠCH & LỘ TRÌNH", "Tổng Kết Thành Quả, Giới Hạn Thực Tế & Hướng Mở Rộng", 10, "Kết thúc")

    # Top row: 2 side-by-side cards
    add_card(s10, 0.55, 1.32, 5.95, 3.78, fill=WHITE, border=GREEN_BD, accent_top=GREEN)
    add_text(s10, 0.85, 1.56, 5.35, 0.34, "Những điểm đã hoàn thiện vững chắc", 14.5, bold=True, color=DARK)
    add_bullets(s10, 0.85, 2.02, 5.35, 2.9, [
        ("Giải quyết triệt để góp ý về dữ liệu:", "Từ 9 văn bản / 380 mục → 53 văn bản / 7.576 điều khoản nguyên văn (2018–2026), phủ đa thời kỳ & 6 nhóm LĐ đặc thù."),
        ("Chứng minh mở rộng không tụt chất lượng:", "Dev50 đạt 92% Exact / 100% Article Hit@8; 50/50 ca đa thời kỳ; Live LLM End-to-End đạt 91,89% F1 và 0% rò luật sai thời kỳ."),
        ("Kiến trúc sạch & Sản phẩm chạy thật:", "Kế thừa trọn vẹn base an toàn của nhóm, bổ sung pipeline nạp tăng dần (DE) và triển khai web HTTPS 24/7 trên Azure."),
    ], size=11.2, space_after=9)

    add_card(s10, 6.82, 1.32, 5.95, 3.78, fill=WHITE, border=CARD_BD, accent_top=BROWN)
    add_text(s10, 7.12, 1.56, 5.35, 0.34, "Giới hạn minh bạch & Hướng phát triển", 14.5, bold=True, color=DARK)
    add_bullets(s10, 7.12, 2.02, 5.35, 2.9, [
        ("Chưa bật OCR cho PDF quét ảnh:", "Chủ động chặn để tránh rủi ro OCR đọc sai con số pháp lý; hướng mở rộng sẽ thêm bước OCR kèm xác nhận lại bởi người dùng."),
        ("Phạm vi văn bản địa phương & án lệ:", "Hiện phủ khung luật trung ương (53 văn bản); chưa tự động crawl Công Báo định kỳ khi có nghị định mới năm 2027+."),
        ("Mở rộng quy mô doanh nghiệp:", "Chuyển lưu phiên từ RAM đơn tiến trình sang Redis/TTL mã hóa và đánh giá thêm rủi ro do 'thiếu hẳn điều khoản bắt buộc'."),
    ], size=11.2, space_after=9)

    # Bottom thank-you / CTA banner
    add_card(s10, 0.55, 5.38, 12.23, 1.32, fill=DARK, border=DARK, radius=0.1)
    add_text(s10, 0.9, 5.56, 7.5, 0.42, "Cảm ơn Thầy đã lắng nghe & góp ý!", 20, bold=True, color=WHITE)
    add_text(
        s10, 0.9, 6.02, 7.5, 0.48,
        "Mời Thầy trải nghiệm trực tiếp hệ thống đa thời kỳ 2018–2026 và 3 hợp đồng mẫu kiểm chứng.",
        11.5, color=RGBColor(0xD4, 0xDF, 0xE3),
    )
    add_pill(
        s10, 8.35, 5.66, 4.15, 0.72,
        "Trải nghiệm trực tiếp 24/7:\nhttps://acra-nhom6.eastasia.cloudapp.azure.com",
        fill=WARM_BG, border=WARM_BD, color=BROWN, size=10.5, align=PP_ALIGN.CENTER,
    )

    OUT_PPTX.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PPTX))
    print(f"Saved 10-slide Figma-styled deck -> {OUT_PPTX} ({OUT_PPTX.stat().st_size:,} bytes)")
    return OUT_PPTX


if __name__ == "__main__":
    build_deck()
