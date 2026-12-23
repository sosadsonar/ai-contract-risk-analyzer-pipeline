"""Verified closed-template fallback recommendations keyed strictly by (risk_label, citation_id).

Never interpolates raw contract text, never invents legal numbers, and only runs after
citation metadata, anchor keywords, and compliant-negation guards pass.
"""

from __future__ import annotations

import re
from unicodedata import normalize

_DOC_NAMES: dict[str, set[str]] = {
    # Core labor codes & implementing regulations (2012-2026)
    "BLLD2012": {"Bộ luật Lao động số 10/2012/QH13", "Bộ luật Lao động 2012"},
    "BLLD2019": {"Bộ luật Lao động 2019", "Bộ luật Lao động số 45/2019/QH14"},
    "ND05_2015": {"Nghị định số 05/2015/NĐ-CP", "Nghị định 05/2015/NĐ-CP"},
    "ND148_2018": {"Nghị định số 148/2018/NĐ-CP", "Nghị định 148/2018/NĐ-CP"},
    "ND145_2020": {"Nghị định số 145/2020/NĐ-CP", "Nghị định 145/2020/NĐ-CP"},
    "ND337_2025": {"Nghị định số 337/2025/NĐ-CP", "Nghị định 337/2025/NĐ-CP"},
    "NQ28_2026": {"Nghị quyết số 28/2026/QH16"},
    "TT10_2020": {"Thông tư số 10/2020/TT-BLĐTBXH", "Thông tư 10/2020/TT-BLĐTBXH"},
    # Regional minimum wage decrees (2018-2027)
    "ND141_2017": {"Nghị định số 141/2017/NĐ-CP", "Nghị định 141/2017/NĐ-CP"},
    "ND157_2018": {"Nghị định số 157/2018/NĐ-CP", "Nghị định 157/2018/NĐ-CP"},
    "ND90_2019": {"Nghị định số 90/2019/NĐ-CP", "Nghị định 90/2019/NĐ-CP"},
    "ND38_2022": {"Nghị định số 38/2022/NĐ-CP", "Nghị định 38/2022/NĐ-CP"},
    "ND74_2024": {"Nghị định số 74/2024/NĐ-CP", "Nghị định 74/2024/NĐ-CP"},
    "ND293_2025": {"Nghị định số 293/2025/NĐ-CP", "Nghị định 293/2025/NĐ-CP"},
    "ND399_2026": {"Nghị định số 399/2026/NĐ-CP", "Nghị định 399/2026/NĐ-CP"},
    # Social, Health & Unemployment Insurance
    "BHXH2014": {"Luật Bảo hiểm xã hội số 58/2014/QH13", "Luật Bảo hiểm xã hội 2014"},
    "ND115_2015": {"Nghị định số 115/2015/NĐ-CP", "Nghị định 115/2015/NĐ-CP"},
    "BHXH2024": {"Luật Bảo hiểm xã hội số 41/2024/QH15", "Luật Bảo hiểm xã hội 2024"},
    "ND158_2025": {"Nghị định số 158/2025/NĐ-CP", "Nghị định 158/2025/NĐ-CP"},
    "ND159_2025": {"Nghị định số 159/2025/NĐ-CP", "Nghị định 159/2025/NĐ-CP"},
    "BHYT2008": {"Luật Bảo hiểm y tế số 25/2008/QH12 (sửa đổi 2014)", "Luật Bảo hiểm y tế 2008"},
    "BHYT2024": {"Luật sửa đổi, bổ sung một số điều của Luật Bảo hiểm y tế số 51/2024/QH15", "Luật Bảo hiểm y tế 2024"},
    "ND188_2025": {"Nghị định số 188/2025/NĐ-CP", "Nghị định 188/2025/NĐ-CP"},
    "VL2013": {"Luật Việc làm số 38/2013/QH13", "Luật Việc làm 2013"},
    "ND28_2015": {"Nghị định số 28/2015/NĐ-CP", "Nghị định 28/2015/NĐ-CP"},
    "ND61_2020": {"Nghị định số 61/2020/NĐ-CP", "Nghị định 61/2020/NĐ-CP"},
    "VL2025": {"Luật Việc làm số 74/2025/QH15", "Luật Việc làm 2025"},
    "ND374_2025": {"Nghị định số 374/2025/NĐ-CP", "Nghị định 374/2025/NĐ-CP"},
    # OSH & Hazardous / Minor / Retirement
    "ATVSLD2015": {"Luật An toàn, vệ sinh lao động số 84/2015/QH13", "Luật An toàn, vệ sinh lao động 2015"},
    "ND39_2016": {"Nghị định số 39/2016/NĐ-CP", "Nghị định 39/2016/NĐ-CP"},
    "ND44_2016": {"Nghị định số 44/2016/NĐ-CP", "Nghị định 44/2016/NĐ-CP"},
    "TT09_2020": {"Thông tư số 09/2020/TT-BLĐTBXH", "Thông tư 09/2020/TT-BLĐTBXH"},
    "TT11_2020": {"Thông tư số 11/2020/TT-BLĐTBXH", "Thông tư 11/2020/TT-BLĐTBXH"},
    "ND135_2020": {"Nghị định số 135/2020/NĐ-CP", "Nghị định 135/2020/NĐ-CP"},
    # Foreign workers
    "ND152_2020": {"Nghị định số 152/2020/NĐ-CP", "Nghị định 152/2020/NĐ-CP"},
    "ND70_2023": {"Nghị định số 70/2023/NĐ-CP", "Nghị định 70/2023/NĐ-CP"},
    "ND219_2025": {"Nghị định số 219/2025/NĐ-CP", "Nghị định 219/2025/NĐ-CP"},
    # Trade union & Personal data & Civil & Procedure
    "CD2012": {"Luật Công đoàn số 12/2012/QH13", "Luật Công đoàn 2012"},
    "CD2024": {"Luật Công đoàn số 50/2024/QH15", "Luật Công đoàn 2024"},
    "ND13_2023": {"Nghị định số 13/2023/NĐ-CP", "Nghị định 13/2023/NĐ-CP"},
    "BVDLCN2025": {"Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15", "Luật Bảo vệ dữ liệu cá nhân 2025"},
    "ND356_2025": {"Nghị định số 356/2025/NĐ-CP", "Nghị định 356/2025/NĐ-CP"},
    "BLDS2015": {"Bộ luật Dân sự số 91/2015/QH13", "Bộ luật Dân sự 2015"},
    "BLTTDS2015": {"Bộ luật Tố tụng dân sự số 92/2015/QH13", "Bộ luật Tố tụng dân sự 2015"},
    # Personal income tax
    "TTNCN2007": {"Luật Thuế thu nhập cá nhân số 04/2007/QH12 (sửa đổi)", "Luật Thuế thu nhập cá nhân 2007"},
    "TTNCN2025": {"Luật Thuế thu nhập cá nhân số 109/2025/QH15", "Luật Thuế thu nhập cá nhân 2025"},
    "ND253_2026": {"Nghị định số 253/2026/NĐ-CP", "Nghị định 253/2026/NĐ-CP"},
    "TT87_2026": {"Thông tư số 87/2026/TT-BTC", "Thông tư 87/2026/TT-BTC"},
    # Administrative sanctions
    "ND95_2013": {"Nghị định số 95/2013/NĐ-CP", "Nghị định 95/2013/NĐ-CP"},
    "ND88_2015": {"Nghị định số 88/2015/NĐ-CP", "Nghị định 88/2015/NĐ-CP"},
    "ND28_2020": {"Nghị định số 28/2020/NĐ-CP", "Nghị định 28/2020/NĐ-CP"},
    "ND12_2022": {"Nghị định số 12/2022/NĐ-CP", "Nghị định 12/2022/NĐ-CP"},
    "ND2832026": {"Nghị định số 283/2026/NĐ-CP", "Nghị định 283/2026/NĐ-CP"},
}

_CID_RE = re.compile(r"^([A-Z0-9_]+):art(\d+)(?::cl(\d+))?(?::pt[a-zđ])?$")

# Compliant-negation guards: if a clause explicitly states compliance/prohibition of the risk, never suggest replacing it.
_COMPLIANT_GUARDS: dict[str, re.Pattern[str]] = {
    "DEPOSIT_DOCUMENT_HELD": re.compile(r"\b(?:không (?:được |bị )?(?:giữ|nộp|đặt cọc|ký quỹ|yêu cầu)|hoàn trả ngay|trả lại ngay|tự giữ)\b"),
    "PENALTY_DEDUCTION_DAMAGES": re.compile(r"\b(?:không (?:được )?(?:phạt tiền|cắt lương|khấu trừ)|nghiêm cấm phạt tiền)\b"),
    "DISCIPLINE_OBLIGATION": re.compile(r"\b(?:không (?:được )?(?:cộng dồn|áp dụng đồng thời|áp dụng nhiều)\s+(?:nhiều |hai |2 )?hình thức)\b"),
    "WORKING_HOURS_OVERTIME": re.compile(r"\b(?:không (?:bị |được )?bắt buộc làm thêm|tự nguyện làm thêm|chỉ làm thêm khi có sự đồng ý)\b"),
    "PROBATION": re.compile(r"\b(?:không (?:được trả|thấp hơn)|ít nhất (?:bằng )?(?:8[5-9]|9\d|100)\s*%)\b"),
    "PAYMENT_TIMING_METHOD": re.compile(r"\b(?:được hoàn(?: lại)? (?:toàn bộ )?(?:chi )?phí|(?:công ty|bên a|người sử dụng lao động)\s+(?:trả|thanh toán|chịu)\s+(?:toàn bộ\s+)?(?:chi\s+)?phí)\b"),
    "DISCRIMINATION_PROTECTED_GROUPS": re.compile(r"\b(?:không (?:được )?phân biệt đối xử|bình đẳng giữa)\b"),
    "SOCIAL_INSURANCE": re.compile(r"\b(?:đóng đầy đủ bảo hiểm xã hội|tham gia đầy đủ bảo hiểm xã hội)\b"),
    "OSH_OBLIGATION": re.compile(r"\b(?:do người sử dụng lao động chi trả toàn bộ|công ty chi trả toàn bộ chi phí khám)\b"),
    "CONTRACT_FORM_RULES": re.compile(r"\b(?:mỗi bên giữ (?:0?1|một) bản|lập thành (?:0?2|hai) bản có giá trị như nhau)\b"),
}

