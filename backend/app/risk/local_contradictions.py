"""Reject only an isolated allegation disproved by the masked text or active data."""

import re
from unicodedata import normalize

from app.ai.local_review import false_comparison


def norm(text):
    return " ".join(normalize("NFC", text).casefold().split())


def contradicted(item, source, effective):
    if item.need_review or item.related_clause_ids:
        return False
    if (set(item.risk_labels) == {"TERMINATION_SETTLEMENT", "SOCIAL_INSURANCE"} and not item.labels_dropped
            and item.basis_type == "LEGAL_VIOLATION" and item.evidence_status == "SUPPORTED"):
        # Distinguish handing equipment back from the company's separate insurance duty.
        # The product does not assess omissions of clauses or deadlines.
        clause = norm(source)
        claim = norm(item.explanation)
        return bool(
            re.fullmatch(
                r"(?:\d+(?:\.\d+)*[.:] )?khi hợp đồng chấm dứt, (?:bên b|người lao động) bàn giao "
                r"(?:thiết bị|hồ sơ|tài sản)(?:(?:, | và )(?:thiết bị|hồ sơ|tài sản|danh sách các giao dịch đang xử lý))*\. "
                r"(?:bên a|công ty|người sử dụng lao động) xác nhận việc bàn giao, thanh toán các khoản còn phải trả "
                r"và hoàn thành thủ tục xác nhận thời gian tham gia bảo hiểm theo quy định\.?", clause,
            )
            and re.search(r"(?:người lao động|bên b) (?:phải )?hoàn thành thủ tục xác nhận|không nêu cụ thể thời hạn", claim)
        )
    if len(item.risk_labels) != 1:
        return False
    label = item.risk_labels[0]
    text = norm(source)
    claim = norm(item.explanation)
    if re.search(
        r"không|phạt|trái|trừ vào|phải chịu|người lao động chịu|bên b chịu|bị trừ|bồi thường|phải trả|tự động|khấu trừ vào|nếu không|miễn phí cho",
        text,
    ):
        return False

    def law(key):
        return norm(getattr(effective.get(key), "content", "")) if key in item.citation_ids else ""

    # A stand-alone job salary is a possible comparator, not a probation offer.
    # Keep cross-clause evidence, qualifiers and actual trial terms for review.
    if (label == "PROBATION" and not item.labels_dropped and item.basis_type == "LEGAL_VIOLATION"
            and item.evidence_status == "SUPPORTED" and item.citation_ids == ["BLLD2019:art26"]
            and "thử việc" in claim and "85%" in claim and "thấp hơn" in claim
            and not re.search(r"thử|tập sự|học việc|giai đoạn|đào tạo|tạm thời|tháng đầu", text)
            and re.fullmatch(
                r"(?:\d+(?:\.\d+)*[.:] )?mức lương của công việc [^\W\d_]+(?: [^\W\d_]+){0,9} "
                r"là [1-9]\d*(?:\.\d{3})* đồng/tháng(?: \([^\W\d_]+(?: [^\W\d_]+){0,16} đồng\))?\.?", text,
            )):
        return True

    # Local analysis covers stated terms, not omitted provisions. A clause on
    # electronic execution alone gives no evidence of the number of copies.
    if (label == "CONTRACT_FORM_RULES" and not item.labels_dropped
            and item.basis_type == "LEGAL_VIOLATION" and item.evidence_status == "SUPPORTED"
            and item.citation_ids == ["BLLD2019:art14:cl1"]):
        rule = law(item.citation_ids[0])
        return bool(
            re.search(r"\b(?:0?2|hai) bản\b", rule) and "giữ" in rule
            and re.search(r"\b(?:0?[12]|một|hai) bản\b", claim)
            and "giữ" in claim
            and "hợp đồng" in text and "giao kết" in text and "điện tử" in text
            and not re.search(
                r"\b(?:bản|giao(?! kết)|lưu|giữ|sao|cấp|nhận|gửi|tải|truy cập|tra cứu|tiếp cận|"
                r"chỉ|duy nhất|hạn chế|cấm|từ chối|chưa|miệng|lời nói|chữ ký|vô hiệu)\b", text,
            )
        )

    # A bare agreed schedule does not establish work without consent.
    if (label == "WORKING_HOURS_OVERTIME" and not item.labels_dropped and item.evidence_status == "SUPPORTED"
            and item.basis_type in {"UNFAVORABLE", "LEGAL_VIOLATION"}
            and "sự đồng ý" in law("BLLD2019:art107:cl2:pta")
            and re.search(r"không (?:yêu cầu|cần|có) (?:sự )?đồng ý|thiếu (?:điều kiện |sự )?đồng ý", claim)
            and not re.search(r"tiền lương|tiền công|vượt|giới hạn|ngày nghỉ", claim)):
        return bool(re.fullmatch(
            r"(?:\d+(?:\.\d+)*[.:] )?thời (?:giờ|gian) làm việc (?:và|cùng) (?:tăng ca|làm thêm giờ) "
            r"được (?:hai bên )?(?:thống nhất|thỏa thuận)(?: theo lịch của (?:tổ sản xuất|bộ phận|phòng ban))?\.?", text,
        ))
    if label == "DEPOSIT_DOCUMENT_HELD" and not item.labels_dropped and item.basis_type == "LEGAL_VIOLATION":
        from app.risk.local_bounds import returned

        rule = law("BLLD2019:art17:cl1")
        if returned(source) and "giữ bản chính" in rule and "chứng chỉ" in rule:
            return True
    if label == "CONTRACT_TERM_TYPE" and false_comparison(claim):
        term = re.fullmatch(r"(?:\d+(?:\.\d+)*[.:] )?hợp đồng(?: lao động)? có thời hạn (\d{1,3}) tháng(?: kể từ ngày ký)?\.?", text)
        if term and item.citation_ids == ["BLLD2019:art20:cl1:ptb"] and not item.labels_dropped:
            limit = re.search(r"không quá (\d{1,3}) tháng", law(item.citation_ids[0]))
            return bool(
                limit
                and item.basis_type == "LEGAL_VIOLATION"
                and item.evidence_status == "SUPPORTED"
                and 0 < int(term[1]) <= int(limit[1])
                and re.search(rf"(?<![\w.,/]){term[1]} tháng vượt (?:quá )?(?:mức |giới hạn )?(?:tối đa )?{limit[1]} tháng\b", claim)
            )
        fact = re.search(r"xác định thời hạn (\d+) tháng", text)
        ceiling = re.search(r"không quá (\d+) tháng", law("BLLD2019:art20:cl1:ptb"))
        return bool(
            fact
            and ceiling
            and 0 < int(fact[1]) <= int(ceiling[1])
            and re.search(
                rf"(?<![\w.,/]){fact[1]} tháng vượt (?:quá )?(?:mức |giới hạn )?(?:tối đa )?{ceiling[1]} tháng\b",
                claim,
            )
            and not re.search(r"gia hạn|lần thứ|thử việc|ngắn hơn|chấm dứt|tái ký", text)
        )
    if label == "WAGE_AMOUNT_COMPONENTS":
        if "thử việc" in claim and "thử việc" not in text and item.citation_ids == ["BLLD2019:art26"]:
            return "mức lương" in text and "%" not in text and "trước khi trừ" in text
        if (
            "phiếu lương" in claim
            and "riêng lẻ" in claim
            and "gửi phiếu lương ghi riêng" in text
            and not re.search(r"tách|nhiều phiếu|riêng lẻ|từng phiếu|bãi bỏ|từng đợt", text)
        ):
            return "từng khoản khấu trừ" in text
        if ("thấp hơn" in claim and "tối thiểu vùng" in claim and "trước khi trừ" in text
                and not re.search(r"khấu trừ|hạ lương|giảm lương|trừ lương|thử việc|làm thêm|nhưng|tuy nhiên", text)):
            from app.risk.regional import regional_rates

            # A mixed clause still goes to the model. Disprove only a comparison about
            # the explicit base wage, never a deduction or a second obligation.
            rates = regional_rates(item.citation_ids, effective)
            base = re.match(
                r"^(?:\d+(?:\.\d+)*[.:)] )?mức lương (?:theo chức danh|theo công việc|của công việc|cơ bản) là "
                r"(\d{1,3}(?:\.\d{3})+) đồng/tháng\b", text,
            )
            if not base or not rates or re.search(r"khấu trừ|hạ lương|giảm lương|trừ lương|thử việc|làm thêm|nhưng|tuy nhiên", claim):
                return False
            if int(base[1].replace(".", "")) < max(v[0] for v in rates.values()):
                return False
            return bool(re.search(
                r"(?<![\d.,])" + re.escape(base[1]) + r" đồng/tháng thấp hơn (?:mức (?:lương )?)?tối thiểu vùng\b", claim,
            ))
    if (label == "PERSONAL_DATA_PRIVACY" and item.basis_type == "LEGAL_VIOLATION" and not item.labels_dropped
            and item.citation_ids == ["ND356_2025:art6:cl4"] and "dữ liệu cá nhân nhạy cảm" in claim):
        return bool(re.fullmatch(
            r"(?:\d+(?:\.\d+)*[.:] )?(?:bên b|người lao động) chỉ sử dụng (?:dữ liệu và )?tài khoản được cấp để thực hiện nhiệm vụ\. "
            r"khi phát hiện truy cập bất thường, (?:bên b|người lao động) thông báo cho bộ phận (?:phụ trách|an ninh|kỹ thuật)"
            r"(?: để phối hợp xử lý)?\.?", text,
        ))
    if label == "PERSONAL_DATA_PRIVACY" and "giám sát" in claim:
        return bool(
            re.fullmatch(
                r"(?:\d+(?:\.\d+)*[.:] )?(?:(?:bên b|người lao động) chỉ sử dụng [^.!?;]{1,60} để thực hiện nhiệm vụ\. )?"
                r"khi phát hiện truy cập bất thường, (?:bên b|người lao động) thông báo cho [^.!?;]{1,64}\.?",
                text,
            )
            and not re.search(r"giám sát|định vị|theo dõi|thu thập|ghi âm|chia sẻ|cung cấp|đồng ý", text)
        )
    if (label == "PAYMENT_TIMING_METHOD" and item.basis_type == "LEGAL_VIOLATION" and not item.labels_dropped
            and "chậm trả lương" in claim and "phí chuyển tiền" in claim
            and "bất khả kháng" in law("BLLD2019:art97:cl4")
            and re.fullmatch(
                r"(?:\d+(?:\.\d+)*[.:] )?(?:công ty|bên a) trả lương bằng chuyển khoản vào ngày (0?[1-9]|1\d|2[0-8]) "
                r"của tháng kế tiếp và chịu phí chuyển tiền\. nếu ngày \1 trùng ngày nghỉ, "
                r"(?:công ty|bên a) trả vào ngày làm việc liền trước\.?"
                r"(?: tài khoản nhận lương số <bank>_* đứng tên <name>_*(?: tại ngân hàng <org>_*)?\.?)?", text,
            )):
        return True
    if label == "PAYMENT_TIMING_METHOD" and "phí chuyển tiền" in claim:
        # A bank account and payee alone say nothing about allocation of fees.
        if (
            item.citation_ids == ["BLLD2019:art96:cl2"]
            and "phí" in law(item.citation_ids[0])
            and re.fullmatch(
                r"(?:\d+(?:\.\d+)*[.:] )?tài khoản nhận lương số <bank>_* đứng tên <name>_*"
                r"(?: tại ngân hàng <org>_*)?\.?",
                text,
            )
        ):
            return True
        return bool(
            "người sử dụng lao động phải trả" in law("BLLD2019:art96:cl2")
            and re.search(
                r"(?:công ty|bên a) trả lương bằng chuyển khoản vào ngày (\d+) của tháng kế tiếp và chịu phí chuyển tiền\. "
                r"nếu ngày \1 trùng ngày nghỉ, (?:công ty|bên a) trả vào ngày làm việc liền trước\.",
                text,
            )
            and not re.search(r"phí mở|tự chịu|trả chậm|muộn|trừ phí|ngoại lệ|tạm giữ|lùi ngày", text)
        )
    return False


