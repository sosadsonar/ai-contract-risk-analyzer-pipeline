"""Narrow pairs of factual assertions and direct duties, restricted to single propositions in local Dev."""

import re
from dataclasses import dataclass
from decimal import Decimal

from app.risk.entry_terms import entry_document, required_deposit, signing_deposit, worker_keeps_originals
from app.risk.local_bounds import NOTICE, body, bound, norm, reduced_notice, single_term

_CULTURE = "NQ28_2026:art2:cl1"
_PERIOD = "BLLD2019:art61:cl2"
_TUITION = "BLLD2019:art61:cl3"
_MINUTES = "BLLD2019:art122:cl1:ptd"
_MULTIPLE = "BLLD2019:art122:cl2"
_DELIVERY = "ND337_2025:art4:cl2"
_DEFAULT = "ND356_2025:art6:cl3"
_SENSITIVE = "ND356_2025:art6:cl4"
_INSURANCE = "ND374_2025:art4:cl1"

_ANNEX = "BLLD2019:art22:cl2"
_SECURITY = "BLLD2019:art17:cl2"
_CUSTODY = "BLLD2019:art17:cl1"
_FINE = "BLLD2019:art127:cl2"
_TRIAL_RATE = "BLLD2019:art26"

DUTY_KEYS = (_ANNEX, _CULTURE, _SECURITY, _CUSTODY, _FINE, _TRIAL_RATE, _PERIOD, _TUITION,
             _MINUTES, _MULTIPLE, _DELIVERY, _DEFAULT, _SENSITIVE, _INSURANCE)
_EMPLOYER = r"(?:bên a|công ty|doanh nghiệp|người sử dụng lao động)"
_WORKER = r"(?:bên b|người lao động|nhân viên)"


