"""Read text PDFs in human order; no PDF coordinates escape this module."""

import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from app.domain.errors import ValidationReject


@dataclass(frozen=True)
class _Line:
    x0: float
    y0: float
    x1: float
    y1: float
    text: str


def _table_lines(page) -> tuple[list[_Line], list[tuple[float, float, float, float]]]:
    rows: list[_Line] = []
    bounds: list[tuple[float, float, float, float]] = []
    for table in page.find_tables():
        cells = table.rows
        if len(cells) < 2 or table.col_count < 2:
            continue
        x0, y0, x1, y1 = table.bbox
        bounds.append(table.bbox)
        row_height = (y1 - y0) / len(cells)
        for index, cells_in_row in enumerate(cells):
            text = " | ".join(
                # Use the same text layer as the body. Table.extract() can
                # insert spaces inside Vietnamese words after accented glyphs.
                value for cell in cells_in_row.cells if cell is not None
                if (value := " ".join(page.get_textbox(cell).split()))
            )
            if text:
                rows.append(_Line(x0, y0 + index * row_height, x1,
                                  y0 + (index + 1) * row_height, text))
    return rows, bounds


def _page_lines(page) -> list[_Line]:
    tables, bounds = _table_lines(page)
    lines = []
    for block in page.get_text("dict", sort=False)["blocks"]:
        if "lines" not in block:
            continue
        for line in block["lines"]:
            text = "".join(span["text"] for span in line["spans"]).strip()
            if not text:
                continue
            x0, y0, x1, y1 = line["bbox"]
            if any(x0 >= tx0 - 4 and x1 <= tx1 + 4 and
                   y0 >= ty0 - 4 and y1 <= ty1 + 4 for tx0, ty0, tx1, ty1 in bounds):
                continue  # The flattened table rows replace the original cell text.
            lines.append(_Line(x0, y0, x1, y1, text))
    return lines + tables


def _normalized_line(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def _page_number(key: str, number: int, total: int) -> bool:
    if re.fullmatch(r"(?:trang\s*)?\d+", key):
        return True
    # Check both numbers so that a marginal date like 12/2026 survives.
    return bool(re.fullmatch(rf"(?:trang\s*)?0*{number}\s*/\s*0*{total}", key))


def _dominant_raster(page, width: float, height: float) -> bool:
    """Sweep clipped image rectangles, counting overlaps only once per strip."""
    threshold = width * height * 0.5
    events = []
    for image in page.get_image_info():
        x0, y0, x1, y1 = image["bbox"]
        x0, x1 = max(0, x0), min(width, x1)
        y0, y1 = max(0, y0), min(height, y1)
        if x1 <= x0 or y1 <= y0:
            continue
        if (x1 - x0) * (y1 - y0) >= threshold:
            return True
        events.extend(((x0, 1, y0, y1), (x1, -1, y0, y1)))

    active: Counter[tuple[float, float]] = Counter()
    previous_x = area = 0.0
    for x, change, y0, y1 in sorted(events):
        if x > previous_x:
            end = covered = 0.0
            for top, bottom in sorted(active):
                covered += max(0, bottom - max(top, end))
                end = max(end, bottom)
            area += (x - previous_x) * covered
            if area >= threshold:
                return True
            previous_x = x
        active[y0, y1] += change
        if not active[y0, y1]:
            del active[y0, y1]
    return False


def _heading_only(text: str) -> bool:
    # A short annex label alone does not make a scanned attachment readable.
    return bool(re.fullmatch(
        r"(?:annex|appendix|phụ lục)(?:\s+(?:số\s+)?(?:\d+|[a-z]|[ivxlcdm]+))?[:.]?",
        _normalized_line(text),
    ))


def _checked_page(page) -> tuple[float, float, list[_Line]]:
    # Text and image coordinates are relative to the unrotated page.
    width, height = page.cropbox.width, page.cropbox.height
    lines = _page_lines(page)
    body = [line for line in lines if line.y0 >= height * 0.1 and line.y1 <= height * 0.9]
    if all(_heading_only(line.text) for line in body) and _dominant_raster(page, width, height):
        raise ValidationReject("NO_EXTRACTABLE_TEXT")
    return width, height, lines


def _body_order(lines: list[_Line], width: float) -> list[_Line]:
    midpoint = width / 2
    left = [line for line in lines if line.x1 < midpoint - 8]
    right = [line for line in lines if line.x0 > midpoint + 8]
    if (len(left) < 2 or len(right) < 2 or
            max(line.x1 for line in left) + 16 >= min(line.x0 for line in right)):
        return sorted(lines, key=lambda line: (line.y0, line.x0))
    wide = [line for line in lines if line not in left and line not in right]
    first_y = min(line.y0 for line in left + right)
    last_y = max(line.y1 for line in left + right)
    top = sorted((line for line in wide if line.y0 < first_y), key=lambda line: (line.y0, line.x0))
    bottom = sorted((line for line in wide if line.y0 >= last_y), key=lambda line: (line.y0, line.x0))
    middle = sorted((line for line in wide if first_y <= line.y0 < last_y),
                    key=lambda line: (line.y0, line.x0))
    # Full-width lines in the middle separate sections; do not pull text across them.
    if middle:
        ordered = top[:]
        remaining = left + right
        for separator in middle:
            before = [line for line in remaining if line.y0 < separator.y0]
            ordered.extend(_body_order(before, width) if before else [])
            remaining = [line for line in remaining if line.y0 >= separator.y0]
            ordered.append(separator)
        return ordered + (_body_order(remaining, width) if remaining else []) + bottom
    return top + sorted(left, key=lambda line: (line.y0, line.x0)) + sorted(
        right, key=lambda line: (line.y0, line.x0)
    ) + bottom


def extract_pdf(path: Path | bytes, *, max_pages: int = 30) -> list[str]:
    """Return page texts, including empty pages; enforce page limit before extraction.

    `path` may be the upload bytes held in RAM (X-19: no temp file for session uploads)."""
    # PyMuPDF layout imports ONNX Runtime. Let application startup select CUDA/CPU first.
    import pymupdf as fitz

    try:
        document = (fitz.open(stream=bytes(path), filetype="pdf") if isinstance(path, (bytes, bytearray))
                    else fitz.open(path))
    except (fitz.FileDataError, fitz.EmptyFileError, ValueError, RuntimeError) as exc:
        raise ValidationReject("NO_EXTRACTABLE_TEXT") from exc
    try:
        if document.is_encrypted or document.page_count == 0:
            raise ValidationReject("NO_EXTRACTABLE_TEXT")
        if document.page_count > max_pages:
            raise ValidationReject("PDF_PAGE_LIMIT_EXCEEDED")
        pages = [_checked_page(page) for page in document]
    finally:
        document.close()

    frequency: Counter[str] = Counter()
    for _, height, lines in pages:
        margin = { _normalized_line(line.text) for line in lines
                  if line.y0 < height * 0.1 or line.y1 > height * 0.9 }
        frequency.update(margin)
    minimum_repeats = math.ceil(len(pages) * 0.6)
    output = []
    for number, (width, height, lines) in enumerate(pages, 1):
        body = []
        for line in lines:
            margin = line.y0 < height * 0.1 or line.y1 > height * 0.9
            key = _normalized_line(line.text)
            if margin and (_page_number(key, number, len(pages)) or
                           (len(pages) > 1 and frequency[key] >= minimum_repeats)):
                continue
            body.append(line)
        output.append("\n".join(line.text for line in _body_order(body, width)))
    return output
