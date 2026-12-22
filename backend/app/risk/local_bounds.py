"""Dev local only. Compare a single explicit measure with its active statutory bound."""

import re
from dataclasses import dataclass
from unicodedata import normalize


def norm(text):
    return " ".join(normalize("NFC", text).casefold().split())


def body(text):
    return re.sub(r"^\d+(?:\.\d+)*[.:)] ", "", norm(text)).removesuffix(".")


def single_term(text, titles):
    """A sole numbered term can share a segment with its neutral, standalone article title."""
    first, newline, tail = text.strip().partition("\n")
    if newline and re.match(r"^\d+(?:\.\d+)*[.:)] ", norm(tail)):
        heading = re.fullmatch(r"điều \d+[a-zđ]?[.:] (.+)", norm(first))
        if heading and heading[1] in titles:
            return body(tail)
    return body(text)


def returned(text):
    return bool(
        re.fullmatch(
            r"(?:người sử dụng lao động|bên a|công ty) chỉ (?:kiểm tra|đối chiếu) "
            r"(?:chứng chỉ(?: nghề)?|văn bằng|bằng tốt nghiệp|giấy tờ tùy thân) (?:và|rồi|sau đó) "
            r"(?:trả lại|hoàn trả) bản chính ngay cho (?:người lao động|bên b)",
            body(text),
        )
    )


@dataclass(frozen=True)
class Measure:
    label: str
    subject: str
    value: str
    limit: int
    unit: str
    wording: str
    maximum: bool = False

    @property
    def violation(self):
        n = int(re.match(r"\d+", self.value)[0])
        return n > self.limit if self.maximum else n < self.limit

    @property
    def reason(self):
        relation = "vượt giới hạn" if self.maximum else "thấp hơn mức tối thiểu"
        return f"{self.subject} là {self.value}, {relation} {self.limit}{self.unit}."

    def matches(self, text, data):
        if not isinstance(data, dict) or set(data) != {"quote", "previous"} or data["previous"] != "" or not isinstance(data["quote"], str):
            return False
        span = norm(data["quote"])
        return span in norm(text) and self.value in span


_PARENT = "BLLD2019:art98:cl1"
_WEEKEND = _PARENT + ":ptb"
BOUND_KEYS = ("BLLD2019:art105:cl1", "BLLD2019:art110", _WEEKEND)


def weekly_day_rate(text):
    return re.fullmatch(
        r"(?:mỗi )?giờ làm thêm ban ngày (?:vào |trong )?ngày nghỉ h[ằà]ng tuần được (?:trả|thanh toán)(?: bằng)? "
        r"(\d{1,3} ?%) tiền lương giờ thực trả của công việc đang làm vào ngày (?:làm việc bình )?thường",
        body(text),
    )