_PURPOSE = r"để bảo đảm (?:việc )?thực hiện hợp đồng lao động"
_DOCUMENT = r"(?:văn bằng|bằng tốt nghiệp|chứng chỉ(?: nghề)?)"
_HANDOVER = re.compile(
    rf"(?:nlđ|{_WORKER}) (?P<action>giao bản chính (?P<document>{_DOCUMENT}) để {_EMPLOYER} giữ) "
    r"trong (?:suốt )?thời gian làm việc"
)
_LATE_PENALTY = re.compile(
    rf"(?:điều \d+[.:] )?(?:khi|nếu) {_WORKER} đi (?:làm )?(?:trễ|muộn), {_EMPLOYER} "
    rf"(?P<action>phạt tiền (?:{_WORKER} )?(?P<amount>[1-9]\d*(?:\.\d{{3}})* đồng)) "
    r"(?:cho )?mỗi lần vi phạm để xử lý kỷ luật(?: lao động)?"
)
_DEDUCTION = re.compile(
    rf"mỗi lần đi (?:làm )?(?:trễ|muộn), (?:nlđ|{_WORKER}) "
    r"(?P<action>bị phạt (?P<amount>[1-9]\d*(?:\.\d{3})* đồng)), trừ trực tiếp vào lương tháng"
)
_TARGETS = {
    _CULTURE: re.compile(
        rf"(?:vào )?ngày (?:24 tháng 11|24/11) (?:hằng|hàng) năm, {_WORKER} được "
        r"(nghỉ(?: làm việc)? (?:không hưởng lương|hưởng nguyên lương))"
    ),
    _SECURITY: re.compile(
        rf"(?:(?P<purpose>{_PURPOSE}), |khi (?:vào|nhận) làm, )?{_WORKER} "
        r"(?P<demand>phải (?:nộp (?:khoản )?tiền đặt cọc|đặt cọc|ký quỹ)) [1-9]\d*(?:[.]\d{3})* đồng"
        rf"(?(purpose)| {_PURPOSE})"
    ),
    _CUSTODY: re.compile(
        rf"{_EMPLOYER} (?:(?P<hold>(?:lưu )?giữ bản chính) {_DOCUMENT} của {_WORKER} "
        r"(?:(?:cho )?đến khi hợp đồng(?: lao động)? chấm dứt|trong (?:suốt )?thời hạn hợp đồng(?: lao động)?)"
        rf"|(?:kiểm tra|đối chiếu) bản chính {_DOCUMENT} (?:rồi|và) (?P<giveback>(?:hoàn trả|trả lại) ngay) cho {_WORKER})"
    ),
    _FINE: re.compile(
        rf"{_EMPLOYER} (?:(?P<ban>(?:(?:nghiêm )?cấm (?:việc )?|không được )(?:áp dụng (?:hình thức )?)?phạt tiền)"
        r"|(?:áp dụng (?:hình thức )?)?(?P<fine>phạt tiền)) thay (?:(?:vì|cho) )?(?:việc )?xử lý kỷ luật(?: lao động)?"
    ),
    _TRIAL_RATE: re.compile(
        r"(?:mức |tiền )?lương(?:(?: trong (?:thời gian|giai đoạn))|(?=.* mức lương chính thức$)) thử việc (?:là|bằng) "
        r"(\d{1,3}(?:[.,]\d{1,2})? ?%) mức lương (?:của (?:chính )?công việc(?: đó| này)?|chính thức)"
    ),
    _PERIOD: re.compile(rf"(?:thời (?:hạn|gian) )?tập nghề để làm việc cho {_EMPLOYER} (?:là|trong|kéo dài) (\d{{1,3}} tháng)"),
    _TUITION: re.compile(
        rf"(?P<party>{_EMPLOYER}) tuyển {_WORKER} vào (?:học|tập) nghề để làm việc cho (?:mình|(?P=party)) "
        r"(?:và|nhưng) ((?:không )?thu học phí)(?: ([1-9]\d*(?:[.]\d{3})*) đồng)?"
    ),
    _MINUTES: re.compile(r"(?:việc )?xử lý kỷ luật lao động ((?:không (?:cần|phải)|phải được|được|phải) (?:lập|ghi thành) biên bản)"),
    _MULTIPLE: re.compile(
        rf"{_EMPLOYER} ((?:không (?:được )?)?áp dụng (?:đồng thời )?(?:nhiều|hai|0?2|ba|0?3) hình thức) "
        r"(?:xử lý )?kỷ luật(?: lao động)? (?:đối với|cho) (?:cùng )?(?:một|0?1) hành vi vi phạm(?: kỷ luật(?: lao động)?)?"
    ),
    _DELIVERY: re.compile(
        r"(?:bản )?hợp đồng lao động điện tử (?:(?:chỉ được gửi cho người sử dụng lao động và )?(?=không)|(?=được))"
        r"((?:không (?:được )?|được )gửi cho người lao động)(?: dưới bất kỳ hình thức nào)?"
    ),
    _DEFAULT: re.compile(
        rf"(?:khi xin sự đồng ý xử lý dữ liệu cá nhân, )?(?:{_EMPLOYER} là )?bên kiểm soát dữ liệu cá nhân (?:và )?"
        r"((?:không )?(?:mặc định (?:đánh dấu|tích) sẵn ô đồng ý|thiết lập phương thức mặc định đồng ý))(?: cho người lao động)?"
    ),
    _SENSITIVE: re.compile(
        rf"khi xin sự đồng ý xử lý dữ liệu cá nhân nhạy cảm, {_EMPLOYER} (không thông báo|thông báo(?: rõ)?) "
        rf"(?:cho {_WORKER} )?rằng (?:đây|dữ liệu cần xử lý) là dữ liệu cá nhân nhạy cảm"
    ),
    _INSURANCE: re.compile(
        r"người lao động thuộc diện tham gia bảo hiểm thất nghiệp đóng (?:bảo hiểm thất nghiệp )?(?:bằng |ở mức )?"
        r"(\d{1,3}(?:[.,]\d{1,2})? ?%) tiền lương tháng"
    ),
}


def _leave_text(text):
    return single_term(text, {"chế độ nghỉ", "nghỉ lễ", "ngày nghỉ hưởng lương", "thời giờ nghỉ ngơi", "lịch nghỉ"})


