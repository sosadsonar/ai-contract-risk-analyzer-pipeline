"""Fresh synthetic PDF cases for FR-05, FR-08 and FR-09. No external files or OCR."""

import unicodedata

import pymupdf as fitz
import pytest
from app.clause.segmenter import segment
from app.document.extractor import extract, extract_bytes
from app.domain.errors import ValidationReject
from app.privacy.masker import mask

_HEADER = "BẢN HỢP ĐỒNG LAO ĐỘNG"
_BODY = (
    "Điều 1. Địa điểm làm việc\nNgười lao động thực hiện công việc tại văn phòng của công ty.",
    "Điều 2. Thời giờ làm việc\nHai bên thống nhất làm việc từ thứ hai đến thứ sáu hằng tuần.",
    "Điều 3. Tiền lương\nCông ty thanh toán tiền lương vào ngày cuối cùng của tháng.",
)


def _write(page, x, y, text):
    page.insert_text((x, y), text, fontsize=11, fontname="Noto")


def _page(doc):
    page = doc.new_page(width=595, height=842)
    page.insert_font(fontname="Noto", fontbuffer=fitz.Font(script=0).buffer)
    return page


def _contract(footer="Trang {n} / 3", *, alternate_header=False):
    with fitz.open() as doc:
        for n, body in enumerate(_BODY, 1):
            page = _page(doc)
            form = "NFD" if n == 2 else "NFC"
            _write(page, 48, 30, unicodedata.normalize(form, _HEADER) if alternate_header else _HEADER)
            _write(page, 48, 125, unicodedata.normalize(form, body))
            _write(page, 280, 815, footer.format(n=n))
        return doc.tobytes(deflate=True)


def test_paginated_vietnamese_pdf_preserves_exact_nfc_spans(tmp_path):
    data = _contract()
    path = tmp_path / "synthetic.pdf"
    path.write_bytes(data)
    result = extract_bytes(data, "pdf")
    assert result == extract(path, "pdf")
    assert result.page_count == 3
    text = result.canonical_text
    assert text == "\n".join(_BODY)
    assert result.char_count == len(text)
    masked = mask(text)
    clauses = segment(text, masked.masked_text, masked.pii_spans).clauses
    assert [clause.original_text for clause in clauses] == list(_BODY)
    for clause in clauses:
        assert text[clause.start_char:clause.end_char] == clause.original_text


def test_repeated_headers_match_across_nfd_nfc():
    data = _contract(footer="Trang {n}", alternate_header=True)
    assert extract_bytes(data, "pdf").canonical_text == "\n".join(_BODY)


def _scan():
    with fitz.open() as doc:
        page = _page(doc)
        _write(page, 48, 125, _BODY[2])
        return page.get_pixmap().tobytes("png")


def _mixed(modes):
    image = _scan()
    with fitz.open() as doc:
        for n, mode in enumerate(modes, 1):
            page = _page(doc)
            if mode == "text":
                _write(page, 48, 125, "\n".join(_BODY[:2]))
            elif mode == "scan":
                page.insert_image(page.rect, stream=image)
            elif mode == "logo":
                page.insert_image(fitz.Rect(25, 10, 55, 55), stream=image)
            if len(modes) > 1:
                _write(page, 48, 30, _HEADER)
                _write(page, 280, 815, f"Trang {n}")
        return doc.tobytes(deflate=True)


@pytest.mark.parametrize("modes", [("scan",), ("text", "scan"), ("scan", "text")])
def test_scanned_page_rejected_even_alongside_readable_pages(modes):
    with pytest.raises(ValidationReject, match="NO_EXTRACTABLE_TEXT"):
        extract_bytes(_mixed(modes), "pdf")


@pytest.mark.parametrize("other", ["blank", "logo"])
def test_blank_page_or_small_decoration_does_not_invalidate_text(other):
    result = extract_bytes(_mixed(("text", other)), "pdf")
    assert result.page_count == 2
    assert result.canonical_text == "\n".join(_BODY[:2])