def bound(text, key, content):
    if key not in BOUND_KEYS:
        return None
    clause, law = body(text), norm(content)
    if key == "BLLD2019:art105:cl1":
        fact = re.fullmatch(
            r"(?:tổng )?thời (?:gian|giờ) làm việc bình thường(?: là|:)? (\d{1,3} giờ)(?: ?/ ?| (?:mỗi|một|trong một) )tuần"
            r"(?:, (?:chưa kể|không bao gồm|không tính) (?:(?:giờ|thời gian) )?làm thêm(?: giờ)?)?",
            clause,
        )
        if not fact:
            fact = re.fullmatch(
                r"(?:tổng )?thời (?:gian|giờ) làm việc bình thường (?:mỗi|một|trong một) tuần(?: là|:)? (\d{1,3} giờ)"
                r"(?:, (?:chưa kể|không bao gồm|không tính) (?:(?:giờ|thời gian) )?làm thêm(?: giờ)?)?",
                clause,
            )
        if not fact:
            fact = re.fullmatch(
                r"(?:người lao động|nhân viên|bên b) làm việc bình thường (\d{1,3} giờ)(?: ?/ ?| (?:mỗi|một|trong một) )tuần"
                r"(?:, (?:chưa kể|không bao gồm|không tính) (?:(?:giờ|thời gian) )?làm thêm(?: giờ)?)?",
                clause,
            )
        cap = re.fullmatch(r"(?:1\. )?thời giờ làm việc bình thường không quá \d+ giờ trong 0?1 ngày và không quá (\d+) giờ trong 0?1 tuần\.?", law)
        if fact and cap and int(cap[1]) and int(fact[1].split()[0]):
            return Measure(
                "WORKING_HOURS_OVERTIME",
                "Thời giờ làm việc bình thường mỗi tuần",
                fact[1],
                int(cap[1]),
                " giờ",
                f"Thời giờ làm việc bình thường không quá {cap[1]} giờ mỗi tuần và tuân thủ giới hạn theo ngày áp dụng.",
                True,
            )
    if key == "BLLD2019:art110":
        fact = re.fullmatch(
            r"(?:người lao động|bên b|nhân viên|công nhân)(?: làm việc theo ca)? được (?:bố trí )?nghỉ (\d{1,3} giờ) "
            r"trước khi chuyển (?:sang )?ca(?: làm việc)?(?: khác)?",
            clause,
        )
        floor = re.fullmatch(
            r"(?:điều 110\. nghỉ chuyển ca )?người lao động làm việc theo ca được nghỉ ít nhất (\d+) giờ trước khi chuyển sang ca làm việc khác\.?",
            law,
        )
        if fact and floor and int(floor[1]):
            return Measure(
                "REST_AND_LEAVE",
                "Thời gian nghỉ trước khi chuyển ca",
                fact[1],
                int(floor[1]),
                " giờ",
                f"Người lao động làm việc theo ca được nghỉ ít nhất {floor[1]} giờ trước khi chuyển sang ca làm việc khác.",
            )
    if key == _WEEKEND:
        fact = weekly_day_rate(text)
        floor = re.fullmatch(r"(?:b\) )?vào ngày nghỉ hằng tuần, ít nhất bằng (\d{1,3})%[;. ]?", law)
        if fact and floor and int(floor[1]):
            return Measure(
                "WAGE_AMOUNT_COMPONENTS",
                "Mức trả mỗi giờ làm thêm ban ngày vào ngày nghỉ hằng tuần",
                fact[1],
                int(floor[1]),
                "%",
                f"Mỗi giờ làm thêm ban ngày vào ngày nghỉ hằng tuần được trả ít nhất {floor[1]}% tiền lương giờ thực trả "
                "của công việc đang làm vào ngày làm việc bình thường.",
            )
    return None


NOTICE = "BLLD2019:art35:cl1:ptb"


def reduced_notice(text, content):
    """Match a shorter voluntary notice arrangement, not an employer dismissal or an exception."""
    fact = re.fullmatch(
        r"hợp đồng(?: lao động)?(?: xác định thời hạn)?(?: có thời hạn)? (?P<months>[1-9]\d? tháng)[;,] "
        r"(?:nlđ|bên b|người lao động|nhân viên) chỉ cần báo trước (?P<notice>0?[1-9]\d? ngày(?: làm việc)?) khi nghỉ việc",
        body(text),
    )
    rule = re.fullmatch(
        r"(?:b\) )?ít nhất (\d+) ngày nếu làm việc theo hợp đồng lao động xác định thời hạn có thời hạn từ "
        r"(\d+) tháng đến (\d+) tháng[;.]?", norm(content),
    )
    if fact and rule and int(rule[2]) <= int(fact["months"].split()[0]) <= int(rule[3]):
        days = int(fact["notice"].split()[0])
        # Screen for potential disadvantage, never convert working days to calendar days.
        if days < int(rule[1]):
            return fact, rule[1]
    return None


def refine(pool, text, active):
    """Keep the rank and size of the original pool. Only specialize a retrieved parent."""
    point = active.get(NOTICE)
    if point and reduced_notice(text, point.content):
        key = NOTICE.rsplit(":", 1)[0]
        root = active.get(key)
        if (root and root.version == point.version and root.document_id == point.document_id
                and "người lao động có quyền đơn phương chấm dứt hợp đồng lao động" in norm(root.content)
                and all(c.citation_id != NOTICE for c in pool)):
            return tuple(point if c.citation_id == key and c.version == root.version and c.content == root.content else c for c in pool)
    child = active.get(_WEEKEND)
    if not child or any(c.citation_id == _WEEKEND for c in pool) or not bound(text, _WEEKEND, child.content):
        return pool
    parent = active.get(_PARENT)
    if (
        not parent
        or child.document_id != parent.document_id
        or child.version != parent.version
        or "người lao động làm thêm giờ được trả lương" not in norm(parent.content)
    ):
        return pool
    return tuple(child if c.citation_id == _PARENT and c.version == parent.version and c.content == parent.content else c for c in pool)