_NON_OPERATIVE_RE = re.compile(
    r"(?:^|\s)(?:ví dụ\s*:|giả sử\b)|\b(?:đã bị hủy|đã được bãi bỏ|đã hủy|đã bỏ|trả ngay sau khi đối chiếu|hoàn trả ngay sau khi đối chiếu)\b"
)

# Strict specialized families already owned by _draft_strict in drafts.py (with dedicated numeric/polarity guards).
_SPECIALIZED_SKIP: set[tuple[str, str]] = {
    ("PROBATION", "BLLD2019:art25:cl2"),
    ("WAGE_AMOUNT_COMPONENTS", "BLLD2019:art98:cl1:pta"),
    ("BONUS_BENEFITS", "BLLD2019:art104:cl2"),
    ("WORKING_HOURS_OVERTIME", "BLLD2019:art105:cl2"),
    ("WORKING_HOURS_OVERTIME", "BLLD2019:art107:cl2:pta"),
    ("REST_AND_LEAVE", "BLLD2019:art113:cl4"),
    ("DEPOSIT_DOCUMENT_HELD", "BLLD2019:art17:cl1"),
}


def _numeric_compliant(label: str, ids: list[str], text: str, sources: dict) -> bool:
    """Block fallback when an explicit quantitative figure in the clause is compliant or owned by a strict handler."""
    if label == "PROBATION" and "BLLD2019:art26" in ids:
        # Strict handler owns every clause containing an explicit percentage.
        if re.search(r"\d+(?:[.,]\d+)?\s*%", text):
            return True
    if label == "BONUS_BENEFITS" and "BLLD2019:art104:cl1" in ids:
        # Block if clause defines an explicit measurable KPI target (e.g. "bán đủ 50 sản phẩm mỗi tháng").
        if re.search(r"\b\d+(?:[.,]\d+)?\s*(?:sản phẩm|đơn hàng|%|triệu|tỷ|nghìn|giờ|ngày|tháng|năm|điểm|kpi)\b", text):
            return True
    if label == "CONTRACT_TERM_TYPE" and "BLLD2019:art20:cl1:ptb" in ids:
        law_txt = _norm(sources.get("BLLD2019:art20:cl1:ptb", {}).get("content", ""))
        if "không quá 36 tháng" not in law_txt:
            return True
        months = [int(m) for m in re.findall(r"\b(\d{1,3})\s*tháng\b", text)]
        years = [int(m) for m in re.findall(r"\b(\d{1,2})\s*năm\b", text)]
        word_over = bool(
            re.search(
                r"\b(?:bốn|năm|sáu|bảy|tám|chín|mười)\s+năm\b"
                r"|\bba\s+năm\s+rưỡi\b"
                r"|\b(?:ba\s+mươi\s+(?:bảy|tám|chín)|(?:bốn|năm|sáu|bảy|tám|chín)\s+mươi(?:\s+\w+)?)\s+tháng\b",
                text,
            )
        )
        if not (any(m > 36 for m in months) or any(y > 3 for y in years) or word_over):
            return True
    if label == "PENALTY_DEDUCTION_DAMAGES" and "BLLD2019:art127:cl2" in ids:
        # Strict handler owns phạt tiền / bị phạt; fallback only covers cắt lương variants.
        if not re.search(r"\bcắt\b[^.;!?]{0,24}\blương\b", text):
            return True
    if label == "WORKING_HOURS_OVERTIME" and any(c.startswith("BLLD2019:art105") for c in ids):
        if re.search(r"\b(?:không quá|làm thêm|tăng ca)\b", text):
            return True
        weekly = [int(m) for m in re.findall(r"\b(\d{1,3})\s*(?:giờ|h)\s*(?:/|mỗi |một |trong (?:0?1 )?)?tuần\b", text)]
        daily = [int(m) for m in re.findall(r"\b(\d{1,2})\s*(?:giờ|h)\s*(?:/|mỗi |một |trong (?:0?1 )?)?ngày\b", text)]
        if (weekly or daily) and all(w <= 48 for w in weekly) and all(d <= 8 for d in daily):
            return True
    if label == "REST_AND_LEAVE" and any(c.startswith("BLLD2019:art113:cl1") for c in ids):
        law_txt = _norm(sources.get("BLLD2019:art113:cl1:pta", {}).get("content", ""))
        if "BLLD2019:art113:cl1:pta" in ids and "12 ngày" not in law_txt:
            return True
        # Prorated leave for tenure < 12 months is not a 12-day full-year violation.
        tenure_months = [int(m) for m in re.findall(r"(?:đủ|làm việc)\s+(\d{1,2})\s*tháng\b", text)]
        if tenure_months and all(m < 12 for m in tenure_months):
            return True
        days = [int(m) for m in re.findall(r"\b(\d{1,2})\s*ngày\b", text)]
        if days and all(d >= 12 for d in days):
            return True
    return False


def _norm(value: str) -> str:
    return " ".join(normalize("NFC", value).casefold().split())


def _verify_meta(key: str, law: dict, anchors: tuple[str, ...]) -> bool:
    if not law:
        return False
    m = _CID_RE.fullmatch(key)
    if not m:
        return False
    doc_code, art, cl = m.groups()
    valid_docs = _DOC_NAMES.get(doc_code)
    if not valid_docs or law.get("document_name") not in valid_docs:
        return False
    if str(law.get("article") or "") != art:
        return False
    if cl is not None and law.get("clause") is not None and str(law.get("clause")) != cl:
        return False
    content = _norm(law.get("content", ""))
    if len(content) < 12:
        return False
    return any(anchor in content for anchor in anchors)


