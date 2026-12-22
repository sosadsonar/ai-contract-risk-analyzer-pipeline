"""Source-only eligibility for clause classification; segmentation remains unchanged."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping

_ARTICLE_ONE = re.compile(r"(?im)^\s*(?:(?:điều|dieu)\s+1\b|i[.)]\s+)")
_ARTICLE_HEADING = re.compile(r"(?i)^(?:điều|dieu)\s+(?:\d+[a-z]?|[ivxlcdm]+)\b")
_SIGNATURE = re.compile(
    r"(?im)^[ \t]*đại\s+diện\s+bên\s+[ab]"
    r"(?:[ \t]+đại\s+diện\s+bên\s+[ab])?[ \t]*:?[ \t]*$"
)
_WITNESS = re.compile(r"(?im)^[ \t]*người\s+làm\s+chứng(?:[ \t]*\(nếu có\))?[ \t]*:?[ \t]*$")
_SIGNING_INSTRUCTION = r"\([ \t]*ký[ \t]*,[ \t]*ghi\s+rõ\s+họ\s+tên[ \t]*\)"
_POST_ARTICLE_SIGNATURE = re.compile(
    r"(?im)(?:^[ \t]*[-–—•]?[ \t]*ký\s+tên[ \t]*:[ \t]*$"
    rf"|^[ \t]*{_SIGNING_INSTRUCTION}(?:[ \t]+{_SIGNING_INSTRUCTION})?[ \t]*$"
    r"|^[ \t]*người\s+lao\s+động[ \t]*\n[ \t]*\([ \t]*bên\s+b[ \t]*\)[ \t]*$)"
)
_SIGNING_PARTY_COLUMNS = re.compile(
    r"(?i)người\s+(?:sử\s+dụng\s+)?lao\s+động[ \t\n]+"
    r"người\s+(?:sử\s+dụng\s+)?lao\s+động:?"
)
# An all-caps signing-party line that opens a span after the last article (rules_v1.9_dev block).
_SIGNING_PARTY_LINE = re.compile(
    r"^(?:NGƯỜI\s+(?:SỬ\s+DỤNG\s+)?LAO\s+ĐỘNG|ĐẠI\s+DIỆN|BÊN\s+[AB]\b)[^\n]*$", re.M
)
_LIST_MARKER = re.compile(r"^(?:[-–—•+]|[a-zđ][.)]|\d{1,2}[.)])\s+", re.I)
# A list item that is itself a substantive rule, even when its blank-form answer follows it.
_NORMATIVE_CUE = re.compile(r"(?i)\b(?:trường hợp|phải|có quyền|có nghĩa vụ|có trách nhiệm|được áp dụng|bị)\b")
_PLACEHOLDER_ONLY = re.compile(r"^[\s.\u2026_\-–—]+$")
_HEADING = re.compile(r"(?i)^(?:chương|mục|điều|dieu)\s+(?:\d+[a-z]?|[ivxlcdm]+)\b")
_CONTRACT_TITLE = re.compile(r"(?i)^(?:hợp\s+đồng|cộng\s+hòa|độc\s+lập|số\s*:)\b")


_PARTY = r"(?:người\s+(?:sử\s+dụng\s+)?lao\s+động|bên\s+[ab])"
_DUTY = r"(?:nghĩa\s+vụ|quyền(?:\s+(?:lợi|hạn))?|trách\s+nhiệm)"
# Section labels only: `Nghĩa vụ`, `Quyền lợi`, `Người lao động`, `1. Quyền của người lao động:`.
_SECTION_LABEL = re.compile(
    rf"(?i)^(?:\d{{1,2}}[.)][ \t\u00a0]+)?(?:{_DUTY}(?:\s*(?:,|và)\s*{_DUTY})*(?:\s+của\s+{_PARTY})?|{_PARTY})"
    r"[ \t\u00a0]*:?$"
)


def _subheading(line: str) -> bool:
    """A section label, not a proposition."""
    return bool(_SECTION_LABEL.fullmatch(line.strip()))


def _inline_article(text: str) -> bool:
    """An article number may introduce operative text without a separate title."""
    heading = _ARTICLE_HEADING.match(text)
    if not heading:
        return False
    rest = text[heading.end():].lstrip(" .:–—-").casefold()
    if not rest or rest.endswith(":"):
        return False
    if len(rest) >= 60 and re.search(r"\w[.;]\s+\w", rest):
        return True
    if re.search(r"\d\s*(?:%|(?:giờ|ngày|tháng|năm|đồng|phút|tuần|triệu)\b)", rest):
        return True
    # In a title, “thiết bị” is a noun, not evidence of a passive obligation.
    if re.search(r"\b(?:phải|không|có trách nhiệm|có nghĩa vụ|cam kết|thực hiện|giao kết)\s+\w", rest):
        return True
    if rest.endswith(".") and re.search(r"\b(?:được|(?<!thiết )bị)\s+\w", rest):
        return True
    return bool(re.match(
        r"(?:bên [ab]|hai bên|công ty|doanh nghiệp|nhân viên|người (?:sử dụng )?lao động)\s+\w", rest
    ))


def is_eligible_clause_for_classification(span_text: str, structure_meta: Mapping) -> bool:
    """Decide from source text and document position, never Gold or predicted labels.

    ``structure_meta`` may carry ``before_first_article`` and ``in_signature_block``
    as document-position facts computed from the same source. Unknown position is
    treated conservatively: keep the span.
    """
    text = unicodedata.normalize("NFC", span_text).strip()
    if not text:
        return False
    if _PLACEHOLDER_ONLY.fullmatch(text):
        return False
    if structure_meta.get("in_signature_block", False):
        return False
    if structure_meta.get("before_first_article", False):
        return False
    if structure_meta.get("in_signature_block") is None and _SIGNATURE.match(text):
        return False
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) == 1 and (_HEADING.match(lines[0]) or _CONTRACT_TITLE.match(lines[0])):
        # A single line can contain both an article number and an obligation.
        return _inline_article(lines[0])
    if (
        len(lines) >= 2
        and (_HEADING.match(lines[0]) or _CONTRACT_TITLE.match(lines[0]))
        and all(_PLACEHOLDER_ONLY.fullmatch(ln) for ln in lines[1:])
    ):
        # A heading followed only by unfilled blank-form dots/underscores has no normative content.
        return False
    if (len(lines) >= 2 and _HEADING.match(lines[0]) and not _inline_article(lines[0])
            and all(_subheading(ln) for ln in lines[1:])):
        # `Điều 4: ...` + `Nghĩa vụ`: an article title with its section label only.
        return False
    if len(lines) == 1 and _subheading(lines[0]):
        return False
    if lines[0].endswith(":") and len(lines) == 1:
        body = _LIST_MARKER.sub("", lines[0], count=1)
        # `- Các trường hợp ... được áp dụng hình thức khiển trách:` before a blank form still states a rule.
        return bool(_LIST_MARKER.match(lines[0])) and len(body.split()) >= 8 and bool(_NORMATIVE_CUE.search(body))
    if len(text) <= 40 and text.endswith(":"):
        # Short multiline chapeau with no completed proposition.
        return False
    return True


def source_position_metadata(clauses: list) -> list[dict[str, bool]]:
    """Compute preamble/signature regions from source-only clause order."""
    first_article = next((i for i, c in enumerate(clauses)
                          if _ARTICLE_ONE.search(c.original_text)), None)
    last_article = next(
        (i for i in reversed(range(len(clauses))) if _ARTICLE_HEADING.match(clauses[i].original_text.lstrip())),
        first_article,
    )
    signature = None
    for i, clause in enumerate(clauses):
        if last_article is not None and i < last_article:
            continue
        source = clause.original_text.lstrip()
        opening = _SIGNING_PARTY_LINE.match(source)
        if (last_article is not None and i > last_article and opening
                and all(c.isupper() for c in opening.group() if c.isalpha())):
            signature = i
            break
        if _SIGNATURE.match(source) or (
            first_article is not None and i > first_article and _WITNESS.match(source)
        ):
            signature = i
            break
        if first_article is not None and i >= first_article:
            cue = _POST_ARTICLE_SIGNATURE.search(source)
            if cue:
                # A closing form can share the last clause's span. Keep the contract
                # content in that span and filter only the separate form spans after it.
                prefix = source[:cue.start()].strip()
                signature = i + 1 if prefix and not _SIGNING_PARTY_COLUMNS.fullmatch(prefix) else i
                break
    return [{"before_first_article": first_article is not None and i < first_article,
             "in_signature_block": signature is not None and i >= signature}
            for i in range(len(clauses))]
