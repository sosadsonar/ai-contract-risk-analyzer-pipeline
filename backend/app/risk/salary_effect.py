"""Optional monthly comparisons using only an explicit cross-reference in masked text."""
import re
from dataclasses import dataclass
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


@dataclass(frozen=True)
class SalaryComparison:
    reference: str
    rate: Decimal
    floor: int
    explanation: str
    actual: int


def repeated_salary_claim(original, source, comparison):
    """Match only a second assertion of the same two rates on the plain, linked base salary."""
    if (original.risk_labels not in (["WAGE_AMOUNT_COMPONENTS"], ["PROBATION"]) or original.basis_type != "LEGAL_VIOLATION"
            or original.need_review or original.related_clause_ids or original.labels_dropped
            or original.citation_ids != ["BLLD2019:art26"] or original.evidence_status != "SUPPORTED"):
        return False
    ref = comparison.reference
    if not re.match(rf"^{re.escape(ref)}[.):] ", norm(source)) or "hỗ trợ" in norm(source):
        return False
    # An amount-bearing restatement must agree with all three verified values.
    paid = re.fullmatch(
        r"(?:điều khoản (?:quy định|ghi) )?(?:mức )?lương thử việc (?:là|bằng) "
        r"(\d{1,3}(?:[.,]\d{1,2})?)%(?: mức lương (?:của )?công việc)? "
        rf"\(({_MONEY}) đồng\),? (?:thấp hơn|trái với quy định pháp luật yêu cầu) "
        r"(?:mức )?tối thiểu (?:bằng )?(\d{1,3})%(?: theo bộ luật lao động(?: 2019)?)?\.?"
        r"(?: đây là vi phạm rõ ràng về tỷ lệ lương thử việc\.)?",
        norm(original.explanation),
    )
    if paid:
        return (Decimal(paid[1].replace(",", ".")) == comparison.rate
                and int(paid[2].replace(".", "")) == comparison.actual and int(paid[3]) == comparison.floor)
    if original.risk_labels != ["WAGE_AMOUNT_COMPONENTS"]:
        return False
    claim = re.fullmatch(
        r"(?:điều khoản (?:quy định|ghi) )?(?:mức )?lương thử việc (?:là|bằng) "
        r"(\d{1,3}(?:[.,]\d{1,2})?)% mức lương (?:của )?công việc, thấp hơn "
        r"(?:(?:mức|yêu cầu) )?tối thiểu (?:bằng )?(\d{1,3})%(?: theo bộ luật lao động)?\.?",
        norm(original.explanation),
    )
    return bool(claim and Decimal(claim[1].replace(",", ".")) == comparison.rate and int(claim[2]) == comparison.floor)


def salary_effect(item, masked, law):
    """Append a derived comparison only after checking the actual pay claim and citation."""
    from app.risk.closed_clause_controls import probation_negotiation, probation_pay_fact, probation_shortfall

    source = masked[item.clause_id]
    text = body(source)
    if item.basis_type == "LEGAL_VIOLATION":
        floor = probation_shortfall(source, law)
        if not floor:
            return None
        rate = probation_pay_fact(source)["value"]
    elif item.basis_type == "UNFAVORABLE":
        pair = probation_negotiation(source, law)
        if not pair or pair[0] != pair[1]:
            return None
        rate, floor = pair
    else:
        return None
    # A parent clause and its subclause can describe different salaries.
    links = re.findall(r"\btại khoản (\d+(?:\.\d+)*)", text)
    if any(not re.fullmatch(r"\d{1,3}\.\d{1,3}", link) for link in links):
        return None
    if len(links) != 1 or text.count("%") != 1 or re.search(r"không|ngoại trừ|trừ khi|điều chỉnh|tùy|theo sản lượng", text):
        return None
    ref = links[0]
    kind = re.search(
        rf"mức lương (theo chức danh|của công việc)(?: quy định)? tại khoản {re.escape(ref)}"
        r"(?=$|, tương ứng | và (?:nhận|hưởng|được hưởng) (?:đủ )?(?:các )?(?:khoản )?(?:hỗ trợ|phụ cấp)\b)", text,
    )
    if not kind:
        return None
    lines = [norm(line) for cid, line in masked.items() if cid != item.clause_id]
    if sum(len(re.findall(r"^\s*" + re.escape(ref) + r"[.):] ", line, re.M)) for line in masked.values()) != 1:
        return None
    numbered = re.compile(rf"^{re.escape(ref)}[.):] ")
    matches = [line for line in lines if numbered.match(line)]
    if len(matches) != 1 or any(re.search(
        r"(?:thay thế|sửa đổi|điều chỉnh|thay đổi|phụ lục).{0,50}(?:mức lương|khoản " + re.escape(ref) + r"\b)", line,
    ) for line in lines):
        return None
    pay = _BASE.fullmatch(body(matches[0]))
    if not pay or pay["kind"] != kind[1] or re.search(r"\b(?:không|trừ|chưa|nếu|dự kiến|sau|tạm|ví dụ|tối đa|tối thiểu)\b",
                                                    pay[0].split(" là ", 1)[0]):
        return None
    amount = int(pay["salary"].replace(".", ""))
    if not _written_matches(amount, pay["words"]):
        return None
    percent = Decimal(str(rate).replace(",", "."))
    if not 0 < percent <= int(floor) < 100:
        return None
    actual = amount * percent / 100
    minimum = amount * Decimal(floor) / 100
    if actual != int(actual) or minimum != int(minimum):
        return None
    if "đồng" in text:
        stated = re.search(rf", tương ứng ({_MONEY}) đồng/tháng$", text)
        if text.count("đồng") != 1 or not stated or int(stated[1].replace(".", "")) != actual:
            return None
    prefix = f" Khoản {ref} của hợp đồng ghi lương {_format(amount)} đồng/tháng. "
    if actual == minimum:
        message = f"Phần lương thử việc là {_format(actual)} đồng/tháng, thấp hơn mức hưởng đủ {_format(amount - actual)} đồng/tháng."
    else:
        message = (f"Mức thử việc {_format(actual)} đồng/tháng thấp hơn mức tối thiểu {_format(minimum)} đồng/tháng "
                   f"một khoản {_format(minimum - actual)} đồng/tháng.")
    return SalaryComparison(ref, percent, int(floor), prefix + message, int(actual))
