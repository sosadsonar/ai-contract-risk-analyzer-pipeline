"""Multi-dimensional Contract Context Router & Venn Scope Filter for ACRA.

Instead of duplicating statutory provisions into separate physical folders per year or worker type
(which causes combinatorial explosion and maintenance drift), ACRA keeps a Single Source of Truth
(`provisions.jsonl` + `legal.sqlite3`) and computes a virtual Venn slice at query time:

    Active_Laws(contract) =
        Time_Filter(effective_from <= analysis_date <= effective_to)
        ∩ (Common_Core_Laws ∪ Specialized_Laws_Matching(worker_flags, condition_flags, domain_flags))

This scales the physical corpus to thousands of provisions across 2018-2026 while keeping the
per-contract retrieval pool tight (~350-500 sharp provisions) to prevent retrieval noise.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from app.legal.corpus_loader import LegalCorpus, LegalProvision
from app.legal.temporal import ContractTemporalContext, MILESTONE_DETAILS, extract_contract_temporal_context

# Verified supersession chain (document_id -> current/next replacement document_id)
DOCUMENT_REPLACEMENT_CHAIN: dict[str, str] = {
    "BLLD2012": "BLLD2019",
    "ND05_2015": "ND145_2020",
    "ND148_2018": "ND145_2020",
    "ND141_2017": "ND157_2018",
    "ND157_2018": "ND90_2019",
    "ND90_2019": "ND38_2022",
    "ND38_2022": "ND74_2024",
    "ND74_2024": "ND293_2025",
    "ND293_2025": "ND399_2026",
    "BHXH2014": "BHXH2024",
    "ND115_2015": "ND158_2025",
    "VL2013": "VL2025",
    "ND28_2015": "ND374_2025",
    "ND61_2020": "ND374_2025",
    "CD2012": "CD2024",
    "ND13_2023": "BVDLCN2025",
    "ND152_2020": "ND219_2025",
    "ND70_2023": "ND219_2025",
    "TTNCN2007": "TTNCN2025",
    "ND95_2013": "ND28_2020",
    "ND88_2015": "ND28_2020",
    "ND28_2020": "ND12_2022",
    "ND12_2022": "ND2832026",
}

# Relevance rules for filtering milestones & newer-law notes to ONLY changes directly affecting the contract
_CONTRACT_TOPIC_SIGNALS: dict[str, re.Pattern[str]] = {
    "wage": re.compile(r"\b(?:tiền\s+lương|mức\s+lương|lương\s+cơ\s+bản|lương\s+theo|đồng/tháng|đồng/giờ|vùng\s+[iv]+)\b", re.IGNORECASE),
    "hourly_wage": re.compile(r"\b(?:theo\s+giờ|đồng/giờ|lương\s+giờ)\b", re.IGNORECASE),
    "bhxh": re.compile(r"\b(?:bảo\s+hiểm\s+xã\s+hội|bhxh|bảo\s+hiểm\s+y\s+tế|bhyt|công\s+đoàn)\b", re.IGNORECASE),
    "bhtn": re.compile(r"\b(?:bảo\s+hiểm\s+thất\s+nghiệp|bhtn|việc\s+làm)\b", re.IGNORECASE),
    "personal_data": re.compile(r"\b(?:dữ\s+liệu\s+cá\s+nhân|thông\s+tin\s+cá\s+nhân|vân\s+tay|sinh\s+trắc|camera|giám\s+sát|bảo\s+vệ\s+dữ\s+liệu|hồ\s+sơ\s+nhân\s+sự)\b", re.IGNORECASE),
    "osh": re.compile(r"\b(?:bảo\s+hộ\s+lao\s+động|phương\s+tiện\s+bảo\s+vệ|an\s+toàn\s+(?:vệ\s+sinh\s+)?lao\s+động|tai\s+nạn\s+lao\s+động|khám\s+sức\s+khỏe)\b", re.IGNORECASE),
}

# Which topic/scope makes a milestone directly relevant to the contract under review
_MILESTONE_REQUIRED_TOPICS: dict[str, tuple[str, ...]] = {
    "ND157_2018_MIN_WAGE": ("wage",),
    "ND90_2019_MIN_WAGE": ("wage",),
    "ND28_2020_SANCTIONS": ("sanctions_detail",),
    "BLLD2019_EFFECTIVE": ("core",),
    "ND12_2022_SANCTIONS": ("sanctions_detail",),
    "ND38_2022_MIN_WAGE": ("wage",),
    "ND13_2023_PERSONAL_DATA": ("personal_data", "pdp_detail"),
    "ND74_2024_MIN_WAGE": ("wage",),
    "BHXH2024_BHYT2024_CD2024": ("bhxh", "bhxh_detail", "health_insurance_detail", "trade_union"),
    "ND219_2025_FOREIGN_WORKERS": ("foreign_worker",),
    "ND293_2025_BVDLCN2025_VL2025": ("wage", "personal_data", "bhtn", "unemployment_insurance"),
    "TTNCN2025_EFFECTIVE": ("personal_income_tax",),
    "ND283_2026_SANCTIONS": ("sanctions_detail",),
}

# Key modern legal frameworks introduced after earlier eras: (eff_date, required_topics, title, summary)
NEWER_REGIME_NOTES: tuple[tuple[date, tuple[str, ...], str, str], ...] = (
    (
        date(2021, 1, 1),
        ("core",),
        "Bộ luật Lao động 2019 (45/2019/QH14)",
        "Bỏ hợp đồng mùa vụ dưới 12 tháng, cho phép thử việc tới 180 ngày với người quản lý doanh nghiệp và mở rộng quyền đơn phương chấm dứt của người lao động.",
    ),
    (
        date(2022, 7, 1),
        ("hourly_wage",),
        "Mức lương tối thiểu theo giờ (từ NĐ 38/2022 → NĐ 293/2025)",
        "Từ 01/07/2022 pháp luật bắt buộc áp dụng mức sàn lương tối thiểu theo giờ bên cạnh mức lương tháng.",
    ),
    (
        date(2023, 7, 1),
        ("personal_data", "pdp_detail"),
        "Luật Bảo vệ dữ liệu cá nhân 2025 (tiếp nối NĐ 13/2023/NĐ-CP)",
        "Siết chặt điều kiện xin đồng ý rõ ràng, giới hạn mục đích lưu trữ dữ liệu nhân sự/vân tay và nghĩa vụ xóa dữ liệu sau khi nghỉ việc.",
    ),
    (
        date(2025, 7, 1),
        ("bhxh", "bhxh_detail", "health_insurance_detail", "trade_union"),
        "Luật BHXH 2024, Luật BHYT sửa đổi 2024 & Luật Công đoàn 2024",
        "Mở rộng đối tượng đóng BHXH bắt buộc, thay mức lương cơ sở bằng mức tham chiếu và cập nhật chế độ BHYT, công đoàn.",
    ),
    (
        date(2026, 1, 1),
        ("wage",),
        "Mức lương tối thiểu vùng năm 2026 (Nghị định 293/2025/NĐ-CP)",
        "Mức sàn lương vùng đã tăng lên 5.310.000 đ/tháng (Vùng I). Mức lương từng hợp pháp giai đoạn 2018–2025 có thể thấp hơn sàn hiện hành.",
    ),
    (
        date(2025, 8, 7),
        ("foreign_worker",),
        "Nghị định 219/2025/NĐ-CP về lao động nước ngoài",
        "Thay thế NĐ 152/2020 & NĐ 70/2023 về thủ tục giấy phép lao động và thời hạn hợp đồng với người lao động nước ngoài.",
    ),
    (
        date(2026, 7, 1),
        ("personal_income_tax",),
        "Luật Thuế thu nhập cá nhân 2025 (109/2025/QH15)",
        "Thay thế Luật Thuế TNCN 2007, áp dụng biểu thuế và quy định khấu trừ thuế mới từ 01/07/2026.",
    ),
)

# Document families whose display should require either being cited OR matching a contract topic
_DOC_RELEVANCE_TOPICS: dict[str, tuple[str, ...]] = {
    "BLLD2012": ("core",),
    "BLLD2019": ("core",),
    "ND145_2020": ("core",),
    "TT10_2020": ("core",),
    "ND141_2017": ("wage",),
    "ND157_2018": ("wage",),
    "ND90_2019": ("wage",),
    "ND38_2022": ("wage",),
    "ND74_2024": ("wage",),
    "ND293_2025": ("wage",),
    "ND399_2026": ("wage",),
    "BHXH2014": ("bhxh", "bhxh_detail"),
    "BHXH2024": ("bhxh", "bhxh_detail"),
    "ND13_2023": ("personal_data", "pdp_detail"),
    "BVDLCN2025": ("personal_data", "pdp_detail"),
    "ND356_2025": ("pdp_detail",),
    "ATVSLD2015": ("osh", "osh_detail"),
    "ND39_2016": ("osh_detail",),
    "ND219_2025": ("foreign_worker",),
    "ND152_2020": ("foreign_worker",),
    "ND70_2023": ("foreign_worker",),
    "TTNCN2007": ("personal_income_tax",),
    "TTNCN2025": ("personal_income_tax",),
    "ND253_2026": ("personal_income_tax",),
    "BHYT2008": ("health_insurance_detail",),
    "BHYT2024": ("health_insurance_detail",),
    "ND188_2025": ("health_insurance_detail",),
    "CD2012": ("trade_union",),
    "CD2024": ("trade_union",),
    "VL2013": ("unemployment_insurance",),
    "VL2025": ("unemployment_insurance",),
    "ND374_2025": ("unemployment_insurance",),
}


def _resolve_current_replacement(
    doc_id: str,
    doc_meta: dict[str, tuple[str, date, date | None]],
    reference_date: date,
) -> dict[str, str] | None:
    """Follow DOCUMENT_REPLACEMENT_CHAIN to find the replacement active at `reference_date`."""
    cur = doc_id
    visited: set[str] = {cur}
    latest_found: str | None = None
    while cur in DOCUMENT_REPLACEMENT_CHAIN:
        nxt = DOCUMENT_REPLACEMENT_CHAIN[cur]
        if nxt in visited:
            break
        visited.add(nxt)
        if nxt in doc_meta:
            latest_found = nxt
            _, ef, et = doc_meta[nxt]
            if ef <= reference_date and (et is None or reference_date <= et):
                return {
                    "document_id": nxt,
                    "document_name": doc_meta[nxt][0],
                    "effective_from": ef.isoformat(),
                }
        cur = nxt
    if latest_found and latest_found in doc_meta:
        name, ef, _ = doc_meta[latest_found]
        return {"document_id": latest_found, "document_name": name, "effective_from": ef.isoformat()}
    return None

# Document-level default scope tags (Single Source of Truth mapping)
# Common core stays tight (~480-550 provisions in 2026) so Hybrid Retrieval maintains high precision;
# heavy implementing decrees and specialized statutes activate cleanly via Venn domain signals.
DOCUMENT_SCOPE_TAGS: dict[str, tuple[str, ...]] = {
    # Always included for every Vietnamese labor contract (common core per era)
    "BLLD2012": ("common", "core_labor"),
    "BLLD2019": ("common", "core_labor"),
    "ND05_2015": ("common", "core_labor"),
    "ND148_2018": ("common", "core_labor"),
    "ND145_2020": ("common", "core_labor"),
    "TT10_2020": ("common", "core_labor"),
    "ND141_2017": ("common", "minimum_wage"),
    "ND157_2018": ("common", "minimum_wage"),
    "ND90_2019": ("common", "minimum_wage"),
    "ND38_2022": ("common", "minimum_wage"),
    "ND74_2024": ("common", "minimum_wage"),
    "ND293_2025": ("common", "minimum_wage"),
    "ND399_2026": ("common", "minimum_wage"),
    "BHXH2014": ("common", "insurance"),
    "BHXH2024": ("common", "insurance"),
    "ATVSLD2015": ("common", "osh"),
    "ND13_2023": ("common", "personal_data"),
    "BVDLCN2025": ("common", "personal_data"),
    "BLDS2015": ("common", "civil"),
    "ND337_2025": ("common", "core_labor"),
    "NQ28_2026": ("common", "core_labor"),
    # Detailed implementing decrees (activated via Venn domain signals to prevent pool dilution)
    "ND115_2015": ("bhxh_detail", "insurance"),
    "ND158_2025": ("bhxh_detail", "insurance"),
    "ND159_2025": ("voluntary_bhxh", "insurance"),
    "VL2013": ("unemployment_insurance",),
    "ND28_2015": ("unemployment_insurance",),
    "ND61_2020": ("unemployment_insurance",),
    "VL2025": ("unemployment_insurance",),
    "ND374_2025": ("unemployment_insurance",),
    "ND95_2013": ("sanctions_detail",),
    "ND88_2015": ("sanctions_detail",),
    "ND28_2020": ("sanctions_detail",),
    "ND12_2022": ("sanctions_detail",),
    "ND2832026": ("sanctions_detail",),
    "ND39_2016": ("osh_detail",),
    "ND44_2016": ("hazardous",),
    "ND356_2025": ("pdp_detail",),
    # Specialized / opt-in scopes (only activated when contract exhibits matching signals)
    "ND152_2020": ("foreign_worker",),
    "ND70_2023": ("foreign_worker",),
    "ND219_2025": ("foreign_worker",),
    "TT09_2020": ("minor_worker",),
    "TT11_2020": ("hazardous",),
    "ND135_2020": ("retirement_elderly",),
    "BHYT2008": ("health_insurance_detail",),
    "BHYT2024": ("health_insurance_detail",),
    "ND188_2025": ("health_insurance_detail",),
    "CD2012": ("trade_union",),
    "CD2024": ("trade_union",),
    "TTNCN2007": ("personal_income_tax",),
    "TTNCN2025": ("personal_income_tax",),
    "ND253_2026": ("personal_income_tax",),
    "TT87_2026": ("personal_income_tax",),
    "BLTTDS2015": ("dispute_litigation",),
}

SCOPE_LABELS_VI: dict[str, str] = {
    "common": "Lao động phổ thông cốt lõi",
    "unemployment_insurance": "Bảo hiểm thất nghiệp & Việc làm",
    "bhxh_detail": "Chi tiết chế độ BHXH",
    "osh_detail": "Chi tiết An toàn – Vệ sinh lao động",
    "pdp_detail": "Chi tiết Bảo vệ dữ liệu cá nhân",
    "sanctions_detail": "Xử phạt vi phạm hành chính lao động",
    "foreign_worker": "Lao động nước ngoài tại Việt Nam",
    "minor_worker": "Lao động chưa thành niên (< 18 tuổi)",
    "hazardous": "Nghề nặng nhọc, độc hại, nguy hiểm",
    "retirement_elderly": "Tuổi nghỉ hưu & Lao động cao tuổi",
    "health_insurance_detail": "Bảo hiểm y tế (BHYT)",
    "trade_union": "Công đoàn & Đại diện người lao động",
    "personal_income_tax": "Thuế thu nhập cá nhân (TNCN)",
    "dispute_litigation": "Tranh chấp & Tố tụng lao động",
}

_SIGNAL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("unemployment_insurance", re.compile(r"\b(?:bảo\s+hiểm\s+thất\s+nghiệp|bhtn|trợ\s+cấp\s+thất\s+nghiệp)\b", re.IGNORECASE)),
    ("bhxh_detail", re.compile(r"\b(?:chế\s+độ\s+ốm\s+đau|thai\s+sản|tử\s+tuất|bảo\s+hiểm\s+xã\s+hội\s+một\s+lần|trợ\s+cấp\s+hưu\s+trí|nghị\s+định\s+(?:158|115))\b", re.IGNORECASE)),
    ("osh_detail", re.compile(r"\b(?:tai\s+nạn\s+lao\s+động|bệnh\s+nghề\s+nghiệp|huấn\s+luyện\s+an\s+toàn|kiểm\s+định\s+kỹ\s+thuật\s+an\s+toàn|khám\s+sức\s+khỏe\s+định\s+kỳ)\b", re.IGNORECASE)),
    ("pdp_detail", re.compile(r"\b(?:dữ\s+liệu\s+cá\s+nhân\s+nhạy\s+cảm|chuyển\s+dữ\s+liệu\s+ra\s+nước\s+ngoài|sinh\s+trắc\s+học|giám\s+sát\s+camera|đánh\s+giá\s+tác\s+động\s+xử\s+lý\s+dữ\s+liệu)\b", re.IGNORECASE)),
    ("sanctions_detail", re.compile(r"\b(?:xử\s+phạt\s+vi\s+phạm\s+hành\s+chính|mức\s+phạt\s+hành\s+chính|nghị\s+định\s+(?:283/2026|12/2022|28/2020|95/2013))\b", re.IGNORECASE)),
    ("foreign_worker", re.compile(r"\b(?:giấy\s+phép\s+lao\s+động|người\s+lao\s+động\s+nước\s+ngoài|work\s+permit|hộ\s+chiếu|passport|quốc\s+tịch\s+(?!việt\s+nam))\b", re.IGNORECASE)),
    ("minor_worker", re.compile(r"\b(?:chưa\s+thành\s+niên|dưới\s+18\s+tuổi|người\s+đại\s+diện\s+theo\s+pháp\s+luật\s+của\s+người\s+lao\s+động)\b", re.IGNORECASE)),
    ("hazardous", re.compile(r"\b(?:nặng\s+nhọc|độc\s+hại|nguy\s+hiểm|hóa\s+chất|hầm\s+mỏ|bức\s+xạ|bồi\s+dưỡng\s+bằng\s+hiện\s+vật)\b", re.IGNORECASE)),
    ("retirement_elderly", re.compile(r"\b(?:nghỉ\s+hưu|tuổi\s+nghỉ\s+hưu|người\s+lao\s+động\s+cao\s+tuổi|hưu\s+trí)\b", re.IGNORECASE)),
    ("health_insurance_detail", re.compile(r"\b(?:bảo\s+hiểm\s+y\s+tế|bhyt|khám\s+chữa\s+bệnh)\b", re.IGNORECASE)),
    ("trade_union", re.compile(r"\b(?:công\s+đoàn|kinh\s+phí\s+công\s+đoàn|đoàn\s+phí|tổ\s+chức\s+đại\s+diện\s+người\s+lao\s+động)\b", re.IGNORECASE)),
    ("personal_income_tax", re.compile(r"\b(?:thuế\s+thu\s+nhập\s+cá\s+nhân|thuế\s+tncn|giảm\s+trừ\s+gia\s+cảnh|quyết\s+toán\s+thuế|khấu\s+trừ\s+thuế)\b", re.IGNORECASE)),
    ("dispute_litigation", re.compile(r"\b(?:tòa\s+án\s+nhân\s+dân|hòa\s+giải\s+viên\s+lao\s+động|hội\s+đồng\s+trọng\s+tài\s+lao\s+động|khởi\s+kiện)\b", re.IGNORECASE)),
)


@dataclass(frozen=True)
class ContractContextProfile:
    temporal: ContractTemporalContext
    active_scopes: tuple[str, ...]  # Always includes "common" + matched specialized scopes
    detected_signals: tuple[str, ...]
    contract_topics: tuple[str, ...] = ("core",)

    @property
    def analysis_date(self) -> date:
        return self.temporal.resolved_analysis_date

    def to_public_dict(
        self,
        *,
        corpus: LegalCorpus | None = None,
        matched_provisions: tuple[LegalProvision, ...] | None = None,
        reference_date: date | None = None,
        cited_doc_ids: frozenset[str] | set[str] | None = None,
        active_provision_count: int | None = None,
        total_corpus_provisions: int | None = None,
        active_document_count: int | None = None,
    ) -> dict[str, object]:
        """Serialize non-PII temporal and contract-relevant legal-regime metadata."""
        t = self.temporal
        ref_day = reference_date or date.today()
        topic_set = set(self.contract_topics) | set(self.active_scopes) | set(self.detected_signals) | {"core"}
        cited_set = set(cited_doc_ids or ())
        source_map = {
            "CONTRACT_SIGNED": "contract_signed_date",
            "CONTRACT_EFFECTIVE": "contract_effective_from",
            "OVERRIDE": "manual_override",
            "FALLBACK_TODAY": "fallback_analysis_date",
        }
        milestones: list[dict[str, str]] = []
        for raw in t.crossed_milestones:
            code = raw.split(":", 1)[1] if ":" in raw else raw
            req_topics = _MILESTONE_REQUIRED_TOPICS.get(code, ("core",))
            if not any(rt in topic_set for rt in req_topics):
                continue
            detail = MILESTONE_DETAILS.get(code)
            if detail:
                m_date, m_title, m_summary = detail
                milestones.append({"date": m_date, "title": m_title, "summary": m_summary})
            else:
                milestones.append({"date": "", "title": code, "summary": code})

        # Build clear user-facing list of applied legal documents, keeping directly relevant docs front and center
        applied_documents: list[dict[str, object]] = []
        if corpus is not None:
            doc_meta: dict[str, tuple[str, date, date | None]] = {}
            for p in corpus.provisions:
                if p.document_id not in doc_meta:
                    doc_meta[p.document_id] = (p.document_name, p.effective_from, p.effective_to)
                else:
                    name, ef, et = doc_meta[p.document_id]
                    new_ef = min(ef, p.effective_from)
                    new_et = None if (et is None or p.effective_to is None) else max(et, p.effective_to)
                    doc_meta[p.document_id] = (name, new_ef, new_et)

            active_doc_ids = (
                sorted({p.document_id for p in matched_provisions})
                if matched_provisions is not None
                else sorted({
                    p.document_id for p in corpus.provisions
                    if p.effective_from <= t.resolved_analysis_date
                    and (p.effective_to is None or t.resolved_analysis_date <= p.effective_to)
                })
            )
            for did in active_doc_ids:
                name, ef, et = doc_meta[did]
                req_doc_topics = _DOC_RELEVANCE_TOPICS.get(did)
                is_direct = (did in cited_set) or (
                    req_doc_topics is not None and any(rt in topic_set for rt in req_doc_topics)
                )
                if not is_direct:
                    continue
                expired_now = et is not None and et < ref_day
                entry: dict[str, object] = {
                    "document_id": did,
                    "document_name": name,
                    "effective_from": ef.isoformat(),
                    "effective_to": et.isoformat() if et else None,
                    "status": "EXPIRED_SINCE" if expired_now else "STILL_EFFECTIVE",
                }
                if expired_now:
                    repl = _resolve_current_replacement(did, doc_meta, ref_day)
                    if repl:
                        entry["replaced_by"] = repl
                applied_documents.append(entry)
            applied_documents.sort(key=lambda d: (0 if d["status"] == "EXPIRED_SINCE" else 1, str(d["document_name"])))

        newer_laws_now: list[dict[str, str]] = []
        if t.resolved_analysis_date < ref_day:
            for eff_d, req_topics, title, summary in NEWER_REGIME_NOTES:
                if t.resolved_analysis_date < eff_d <= ref_day and any(rt in topic_set for rt in req_topics):
                    newer_laws_now.append({
                        "effective_from": eff_d.isoformat(),
                        "title": title,
                        "summary": summary,
                    })

        out: dict[str, object] = {
            "analysis_date": t.resolved_analysis_date.isoformat(),
            "reference_date": ref_day.isoformat(),
            "is_historical_regime": t.resolved_analysis_date < ref_day,
            "date_source": source_map.get(t.resolution_source, t.resolution_source),
            "signed_date": t.signed_date.isoformat() if t.signed_date else None,
            "effective_from": t.effective_from.isoformat() if t.effective_from else None,
            "effective_to": t.effective_to.isoformat() if t.effective_to else None,
            "active_scopes": list(self.active_scopes),
            "active_scope_labels": [SCOPE_LABELS_VI.get(s, s) for s in self.active_scopes],
            "detected_signals": list(self.detected_signals),
            "crossed_milestones": milestones,
            "applied_documents": applied_documents,
            "newer_laws_now": newer_laws_now,
        }
        if active_provision_count is not None:
            out["active_provision_count"] = active_provision_count
        if total_corpus_provisions is not None:
            out["total_corpus_provisions"] = total_corpus_provisions
        if active_document_count is not None:
            out["active_document_count"] = len(applied_documents) if applied_documents else active_document_count
        return out


def build_contract_context(
    canonical_text: str,
    *,
    fallback_date: date | None = None,
    override_date: date | None = None,
) -> ContractContextProfile:
    """Detect temporal era + worker/condition/domain signals from canonical contract text."""
    temporal = extract_contract_temporal_context(
        canonical_text, fallback_date=fallback_date, override_date=override_date
    )
    signals: list[str] = []
    for scope_name, pat in _SIGNAL_PATTERNS:
        if pat.search(canonical_text):
            signals.append(scope_name)
    topics: list[str] = ["core"]
    for topic_name, pat in _CONTRACT_TOPIC_SIGNALS.items():
        if pat.search(canonical_text):
            topics.append(topic_name)
    scopes = ("common", *signals)
    return ContractContextProfile(
        temporal=temporal,
        active_scopes=scopes,
        detected_signals=tuple(signals),
        contract_topics=tuple(topics),
    )


def provision_matches_venn(
    provision: LegalProvision,
    profile: ContractContextProfile,
    *,
    extra_scope_map: dict[str, tuple[str, ...]] | None = None,
) -> bool:
    """Return True iff provision lies in Time(as_of) ∩ (Common ∪ Matched_Specialized_Scopes)."""
    day = profile.analysis_date
    if provision.effective_from > day:
        return False
    if provision.effective_to is not None and day > provision.effective_to:
        return False

    scope_map = extra_scope_map or DOCUMENT_SCOPE_TAGS
    doc_tags = scope_map.get(provision.document_id, ("common",))
    active_set = set(profile.active_scopes)
    return any(tag in active_set for tag in doc_tags)


def filter_corpus_venn(
    corpus: LegalCorpus,
    profile: ContractContextProfile,
    *,
    extra_scope_map: dict[str, tuple[str, ...]] | None = None,
) -> tuple[LegalProvision, ...]:
    """Compute the exact Venn-filtered active provision subset for a contract."""
    return tuple(
        p for p in corpus.provisions
        if provision_matches_venn(p, profile, extra_scope_map=extra_scope_map)
    )
