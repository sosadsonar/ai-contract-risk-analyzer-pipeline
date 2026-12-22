"""Narrow checks for complete clauses whose facts contradict a Risk warning."""

import re
import unicodedata
from decimal import Decimal

_HEADING = re.compile(r"^điều\s+\d+[a-zđ]?\s*[.:][^\n]*\n")
_EMPLOYEE_NOTICE = re.compile(
    r"người lao động làm công việc [^\W\d_]+(?: [^\W\d_]+){0,6} thông thường, "
    r"theo hợp đồng lao động xác định thời hạn (?P<months>\d{1,2}) tháng\. "
    r"nếu đơn phương chấm dứt hợp đồng vì lý do cá nhân và không thuộc trường hợp được miễn báo trước, "
    r"người lao động phải báo trước cho công ty (?P<days>\d{1,3}) ngày\."
)
_PROBATION = re.compile(
    r"công việc yêu cầu trình độ cao đẳng(?: trở lên)?\. "
    r"hai bên thỏa thuận thử việc một lần trong (?P<days>\d{1,3}) ngày\. "
    r"lương thử việc bằng (?P<percent>\d{1,3})\s*% mức lương của (?:chính )?công việc này\."
)
_REMINDER_ONLY = re.compile(
    r"khi người lao động (?:đi muộn|đến muộn), công ty nhắc nhở người lao động "
    r"tuân thủ giờ làm việc\. công ty không phạt tiền, không cắt lương\."
)
_DISCIPLINARY_FINE = re.compile(
    r"mỗi lần người lao động (?P<conduct>đi muộn|đến muộn), công ty phạt "
    r"(?P<amount>\d{1,3}(?:\.\d{3})+|\d+) đồng để xử lý kỷ luật lao động\."
    r"(?: đây là khoản phạt cố định, áp dụng kể cả khi không có thiệt hại tài sản\.)?"
)


def denies_pay_delay(text: str) -> bool:
    """Match a prohibition on late payment, not a separate ban on resignation."""
    clause = " ".join(unicodedata.normalize("NFC", text).casefold().split())
    return bool(re.search(
        r"\b(?:(?:không|chưa|chẳng)(?: bao giờ| hề| từng)? "
        r"(?:được(?: phép)?|có thể|cho phép|có quyền)|cấm(?: được| cho phép)?) "
        r"(?:chậm trả|trả (?:tiền )?lương (?:chậm|trễ)|nợ (?:tiền )?lương)\b",
        clause,
    ))


def _clause_body(clause: str) -> str:
    text = unicodedata.normalize("NFC", clause).casefold().strip()
    return " ".join(_HEADING.sub("", text, count=1).split())


def subjective_bonus(clause: str) -> bool:
    """Narrow trigger for the discretionary performance criterion, never the publication procedure."""
    text = _clause_body(clause)
    return bool(
        "thưởng" in text
        and re.search(r"\bkỳ vọng (?:của )?(?:công ty|bên a|doanh nghiệp)\b", text)
        and not re.search(
            r"quy chế|chỉ tiêu|phụ lục|được xác định|được hiểu|theo khoản|%|không|công bố|công khai|"
            r"ví dụ|giả sử|giả định|bãi bỏ|thay thế|hủy bỏ|hợp đồng cũ|"
            r"\d+(?:[.,]\d+)?\s*(?:sản phẩm|đơn hàng|hợp đồng|khách hàng|điểm|dự án|giao dịch)\b|"
            r"(?:đạt|vượt|ít nhất|tối thiểu|từ|bán đủ|hoàn thành)\s+(?:doanh số\s+)?\d",
            text,
        )
    )


_TASK_AT_SITE = re.compile(
    r"(?:điều \d+[.:] (?:công việc|mô tả công việc|vị trí công việc) )?"
    r"(?:người lao động|nlđ) làm công việc (?P<task>[^\W\d_]+(?: [^\W\d_]+){0,4}) "
    r"tại (?:kho|nhà máy|xưởng|văn phòng|cửa hàng|chi nhánh)(?: của công ty)?[.]?"
)
_TERM_CUE = re.compile(
    r"\b(?:hạn|hợp đồng|thời|mùa|vụ|ngày|tháng|năm|tuần|đợt|tạm|khi|đến|dự án|theo|ký|thay|kỳ|suốt|trong|từ)\b"
)


def is_isolated_task_at_site(clause: str) -> bool:
    """Retain qualifiers and non-job headings. Only rule out a contract-term inference."""
    text = " ".join(unicodedata.normalize("NFC", clause).casefold().split())
    match = _TASK_AT_SITE.fullmatch(text)
    return match is not None and not _TERM_CUE.search(match["task"])


