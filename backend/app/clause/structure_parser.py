"""Nhận diện heading/list marker cấu trúc trong masked_text (TDD §11.2, C-02).

Thay `document_router` + `CLAUSE_PATTERN` cũ (`utils/text_processing.py`): không còn "router"
chọn Pipeline A/B theo tỉ lệ heading. Luôn chạy parser; không có heading đáng tin cậy thì
`segmenter` rơi về fallback paragraph (§11.3).

6 pattern (mỗi pattern neo ở đầu dòng):
  1. article   `Điều 5. Tiêu đề`
  2. decimal   `5.1 ...`, `5.1.2 ...` (sâu tối đa 4 cấp)
  3. numbered  `1. ...` / `1) ...`
  4. roman     `I. ...`, `ii) ...` (SRS OI-11: numeral La Mã hợp lệ, không phân biệt hoa/thường)
  5. lettered  `a) ...` / `a. ...`
  6. dash      `- ...`, `– ...`, `— ...`, `• ...`
  7. plus      `+ ...` — cấp CON riêng (thường nằm dưới `- ...`), CHỈ khi bật `allow_plus`
               (rules_v1.2+, D1/D2 Dev 09/11). Sửa OI-11 §2: `+` không gộp chung nhóm với `-`.

Roman vs lettered: numeral nhiều ký tự (`II`, `iv`) luôn là roman. Một ký tự trùng chữ cái
(`I`, `V`, `X`, `L`, `C`, `D`, `M` và dạng thường) mặc định là lettered như trước; chỉ thành roman
khi nối chuỗi La Mã (mục roman ngay trước có giá trị liền kề, hoặc là `I`/`i` mà phía sau có
`II`/`ii` cùng kiểu chữ) và không phải chữ cái kế tiếp của danh sách lettered ngay trước
(`h) i)`). Vì vậy `a) b) c)` vẫn là lettered, `I. II. III.` là roman.

Hàm thuần: không đụng I/O, không import api/session. Offset = Unicode code point trên
masked_text (cùng độ dài canonical_text, INV-01).

Quy tắc độ tin cậy (TDD §11.2: "chỉ thành clause riêng khi rule list đủ tin cậy"):
  - article, decimal: luôn tin cậy (trừ dạng số có dấu phân cách hàng nghìn: `2.000.000 đồng`).
  - numbered, lettered, roman, dash, plus: chỉ giữ khi nhóm anh em cùng cha có >= 2 mục; riêng
    numbered / lettered / roman còn phải đánh số liên tiếp (1,2,3 / a,b,c / I,II,III) và bắt đầu
    từ mục đầu (1 / a / I). Quy tắc này KHÔNG nới lỏng khi thêm roman và plus (OI-11 §4): nhóm đứt
    chuỗi hoặc thiếu marker bị bỏ — đây là giới hạn đã biết, không phải cấu trúc đã khôi phục.
    Mục lẻ loi nằm lại trong clause hiện tại, không tạo ranh giới.
  - Heading có `start` rơi vào trong placeholder PII (`boundary_guard` = False) bị BỎ (TDD §10.3,
    chọn "bỏ match" thay vì dời để không tạo clause rỗng).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Callable, Optional

# v2 = v1.1 (Data Lead: `DIEU` ASCII, gạch dài —, `+` opt-in) + roman (SRS OI-11). `+` là kind PLUS riêng.
STRUCTURE_PARSER_VERSION = "structure_parser_v2"

# ---- 5 pattern (TDD §11.2). Chạy theo từng dòng; group "body" là phần sau marker. ----
_ARTICLE = re.compile(r"^[ \t]*(?:Điều|DIEU)[ \t]+(?P<num>\d+[A-Za-z]?)[ \t]*[.:\-]?[ \t]*(?P<body>.*)$", re.I)
_DECIMAL = re.compile(r"^[ \t]*(?P<num>\d+(?:\.\d+){1,3})[ \t]*[.)\-]?[ \t]+(?P<body>\S.*)$")
_NUMBERED = re.compile(r"^[ \t]*(?P<num>\d{1,3})[.)][ \t]+(?P<body>\S.*)$")
_ROMAN = re.compile(r"^[ \t]*(?P<num>[IVXLCDM]{1,15}|[ivxlcdm]{1,15})[.)][ \t]+(?P<body>\S.*)$")
_LETTERED = re.compile(r"^[ \t]*(?P<num>[a-zA-ZđĐ])[.)][ \t]+(?P<body>\S.*)$")
_DASH = re.compile(r"^[ \t]*[-–—•][ \t]+(?P<body>\S.*)$")
_PLUS = re.compile(r"^[ \t]*\+[ \t]+(?P<body>\S.*)$")
_ROMAN_VALID = re.compile(r"^M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$")
_ROMAN_VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}

ARTICLE, DECIMAL, NUMBERED, LETTERED, DASH, PLUS = "article", "decimal", "numbered", "lettered", "dash", "plus"
ROMAN = "roman"
_WEAK_KINDS = (NUMBERED, LETTERED, ROMAN, DASH, PLUS)
_AMBIGUOUS = "roman_or_letter"  # nội bộ: một ký tự vừa là chữ cái vừa là numeral La Mã

# Chữ cái liệt kê tiếng Việt (có đ giữa d và e) và dạng ASCII — chấp nhận cả hai cách đánh.
_ALPHA_VN = "abcdđeghiklmnopqrstuvxy"
_ALPHA_ASCII = "abcdefghijklmnopqrstuvwxyz"


@dataclass(frozen=True)
class HeadingMark:
    """Một marker cấu trúc được chấp nhận. `start` = vị trí ký tự đầu tiên (không phải khoảng
    trắng) của dòng chứa marker, tính trên masked_text."""

    start: int
    kind: str  # ARTICLE | DECIMAL | NUMBERED | ROMAN | LETTERED | DASH
    number: Optional[str]  # "5", "5.1", "1", "IV", "a"; None với dash
    level: int  # 1 = cấp cao nhất
    parent_index: Optional[int]  # chỉ số của mark cha trong danh sách kết quả; None nếu gốc


def _line_start_iter(text: str):
    """Yield (offset_đầu_dòng, nội_dung_dòng) không gồm '\\n'."""
    pos = 0
    for line in text.split("\n"):
        yield pos, line
        pos += len(line) + 1


def _is_thousands_number(num: str) -> bool:
    """`2.000.000`, `1.500`: mọi nhóm sau dấu chấm đầu gồm đúng 3 chữ số → là số tiền, không phải
    số điều khoản. (`5.100` cũng bị loại: chấp nhận đánh đổi, khoản đánh số 3 chữ số là hiếm.)"""
    groups = num.split(".")
    return all(len(g) == 3 and g.isdigit() for g in groups[1:])


def roman_value(num: str) -> Optional[int]:
    """Giá trị của numeral La Mã hợp lệ (hoa hoặc thường, không trộn); None nếu không hợp lệ."""
    if not num or not (num.isupper() or num.islower()):
        return None
    upper = num.upper()
    if not _ROMAN_VALID.match(upper):
        return None
    total = 0
    for i, ch in enumerate(upper):
        value = _ROMAN_VALUES[ch]
        nxt = _ROMAN_VALUES[upper[i + 1]] if i + 1 < len(upper) else 0
        total += -value if value < nxt else value
    return total


def _resolve_ambiguous(
    out: list[tuple[int, str, Optional[str], int]], *, allow_list_resets: bool,
) -> None:
    """Quyết định roman/lettered cho marker một ký tự (xem docstring module)."""
    context_kinds = (ROMAN, LETTERED, ARTICLE) if allow_list_resets else (ROMAN, LETTERED)
    for idx, (start, kind, num, depth) in enumerate(out):
        if kind != _AMBIGUOUS:
            continue
        value = roman_value(num)
        prev = next((c for c in reversed(out[:idx]) if c[1] in context_kinds), None)
        is_roman = False
        if prev is not None and prev[1] == LETTERED and _letter_follows(prev[2], num):
            is_roman = False  # `h) i)`: chữ cái tiếp theo của danh sách lettered
        elif allow_list_resets and value == 1 and prev is not None and prev[1] == ROMAN:
            # Keep the restart in the roman group. Run validation drops a lone I
            # without invalidating the preceding complete run.
            is_roman = True
        elif prev is not None and prev[1] == ROMAN and prev[2].isupper() == num.isupper():
            # In opt-in mode, validate a gap as part of the whole run.
            is_roman = allow_list_resets or value == roman_value(prev[2]) + 1
        elif value == 1:
            for _, next_kind, next_num, _ in out[idx + 1:]:
                if allow_list_resets and next_kind == ARTICLE:
                    break
                if next_kind == ROMAN and roman_value(next_num) == 2 and next_num.isupper() == num.isupper():
                    is_roman = True
                    break
        out[idx] = (start, ROMAN if is_roman else LETTERED, num, depth)


def _candidates(text: str, allow_plus: bool = False) -> list[tuple[int, str, Optional[str], int]]:
    """Mọi dòng khớp 1 trong 7 pattern: (start, kind, number, decimal_depth); `+` chỉ khi allow_plus."""
    out: list[tuple[int, str, Optional[str], int]] = []
    for line_start, line in _line_start_iter(text):
        stripped = line.lstrip(" \t")
        if not stripped:
            continue
        start = line_start + (len(line) - len(stripped))
        m = _ARTICLE.match(line)
        if m:
            out.append((start, ARTICLE, m.group("num"), 0))
            continue
        m = _DECIMAL.match(line)
        if m:
            num = m.group("num")
            if not _is_thousands_number(num):
                out.append((start, DECIMAL, num, num.count(".")))
                continue
        m = _NUMBERED.match(line)
        if m:
            out.append((start, NUMBERED, m.group("num"), 0))
            continue
        m = _ROMAN.match(line)
        if m and roman_value(m.group("num")) is not None:
            num = m.group("num")
            out.append((start, ROMAN if len(num) > 1 else _AMBIGUOUS, num, 0))
            continue
        m = _LETTERED.match(line)
        if m:
            out.append((start, LETTERED, m.group("num"), 0))
            continue
        if _DASH.match(line):
            out.append((start, DASH, None, 0))
            continue
        if allow_plus and _PLUS.match(line):
            out.append((start, PLUS, None, 0))
    return out


def _style_key(kind: str, depth: int) -> str:
    return f"{kind}{depth}" if kind == DECIMAL else kind


def _assign_levels(
    cands: list[tuple[int, str, Optional[str], int]],
) -> list[tuple[int, Optional[int]]]:
    """Gán (level, parent_index) bằng stack theo "kiểu" marker.

    - Article luôn reset stack (level 1).
    - Marker có kiểu đã nằm trong stack ⇒ anh em của nó: pop về đó, cùng level, cùng cha.
    - Kiểu mới ⇒ con của đỉnh stack (level = đỉnh + 1). Stack rỗng ⇒ level 1.
    """
    stack: list[tuple[str, int, int]] = []  # (style, level, index)
    result: list[tuple[int, Optional[int]]] = []
    for idx, (_, kind, _, depth) in enumerate(cands):
        key = _style_key(kind, depth)
        if kind == ARTICLE:
            stack.clear()
        else:
            for pos in range(len(stack) - 1, -1, -1):
                if stack[pos][0] == key:
                    del stack[pos:]
                    break
        if stack:
            level, parent = stack[-1][1] + 1, stack[-1][2]
        else:
            level, parent = 1, None
        stack.append((key, level, idx))
        result.append((level, parent))
    return result


def _letter_follows(prev: str, cur: str) -> bool:
    p, c = prev.lower(), cur.lower()
    return any(
        alpha.find(p) >= 0 and alpha.find(c) == alpha.find(p) + 1
        for alpha in (_ALPHA_VN, _ALPHA_ASCII)
    )


def _sequence_ok(kind: str, numbers: list[Optional[str]]) -> bool:
    """numbered: 1,2,3...; roman: I,II,III...; lettered: a,b,c...; dash/plus: không có thứ tự."""
    if kind in (DASH, PLUS):
        return True
    if kind == ROMAN:
        values = [roman_value(n) for n in numbers if n is not None]
        return values[0] == 1 and all(b == a + 1 for a, b in zip(values, values[1:]))
    if kind == NUMBERED:
        nums = [int(n) for n in numbers if n is not None]
        return nums[0] == 1 and all(b == a + 1 for a, b in zip(nums, nums[1:]))
    letters = [n for n in numbers if n is not None]
    pairs = zip(letters, letters[1:])
    return letters[0].lower() == "a" and all(_letter_follows(a, b) for a, b in pairs)


def _is_run_start(kind: str, num: Optional[str]) -> bool:
    if num is None:
        return False
    if kind == NUMBERED:
        return int(num) == 1
    if kind == LETTERED:
        return num.lower() == "a"
    if kind == ROMAN:
        return roman_value(num) == 1
    return False


def _split_member_runs(
    kind: str,
    members: list[int],
    cands: list[tuple[int, str, Optional[str], int]],
) -> list[list[int]]:
    if kind not in (NUMBERED, LETTERED, ROMAN):
        return [members]
    runs: list[list[int]] = []
    current: list[int] = []
    for pos, idx in enumerate(members):
        if pos > 0 and _is_run_start(kind, cands[idx][2]):
            runs.append(current)
            current = [idx]
        else:
            current.append(idx)
    if current:
        runs.append(current)
    return runs


def ordinal_key(value: str) -> str:
    """Compare printed ordinals without padding. Never rewrite the document or its offsets."""
    digits = "".join(str(unicodedata.decimal(ch)) if ch.isdecimal() else ch for ch in value.lower())
    return re.sub(r"(?<!\d)0+(?=\d)", "", digits)


def complete_number_runs(numbers: list[int]) -> bool:
    """Keep all printed ordinals only when every run progresses from 1 to at least 2."""
    previous = 0
    for number in numbers:
        if number == 1 and previous > 1:
            previous = 0
        if number <= 0 or number not in (previous, previous + 1):
            return False
        previous = number
    return previous >= 2


def _parallel_numbered_lines(text: str, cands, members: list[int]) -> bool:
    """An incomplete sequence needs independent layout and sentence evidence."""
    if len(members) < 2:
        return False
    layout = None
    for i in members:
        start, _, number, _ = cands[i]
        if not number or int(number) == 0:
            return False
        line_start = text.rfind("\n", 0, start) + 1
        end = text.find("\n", start)
        line = text[start:end if end >= 0 else len(text)]
        match = _NUMBERED.fullmatch(line)
        if not match:
            return False
        style = (text[line_start:start], line[len(number)])
        if layout is not None and style != layout:
            return False
        layout = style
        body = match["body"].rstrip()
        words = body.split(maxsplit=4)
        if not body[0].isupper() or len(words) < 3 or words[0].casefold() in {"vnd", "vnđ", "usd", "đồng", "triệu", "tỷ"}:
            return False
        if body[-1] not in ".;:!?":
            # Lines without terminal punctuation need a clear predicate, not just a short label.
            if len(words) < 5 or not re.search(r"\s(?:phải|được|có nghĩa vụ|có quyền|là|bằng)\s", body):
                return False
    return True


def _drop_unreliable(cands, assigned, *, allow_list_resets: bool = False, allow_repeated_numbers: bool = False,
                     irregular_text: str | None = None, letter_text: str | None = None) -> set[int]:
    """Chỉ số các marker yếu thuộc nhóm không đủ tin cậy (<2 mục hoặc sai thứ tự)."""
    groups: dict[tuple[str, Optional[int]], list[int]] = {}
    for idx, ((_, kind, _, _), (_, parent)) in enumerate(zip(cands, assigned)):
        if kind in _WEAK_KINDS:
            groups.setdefault((kind, parent), []).append(idx)
    bad: set[int] = set()
    for (kind, _parent), members in groups.items():
        if kind == LETTERED and letter_text is not None and _parent is not None and cands[_parent][1] == ARTICLE:
            # Unlike general list resets, never salvage a partial group or a lone marker.
            runs = _split_member_runs(kind, members, cands)
            if len(runs) > 1 and all(
                len(run) >= 2 and _sequence_ok(kind, [cands[i][2] for i in run])
                for run in runs
            ):
                styles = {(letter_text[cands[i][0] + 1], cands[i][2].isupper()) for i in members}
                if len(styles) == 1:
                    continue
        if kind == NUMBERED and _parent is not None and cands[_parent][1] == ARTICLE:
            if allow_repeated_numbers and complete_number_runs([int(cands[i][2]) for i in members]):
                continue
            if irregular_text is not None and _parallel_numbered_lines(irregular_text, cands, members):
                continue
        if not allow_list_resets:
            if len(members) < 2 or not _sequence_ok(kind, [cands[i][2] for i in members]):
                bad.update(members)
            continue
        for run in _split_member_runs(kind, members, cands):
            if len(run) < 2 or not _sequence_ok(kind, [cands[i][2] for i in run]):
                bad.update(run)
    return bad


def parse_structure(
    masked_text: str, boundary_guard: Callable[[int], bool] = lambda pos: True, *,
    allow_plus: bool = False, allowed_plus_positions: set[int] | None = None,
    allow_list_resets: bool = False,
    allow_repeated_numbers: bool = False,
    allow_irregular_numbers: bool = False,
    allow_letter_restarts: bool = False,
) -> list[HeadingMark]:
    """Trả danh sách `HeadingMark` đã chấp nhận, sắp theo `start` tăng dần.

    `boundary_guard(pos)` (xem `app.privacy.masker.boundary_guard`) phải trả False nếu `pos` nằm
    chặt bên trong một placeholder PII; marker đó bị bỏ.
    `allow_plus` bật pattern `+` (segmenter bật qua `enable_plus_lists`, rules_v1.2+);
    `allowed_plus_positions` giới hạn các vị trí `+` được nhận (cổng khối cha ≥ 160 ký tự).
    `allow_list_resets` cho phép nhiều lượt đánh số liên tiếp cùng cha (vd. `a)..i)` rồi `a)..b)`).
    """
    candidates = _candidates(masked_text, allow_plus=allow_plus)
    if not allow_list_resets:
        _resolve_ambiguous(candidates, allow_list_resets=False)
    cands = [c for c in candidates
             if boundary_guard(c[0]) and (c[1] != PLUS or allowed_plus_positions is None
                                           or c[0] in allowed_plus_positions)]
    if allow_list_resets:
        _resolve_ambiguous(cands, allow_list_resets=True)

    # Repeated letter runs are a fallback for line-only bodies. In explicit
    # paragraph layouts a restart may belong to a different paragraph.
    letter_text = None
    if allow_letter_restarts:
        body = next((start for start, kind, _, _ in cands if kind == ARTICLE), None)
        if body is not None and not re.search(r"\n[ \t]*\n", masked_text[body:]):
            letter_text = masked_text

    # Lặp tới khi ổn định: bỏ nhóm yếu có thể làm đổi cha của các marker còn lại.
    for _ in range(len(cands) + 1):
        assigned = _assign_levels(cands)
        bad = _drop_unreliable(
            cands, assigned, allow_list_resets=allow_list_resets,
            allow_repeated_numbers=allow_repeated_numbers or allow_irregular_numbers,
            irregular_text=masked_text if allow_irregular_numbers else None,
            letter_text=letter_text,
        )
        if not bad:
            break
        cands = [c for i, c in enumerate(cands) if i not in bad]
    else:  # pragma: no cover — mỗi vòng bỏ ≥1 phần tử nên không thể tới đây
        assigned = _assign_levels(cands)

    return [
        HeadingMark(start=s, kind=k, number=n, level=lv, parent_index=p)
        for (s, k, n, _), (lv, p) in zip(cands, assigned)
    ]
