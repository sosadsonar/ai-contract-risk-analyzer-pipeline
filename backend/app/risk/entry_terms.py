"""Separate a search topic from a verifiable, single job-entry obligation."""
import re

from app.risk.local_bounds import body, norm, single_term

_EMPLOYER = r"(?:công ty|doanh nghiệp|người sử dụng lao động|bên a)"
_WORKER = r"(?:người lao động|nhân viên|bên b)"
_WHEN = r"(?:(?:trước )?khi|để được) nhận việc"
_DEPOSIT = re.compile(
    rf"(?P<lead>{_WHEN}, )?{_WORKER} (?P<action>(?P<mandatory>phải )?(?:chuyển|nộp) (?:khoản )?tiền đặt cọc) "
    rf"cho {_EMPLOYER}(?(lead)| {_WHEN})"
)
_ORIGINAL = re.compile(
    rf"{_EMPLOYER} yêu cầu (?:{_WORKER} )?(?P<action>nộp bản (?:gốc|chính) "
    r"(?P<document>chứng chỉ(?: nghề)?|văn bằng|bằng tốt nghiệp|giấy tờ tùy thân|hộ chiếu|cccd|cmnd|(?:thẻ )?căn cước(?: công dân)?) "
    rf"(?:(?:để|và) |cho {_EMPLOYER} )?(?:lưu )?giữ(?: lại)?)(?: trong hồ sơ(?: nhân sự)?)?"
)


_SIGNING = re.compile(
    rf"{_WORKER} (?P<action>phải (?:giao|nộp|chuyển) (?:khoản )?tiền (?:bảo đảm|đặt cọc)) "
    r"(?:(?:[1-9]\d*(?:\.\d{3})*|(?:một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười) (?:triệu|trăm nghìn)) đồng )?"
    r"để (?:được )?(?:ký|giao kết) hợp đồng(?: lao động)?"
)
_RETENTION = re.compile(
    rf"trong (?:suốt )?thời gian làm việc, (?:{_EMPLOYER}|phòng nhân sự|bộ phận nhân sự) "
    r"(?P<action>(?:lưu )?giữ bản (?:chính|gốc) (?P<document>chứng chỉ(?: nghề)?|văn bằng|bằng tốt nghiệp)) "
    rf"của {_WORKER}"
)
_TRANSFER = re.compile(
    rf"(?P<actor>{_EMPLOYER}) yêu cầu (?:{_WORKER} )?(?P<action>(?:nộp|giao) bản (?:chính|gốc) "
    r"(?P<document>chứng chỉ(?: nghề)?|văn bằng|bằng tốt nghiệp) để (?P=actor) giữ) "
    r"(?:(?:cho )?đến khi nghỉ việc|trong (?:suốt )?thời gian thực hiện hợp đồng(?: lao động)?)"
)


def _entry_body(text):
    header, nl, tail = text.strip().partition("\n")
    if nl and re.fullmatch(r"điều \d+[.:] (?:điều khoản thỏa thuận|thỏa thuận chung|hồ sơ nhân sự|giấy tờ|điều kiện nhận việc)", norm(header)):
        return body(tail)
    return re.sub(r"^điều \d+[.:] ", "", body(text))


def worker_keeps_originals(text):
    return re.fullmatch(
        rf"{_WORKER} giữ (?:toàn bộ )?(?:giấy tờ gốc|bản chính giấy tờ) của mình và "
        r"(?P<action>chỉ (?:giao|nộp) bản sao) (?:văn bằng|chứng chỉ(?: nghề)?|bằng tốt nghiệp|giấy tờ tùy thân)",
        _entry_body(text),
    )


def signing_deposit(text):
    return _SIGNING.fullmatch(_entry_body(text))


def entry_deposit(text):
    return _DEPOSIT.fullmatch(single_term(text, {"tiếp nhận công việc", "nhận việc", "điều kiện nhận việc"}))


def required_deposit(text):
    fact = entry_deposit(text)
    return fact if fact and fact["mandatory"] else None


def entry_document(text):
    term = _entry_body(text)
    return (_RETENTION.fullmatch(term) or _TRANSFER.fullmatch(term) or _ORIGINAL.fullmatch(term)
            or _ORIGINAL.fullmatch(single_term(text, {"hồ sơ", "hồ sơ nhân sự", "hồ sơ nhận việc"})))


def entry_topics(text, labels):
    if entry_deposit(text):
        return text + " biện pháp bảo đảm bằng tiền hoặc tài sản khác cho việc thực hiện hợp đồng lao động", labels
    # A clause may also describe another subject. One complete sentence
    # suffices for retrieval, never for a conclusion on the entire clause.
    if "WORKING_CONDITIONS" not in labels and (
        entry_document(text) or any(_ORIGINAL.fullmatch(body(s)) for s in re.split(r"(?<=[.;]) ", norm(text)))
    ):
        return text, [*labels, "WORKING_CONDITIONS"]
    return text, labels