# Format: (risk_label, citation_prefix) -> (law_anchors, employee_action, employer_action, suggested_text)
_CATALOG: list[tuple[str, str, tuple[str, ...], str, str, str]] = [
    # 1. CONTRACT_TERM_TYPE
    (
        "CONTRACT_TERM_TYPE",
        "BLLD2019:art20:cl1:ptb",
        ("36 tháng", "xác định thời hạn"),
        "Đề nghị điều chỉnh thời hạn hợp đồng không vượt quá 36 tháng.",
        "Điều chỉnh thời hạn hợp đồng xác định thời hạn về mức không quá 36 tháng.",
        "Hợp đồng lao động xác định thời hạn có thời hạn cụ thể không quá 36 tháng kể từ thời điểm hợp đồng có hiệu lực theo quy định của Bộ luật Lao động.",
    ),
    (
        "CONTRACT_TERM_TYPE",
        "BLLD2019:art20:cl2",
        ("hết hạn", "30 ngày", "không xác định thời hạn"),
        "Đề nghị ghi rõ cơ chế gia hạn hoặc chuyển sang hợp đồng không xác định thời hạn theo luật.",
        "Rà soát điều khoản gia hạn hợp đồng phù hợp với giới hạn số lần ký hợp đồng xác định thời hạn.",
        "Khi hợp đồng xác định thời hạn hết hạn mà hai bên tiếp tục giao kết thì thực hiện ký hợp đồng mới trong thời hạn 30 ngày và tuân thủ giới hạn số lần giao kết theo quy định pháp luật lao động.",
    ),
    # 2. PROBATION
    (
        "PROBATION",
        "BLLD2019:art25",
        ("thử việc", "không quá"),
        "Đề nghị điều chỉnh thời gian thử việc đúng giới hạn theo trình độ công việc.",
        "Điều chỉnh thời gian thử việc không vượt quá mức tối đa pháp luật quy định cho nhóm công việc.",
        "Hai bên chỉ thỏa thuận thử việc một lần đối với một công việc và thời gian thử việc không vượt quá giới hạn tối đa tương ứng với yêu cầu trình độ chuyên môn theo Bộ luật Lao động.",
    ),
    (
        "PROBATION",
        "BLLD2019:art26",
        ("85%", "thử việc"),
        "Đề nghị nâng mức lương thử việc lên tối thiểu 85% mức lương của công việc.",
        "Điều chỉnh mức lương thử việc bảo đảm ít nhất bằng 85% mức lương chính thức của công việc.",
        "Tiền lương trong thời gian thử việc do hai bên thỏa thuận nhưng ít nhất bằng 85% mức lương của công việc đó.",
    ),
    (
        "PROBATION",
        "BLLD2019:art27:cl2",
        ("hủy bỏ", "bồi thường", "báo trước"),
        "Đề nghị bỏ quy định phạt hoặc bồi thường khi chấm dứt trong thời gian thử việc.",
        "Loại bỏ điều kiện phạt hoặc bồi thường khi hủy bỏ thỏa thuận thử việc để tránh vô hiệu.",
        "Trong thời gian thử việc, mỗi bên có quyền hủy bỏ hợp đồng thử việc hoặc hợp đồng lao động đã giao kết mà không cần báo trước và không phải bồi thường.",
    ),
    # 3. WAGE_AMOUNT_COMPONENTS
    (
        "WAGE_AMOUNT_COMPONENTS",
        "ND145_2020:art55",
        ("làm thêm giờ", "150%", "200%", "300%", "tiền lương giờ thực trả"),
        "Đề nghị tính trả lương làm thêm giờ đúng hệ số tối thiểu theo pháp luật.",
        "Điều chỉnh cách tính lương làm thêm giờ bảo đảm tối thiểu 150% ngày thường, 200% ngày nghỉ hằng tuần và 300% ngày lễ, Tết.",
        "Tiền lương làm thêm giờ được tính theo tiền lương giờ thực trả của công việc đang làm, bảo đảm ít nhất bằng 150% vào ngày thường, 200% vào ngày nghỉ hằng tuần và 300% vào ngày nghỉ lễ, Tết, ngày nghỉ có hưởng lương.",
    ),
    (
        "WAGE_AMOUNT_COMPONENTS",
        "BLLD2019:art98",
        ("150%", "200%", "300%", "ban đêm", "làm thêm giờ"),
        "Đề nghị điều chỉnh đơn giá làm thêm giờ hoặc làm đêm tối thiểu đúng mức luật định.",
        "Rà soát đơn giá trả lương làm thêm giờ và làm việc vào ban đêm theo đúng mức tối thiểu của Bộ luật Lao động.",
        "Tiền lương làm thêm giờ và làm việc vào ban đêm được chi trả đầy đủ theo đơn giá tiền lương hoặc tiền lương thực trả, không thấp hơn các mức tối thiểu 150%, 200%, 300% và phụ cấp làm đêm theo Bộ luật Lao động.",
    ),
    (
        "WAGE_AMOUNT_COMPONENTS",
        "ND293_2025:art3",
        ("mức lương tối thiểu", "đồng/tháng", "đồng/giờ"),
        "Đề nghị điều chỉnh mức lương cơ bản không thấp hơn mức lương tối thiểu vùng.",
        "Điều chỉnh mức lương công việc bảo đảm không thấp hơn mức lương tối thiểu vùng áp dụng tại địa bàn làm việc.",
        "Mức lương theo công việc hoặc chức danh bảo đảm không thấp hơn mức lương tối thiểu tháng hoặc giờ áp dụng tại địa bàn làm việc theo quy định hiện hành của Chính phủ.",
    ),
    # 4. BONUS_BENEFITS
    (
        "BONUS_BENEFITS",
        "BLLD2019:art104:cl1",
        ("thưởng", "hoàn thành công việc"),
        "Đề nghị ghi rõ tiêu chí và cách tính thưởng theo kết quả công việc.",
        "Quy định cụ thể tiêu chí, kỳ đánh giá và cách xác định mức thưởng trong hợp đồng hoặc quy chế thưởng.",
        "Tiền thưởng được xét trên cơ sở kết quả sản xuất, kinh doanh và mức độ hoàn thành công việc của người lao động theo tiêu chí và kỳ đánh giá được quy định rõ trong quy chế thưởng.",
    ),
    (
        "BONUS_BENEFITS",
        "BLLD2019:art104:cl2",
        ("quy chế thưởng", "công bố"),
        "Đề nghị dẫn chiếu quy chế thưởng đã được công bố công khai tại nơi làm việc.",
        "Hoàn thiện và công bố công khai quy chế thưởng sau khi tham khảo ý kiến tổ chức đại diện người lao động (nếu có).",
        "Chế độ thưởng thực hiện theo quy chế thưởng do người sử dụng lao động ban hành và công bố công khai tại nơi làm việc theo quy định pháp luật.",
    ),
    # 5. PAYMENT_TIMING_METHOD
    (
        "PAYMENT_TIMING_METHOD",
        "BLLD2019:art96:cl2",
        ("mở tài khoản", "chuyển tiền lương"),
        "Đề nghị quy định doanh nghiệp chịu phí mở tài khoản và chuyển lương.",
        "Điều chỉnh trách nhiệm chi trả phí mở tài khoản và phí chuyển lương sang người sử dụng lao động.",
        "Trường hợp trả lương qua tài khoản cá nhân của người lao động mở tại ngân hàng, người sử dụng lao động chi trả các loại phí liên quan đến việc mở tài khoản và chuyển tiền lương.",
    ),
    (
        "PAYMENT_TIMING_METHOD",
        "BLLD2019:art94",
        ("trả lương trực tiếp", "đầy đủ", "đúng hạn", "chi tiêu lương"),
        "Đề nghị bảo đảm trả lương trực tiếp, đầy đủ, đúng hạn và không áp đặt điều kiện khấu trừ trái luật.",
        "Điều chỉnh điều khoản trả lương bảo đảm thanh toán trực tiếp, đầy đủ, đúng hạn theo quy định.",
        "Người sử dụng lao động trả lương trực tiếp, đầy đủ và đúng thời hạn cho người lao động; không can thiệp vào quyền tự quyết chi tiêu lương hoặc tự ý khấu trừ ngoài các trường hợp pháp luật cho phép.",
    ),
    (
        "PAYMENT_TIMING_METHOD",
        "BLLD2019:art97",
        ("kỳ hạn trả lương", "chậm trả", "tính chu kỳ", "một tháng"),
        "Đề nghị ghi rõ ngày trả lương cố định hằng tháng và cơ chế bù lãi nếu chậm trả quá hạn.",
        "Xác định rõ một kỳ hạn trả lương thống nhất và quy định xử lý khi bất khả kháng chậm trả lương theo luật.",
        "Người lao động hưởng lương tháng được trả một tháng một lần vào ngày cố định đã thỏa thuận; trường hợp bất khả kháng chậm trả từ 15 ngày trở lên thì người sử dụng lao động đền bù thêm khoản tiền tối thiểu theo quy định của Bộ luật Lao động.",
    ),
    # 6. WORKING_HOURS_OVERTIME
    (
        "WORKING_HOURS_OVERTIME",
        "BLLD2019:art105",
        ("thời giờ làm việc bình thường", "không quá"),
        "Đề nghị điều chỉnh giờ làm việc bình thường không vượt quá 8 giờ/ngày và 48 giờ/tuần.",
        "Điều chỉnh thời giờ làm việc bình thường về đúng giới hạn 8 giờ/ngày và 48 giờ/tuần (hoặc không quá 10 giờ/ngày khi làm theo tuần).",
        "Thời giờ làm việc bình thường không quá 08 giờ trong 01 ngày và không quá 48 giờ trong 01 tuần (trường hợp áp dụng theo tuần thì không quá 10 giờ trong 01 ngày và không quá 48 giờ trong 01 tuần).",
    ),
    (
        "WORKING_HOURS_OVERTIME",
        "BLLD2019:art107",
        ("làm thêm giờ", "sự đồng ý", "không quá"),
        "Đề nghị ghi rõ làm thêm giờ phải có sự đồng ý và nằm trong giới hạn tối đa theo luật.",
        "Bổ sung điều kiện có sự đồng ý của người lao động và giới hạn trần giờ làm thêm đúng quy định.",
        "Việc làm thêm giờ chỉ được tổ chức khi có sự đồng ý của người lao động (trừ trường hợp đặc biệt theo luật định) và bảo đảm không vượt quá giới hạn số giờ làm thêm theo ngày, tháng và năm.",
    ),
    (
        "WORKING_HOURS_OVERTIME",
        "ND145_2020:art55",
        ("làm thêm giờ", "150%", "200%", "300%", "tiền lương giờ thực trả"),
        "Đề nghị tính trả lương làm thêm giờ đúng hệ số tối thiểu theo pháp luật.",
        "Điều chỉnh cách tính lương làm thêm giờ bảo đảm tối thiểu 150% ngày thường, 200% ngày nghỉ hằng tuần và 300% ngày lễ, Tết.",
        "Tiền lương làm thêm giờ được tính theo tiền lương giờ thực trả của công việc đang làm, bảo đảm ít nhất bằng 150% vào ngày thường, 200% vào ngày nghỉ hằng tuần và 300% vào ngày nghỉ lễ, Tết, ngày nghỉ có hưởng lương.",
    ),
    # 7. REST_AND_LEAVE
    (
        "REST_AND_LEAVE",
        "BLLD2019:art113",
        ("nghỉ hằng năm", "12 ngày", "lịch nghỉ", "chưa nghỉ"),
        "Đề nghị bảo đảm tối thiểu 12 ngày phép năm hưởng nguyên lương và quy định rõ lịch nghỉ phép.",
        "Điều chỉnh chế độ nghỉ hằng năm bảo đảm đủ tối thiểu 12 ngày làm việc/năm và thanh toán phép chưa nghỉ khi thôi việc.",
        "Người lao động làm việc đủ 12 tháng trong điều kiện bình thường được nghỉ hằng năm ít nhất 12 ngày làm việc hưởng nguyên lương; lịch nghỉ được thông báo trước và ngày phép chưa nghỉ được thanh toán theo quy định khi thôi việc.",
    ),
    (
        "REST_AND_LEAVE",
        "BLLD2019:art111",
        ("nghỉ hằng tuần", "24 giờ"),
        "Đề nghị bảo đảm thời gian nghỉ hằng tuần tối thiểu 24 giờ liên tục.",
        "Điều chỉnh lịch nghỉ hằng tuần bảo đảm ít nhất 24 giờ liên tục mỗi tuần (hoặc bình quân ít nhất 04 ngày/tháng).",
        "Mỗi tuần người lao động được nghỉ ít nhất 24 giờ liên tục; trường hợp đặc biệt do chu kỳ lao động không thể nghỉ hằng tuần thì bảo đảm nghỉ bình quân ít nhất 04 ngày trong 01 tháng.",
    ),
    (
        "REST_AND_LEAVE",
        "BLLD2019:art109",
        ("nghỉ trong giờ làm việc", "30 phút", "45 phút"),
        "Đề nghị ghi rõ thời gian nghỉ giữa ca tối thiểu theo quy định pháp luật.",
        "Bổ sung thời gian nghỉ giữa ca đúng mức tối thiểu (30 phút ca ngày hoặc 45 phút ca đêm khi làm từ 06 giờ trở lên).",
        "Người lao động làm việc từ 06 giờ trở lên trong một ngày được nghỉ giữa giờ ít nhất 30 phút liên tục, hoặc ít nhất 45 phút liên tục nếu làm việc vào ban đêm.",
    ),
    # 8. SOCIAL_INSURANCE
    (
        "SOCIAL_INSURANCE",
        "BHXH2024:art",
        ("bảo hiểm xã hội", "người sử dụng lao động", "tiền lương"),
        "Đề nghị ghi rõ nghĩa vụ tham gia và đóng đầy đủ BHXH, BHYT, BHTN đúng mức lương quy định.",
        "Điều chỉnh điều khoản bảo hiểm xã hội để doanh nghiệp đăng ký và đóng đúng tỷ lệ, đúng mức lương căn cứ theo Luật BHXH.",
        "Hai bên tham gia và đóng đầy đủ bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp theo đúng đối tượng, mức tiền lương làm căn cứ đóng và tỷ lệ trách nhiệm của từng bên theo pháp luật về bảo hiểm xã hội.",
    ),
    # 9. OSH_OBLIGATION
    (
        "OSH_OBLIGATION",
        "ATVSLD2015:art21",
        ("khám sức khỏe", "bệnh nghề nghiệp", "chi phí"),
        "Đề nghị bỏ quy định thu phí và ghi rõ doanh nghiệp chi trả chi phí khám sức khỏe định kỳ.",
        "Điều chỉnh trách nhiệm chi trả chi phí khám sức khỏe định kỳ và khám bệnh nghề nghiệp sang người sử dụng lao động.",
        "Người sử dụng lao động tổ chức và chi trả toàn bộ chi phí khám sức khỏe định kỳ hằng năm và khám phát hiện bệnh nghề nghiệp cho người lao động theo quy định của Luật An toàn, vệ sinh lao động.",
    ),
    (
        "OSH_OBLIGATION",
        "ATVSLD2015:art23",
        ("phương tiện bảo vệ cá nhân", "bảo hộ"),
        "Đề nghị doanh nghiệp trang cấp đầy đủ phương tiện bảo vệ cá nhân và không thu phí hay phát tiền thay thế.",
        "Quy định doanh nghiệp trang cấp đầy đủ phương tiện bảo vệ cá nhân đạt chuẩn, không phát tiền thay thế.",
        "Người sử dụng lao động trang cấp đầy đủ phương tiện bảo vệ cá nhân đạt tiêu chuẩn cho người lao động làm công việc có yếu tố nguy hiểm, có hại và không phát tiền thay thế việc trang cấp.",
    ),
    (
        "OSH_OBLIGATION",
        "ATVSLD2015:art38",
        ("tai nạn lao động", "bệnh nghề nghiệp", "chi phí y tế", "trả đủ tiền lương"),
        "Đề nghị ghi rõ trách nhiệm chi trả chi phí y tế và tiền lương khi xảy ra tai nạn lao động theo luật.",
        "Điều chỉnh điều khoản trách nhiệm khi xảy ra tai nạn lao động, bệnh nghề nghiệp đúng quy định Luật ATVSLĐ.",
        "Khi người lao động bị tai nạn lao động hoặc bệnh nghề nghiệp, người sử dụng lao động thực hiện sơ cứu, thanh toán chi phí y tế và trả đủ tiền lương trong thời gian điều trị, phục hồi theo đúng Luật An toàn, vệ sinh lao động.",
    ),
    # 10. UNILATERAL_CHANGE
    (
        "UNILATERAL_CHANGE",
        "BLLD2019:art33:cl3",
        ("không thỏa thuận được", "sửa đổi, bổ sung"),
        "Đề nghị quy định mọi sửa đổi nội dung hợp đồng phải có sự thỏa thuận bằng văn bản của hai bên.",
        "Điều chỉnh điều khoản sửa đổi hợp đồng để bảo đảm có thỏa thuận song phương, tránh rủi ro điều khoản vô hiệu.",
        "Mọi sửa đổi, bổ sung nội dung hợp đồng lao động phải được báo trước ít nhất 03 ngày làm việc và có sự thỏa thuận bằng văn bản của cả hai bên; trường hợp không thỏa thuận được thì tiếp tục thực hiện hợp đồng đã giao kết.",
    ),
    (
        "UNILATERAL_CHANGE",
        "BLLD2019:art29",
        ("chuyển người lao động", "60 ngày", "khác so với hợp đồng"),
        "Đề nghị giới hạn việc điều chuyển công việc khác đúng trường hợp, thời hạn tối đa 60 ngày/năm và báo trước.",
        "Giới hạn quyền điều chuyển công việc khác đúng điều kiện, thời hạn và quy định tiền lương tại Điều 29 Bộ luật Lao động.",
        "Người sử dụng lao động chỉ được tạm thời chuyển người lao động làm công việc khác so với hợp đồng trong các trường hợp pháp luật cho phép, không quá 60 ngày làm việc cộng dồn trong 01 năm, báo trước ít nhất 03 ngày làm việc và bảo đảm tiền lương theo quy định.",
    ),
    (
        "UNILATERAL_CHANGE",
        "BLLD2019:art51",
        ("vô hiệu", "sửa đổi, bổ sung"),
        "Đề nghị bỏ quyền đơn phương thay đổi nội dung hợp đồng của doanh nghiệp.",
        "Loại bỏ quyền đơn phương thay đổi điều khoản cơ bản để tránh vô hiệu từng phần hợp đồng.",
        "Việc thay đổi công việc, địa điểm làm việc, tiền lương hoặc phụ cấp cố định chỉ có hiệu lực khi được hai bên thống nhất bằng phụ lục hợp đồng hoặc hợp đồng lao động mới.",
    ),
    # 11. PENALTY_DEDUCTION_DAMAGES
    (
        "PENALTY_DEDUCTION_DAMAGES",
        "BLLD2019:art127:cl2",
        ("phạt tiền", "cắt lương"),
        "Đề nghị bỏ quy định phạt tiền hoặc cắt lương thay cho xử lý kỷ luật.",
        "Bỏ quy định phạt tiền, cắt lương thay xử lý kỷ luật để tránh vi phạm điều cấm của Bộ luật Lao động.",
        "Việc xử lý vi phạm nội quy lao động thực hiện đúng hình thức và trình tự kỷ luật theo quy định pháp luật; không áp dụng phạt tiền hoặc cắt lương thay cho xử lý kỷ luật lao động.",
    ),
    (
        "PENALTY_DEDUCTION_DAMAGES",
        "BLLD2019:art102",
        ("khấu trừ tiền lương", "30%"),
        "Đề nghị chỉ cho phép khấu trừ lương để bồi thường thiệt hại thực tế theo giới hạn tối đa 30% lương tháng.",
        "Giới hạn căn cứ và mức khấu trừ lương không vượt quá 30% tiền lương thực trả hằng tháng sau khi trích đóng bảo hiểm.",
        "Người sử dụng lao động chỉ được khấu trừ tiền lương của người lao động để bồi thường thiệt hại do làm hư hỏng dụng cụ, thiết bị, tài sản theo đúng quy định và mức khấu trừ hằng tháng không quá 30% tiền lương thực trả sau khi trích đóng các khoản bảo hiểm bắt buộc và thuế thu nhập cá nhân.",
    ),
    (
        "PENALTY_DEDUCTION_DAMAGES",
        "BLLD2019:art129",
        ("bồi thường thiệt hại", "thiệt hại"),
        "Đề nghị giới hạn trách nhiệm bồi thường đúng mức thiệt hại thực tế và trần quy định pháp luật.",
        "Điều chỉnh điều khoản bồi thường thiệt hại phù hợp với mức lỗi và giới hạn bồi thường của Bộ luật Lao động.",
        "Trách nhiệm bồi thường thiệt hại của người lao động được xác định căn cứ vào lỗi, mức độ thiệt hại thực tế và không vượt quá giới hạn quy định tại Bộ luật Lao động.",
    ),
    # 12. DISCIPLINE_OBLIGATION
    (
        "DISCIPLINE_OBLIGATION",
        "BLLD2019:art122:cl2",
        ("nhiều hình thức xử lý kỷ luật", "một hành vi"),
        "Đề nghị bỏ quy định áp dụng đồng thời nhiều hình thức kỷ luật cho cùng một hành vi vi phạm.",
        "Điều chỉnh điều khoản kỷ luật bảo đảm chỉ áp dụng một hình thức kỷ luật cho một hành vi vi phạm.",
        "Mỗi hành vi vi phạm kỷ luật lao động chỉ bị áp dụng một hình thức xử lý kỷ luật tương ứng theo nội quy lao động đã đăng ký và trình tự pháp luật quy định.",
    ),
    (
        "DISCIPLINE_OBLIGATION",
        "BLLD2019:art124",
        ("khiển trách", "nâng lương", "cách chức", "sa thải", "hình thức xử lý kỷ luật"),
        "Đề nghị chỉ áp dụng đúng 04 hình thức kỷ luật hợp pháp theo Bộ luật Lao động.",
        "Rà soát các hình thức kỷ luật bảo đảm nằm trong danh mục luật định và tuân thủ trình tự xử lý kỷ luật.",
        "Hình thức xử lý kỷ luật lao động chỉ bao gồm khiển trách, kéo dài thời hạn nâng lương không quá 06 tháng, cách chức hoặc sa thải và được áp dụng đúng trình tự pháp luật quy định.",
    ),
    (
        "DISCIPLINE_OBLIGATION",
        "BLLD2019:art125",
        ("sa thải", "kỷ luật"),
        "Đề nghị chỉ áp dụng hình thức sa thải đúng các căn cứ luật định.",
        "Giới hạn các trường hợp áp dụng kỷ luật sa thải đúng danh mục căn cứ tại Điều 125 Bộ luật Lao động.",
        "Hình thức xử lý kỷ luật sa thải chỉ được áp dụng khi người lao động có hành vi thuộc đúng các trường hợp được quy định tại Bộ luật Lao động và nội quy lao động hợp pháp.",
    ),
    # 13. POST_EMPLOYMENT_RESTRICTION
    (
        "POST_EMPLOYMENT_RESTRICTION",
        "BLLD2019:art10:cl1",
        ("tự do lựa chọn việc làm",),
        "Đề nghị bỏ hoặc thu hẹp điều khoản cấm làm việc sau khi nghỉ việc để không xâm phạm quyền tự do việc làm.",
        "Loại bỏ điều khoản cấm cạnh tranh rộng dễ bị tuyên vô hiệu, thay bằng thỏa thuận bảo vệ bí mật kinh doanh riêng nếu cần.",
        "Sau khi chấm dứt hợp đồng lao động, người lao động được tự do lựa chọn việc làm theo quy định pháp luật; nghĩa vụ bảo mật thông tin (nếu có) chỉ giới hạn trong phạm vi bí mật kinh doanh, bí mật công nghệ được thỏa thuận riêng bằng văn bản.",
    ),
    (
        "POST_EMPLOYMENT_RESTRICTION",
        "BLLD2019:art5:cl1:pta",
        ("tự do lựa chọn việc làm",),
        "Đề nghị bỏ hạn chế rộng về quyền chọn việc làm sau khi nghỉ việc.",
        "Điều chỉnh điều khoản hạn chế sau nghỉ việc để tôn trọng quyền tự do lựa chọn việc làm và chỉ bảo vệ bí mật kinh doanh hợp pháp.",
        "Hợp đồng không hạn chế quyền tự do lựa chọn việc làm của người lao động sau khi chấm dứt hợp đồng; việc bảo vệ bí mật kinh doanh, bí mật công nghệ (nếu có) được lập thành thỏa thuận riêng với phạm vi và thời hạn hợp lý.",
    ),
    (
        "POST_EMPLOYMENT_RESTRICTION",
        "BLLD2019:art21:cl2",
        ("bí mật kinh doanh", "bí mật công nghệ"),
        "Đề nghị giới hạn phạm vi, thời hạn bảo mật bí mật kinh doanh rõ ràng bằng văn bản riêng.",
        "Quy định cụ thể danh mục bí mật kinh doanh, thời hạn bảo vệ và quyền lợi tương ứng trong thỏa thuận bảo mật riêng.",
        "Trường hợp công việc liên quan trực tiếp đến bí mật kinh doanh, bí mật công nghệ, hai bên thỏa thuận bằng văn bản riêng xác định rõ nội dung, thời hạn bảo vệ bí mật, quyền lợi và trách nhiệm bồi thường khi vi phạm.",
    ),
    # 14. DEPOSIT_DOCUMENT_HELD
    (
        "DEPOSIT_DOCUMENT_HELD",
        "BLLD2019:art17:cl1",
        ("giữ bản chính", "giấy tờ tùy thân", "văn bằng"),
        "Đề nghị bỏ yêu cầu giữ bản chính giấy tờ tùy thân, văn bằng hoặc chứng chỉ.",
        "Bỏ quy định giữ bản chính giấy tờ của người lao động để tránh vi phạm điều cấm của Bộ luật Lao động.",
        "Người lao động giữ bản chính giấy tờ tùy thân, văn bằng, chứng chỉ của mình; người sử dụng lao động chỉ được đối chiếu bản sao và hoàn trả bản chính ngay sau khi đối chiếu.",
    ),
    (
        "DEPOSIT_DOCUMENT_HELD",
        "BLLD2019:art17:cl2",
        ("bảo đảm bằng tiền", "tài sản"),
        "Đề nghị bỏ yêu cầu đặt cọc tiền hoặc giao tài sản bảo đảm thực hiện hợp đồng.",
        "Bỏ yêu cầu thu tiền cọc hoặc tài sản bảo đảm để tránh vi phạm điều cấm tại Điều 17 Bộ luật Lao động.",
        "Người sử dụng lao động không yêu cầu người lao động thực hiện biện pháp bảo đảm bằng tiền hoặc tài sản khác cho việc thực hiện hợp đồng lao động.",
    ),
    # 15. DISCRIMINATION_PROTECTED_GROUPS
    (
        "DISCRIMINATION_PROTECTED_GROUPS",
        "BLLD2019:art8:cl1",
        ("phân biệt đối xử",),
        "Đề nghị bỏ nội dung phân biệt đối xử dựa trên giới tính, tôn giáo, tình trạng hôn nhân hoặc đặc điểm cá nhân.",
        "Loại bỏ tiêu chí mang tính phân biệt đối xử để tránh vi phạm hành vi bị nghiêm cấm của Bộ luật Lao động.",
        "Mọi quyền lợi về tuyển dụng, đào tạo, thăng tiến và chế độ lao động được áp dụng bình đẳng theo năng lực và yêu cầu công việc, không phân biệt đối xử vì bất kỳ lý do nào bị pháp luật nghiêm cấm.",
    ),
    (
        "DISCRIMINATION_PROTECTED_GROUPS",
        "BLLD2019:art5:cl1:pta",
        ("phân biệt đối xử",),
        "Đề nghị bỏ hạn chế mang tính phân biệt đối xử trong cơ hội làm việc và đào tạo.",
        "Điều chỉnh điều khoản bảo đảm quyền bình đẳng và không phân biệt đối xử tại nơi làm việc.",
        "Người lao động được bảo đảm quyền bình đẳng trong làm việc, đào tạo và nâng cao trình độ nghề nghiệp, không bị phân biệt đối xử tại nơi làm việc.",
    ),
    (
        "DISCRIMINATION_PROTECTED_GROUPS",
        "ND145_2020:art78",
        ("lao động nữ", "bình đẳng giới"),
        "Đề nghị bỏ quy định hạn chế quyền lợi của lao động nữ trong đào tạo và thăng tiến.",
        "Điều chỉnh điều khoản bảo đảm bình đẳng giới đối với lao động nữ trong cơ hội đào tạo, thi tuyển và thăng tiến.",
        "Lao động nữ được bảo đảm quyền bình đẳng như lao động nam trong tiếp cận đào tạo, đánh giá năng lực và cơ hội thăng tiến nghề nghiệp.",
    ),
    # 16. TRAINING_COMMITMENT
    (
        "TRAINING_COMMITMENT",
        "BLLD2019:art62:cl2",
        ("đào tạo nghề", "thời hạn cam kết"),
        "Đề nghị lập hợp đồng đào tạo nghề riêng ghi rõ thời hạn cam kết, chi phí và trách nhiệm hoàn trả.",
        "Tách thỏa thuận đào tạo thành hợp đồng đào tạo nghề ghi rõ nghề đào tạo, thời hạn cam kết cụ thể và chi phí hợp lệ.",
        "Trường hợp đào tạo nâng cao trình độ bằng kinh phí của người sử dụng lao động, hai bên giao kết hợp đồng đào tạo nghề nêu rõ nội dung đào tạo, thời hạn cam kết làm việc cụ thể, chi phí đào tạo hợp lệ và trách nhiệm hoàn trả tương ứng.",
    ),
    (
        "TRAINING_COMMITMENT",
        "TT10_2020:art3:cl10",
        ("đào tạo", "nâng cao trình độ"),
        "Đề nghị ghi rõ điều kiện đào tạo và thời hạn cam kết cụ thể trong hợp đồng đào tạo nghề.",
        "Quy định cụ thể thời hạn cam kết làm việc sau đào tạo và cách tính chi phí hoàn trả hợp lệ.",
        "Chế độ đào tạo, bồi dưỡng nâng cao trình độ kỹ năng nghề và thời hạn cam kết làm việc sau đào tạo được quy định cụ thể, minh bạch theo thỏa thuận bằng văn bản của hai bên.",
    ),
    # 17. TERMINATION_GROUNDS_NOTICE
    (
        "TERMINATION_GROUNDS_NOTICE",
        "BLLD2019:art35:cl2",
        ("không cần báo trước", "không được trả đủ lương", "đơn phương chấm dứt"),
        "Đề nghị bảo lưu quyền đơn phương chấm dứt không cần báo trước khi bị trả thiếu hoặc chậm lương.",
        "Điều chỉnh điều khoản chấm dứt hợp đồng để không tước quyền nghỉ không cần báo trước của người lao động trong các trường hợp luật định.",
        "Người lao động có quyền đơn phương chấm dứt hợp đồng lao động không cần báo trước trong các trường hợp quy định tại khoản 2 Điều 35 Bộ luật Lao động, bao gồm trường hợp không được trả đủ lương hoặc trả lương không đúng thời hạn (trừ bất khả kháng theo luật).",
    ),
    (
        "TERMINATION_GROUNDS_NOTICE",
        "BLLD2019:art35:cl1",
        ("báo trước", "45 ngày", "30 ngày", "03 ngày"),
        "Đề nghị điều chỉnh thời hạn báo trước nghỉ việc đúng mức luật định theo loại hợp đồng.",
        "Điều chỉnh thời hạn báo trước khi người lao động đơn phương chấm dứt hợp đồng phù hợp với khoản 1 Điều 35 Bộ luật Lao động.",
        "Người lao động có quyền đơn phương chấm dứt hợp đồng lao động với thời hạn báo trước tối thiểu 45 ngày đối với hợp đồng không xác định thời hạn, 30 ngày đối với hợp đồng xác định thời hạn từ 12 đến 36 tháng, hoặc 03 ngày làm việc đối với hợp đồng dưới 12 tháng.",
    ),
    (
        "TERMINATION_GROUNDS_NOTICE",
        "BLLD2019:art36",
        ("người sử dụng lao động có quyền đơn phương", "báo trước"),
        "Đề nghị giới hạn căn cứ và thời hạn báo trước khi doanh nghiệp đơn phương chấm dứt đúng quy định pháp luật.",
        "Điều chỉnh căn cứ và thời hạn báo trước khi đơn phương chấm dứt hợp đồng đúng Điều 36 Bộ luật Lao động để tránh rủi ro chấm dứt trái luật.",
        "Người sử dụng lao động chỉ được đơn phương chấm dứt hợp đồng lao động trong các trường hợp pháp luật quy định và phải báo trước cho người lao động đúng thời hạn tối thiểu tương ứng với loại hợp đồng.",
    ),
    # 18. TERMINATION_SETTLEMENT
    (
        "TERMINATION_SETTLEMENT",
        "BLLD2019:art48:cl1",
        ("14 ngày làm việc", "30 ngày", "thanh toán đầy đủ"),
        "Đề nghị rút ngắn thời hạn thanh toán cuối cùng về tối đa 14 ngày làm việc (không quá 30 ngày trong trường hợp đặc biệt).",
        "Điều chỉnh thời hạn thanh toán quyền lợi khi chấm dứt hợp đồng về đúng giới hạn 14 ngày làm việc theo Điều 48 Bộ luật Lao động.",
        "Trong thời hạn 14 ngày làm việc kể từ ngày chấm dứt hợp đồng lao động, hai bên thanh toán đầy đủ các khoản liên quan đến quyền lợi của mỗi bên; trường hợp đặc biệt theo luật định có thể kéo dài nhưng không quá 30 ngày.",
    ),
    (
        "TERMINATION_SETTLEMENT",
        "BLLD2019:art48:cl3",
        ("xác nhận thời gian đóng bảo hiểm", "trả lại bản chính"),
        "Đề nghị ghi rõ trách nhiệm chốt sổ bảo hiểm và trả lại giấy tờ đúng hạn khi chấm dứt hợp đồng.",
        "Bổ sung nghĩa vụ xác nhận thời gian đóng BHXH và hoàn trả giấy tờ cho người lao động đúng thời hạn khi thôi việc.",
        "Khi chấm dứt hợp đồng lao động, người sử dụng lao động có trách nhiệm hoàn thành thủ tục xác nhận thời gian đóng bảo hiểm xã hội, bảo hiểm thất nghiệp và trả lại bản chính giấy tờ khác (nếu có giữ) cho người lao động.",
    ),
    (
        "TERMINATION_SETTLEMENT",
        "BLLD2019:art46",
        ("trợ cấp thôi việc",),
        "Đề nghị ghi rõ trách nhiệm chi trả trợ cấp thôi việc theo đúng quy định pháp luật.",
        "Bảo đảm điều khoản chi trả trợ cấp thôi việc phù hợp với Điều 46 Bộ luật Lao động.",
        "Khi hợp đồng lao động chấm dứt thuộc diện được hưởng trợ cấp thôi việc, người sử dụng lao động chi trả trợ cấp thôi việc đầy đủ theo đúng quy định của Bộ luật Lao động.",
    ),
    # 19. WAIVER_RIGHTS_DISPUTE
    (
        "WAIVER_RIGHTS_DISPUTE",
        "BLLD2019:art5:cl1:ptc",
        ("công đoàn", "tổ chức đại diện người lao động"),
        "Đề nghị bỏ điều khoản cấm hoặc hạn chế quyền gia nhập, hoạt động công đoàn.",
        "Loại bỏ quy định cấm tham gia công đoàn để tránh vi phạm nghiêm trọng quyền của người lao động.",
        "Người lao động có quyền thành lập, gia nhập và hoạt động trong tổ chức đại diện người lao động, tổ chức nghề nghiệp theo đúng quy định của pháp luật lao động.",
    ),
    (
        "WAIVER_RIGHTS_DISPUTE",
        "BLLD2019:art51",
        ("vô hiệu", "quyền lợi"),
        "Đề nghị bỏ quy định buộc từ bỏ quyền khiếu nại, khởi kiện hoặc giải quyết tranh chấp.",
        "Loại bỏ điều khoản hạn chế quyền khiếu nại, khởi kiện để tránh vô hiệu khi phát sinh tranh chấp.",
        "Khi phát sinh tranh chấp lao động, hai bên ưu tiên thương lượng, hòa giải và giữ nguyên quyền yêu cầu cơ quan, tổ chức có thẩm quyền giải quyết theo quy định của pháp luật.",
    ),
    # 20. PERSONAL_DATA_PRIVACY
    (
        "PERSONAL_DATA_PRIVACY",
        "BVDLCN2025:art",
        ("dữ liệu cá nhân", "mục đích", "đồng ý", "người lao động"),
        "Đề nghị ghi rõ mục đích, phạm vi, thời hạn lưu trữ và điều kiện đồng ý khi xử lý dữ liệu cá nhân.",
        "Quy định cụ thể mục đích, phạm vi và thời hạn xử lý dữ liệu cá nhân của người lao động theo Luật Bảo vệ dữ liệu cá nhân.",
        "Người sử dụng lao động chỉ thu thập, sử dụng và lưu trữ dữ liệu cá nhân của người lao động phục vụ mục đích quản lý nhân sự, thực hiện hợp đồng và nghĩa vụ pháp luật; mọi mục đích xử lý khác phải thông báo rõ ràng và được sự đồng ý của người lao động.",
    ),
    (
        "PERSONAL_DATA_PRIVACY",
        "BLDS2015:art38",
        ("đời sống riêng tư", "bí mật cá nhân", "đồng ý"),
        "Đề nghị giới hạn việc thu thập, chia sẻ thông tin cá nhân đúng mục đích công việc và có sự đồng ý.",
        "Bổ sung giới hạn phạm vi sử dụng thông tin cá nhân và yêu cầu sự đồng ý trước khi chia sẻ cho bên thứ ba.",
        "Việc thu thập, lưu giữ, sử dụng và chia sẻ thông tin thuộc đời sống riêng tư, bí mật cá nhân của người lao động phải đúng mục đích thực hiện hợp đồng và được người lao động đồng ý, trừ trường hợp pháp luật có quy định khác.",
    ),
    # 21. CONTRACT_FORM_RULES
    (
        "CONTRACT_FORM_RULES",
        "BLLD2019:art14:cl1",
        ("02 bản", "mỗi bên giữ 01 bản"),
        "Đề nghị lập hợp đồng thành 02 bản có giá trị pháp lý như nhau, mỗi bên giữ 01 bản.",
        "Điều chỉnh điều khoản phát hành hợp đồng bảo đảm lập thành 02 bản, giao cho người lao động giữ 01 bản.",
        "Hợp đồng lao động được lập thành 02 bản bằng văn bản có giá trị pháp lý như nhau, người lao động giữ 01 bản và người sử dụng lao động giữ 01 bản.",
    ),
    # Additional verified multi-source entries
    (
        "WORKING_HOURS_OVERTIME",
        "ND145_2020:art59:cl1",
        ("đồng ý", "làm thêm giờ"),
        "Đề nghị bổ sung điều kiện chỉ tổ chức làm thêm giờ khi có sự đồng ý của người lao động.",
        "Quy định rõ việc lấy ý kiến đồng ý của người lao động trước khi làm thêm giờ theo Nghị định 145/2020/NĐ-CP.",
        "Người sử dụng lao động chỉ tổ chức làm thêm giờ khi được sự đồng ý của người lao động về thời gian, địa điểm và công việc làm thêm, trừ trường hợp pháp luật có quy định khác.",
    ),
    (
        "POST_EMPLOYMENT_RESTRICTION",
        "TT10_2020:art4:cl2",
        ("bí mật kinh doanh", "bí mật công nghệ", "thời hạn"),
        "Đề nghị ghi rõ danh mục bí mật, thời hạn bảo vệ và mức bồi thường cụ thể theo Thông tư 10/2020/TT-BLĐTBXH.",
        "Xác định cụ thể danh mục thông tin bảo mật, thời hạn áp dụng và phạm vi bảo vệ để bảo đảm khả năng thi hành.",
        "Thỏa thuận bảo vệ bí mật kinh doanh, bí mật công nghệ phải quy định cụ thể danh mục tài liệu cần bảo mật, thời hạn bảo vệ, quyền và nghĩa vụ của mỗi bên và mức bồi thường khi vi phạm.",
    ),
    # Historical BLLD 2012 & 2018-2025 multi-era templates
    (
        "CONTRACT_TERM_TYPE",
        "BLLD2012:art22",
        ("thời hạn", "36 tháng", "không xác định thời hạn"),
        "Đề nghị điều chỉnh loại và thời hạn hợp đồng phù hợp quy định Bộ luật Lao động 2012 tại thời điểm giao kết.",
        "Rà soát loại hợp đồng và giới hạn số lần ký hợp đồng xác định thời hạn theo Bộ luật Lao động 2012.",
        "Hợp đồng lao động xác định thời hạn có thời hạn từ đủ 12 tháng đến 36 tháng; khi hết hạn mà tiếp tục làm việc thì thực hiện ký hợp đồng mới trong thời hạn 30 ngày theo quy định pháp luật lao động.",
    ),
    (
        "PROBATION",
        "BLLD2012:art27",
        ("thử việc", "không quá"),
        "Đề nghị điều chỉnh thời gian thử việc không vượt quá mức tối đa theo trình độ công việc.",
        "Điều chỉnh thời hạn thử việc bảo đảm đúng giới hạn tối đa theo Bộ luật Lao động 2012.",
        "Hai bên chỉ thỏa thuận thử việc một lần đối với một công việc và thời gian thử việc không vượt quá giới hạn tối đa tương ứng với yêu cầu trình độ chuyên môn theo quy định pháp luật.",
    ),
    (
        "PROBATION",
        "BLLD2012:art28",
        ("85%", "thử việc"),
        "Đề nghị nâng lương thử việc lên tối thiểu 85% mức lương của công việc đó.",
        "Điều chỉnh tiền lương trong thời gian thử việc ít nhất bằng 85% mức lương chính thức của công việc.",
        "Tiền lương của người lao động trong thời gian thử việc do hai bên thỏa thuận nhưng ít nhất phải bằng 85% mức lương của công việc đó.",
    ),
    (
        "PROBATION",
        "BLLD2012:art29:cl2",
        ("hủy bỏ", "bồi thường", "báo trước"),
        "Đề nghị bỏ điều khoản phạt hoặc yêu cầu báo trước khi hủy bỏ thỏa thuận thử việc.",
        "Loại bỏ điều kiện phạt hoặc bồi thường khi chấm dứt trong thời gian thử việc.",
        "Trong thời gian thử việc, mỗi bên có quyền hủy bỏ thỏa thuận thử việc mà không cần báo trước và không phải bồi thường nếu việc làm thử không đạt yêu cầu đã thỏa thuận.",
    ),
    (
        "DEPOSIT_DOCUMENT_HELD",
        "BLLD2012:art20:cl1",
        ("giữ bản chính", "giấy tờ tùy thân", "văn bằng"),
        "Đề nghị bỏ quy định giữ bản chính giấy tờ tùy thân, văn bằng, chứng chỉ của người lao động.",
        "Bỏ điều khoản giữ bản chính giấy tờ của người lao động và chỉ yêu cầu xuất trình bản sao để đối chiếu.",
        "Người lao động tự giữ bản chính giấy tờ tùy thân, văn bằng, chứng chỉ; người sử dụng lao động chỉ đối chiếu bản sao khi cần thiết.",
    ),
    (
        "DEPOSIT_DOCUMENT_HELD",
        "BLLD2012:art20:cl2",
        ("bảo đảm bằng tiền", "tài sản"),
        "Đề nghị bỏ yêu cầu đặt cọc hoặc nộp tiền bảo đảm thực hiện hợp đồng lao động.",
        "Loại bỏ yêu cầu người lao động nộp tiền hoặc tài sản bảo đảm thực hiện hợp đồng.",
        "Người lao động không phải thực hiện biện pháp bảo đảm bằng tiền hoặc tài sản khác cho việc thực hiện hợp đồng lao động.",
    ),
    (
        "PENALTY_DEDUCTION_DAMAGES",
        "BLLD2012:art128:cl2",
        ("phạt tiền", "cắt lương"),
        "Đề nghị bỏ quy định phạt tiền hoặc cắt lương thay cho việc xử lý kỷ luật lao động.",
        "Loại bỏ điều khoản phạt tiền, cắt lương thay cho xử lý kỷ luật để tránh trái quy định pháp luật.",
        "Việc xử lý kỷ luật lao động thực hiện theo đúng hình thức pháp luật quy định; không áp dụng phạt tiền hoặc cắt lương thay cho việc xử lý kỷ luật lao động.",
    ),
    (
        "WAGE_AMOUNT_COMPONENTS",
        "BLLD2012:art97",
        ("150%", "200%", "300%", "ban đêm", "làm thêm giờ"),
        "Đề nghị tính trả lương làm thêm giờ và làm việc vào ban đêm đúng mức tối thiểu theo luật.",
        "Điều chỉnh đơn giá làm thêm giờ và phụ cấp làm đêm bảo đảm không thấp hơn mức tối thiểu pháp luật quy định.",
        "Tiền lương làm thêm giờ được trả ít nhất bằng 150% ngày thường, 200% ngày nghỉ hằng tuần và 300% ngày lễ, Tết, ngày nghỉ có hưởng lương; làm việc ban đêm được trả thêm ít nhất 30%.",
    ),
    (
        "WAGE_AMOUNT_COMPONENTS",
        "ND74_2024:art3",
        ("mức lương tối thiểu", "đồng/tháng", "đồng/giờ"),
        "Đề nghị điều chỉnh mức lương cơ bản không thấp hơn mức lương tối thiểu vùng theo Nghị định 74/2024/NĐ-CP.",
        "Điều chỉnh mức lương công việc bảo đảm không thấp hơn mức lương tối thiểu vùng áp dụng tại địa bàn làm việc.",
        "Mức lương theo công việc hoặc chức danh bảo đảm không thấp hơn mức lương tối thiểu tháng hoặc giờ áp dụng tại địa bàn làm việc theo quy định của Chính phủ tại thời điểm thực hiện.",
    ),
    (
        "WAGE_AMOUNT_COMPONENTS",
        "ND38_2022:art3",
        ("mức lương tối thiểu", "đồng/tháng", "đồng/giờ"),
        "Đề nghị điều chỉnh mức lương cơ bản không thấp hơn mức lương tối thiểu vùng theo Nghị định 38/2022/NĐ-CP.",
        "Điều chỉnh mức lương công việc bảo đảm không thấp hơn mức lương tối thiểu vùng áp dụng tại thời điểm giao kết.",
        "Mức lương theo công việc hoặc chức danh bảo đảm không thấp hơn mức lương tối thiểu tháng hoặc giờ áp dụng tại địa bàn làm việc theo quy định của Chính phủ.",
    ),
    (
        "WAGE_AMOUNT_COMPONENTS",
        "ND90_2019:art3",
        ("mức lương tối thiểu", "đồng/tháng"),
        "Đề nghị điều chỉnh mức lương không thấp hơn mức lương tối thiểu vùng theo Nghị định 90/2019/NĐ-CP.",
        "Điều chỉnh mức lương công việc bảo đảm không thấp hơn mức lương tối thiểu vùng áp dụng năm 2020–2022.",
        "Mức lương theo công việc hoặc chức danh bảo đảm không thấp hơn mức lương tối thiểu vùng áp dụng tại địa bàn làm việc theo quy định của Chính phủ.",
    ),
    (
        "WAGE_AMOUNT_COMPONENTS",
        "ND157_2018:art3",
        ("mức lương tối thiểu", "đồng/tháng"),
        "Đề nghị điều chỉnh mức lương không thấp hơn mức lương tối thiểu vùng theo Nghị định 157/2018/NĐ-CP.",
        "Điều chỉnh mức lương công việc bảo đảm không thấp hơn mức lương tối thiểu vùng áp dụng năm 2019.",
        "Mức lương theo công việc hoặc chức danh bảo đảm không thấp hơn mức lương tối thiểu vùng áp dụng tại địa bàn làm việc theo quy định của Chính phủ.",
    ),
    (
        "WAGE_AMOUNT_COMPONENTS",
        "ND141_2017:art3",
        ("mức lương tối thiểu", "đồng/tháng"),
        "Đề nghị điều chỉnh mức lương không thấp hơn mức lương tối thiểu vùng theo Nghị định 141/2017/NĐ-CP.",
        "Điều chỉnh mức lương công việc bảo đảm không thấp hơn mức lương tối thiểu vùng áp dụng năm 2018.",
        "Mức lương theo công việc hoặc chức danh bảo đảm không thấp hơn mức lương tối thiểu vùng áp dụng tại địa bàn làm việc theo quy định của Chính phủ.",
    ),
    (
        "SOCIAL_INSURANCE",
        "BHXH2014:art2",
        ("bảo hiểm xã hội bắt buộc", "hợp đồng lao động"),
        "Đề nghị đóng bảo hiểm xã hội bắt buộc đầy đủ theo quy định Luật Bảo hiểm xã hội 2014.",
        "Thực hiện đóng bảo hiểm xã hội bắt buộc đầy đủ cho người lao động thuộc diện tham gia để tránh truy thu và xử phạt.",
        "Hai bên tham gia và đóng bảo hiểm xã hội bắt buộc đầy đủ theo đúng đối tượng, mức đóng và tỷ lệ đóng quy định tại Luật Bảo hiểm xã hội.",
    ),
    (
        "SOCIAL_INSURANCE",
        "BHXH2014:art85",
        ("mức đóng", "8%", "tiền lương tháng"),
        "Đề nghị áp dụng đúng tỷ lệ trích đóng BHXH của người lao động theo luật, không chuyển phần của doanh nghiệp sang người lao động.",
        "Điều chỉnh tỷ lệ trích đóng BHXH đúng phân bổ trách nhiệm giữa người sử dụng lao động và người lao động.",
        "Mức đóng bảo hiểm xã hội của người lao động và người sử dụng lao động được thực hiện đúng tỷ lệ và căn cứ tiền lương tháng đóng bảo hiểm xã hội theo quy định pháp luật.",
    ),
    (
        "SOCIAL_INSURANCE",
        "VL2025:art31",
        ("bảo hiểm thất nghiệp", "đối tượng"),
        "Đề nghị đóng đầy đủ bảo hiểm thất nghiệp theo Luật Việc làm 2025.",
        "Bảo đảm tham gia và đóng đầy đủ bảo hiểm thất nghiệp cho người lao động thuộc diện bắt buộc.",
        "Hai bên tham gia và đóng đầy đủ bảo hiểm thất nghiệp theo đúng đối tượng và mức đóng quy định của Luật Việc làm.",
    ),
    (
        "SOCIAL_INSURANCE",
        "BHYT2024:art1",
        ("bảo hiểm y tế", "đóng bảo hiểm y tế"),
        "Đề nghị thực hiện đóng đầy đủ bảo hiểm y tế đúng tỷ lệ luật định cho người lao động.",
        "Rà soát nghĩa vụ đóng bảo hiểm y tế bảo đảm đúng đối tượng và tỷ lệ theo Luật Bảo hiểm y tế.",
        "Hai bên tham gia và đóng bảo hiểm y tế bắt buộc theo đúng mức đóng và trách nhiệm quy định của Luật Bảo hiểm y tế.",
    ),
    (
        "PERSONAL_DATA_PRIVACY",
        "ND13_2023:art11",
        ("sự đồng ý", "dữ liệu cá nhân", "mục đích"),
        "Đề nghị ghi rõ mục đích xử lý dữ liệu cá nhân và cơ chế lấy sự đồng ý theo Nghị định 13/2023/NĐ-CP.",
        "Quy định cụ thể mục đích, phạm vi xử lý và bảo vệ dữ liệu cá nhân của người lao động đúng Nghị định 13/2023/NĐ-CP.",
        "Việc thu thập, lưu trữ và xử lý dữ liệu cá nhân của người lao động chỉ phục vụ mục đích thực hiện hợp đồng lao động, có sự đồng ý rõ ràng và bảo đảm quyền của chủ thể dữ liệu theo quy định pháp luật.",
    ),
    (
        "CONTRACT_FORM_RULES",
        "ND219_2025:art",
        ("giấy phép lao động", "người lao động nước ngoài"),
        "Đề nghị ghi rõ trách nhiệm thực hiện thủ tục giấy phép lao động và thời hạn hợp đồng phù hợp với giấy phép lao động.",
        "Điều chỉnh thời hạn hợp đồng và điều kiện làm việc của người lao động nước ngoài phù hợp thời hạn giấy phép lao động theo Nghị định 219/2025/NĐ-CP.",
        "Thời hạn hợp đồng lao động đối với người lao động nước ngoài không vượt quá thời hạn của giấy phép lao động được cấp; hai bên phối hợp hoàn tất thủ tục cấp phép hợp pháp trước khi làm việc.",
    ),
    (
        "CONTRACT_FORM_RULES",
        "ND152_2020:art",
        ("giấy phép lao động", "người lao động nước ngoài"),
        "Đề nghị ghi rõ trách nhiệm hoàn tất giấy phép lao động và sự phù hợp thời hạn hợp đồng theo Nghị định 152/2020/NĐ-CP.",
        "Điều chỉnh thời hạn hợp đồng lao động nước ngoài không vượt quá thời hạn giấy phép lao động theo Nghị định 152/2020/NĐ-CP.",
        "Thời hạn hợp đồng lao động đối với người lao động nước ngoài không vượt quá thời hạn giấy phép lao động hoặc xác nhận miễn giấy phép lao động theo quy định pháp luật.",
    ),
    (
        "WAGE_AMOUNT_COMPONENTS",
        "TTNCN2025:art",
        ("thuế thu nhập cá nhân", "thu nhập chịu thuế", "khấu trừ"),
        "Đề nghị ghi rõ lương là Gross hay Net và trách nhiệm khấu trừ, quyết toán thuế thu nhập cá nhân theo luật.",
        "Làm rõ cơ chế xác định lương trước hay sau thuế và trách nhiệm khấu trừ thuế TNCN đúng quy định.",
        "Mức lương thỏa thuận là lương trước thuế (Gross) hoặc sau thuế (Net) được ghi rõ trong hợp đồng; nghĩa vụ khấu trừ, kê khai và quyết toán thuế thu nhập cá nhân thực hiện theo quy định của Luật Thuế thu nhập cá nhân.",
    ),
    (
        "WAIVER_RIGHTS_DISPUTE",
        "CD2024:art",
        ("công đoàn", "gia nhập", "thành lập"),
        "Đề nghị bỏ mọi điều khoản hạn chế quyền thành lập, gia nhập hoặc hoạt động công đoàn của người lao động.",
        "Loại bỏ quy định cấm hoặc hạn chế quyền tham gia công đoàn để tránh vi phạm Luật Công đoàn 2024.",
        "Người lao động có quyền thành lập, gia nhập và hoạt động công đoàn hoặc tổ chức đại diện người lao động tại cơ sở theo quy định pháp luật.",
    ),
    # Special worker group templates (Maternity, Minor, Elderly, Disabled, Foreign BLLD2019)
    (
        "REST_AND_LEAVE",
        "BLLD2019:art139",
        ("thai sản", "06 tháng", "04 tháng"),
        "Đề nghị bảo đảm đủ thời gian nghỉ thai sản 06 tháng (thêm 01 tháng cho mỗi con từ con thứ hai) và chỉ đi làm sớm sau ít nhất 04 tháng khi người lao động tự nguyện.",
        "Điều chỉnh điều khoản nghỉ thai sản đúng thời hạn 06 tháng và điều kiện đi làm lại sớm theo Điều 139 Bộ luật Lao động 2019.",
        "Lao động nữ sinh con được nghỉ thai sản trước và sau khi sinh con là 06 tháng (trường hợp sinh đôi trở lên thì tính từ con thứ hai trở đi, cứ mỗi con người mẹ được nghỉ thêm 01 tháng); việc đi làm lại trước khi hết thời hạn nghỉ thai sản chỉ thực hiện sau khi đã nghỉ ít nhất 04 tháng, có báo trước, được hai bên đồng ý và có xác nhận đủ sức khỏe.",
    ),
    (
        "DISCRIMINATION_PROTECTED_GROUPS",
        "BLLD2019:art160",
        ("người khuyết tật", "làm thêm giờ", "ban đêm"),
        "Đề nghị bỏ quy định bắt buộc người lao động là người khuyết tật làm thêm giờ hoặc làm ban đêm khi không có sự đồng ý.",
        "Điều chỉnh quy định bố trí ca làm cho người khuyết tật bảo đảm không sử dụng làm thêm giờ, làm ban đêm nếu không được đồng ý theo Điều 160 Bộ luật Lao động 2019.",
        "Người sử dụng lao động chỉ bố trí người lao động là người khuyết tật nhẹ suy giảm khả năng lao động từ 51% trở lên, khuyết tật nặng hoặc đặc biệt nặng làm thêm giờ, làm việc vào ban đêm khi có sự đồng ý của người lao động.",
    ),
    (
        "WORKING_HOURS_OVERTIME",
        "BLLD2019:art146",
        ("chưa thành niên", "40 giờ", "20 giờ"),
        "Đề nghị điều chỉnh thời giờ làm việc của người lao động chưa thành niên đúng trần tối đa 08 giờ/ngày và 40 giờ/tuần.",
        "Điều chỉnh thời giờ làm việc và điều kiện làm thêm giờ của lao động chưa thành niên đúng Điều 146 Bộ luật Lao động 2019.",
        "Thời giờ làm việc của người lao động từ đủ 15 tuổi đến chưa đủ 18 tuổi không quá 08 giờ trong 01 ngày và 40 giờ trong 01 tuần; chỉ làm thêm giờ, làm việc vào ban đêm đối với một số nghề, công việc theo danh mục pháp luật cho phép.",
    ),
    (
        "CONTRACT_TERM_TYPE",
        "BLLD2019:art149",
        ("cao tuổi", "nhiều lần", "xác định thời hạn"),
        "Đề nghị ghi nhận quyền thỏa thuận giao kết nhiều lần hợp đồng lao động xác định thời hạn và hưởng đầy đủ quyền lợi theo Điều 149 Bộ luật Lao động 2019.",
        "Cập nhật điều khoản ký hợp đồng với người lao động cao tuổi theo đúng cơ chế cho phép ký nhiều lần hợp đồng xác định thời hạn.",
        "Khi sử dụng người lao động cao tuổi, hai bên có thể thỏa thuận giao kết nhiều lần hợp đồng lao động xác định thời hạn; người lao động cao tuổi đang hưởng lương hưu vẫn được hưởng đầy đủ tiền lương và quyền lợi theo hợp đồng lao động đã giao kết.",
    ),
    (
        "CONTRACT_FORM_RULES",
        "BLLD2019:art151",
        ("nước ngoài", "giấy phép lao động"),
        "Đề nghị điều chỉnh thời hạn hợp đồng lao động với người lao động nước ngoài không vượt quá thời hạn giấy phép lao động.",
        "Điều chỉnh thời hạn hợp đồng lao động của người lao động nước ngoài bảo đảm không vượt quá thời hạn giấy phép lao động theo Điều 151 Bộ luật Lao động 2019.",
        "Thời hạn của hợp đồng lao động đối với người lao động nước ngoài làm việc tại Việt Nam không được vượt quá thời hạn của Giấy phép lao động; hai bên có thể thỏa thuận giao kết nhiều lần hợp đồng lao động xác định thời hạn.",
    ),
    (
        "SOCIAL_INSURANCE",
        "BHXH2024:art42",
        ("ốm đau", "nghỉ việc"),
        "Đề nghị ghi nhận đầy đủ quyền hưởng chế độ ốm đau theo Luật Bảo hiểm xã hội 2024.",
        "Bổ sung cam kết phối hợp lập hồ sơ giải quyết chế độ ốm đau đúng thời hạn theo Luật Bảo hiểm xã hội 2024.",
        "Người lao động tham gia bảo hiểm xã hội bắt buộc được hưởng chế độ ốm đau khi nghỉ việc do ốm đau, tai nạn không phải tai nạn lao động hoặc chăm sóc con ốm đau theo quy định của Luật Bảo hiểm xã hội 2024.",
    ),
    (
        "SOCIAL_INSURANCE",
        "BHXH2024:art64",
        ("15 năm", "lương hưu"),
        "Đề nghị điều chỉnh quy định điều kiện hưởng lương hưu theo mức đóng tối thiểu 15 năm bảo hiểm xã hội của Luật Bảo hiểm xã hội 2024.",
        "Cập nhật nội dung chế độ hưu trí phù hợp điều kiện đóng đủ 15 năm bảo hiểm xã hội bắt buộc theo Luật Bảo hiểm xã hội 2024.",
        "Người lao động khi nghỉ việc có thời gian đóng bảo hiểm xã hội bắt buộc từ đủ 15 năm trở lên và đủ tuổi nghỉ hưu theo quy định thì được hưởng lương hưu theo Luật Bảo hiểm xã hội 2024.",
    ),
    (
        "CONTRACT_TERM_TYPE",
        "BLLD2019:art52",
        ("cho thuê lại lao động", "12 tháng"),
        "Đề nghị rà soát thời hạn và điều kiện cho thuê lại lao động không vượt quá 12 tháng và đúng danh mục công việc được phép.",
        "Điều chỉnh hợp đồng cho thuê lại lao động bảo đảm doanh nghiệp có giấy phép, đúng danh mục công việc và thời hạn tối đa 12 tháng.",
        "Hoạt động cho thuê lại lao động chỉ được thực hiện bởi doanh nghiệp có Giấy phép hoạt động cho thuê lại lao động, đối với danh mục công việc được phép và với thời hạn tối đa là 12 tháng theo Bộ luật Lao động 2019.",
    ),
    (
        "WAIVER_RIGHTS_DISPUTE",
        "BLLD2019:art188",
        ("hòa giải", "tranh chấp lao động cá nhân", "tòa án"),
        "Đề nghị bỏ nội dung tước quyền khởi kiện ra Tòa án; ghi nhận đúng trình tự hòa giải và các trường hợp được khởi kiện thẳng.",
        "Điều chỉnh điều khoản giải quyết tranh chấp phù hợp Điều 188 và Điều 190 Bộ luật Lao động 2019 để tránh vô hiệu.",
        "Tranh chấp lao động cá nhân được giải quyết thông qua thương lượng, hòa giải viên lao động, Hội đồng trọng tài lao động hoặc Tòa án nhân dân theo trình tự, thủ tục và thời hiệu quy định tại Bộ luật Lao động 2019.",
    ),
    (
        "OSH_OBLIGATION",
        "ATVSLD2015:art14",
        ("huấn luyện", "an toàn, vệ sinh lao động"),
        "Đề nghị bổ sung trách nhiệm tổ chức huấn luyện an toàn, vệ sinh lao động do người sử dụng lao động chi trả.",
        "Bổ sung điều khoản tổ chức huấn luyện an toàn, vệ sinh lao động định kỳ theo Luật An toàn, vệ sinh lao động 2015.",
        "Người sử dụng lao động có trách nhiệm tổ chức huấn luyện an toàn, vệ sinh lao động cho người lao động phù hợp từng nhóm đối tượng và chịu toàn bộ chi phí huấn luyện theo quy định pháp luật.",
    ),
    (
        "PERSONAL_DATA_PRIVACY",
        "BVDLCN2025:art9",
        ("sự đồng ý", "dữ liệu cá nhân"),
        "Đề nghị bổ sung điều kiện phải có sự đồng ý rõ ràng của người lao động trước khi thu thập, chia sẻ dữ liệu cá nhân ngoài phạm vi luật định.",
        "Cập nhật điều khoản xử lý dữ liệu cá nhân bảo đảm nguyên tắc đồng ý minh bạch và bảo vệ dữ liệu theo Luật Bảo vệ dữ liệu cá nhân 2025.",
        "Việc thu thập, lưu trữ, sử dụng và chuyển giao dữ liệu cá nhân của người lao động chỉ được thực hiện đúng mục đích quản lý lao động, có sự đồng ý rõ ràng của chủ thể dữ liệu (trừ trường hợp pháp luật quy định khác) và tuân thủ Luật Bảo vệ dữ liệu cá nhân 2025.",
    ),
]


