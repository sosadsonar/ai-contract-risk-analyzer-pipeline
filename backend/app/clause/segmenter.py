"""Clause segmentation v1 — luật + fallback paragraph (TDD §11, C-01 (a)).

Thay phần "cắt" của `clause_extraction_service.py` cũ (LLM cắt trên text chưa che + `_locate_span`):
segmentation là hàm THUẦN, local, chạy trên `masked_text`, KHÔNG gọi LLM, KHÔNG str.find.

Bất biến (AI_CONTEXT §3):
  INV-02  canonical_text[start_char:end_char] == original_text
  INV-03  các clause là partition KHÔNG chồng lấn; không ranh giới nào nằm trong placeholder PII;
          <= MAX_CLAUSES (150) clause, ngược lại ValidationReject("TOO_MANY_CLAUSES")
  INV-04  offset = Unicode code point (Python str index); canonical đã NFC,
          len(masked) == len(canonical)

"Partition" ở đây nghĩa là: các span sắp theo start, `end_i <= start_{i+1}`, mỗi span đã cắt bỏ
khoảng trắng đầu/cuối, và mọi ký tự khác khoảng trắng của văn bản đều thuộc đúng 1 clause
(không có "lỗ" chứa chữ). Khoảng trắng giữa hai clause không thuộc clause nào.

Quy tắc (TDD §11.2–11.3):
  - Mọi heading được chấp nhận (`structure_parser`) kết thúc clause trước đó, dù là cha hay con.
    Vì vậy clause "Điều 5" chỉ gồm tiêu đề + lời dẫn trước `5.1`.
  - Phần trước heading đầu tiên (quốc hiệu, thông tin các bên...) và toàn bộ văn bản nếu không có
    heading: tách theo paragraph. Paragraph < SHORT_PARAGRAPH_CHARS được gộp vào paragraph kế bên.
    Không tách giữa một dòng khi không có marker.
  - Clause > LONG_CLAUSE_CHARS giữ nguyên, ghi warning (không tách ngữ nghĩa bằng LLM).

`structure.parent_clause_id` lấy từ `structure_parser` (cha nằm trước con). Heading bị bỏ do nằm
trong placeholder không làm mất cha: cha là mark được chấp nhận gần nhất theo stack.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from app.clause.structure_parser import ARTICLE, DASH, LETTERED, HeadingMark, parse_structure
from app.domain.errors import ValidationReject
from app.privacy.pii_types import PiiSpan

SEGMENTATION_VERSION = "rules_v1.1"
PLUS_SEGMENTATION_VERSION = "rules_v1.2"
BLANK_PARAGRAPH_SEGMENTATION_VERSION = "rules_v1.5"
REPEATED_NUMBER_VERSION = "rules_v1.6_dev"
ARTICLE_FIELDS_VERSION = "rules_v1.12_dev"
LIST_PROSE_VERSION = "rules_v1.10_dev"
ARTICLE_BODY_VERSION = "rules_v1.9_dev"
LETTER_RESTART_VERSION = "rules_v1.8_dev"
IRREGULAR_NUMBER_VERSION = "rules_v1.7_dev"
LIST_RESET_SEGMENTATION_VERSION = "rules_v1.4"
SEGMENTATION_SCHEMA_VERSION = "segmentation_v1"
OFFSET_UNIT = "unicode_code_point"

MAX_CLAUSES = 150  # SRS/TDD; cấu hình hóa ở core/config khi N4 dựng Settings
SHORT_PARAGRAPH_CHARS = 40  # TDD §11.3
LONG_CLAUSE_CHARS = 4000  # TDD §11.3

_BLANK_LINE = re.compile(r"\n[ \t]*\n")


def boundary_guard(pos: int, pii_spans: list[PiiSpan]) -> bool:
    """[TDD §10.3] False nếu start < pos < end của bất kỳ span PII (biên rơi vào trong placeholder).

    X-20 (N1, W4): cài đặt gốc nằm ở đây theo SKELETON §5.6. `app.privacy.masker` re-export lại
    để test/mã của N3 không phải đổi import. Hàm thuần, chỉ cần danh sách span viết tay để test.
    """
    return not any(span.start < pos < span.end for span in pii_spans)


def adjust_boundary(pos: int, pii_spans: list[PiiSpan]) -> int:
    """Dời biên ra đầu/cuối span nếu rơi vào trong placeholder (hòa thì về đầu)."""
    for span in pii_spans:
        if span.start < pos < span.end:
            return span.start if pos - span.start <= span.end - pos else span.end
    return pos


@dataclass(frozen=True)
class ClauseStructure:
    level: int
    number: Optional[str]
    parent_clause_id: Optional[str]


@dataclass(frozen=True)
class SegmentedClause:
    clause_id: str
    original_text: str
    start_char: int
    end_char: int
    structure: ClauseStructure


@dataclass(frozen=True)
class SegmentationResult:
    clauses: list[SegmentedClause]
    warnings: list[str] = field(default_factory=list)
    segmentation_version: str = SEGMENTATION_VERSION

    def to_dict(self) -> dict:
        """Dạng `segmentation_v1` (TDD §11.4)."""
        return {
            "schema_version": SEGMENTATION_SCHEMA_VERSION,
            "segmentation_version": self.segmentation_version,
            "offset_unit": OFFSET_UNIT,
            "clauses": [
                {
                    "clause_id": c.clause_id,
                    "original_text": c.original_text,
                    "start_char": c.start_char,
                    "end_char": c.end_char,
                    "structure": {
                        "level": c.structure.level,
                        "number": c.structure.number,
                        "parent_clause_id": c.structure.parent_clause_id,
                    },
                }
                for c in self.clauses
            ],
        }


# ---------------------------------------------------------------------------------------------
# Helpers trên khoảng [lo, hi) của masked_text
# ---------------------------------------------------------------------------------------------


def _trim(text: str, lo: int, hi: int) -> Optional[tuple[int, int]]:
    """Cắt khoảng trắng đầu/cuối; None nếu rỗng."""
    while lo < hi and text[lo].isspace():
        lo += 1
    while hi > lo and text[hi - 1].isspace():
        hi -= 1
    return (lo, hi) if lo < hi else None


def _paragraph_blocks(text: str, lo: int, hi: int) -> list[tuple[int, int]]:
    """Tách [lo,hi) thành khối paragraph (đã trim).

    Có dòng trống ⇒ tách theo dòng trống; không có ⇒ mỗi dòng không rỗng là một khối
    (không bao giờ cắt giữa một dòng).
    """
    region = text[lo:hi]
    spans: list[tuple[int, int]] = []
    if _BLANK_LINE.search(region):
        cursor = 0
        for m in _BLANK_LINE.finditer(region):
            spans.append((cursor, m.start()))
            cursor = m.end()
        spans.append((cursor, len(region)))
    else:
        cursor = 0
        for line in region.split("\n"):
            spans.append((cursor, cursor + len(line)))
            cursor += len(line) + 1
    out = []
    for a, b in spans:
        t = _trim(text, lo + a, lo + b)
        if t:
            out.append(t)
    return out


def _merge_short(text: str, blocks: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Gộp khối < SHORT_PARAGRAPH_CHARS vào khối kế tiếp (khối cuối: gộp vào khối trước).

    Gộp = span liền từ đầu khối trước tới cuối khối sau (gồm cả khoảng trắng ở giữa), vẫn là
    substring liền mạch nên INV-02 giữ nguyên.
    """
    merged: list[list[int]] = []
    carry: Optional[list[int]] = None
    for a, b in blocks:
        cur = [a, b]
        if carry is not None:
            cur = [carry[0], b]
            carry = None
        if cur[1] - cur[0] < SHORT_PARAGRAPH_CHARS:
            carry = cur
            continue
        merged.append(cur)
    if carry is not None:
        if merged:
            merged[-1][1] = carry[1]
        else:
            merged.append(carry)
    return [(a, b) for a, b in merged]


