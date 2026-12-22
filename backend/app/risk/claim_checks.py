"""Check discipline polarity across citations and other single-source findings. No inferred party aliases or unstated limits."""

import re


def _norm(value):
    return " ".join(value.casefold().split())


def _term_months(text):
    match = re.fullmatch(
        r"thời hạn (?:của )?(?:hợp đồng(?: lao động)?|lần giao kết đầu tiên) (?:là )?(?:tròn )?"
        r"(\d{1,3}|một|hai|ba) (tháng|năm)(?: (?:tính )?từ ngày có hiệu lực)?",
        text,
    )
    if not match:
        return None
    amount, unit = match.groups()
    n = int(amount) if amount.isdecimal() else {"một": 1, "hai": 2, "ba": 3}[amount]
    return n * (12 if unit == "năm" else 1)


def _declared_as(name, role, clauses):
    """Trust only standalone, unambiguous party declarations in one sentence."""
    pattern = re.compile(re.escape(name) + r" là (người sử dụng lao động|người lao động)")
    roles = set()
    for text in clauses.values():
        for part in re.split(r"[.?!;\n]", text):
            sentence = _norm(part)
            if name + " là " not in sentence:
                continue
            match = pattern.fullmatch(sentence)
            if not match:
                return False
            roles.add(match[1])
    return roles == {role}


def assess(item, text, law, clauses):
    """Return drop only for a contradicted claim, review for a gap in the cited evidence."""
    (label,) = item.risk_labels
    body = re.sub(r"^\d+(?:\.\d+)*[.)]\s+", "", _norm(text)).removesuffix(".")
    claim = _norm(item.explanation)
    if not body or len(body) > 600 or re.search(r"[;!?]|\.\s| nhưng | tuy nhiên | ngoại trừ | trừ khi ", body):
        return None

    if label == "DISCIPLINE_OBLIGATION":
        if "kỷ luật" not in body or "hình thức" not in claim:
            return None
        if len(item.citation_ids) > 1 and (
            not re.search(r"\bcho phép (?:cộng dồn|áp dụng đồng thời)\b", claim)
            or re.search(r"\b(?:không|chưa) cho phép|\b(?:ngoại trừ|trừ|nhưng|tuy nhiên|ngoại lệ)\b", body + " " + claim)
        ):
            return None
        if re.search(r"\bkhông (?:được )?(?:cộng dồn|áp dụng đồng thời) (?:nhiều|hai|2) hình thức", body):
            return "review"
        return None

    (key,) = item.citation_ids
    source = _norm(law.content)
    if label == "TRAINING_COMMITMENT":
        limit = re.search(r"(?:tối đa|không quá) (\d+) (tháng|năm)\b", claim)
        if limit and not re.search(r"\b" + re.escape(limit[1] + " " + limit[2]) + r"\b", source):
            return "review"

    if label == "OSH_OBLIGATION" and "khám sức khỏe" in body and "khám sức khỏe" in claim:
        if "khám sức khỏe" not in source and "khám định kỳ" not in source:
            return "review"

    if label == "BONUS_BENEFITS" and key == "BLLD2019:art104:cl2" and "công bố" in claim:
        if re.search(r"quy chế (?:thưởng )?đã công bố và (?:tham vấn|tham khảo ý kiến)", body) and not re.search(
            r"\b(?:không|chưa|trừ|thiếu)\b", body
        ):
            return "review"

    if item.basis_type != "LEGAL_VIOLATION":
        return None
    if label == "CONTRACT_TERM_TYPE" and key == "BLLD2019:art20:cl1:ptb":
        months = _term_months(body)
        bound = re.search(r"không quá (\d+) tháng", source)
        if (
            months
            and bound
            and months <= int(bound[1])
            and "vượt quá" in claim
            and re.search(rf"\b{bound[1]} tháng\b", claim)
            and not re.search(r"\b(không|chưa|chẳng)\b", claim)
        ):
            return "drop"

    if label == "PAYMENT_TIMING_METHOD" and key == "BLLD2019:art96:cl2" and "phí" in claim:
        payer = re.fullmatch(
            r"(bên [ab]|người sử dụng lao động) (?:trả|thanh toán|chịu) toàn bộ (?:chi )?phí ngân hàng "
            r"(?:khi |để )?(?:mở|lập) tài khoản và chuyển (?:tiền )?lương(?: cho (bên [ab]|người lao động))?",
            body,
        )
        if payer and "người sử dụng lao động phải trả" in source:
            name, recipient = payer.groups()
            if recipient and recipient != "người lao động":
                if recipient == name or not _declared_as(recipient, "người lao động", clauses):
                    return None
            if name == "người sử dụng lao động":
                return "drop"
            if _declared_as(name, "người sử dụng lao động", clauses):
                return "drop"

    if (
        label == "TERMINATION_GROUNDS_NOTICE"
        and key == "BLLD2019:art35:cl2:ptb"
        and "không được trả đủ lương" in source
        and "không báo trước" in claim
        and "lương" in claim
    ):
        if re.fullmatch(
            r"(?:người lao động|bên [ab]) (?:được|có quyền) (?:nghỉ việc|chấm dứt hợp đồng) không (?:cần )?báo trước "
            r"khi (?:công ty|người sử dụng lao động) (?:cố ý )?không trả đủ lương và không thuộc trường hợp ngoại lệ",
            body,
        ):
            if body.startswith("người lao động ") or _declared_as(body[:5], "người lao động", clauses):
                return "drop"
    return None


def unresolved_privacy_scope(item, text, laws):
    claim = _norm(item.explanation)
    if item.basis_type != "LEGAL_VIOLATION" and (
        not re.search(r"\b(?:trái (?:với )?(?:quy định|yêu cầu pháp luật)|vi phạm pháp luật)\b", claim)
        or re.search(r"\b(?:không|chưa|có thể|nguy cơ)\b", claim)
    ):
        return False
    body = re.sub(r"^\d+(?:\.\d+)*[.)]\s+", "", _norm(text)).removesuffix(".")
    if re.search(r"[;!?]|\.\s|\b(?:bán|bất kể|không cần|nhưng|trừ khi)\b", body):
        return False
    return any("thỏa thuận" in _norm(law.content) for law in laws) and bool(
        re.search(r"\b(?:mục đích|thời hạn) (?:khác )?(?:chưa xác định|sẽ xác định|chưa được xác định)\b", body)
    )