def fallback_template(role: str, risk: dict, clause: str, sources: dict) -> dict[str, str] | None:
    """Return a vetted closed template recommendation for a verified SUPPORTED finding."""
    if role not in {"EMPLOYEE", "EMPLOYER"}:
        return None
    if (
        risk.get("needs_review")
        or risk.get("severity") not in {"LOW", "MEDIUM", "HIGH"}
        or risk.get("evidence_status") != "SUPPORTED"
        or len(risk.get("risk_labels") or []) != 1
        or risk.get("related_clause_ids")
    ):
        return None
    label = risk["risk_labels"][0]
    basis_list = risk.get("risk_basis") or []
    if len(basis_list) != 1 or basis_list[0].get("label") != label:
        return None
    basis_type = basis_list[0].get("basis_type")
    if basis_type not in {"LEGAL_VIOLATION", "AMBIGUOUS", "UNFAVORABLE"}:
        return None
    if basis_type == "UNFAVORABLE" and label == "PROBATION":
        return None

    ids = risk.get("citation_ids") or []
    if not ids:
        return None
    if ("WORKING_HOURS_OVERTIME", "BLLD2019:art105:cl2") in {(label, cid) for cid in ids}:
        return None
    if len(ids) == 1 and (label, ids[0]) in _SPECIALIZED_SKIP:
        return None

    clause_norm = _norm(clause)
    if _NON_OPERATIVE_RE.search(clause_norm) or _numeric_compliant(label, ids, clause_norm, sources):
        return None
    guard = _COMPLIANT_GUARDS.get(label)
    if guard and guard.search(clause_norm):
        return None

    for cid in ids:
        if (label, cid) in _SPECIALIZED_SKIP:
            continue
        law = sources.get(cid)
        if not law:
            continue
        for cat_label, prefix, anchors, emp_action, er_action, suggested_text in _CATALOG:
            if cat_label != label:
                continue
            if cid == prefix or cid.startswith(prefix + ":") or (prefix.endswith(":art") and cid.startswith(prefix)):
                if _verify_meta(cid, law, anchors):
                    return {
                        "action": emp_action if role == "EMPLOYEE" else er_action,
                        "suggested_text": suggested_text,
                    }
    return None
