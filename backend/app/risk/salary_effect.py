"""Optional monthly comparisons using only an explicit cross-reference in masked text."""
import re
from decimal import Decimal

from app.risk.local_bounds import body, norm

_MONEY = r"[1-9]\d{0,2}(?:\.\d{3}){1,3}"
_BASE = re.compile(
    rf"mức lương (?P<kind>theo chức danh|của công việc)(?: [^\W\d_]+){{0,9}} là (?P<salary>{_MONEY}) đồng/tháng"
    r"(?: \((?P<words>[^()]{1,55})\))?"
    r"(?:, trước khi trừ các khoản bảo hiểm và thuế thu nhập cá nhân(?: thuộc trách nhiệm của bên b)?)?"
    rf"(?:\. bên a hỗ trợ tiền ăn(?: trưa)? {_MONEY} đồng/tháng(?: và điện thoại {_MONEY} đồng/tháng)?)?"
)


def _written_matches(amount, words):
    if not words:
        return True
    # Ambiguous prose, non-round millions and unsupported spelling are left unpriced.
    ten, one = divmod(amount // 1_000_000, 10)
    if not 0 < ten < 10 or amount % 1_000_000:
        return False
    names = "không một hai ba bốn năm sáu bảy tám chín".split()
    prefix = "mười" if ten == 1 else names[ten] + " mươi"
    suffix = "mốt" if ten > 1 and one == 1 else "lăm" if one == 5 else names[one]
    return words == prefix + (" " + suffix if one else "") + " triệu đồng"


def _format(value):
    return f"{int(value):,}".replace(",", ".")


def salary_effect(item, contract, rate, floor):
    """Caller has checked the percentage and effective trial-pay floor."""
    text = body(item.masked_text)
    links = re.findall(r"\btại khoản (\d{1,3}\.\d{1,3})\b", text)
    if len(links) != 1 or text.count("%") != 1 or re.search(r"không|ngoại trừ|trừ khi|điều chỉnh|tùy|theo sản lượng", text):
        return ""
    ref = links[0]
    kind = re.search(r"mức lương (theo chức danh|của công việc)(?: quy định)? tại khoản ", text)
    if not kind:
        return ""
    lines = [norm(c.masked_text) for c in contract if c.clause_id != item.clause_id]
    if any(re.search(r"(?:^|\n)\s*" + re.escape(ref) + r"[.):] ", c.masked_text.strip(), re.M)
           and not norm(c.masked_text).startswith(ref) for c in contract):
        return ""
    numbered = re.compile(rf"^{re.escape(ref)}[.):] ")
    matches = [line for line in lines if numbered.match(line)]
    if len(matches) != 1 or any(re.search(
        r"(?:thay thế|sửa đổi|điều chỉnh|thay đổi|phụ lục).{0,50}(?:mức lương|khoản " + re.escape(ref) + r"\b)", line,
    ) for line in lines):
        return ""
    pay = _BASE.fullmatch(body(matches[0]))
    if not pay or pay["kind"] != kind[1] or re.search(r"\b(?:không|trừ|chưa|nếu|dự kiến|sau|tạm|ví dụ|tối đa|tối thiểu)\b",
                                                    pay[0].split(" là ", 1)[0]):
        return ""
    amount = int(pay["salary"].replace(".", ""))
    if not _written_matches(amount, pay["words"]):
        return ""
    percent = Decimal(str(rate).replace(",", "."))
    if not 0 < percent <= int(floor) < 100:
        return ""
    actual = amount * percent / 100
    minimum = amount * Decimal(floor) / 100
    if actual != int(actual) or minimum != int(minimum):
        return ""
    if "đồng" in text:
        stated = re.search(rf", tương ứng ({_MONEY}) đồng/tháng$", text)
        if text.count("đồng") != 1 or not stated or int(stated[1].replace(".", "")) != actual:
            return ""
    prefix = f" Khoản {ref} của hợp đồng ghi lương {_format(amount)} đồng/tháng. "
    if actual == minimum:
        return prefix + f"Phần lương thử việc là {_format(actual)} đồng/tháng, thấp hơn mức hưởng đủ {_format(amount - actual)} đồng/tháng."
    return (prefix + f"Mức thử việc {_format(actual)} đồng/tháng thấp hơn mức tối thiểu {_format(minimum)} đồng/tháng "
            f"một khoản {_format(minimum - actual)} đồng/tháng.")
