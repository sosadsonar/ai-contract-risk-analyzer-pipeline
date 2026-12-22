"""Closed term/trial facts for the local evidence path. Never infer a month from 30 days."""

import re

from app.risk.closed_clause_controls import probation_pay_fact
from app.risk.local_bounds import norm, single_term

SHORT = "BLLD2019:art24:cl3"
TERM = "BLLD2019:art20:cl1:ptb"
DELAY = "BLLD2019:art97:cl4"


def term_value(text):
    clause = single_term(text, {"thời hạn hợp đồng", "thời hạn hợp đồng lao động", "thời hạn"})
    return re.fullmatch(
        r"(?:(?:hợp đồng(?: lao động)?|hđlđ) có thời hạn|thời hạn (?:hợp đồng(?: lao động)?|hđlđ)(?: là|:)?) "
        r"(\d{1,3}) (ngày|tuần|tháng)", clause,
    )


def trial_value(text):
    clause = single_term(text, {"thử việc", "thời gian thử việc"})
    return re.fullmatch(
        r"(?:(?:bên b|người lao động|nhân viên) (?:phải )?thử việc(?: trong)?|thời gian thử việc(?: là|:)?) "
        r"(\d{1,3}) ngày", clause,
    )


def _short(term):
    # Conservative only. The shortest calendar month has 28 days.
    return term and 0 < int(term[1]) <= {"ngày": 27, "tuần": 3, "tháng": 0}[term[2]]


def _rule(law):
    return re.fullmatch(
        r"(?:3\. )?không áp dụng thử việc đối với người lao động giao kết hợp đồng lao động có thời hạn dưới 0?1 tháng\.?",
        norm(getattr(law, "content", "")),
    )


def _neutral_trial_context(text):
    # The segmenter may retain a heading as its own clause. Never ignore a
    # duration, qualifier, negation or amendment following that heading.
    return bool(re.fullmatch(
        r"điều \d+[a-zđ]?[.:] (?:thử việc|thời gian thử việc|lương thử việc|thời hạn (?:hợp đồng(?: lao động)?|hđlđ))[.:]?",
        norm(text),
    ) or probation_pay_fact(text))


def short_reason(target, linked, others, role, law):
    trial, term = trial_value(target), term_value(linked)
    if not trial or not int(trial[1]) or not _short(term) or not _rule(law):
        return None
    if role not in {"EMPLOYEE", "EMPLOYER"} or any(
        term_value(t) or re.search(r"thử việc|thời hạn (?:hợp đồng|hđlđ)|(?:hợp đồng|hđlđ).{0,60}thời hạn|phụ lục|gia hạn|thay thế|hủy bỏ", norm(t))
        for t in others if not _neutral_trial_context(t)
    ):
        return None
    subject = "Bạn bị yêu cầu" if role == "EMPLOYEE" else "Doanh nghiệp yêu cầu người lao động"
    return (
        f"{subject} thử việc {trial[1]} ngày trong khi hợp đồng chỉ có thời hạn {term[1]} {term[2]}. "
        "Không áp dụng thử việc đối với hợp đồng lao động có thời hạn dưới một tháng."
    )


def confirmed_pair(item, texts, role, allowed, effective):
    """Rebuild the exact role-specific statement. A graph edge alone proves nothing."""
    if (not item.sanitized or item.need_review or item.labels_dropped or item.basis_type != "LEGAL_VIOLATION"
            or item.risk_labels != ["PROBATION"] or item.evidence_status != "SUPPORTED"
            or item.citation_ids != [SHORT] or SHORT not in allowed or len(item.related_clause_ids) != 1):
        return False
    link = item.related_clause_ids[0]
    if link == item.clause_id:
        return False
    reason = short_reason(texts.get(item.clause_id, ""), texts.get(link, ""),
                          (s for k, s in texts.items() if k not in {item.clause_id, link}), role, effective.get(SHORT))
    return bool(reason and item.explanation == reason)


def _mentions_measure(claim, number, unit):
    # A digit suffix in a longer value, fraction or decimal is not corroboration.
    return re.search(rf"(?<!\w)(?<!\d[.,/]){re.escape(number)} {re.escape(unit)}\b", claim) is not None


