"""Second topic in a local search for both normal hours and overtime.

The search result is context only. It cannot establish that a duty was breached.
"""
import re
from dataclasses import replace
from unicodedata import normalize

SCHEDULE_QUERY = "Thời giờ làm việc, thời giờ nghỉ ngơi trong hợp đồng lao động"


def _norm(text):
    return " ".join(normalize("NFC", text).casefold().split())


def schedule_topic(masked_text, labels):
    if list(labels) != ["WORKING_TIME"]:
        return False
    text = _norm(masked_text)
    if re.search(
        r"lương|trả công|phụ cấp|phạt|bắt buộc|đồng ý|ép buộc|chấm dứt|thôi việc|đơn phương|bồi thường|"
        r"đặc biệt|đặc thù|ngoài khơi|trên biển|hàng hải|hàng không|đường sắt|lái xe|hầm lò|"
        r"không (?:phải|được)|ban đêm|ngày lễ|nghỉ hằng tuần|nghỉ hàng tuần|\d\s*(?:h|:|giờ|phút|%)",
        text,
    ):
        return False
    return bool(re.search(r"\bthời (?:gian|giờ) làm việc(?:,| và|/| /)?\s*(?:tăng ca|làm thêm giờ)\b", text))


def include_schedule(pool, candidate, effective):
    """Keep four leading results. Never evict overtime or rest provisions to add context."""
    if not candidate or len(pool) != 8 or any(x.citation_id == candidate.citation_id for x in pool):
        return pool
    current = effective.get(candidate.citation_id)
    if not current or current.version != candidate.version or current.content != candidate.content:
        return pool
    if not re.fullmatch(r"(?:[a-zđ]\)\s*)?thời giờ làm việc, thời giờ nghỉ ngơi[.;]?", _norm(candidate.content)):
        return pool
    # Prefer an unrelated passage. Only if all are about time, consider a
    # sector-specific delegation without a concrete bound.
    delegation = None
    for i in range(len(pool) - 1, 4, -1):
        text = _norm(pool[i].content)
        if ("công việc có tính chất đặc biệt" in text and re.search(r"các bộ|bộ trưởng|chính phủ", text)
                and not re.search(r"làm thêm|không quá|ít nhất|tối đa|tối thiểu|đồng ý|\d+ giờ", text)
                and delegation is None):
            delegation = i
        if re.search(r"\b(?:giờ|ca|nghỉ|làm thêm|phút|ban đêm|ngày lễ|đồng ý)\b", text):
            continue
        break
    else:
        if delegation is None:
            return pool
        i = delegation
    ordered = (*pool[:4], candidate, *pool[4:i], *pool[i + 1:])
    return tuple(replace(item, rank=pos) for pos, item in enumerate(ordered, 1))