def _paragraph_clauses(text: str, lo: int, hi: int) -> list[tuple[int, int]]:
    return _merge_short(text, _paragraph_blocks(text, lo, hi))


def _signature_block(text: str, lo: int, hi: int) -> Optional[int]:
    """Recognize a final two-party signature block, without discarding its text."""
    lines = text[lo:hi].rsplit("\n", 2)
    if len(lines) != 3:
        return None
    before, heading, actions = lines
    if not before.strip() or not heading.isupper() or not re.search(r"\s{2,}", heading.strip()):
        return None
    parties = re.findall(r"\b(?:NGƯỜI (?:SỬ DỤNG )?LAO ĐỘNG|BÊN [AB])\b", heading)
    if len(set(parties)) < 2 or len(re.findall(r"(?i)\bký\b", actions)) < 2:
        return None
    return lo + len(before) + 1


def _article_fields(text: str, lo: int, hi: int, *, list_follows: bool) -> list[tuple[int, int]]:
    """Recognize a dense, uninterrupted run of labelled fields below an article."""
    lines = text[lo:hi].split("\n")
    if len(lines) < 3 or not re.match(r"(?i)^điều\s+\d+[.:]\s+\S", lines[0]):
        return []
    spans = []
    values = 0
    cursor = lo
    for i, line in enumerate(lines):
        end = cursor + len(line)
        span = _trim(text, cursor, end)
        if not span:
            return []
        if i:
            name, sep, value = line.strip().partition(":")
            if (not sep or not name or not name[0].isupper() or len(name) > 40
                    or re.search(r"(?i)\b(nếu|trừ|nhưng|không|phải|khi|với điều kiện)\b|[.;!?]", name)
                    or (name[-1].isdigit() and value[:1].isdigit())
                    or (not value.strip() and (i != len(lines) - 1 or not list_follows))):
                return []
            values += bool(value.strip())
        spans.append(span)
        cursor = end + 1
    return spans if values >= 2 else []