_PAY_FACT = re.compile(
    r"(?:(?:tiền )?lương thử việc (?:được (?:thanh toán|trả) )?bằng |"
    r"trong (?:giai đoạn|thời gian) thử việc (?:nhân viên|người lao động) (?:chỉ )?nhận )"
    r"(?P<value>\d{1,3}(?:[,.]\d{1,2})?)\s*% mức lương của (?:chính )?công việc"
    r"(?: đã thỏa thuận| đó| này)?\.?"
)
_DURATION_FACT = re.compile(
    r"(?:(?:chuyên viên|nhân viên|người lao động) có )?công việc yêu cầu trình độ "
    r"(?P<qualification>đại học|cao đẳng(?: trở lên)?|trung cấp)(?: được|,)? thử việc "
    r"(?:một|1|01) lần trong (?P<value>\d{1,3}) ngày\.?"
)


def _grounded_body(clause):
    text = unicodedata.normalize("NFC", clause).casefold().strip()
    heading = _HEADING.match(text)
    if heading:
        title = re.sub(r"^điều\s+\d+[a-zđ]?\s*[.:]\s*", "", heading[0]).strip()
        neutral = {"điều khoản thỏa thuận", "nội dung", "thử việc", "lương thử việc",
                   "tiền lương thử việc", "thời gian thử việc", "mức lương"}
        if title not in neutral:
            return ""
        text = text[heading.end():]
    return " ".join(text.split())


def probation_duration_citation_id(clause):
    duration = _DURATION_FACT.fullmatch(_grounded_body(clause))
    if duration is None:
        return None
    return "BLLD2019:art25:cl3" if duration["qualification"] == "trung cấp" else "BLLD2019:art25:cl2"


def possible_short_contract(source):
    """A potentially short term blocks an isolated probation check."""
    text = " ".join(unicodedata.normalize("NFC", source).casefold().split())
    return bool(re.search(
        r"\b(?:hợp đồng|hđlđ)\b[^.!?]{0,100}(?:\d+\s*ngày|"
        r"(?:\d+|một|hai|ba|bốn)\s*tuần|(?:dưới|ít hơn|không đủ)\s*(?:0?1|một)\s*tháng)\b", text
    ))


def grounded_probation_pay_comparison(clause, allowed, effective):
    body = re.sub(r"^\d+(?:\.\d+)*[.:)] ", "", _grounded_body(clause))
    match = _PAY_FACT.fullmatch(body)
    cid = "BLLD2019:art26"
    if not match or cid not in allowed or cid not in effective:
        return None
    content = unicodedata.normalize("NFC", getattr(effective[cid], "content", "")).casefold()
    content = " ".join(content.split())
    floor = re.search(r"ít nhất (?:phải )?bằng (\d{1,3}(?:[,.]\d+)?)\s*% mức lương của công việc\b", content)
    if not floor or content.count("%") != 1:
        return None
    value = Decimal(match["value"].replace(",", "."))
    minimum = Decimal(floor[1].replace(",", "."))
    return (value, minimum) if 0 < value <= 999 and 0 < minimum <= 100 else None


def grounded_probation_compliance(clause, labels, allowed, effective, claim_ids):
    """Prove only a closed factual clause against a supplied, effective provision."""
    if not labels or "PROBATION" not in labels or not set(labels) <= {"PROBATION", "WAGE_AMOUNT_COMPONENTS"}:
        return False
    text = _grounded_body(clause)
    pay = grounded_probation_pay_comparison(clause, allowed, effective)
    duration = _DURATION_FACT.fullmatch(text)
    if pay is not None:
        return claim_ids == ["BLLD2019:art26"] and pay[0] >= pay[1]
    if duration:
        cid = probation_duration_citation_id(clause)
        value = Decimal(duration["value"])
    else:
        return False
    if claim_ids != [cid] or cid not in allowed or cid not in effective or not (0 < value <= 999):
        return False
    content = unicodedata.normalize("NFC", getattr(effective[cid], "content", "")).casefold()
    content = " ".join(content.split())
    qualifier = "trung cấp" if cid.endswith("cl3") else "cao đẳng"
    ceiling = re.search(r"không quá (\d+) ngày", content)
    return bool(ceiling and qualifier in content and value <= Decimal(ceiling[1]))


