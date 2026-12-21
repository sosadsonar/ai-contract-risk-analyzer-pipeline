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


def entry_deposit(text):
    return _DEPOSIT.fullmatch(single_term(text, {"tiếp nhận công việc", "nhận việc", "điều kiện nhận việc"}))


def required_deposit(text):
    fact = entry_deposit(text)
    return fact if fact and fact["mandatory"] else None


def entry_document(text):
    return _ORIGINAL.fullmatch(single_term(text, {"hồ sơ", "hồ sơ nhân sự", "hồ sơ nhận việc"}))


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