def _paired_fields(text: str, lo: int, hi: int) -> list[tuple[int, int]]:
    """Separate two labelled values within a bullet, preserving a wrapped sentence."""
    head, sep, tail = text[lo:hi].partition("\n")
    if not sep or "\n" in tail or not head.rstrip().endswith("."):
        return []
    for line in (head.lstrip(" -–—•\t"), tail.strip()):
        label, _, value = line.partition(":")
        if (not value.strip() or not label or not label[0].isupper()
                or not all(ch.isalpha() or ch.isspace() for ch in label)
                or len(label) > 40 or re.search(
                    r"(?i)\b(trừ|khi|nếu|nhưng|không|phải|với điều kiện|lưu ý|ví dụ)\b", label
                )):
            return []
    cut = lo + len(head)
    return [span for span in (_trim(text, lo, cut), _trim(text, cut + 1, hi)) if span]


def _list_prose(text: str, start: int, end: int) -> list[tuple[int, int]]:
    """Keep an isolated wrapped line attached. Split only a run of complete paragraphs."""
    first, *rest = text[start:end].split("\n")
    if not first.rstrip().endswith(".") or len(rest) < 2:
        return []
    cuts = [start]
    cursor = start + len(first) + 1
    for line in rest:
        value = line.strip()
        if (len(value) < 60 or not value[0].isupper() or not value.endswith(".")
                or re.match(r"(?i)(trừ|ngoại trừ|nếu|nhưng|tuy nhiên|với điều kiện|trong trường hợp)\b", value)):
            break
        cuts.append(cursor)
        cursor += len(line) + 1
    if len(cuts) < 3:
        return []
    cuts.append(end)
    return [span for a, b in zip(cuts, cuts[1:]) if (span := _trim(text, a, b))]