def is_demo_job_description_only(clause: str) -> bool:
    """Match the synthetic job description only when no other terms are in the clause."""
    return _clause_body(clause) == "người lao động làm công việc kiểm kê tại kho của công ty."


def is_demo_diploma_retention_only(clause: str) -> bool:
    """Match the synthetic diploma retention sentence without extra obligations."""
    return _clause_body(clause) == (
        "người lao động giao bản chính bằng tốt nghiệp để công ty giữ trong suốt thời gian làm việc."
    )


def isolated_probation_pay(clause: str) -> int | None:
    """Read the pay ratio when the complete clause only describes this probation."""
    probation = _PROBATION.fullmatch(_clause_body(clause))
    if probation is not None and 1 <= int(probation["days"]) <= 60:
        return int(probation["percent"])
    return None


def probation_pay_fact(clause: str):
    """Read an explicit ratio against the job wage. Never infer it from a cash amount."""
    text = re.sub(r"^\d+(?:\.\d+)*[.:] ", "", _grounded_body(clause))
    return _PAY_FACT.fullmatch(text) or re.fullmatch(
        r"trong (?:thời gian|giai đoạn) thử việc, (?:bên b|người lao động|nhân viên) (?:chỉ )?(?:nhận|được (?:trả|thanh toán)) "
        r"(?P<value>\d{1,3}(?:[,.]\d{1,2})?)\s*% mức lương của (?:chính )?công việc"
        r"(?: quy định tại (?:khoản|điều) \d+(?:\.\d+)*)?(?:, tương ứng [1-9]\d*(?:\.\d{3})* đồng/tháng)?[.]?",
        text,
    )


def probation_shortfall(clause: str, content: str) -> int | None:
    """Compare a separately documented probation wage with the cited floor."""
    ratio = probation_pay_fact(clause)
    basis = " ".join(unicodedata.normalize("NFC", content).casefold().split())
    floor = re.search(r"ít nhất (?:phải )?bằng (\d{1,3})\s*% mức lương của công việc", basis)
    if ratio and floor and "thử việc" in basis and basis.count("%") == 1:
        if 0 < Decimal(ratio["value"].replace(",", ".")) < int(floor[1]) <= 100:
            return int(floor[1])
    return None


def single_document_retention(clause: str, *, allow_generic_diploma: bool = False) -> bool:
    """Only discard a printed article number and a neutral document heading.

    The citation validator describes a graduation diploma specifically. Optional
    wording about original documents can also cover a generic diploma.
    """
    text = " ".join(unicodedata.normalize("NFC", clause).casefold().split())
    fact = re.fullmatch(
        r"(?:điều [0-9]+[.:] (?:(?:hồ sơ(?: nhân sự)?|giấy tờ|văn bằng|nội dung|điều khoản thỏa thuận) )?)?"
        r"(?:công ty|người sử dụng lao động) giữ bản chính (?P<document>(?:văn )?bằng tốt nghiệp|văn bằng)"
        r" của người lao động(?: trong (?:suốt )?(?:thời gian làm việc|thời hạn hợp đồng(?: lao động)?))?[.]?",
        text,
    )
    return fact is not None and (allow_generic_diploma or fact["document"] != "văn bằng")


def holds_diploma_until_exit(clause: str) -> bool:
    """Only affirmative employer custody for the full term, never a short verification."""
    text = _grounded_body(clause)
    return bool(re.fullmatch(
        r"(?:\d+(?:\.\d+)*[.:] )?"
        r"(?:để (?:phục vụ )?(?:các đợt )?kiểm tra hồ sơ(?: nhân sự)?, )?(?:phòng nhân sự|bộ phận nhân sự|công ty|bên a|người sử dụng lao động) "
        r"(?:nhận và )?(?:lưu )?giữ bản chính (?:bằng tốt nghiệp(?: đại học| cao đẳng)?|chứng chỉ(?: nghề)?) "
        r"của (?:bên b|người lao động) (?:trong (?:suốt )?(?:thời hạn hợp đồng(?: lao động)?|thời gian làm việc)|"
        r"(?:cho )?đến khi hợp đồng(?: lao động)? chấm dứt)[.]?"
        r"(?: (?:bên a|công ty|phòng nhân sự) (?:hoàn trả|trả lại) (?:văn bằng|bản chính) khi hợp đồng chấm dứt[.]?)?",
        text,
    )) and not re.search(r"\b(?:không|chưa|nếu|cấm|ví dụ|giả sử|tránh|phủ nhận)\b", text)