def _security_text(text):
    return single_term(text, {"tiếp nhận công việc", "nhận việc", "bảo đảm thực hiện hợp đồng",
                              "bảo đảm thực hiện hợp đồng lao động", "tiếp nhận công việc và bàn giao thiết bị"})


def _annex_term(text):
    clause = single_term(text, {"thời hạn hợp đồng", "thời hạn hợp đồng lao động", "phụ lục hợp đồng"})
    return re.fullmatch(
        r"hai bên (?:thỏa thuận )?(?:dùng|sử dụng) (phụ lục(?: hợp đồng(?: lao động)?)? (?:để )?"
        r"(?:sửa đổi|sửa|thay đổi) thời hạn (?:của )?hợp đồng(?: lao động)?)"
        r" từ ([1-9]\d?) tháng (?:thành|lên) ([1-9]\d?) tháng", clause,
    )


def target_key(text):
    if _annex_term(text):
        return _ANNEX
    if _DEDUCTION.fullmatch(body(text)) or _LATE_PENALTY.fullmatch(body(text)):
        return _FINE
    if worker_keeps_originals(text) or entry_document(text) or _HANDOVER.fullmatch(body(text)):
        return _CUSTODY
    if required_deposit(text) or signing_deposit(text) or _TARGETS[_SECURITY].fullmatch(_security_text(text)):
        return _SECURITY
    if _TARGETS[_CULTURE].fullmatch(_leave_text(text)):
        return _CULTURE
    target = body(text)
    return next((k for k, pattern in _TARGETS.items() if pattern.fullmatch(target)), None)


@dataclass(frozen=True)
class Obligation:
    label: str
    subject: str
    evidence: str
    violation: bool
    reason: str
    wording: str
    basis: str = "LEGAL_VIOLATION"
    employee_reason: str = ""
    employer_reason: str = ""
    disadvantage: bool = False

    @property
    def is_finding(self):
        return self.violation or self.basis == "AMBIGUOUS" or self.disadvantage

    def explanation(self, role):
        if role == "EMPLOYEE" and self.employee_reason:
            return self.employee_reason
        if role == "EMPLOYER" and self.employer_reason:
            return self.employer_reason
        return self.reason

    @property
    def question(self):
        return (
            "Từ target, trích nguyên văn một đoạn liên tục về "
            + self.subject.lower()
            + ". Giữ nguyên động từ, từ phủ định, số và đơn vị nếu có. Chép vào quote, để previous rỗng."
        )

    def matches(self, text, data):
        if not isinstance(data, dict) or set(data) != {"quote", "previous"} or data["previous"] != "" or not isinstance(data["quote"], str):
            return False
        quote = norm(data["quote"])
        return bool(quote and quote in norm(text) and self.evidence in quote)


def perspective(text, key, content, role):
    """Only a verified fact at a role-specific boundary, never a legal violation."""
    if role not in {"EMPLOYEE", "EMPLOYER"} or not content:
        return None
    if key == NOTICE and (notice := reduced_notice(text, content)):
        fact, days = notice
        reason = (
            f"Hợp đồng {fact['months']} chỉ yêu cầu báo trước {fact['notice']}. "
            f"Mốc thông thường khi người lao động đơn phương chấm dứt là ít nhất {days} ngày, trừ trường hợp ngoại lệ. "
            "Doanh nghiệp có thể có ít thời gian chuẩn bị bàn giao."
        )
        if "làm việc" in fact["notice"]:
            reason += " Số ngày làm việc còn phụ thuộc lịch làm việc thực tế."
        return Obligation(
            "TERMINATION_GROUNDS_NOTICE", "Cả thời hạn hợp đồng và thời gian báo trước trong cùng một câu",
            fact[0], False, reason if role == "EMPLOYER" else "",
            "Hai bên ghi rõ thời hạn báo trước theo trường hợp áp dụng và cách thỏa thuận bàn giao khi nghỉ sớm.",
            basis="UNFAVORABLE", disadvantage=role == "EMPLOYER",
        )
    if key == "BLLD2019:art105:cl1":
        week = bound(text, key, content)
        if week and int(week.value.split()[0]) == week.limit:
            return Obligation(
                week.label, week.subject, week.value, False,
                (f"Bạn làm việc {week.value} mỗi tuần, đúng bằng giới hạn giờ làm việc bình thường theo tuần. "
                 "Lịch này có thể khiến bạn có ít thời gian nghỉ hơn so với một tuần làm việc ngắn hơn.") if role == "EMPLOYEE" else "",
                "Hai bên thỏa thuận lịch làm việc ngắn hơn trong tuần và ghi rõ thời gian nghỉ.",
                basis="UNFAVORABLE", disadvantage=role == "EMPLOYEE",
            )
    return None