def disproved_duration_or_delay(item, source, texts, effective):
    """Reject a specific unsupported allegation, never certify an entire contract."""
    if item.related_clause_ids or item.need_review or item.labels_dropped or item.evidence_status != "SUPPORTED":
        return False
    if (set(item.citation_ids) == {SHORT, TERM} and item.risk_labels == ["CONTRACT_TERM_TYPE"]
            and _rule(effective.get(SHORT)) and "thử việc" in norm(item.explanation)):
        key = TERM
    elif len(item.citation_ids) == 1:
        key = item.citation_ids[0]
    else:
        return False
    rule = norm(getattr(effective.get(key), "content", ""))
    claim = norm(item.explanation)
    if item.risk_labels == ["PAYMENT_TIMING_METHOD"] and item.basis_type in {"UNFAVORABLE", "LEGAL_VIOLATION"} and key == DELAY:
        pay = single_term(source, {"thanh toán", "trả lương", "phương thức trả lương"})
        return bool(
            re.fullmatch(r"(?:bên a|công ty|người sử dụng lao động) trả lương vào ngày (?:0?[1-9]|1\d|2[0-8]) "
                         r"h[àằ]ng tháng qua số tài khoản <bank>_* tại ngân hàng <org>_*", pay)
            and "bất khả kháng" in rule and "không thể trả lương đúng hạn" in rule
            and (
                (item.basis_type == "UNFAVORABLE" and re.search(r"\bnếu\b", claim))
                or (item.basis_type == "LEGAL_VIOLATION" and "trả lương" in claim and "vi phạm" in claim
                    and re.search(r"chậm|thời hạn|đúng hạn", claim))
            )
            and not re.search(r"mâu thuẫn|không thống nhất|phí", claim)
            and not any(re.search(r"trả lương|chuyển lương|chậm lương|thanh toán lương|kỳ lương|nợ lương|chậm trả", norm(t))
                        for k, t in texts.items() if k != item.clause_id)
        )
    if item.basis_type != "LEGAL_VIOLATION":
        return False
    if item.risk_labels == ["CONTRACT_TERM_TYPE"]:
        term = term_value(source)
        if not term or not int(term[1]) or not _mentions_measure(claim, term[1], term[2]):
            return False
        ceiling = norm(getattr(effective.get(TERM), "content", ""))
        if "xác định thời hạn" not in ceiling:
            return False
        limit = re.search(r"không quá (\d{1,3}) tháng kể từ thời điểm có hiệu lực", ceiling)
        if key == SHORT:
            return bool(limit and _rule(effective.get(key)) and term[2] == "tháng"
                        and int(term[1]) <= int(limit[1]) and "thử việc" in claim)
        return bool(key == TERM and limit and int(limit[1]) and _mentions_measure(claim, limit[1], "tháng")
                    and re.search(r"tối đa|giới hạn|vượt", claim)
                    and (_short(term) or (term[2] == "tháng" and int(term[1]) <= int(limit[1]))))
    if item.risk_labels == ["PROBATION"] and re.fullmatch(r"BLLD2019:art25:cl[1-4]", key):
        trial = trial_value(source)
        terms = [v for t in texts.values() if (v := term_value(t))]
        if (not trial or len(terms) != 1 or terms[0][2] != "tháng" or not int(terms[0][1])
                or any(re.search(r"thử việc|gia hạn|phụ lục", norm(t)) for k, t in texts.items()
                       if k != item.clause_id and not _neutral_trial_context(t))):
            return False
        cap = re.search(r"không quá (\d+) ngày", rule)
        other = norm(getattr(effective.get("BLLD2019:art25:cl4"), "content", ""))
        minimum_cap = re.fullmatch(r"(?:4\. )?không quá (\d+) ngày làm việc đối với công việc khác\.?", other)
        return bool(cap and minimum_cap and 0 < int(trial[1]) <= min(int(cap[1]), int(minimum_cap[1]))
                    and _mentions_measure(claim, trial[1], "ngày")
                    and (
                        re.search(r"vượt|không quá|tối đa", claim)
                        or (
                            "chỉ cho phép thử việc một lần đối với mỗi công việc" in claim
                            and not any(re.search(r"lần|lặp lại|thử lại|tái tuyển|trước đó|đã từng", norm(t)) for t in texts.values())
                        )
                    ))
    return False
