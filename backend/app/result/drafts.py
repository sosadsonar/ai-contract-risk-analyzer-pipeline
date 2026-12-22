"""Dev-only optional wording. Never modifies findings or interpolates contract text."""

import re
from unicodedata import normalize

from app.risk.closed_clause_controls import (
    assigns_payroll_fees,
    employer_fee_basis,
    holds_diploma_until_exit,
    probation_negotiation,
    probation_shortfall,
    single_document_retention,
    single_lateness_fine,
    subjective_bonus,
)


def _draft(role, risk, clause, sources, clauses=None, area=None):
    return _draft_strict(role, risk, clause, sources, clauses, area) or _fallback(role, risk, clause, sources)


def _fallback(role, risk, clause, sources):
    from app.result.draft_templates import fallback_template

    return fallback_template(role, risk, clause, sources)


def _draft_strict(role, risk, clause, sources, clauses=None, area=None):
    if (
        role not in {"EMPLOYEE", "EMPLOYER"}
        or risk.get("needs_review")
        or risk.get("severity") not in {"LOW", "MEDIUM", "HIGH"}
        or risk.get("evidence_status") != "SUPPORTED"
        or len(risk["risk_labels"]) != 1
        or not risk["citation_ids"]
    ):
        return None
    label = risk["risk_labels"][0]
    ambiguous = risk["risk_basis"] == [dict(label=label, basis_type="AMBIGUOUS")]
    negotiation = (
        role == "EMPLOYEE"
        and label == "PROBATION"
        and risk["severity"] == "LOW"
        and risk["risk_basis"] == [dict(label=label, basis_type="UNFAVORABLE")]
    )
    if (not negotiation and risk["risk_basis"] == [dict(label=label, basis_type="UNFAVORABLE")]
            and len(risk["citation_ids"]) == 1 and not risk.get("related_clause_ids") and risk["severity"] == "MEDIUM"):
        from app.risk.local_obligations import perspective

        key = risk["citation_ids"][0]
        law = sources.get(key, {})
        comparison = perspective(clause, key, law.get("content", ""), role)
        if (comparison and comparison.is_finding and comparison.label == label and comparison.reason == risk.get("explanation")
                and law.get("article") == key.split(":")[1][3:] and law.get("clause") == "1"
                and law.get("document_name") in {"Bộ luật Lao động 2019", "Bộ luật Lao động số 45/2019/QH14"}):
            action = "Đề nghị thương lượng lịch làm việc." if role == "EMPLOYEE" else "Làm rõ thời gian bàn giao."
            return {"action": action, "suggested_text": comparison.wording}
        return None
    if not negotiation and not ambiguous and risk["risk_basis"] != [dict(label=label, basis_type="LEGAL_VIOLATION")]:
        return None
    links = risk.get("related_clause_ids", [])
    if links and not ambiguous:
        return None
    ids = risk["citation_ids"]
    if len(ids) in {2, 4} and label == "WAGE_AMOUNT_COMPONENTS" and not ambiguous:
        from types import SimpleNamespace

        from app.risk.regional import area_conflict, hourly_comparison, monthly_comparison, workplace_pay

        catalog = {k: SimpleNamespace(content=sources[k]["content"]) for k in ids if sources.get(k, {}).get("content")}
        pay = monthly_comparison(clause, ids, catalog) or hourly_comparison(clause, ids, catalog)
        if len(ids) == 4:
            pay = workplace_pay(clause, area, ids, catalog)
        if not pay or area_conflict(pay, area) or not pay.violation:
            return None
        for key in pay.ids:
            article = key.split(":art")[1].split(":")[0]
            law = sources[key]
            number = key.split(":")[0].removeprefix("ND").replace("_", "/")
            clause_no = key.rsplit(":cl", 1)[1]
            if law.get("article") != str(article) or law.get("clause") != clause_no or law.get("document_name") != f"Nghị định số {number}/NĐ-CP":
                return None
        if pay.unit == "giờ":
            action = "Đề nghị nâng mức lương giờ." if role == "EMPLOYEE" else "Điều chỉnh mức lương giờ."
            return dict(action=action, suggested_text=(
                f"Khi làm việc trong một giờ và hoàn thành công việc hoặc định mức đã thỏa thuận, mức lương theo công việc "
                f"hoặc chức danh không thấp hơn {pay.floor} đồng/giờ và không thấp hơn mức tối thiểu giờ áp dụng "
                f"tại vùng {pay.region.upper()} ở thời điểm trả lương."
            ))
        action = "Đề nghị nâng mức lương tháng." if role == "EMPLOYEE" else "Điều chỉnh mức lương tháng."
        return dict(action=action, suggested_text=(
            f"Khi làm đủ thời giờ làm việc bình thường trong tháng và hoàn thành công việc hoặc định mức đã thỏa thuận, "
            f"mức lương theo công việc hoặc chức danh không thấp hơn {pay.floor} đồng/tháng và không thấp hơn mức tối thiểu "
            f"áp dụng tại vùng {pay.region.upper()} ở thời điểm trả lương."
        ))
    if len(ids) != 1:
        if label == "WORKING_HOURS_OVERTIME" and len(ids) == 2 and set(ids) == {"BLLD2019:art107:cl2:pta", "BLLD2019:art108"}:
            extra = sources.get("BLLD2019:art108", {})
            key = "BLLD2019:art107:cl2:pta"
            if (
                extra.get("article") != "108"
                or extra.get("document_name") != sources.get(key, {}).get("document_name")
                or "làm thêm" not in extra.get("content", "").lower()
            ):
                return None
        elif label == "WORKING_HOURS_OVERTIME" and len(ids) == 2 and set(ids) == {"BLLD2019:art105:cl1", "BLLD2019:art105:cl2"}:
            key = "BLLD2019:art105:cl1"
            primary = sources.get(key, {})
            extra = sources.get("BLLD2019:art105:cl2", {})
            extra_text = " ".join(normalize("NFC", extra.get("content", "")).lower().split())
            primary_text = " ".join(normalize("NFC", primary.get("content", "")).lower().split())
            cap1 = re.search(r"không quá (\d+) giờ trong 0?1 tuần", primary_text)
            cap2 = re.search(r"không quá (\d+) giờ trong 0?1 tuần", extra_text)
            if (
                extra.get("article") != "105"
                or extra.get("clause") != "2"
                or extra.get("document_name") != primary.get("document_name")
                or "thời giờ làm việc bình thường" not in extra_text
                or not cap1
                or not cap2
                or cap1[1] != cap2[1]
            ):
                return None
        else:
            return None
    else:
        key = ids[0]
    law = sources.get(key)
    if law and (not ambiguous or label == "DEPOSIT_DOCUMENT_HELD") and not negotiation:
        from app.risk.local_obligations import obligation

        duty = obligation(clause, key, law.get("content", ""))
        only_fine = False
        if not duty and key == "BLLD2019:art127:cl2" and label == "PENALTY_DEDUCTION_DAMAGES":
            from app.risk.regional import gross_amount

            first, separator, second = " ".join(clause.split()).partition(". ")
            # Skip only the printed ordinal, not a leading condition or prohibition.
            if re.fullmatch(r"\d+(?:\.\d+)*", first):
                first, separator, second = second.partition(". ")
            if separator and gross_amount(first):
                duty = obligation(second, key, law.get("content", ""))
                only_fine = True
                if not duty:
                    return None
        if duty:
            location = re.fullmatch(r"(BLLD2019|NQ28_2026|ND(\d+)_(\d{4})):art(\d+)(?::cl(\d+))?(?::pt[a-zđ])?", key)
            if not location or (location[4], location[5]) != (law.get("article"), law.get("clause")):
                return None
            names = ({f"Nghị định số {location[2]}/{location[3]}/NĐ-CP"} if location[2] else
                     {"Bộ luật Lao động 2019", "Bộ luật Lao động số 45/2019/QH14"})
            if location[1] == "NQ28_2026":
                names = {"Nghị quyết số 28/2026/QH16"}
            if (not duty.is_finding or label != duty.label or law.get("document_name") not in names
                    or risk["risk_basis"] != [dict(label=label, basis_type=duty.basis)]):
                return None
            if key == "BLLD2019:art17:cl2":
                action = "Đề nghị bỏ yêu cầu nộp tiền bảo đảm." if role == "EMPLOYEE" else "Bỏ yêu cầu thu tiền bảo đảm."
                return {"action": action, "suggested_text": duty.wording}
            if only_fine:
                action = "Đề nghị chỉ thay câu về phạt tiền." if role == "EMPLOYEE" else "Chỉ thay câu về phạt tiền."
                return {"action": action, "suggested_text": duty.wording}
            verb = "Đề nghị sửa quy định về " if role == "EMPLOYEE" else "Điều chỉnh quy định về "
            return {"action": verb + duty.subject.lower() + ".", "suggested_text": duty.wording}
    loc = re.fullmatch(r"BLLD2019:art(\d+)(?::cl(\d+)(?::pt[a-zđ])?)?", key)
    if (
        not law
        or not loc
        or loc.groups() != (law["article"], law.get("clause"))
        or law["document_name"] not in {"Bộ luật Lao động 2019", "Bộ luật Lao động số 45/2019/QH14"}
    ):
        return None
    text = " ".join(normalize("NFC", clause).lower().split())
    basis = " ".join(normalize("NFC", law["content"]).lower().split())
    if negotiation:
        if key != "BLLD2019:art26" or not probation_negotiation(clause, basis):
            return None
        return {
            "action": "Bạn có thể thương lượng để hưởng đủ lương trong thời gian thử việc.",
            "suggested_text": "Lương thử việc bằng 100% mức lương của công việc. Các khoản hỗ trợ đã thỏa thuận được giữ nguyên.",
        }
    if ambiguous:
        if links and (label != "PAYMENT_TIMING_METHOD" or len(links) != 1):
            return None
        if label == "PAYMENT_TIMING_METHOD" and key == "BLLD2019:art97:cl2" and links and "tính chu kỳ" in basis:
            from app.risk.citation_validator import _next_month_payday

            first = _next_month_payday((clauses or {}).get(links[0], ""))
            second = _next_month_payday(clause)
            if not first or not second or first == second:
                return None
            subject = f"một ngày trả lương thống nhất thay cho hai mốc ngày {first} và ngày {second}"
            wording = "Các bên thống nhất một ngày trả lương cố định của tháng kế tiếp và ghi cùng ngày đó tại mọi điều khoản về kỳ trả lương."
        elif (
            label == "REST_AND_LEAVE"
            and key == "BLLD2019:art113:cl4"
            and "thông báo trước" in basis
            and "lịch nghỉ" in text
            and "thời gian hợp lý" in text
            and not re.search(r"\d+ ngày|không", text)
        ):
            subject = "thời hạn báo trước lịch nghỉ"
            wording = "Hai bên thống nhất bằng văn bản số ngày báo trước. Người sử dụng lao động thông báo lịch nghỉ năm theo thời hạn đã thống nhất."
        elif (
            label == "BONUS_BENEFITS"
            and key == "BLLD2019:art104:cl1"
            and "hoàn thành công việc" in basis
            and subjective_bonus(clause)
        ):
            subject = "tiêu chí xét thưởng"
            wording = "Việc xét thưởng dựa trên các tiêu chí, cách đo kết quả và kỳ đánh giá được công bố trước trong quy chế thưởng."
        else:
            return None
        action = "Đề nghị thống nhất " if role == "EMPLOYEE" else "Ghi rõ "
        return {"action": action + subject + ".", "suggested_text": wording}
    from app.risk.local_bounds import bound

    measure = bound(clause, key, basis)
    if measure and measure.violation and measure.label == label and not negotiation:
        verb = "Đề nghị điều chỉnh " if role == "EMPLOYEE" else "Điều chỉnh "
        return {"action": verb + measure.subject.lower() + ".", "suggested_text": measure.wording}
    if single_lateness_fine(clause) and label == "PENALTY_DEDUCTION_DAMAGES":
        text = text.replace("không có lý do chính đáng", "")
    if re.search(r"\b(không|chẳng|cấm|trừ|ngoại lệ|tự nguyện|hoàn trả ngay|trả lại ngay|đã hủy|nghiêm cấm|bãi bỏ|chưa từng|đã bỏ)\b", text):
        return None
    if label == "CONTRACT_TERM_TYPE" and key == "BLLD2019:art20:cl1:ptb":
        term = re.fullmatch(
            r"(?:\d+(?:\.\d+)*[.:] )?hợp đồng lao động xác định thời hạn (\d{1,3}) tháng kể từ ngày có hiệu lực\.?", text
        )
        cap = re.search(r"không quá (\d{1,3}) tháng kể từ thời điểm có hiệu lực", basis)
        if not term or not cap or "hợp đồng lao động xác định thời hạn" not in basis or not 0 < int(cap[1]) < int(term[1]):
            return None
        subject = "thời hạn hợp đồng"
        wording = f"Hai bên ghi rõ ngày hết hạn hợp đồng, không quá {cap[1]} tháng kể từ thời điểm hợp đồng có hiệu lực."
    elif label == "REST_AND_LEAVE" and key == "BLLD2019:art113:cl1:pta":
        minimum = re.search(r"(\d+) ngày làm việc đối với người làm công việc trong điều kiện bình thường", basis)
        count = re.findall(r"nghỉ hằng năm (\d+) ngày làm việc hưởng nguyên lương", text)
        if (
            not minimum
            or len(count) != 1
            or not 0 < int(count[0]) < int(minimum[1])
            or "làm việc đủ 12 tháng" not in text
            or "điều kiện bình thường" not in text
            or re.search(r"chưa|bổ sung|cộng thêm|từng đợt|đợt đầu|dưới 18|khuyết tật|độc hại", text)
        ):
            return None
        subject = "số ngày nghỉ hằng năm"
        wording = (
            f"Người lao động làm việc đủ 12 tháng trong điều kiện bình thường được nghỉ hằng năm ít nhất {minimum[1]} ngày làm việc "
            "hưởng nguyên lương, cộng thêm ngày nghỉ theo thâm niên nếu có."
        )
    elif label == "PAYMENT_TIMING_METHOD" and key == "BLLD2019:art96:cl2":
        if not assigns_payroll_fees(clause) or not employer_fee_basis(basis):
            return None
        subject = "trách nhiệm thanh toán phí trả lương"
        wording = "Người sử dụng lao động trả các loại phí liên quan đến việc mở tài khoản và chuyển tiền lương."
    elif label == "PROBATION" and key == "BLLD2019:art25:cl2":
        cap = re.search(r"không quá (\d{1,3}) ngày đối với công việc [^.;!?]*từ cao đẳng trở lên", basis)
        fact = re.fullmatch(
            r"(?:\d+(?:\.\d+)*[.:] )?công việc yêu cầu trình độ (?:đại học|cao đẳng(?: trở lên)?)"
            r"(?:\. hai bên thỏa thuận|,| được)? thử việc (?:một|0?1) lần trong (\d{1,3}) ngày\.?",
            text,
        )
        if not cap or not fact or not 0 < int(cap[1]) < int(fact[1]):
            return None
        subject = "thời hạn thử việc"
        wording = f"Hai bên thỏa thuận thử việc một lần đối với công việc này, thời gian thử việc không quá {cap[1]} ngày."
    elif label == "PROBATION" and key == "BLLD2019:art26":
        floor = probation_shortfall(clause, basis)
        if floor is None:
            return None
        subject = "mức lương trong thời gian thử việc"
        wording = f"Tiền lương trong thời gian thử việc do hai bên thỏa thuận và ít nhất bằng {floor}% mức lương của công việc đó."
    elif label == "DEPOSIT_DOCUMENT_HELD" and key.endswith(":art17:cl1") and "giữ bản chính" in basis:
        if not holds_diploma_until_exit(clause) and not single_document_retention(clause, allow_generic_diploma=True):
            return None
        subject = "việc đối chiếu giấy tờ"
        wording = "Người lao động giữ bản chính giấy tờ của mình. Khi cần đối chiếu, hai bên kiểm tra và hoàn trả bản chính ngay sau khi đối chiếu."
    elif label == "DEPOSIT_DOCUMENT_HELD" and key.endswith(":art17:cl2") and "bảo đảm bằng tiền" in basis:
        if not re.search(r"(?:bên b|người lao động) phải (?:đặt cọc|ký quỹ|nộp tiền bảo đảm)", text):
            return None
        action = "Đề nghị bỏ yêu cầu nộp tiền bảo đảm." if role == "EMPLOYEE" else "Bỏ yêu cầu thu tiền bảo đảm."
        wording = "Người lao động không phải đặt cọc hoặc giao tài sản để bảo đảm việc thực hiện hợp đồng lao động."
        return {"action": action, "suggested_text": wording}
    elif label == "PENALTY_DEDUCTION_DAMAGES" and key.endswith(":art127:cl2") and "phạt tiền" in basis:
        if not re.search(r"(?:phạt tiền|bị phạt \d)", text) or not re.search(r"kỷ luật|nội quy|đi muộn|đi trễ", text):
            return None
        subject = "hình thức xử lý kỷ luật"
        wording = "Việc xử lý kỷ luật lao động thực hiện theo quy định pháp luật. Không phạt tiền hoặc cắt lương thay cho xử lý kỷ luật."
    elif label == "WORKING_HOURS_OVERTIME" and key.endswith(":art107:cl2:pta") and "sự đồng ý" in basis:
        if not re.search(r"bắt buộc (?:phải )?làm thêm|làm thêm[^.!?]{0,140}[.]? [^.!?]{0,50}bắt buộc tham gia", text) or re.search(
            r"khẩn cấp|thiên tai|hỏa hoạn|điều 108|quốc phòng|an ninh", text
        ):
            return None
        subject = "cách xác nhận làm thêm giờ"
        wording = (
            "Trước khi tổ chức làm thêm giờ, người sử dụng lao động lấy ý kiến và chỉ bố trí "
            "khi người lao động đồng ý, trừ trường hợp pháp luật có quy định khác."
        )
    elif label == "WAGE_AMOUNT_COMPONENTS" and key.endswith(":art98:cl1:pta"):
        minimum = re.search(r"\bngày thường,\s*ít nhất bằng (\d{1,3})%", basis)
        rates = re.findall(r"(?<![\d.,])(\d{1,3})\s*%", text)
        if (
            not minimum
            or len(rates) != 1
            or int(rates[0]) >= int(minimum[1])
            or "làm thêm" not in text
            or not re.search(r"ngày (?:làm việc bình |bình )?thường", text)
            or not re.search(r"làm thêm[^.;!?]{0,100}(?:thanh toán|trả|tính)(?: bằng)? \d{1,3}\s*%\s*(?:mức |tiền )?lương", text)
            or re.search(r"\b(?:2[234]|0?[0-5])\s*(?:giờ|h\b|:\d\d)|cuối tuần|chủ nhật|thứ bảy", text)
            or re.search(r"đêm|ngày nghỉ|ngày lễ|tết|phụ cấp|thưởng|cộng thêm", text)
        ):
            return None
        subject = "mức trả cho giờ làm thêm vào ngày thường"
        wording = (
            f"Đối với giờ làm thêm ban ngày vào ngày làm việc bình thường, người lao động được trả ít nhất {minimum[1]}% "
            "tiền lương giờ thực trả của công việc đang làm vào ngày làm việc bình thường."
        )
    else:
        return None
    verb = "Đề nghị hai bên làm rõ " if role == "EMPLOYEE" else "Rà soát và ghi rõ "
    return {"action": verb + subject + ".", "suggested_text": wording}


# XML 1.0 excludes these code points even in otherwise valid JSON strings.
_INVALID_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def checked_recommendation(value: object) -> dict[str, str] | None:
    """Keep the optional v2 block only if both fields are usable in JSON and Word."""
    if not isinstance(value, dict) or value.keys() != {"action", "suggested_text"}:
        return None
    if any(not isinstance(s, str) or not s.strip() or _INVALID_XML.search(s) for s in value.values()):
        return None
    return value.copy()


def project(data, *, area=None):
    sources = {c["citation_id"]: c for c in data["citations"]}
    clauses = {c["clause_id"]: c["original_text"] for c in data["clauses"]}
    risks = []
    for original in data["risks"]:
        risk = original.copy()
        risk.pop("recommendation", None)
        try:
            suggestion = _draft(data["role"], risk, clauses.get(risk["clause_id"], ""), sources, clauses, area)
        except (ValueError, TypeError, AttributeError, LookupError, ArithmeticError):
            # Optional wording may fail independently. Never echo contract data in an error.
            suggestion = None
        suggestion = checked_recommendation(suggestion)
        if suggestion:
            risk["recommendation"] = suggestion
        risks.append(risk)
    return dict(data, schema_version="final_result_v2", risks=risks)