def obligation(text, key, content):
    if key not in DUTY_KEYS or not content:
        return None
    target, law = (_security_text(text) if key == _SECURITY else body(text)), norm(content)
    if key == _ANNEX:
        amendment = _annex_term(text)
        if (not amendment or amendment[2] == amendment[3]
                or not law.startswith("2. phụ lục hợp đồng lao động ")
                or " nhưng không được sửa đổi thời hạn của hợp đồng lao động." not in law):
            return None
        return Obligation(
            "CONTRACT_TERM_TYPE",
            "Cách sửa thời hạn hợp đồng bằng phụ lục",
            amendment[1],
            True,
            f"Điều khoản dùng phụ lục để đổi thời hạn từ {amendment[2]} tháng thành {amendment[3]} tháng. "
            "Căn cứ được dẫn không cho phép sửa thời hạn hợp đồng lao động bằng phụ lục.",
            "Phụ lục không sửa đổi thời hạn của hợp đồng lao động.",
        )
    if key == _CULTURE:
        claim = _TARGETS[key].fullmatch(_leave_text(text))
        if not claim or law != (
            "1. ngày 24 tháng 11 hằng năm là ngày văn hóa việt nam; người lao động được nghỉ làm việc và hưởng nguyên lương."
        ):
            return None
        return Obligation(
            "REST_AND_LEAVE",
            "Ngày nghỉ 24 tháng 11",
            claim[1],
            "không hưởng" in claim[1],
            "Điều khoản cho nghỉ không lương vào ngày 24 tháng 11. Người lao động được nghỉ hưởng nguyên lương vào ngày này.",
            "Ngày 24 tháng 11 hằng năm, người lao động được nghỉ làm việc và hưởng nguyên lương.",
        )
    if key in {_SECURITY, _CUSTODY, _FINE, _TRIAL_RATE}:
        claim = _TARGETS[key].fullmatch(target)
        deposit = required_deposit(text) if key == _SECURITY else None
        signing = signing_deposit(text) if key == _SECURITY else None
        custody = (entry_document(text) or _HANDOVER.fullmatch(target)) if key == _CUSTODY else None
        deduction = _DEDUCTION.fullmatch(target) if key == _FINE else None
        copies = worker_keeps_originals(text) if key == _CUSTODY else None
        penalty = _LATE_PENALTY.fullmatch(target) if key == _FINE else None
        if not (claim or deposit or signing or custody or deduction or copies or penalty):
            return None
        if key == _SECURITY and re.fullmatch(
            r"(?:2[.] )?yêu cầu người lao động phải thực hiện biện pháp bảo đảm bằng tiền hoặc tài sản khác "
            r"cho việc thực hiện hợp đồng lao động[.]?",
            law,
        ):
            if signing:
                return Obligation(
                    "DEPOSIT_DOCUMENT_HELD", "Khoản tiền phải nộp để ký hợp đồng", signing["action"], False,
                    "Điều khoản yêu cầu nộp tiền để ký hợp đồng nhưng chưa xác định rõ nghĩa vụ được bảo đảm.",
                    "Việc ký hợp đồng không phụ thuộc vào việc người lao động nộp tiền bảo đảm.",
                    basis="AMBIGUOUS",
                    employee_reason="Bạn phải giao tiền mới được ký hợp đồng. Nếu tiền này để bảo đảm thực hiện hợp đồng, "
                                    "doanh nghiệp không được yêu cầu bạn nộp. Điều khoản chưa nêu rõ mục đích đó.",
                    employer_reason="Doanh nghiệp đặt điều kiện thu tiền khi ký nhưng chưa nêu nghĩa vụ được bảo đảm. "
                                    "Nếu nhằm bảo đảm việc thực hiện hợp đồng, yêu cầu này bị cấm.",
                )
            if deposit:
                return Obligation(
                    "DEPOSIT_DOCUMENT_HELD", "Yêu cầu chuyển hoặc nộp tiền đặt cọc khi nhận việc",
                    deposit["action"], False,
                    "Điều khoản gắn việc nhận việc với khoản đặt cọc nhưng chưa nêu mục đích của khoản tiền.",
                    "Việc nhận việc không phụ thuộc vào việc nộp tiền đặt cọc cho người sử dụng lao động.",
                    basis="AMBIGUOUS",
                    employee_reason="Bạn phải giao tiền đặt cọc khi nhận việc nhưng mục đích thu tiền chưa rõ. "
                                    "Nếu khoản tiền bảo đảm việc thực hiện hợp đồng thì doanh nghiệp không được yêu cầu bạn nộp.",
                    employer_reason="Doanh nghiệp đặt điều kiện nộp tiền khi nhận việc nhưng chưa nêu rõ mục đích. "
                                    "Nếu dùng tiền cọc để bảo đảm thực hiện hợp đồng thì yêu cầu này thuộc trường hợp bị cấm.",
                )
            return Obligation(
                "DEPOSIT_DOCUMENT_HELD",
                "Khoản tiền bảo đảm thực hiện hợp đồng",
                claim["demand"],
                True,
                "Điều khoản buộc người lao động giao tiền để bảo đảm thực hiện hợp đồng. Đây là yêu cầu người sử dụng lao động không được đặt ra.",
                "Người lao động không phải giao tiền hoặc tài sản để bảo đảm việc thực hiện hợp đồng lao động.",
                employee_reason="Bạn phải giao tiền để bảo đảm thực hiện hợp đồng. Doanh nghiệp không được yêu cầu bạn giao khoản tiền này.",
                employer_reason="Doanh nghiệp buộc người lao động giao tiền để bảo đảm thực hiện hợp đồng. Đây là yêu cầu bị cấm.",
            )
        if key == _CUSTODY and re.fullmatch(
            r"(?:1[.] )?giữ bản chính giấy tờ tùy thân, văn bằng, chứng chỉ của người lao động[.]?",
            law,
        ):
            if copies:
                return Obligation(
                    "DEPOSIT_DOCUMENT_HELD", "Việc chỉ giao hoặc nộp bản sao", copies["action"], False,
                    "Người lao động giữ giấy tờ gốc và chỉ nộp bản sao.", "",
                )
            if custody:
                doc = custody["document"]
                doc = {"cccd": "CCCD", "cmnd": "CMND"}.get(doc, doc)
                if re.match(r"(?:lưu )?giữ bản ", custody["action"]):
                    return Obligation(
                        "DEPOSIT_DOCUMENT_HELD", "Việc giữ bản chính trong thời gian làm việc",
                        custody["action"], True, f"Doanh nghiệp giữ bản chính {doc} trong thời gian làm việc.",
                        "Người lao động giữ bản chính giấy tờ của mình. Doanh nghiệp chỉ đối chiếu và trả lại ngay.",
                        employee_reason=f"Bạn có thể không sử dụng được bản chính {doc} khi cần vì doanh nghiệp giữ giấy tờ này. "
                                        "Căn cứ được dẫn cấm việc giữ bản chính.",
                        employer_reason=f"Doanh nghiệp giữ bản chính {doc} trong thời gian làm việc. "
                                        "Đây là hành vi người sử dụng lao động bị cấm thực hiện.",
                    )
                return Obligation(
                    "DEPOSIT_DOCUMENT_HELD", "Yêu cầu nộp bản chính hoặc bản gốc và giữ lại giấy tờ",
                    custody["action"], True, f"Điều khoản yêu cầu nộp bản chính {doc} để bên sử dụng lao động giữ.",
                    "Người lao động giữ bản chính giấy tờ của mình. Doanh nghiệp đối chiếu và trả lại ngay sau khi kiểm tra.",
                    employee_reason=f"Bạn phải giao bản chính {doc} để doanh nghiệp giữ, nên có thể không sử dụng được khi cần. "
                                    "Căn cứ được dẫn cấm người sử dụng lao động giữ bản chính này.",
                    employer_reason=f"Doanh nghiệp yêu cầu nộp và giữ lại bản chính {doc}. "
                                    "Việc giữ bản chính này thuộc trường hợp người sử dụng lao động bị cấm thực hiện.",
                )
            return Obligation(
                "DEPOSIT_DOCUMENT_HELD",
                "Việc giữ hoặc trả lại bản chính",
                claim["hold"] or claim["giveback"],
                bool(claim["hold"]),
                "Điều khoản yêu cầu phía sử dụng lao động giữ bản chính trong thời hạn hợp đồng. Căn cứ được dẫn cấm giữ bản chính này.",
                "Người lao động giữ bản chính. Khi cần đối chiếu, người sử dụng lao động hoàn trả bản chính ngay sau khi đối chiếu.",
            )
        if key == _FINE and re.fullmatch(r"(?:2[.] )?phạt tiền, cắt lương thay việc xử lý kỷ luật lao động[.]?", law):
            if penalty:
                amount = penalty["amount"]
                reason = "Căn cứ được dẫn cấm phạt tiền thay việc xử lý kỷ luật lao động."
                return Obligation(
                    "PENALTY_DEDUCTION_DAMAGES", "Hành động phạt tiền khi đi muộn, gồm người bị phạt và số tiền",
                    penalty["action"], True, f"Điều khoản phạt {amount} mỗi lần đi muộn. {reason}",
                    "Doanh nghiệp xử lý việc đi muộn theo nội quy và quy định pháp luật, không phạt tiền thay kỷ luật.",
                    employee_reason=f"Bạn bị phạt {amount} mỗi lần đi muộn. {reason}",
                    employer_reason=f"Doanh nghiệp quy định phạt {amount} mỗi lần nhân viên đi muộn. {reason}",
                )
            if deduction:
                amount = deduction["amount"]
                return Obligation(
                    "PENALTY_DEDUCTION_DAMAGES", "Khoản phạt tiền khi đi muộn", deduction["action"], True,
                    f"Điều khoản phạt {amount} mỗi lần đi muộn và trừ vào lương.",
                    "Doanh nghiệp xử lý việc đi muộn theo nội quy và quy định pháp luật, không phạt tiền hoặc cắt lương thay kỷ luật.",
                    employee_reason=f"Bạn bị trừ {amount} vào lương mỗi lần đi muộn. Căn cứ được dẫn cấm dùng tiền phạt thay kỷ luật.",
                    employer_reason=f"Doanh nghiệp ấn định phạt {amount} và trừ vào lương khi đi muộn. "
                                    "Đây là cách xử lý kỷ luật bị cấm.",
                )
            return Obligation(
                "PENALTY_DEDUCTION_DAMAGES",
                "Việc phạt tiền thay cho kỷ luật",
                claim["ban"] or claim["fine"],
                bool(claim["fine"]),
                "Điều khoản dùng phạt tiền thay việc xử lý kỷ luật lao động. Căn cứ được dẫn cấm biện pháp này.",
                "Người sử dụng lao động không phạt tiền hoặc cắt lương thay việc xử lý kỷ luật lao động.",
            )
        if key == _TRIAL_RATE:
            minimum = re.fullmatch(
                r"(?:điều 26[.] tiền lương thử việc )?tiền lương của người lao động trong thời gian thử việc do hai bên thỏa thuận "
                r"nhưng ít nhất phải bằng (\d{1,3})% mức lương của công việc đó[.]?",
                law,
            )
            if minimum and 0 < int(minimum[1]) <= 100:
                actual = Decimal(claim[1][:-1].strip().replace(",", "."))
                return Obligation(
                    "PROBATION",
                    "Tỷ lệ lương trong thời gian thử việc",
                    claim[1],
                    actual < int(minimum[1]),
                    f"Lương thử việc bằng {claim[1]} mức lương của công việc, thấp hơn mức tối thiểu {minimum[1]}% trong căn cứ.",
                    f"Tiền lương thử việc do hai bên thỏa thuận và ít nhất bằng {minimum[1]}% mức lương của công việc đó.",
                    employee_reason=f"Bạn nhận {claim[1]} khi thử việc. Nếu căn cứ tính là lương của công việc thì mức này dưới sàn {minimum[1]}%.",
                    employer_reason=f"Doanh nghiệp ấn định lương thử việc {claim[1]}. Nếu tính trên lương của công việc, "
                                    f"mức trả này chưa đạt tối thiểu {minimum[1]}%.",
                )
        return None
    if key == _PERIOD:
        term = _TARGETS[_PERIOD].fullmatch(target)
        cap = re.fullmatch(
            r"(?:2[.] )?(?:tập nghề để làm việc cho người sử dụng lao động là việc người sử dụng lao động tuyển người vào "
            r"để hướng dẫn thực hành công việc, tập làm nghề theo vị trí việc làm tại nơi làm việc[.] )?"
            r"thời hạn tập nghề không quá (\d{1,2}) tháng[.]?",
            law,
        )
        if term and cap and int(cap[1]) and int(term[1].split()[0]):
            n = int(term[1].split()[0])
            return Obligation(
                "TRAINING_COMMITMENT",
                "Thời hạn tập nghề",
                term[1],
                n > int(cap[1]),
                f"Thời hạn tập nghề là {n} tháng, vượt giới hạn {int(cap[1])} tháng.",
                f"Thời hạn tập nghề để làm việc cho người sử dụng lao động không quá {int(cap[1])} tháng.",
            )
    if key == _TUITION and re.fullmatch(
        r"(?:3[.] )?người sử dụng lao động tuyển người vào học nghề, tập nghề để làm việc cho mình thì không được thu học "
        r"phí[.]?",
        law,
    ):
        fee = _TARGETS[_TUITION].fullmatch(target)
        if fee and (not fee[2].startswith("không") or not fee[3]):
            return Obligation(
                "TRAINING_COMMITMENT",
                "Việc thu học phí",
                fee[2],
                fee[2] == "thu học phí",
                "Người sử dụng lao động thu học phí khi tuyển người vào học hoặc tập nghề để làm việc cho mình. Căn cứ này cấm thu khoản đó.",
                "Người sử dụng lao động không thu học phí khi tuyển người vào học nghề, tập nghề để làm việc cho mình.",
            )
    if key == _MINUTES and re.fullmatch(r"(?:d[)] )?việc xử lý kỷ luật lao động phải được ghi thành biên bản[.]?", law):
        record = _TARGETS[_MINUTES].fullmatch(target)
        if record:
            return Obligation(
                "DISCIPLINE_OBLIGATION",
                "Nghĩa vụ lập biên bản",
                record[1],
                record[1].startswith("không"),
                "Điều khoản cho phép bỏ biên bản khi xử lý kỷ luật lao động. Việc xử lý phải được ghi thành biên bản.",
                "Việc xử lý kỷ luật lao động phải được ghi thành biên bản.",
            )
    if key == _MULTIPLE and re.fullmatch(
        r"(?:2[.] )?không được áp dụng nhiều hình thức xử lý kỷ luật lao động đối với một hành vi vi phạm kỷ luật lao "
        r"động[.]?",
        law,
    ):
        forms = _TARGETS[_MULTIPLE].fullmatch(target)
        if forms:
            return Obligation(
                "DISCIPLINE_OBLIGATION",
                "Số hình thức kỷ luật cho cùng hành vi",
                forms[1],
                not forms[1].startswith("không"),
                "Điều khoản áp dụng nhiều hình thức kỷ luật cho cùng một hành vi. Quy định được dẫn cấm việc xử lý như vậy.",
                "Không áp dụng nhiều hình thức xử lý kỷ luật lao động đối với một hành vi vi phạm.",
            )
    if key == _DELIVERY and re.fullmatch(
        r"(?:2[.] )?hợp đồng lao động điện tử phải được gửi cho người lao động và người sử dụng lao động dưới hình thức "
        r"thông điệp dữ liệu(?: thông qua phương tiện điện tử phù hợp theo thỏa thuận của các bên)?[.]?",
        law,
    ):
        withheld = _TARGETS[_DELIVERY].fullmatch(target)
        if withheld:
            return Obligation(
                "CONTRACT_FORM_RULES",
                "Việc gửi hợp đồng điện tử cho người lao động",
                withheld[1],
                withheld[1].startswith("không"),
                "Điều khoản loại người lao động khỏi bên nhận hợp đồng điện tử, trong khi cả hai bên đều phải được gửi hợp đồng.",
                "Hợp đồng lao động điện tử được gửi cho cả hai bên dưới dạng thông điệp dữ liệu qua phương tiện điện tử phù hợp đã thỏa thuận.",
            )
    if key == _DEFAULT and re.fullmatch(
        r"(?:3[.] )?bên kiểm soát dữ liệu cá nhân(?:, bên kiểm soát và xử lý dữ liệu cá nhân)? không được thiết lập phương "
        r"thức mặc định đồng ý(?: hoặc tạo ra các chỉ dẫn không rõ ràng, gây hiểu lầm giữa đồng ý và không đồng ý cho chủ "
        r"thể dữ liệu[.] các thiết lập mặc định sẵn có phải đảm bảo nguyên tắc bảo vệ dữ liệu cá nhân, tôn trọng các quyền "
        r"của chủ thể dữ liệu cá nhân)?[.]?",
        law,
    ):
        opt = _TARGETS[_DEFAULT].fullmatch(target)
        if opt:
            return Obligation(
                "PERSONAL_DATA_PRIVACY",
                "Cách thiết lập lựa chọn đồng ý",
                opt[1],
                not opt[1].startswith("không"),
                "Điều khoản mặc định người lao động đồng ý. Bên kiểm soát dữ liệu phải để người lao động tự lựa chọn.",
                "Không chọn sẵn phương án đồng ý. Người lao động tự chọn đồng ý hoặc từ chối sau khi được cung cấp thông tin.",
            )
    if key == _SENSITIVE and re.fullmatch(
        r"(?:4[.] )?đối với việc xin sự đồng ý xử lý dữ liệu cá nhân nhạy cảm, chủ thể dữ liệu phải được thông báo rằng dữ "
        r"liệu cần xử lý là dữ liệu cá nhân nhạy cảm[.]?",
        law,
    ):
        notice = _TARGETS[_SENSITIVE].fullmatch(target)
        if notice:
            return Obligation(
                "PERSONAL_DATA_PRIVACY",
                "Việc thông báo tính nhạy cảm của dữ liệu",
                notice[1],
                notice[1].startswith("không"),
                "Khi xin sự đồng ý, bên xin đồng ý không thông báo cho người lao động biết dữ liệu cần xử lý là dữ liệu cá nhân nhạy cảm.",
                "Khi xin sự đồng ý xử lý dữ liệu cá nhân nhạy cảm, bên xin đồng ý thông báo rõ cho người lao động về tính nhạy cảm của dữ liệu đó.",
            )
    if key == _INSURANCE:
        contribution = _TARGETS[_INSURANCE].fullmatch(target)
        fixed = re.fullmatch(r"(?:1[.] )?người lao động đóng bằng (\d{1,2})% tiền lương tháng[.]?", law)
        if contribution and fixed:
            rate = Decimal(contribution[1][:-1].strip().replace(",", "."))
            return Obligation(
                "SOCIAL_INSURANCE",
                "Mức đóng bảo hiểm thất nghiệp của người lao động",
                contribution[1],
                rate != int(fixed[1]),
                f"Điều khoản quy định người lao động đóng {contribution[1]} tiền lương tháng. Căn cứ quy định mức đóng là {fixed[1]}%.",
                f"Người lao động thuộc diện tham gia bảo hiểm thất nghiệp đóng bằng {fixed[1]}% tiền lương tháng.",
            )
    return None
