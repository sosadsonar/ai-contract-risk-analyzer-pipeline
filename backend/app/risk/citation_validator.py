"""Citation Validator (TDD §15.4, INV-06, C-15 a).

Với mỗi rủi ro: giữ citation thuộc candidate_ids của CHÍNH clause đó VÀ có hiệu lực tại ngày phân tích
trong corpus đóng; citation ngoài candidate chỉ được đếm (log số lượng, không text) rồi lọc. Hết citation
hợp lệ ⇒ evidence_status = INSUFFICIENT_EVIDENCE (severity null do assembler tra).
masked_clause_texts cấp nguồn đã che cho guard PPE và không bật các quy tắc demo.
Guard PPE chỉ nhận đúng một cáo buộc đã ghi và câu nguồn cấp miễn phí rõ ràng;
không phải bộ phát hiện mâu thuẫn PPE tổng quát. Cách diễn đạt khác giữ nguyên để review.
Khi runner demo truyền clause_texts, kiểm thêm phạm vi dẫn chiếu cho một số mẫu tổng hợp.
Phạm vi này không thay thế đánh giá relevance M3b.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, replace
from datetime import date
from typing import Iterable, Mapping

from app.ai.local_review import false_comparison
from app.legal.corpus_loader import LegalCorpus, LegalProvision
from app.risk.closed_clause_controls import (
    assigns_payroll_fees,
    contradicts_warning,
    denies_pay_delay,
    employer_fee_basis,
    grounded_probation_compliance,
    grounded_probation_pay_comparison,
    holds_diploma_until_exit,
    is_demo_diploma_retention_only,
    is_demo_job_description_only,
    is_isolated_task_at_site,
    isolated_disciplinary_fine,
    isolated_probation_pay,
    possible_short_contract,
    probation_duration_citation_id,
    probation_negotiation,
    probation_shortfall,
    single_document_retention,
    single_lateness_fine,
    subjective_bonus,
)
from app.risk.local_contradictions import contradicted as disproved
from app.risk.local_contradictions import invalid_trial_claim
from app.risk.regional import wrong_regional_rate

CITATION_VALIDATOR_VERSION = "citation_validator_v2"

_NOTICE = re.compile(r"báo trước|thời hạn báo trước")
_PROBATION = re.compile(r"thử việc")
_PROBATION_PAY = re.compile(r"lương (?:trong thời gian thử việc|thử việc)|mức lương|85\s*%")
# Keep the quantity or comparison within the wage phrase. A new subject,
# sentence or independent assertion must not turn a performance ratio into pay.
_WAGE_ASSERTION = re.compile(
    r"\b(?:lương|mức trả)\b"
    r"(?:(?!\b(?:và|nhưng|còn|hiệu suất|năng suất|doanh số|thưởng|kpi|giữ nguyên)\b)[^.!?;,\n]){0,64}"
    # Allow a quantified continuation after a comma without crossing into a new subject.
    r"(?:,\s*(?:chỉ\s+)?(?:(?:bằng|đạt|là|ở mức|tương ứng(?: với)?)\s+)?)?"
    r"(?:\d+(?:[.,]\d+)?\s*%|\b(?:thấp hơn|dưới mức|không đủ|vi phạm)\b)"
    r"|\b\d+(?:[.,]\d+)?\s*%\s+(?:mức |tiền )?lương\b"
)
_MIXED_PROBATION = ("art25", "art26")
_PROBATION_DURATION = re.compile(
    r"thời (?:gian|hạn) thử việc|\d+\s+ngày"
    r"|\bthử việc (?:kéo dài (?:quá|vượt)|vượt quá|quá) (?:giới hạn|thời hạn|thời gian)\b"
)
_DISCIPLINARY_PAY = re.compile(r"phạt tiền|phạt\b[^.!?\n]{0,34}\bđồng|cắt lương|kỷ luật")
_DEDUCTION = re.compile(r"khấu trừ")
_OTHER_HOURS = re.compile(r"làm thêm|tăng ca|\d+\s+giờ|giờ làm việc[^.!?\n]{0,20}\d")
_TERM_TYPE = re.compile(r"gia hạn|ký (?:lại|tiếp)|loại hợp đồng")
_DEBT_OR_DOCUMENT = re.compile(r"trả nợ|đặt cọc|giữ\b[^.!?\n]{0,34}\b(?:bằng|giấy tờ)")
_OUT_OF_SCOPE_FALLBACK = "Chưa đủ căn cứ phù hợp để kết luận về điều khoản này."
_PPE_CITATION = "ATVSLD2015:art23:cl3:ptb"
_FREE_PPE = re.compile(
    r"trang cấp đầy đủ phương tiện bảo vệ cá nhân(?: đạt chuẩn| phù hợp)? "
    r"không thu tiền(?: người lao động)?(?=\s*(?:[.,;]|$|và\s))"
)
_PPE_CHARGE_CLAIM = re.compile(
    r"(?:điều khoản(?: số)? \d+ (?:của hợp đồng )?)?"
    r"vi phạm quy định về việc không được thu tiền từ người lao động "
    r"để mua phương tiện bảo vệ cá nhân"
    r"(?: theo luật an toàn, vệ sinh lao động 2015)?[.!]?"
)
_OTHER_PPE_OR_COST = re.compile(r"phương tiện bảo vệ cá nhân|bảo hộ|phí|tiền|khấu trừ|chi trả|tự mua|thay thế")


def _contradicted_single_ppe_charge(clause: str, explanation: str) -> bool:
    """Downgrade only the recorded single allegation on an unambiguous free-PPE source."""
    source = " ".join(unicodedata.normalize("NFC", clause).casefold().split())
    allegation = " ".join(unicodedata.normalize("NFC", explanation).casefold().split())
    free = _FREE_PPE.search(source)
    if free is None or _PPE_CHARGE_CLAIM.fullmatch(allegation) is None:
        return False
    # Match the verified affirmative sentence, allowing its section heading.
    prefix = source[:free.start()].strip()
    if not re.fullmatch(r"(?:điều \d+[.:] an toàn lao động )?(?:công ty|người sử dụng lao động)", prefix):
        return False
    if source[free.end():].strip() and not source[free.end():].lstrip().startswith("."):
        return False
    remainder = source[:free.start()] + " " + source[free.end():]
    # An additional PPE/cost fact may support the warning. Preserve it rather
    # than infer that free initial provision resolves every later obligation.
    return _OTHER_PPE_OR_COST.search(remainder) is None


@dataclass(frozen=True)
class CitationStats:
    outside_candidate: int = 0
    not_effective: int = 0
    downgraded_to_insufficient: int = 0
    out_of_scope: int = 0
    contradicted_by_clause: int = 0  # Contradicted items removed in demo or local Dev.
    ppe_downgraded_by_clause: int = 0  # Retained items, subset of downgraded_to_insufficient.


def _citation_scope(item, clause: str) -> tuple[str, ...] | None:
    """Return the BLLD provision scopes applicable to the recognized claim."""
    text = unicodedata.normalize("NFC", clause).casefold()
    labels = set(item.risk_labels)
    explanation = unicodedata.normalize("NFC", item.explanation).casefold()
    if labels == {"DEPOSIT_DOCUMENT_HELD"} and re.search(
        r"\b(?:không áp dụng|bị cấm|ví dụ|giả sử|đã bị hủy|nếu có thỏa thuận riêng)\b"
        r"[^.!?]*?\b(?:công ty|người sử dụng lao động) giữ bản chính (?:văn )?bằng tốt nghiệp\b",
        text,
    ):
        return ()
    if labels == {"DEPOSIT_DOCUMENT_HELD"} and (
        single_document_retention(clause) or is_demo_diploma_retention_only(clause)
    ):
        return ("art17:cl1",)
    if _NOTICE.search(text):
        if "TERMINATION_GROUNDS_NOTICE" in labels:
            return ("art35", "art36", "art37", "art38", "art39", "art40", "art41")
        if labels == {"CONTRACT_TERM_TYPE"} and not _TERM_TYPE.search(text):
            return ()
    if _PROBATION.search(text) and "PROBATION" in labels:
        duration_claim = bool(_PROBATION_DURATION.search(explanation))
        pay_claim = bool(_PROBATION_PAY.search(explanation))
        if duration_claim:
            # Mixed claims require both scopes. Membership here does not certify
            # that the claim is supported. Local semantic checks still apply.
            wage_assertion = _WAGE_ASSERTION.search(explanation)
            return _MIXED_PROBATION if wage_assertion else ("art24", "art25", "art27")
        if pay_claim or _PROBATION_PAY.search(text):
            return ("art26",)
        return ("art24", "art25", "art27")
    disciplinary, deduction = _DISCIPLINARY_PAY.search(text), _DEDUCTION.search(text)
    if disciplinary or deduction:
        if "PENALTY_DEDUCTION_DAMAGES" in labels:
            if disciplinary and not deduction:
                return ("art127:cl2",)
            if deduction and not disciplinary:
                return ("art102", "art129")
            return ("art127:cl2", "art102", "art129")
        if labels == {"DEPOSIT_DOCUMENT_HELD"} and not _DEBT_OR_DOCUMENT.search(text):
            return ()
        if labels == {"WORKING_HOURS_OVERTIME"} and not _OTHER_HOURS.search(text):
            return ()
    return None


def effective_provisions(corpus: LegalCorpus, as_of: date) -> dict[str, LegalProvision]:
    """citation_id → provision có hiệu lực tại `as_of` (effective_to tính bao gồm)."""
    out: dict[str, LegalProvision] = {}
    for p in corpus.provisions:
        if p.effective_from <= as_of and (p.effective_to is None or as_of <= p.effective_to):
            out[p.citation_id] = p
    return out


def _normalize_single_supported_issue(item, clause: str):
    """Keep the specific label and state only facts present in a closed clause."""
    if item.evidence_status != "SUPPORTED" or item.basis_type != "LEGAL_VIOLATION" or item.need_review or item.related_clause_ids:
        return item
    labels = set(item.risk_labels)
    if (
        item.citation_ids == ["BLLD2019:art17:cl1"]
        and labels == {"DEPOSIT_DOCUMENT_HELD"}
        and is_demo_diploma_retention_only(clause)
    ):
        text = ("Điều khoản yêu cầu người lao động giao bản chính bằng tốt nghiệp để công ty giữ trong suốt thời gian làm việc. "
                "Khoản 1 Điều 17 Bộ luật Lao động 2019 cấm giữ bản chính văn bằng của người lao động.")
        return replace(item, explanation=text, sanitized=True)
    if (item.citation_ids == ["BLLD2019:art26"] and "PROBATION" in labels
            and labels <= {"PROBATION", "WAGE_AMOUNT_COMPONENTS"}):
        ratio = isolated_probation_pay(clause)
        if ratio is not None and ratio < 85:
            primary = "PROBATION"
            text = (f"Lương thử việc bằng {ratio}% mức lương của chính công việc, thấp hơn mức tối thiểu "
                    "85% theo Điều 26 Bộ luật Lao động 2019.")
        else:
            return item
    elif (item.citation_ids == ["BLLD2019:art127:cl2"] and "PENALTY_DEDUCTION_DAMAGES" in labels
          and labels <= {"PENALTY_DEDUCTION_DAMAGES", "DISCIPLINE_OBLIGATION"}):
        fine = isolated_disciplinary_fine(clause)
        if fine is None:
            return item
        conduct, amount = fine
        primary = "PENALTY_DEDUCTION_DAMAGES"
        text = (f"Điều khoản quy định phạt {amount} đồng mỗi lần người lao động {conduct} để xử lý kỷ luật. "
                "Phạt tiền thay cho xử lý kỷ luật bị cấm theo khoản 2 Điều 127 Bộ luật Lao động 2019.")
    elif (item.citation_ids == ["BLLD2012:art28"] and "PROBATION" in labels
            and labels <= {"PROBATION", "WAGE_AMOUNT_COMPONENTS"}):
        ratio = isolated_probation_pay(clause)
        if ratio is not None and ratio < 85:
            primary = "PROBATION"
            text = (f"Lương thử việc bằng {ratio}% mức lương của chính công việc, thấp hơn mức tối thiểu "
                    "85% theo Điều 28 Bộ luật Lao động số 10/2012/QH13.")
        else:
            return item
    elif (item.citation_ids == ["BLLD2012:art128:cl2"] and "PENALTY_DEDUCTION_DAMAGES" in labels
          and labels <= {"PENALTY_DEDUCTION_DAMAGES", "DISCIPLINE_OBLIGATION"}):
        fine = isolated_disciplinary_fine(clause)
        if fine is None:
            return item
        conduct, amount = fine
        primary = "PENALTY_DEDUCTION_DAMAGES"
        text = (f"Điều khoản quy định phạt {amount} đồng mỗi lần người lao động {conduct} để xử lý kỷ luật. "
                "Phạt tiền thay cho xử lý kỷ luật bị cấm theo khoản 2 Điều 128 Bộ luật Lao động số 10/2012/QH13.")
    else:
        return item
    dropped = list(dict.fromkeys([*item.labels_dropped, *(label for label in item.risk_labels if label != primary)]))
    return replace(item, risk_labels=[primary], explanation=text, labels_dropped=dropped, sanitized=True)


# Closed BLLD2019 + BLLD2012 IDs. The ID-only path is for callers supplying membership
# without text. When loaded, the provision must also confirm the pinned duration.
_TRIAL_RULES = {
    "BLLD2019:art25:cl1": (180, r"quản lý doanh nghiệp"),
    "BLLD2019:art25:cl2": (60, r"cao đẳng|đại học"),
    "BLLD2019:art25:cl3": (30, r"trung cấp|công nhân kỹ thuật|nhân viên nghiệp vụ"),
    "BLLD2012:art27:cl1": (60, r"cao đẳng|đại học"),
    "BLLD2012:art27:cl2": (30, r"trung cấp|công nhân kỹ thuật|nhân viên nghiệp vụ"),
}
_TRIAL_DAYS = re.compile(r"(?<![\d.,-])(\d{1,4})\s*ngày\b( làm việc)?")


def _trial_claim_matches(text, claim, valid, effective, basis):
    """Conservative duration check for local Dev. Never infer a missing job category."""
    if len(valid) != 1 or valid[0] not in _TRIAL_RULES:
        return False
    limit, category = _TRIAL_RULES[valid[0]]
    doc_prefix = valid[0].split(":", 1)[0] + ":"
    if not re.search(category, text) or sum(
        bool(re.search(c, text)) for k, (_, c) in _TRIAL_RULES.items() if k.startswith(doc_prefix)
    ) != 1:
        return False
    provision = effective[valid[0]]
    if provision is not None:
        wording = unicodedata.normalize("NFC", provision.content).casefold()
        if not re.match(rf"^\s*(?:\d+\.\s*)?không quá\s+{limit}\s+ngày\b(?!\s+làm việc)", wording):
            return False
    facts = list(_TRIAL_DAYS.finditer(text))
    numbers = list(_TRIAL_DAYS.finditer(claim))
    if len(facts) != 1 or not numbers or re.search(r"\b(?:tháng|tuần)\b", claim):
        return False
    if not re.search(r"thử việc[^.!?;]{0,70}$", text[:facts[0].start()]):
        return False
    # A negated qualification or trial period is not an agreed duration.
    negated = r"\b(?:không|chưa|miễn|cấm)\b[^.!?;]{0,70}"
    if re.search(negated + rf"(?:{category}|thử việc)", text):
        return False
    if re.search(r"thử việc[^.!?;]{0,70}\b(?:không|chưa|tối đa)\b[^.!?;]*$", text[:facts[0].start()]):
        return False
    expected_art = valid[0].split(":art", 1)[1].split(":", 1)[0]
    clause = valid[0].rsplit(":cl", 1)[1]
    if any(n != clause for n in re.findall(r"\bkhoản\s+(\d+)", claim)):
        return False
    if any(n != expected_art for n in re.findall(r"\bđiều\s+(\d+)", claim)):
        return False
    if facts[0][2] or any(m[2] for m in numbers):
        return False
    actual = int(facts[0][1])
    if basis == "LEGAL_VIOLATION" and actual <= limit:
        return False
    if re.search(r"\b(?:không|chưa) vượt\b", claim):
        return False
    # When the claim states both durations, it must name the actual one as well.
    if len(numbers) > 1 and actual not in {int(m[1]) for m in numbers}:
        return False
    for m in numbers:
        value = int(m[1])
        prefix = claim[:m.start()]
        is_cap = re.search(r"(?:vượt|tối đa|không quá|giới hạn|ngưỡng)(?: mức| quá| là| tối đa| cho phép)*\s*$", prefix)
        if value not in (actual, limit) or (is_cap and value != limit):
            return False
    return any(int(m[1]) == limit for m in numbers)


def _wage_exit_support(text, claim, valid):
    """Dev experiment. Reject unsupported cross-references, never supply a missing cite."""
    from app.legal.data_graph import _dev_wage_exit_query

    if _dev_wage_exit_query(text) == text or re.search(
        r"bảo hiểm|tai nạn|bệnh nghề nghiệp|đơn phương trái pháp luật|sau khi chấm dứt", text
    ):
        return True
    notice = "BLLD2019:art35:cl2:ptb"
    late = "BLLD2019:art97:cl4"
    if not valid or not set(valid) <= {notice, late}:
        return False
    if re.search(r"nghị định|thông tư|nđ-cp|điều (?!35\b|97\b)\d+", claim):
        return False
    if re.search(r"nghỉ ngay cả khi|trừ (?:trường hợp )?bất khả kháng\b[.,;]?$", claim):
        return False
    # An exception alone does not establish a contractual restriction.
    if (re.search(r"có quyền|có thể|được (?:nghỉ|đơn phương)", text)
            and "ngoại lệ" in text and "báo trước" in text
            and not re.search(r"cấm|không được (?:nghỉ|chấm dứt|đơn phương)|phải|chỉ khi|đồng ý|chấp thuận", text)):
        return False
    no_exception = re.search(r"không (?:có |do |có sự kiện |có lý do )bất khả kháng", text)
    if "bất khả kháng" in text and not no_exception and late not in valid:
        return False
    if re.search(r"nghỉ ngay|nghỉ việc|thôi việc|chấm dứt|báo trước|điều 35", claim) and notice not in valid:
        return False
    if re.search(r"bất khả kháng|đền bù|lãi suất|điều 97|\d+ ngày", claim) and late not in valid:
        return False
    if re.search(r"chậm trả|trả chậm", claim) and late not in valid and not (
        no_exception and notice in valid and re.search(r"quyền (?:nghỉ|chấm dứt)", claim)
    ):
        return False
    if re.search(r"điều 35[^.;]{0,110}(?:cho phép chậm|cấm bố trí|giới hạn chậm|trách nhiệm của người sử dụng)", claim):
        return False
    if re.search(r"(?:chậm|trễ) (?:quá|trên) 15 ngày|bảo hiểm xã hội|tai nạn lao động", claim):
        return False
    if re.search(r"(?:có thể|được phép|cho phép|tối đa)[^.;]{0,32}chậm[^.;]{0,26}(\d+) ngày", claim):
        if any(n not in {"30", "15"} for n in re.findall(r"\b(\d+) ngày", claim)):
            return False
    return True


def _conflicting_delay_days(text: str, claim: str) -> bool:
    # Compare reported payment periods only, not notice periods or article numbers.
    period = r"\b(?:chậm trả(?: (?:tiền )?lương)?|trả (?:tiền )?lương (?:chậm|trễ)|nợ (?:tiền )?lương|chậm|trễ)"
    days = period + r"(?: (?:trong|đến|tới|lên tới|là|tối đa)){0,2} (\d+) ngày\b"
    source = set(re.findall(days, text))
    if not source:
        return False
    # Check the claimed cap separately from the period attributed to the contract.
    caps = re.findall(
        period +
        r"[^.!?;]{0,50}?\b(?:vượt(?: quá)?|cao hơn|quá) (?:mức )?"
        r"(?:giới hạn(?: tối đa)?|tối đa|trần)(?: là)? (\d+) ngày\b", claim,
    )
    return bool(set(caps) - {"30"} or set(re.findall(days, claim)) - source - {"30"})


def _delay_scope(item, text, claim, valid, effective, role):
    """Keep only the verified pay issue. Never infer a new risk or supply a missing source."""
    pay = "BLLD2019:art97:cl4"
    if (item.need_review or item.labels_dropped or item.basis_type != "LEGAL_VIOLATION"
            or pay not in valid or set(valid) != set(item.citation_ids)
            or not set(valid) <= {pay, "BLLD2019:art35:cl2:ptb"}):
        return None
    law = " ".join(getattr(effective.get(pay), "content", "").casefold().split())
    if not re.search(
        r"bất khả kháng.*đã tìm mọi biện pháp khắc phục nhưng không thể trả lương đúng hạn "
        r"thì không được chậm quá 30 ngày\b", law
    ):
        return None
    # Only explicit permission, not an observed delay, negation or counterexample.
    matches = re.findall(
        r"\b(?:được|có thể|cho phép|có quyền) "
        r"(?:chậm trả(?: (?:tiền )?lương)?|trả (?:tiền )?lương (?:chậm|trễ)|nợ (?:tiền )?lương) "
        r"([1-9]\d{0,2} ngày|vô thời hạn|không giới hạn thời gian)\b", text,
    )
    if len(matches) != 1 or denies_pay_delay(text) or re.search(
        r"không (?:phải|có) bất khả kháng|ví dụ|giả sử|không áp dụng|bị cấm|\?", text
    ):
        return None
    duration = matches[0]
    if ("chậm từ 15 ngày trở lên" in law and "phải đền bù" in law):
        claim = re.sub(r"đền bù khi chậm (?:trả )?từ 15 ngày trở lên", "", claim)
    days = re.findall(r"\b\d+ ngày\b", claim)
    if (not re.search(r"(?:tối đa|quá|giới hạn|trần)(?: là)? 30 ngày\b", claim)
            or re.search(r"báo trước \d+|không (?:vượt|trái|vi phạm)|nghị định|điều (?!97\b|35\b)\d+", claim)
            or not re.search(r"trễ|nợ lương|chậm", claim)):
        return None
    if duration.endswith(" ngày"):
        if int(duration.split()[0]) <= 30 or set(days) != {duration, "30 ngày"}:
            return None
    elif not re.search(r"vô thời hạn|không giới hạn", claim) or set(days) != {"30 ngày"}:
        return None
    impact = (f"Người lao động có nguy cơ phải chờ nhận lương {duration} sau hạn."
              if role == "EMPLOYEE" else
              f"Doanh nghiệp có nguy cơ vi phạm nghĩa vụ trả lương nếu áp dụng thời gian chậm trả {duration}.")
    return replace(item, citation_ids=[pay], sanitized=True, explanation=(
        f"{impact} Kể cả khi đáp ứng đủ điều kiện bất khả kháng và khắc phục theo khoản 4 Điều 97 "
        "Bộ luật Lao động 2019, thời gian chậm trả cũng không được quá 30 ngày."
    ))


def _local_scope(item, source, valid, effective, role):
    """Conservative Dev checks on already filtered IDs. Never add legal support."""
    text = " ".join(unicodedata.normalize("NFC", source).casefold().split())
    claim = " ".join(unicodedata.normalize("NFC", item.explanation).casefold().split())
    labels = set(item.risk_labels)
    from app.legal.data_graph import _dev_wage_exit_query, _invokes_force_majeure

    # The free-form fallback after a failed span must not bypass the same proof.
    from app.risk.local_bounds import BOUND_KEYS, NOTICE, bound
    from app.risk.local_notice import NOTICE_SOURCES, notice_reason, restriction
    from app.risk.local_obligations import obligation, perspective, target_key

    if "TERMINATION_GROUNDS_NOTICE" in labels and restriction(source):
        expected = notice_reason(source, role, effective)
        if (expected and item.explanation == expected and labels == {"TERMINATION_GROUNDS_NOTICE"}
                and valid == item.citation_ids == list(NOTICE_SOURCES) and item.basis_type == "LEGAL_VIOLATION"
                and item.sanitized and item.evidence_status == "SUPPORTED" and not item.need_review and not item.related_clause_ids):
            return item
        return None

    for key in (*BOUND_KEYS, NOTICE):
        comparison = perspective(source, key, getattr(effective.get(key), "content", ""), role)
        if comparison:
            if (comparison.is_finding and valid == item.citation_ids == [key] and labels == {comparison.label}
                    and item.basis_type == comparison.basis and item.explanation == comparison.reason
                    and item.sanitized and not item.need_review and not item.related_clause_ids and item.evidence_status == "SUPPORTED"):
                return item
            return None
        fact = bound(source, key, getattr(effective.get(key), "content", ""))
        if fact is not None and (
            not fact.violation or valid != [key] or item.citation_ids != [key] or labels != {fact.label}
            or item.basis_type != "LEGAL_VIOLATION" or item.explanation != fact.reason or item.related_clause_ids
        ):
            return None

    key = target_key(source)
    if key:
        duty = obligation(source, key, getattr(effective.get(key), "content", ""))
        if duty is None:
            return None
        if (not duty.is_finding or valid != [key] or item.citation_ids != [key] or labels != {duty.label}
                or item.basis_type != duty.basis or item.related_clause_ids or item.need_review
                or item.evidence_status != "SUPPORTED" or not item.sanitized or item.explanation != duty.reason):
            return None
        return replace(item, explanation=duty.explanation(role))

    if ("DEPOSIT_DOCUMENT_HELD" in labels and re.search(r"\b(?:tiền bảo đảm|tiền (?:đặt )?cọc|ký quỹ|đặt cọc)\b", text)
            and any(k != "BLLD2019:art17:cl2" for k in valid)):
        return None

    # A duration cap does not establish whether an amendment by annex is lawful.
    if ("phụ lục" in claim and "thời hạn" in claim and "BLLD2019:art20:cl1:ptb" in valid
            and re.search(r"sửa|đổi|gia hạn", claim)):
        return None

    # A delay measured in days cannot establish a calendar deadline for monthly wages.
    payment = "PAYMENT_TIMING_METHOD"
    if (payment in labels and item.basis_type == "LEGAL_VIOLATION" and assigns_payroll_fees(source)):
        fee = "BLLD2019:art96:cl2"
        if (item.need_review or item.related_clause_ids or item.evidence_status != "SUPPORTED"
                or not labels <= {payment, "WAGE_AMOUNT_COMPONENTS", "DEPOSIT_DOCUMENT_HELD"} or fee not in valid or "phí" not in claim
                or not employer_fee_basis(getattr(effective.get(fee), "content", ""))):
            return None
        return replace(item, risk_labels=[payment], citation_ids=[fee], sanitized=True,
                       labels_dropped=[*item.labels_dropped, *sorted(labels - {payment})],
                       explanation=("Bạn phải chịu phí mở tài khoản và phí chuyển tiền lương dù hai khoản này do doanh nghiệp trả."
                                    if role == "EMPLOYEE" else
                                    "Doanh nghiệp chuyển cả phí mở tài khoản và phí chuyển tiền lương cho người lao động. "
                                    "Căn cứ được dẫn quy định doanh nghiệp phải trả cả hai khoản."))
    # A second label must not bypass the prohibition check on a payment claim.
    if (item.evidence_status == "SUPPORTED" and "PAYMENT_TIMING_METHOD" in labels
            and "BLLD2019:art97:cl4" in valid and denies_pay_delay(text)):
        return None
    # Validate a conflicting numeric claim even without exit language or query expansion.
    if (item.evidence_status == "SUPPORTED" and "PAYMENT_TIMING_METHOD" in labels
            and _invokes_force_majeure(text) and _conflicting_delay_days(text, claim)):
        return None
    if (role in {"EMPLOYEE", "EMPLOYER"} and item.evidence_status == "SUPPORTED"
            and "PAYMENT_TIMING_METHOD" in labels
            and _invokes_force_majeure(text)
            and (_dev_wage_exit_query(text) != text or re.search(r"nghỉ việc|thôi việc|chấm dứt", text))
            and re.search(r"(?:chậm|trễ|nợ lương).{0,30}(?:\d+ ngày|vô thời hạn|không giới hạn)", text)):
        # A graph link supplies context, never proof of another label or a different delay.
        if len(labels) != 1:
            return None
        return _delay_scope(item, text, claim, valid, effective, role)
    if (item.evidence_status == "SUPPORTED" and not item.related_clause_ids
            and not _wage_exit_support(text, claim, valid)):
        return None
    if item.evidence_status == "SUPPORTED" and not item.related_clause_ids:
        if _dev_wage_exit_query(text) != text:
            if labels == {"PAYMENT_TIMING_METHOD"} and re.search(r"quyền nghỉ|quyền chấm dứt", claim):
                return None
            # Internal clause indices are not contract article numbers.
            neutral = re.sub(r"^Điều khoản số \d+ của hợp đồng ", "Điều khoản ", item.explanation, flags=re.I)
            if neutral != item.explanation:
                item = replace(item, explanation=neutral, sanitized=True)
    if (labels == {"PROBATION", "WAGE_AMOUNT_COMPONENTS"} and valid == ["BLLD2019:art26"]
            and item.evidence_status == "SUPPORTED" and item.basis_type == "LEGAL_VIOLATION"
            and not item.related_clause_ids and not item.need_review
            and probation_shortfall(source, getattr(effective.get(valid[0]), "content", ""))):
        return replace(item, risk_labels=["PROBATION"], citation_ids=valid,
                       labels_dropped=[*item.labels_dropped, "WAGE_AMOUNT_COMPONENTS"])
    if ("PENALTY_DEDUCTION_DAMAGES" in labels and labels <= {"PENALTY_DEDUCTION_DAMAGES", "DISCIPLINE_OBLIGATION"}
            and item.evidence_status == "SUPPORTED" and item.basis_type == "LEGAL_VIOLATION"
            and valid == ["BLLD2019:art127:cl2"] and not item.related_clause_ids and not item.need_review
            and single_lateness_fine(source)):
        fine = "PENALTY_DEDUCTION_DAMAGES"
        result = replace(item, risk_labels=[fine], citation_ids=valid,
                         labels_dropped=[*item.labels_dropped, *sorted(labels - {fine})])
        law = getattr(effective.get(valid[0]), "content", "").casefold()
        if role in {"EMPLOYEE", "EMPLOYER"} and "phạt tiền, cắt lương thay việc xử lý kỷ luật" in law:
            trigger = re.search(r"đi (?:làm )?(?:muộn|trễ)(?: quá \d{1,3} phút)?(?: không có lý do chính đáng)?", text)
            amount = re.search(r"phạt tiền (?:nhân viên |người lao động )?([1-9]\d*(?:\.\d{3})* đồng)", text)
            if trigger and amount:
                impact = ("Bạn bị phạt " if role == "EMPLOYEE" else "Doanh nghiệp áp dụng mức phạt ")
                return replace(result, sanitized=True, explanation=(
                    f"{impact}{amount[1]} mỗi lần {trigger[0]}. "
                    "Căn cứ được dẫn cấm dùng tiền phạt thay việc xử lý kỷ luật lao động."
                ))
        return result
    # Article 17 lists prohibited conduct. A detached clause omits that heading.
    deposit = "BLLD2019:art17:cl2"
    if labels == {"DEPOSIT_DOCUMENT_HELD"} and deposit in item.citation_ids:
        rule = " ".join(getattr(effective.get(deposit), "content", "").casefold().split())
        if (valid == [deposit] and item.evidence_status == "SUPPORTED" and item.basis_type == "LEGAL_VIOLATION"
                and not item.need_review and not item.related_clause_ids and not item.labels_dropped
                and "yêu cầu người lao động phải thực hiện biện pháp bảo đảm bằng tiền" in rule
                and "cho việc thực hiện hợp đồng lao động" in rule
                and re.fullmatch(
                    r"(?:\d+(?:\.\d+)*[.:] )?(?:trước (?:ngày |khi )?nhận việc, )?(?:bên b|người lao động) phải "
                    r"(?:đặt cọc|ký quỹ|nộp tiền bảo đảm) [1-9]\d*(?:\.\d{3})* đồng để bảo đảm thực hiện hợp đồng(?: lao động)?\.?"
                    r"(?: (?:bên a|công ty|người sử dụng lao động) hoàn trả khoản tiền này sau khi "
                    r"(?:bên b|người lao động) làm đủ thời hạn đã cam kết\.)?", text)):
            return replace(item, citation_ids=valid, sanitized=True, explanation=(
                ("Bạn phải nộp " if role == "EMPLOYEE" else "Doanh nghiệp buộc người lao động nộp ")
                + re.search(r"\b[1-9]\d*(?:\.\d{3})* đồng\b", text)[0] + " để bảo đảm thực hiện hợp đồng. "
                + ("Dù có cam kết hoàn tiền, " if "hoàn trả khoản tiền này" in text else "Theo căn cứ được dẫn, ")
                + "người sử dụng lao động không được yêu cầu biện pháp bảo đảm này."
            ))
        # A detached prohibition cannot support a free-form permission or exception.
        # Other affirmative cases must pass the grounded span check above.
        return None
    held = "BLLD2019:art17:cl1"
    debt = "BLLD2019:art17:cl3"
    if labels == {"DEPOSIT_DOCUMENT_HELD"} and re.search(r"bản chính|bản gốc", text):
        # Only render a bounded fact on a single affirmative retention clause.
        single = single_document_retention(source) or holds_diploma_until_exit(source)
        if (single and held in valid and item.evidence_status == "SUPPORTED"
                and item.basis_type == "LEGAL_VIOLATION" and not item.related_clause_ids
                and not item.need_review):
            if "chứng chỉ" in text:
                if "chứng chỉ" not in getattr(effective[held], "content", "").casefold():
                    return None
                return replace(item, citation_ids=[held], sanitized=True, explanation=(
                    "Điều khoản yêu cầu giữ bản chính chứng chỉ của người lao động. "
                    "Khoản 1 Điều 17 Bộ luật Lao động cấm người sử dụng lao động giữ bản chính chứng chỉ."
                ))
            return replace(item, citation_ids=[held], sanitized=True, explanation=(
                ("Bạn có thể không sử dụng được bản chính bằng tốt nghiệp khi cần vì doanh nghiệp giữ bằng. "
                 if role == "EMPLOYEE" else "Doanh nghiệp giữ bản chính bằng tốt nghiệp của người lao động. ")
                + "Khoản 1 Điều 17 Bộ luật Lao động 2019 cấm giữ bản chính văn bằng của người lao động."
            ))
        return None
    if debt in valid and not re.search(r"trả nợ|trừ nợ|gán nợ", text):
        return None
    # Renewal and conversion rules do not establish a maximum duration in months.
    if ("CONTRACT_TERM_TYPE" in labels and valid
            and all(cid == "BLLD2019:art20:cl2" or cid.startswith("BLLD2019:art20:cl2:") for cid in valid)
            and re.search(r"\b(?:tối đa|không (?:được )?(?:vượt )?quá|giới hạn)"
                          r"(?: của hợp đồng(?: lao động)?)?(?: là)? \d+ tháng\b", claim)):
        return None
    # A probation limit cannot support a finding solely about the contract's duration.
    if (labels == {"CONTRACT_TERM_TYPE"} and "thử việc" not in text
            and any(cid.split(":")[:2] in (["BLLD2019", "art24"], ["BLLD2019", "art25"]) for cid in valid)):
        return None
    if "PROBATION" in labels or "thử việc" in claim:
        if "thử việc" not in text or not valid:
            return None
        if _PROBATION_DURATION.search(claim) or re.search(r"tháng|tối đa|quá hạn|vượt[^.!?]{0,45}ngày", claim):
            if not _trial_claim_matches(text, claim, valid, effective, item.basis_type):
                return None
        elif not all(re.fullmatch(r"BLLD2019:art2[4567](?::.*)?", cid) for cid in valid):
            return None
    if labels & {"CONTRACT_TERM_TYPE", "UNILATERAL_CHANGE"} and "phân công" in text:
        if not re.search(r"thay đổi|điều chuyển|đơn phương|thời hạn hợp đồng", text):
            return None
    return replace(item, citation_ids=valid)


def _next_month_payday(value):
    text = " ".join(unicodedata.normalize("NFC", value).casefold().split())
    if len(re.findall(r"\bngày \d", text)) != 1:
        return None
    match = re.search(r"\b(?:trả|chuyển) lương\b[^.!?;]{0,100}?\bvào ngày "
                      r"(0?[1-9]|[12]\d|3[01]) của tháng kế tiếp(?=[.,;]|$| và )", text)
    if not match or re.search(r"\b(?:không|chưa|nếu|hoặc|trừ|tạm ứng|đợt|có thể|thử việc|dự kiến)\b", text):
        return None
    return int(match[1])


def _payday_conflict(item, texts):
    """Only test a claim about conflicting numeric next-month paydays, never a fee claim."""
    if item.risk_labels != ["PAYMENT_TIMING_METHOD"] or item.basis_type != "AMBIGUOUS" or item.need_review:
        return None
    claim = " ".join(unicodedata.normalize("NFC", item.explanation).casefold().split())
    if (not re.search(r"\b(?:mâu thuẫn|nhưng|khác nhau|không thống nhất|lại ghi|hai mốc)\b", claim)
            or "phí" in claim
            or re.search(r"\b(?:không|chưa) (?:có )?mâu thuẫn", claim)):
        return None
    days = re.findall(r"\bngày (\d{1,2})\b", claim)
    if len(days) != 2:
        return None
    if len(item.related_clause_ids) != 1 or item.clause_id in item.related_clause_ids:
        return "review"
    a, b = (_next_month_payday(texts.get(key, "")) for key in (item.clause_id, item.related_clause_ids[0]))
    if a is None or b is None:
        return "review"
    if a == b:
        return "same"
    return "linked" if {a, b} == set(map(int, days)) else "review"


def validate_citations(items: Iterable, candidate_ids: Mapping[str, Iterable[str]],
                       effective: Mapping[str, LegalProvision], *,
                       clause_texts: Mapping[str, str] | None = None,
                       masked_clause_texts: Mapping[str, str] | None = None,
                       n2_claim_checks: bool = False, local_scope: bool = False, role: str | None = None, wage_area: dict | None = None):
    """Trả (items đã lọc citation + hạ INSUFFICIENT khi cần, CitationStats).

    `items` là `RiskItemOut` (dataclass có clause_id, citation_ids, evidence_status).
    """
    outside = not_eff = downgraded = out_of_scope = contradicted = ppe_downgraded = 0
    result = []
    context_compatible = not any(possible_short_contract(source) for source in (masked_clause_texts or {}).values())
    verified_trials = {}
    salary_comparisons = []
    if local_scope and masked_clause_texts:
        from app.risk.local_terms import confirmed_pair

        items = list(items)
        verified_trials = {
            row.clause_id: row for row in items
            if confirmed_pair(row, masked_clause_texts, role, set(candidate_ids.get(row.clause_id, ())), effective)
        }
    term_context = {row.related_clause_ids[0] for row in verified_trials.values()}
    for it in items:
        allowed = set(candidate_ids.get(it.clause_id, ()))
        # The duration alone is context for a proven trial, not a second trial.
        if (it.clause_id in term_context and it.risk_labels == ["PROBATION"] and it.basis_type == "LEGAL_VIOLATION"
                and not it.labels_dropped and not it.related_clause_ids and not it.need_review
                and it.evidence_status == "SUPPORTED" and it.citation_ids
                and all(k in allowed and k in effective and k.startswith("BLLD2019:art20:") for k in it.citation_ids)):
            contradicted += 1
            continue
        if (local_scope and wage_area and wage_area.get("status") not in {"table_only", "no_site"}
                and it.risk_labels == ["WAGE_AMOUNT_COMPONENTS"] and it.basis_type == "LEGAL_VIOLATION"
                and any(k.startswith(("ND293_2025:", "ND399_2026:")) for k in it.citation_ids)):
            # No location inference is needed to refute an amount above every monthly floor.
            source = (masked_clause_texts or {}).get(it.clause_id)
            if (source and not it.labels_dropped and it.evidence_status == "SUPPORTED"
                    and all(k in allowed and k in effective for k in it.citation_ids)
                    and disproved(it, source, effective)):
                contradicted += 1
                continue
            downgraded += int(it.evidence_status == "SUPPORTED")
            result.append(replace(it, need_review=True, sanitized=True, citation_ids=[], related_clause_ids=[],
                                  evidence_status="INSUFFICIENT_EVIDENCE", explanation=_OUT_OF_SCOPE_FALLBACK))
            continue

        clause = clause_texts.get(it.clause_id) if clause_texts is not None else None
        ppe_clause = masked_clause_texts.get(it.clause_id) if masked_clause_texts is not None else clause
        upload_text = masked_clause_texts.get(it.clause_id) if masked_clause_texts else None
        if (n2_claim_checks and local_scope and upload_text and not it.need_review
                and not it.related_clause_ids and not it.labels_dropped and it.evidence_status == "SUPPORTED"
                and it.risk_labels == ["PERSONAL_DATA_PRIVACY"]
                and it.citation_ids and set(it.citation_ids) <= {"BVDLCN2025:art25:cl1", "BVDLCN2025:art25:cl2"}
                and all(key in allowed and key in effective for key in it.citation_ids)):
            from app.risk.claim_checks import unresolved_privacy_scope

            if unresolved_privacy_scope(it, upload_text, [effective[k] for k in it.citation_ids]):
                downgraded += 1
                result.append(replace(it, basis_type="AMBIGUOUS", citation_ids=[], need_review=True,
                                      evidence_status="INSUFFICIENT_EVIDENCE", sanitized=True,
                                      explanation="Cần làm rõ mục đích hoặc thời hạn xử lý dữ liệu cá nhân và thỏa thuận áp dụng."))
                continue
        if (n2_claim_checks and local_scope and upload_text and not it.need_review and not it.related_clause_ids
                and not it.labels_dropped and it.evidence_status == "SUPPORTED"
                and len(it.risk_labels) == 1 and it.citation_ids
                and (len(it.citation_ids) == 1 or it.risk_labels == ["DISCIPLINE_OBLIGATION"])
                and all(key in allowed and key in effective for key in it.citation_ids)):
            from app.risk.claim_checks import assess

            decision = assess(it, upload_text, effective[it.citation_ids[0]], masked_clause_texts)
            if decision == "drop":
                contradicted += 1
                continue
            if decision == "review":
                downgraded += 1
                result.append(replace(it, citation_ids=[], evidence_status="INSUFFICIENT_EVIDENCE",
                                      need_review=True, sanitized=True, explanation=_OUT_OF_SCOPE_FALLBACK))
                continue
        if (local_scope and upload_text and context_compatible and it.risk_labels == ["PROBATION"]
                and not it.need_review and not it.related_clause_ids and not it.labels_dropped
                and it.evidence_status == "SUPPORTED"):
            # Normalize the boundary between two complete sentences only for this check.
            trial = re.sub(r"(?i)(đại học|cao đẳng|trung cấp)\. hai bên thỏa thuận thử việc ", r"\1 thử việc ", upload_text)
            if (trial != upload_text and it.basis_type == "LEGAL_VIOLATION"
                    and grounded_probation_compliance(trial,it.risk_labels,allowed,effective,it.citation_ids)):
                contradicted += 1
                continue
            wage = "BLLD2019:art26"
            if (role == "EMPLOYEE" and not it.sanitized and it.basis_type == "UNFAVORABLE" and it.citation_ids == [wage]
                    and wage in allowed and wage in effective):
                rates = probation_negotiation(upload_text, getattr(effective[wage], "content", ""))
                if rates:
                    actual, minimum = rates
                    it = replace(it, sanitized=True, explanation=(
                        f"Lương thử việc bằng {actual}% mức lương của công việc, đáp ứng mức tối thiểu {minimum}%. "
                        f"Phần lương này thấp hơn {100 - actual}% so với mức hưởng đủ."
                    ))
        if (not clause and upload_text and context_compatible and it.basis_type == "LEGAL_VIOLATION"
                and not it.related_clause_ids
                and grounded_probation_compliance(upload_text, it.risk_labels, allowed, effective, it.citation_ids)):
            for cid in it.citation_ids:
                if cid not in allowed:
                    outside += 1
                elif cid not in effective:
                    not_eff += 1
            contradicted += 1
            continue
        if (local_scope and ppe_clause and not it.related_clause_ids and not it.labels_dropped
                and not it.need_review and it.risk_labels == ["CONTRACT_TERM_TYPE"] and it.basis_type == "UNFAVORABLE"
                and is_isolated_task_at_site(ppe_clause)):
            contradicted += 1
            continue
        if clause and contradicts_warning(clause, it.risk_labels):
            contradicted += 1
            continue
        if (
            clause
            and it.risk_labels == ["CONTRACT_TERM_TYPE"]
            and it.basis_type == "UNFAVORABLE"
            and it.evidence_status == "INSUFFICIENT_EVIDENCE"
            and not it.citation_ids
            and not it.related_clause_ids
            and is_demo_job_description_only(clause)
        ):
            # An isolated job description is not evidence about the contract's term.
            out_of_scope += 1
            continue
        scope = _citation_scope(it, clause) if clause else None
        # Uploaded contracts expose masked text only. Apply the same two-claim
        # check without enabling unrelated demo-only filters on uploads.
        if not clause and ppe_clause and "PROBATION" in it.risk_labels:
            if _citation_scope(it, ppe_clause) == _MIXED_PROBATION:
                scope = _MIXED_PROBATION
        # Uploads receive masked text, without enabling fixture suppression or rewrites.
        upload_scope = None
        if (local_scope and upload_text and it.citation_ids
                and all(k in allowed and k in effective for k in it.citation_ids)
                and invalid_trial_claim(it, upload_text, masked_clause_texts.values(), effective)):
            contradicted += 1
            continue
        if (local_scope and ppe_clause and all(k in allowed for k in it.citation_ids)
                and disproved(it, ppe_clause, effective)):
            contradicted += 1
            continue
        # A short-term trial requires the two masked facts, exact explanation
        # and the active, retrieved legal source. Other legal links still fail closed.
        if local_scope and upload_text:
            from app.risk.local_terms import disproved_duration_or_delay

            if verified_trials.get(it.clause_id) is it:
                result.append(it)
                continue
            if (all(key in allowed for key in it.citation_ids)
                    and disproved_duration_or_delay(it, upload_text, masked_clause_texts, effective)):
                contradicted += 1
                continue
        # Local structured generation can terminate mid-word at the 600-character cap.
        # The adapter strips whitespace, so reserve one trailing character.
        if local_scope and (
            false_comparison(it.explanation)
            or wrong_regional_rate(it, effective)
            or (it.related_clause_ids and it.basis_type != "AMBIGUOUS")
            or (len(it.explanation) >= 599 and not it.explanation.rstrip().endswith((".", "!", "?", "…", "”", '"', ")")))
        ):
            downgraded += int(it.evidence_status == "SUPPORTED")
            for cid in it.citation_ids:
                if cid not in allowed:
                    outside += 1
                elif cid not in effective:
                    not_eff += 1
                else:
                    out_of_scope += 1
            result.append(replace(
                it, related_clause_ids=[], citation_ids=[], evidence_status="INSUFFICIENT_EVIDENCE",
                explanation=_OUT_OF_SCOPE_FALLBACK, sanitized=True, need_review=True,
            ))
            continue
        conflict = _payday_conflict(it, masked_clause_texts) if upload_text else None
        if conflict == "same":
            contradicted += 1
            continue
        if conflict == "review":
            out_of_scope += len(it.citation_ids)
            downgraded += int(it.evidence_status == "SUPPORTED")
            result.append(replace(it, evidence_status="INSUFFICIENT_EVIDENCE", citation_ids=[],
                                  explanation=_OUT_OF_SCOPE_FALLBACK, sanitized=True, need_review=True))
            continue
        if conflict == "linked":
            scope = ("art97:cl2",)
        # A vague performance standard alone says nothing about publication of a bonus policy.
        if (ppe_clause and it.risk_labels == ["BONUS_BENEFITS"] and it.basis_type == "AMBIGUOUS"
                and not it.related_clause_ids and subjective_bonus(ppe_clause)):
            scope = ("art104:cl1",)
            if re.search(r"(?:chưa|không)\s+(?:được\s+)?(?:công bố|công khai)", it.explanation.casefold()):
                scope = ()
        labels = set(it.risk_labels)
        recognized_issue = (
            ("PROBATION" in labels and labels <= {"PROBATION", "WAGE_AMOUNT_COMPONENTS"})
            or labels == {"DEPOSIT_DOCUMENT_HELD"}
            or labels == {"TERMINATION_GROUNDS_NOTICE"}
            or ("PENALTY_DEDUCTION_DAMAGES" in labels
                and labels <= {"PENALTY_DEDUCTION_DAMAGES", "DISCIPLINE_OBLIGATION"})
        )
        if not clause and upload_text and recognized_issue:
            upload_scope = _citation_scope(it, upload_text)
            if local_scope and labels == {"TERMINATION_GROUNDS_NOTICE"}:
                from app.risk.local_notice import restriction

                if restriction(upload_text):
                    upload_scope = ("art35:cl2", "art97:cl4")
            if labels == {"DEPOSIT_DOCUMENT_HELD"} and upload_scope != ():
                normalized = " ".join(unicodedata.normalize("NFC", upload_text).casefold().split())
                if (re.search(r"\bgiữ bản (?:chính|gốc) (?:giấy tờ|văn bằng|bằng|chứng chỉ|cccd|căn cước|hộ chiếu)\b",
                              normalized)
                        and not re.search(r"\b(?:nợ|đặt cọc|ký quỹ|bảo đảm bằng tiền)\b", normalized)):
                    upload_scope = ("art17:cl1",)
                elif (re.search(r"\bphải đặt cọc\b[^!?;]{1,100}\bđồng để bảo đảm thực hiện hợp đồng lao động\b",
                                normalized) and not re.search(r"không|miễn|bản chính|bản gốc|giấy tờ", normalized)):
                    scope = ("art17:cl2",)
        duration_id = None
        if upload_scope is not None and "PROBATION" in labels and not it.related_clause_ids:
            duration_id = probation_duration_citation_id(upload_text)
        relevant_rejected = False
        valid: list[str] = []
        for cid in it.citation_ids:
            if cid not in allowed:
                outside += 1
                continue
            if cid not in effective:
                not_eff += 1
                continue
            if duration_id and cid.startswith("BLLD2019:art25:cl") and cid != duration_id:
                out_of_scope += 1
                relevant_rejected = True
                continue
            applicable_scope = scope
            if applicable_scope is None and upload_scope is not None and cid.startswith("BLLD2019:"):
                applicable_scope = upload_scope
            if applicable_scope is not None and not any(
                cid == f"BLLD2019:{part}" or cid.startswith(f"BLLD2019:{part}:") for part in applicable_scope
            ):
                out_of_scope += 1
                relevant_rejected = True
                continue
            if cid not in valid:
                valid.append(cid)
        # Check each assertion after candidate, effective-date and scope filtering.
        if scope == _MIXED_PROBATION and it.evidence_status == "SUPPORTED":
            articles = {cid.split(":")[1] for cid in valid}
            if not {"art25", "art26"} <= articles:
                out_of_scope += len(valid)
                valid.clear()
                relevant_rejected = True
        if (
            ppe_clause
            and it.risk_labels == ["OSH_OBLIGATION"]
            and it.basis_type == "LEGAL_VIOLATION"
            and it.evidence_status == "SUPPORTED"
            and it.citation_ids == [_PPE_CITATION]
            and (not valid or _contradicted_single_ppe_charge(ppe_clause, it.explanation))
        ):
            # Only attribute the downgrade to the source if the citation survived filtering.
            result.append(replace(
                it, citation_ids=[], evidence_status="INSUFFICIENT_EVIDENCE",
                explanation=_OUT_OF_SCOPE_FALLBACK,
                sanitized=True, need_review=True,
            ))
            ppe_downgraded += int(bool(valid))
            downgraded += 1
            continue
        if local_scope and ppe_clause:
            checked = _local_scope(it, ppe_clause, valid, effective, role)
            if checked is None:
                downgraded += int(it.evidence_status == "SUPPORTED")
                out_of_scope += len(valid)
                result.append(replace(
                    it, citation_ids=[], evidence_status="INSUFFICIENT_EVIDENCE",
                    explanation=_OUT_OF_SCOPE_FALLBACK, sanitized=True, need_review=True,
                ))
                continue
            out_of_scope += len(valid) - len(checked.citation_ids)
            it, valid = checked, checked.citation_ids
            # The parser also counts preambles. Never present that index as a contract article.
            heading = re.match(r"^\s*Điều\s+(\d+)[.:]\s", ppe_clause, re.I)
            ordinal = re.match(r"^Điều khoản số (\d+) của hợp đồng\b", it.explanation)
            if ordinal and (not heading or heading[1] != ordinal[1]):
                it = replace(it, explanation="Điều khoản này" + it.explanation[ordinal.end():], sanitized=True)
        status = it.evidence_status
        if not valid and status == "SUPPORTED":
            status = "INSUFFICIENT_EVIDENCE"
            downgraded += 1
        if relevant_rejected and not valid:
            it = replace(it, explanation=_OUT_OF_SCOPE_FALLBACK, sanitized=True, need_review=True)
        it = replace(it, citation_ids=valid, evidence_status=status)
        if (not clause and upload_text and context_compatible and it.basis_type == "LEGAL_VIOLATION" and not it.need_review
                and not it.related_clause_ids and set(it.risk_labels) == {"PROBATION", "WAGE_AMOUNT_COMPONENTS"}
                and it.citation_ids == ["BLLD2019:art26"]):
            pay = grounded_probation_pay_comparison(upload_text, allowed, effective)
            if pay is not None and pay[0] < pay[1]:
                dropped = list(dict.fromkeys([*it.labels_dropped, "WAGE_AMOUNT_COMPONENTS"]))
                it = replace(it, risk_labels=["PROBATION"], labels_dropped=dropped)
        if (local_scope and upload_text and role in {"EMPLOYEE", "EMPLOYER"} and it.sanitized
                and not it.need_review and not it.related_clause_ids and not it.labels_dropped
                and it.risk_labels == ["PROBATION"] and it.evidence_status == "SUPPORTED"
                and valid == ["BLLD2019:art26"]):
            # Monthly units in derived arithmetic are not duration claims by the LLM.
            from app.risk.salary_effect import salary_effect

            extra = salary_effect(it, masked_clause_texts, getattr(effective[valid[0]], "content", ""))
            if extra:
                it = replace(it, explanation=it.explanation + extra.explanation)
                if it.basis_type == "LEGAL_VIOLATION":
                    salary_comparisons.append(extra)
        result.append(_normalize_single_supported_issue(it, clause) if clause else it)
    if salary_comparisons:
        from collections import Counter

        from app.risk.salary_effect import repeated_salary_claim

        # A failed or absent pay card can never suppress evidence on a linked clause.
        counts = Counter(row.clause_id for row in items)
        repeats = {row.clause_id for row in items if counts[row.clause_id] == 1 and "BLLD2019:art26" in candidate_ids.get(row.clause_id, ())
                   and any(repeated_salary_claim(row, masked_clause_texts.get(row.clause_id, ""), c) for c in salary_comparisons)}
        if repeats:
            survivors = [row for row in result if not (row.clause_id in repeats and row.need_review
                           and row.risk_labels in (["WAGE_AMOUNT_COMPONENTS"], ["PROBATION"]) and not row.citation_ids)]
            contradicted += len(result) - len(survivors)
            result = survivors
    return result, CitationStats(outside, not_eff, downgraded, out_of_scope, contradicted, ppe_downgraded)