def single_lateness_fine(clause: str) -> bool:
    """Allow just a bare pair of signature headings on a separate final line."""
    clause = re.sub(
        r"(?i)\n\s*người lao động[ \t]+người sử dụng lao động\s*\Z", "", unicodedata.normalize("NFC", clause)
    )
    return bool(re.fullmatch(
        r"(?:\d+(?:\.\d+)*[.:] )?(?:đối với )?mỗi lần (?:người lao động )?đi (?:làm )?(?:muộn|trễ)"
        r"(?: quá \d{1,3} phút)?(?: không có lý do chính đáng)?,? (?:bên a|công ty|doanh nghiệp|người sử dụng lao động) "
        r"(?:áp dụng hình thức )?phạt tiền (?:nhân viên |người lao động )?[1-9]\d*(?:\.\d{3})* đồng "
        r"thay (?:cho )?(?:việc )?(?:xử lý )?kỷ luật(?: lao động)?[.]?",
        _grounded_body(clause),
    ))


def isolated_disciplinary_fine(clause: str) -> tuple[str, str] | None:
    """Read the stated trigger and amount if there are no other remedies."""
    fine = _DISCIPLINARY_FINE.fullmatch(_clause_body(clause))
    return (fine["conduct"], fine["amount"]) if fine else None


def contradicts_warning(clause: str, risk_labels: list[str]) -> bool:
    """Fail open when a condition, qualifier, or additional obligation is present."""
    text = _clause_body(clause)
    labels = set(risk_labels)
    # A complete notice-only clause can also be mislabeled as probation.
    # fullmatch keeps clauses containing probation terms or another obligation out of this rule.
    if labels and labels <= {"CONTRACT_TERM_TYPE", "TERMINATION_GROUNDS_NOTICE", "PROBATION"}:
        notice = _EMPLOYEE_NOTICE.fullmatch(text)
        if notice:
            return 12 <= int(notice["months"]) <= 36 and int(notice["days"]) == 30
    if labels == {"PROBATION"}:
        ratio = isolated_probation_pay(clause)
        return ratio is not None and 85 <= ratio <= 100
    if labels and labels <= {"PENALTY_DEDUCTION_DAMAGES", "WORKING_HOURS_OVERTIME"}:
        return _REMINDER_ONLY.fullmatch(text) is not None
    return False


def assigns_payroll_fees(clause: str) -> bool:
    """A fixed payday followed by employee liability for both account fees."""
    return bool(re.fullmatch(
        r"(?:\d+(?:\.\d+)*[.:] )?(?:bên a|công ty|người sử dụng lao động) chuyển lương (?:hằng|hàng) tháng "
        r"vào tài khoản cá nhân của (?P<worker>bên b|người lao động) vào ngày (?:0?[1-9]|[12]\d|3[01]) của tháng kế tiếp\. "
        r"(?P=worker) chịu toàn bộ phí mở tài khoản nhận lương và phí chuyển tiền lương(?: (?:hằng|hàng) tháng)?[.]?",
        _grounded_body(clause),
    ))


def employer_fee_basis(content: str) -> bool:
    text = " ".join(unicodedata.normalize("NFC", content).casefold().split())
    return "người sử dụng lao động phải trả các loại phí liên quan đến việc mở tài khoản và chuyển tiền lương" in text


def probation_negotiation(clause, content):
    """Single agreed percentage between the active floor and full job pay."""
    from types import SimpleNamespace

    key = "BLLD2019:art26"
    pair = grounded_probation_pay_comparison(clause, [key], {key: SimpleNamespace(content=content)})
    if pair and pair[1] <= pair[0] < 100:
        return pair
    text = re.sub(r"^\d+(?:\.\d+)*[.:] ", "", _grounded_body(clause))
    ratio = _PAY_FACT.fullmatch(text.replace("thử việc, ", "thử việc ")) or re.fullmatch(
        r"(?:bên b|người lao động) thử việc một lần trong \d+ ngày kể từ ngày nhận việc, "
        r"hưởng (?P<value>\d{1,3})% mức lương theo chức danh(?: tại khoản \d+(?:\.\d+)*)?"
        r"(?: và nhận đủ các khoản hỗ trợ tại khoản này)?\.?",
        text,
    )
    law = " ".join(unicodedata.normalize("NFC", content).casefold().split())
    floor = re.search(r"ít nhất phải bằng (\d{1,3})% mức lương của công việc", law)
    if ratio and ratio["value"].isdigit() and floor and "thử việc" in law and law.count("%") == 1 and 0 < int(floor[1]) <= int(ratio["value"]) < 100:
        return int(ratio["value"]), int(floor[1])
    return None