def _split_blank_line_tail(text: str, lo: int, hi: int, *, allow_single_line=False) -> list[tuple[int, int]]:
    """Split a marked clause only before a substantial independent blank-line paragraph.

    Blank-line paragraphs require a complete first sentence of at least 60 characters.
    The caller may additionally enable consecutive complete lines under an article,
    only when the document body does not use explicit blank-paragraph separators.
    """
    cuts = [lo]
    if allow_single_line and not _BLANK_LINE.search(text, lo, hi):
        region = text[lo:hi]
        cursor = lo
        before = ""
        for line in region.split("\n"):
            after = line.strip()
            if (len(before) >= 60 and len(after) >= 60
                    and before[0].isupper() and after[0].isupper()
                    and before.endswith(".") and after.endswith(".")):
                cuts.append(cursor)
            before = after
            cursor += len(line) + 1
    for match in _BLANK_LINE.finditer(text, lo, hi):
        after = match.end()
        first_line = text[after:hi].split("\n", 1)[0].strip()
        if (len(first_line) >= 60 and first_line[0].isupper()
                and first_line.endswith(".") and not re.fullmatch(r"[.\s]+", first_line)):
            cuts.append(match.start())
    cuts.append(hi)
    return [span for a, b in zip(cuts, cuts[1:]) if (span := _trim(text, a, b))]


# ---------------------------------------------------------------------------------------------
# segment()
# ---------------------------------------------------------------------------------------------