def invalid_trial_claim(item, source, context, effective):
    """Disprove a single duration allegation, never certify the entire trial."""
    if (
        item.need_review
        or item.related_clause_ids
        or item.labels_dropped
        or item.risk_labels != ["PROBATION"]
        or item.basis_type != "LEGAL_VIOLATION"
        or item.evidence_status != "SUPPORTED"
    ):
        return False
    text = norm(source)
    claim = norm(item.explanation)
    fact = re.fullmatch(
        r"(?:\d+(?:\.\d+)*[.:] )?(?:hai bên thỏa thuận|bên b|người lao động) thử việc một lần trong "
        r"(\d{1,3}) ngày kể từ ngày (?:nhận việc|hợp đồng có hiệu lực)"
        r"(?:, hưởng (\d{1,3})% mức lương theo chức danh(?: tại khoản \d+(?:\.\d+)*(?: và nhận đủ các khoản hỗ trợ tại khoản này)?)?)?"
        r"\.?(?: nội dung thử việc là các công việc quy định tại khoản \d+(?:\.\d+)*\.)?",
        text,
    )
    if not fact or not re.search(rf"(?<!\d){fact[1]} ngày vượt (?:quá )?(?:mức |giới hạn )?(?:tối đa )?\d+ ngày", claim):
        return False
    key = "BLLD2019:art25:cl2"
    rule = norm(getattr(effective.get(key), "content", ""))
    cap = re.search(r"không quá (\d+) ngày đối với công việc", rule)
    if not cap or "cao đẳng trở lên" not in rule or not 0 < int(fact[1]) <= int(cap[1]):
        return False
    if fact[2]:
        pay = norm(getattr(effective.get("BLLD2019:art26"), "content", ""))
        minimum = re.search(r"ít nhất phải bằng (\d+)% mức lương của công việc", pay)
        if not minimum or not int(minimum[1]) <= int(fact[2]) <= 100 or "lương" in claim:
            return False
    clauses = [norm(x) for x in context]
    if any(
        re.search(r"trung cấp|sơ cấp|công nhân kỹ thuật|nhân viên nghiệp vụ|quản lý doanh nghiệp|gia hạn thử việc|thử việc lần", x) for x in clauses
    ):
        return False
    if sum(bool(re.search(r"thử việc.{0,50}\d+ ngày", x)) for x in clauses) > 1:
        return False
    # A notice to amend the contract is not the duration of the contract.
    for x in clauses:
        if re.search(r"(?:hợp đồng|hđlđ)[^.!?]{0,100}(?:dưới|ít hơn|không đủ) (?:0?1|một) tháng", x):
            return False
        if re.search(r"(?:hợp đồng|hđlđ)[^.!?]{0,100}\d+ ngày", x) and not re.search(
            r"(?:thay đổi|sửa đổi) (?:hợp đồng|hđlđ) (?:báo|cần báo|phải báo)[^.!?]{0,35}trước (?:ít nhất )?\d+ ngày", x
        ):
            return False
    qualifications = [x for x in clauses if re.search(r"trình độ|bằng cấp|yêu cầu tốt nghiệp", x)]
    if not qualifications:
        # Equality falsifies the model's own cited comparison. It does not prove the job category.
        return item.citation_ids == [key] and fact[1] == cap[1] and false_comparison(claim) and re.search(rf"tối đa {cap[1]} ngày", claim) is not None
    if len(qualifications) != 1 or sum(bool(re.search(r"(?:ở|đảm nhiệm) vị trí", x)) for x in clauses) > 1:
        return False
    job = qualifications[0].replace("không giữ chức vụ quản lý", "")
    return bool(
        not re.search(r"không|vị trí khác|ví dụ|nếu|trước đây|hoặc tương đương|hoặc kinh nghiệm", job)
        and re.search(r"(?:công việc|vị trí)[^.;!?]{0,90}yêu cầu (?:trình độ|tốt nghiệp) (?:đại học|cao đẳng)", job)
    )
