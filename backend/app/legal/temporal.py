"""Temporal date extraction & multi-era resolution for Vietnamese labor contracts.

Extracts signing and effective dates deterministically from canonical contract text
so legal retrieval and DataGraph can apply the statutory regime in force at the
contract's signing/effective period (2018-present) rather than blindly applying
only today's laws.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

# Major statutory transition milestones in Vietnamese labor law (2018-2026)
LEGAL_ERA_MILESTONES: tuple[tuple[date, str], ...] = (
    (date(2019, 1, 1), "ND157_2018_MIN_WAGE"),
    (date(2020, 1, 1), "ND90_2019_MIN_WAGE"),
    (date(2020, 4, 15), "ND28_2020_SANCTIONS"),
    (date(2021, 1, 1), "BLLD2019_EFFECTIVE"),
    (date(2022, 1, 17), "ND12_2022_SANCTIONS"),
    (date(2022, 7, 1), "ND38_2022_MIN_WAGE"),
    (date(2023, 7, 1), "ND13_2023_PERSONAL_DATA"),
    (date(2024, 7, 1), "ND74_2024_MIN_WAGE"),
    (date(2025, 7, 1), "BHXH2024_BHYT2024_CD2024"),
    (date(2025, 8, 7), "ND219_2025_FOREIGN_WORKERS"),
    (date(2026, 1, 1), "ND293_2025_BVDLCN2025_VL2025"),
    (date(2026, 7, 1), "TTNCN2025_EFFECTIVE"),
    (date(2026, 9, 10), "ND283_2026_SANCTIONS"),
)

# Plain-Vietnamese transition metadata: code -> (effective_date_iso, title, plain_impact)
MILESTONE_DETAILS: dict[str, tuple[str, str, str]] = {
    "ND157_2018_MIN_WAGE": (
        "2019-01-01",
        "Nghị định 157/2018/NĐ-CP thay thế Nghị định 141/2017/NĐ-CP",
        "Điều chỉnh tăng mức lương tối thiểu vùng áp dụng trong năm 2019 (Vùng I: 4.180.000 đ/tháng).",
    ),
    "ND90_2019_MIN_WAGE": (
        "2020-01-01",
        "Nghị định 90/2019/NĐ-CP thay thế Nghị định 157/2018/NĐ-CP",
        "Điều chỉnh tăng mức lương tối thiểu vùng áp dụng từ 01/01/2020 đến 30/06/2022 (Vùng I: 4.420.000 đ/tháng).",
    ),
    "ND28_2020_SANCTIONS": (
        "2020-04-15",
        "Nghị định 28/2020/NĐ-CP thay thế Nghị định 95/2013/NĐ-CP & Nghị định 88/2015/NĐ-CP",
        "Thay đổi khung xử phạt vi phạm hành chính về hợp đồng lao động, tiền lương và bảo hiểm xã hội.",
    ),
    "BLLD2019_EFFECTIVE": (
        "2021-01-01",
        "Bộ luật Lao động 2019 (45/2019/QH14) thay thế Bộ luật Lao động 2012 (10/2012/QH13)",
        "Bãi bỏ loại hợp đồng mùa vụ dưới 12 tháng, bổ sung thử việc tối đa 180 ngày cho người quản lý doanh nghiệp và mở rộng quyền đơn phương chấm dứt hợp đồng của người lao động.",
    ),
    "ND12_2022_SANCTIONS": (
        "2022-01-17",
        "Nghị định 12/2022/NĐ-CP thay thế Nghị định 28/2020/NĐ-CP",
        "Tăng mức xử phạt vi phạm hành chính đối với hành vi giữ bản chính giấy tờ, đặt cọc trái luật, trả lương chậm hoặc vi phạm thời giờ làm việc.",
    ),
    "ND38_2022_MIN_WAGE": (
        "2022-07-01",
        "Nghị định 38/2022/NĐ-CP thay thế Nghị định 90/2019/NĐ-CP",
        "Tăng lương tối thiểu vùng theo tháng (Vùng I: 4.680.000 đ/tháng) và lần đầu quy định mức lương tối thiểu theo giờ.",
    ),
    "ND13_2023_PERSONAL_DATA": (
        "2023-07-01",
        "Nghị định 13/2023/NĐ-CP về Bảo vệ dữ liệu cá nhân có hiệu lực",
        "Lần đầu đặt chuẩn bắt buộc về sự đồng ý, mục đích xử lý và bảo vệ dữ liệu cá nhân của người lao động trong quan hệ lao động.",
    ),
    "ND74_2024_MIN_WAGE": (
        "2024-07-01",
        "Nghị định 74/2024/NĐ-CP thay thế Nghị định 38/2022/NĐ-CP",
        "Tăng lương tối thiểu vùng từ 01/07/2024 (Vùng I: 4.960.000 đ/tháng; 23.800 đ/giờ).",
    ),
    "BHXH2024_BHYT2024_CD2024": (
        "2025-07-01",
        "Luật BHXH 2024, Luật BHYT sửa đổi 2024 & Luật Công đoàn 2024 thay thế/sửa đổi các luật 2012–2014",
        "Mở rộng đối tượng tham gia BHXH bắt buộc, thay mức lương cơ sở bằng mức tham chiếu và cập nhật quy định về bảo hiểm y tế, công đoàn.",
    ),
    "ND219_2025_FOREIGN_WORKERS": (
        "2025-08-07",
        "Nghị định 219/2025/NĐ-CP thay thế Nghị định 152/2020/NĐ-CP & Nghị định 70/2023/NĐ-CP",
        "Đổi mới quy định về giấy phép lao động, miễn giấy phép và điều kiện tuyển dụng người lao động nước ngoài tại Việt Nam.",
    ),
    "ND293_2025_BVDLCN2025_VL2025": (
        "2026-01-01",
        "Nghị định 293/2025/NĐ-CP, Luật Bảo vệ dữ liệu cá nhân 2025 & Luật Việc làm 2025 có hiệu lực",
        "Áp dụng mức lương tối thiểu vùng mới năm 2026 (Vùng I: 5.310.000 đ/tháng), thay thế Nghị định 74/2024/NĐ-CP, Nghị định 13/2023/NĐ-CP và Luật Việc làm 2013.",
    ),
    "TTNCN2025_EFFECTIVE": (
        "2026-07-01",
        "Luật Thuế thu nhập cá nhân 2025 (109/2025/QH15) thay thế Luật Thuế TNCN 2007",
        "Áp dụng biểu thuế, mức giảm trừ và quy tắc khấu trừ thuế thu nhập cá nhân mới từ 01/07/2026.",
    ),
    "ND283_2026_SANCTIONS": (
        "2026-09-10",
        "Nghị định 283/2026/NĐ-CP thay thế Nghị định 12/2022/NĐ-CP",
        "Áp dụng khung xử phạt vi phạm hành chính mới nhất trong lĩnh vực lao động và bảo hiểm xã hội.",
    ),
}

_DMY_WORDS = re.compile(
    r"ngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(20\d{2}|19\d{2})",
    re.IGNORECASE,
)
_DMY_SLASH = re.compile(r"\b(\d{1,2})[./-](\d{1,2})[./-](20\d{2})\b")

_SIGNED_LINE_RE = re.compile(
    r"(?:hôm nay\s*,?\s*ngày|ký(?:\s+kết)?\s+(?:tại[^\n,]*,?\s*)?ngày|(?:hà nội|tp\.?\s*hcm|tphcm|đà nẵng|thành phố[^\n,]*)\s*,\s*ngày)\s*"
    r"(?:(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(20\d{2})|(\d{1,2})[./-](\d{1,2})[./-](20\d{2}))",
    re.IGNORECASE,
)

_TERM_RANGE_RE = re.compile(
    r"(?:kể\s+)?từ\s+ngày\s+(\d{1,2})[./-](\d{1,2})[./-](20\d{2})"
    r"\s+(?:đến(?:\s+hết)?\s+ngày|đến)\s+(\d{1,2})[./-](\d{1,2})[./-](20\d{2})",
    re.IGNORECASE,
)

_EFFECTIVE_START_RE = re.compile(
    r"(?:có\s+hiệu\s+lực(?:\s+thi\s+hành)?\s+(?:kể\s+)?từ\s+ngày|(?:kể\s+)?từ\s+ngày)\s+"
    r"(?:(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(20\d{2})|(\d{1,2})[./-](\d{1,2})[./-](20\d{2}))",
    re.IGNORECASE,
)


def _safe_date(day_s: str, month_s: str, year_s: str) -> date | None:
    try:
        d = date(int(year_s), int(month_s), int(day_s))
    except ValueError:
        return None
    if not (date(2000, 1, 1) <= d <= date(2035, 12, 31)):
        return None
    return d


@dataclass(frozen=True)
class ContractTemporalContext:
    signed_date: date | None
    effective_from: date | None
    effective_to: date | None
    resolved_analysis_date: date
    resolution_source: str  # "OVERRIDE" | "CONTRACT_EFFECTIVE" | "CONTRACT_SIGNED" | "FALLBACK_TODAY"
    crossed_milestones: tuple[str, ...]

    @property
    def spans_multiple_regimes(self) -> bool:
        return bool(self.crossed_milestones)


def extract_contract_temporal_context(
    canonical_text: str,
    *,
    fallback_date: date | None = None,
    override_date: date | None = None,
) -> ContractTemporalContext:
    """Extract signing/effective dates from contract text and resolve the legal analysis date."""
    header = canonical_text[:2500]
    signed: date | None = None
    m_signed = _SIGNED_LINE_RE.search(header)
    if m_signed:
        if m_signed.group(1):
            signed = _safe_date(m_signed.group(1), m_signed.group(2), m_signed.group(3))
        else:
            signed = _safe_date(m_signed.group(4), m_signed.group(5), m_signed.group(6))
    if signed is None:
        m_words = _DMY_WORDS.search(header[:900])
        if m_words:
            signed = _safe_date(m_words.group(1), m_words.group(2), m_words.group(3))

    eff_from: date | None = None
    eff_to: date | None = None
    m_range = _TERM_RANGE_RE.search(canonical_text)
    if m_range:
        d1 = _safe_date(m_range.group(1), m_range.group(2), m_range.group(3))
        d2 = _safe_date(m_range.group(4), m_range.group(5), m_range.group(6))
        if d1 and d2 and d2 >= d1:
            eff_from, eff_to = d1, d2

    if eff_from is None:
        m_eff = _EFFECTIVE_START_RE.search(canonical_text)
        if m_eff:
            if m_eff.group(1):
                eff_from = _safe_date(m_eff.group(1), m_eff.group(2), m_eff.group(3))
            else:
                eff_from = _safe_date(m_eff.group(4), m_eff.group(5), m_eff.group(6))

    today = fallback_date or date.today()
    if override_date is not None:
        resolved = override_date
        source = "OVERRIDE"
    elif eff_from is not None:
        resolved = eff_from
        source = "CONTRACT_EFFECTIVE"
    elif signed is not None:
        resolved = signed
        source = "CONTRACT_SIGNED"
    else:
        resolved = today
        source = "FALLBACK_TODAY"

    crossed: list[str] = []
    start_bound = eff_from or signed
    end_bound = eff_to or today
    if start_bound is not None and end_bound > start_bound:
        for milestone_date, milestone_id in LEGAL_ERA_MILESTONES:
            if start_bound < milestone_date <= end_bound:
                crossed.append(milestone_id)

    return ContractTemporalContext(
        signed_date=signed,
        effective_from=eff_from,
        effective_to=eff_to,
        resolved_analysis_date=resolved,
        resolution_source=source,
        crossed_milestones=tuple(crossed),
    )