def segment(
    canonical_text: str,
    masked_text: str,
    pii_spans: list[PiiSpan],
    *,
    max_clauses: int = MAX_CLAUSES,
    enable_plus_lists: bool = False,
    enable_blank_line_paragraphs: bool = False,
    enable_list_resets: bool = False,
    enable_repeated_numbers: bool = False,
    enable_irregular_numbers: bool = False,
    enable_letter_restarts: bool = False,
    enable_single_line_paragraphs: bool = True,
    enable_article_body: bool = False,
    enable_list_prose: bool = False,
    enable_article_fields: bool = False,
) -> SegmentationResult:
    """Cắt hợp đồng thành clause. Chạy trên `masked_text`, span tính trên `canonical_text`.

    `enable_plus_lists` chỉ dùng cho candidate D1 Dev; mặc định giữ rules_v1.1.

    Raises:
        ValueError: `len(masked_text) != len(canonical_text)` (vi phạm INV-01 từ bước che PII).
        ValidationReject("TOO_MANY_CLAUSES"): vượt `max_clauses`.
    """
    if len(masked_text) != len(canonical_text):
        raise ValueError("masked_text và canonical_text phải cùng độ dài (INV-01)")

    n = len(masked_text)
    guard = lambda pos: boundary_guard(pos, pii_spans)  # noqa: E731
    allowed_plus_positions = None
    if enable_plus_lists:
        baseline = segment(
            canonical_text, masked_text, pii_spans,
            max_clauses=max_clauses, enable_list_resets=enable_list_resets, enable_repeated_numbers=enable_repeated_numbers,
            enable_irregular_numbers=enable_irregular_numbers, enable_letter_restarts=enable_letter_restarts,
        )
        # The parent block is the unsplit rules_v1.1 segment on the same source.
        allowed_plus_positions = {
            c.start_char + match.start() + len(match.group()) - len(match.group().lstrip(" \t"))
            for c in baseline.clauses if c.end_char - c.start_char >= 160
            for match in re.finditer(r"(?m)^[ \t]*\+[ \t]+\S", masked_text[c.start_char:c.end_char])
        }
    marks: list[HeadingMark] = parse_structure(
        masked_text, guard, allow_plus=enable_plus_lists,
        allowed_plus_positions=allowed_plus_positions,
        allow_list_resets=enable_list_resets, allow_repeated_numbers=enable_repeated_numbers,
        allow_irregular_numbers=enable_irregular_numbers, allow_letter_restarts=enable_letter_restarts)

    # (start, end, mark_index | None): None = vùng paragraph không thuộc heading nào.
    pieces: list[tuple[int, int, Optional[int]]] = []

    first = marks[0].start if marks else n
    for a, b in _paragraph_clauses(masked_text, 0, first):
        pieces.append((a, b, None))

    for i, mark in enumerate(marks):
        nxt = marks[i + 1].start if i + 1 < len(marks) else n
        t = _trim(masked_text, mark.start, nxt)
        if t:  # luôn có (mark.start trỏ vào ký tự không phải khoảng trắng) — phòng thủ
            pieces.append((t[0], t[1], i))

    body_parents: dict[int, int] = {}
    if enable_blank_line_paragraphs:
        body_start = next((mark.start for mark in marks if mark.kind == ARTICLE), first)
        body_uses_lines = enable_single_line_paragraphs and not _BLANK_LINE.search(masked_text, body_start, n)
        split_pieces: list[tuple[int, int, Optional[int]]] = []
        for a, b, mi in pieces:
            if enable_article_fields and mi is not None and marks[mi].kind == DASH:
                pair = _paired_fields(masked_text, a, b)
                if pair:
                    split_pieces.append((*pair[0], mi))
                    body_parents[len(split_pieces)] = mi
                    split_pieces.append((*pair[1], None))
                    continue
            if (enable_list_prose and body_uses_lines and not enable_list_resets and mi is not None
                    and a >= body_start and marks[mi].kind in (DASH, LETTERED)):
                paragraphs = _list_prose(masked_text, a, b)
                if paragraphs:
                    split_pieces.append((*paragraphs[0], mi))
                    for span in paragraphs[1:]:
                        body_parents[len(split_pieces)] = mi
                        split_pieces.append((*span, None))
                    continue
            single = body_uses_lines and not enable_list_resets and mi is not None and marks[mi].kind == ARTICLE
            if enable_article_fields and single:
                list_follows = mi + 1 < len(marks) and marks[mi + 1].kind != ARTICLE
                fields = _article_fields(masked_text, a, b, list_follows=list_follows)
                if fields:
                    split_pieces.append((*fields[0], mi))
                    for span in fields[1:]:
                        body_parents[len(split_pieces)] = mi
                        split_pieces.append((*span, None))
                    continue
            spans = _split_blank_line_tail(masked_text, a, b, allow_single_line=single)
            for index, (start, end) in enumerate(spans):
                if enable_article_body and single and index == 0:
                    title, sep, tail = masked_text[start:end].partition("\n")
                    prose = tail.strip()
                    if (sep and "\n" not in tail and len(title) <= 100
                            and re.match(r"(?i)^điều\s+\d+[.:]\s+\w", title)
                            and not re.search(r"(?i)\b(không|chưa|sẽ|được|phải|yêu cầu|cấm|trừ|nếu|khi|cho phép)\b", title)
                            and len(prose) >= 60 and prose[0].isupper() and prose.endswith(".")):
                        cut = start + len(title)
                        left, right = _trim(masked_text, start, cut), _trim(masked_text, cut + 1, end)
                        if left and right:
                            split_pieces.append((*left, mi))
                            body_parents[len(split_pieces)] = mi
                            split_pieces.append((*right, None))
                            continue
                split_pieces.append((start, end, mi if index == 0 else None))
        if enable_article_fields and not enable_list_resets and split_pieces:
            a, b, mi = split_pieces[-1]
            cut = _signature_block(masked_text, a, b)
            if cut is not None:
                left, right = _trim(masked_text, a, cut), _trim(masked_text, cut, b)
                if left and right:
                    split_pieces[-1] = (*left, mi)
                    split_pieces.append((*right, None))
        pieces = split_pieces

    # Ranh giới an toàn với PII: placeholder không chứa khoảng trắng nên trim không cắt vào trong,
    # nhưng kiểm lại và nới ra mép span (không bao giờ thu hẹp để không mất chữ khỏi partition).
    fixed: list[tuple[int, int, Optional[int]]] = []
    for a, b, mi in pieces:
        for span in pii_spans:
            if span.start < b < span.end:
                b = span.end
            if span.start < a < span.end:
                a = span.start
        fixed.append((a, b, mi))
    pieces = fixed

    if len(pieces) > max_clauses:
        raise ValidationReject("TOO_MANY_CLAUSES", f"{len(pieces)} > {max_clauses}")

    # Gán id + cha. clause_id theo start_char tăng dần (pieces đã theo thứ tự văn bản).
    ids = [f"cl_{i + 1:04d}" for i in range(len(pieces))]
    mark_to_clause = {mi: ids[ci] for ci, (_, _, mi) in enumerate(pieces) if mi is not None}

    warnings: list[str] = []
    clauses: list[SegmentedClause] = []
    for ci, (a, b, mi) in enumerate(pieces):
        if ci in body_parents:
            parent_index = body_parents[ci]
            structure = ClauseStructure(level=marks[parent_index].level + 1, number=None,
                                        parent_clause_id=mark_to_clause[parent_index])
        elif mi is None:
            structure = ClauseStructure(level=1, number=None, parent_clause_id=None)
        else:
            mark = marks[mi]
            parent = (
                mark_to_clause.get(mark.parent_index) if mark.parent_index is not None else None
            )
            structure = ClauseStructure(
                level=mark.level, number=mark.number, parent_clause_id=parent
            )
        if b - a > LONG_CLAUSE_CHARS:
            warnings.append(f"{ids[ci]}: dài {b - a} > {LONG_CLAUSE_CHARS} ký tự (giữ nguyên)")
        clauses.append(
            SegmentedClause(
                clause_id=ids[ci],
                original_text=canonical_text[a:b],
                start_char=a,
                end_char=b,
                structure=structure,
            )
        )

    _assert_invariants(canonical_text, clauses, pii_spans)
    enable_list_prose = enable_list_prose and enable_blank_line_paragraphs and not enable_list_resets
    version = (
        ARTICLE_FIELDS_VERSION if enable_article_fields and enable_blank_line_paragraphs and not enable_list_resets
        else LIST_PROSE_VERSION if enable_list_prose
        else ARTICLE_BODY_VERSION if enable_article_body
        else LETTER_RESTART_VERSION if enable_letter_restarts
        else IRREGULAR_NUMBER_VERSION if enable_irregular_numbers
        else REPEATED_NUMBER_VERSION if enable_repeated_numbers
        else LIST_RESET_SEGMENTATION_VERSION if enable_list_resets
        else "rules_v1.3" if enable_blank_line_paragraphs and not enable_single_line_paragraphs
        else BLANK_PARAGRAPH_SEGMENTATION_VERSION if enable_blank_line_paragraphs
        else PLUS_SEGMENTATION_VERSION if enable_plus_lists
        else SEGMENTATION_VERSION
    )
    return SegmentationResult(clauses=clauses, warnings=warnings, segmentation_version=version)


def _assert_invariants(text: str, clauses: list[SegmentedClause], pii_spans: list[PiiSpan]) -> None:
    """Kiểm INV-02/03 trước khi trả ra; lỗi = bug của segmenter (không phải lỗi người dùng).

    Dùng `raise` thay `assert` để `python -O` không bỏ qua.
    """
    prev_end = 0
    for c in clauses:
        if text[c.start_char : c.end_char] != c.original_text:
            raise RuntimeError(f"INV-02: {c.clause_id} original_text lệch canonical")
        if c.start_char < prev_end or c.end_char <= c.start_char:
            raise RuntimeError(f"INV-03: {c.clause_id} chồng lấn hoặc rỗng")
        if not boundary_guard(c.start_char, pii_spans) or not boundary_guard(c.end_char, pii_spans):
            raise RuntimeError(f"INV-03: {c.clause_id} có ranh giới trong placeholder PII")
        prev_end = c.end_char
