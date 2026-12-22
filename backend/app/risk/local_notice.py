"""A categorical restriction on leaving work for wage arrears, with its statutory exception."""

import re

from app.risk.local_bounds import body, norm

NOTICE = "BLLD2019:art35:cl2"
ARREARS = NOTICE + ":ptb"
EXCEPTION = "BLLD2019:art97:cl4"
NOTICE_SOURCES = (NOTICE, ARREARS, EXCEPTION)


def restriction(text):
    heading, nl, tail = text.strip().partition("\n")
    if nl and re.fullmatch(r"điều \d+[.:] (?:điều khoản thỏa thuận|chấm dứt hợp đồng|thời hạn báo trước)", norm(heading)):
        text = tail
    return re.fullmatch(
        r"(?:người lao động|nhân viên|bên b) (?:tuyệt đối )?(?P<ban>không được (?:nghỉ việc|đơn phương chấm dứt hợp đồng(?: lao động)?) "
        r"(?:mà )?không (?:cần )?báo trước) khi (?:doanh nghiệp|công ty|người sử dụng lao động|bên a) "
        r"(?P<cause>nợ lương|chậm trả lương|trả lương không đúng thời hạn) (?:dù|kể cả khi) (?P<condition>không có (?:lý do )?bất khả kháng)",
        body(text),
    )


def notice_reason(source, role, catalog):
    if role not in ("EMPLOYEE", "EMPLOYER") or not restriction(source):
        return None
    root, cause, exception = (norm(getattr(catalog.get(k), "content", "")) for k in NOTICE_SOURCES)
    if not (re.fullmatch(r"(?:2\. )?người lao động có quyền đơn phương chấm dứt hợp đồng lao động không cần báo trước "
                         r"trong trường hợp sau đây:?", root)
            and re.fullmatch(r"(?:b\) )?không được trả đủ lương hoặc trả lương không đúng thời hạn, "
                             r"trừ trường hợp quy định tại khoản 4 điều 97 của bộ luật này[;.]?", cause)
            and re.match(r"^(?:4\. )?trường hợp vì lý do bất khả kháng mà người sử dụng lao động đã tìm mọi biện pháp khắc phục "
                         r"nhưng không thể trả lương đúng hạn thì không được chậm quá \d+ ngày[;.]?", exception)):
        return None
    effect = ("Điều khoản buộc bạn báo trước dù bị nợ lương và không có bất khả kháng. " if role == "EMPLOYEE" else
              "Doanh nghiệp buộc người lao động báo trước ngay cả khi nợ lương và không có bất khả kháng. ")
    return (effect + "Khi lương không được trả đúng hạn, người lao động có quyền đơn phương chấm dứt hợp đồng "
            "không cần báo trước, trừ trường hợp tại khoản 4 Điều 97.")