def test_vietnamese_table_and_non_page_fractions_preserved():
    with fitz.open() as doc:
        page = _page(doc)
        _write(page, 48, 30, "12/2026")
        _write(page, 48, 125, "\n".join(_BODY[:2]))
        for y in (240, 270, 300):
            page.draw_line((48, y), (493, y))
        for x in (48, 250, 493):
            page.draw_line((x, 240), (x, 300))
        for x, y, cell in ((60, 260, "Khoản"), (265, 260, "Mức"), (60, 290, "Phụ cấp"), (265, 290, "500.000 đồng")):
            _write(page, x, y, cell)
        _write(page, 48, 350, "Trang 1 / 1")
        result = extract_bytes(doc.tobytes(deflate=True), "pdf")
    assert result.canonical_text == "\n".join((
        "12/2026", *_BODY[:2], "Khoản | Mức", "Phụ cấp | 500.000 đồng", "Trang 1 / 1",
    ))


def test_readable_pdf_with_full_page_background_has_v2_metadata_and_preserves_dates():
    with fitz.open() as doc:
        page = _page(doc)
        background = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 595, 842), False)
        background.clear_with(245)
        page.insert_image(page.rect, pixmap=background)
        _write(page, 48, 30, "01/2026")
        _write(page, 48, 125, "\n".join(_BODY))
        _write(page, 280, 815, "01/01")
        result = extract_bytes(doc.tobytes(deflate=True), "pdf")
    assert result.extraction_version == "extract_pdf_v2"
    assert result.page_count == 1
    assert result.canonical_text == "\n".join(("01/2026", *_BODY))


def test_rotated_pdf_with_scan_and_live_marginal_text_rejected(tmp_path):
    path = tmp_path / "rotated-mixed.pdf"
    with fitz.open() as doc:
        page = _page(doc)
        _write(page, 48, 125, "\n".join(_BODY[:2]))
        page = _page(doc)
        page.insert_image(page.rect, stream=_scan())
        _write(page, 48, 30, "Phụ lục bổ sung")
        _write(page, 280, 815, "Trang 2/2")
        page.set_rotation(90)
        doc.save(path, deflate=True)
    with pytest.raises(ValidationReject, match="NO_EXTRACTABLE_TEXT"):
        extract(path, "pdf")


def _raster_annex(rectangles, overlay=""):
    with fitz.open() as doc:
        first = _page(doc)
        _write(first, 48, 125, "\n".join(_BODY[:2]))
        page = doc.new_page(width=600, height=900)
        page.insert_font(fontname="Noto", fontbuffer=fitz.Font(script=0).buffer)
        image = _scan()
        for rect in rectangles:
            page.insert_image(fitz.Rect(rect), stream=image, keep_proportion=False)
        if overlay:
            _write(page, 48, 140, overlay)
        return doc.tobytes(deflate=True)


@pytest.mark.parametrize(("rectangles", "overlay"), [
    ([(0, y, 600, y + 300) for y in (0, 300, 600)], ""),
    ([(0, 0, 600, 900)], "ANNEX"),
    ([(0, 0, 600, 900)], "Phụ lục số 01"),
], ids=["strips", "annex", "phu-luc"])
def test_incomplete_raster_annex_rejects_document(rectangles, overlay):
    data = _raster_annex(rectangles, overlay)
    with pytest.raises(ValidationReject, match="NO_EXTRACTABLE_TEXT"):
        extract_bytes(data, "pdf")


@pytest.mark.parametrize("rectangles", [
    [(0, 0, 600, 300), (0, 100, 600, 400)],  # Overlapping images cover only 4/9.
    [(-300, 0, 300, 450), (300, 0, 900, 300)],  # Off-page portions do not count.
    [(0, 0, 300, 400), (0, 0, 300, 400), (0, 0, 300, 400)],
    [],
], ids=["overlap", "clipped", "repeated", "separator"])
def test_raster_coverage_counts_only_visible_union(rectangles):
    result = extract_bytes(_raster_annex(rectangles), "pdf")
    assert result.page_count == 2
    assert result.canonical_text == "\n".join(_BODY[:2])


@pytest.mark.parametrize("overlay", ["ANNEX\n" + _BODY[2], "Phụ lục này có hiệu lực từ ngày ký."])
def test_live_annex_text_over_background_stays_readable(overlay):
    result = extract_bytes(_raster_annex([(0, 0, 600, 900)], overlay), "pdf")
    assert result.canonical_text == "\n".join((*_BODY[:2], overlay))
