"""Shared PII detection patterns and span resolution for X-10 local tools.

Security rule: functions in this module return pattern types and character spans
(start, end, replacement token) and NEVER log or print matched text or excerpts.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

# Unified redaction tokens
REDACTION_TOKENS: dict[str, str] = {
    "PHONE": "[PHONE]",
    "EMAIL": "[EMAIL]",
    "ID_NUMBER": "[ID_NUMBER]",
    "TAX_CODE": "[TAX_CODE]",
    "BANK_ACCOUNT": "[BANK_ACCOUNT]",
    "DATE_OF_BIRTH": "[DATE_OF_BIRTH]",
    "PERSON_NAME": "[PERSON_NAME]",
    "ORG_NAME": "[ORG_NAME]",
    "ADDRESS": "[ADDRESS]",
}

ALLOWED_NAME_TYPES: frozenset[str] = frozenset({"PERSON_NAME", "ORG_NAME", "ADDRESS"})

# Regex recognizing any already-applied redaction token
_ANY_TOKEN_RE = re.compile(
    r"\[(?:PHONE|EMAIL|ID_NUMBER|TAX_CODE|BANK_ACCOUNT|DATE_OF_BIRTH|PERSON_NAME|ORG_NAME|ADDRESS)\]"
)

# Priority order when resolving overlapping spans (higher number wins)
_PATTERN_PRIORITY: dict[str, int] = {
    "PERSON_NAME": 100,
    "ORG_NAME": 100,
    "ADDRESS": 100,
    "EMAIL": 90,
    "ID_NUMBER": 85,
    "TAX_CODE": 80,
    "BANK_ACCOUNT": 75,
    "DATE_OF_BIRTH": 70,
    "PHONE": 60,
    "LABELED_PERSON": 20,
    "LABELED_ADDRESS": 20,
    "LABELED_PARTY": 20,
}

# --- Core PII regexes ---

EMAIL_RE = re.compile(
    r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?![A-Za-z0-9-])"
)

# Vietnamese phone numbers: 0xxxxxxxxx (10-11 digits) or +84xxxxxxxxx (9-10 digits after +84)
# Supports optional space, dot, or hyphen separators between digit groups.
PHONE_RE = re.compile(
    r"(?<!\d)(?:\(\s*\+84\s*\)|\+84|0)(?:[\s.\-]?\d){9,10}(?!\d)"
)

# ID numbers (CCCD 12 digits, CMND 9 digits, or uppercase Passport near anchor labels)
ID_ANCHOR_RE = re.compile(
    r"(?i:(?:số\s+)?(?:cccd|cmnd|căn\s+cước(?:\s+công\s+dân)?|"
    r"chứng\s+minh(?:\s+nhân\s+dân)?|số\s+định\s+danh(?:\s+cá\s+nhân)?|"
    r"hộ\s+chiếu|passport(?:\s+no\.?)?))"
    r"[^\n]{0,35}?"
    r"(?P<val>(?<!\d)(?:\d(?:[\s.\-]?\d){11}|\d(?:[\s.\-]?\d){8})(?!\d)|(?<![A-Za-z0-9])[A-Z]{1,2}\d{7,8}(?!\d))"
)

# Tax code (MST: 10 digits or 10-3 digits near label)
TAX_ANCHOR_RE = re.compile(
    r"(?i)(?:mã\s+số\s+thuế|mst|tax\s*code)"
    r"[^\n]{0,20}?"
    r"(?P<val>(?<!\d)\d(?:[\s.\-]?\d){9}(?:-\d{3})?(?!\d))"
)

# Bank account (6-20 digits near label)
BANK_ANCHOR_RE = re.compile(
    r"(?i)(?:số\s+tài\s+khoản(?:\s+ngân\s+hàng)?|tài\s+khoản(?:\s+số)?|stk|account\s*no\.?)"
    r"[^\n]{0,25}?"
    r"(?P<val>(?<!\d)\d(?:[\s.\-]?\d){5,19}(?!\d))"
)

# Date of birth (numeric dd/mm/yyyy or Vietnamese "[ngày] dd tháng mm năm yyyy" near label)
DOB_ANCHOR_RE = re.compile(
    r"(?i)(?:ngày\s+tháng\s+năm\s+sinh|ngày\s+sinh|sinh\s+ngày|date\s+of\s+birth|dob)"
    r"[^\n]{0,20}?"
    r"(?P<val>"
    r"(?<!\d)\d{1,2}\s*[/\-\.]\s*\d{1,2}\s*[/\-\.]\s*(?:\d{4}|\d{2})(?!\d)"
    r"|(?:ngày\s+)?\d{1,2}\s+tháng\s+\d{1,2}\s+năm\s+\d{4}"
    r")"
)

# Inline next-field lookahead boundary (horizontal whitespace only — never crosses newlines)
_NEXT_FIELD_STOP = (
    r"(?="
    r"[ \t]*(?:;|\||\r?\n|$)"
    r"|[ \t]{2,}(?:Chức\s+vụ|Giới\s+tính|Ngày\s+sinh|Sinh\s+ngày|Quốc\s+tịch|"
    r"Số\s+(?:CCCD|CMND|định\s+danh|tài\s+khoản)|CCCD|CMND|Hộ\s+chiếu|"
    r"Điện\s+thoại|SĐT|Email|Mã\s+số\s+thuế|MST|STK|Địa\s+chỉ|Tại|Cấp\s+ngày|Ngày\s+cấp)"
    r"|[ \t]*,[ \t]*(?:Chức\s+vụ|Giới\s+tính|Ngày\s+sinh|Sinh\s+ngày|Quốc\s+tịch|"
    r"Số\s+(?:CCCD|CMND|định\s+danh|tài\s+khoản)|CCCD|CMND|Hộ\s+chiếu|"
    r"Điện\s+thoại|SĐT|Email|Mã\s+số\s+thuế|MST|STK|Địa\s+chỉ|Cấp\s+ngày|Ngày\s+cấp)"
    r"|[ \t]+(?:Chức\s+vụ|Giới\s+tính|Ngày\s+sinh|Sinh\s+ngày|Quốc\s+tịch|"
    r"Số\s+(?:CCCD|CMND|định\s+danh|tài\s+khoản)|CCCD|CMND|Hộ\s+chiếu|"
    r"Điện\s+thoại|SĐT|Email|Mã\s+số\s+thuế|MST|STK|Địa\s+chỉ|Cấp\s+ngày|Ngày\s+cấp)[ \t]*:"
    r")"
)

# Labeled identity follow-up patterns (horizontal whitespace after label so matches never cross lines)
LABELED_PERSON_RE = re.compile(
    r"(?:"
    r"(?i:Họ[ \t]+và[ \t]+tên(?:[ \t]*\([^)\n]{1,20}\))?)[ \t]*:[ \t]*"
    r"|(?<![^\W\d_])(?:Ông|Bà)(?:[ \t]*/[ \t]*(?:Ông|Bà))?[ \t]*(?::[ \t]*|[ \t]+)"
    r")"
    r"(?P<val>[^\r\n;]+?)"
    + _NEXT_FIELD_STOP,
    flags=re.UNICODE,
)

LABELED_ADDRESS_RE = re.compile(
    r"(?i)(?:Địa[ \t]+chỉ(?:[ \t]+(?:thường[ \t]+trú|tạm[ \t]+trú|liên[ \t]+hệ|trụ[ \t]+sở(?:[ \t]+chính)?|nơi[ \t]+cư[ \t]+trú))?)"
    r"(?:[ \t]*\([^)\n]{1,25}\))?[ \t]*:[ \t]*"
    r"(?P<val>[^\r\n;]+?)"
    + _NEXT_FIELD_STOP,
    flags=re.UNICODE,
)

# Party labels only trigger when followed by ":" on the same line (avoids clause prose like "Người lao động phải...")
LABELED_PARTY_RE = re.compile(
    r"(?i)(?:Người[ \t]+sử[ \t]+dụng[ \t]+lao[ \t]+động|Người[ \t]+lao[ \t]+động)"
    r"(?:[ \t]*\([^)\n]{1,35}\))?[ \t]*:[ \t]*"
    r"(?P<val>[^\r\n;]+?)"
    + _NEXT_FIELD_STOP,
    flags=re.UNICODE,
)

# Trivial blank/template/boilerplate strings after identity labels that are NOT PII
_BOILERPLATE_AFTER_LABEL_RE = re.compile(
    r"^(?:"
    r"ông\s*/\s*bà|bà\s*/\s*ông|mr\.?\s*/\s*ms\.?|"
    r"nếu\s+có|ghi\s+rõ\s+họ\s+tên|ký\s*,?\s*ghi\s+rõ\s+họ\s+tên|"
    r"ký\s+tên|đóng\s+dấu|đại\s+diện(?:\s+theo\s+pháp\s+luật)?|"
    r"bên\s+[ab]|người\s+sử\s+dụng\s+lao\s+động|người\s+lao\s+động|"
    r"họ\s+và\s+tên|chức\s+vụ|tên\s+(?:công\s+ty|doanh\s+nghiệp|cơ\s+quan|đơn\s+vị)"
    r")$",
    flags=re.IGNORECASE,
)


@dataclass(frozen=True)
class MatchSpan:
    """Privacy-safe match metadata (never holds matched text for printing)."""

    pattern: str
    start: int
    end: int
    replacement: str


def normalize_nfc(text: str) -> str:
    """Normalize text to Unicode NFC without changing line breaks."""
    return unicodedata.normalize("NFC", text)


def _digits_only(s: str) -> str:
    return "".join(ch for ch in s if ch.isdigit())


def _is_valid_phone(raw_val: str) -> bool:
    """Check Vietnamese phone length rules after stripping separators."""
    s = raw_val.strip()
    digits = _digits_only(s)
    if s.startswith("+84") or s.startswith("("):
        # 84 + 9 or 10 local digits -> 11 or 12 total digits
        return 11 <= len(digits) <= 12
    if s.startswith("0"):
        return 10 <= len(digits) <= 11
    return False


def _is_meaningful_label_value(raw_val: str, pattern: str) -> bool:
    """Return True if value after an identity/address/party label looks like unredacted PII."""
    starts_with_token = bool(_ANY_TOKEN_RE.match(raw_val.lstrip()))
    # Remove already-applied redaction tokens
    stripped = _ANY_TOKEN_RE.sub("", raw_val)
    # Remove blank template fillers (dots, underscores, ellipsis, dashes, brackets, slashes, spaces)
    cleaned = re.sub(r"[\s._…\-–—/\\()\[\]:,;\"'*•]+", " ", stripped).strip()
    if not cleaned:
        return False
    # Single character artifacts are not PII
    if len(cleaned) < 2:
        return False
    if _BOILERPLATE_AFTER_LABEL_RE.match(cleaned):
        return False
    # If a person/party label is immediately followed by a redaction token and only lowercase prose
    # (e.g. "Bà [PERSON_NAME] xác nhận."), treat as already redacted prose.
    if starts_with_token and pattern in ("LABELED_PERSON", "LABELED_PARTY"):
        if not any(ch.isupper() or ch.isdigit() for ch in cleaned):
            return False
    # For "Ông/Bà", skip parenthetical prompt forms like "(Ký, ghi rõ họ tên)" or common non-name legal phrases
    if pattern == "LABELED_PERSON":
        lowered = cleaned.casefold()
        if lowered.startswith(("ký ", "được ", "có ", "phải ", "không ", "sẽ ", "là ", "chịu ", "cam kết")):
            return False
    if pattern == "LABELED_PARTY":
        lowered = cleaned.casefold()
        if lowered.startswith(("được ", "có ", "phải ", "không ", "sẽ ", "chịu ", "cam kết", "thực hiện", "hoàn thành")):
            return False
    return True


def load_names_file(path: str) -> list[tuple[str, str]]:
    """Load --names file with lines formatted as `TYPE|value`.

    Allowed TYPE values: PERSON_NAME, ORG_NAME, ADDRESS.
    Returns entries sorted by value length descending for greedy matching.
    Raises ValueError on malformed lines without exposing the PII value.
    """
    entries: list[tuple[str, str]] = []
    with open(path, "r", encoding="utf-8-sig") as f:
        for lineno, raw_line in enumerate(f, start=1):
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if "|" not in line:
                raise ValueError(f"Invalid --names format at line {lineno}: expected 'TYPE|value'")
            kind, value = line.split("|", 1)
            kind = kind.strip().upper()
            value = normalize_nfc(value.strip())
            if kind not in ALLOWED_NAME_TYPES:
                raise ValueError(
                    f"Invalid --names type '{kind}' at line {lineno}; "
                    f"allowed: {', '.join(sorted(ALLOWED_NAME_TYPES))}"
                )
            if not value:
                raise ValueError(f"Empty value in --names at line {lineno}")
            entries.append((kind, value))
    # Longest values first so full names/org names replace before shorter substrings
    entries.sort(key=lambda item: len(item[1]), reverse=True)
    return entries


def _resolve_overlaps(spans: list[MatchSpan]) -> list[MatchSpan]:
    """Select non-overlapping spans by priority desc, then span length desc, then start asc."""
    ordered = sorted(
        spans,
        key=lambda sp: (
            -_PATTERN_PRIORITY.get(sp.pattern, 0),
            -(sp.end - sp.start),
            sp.start,
        ),
    )
    accepted: list[MatchSpan] = []
    for sp in ordered:
        if any(not (sp.end <= existing.start or sp.start >= existing.end) for existing in accepted):
            continue
        accepted.append(sp)
    accepted.sort(key=lambda sp: sp.start)
    return accepted


def find_pii_spans(
    text: str,
    *,
    include_labeled: bool = True,
    custom_names: list[tuple[str, str]] | None = None,
) -> list[MatchSpan]:
    """Find non-overlapping PII spans in text.

    Args:
        text: Input text (ideally Unicode NFC).
        include_labeled: If True (used by scan/verify), also detect unredacted values
            after Ông/Bà/Họ và tên/Địa chỉ/Người lao động/Người sử dụng lao động.
            If False (used by redact), only return redactable spans (core regex + custom_names).
        custom_names: Optional list of `(TYPE, value)` pairs loaded from `--names`.
    """
    candidates: list[MatchSpan] = []

    # 1. Custom literal names/orgs/addresses from --names (case-insensitive)
    if custom_names:
        for kind, value in custom_names:
            token = REDACTION_TOKENS[kind]
            pat = re.compile(re.escape(value), flags=re.IGNORECASE)
            for m in pat.finditer(text):
                candidates.append(MatchSpan(kind, m.start(), m.end(), token))

    # 2. Email
    for m in EMAIL_RE.finditer(text):
        candidates.append(MatchSpan("EMAIL", m.start(), m.end(), REDACTION_TOKENS["EMAIL"]))

    # 3. Context-anchored ID_NUMBER (CCCD 12 / CMND 9 / Passport)
    for m in ID_ANCHOR_RE.finditer(text):
        val = m.group("val")
        # Guard against matching inside an already-redacted token
        if _ANY_TOKEN_RE.search(val):
            continue
        candidates.append(
            MatchSpan("ID_NUMBER", m.start("val"), m.end("val"), REDACTION_TOKENS["ID_NUMBER"])
        )

    # 4. Context-anchored TAX_CODE (MST)
    for m in TAX_ANCHOR_RE.finditer(text):
        candidates.append(
            MatchSpan("TAX_CODE", m.start("val"), m.end("val"), REDACTION_TOKENS["TAX_CODE"])
        )

    # 5. Context-anchored BANK_ACCOUNT (STK)
    for m in BANK_ANCHOR_RE.finditer(text):
        candidates.append(
            MatchSpan("BANK_ACCOUNT", m.start("val"), m.end("val"), REDACTION_TOKENS["BANK_ACCOUNT"])
        )

    # 6. Context-anchored DATE_OF_BIRTH
    for m in DOB_ANCHOR_RE.finditer(text):
        candidates.append(
            MatchSpan("DATE_OF_BIRTH", m.start("val"), m.end("val"), REDACTION_TOKENS["DATE_OF_BIRTH"])
        )

    # 7. Phone numbers (VN)
    for m in PHONE_RE.finditer(text):
        if _is_valid_phone(m.group(0)):
            candidates.append(MatchSpan("PHONE", m.start(), m.end(), REDACTION_TOKENS["PHONE"]))

    # Resolve overlaps among core/custom patterns first
    core_spans = _resolve_overlaps(candidates)

    if not include_labeled:
        return core_spans

    # 8. Labeled follow-up detection for scan & verify
    labeled_candidates: list[MatchSpan] = list(core_spans)
    for pat_name, regex in (
        ("LABELED_PERSON", LABELED_PERSON_RE),
        ("LABELED_ADDRESS", LABELED_ADDRESS_RE),
        ("LABELED_PARTY", LABELED_PARTY_RE),
    ):
        for m in regex.finditer(text):
            val = m.group("val")
            start, end = m.start("val"), m.end("val")
            # Trim trailing whitespace/punctuation from span bounds
            while end > start and text[end - 1] in " \t\r\n,;:.":
                end -= 1
            while start < end and text[start] in " \t\r\n":
                start += 1
            if start >= end:
                continue
            trimmed = text[start:end]
            # If the entire span is already covered by core spans (e.g. phone/email), skip
            if any(cs.start <= start and cs.end >= end for cs in core_spans):
                continue
            if _is_meaningful_label_value(trimmed, pat_name):
                labeled_candidates.append(MatchSpan(pat_name, start, end, ""))

    return _resolve_overlaps(labeled_candidates)


def redact_text(
    text: str,
    custom_names: list[tuple[str, str]] | None = None,
) -> tuple[str, dict[str, int]]:
    """Replace redactable PII spans in plain text; return (redacted_text, counts_by_pattern)."""
    spans = find_pii_spans(text, include_labeled=False, custom_names=custom_names)
    if not spans:
        return text, {}
    counts: dict[str, int] = {}
    out = text
    for sp in reversed(spans):
        out = out[: sp.start] + sp.replacement + out[sp.end :]
        counts[sp.pattern] = counts.get(sp.pattern, 0) + 1
    return out, counts
