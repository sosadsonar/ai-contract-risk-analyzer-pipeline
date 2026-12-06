"""Narrow checks for complete clauses whose facts contradict a Risk warning."""

import re
import unicodedata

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
_PROBATION_PAY_ONLY = re.compile(r"lương thử việc bằng (?P<percent>\d{1,3})\s*% mức lương chính thức\.")
_REMINDER_ONLY = re.compile(
    r"khi người lao động (?:đi muộn|đến muộn), công ty nhắc nhở người lao động "
    r"tuân thủ giờ làm việc\. công ty không phạt tiền, không cắt lương\."
)
_DISCIPLINARY_FINE = re.compile(
    r"mỗi lần người lao động (?P<conduct>đi muộn|đến muộn), công ty phạt "
    r"(?P<amount>\d{1,3}(?:\.\d{3})+|\d+) đồng để xử lý kỷ luật lao động\."
    r"(?: đây là khoản phạt cố định, áp dụng kể cả khi không có thiệt hại tài sản\.)?"
)


def _clause_body(clause: str) -> str:
    text = unicodedata.normalize("NFC", clause).casefold().strip()
    return " ".join(_HEADING.sub("", text, count=1).split())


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
    body = _clause_body(clause)
    pay_only = _PROBATION_PAY_ONLY.fullmatch(body)
    if pay_only is not None:
        return int(pay_only["percent"])
    probation = _PROBATION.fullmatch(body)
    if probation is not None and 1 <= int(probation["days"]) <= 60:
        return int(probation["percent"])
    return None


def isolated_disciplinary_fine(clause: str) -> tuple[str, str] | None:
    """Read the stated trigger and amount if there are no other remedies."""
    fine = _DISCIPLINARY_FINE.fullmatch(_clause_body(clause))
    return (fine["conduct"], fine["amount"]) if fine else None


_MANDATORY_SOCIAL_INSURANCE_CONTEXT = (
    "người lao động là công dân việt nam, làm việc toàn thời gian theo hợp đồng lao động 12 tháng "
    "tại việt nam và thuộc diện tham gia bảo hiểm xã hội bắt buộc. "
)
_CLOSED_CONTROLS = {
    "SOCIAL_INSURANCE": _MANDATORY_SOCIAL_INSURANCE_CONTEXT
    + "công ty đăng ký, đóng đúng phần bảo hiểm xã hội bắt buộc của người sử dụng lao động "
      "và trích đúng phần của người lao động theo luật.",
    "OSH_OBLIGATION": (
        "người lao động làm việc trong khu vực có bụi độc hại, cần sử dụng phương tiện bảo vệ cá nhân. "
        "công ty trang cấp đầy đủ phương tiện bảo vệ cá nhân phù hợp và không thu tiền người lao động."
    ),
}


def is_demo_mandatory_social_insurance_unpaid(clause: str) -> bool:
    """Require the complete synthetic clause with explicit coverage and nonpayment."""
    return _clause_body(clause) == (
        _MANDATORY_SOCIAL_INSURANCE_CONTEXT
        + "công ty không đăng ký và không đóng bảo hiểm xã hội bắt buộc cho người lao động."
    )


def is_demo_compliant_insurance_or_osh(clause: str, risk_labels: list[str]) -> bool:
    """Reject a single warning only for a complete compliant trial clause."""
    return len(risk_labels) == 1 and _CLOSED_CONTROLS.get(risk_labels[0]) == _clause_body(clause)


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
