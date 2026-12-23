"""`analyze()` — chuỗi stage end-to-end dùng chung cho orchestrator (HTTP) và harness đánh giá (X-19).

Thứ tự (SRS 2.2 / TDD §7):
  VALIDATING : EXTRACTION → SCOPE_PRECHECK → PII_MASKING → SEGMENTATION → CLAUSE_GRAPH   (cục bộ)
  PROCESSING : CLAUSE_CLASSIFICATION (LLM #1) → LEGAL_RETRIEVAL → RISK_ANALYSIS (LLM #2)
               → CITATION_VALIDATION → ASSEMBLY  →  `final_result_v1`

Móc:
  * `on_stage(stage)` gọi TRƯỚC khi chạy mỗi stage (orchestrator dùng để đổi status/stage; harness đo thời gian).
  * `check_cancel()` trả True ⇒ `StageCancelled` giữa các stage và giữa các lô LLM (End/cleanup).
  * `stop_after=Stage.X` ⇒ dừng sau stage X, trả artifact tới đó (harness đo M1/M7 không cần LLM #2).
  * `resume=ResumeState` ⇒ chạy lại từ CLAUSE_CLASSIFICATION với artifact cục bộ đã có (retry giai đoạn AI,
    chỉ khi version pin trùng; khác ⇒ chạy lại từ đầu — xem `ResumeState.matches`).

Bất biến giữ ở đây: chỉ masked text ra provider (INV-04); offset/quote chỉ từ canonical clause (INV-02/03);
severity do bảng taxonomy (INV-06); artifact chỉ nằm trong RAM của lời gọi, không ghi đĩa, không log nội dung.
"""

from __future__ import annotations

import asyncio
import os
from collections import Counter
from dataclasses import dataclass, field, replace
from datetime import date
from hashlib import sha256
from typing import Any, Callable, Optional

from app.ai.clause_adapter import ClauseOutput, classify_clauses, masked_items_from_segmentation
from app.ai.provider import CallLedger, LLMProvider
from app.ai.risk_adapter import LegalCandidate, RelatedClause, RiskItemIn, RiskOutput, analyze_risks
from app.clause.context_resolver import build_masked_clause_map, resolve_risk_context
from app.clause.graph_builder import ClauseGraph, build_clause_graph
from app.clause.segmenter import (
    ARTICLE_FIELDS_VERSION,
    BLANK_PARAGRAPH_SEGMENTATION_VERSION,
    IRREGULAR_NUMBER_VERSION,
    SegmentationResult,
    segment,
)
from app.clause.taxonomy import DATA_TAXONOMY_VERSION
from app.core.enums import Role, Stage
from app.document.extractor import ExtractionResult, detect_kind_bytes, extract_bytes
from app.document.scope_precheck import precheck
from app.domain.errors import StageCancelled, ValidationReject
from app.integrations.risk_assembler import AssemblerContext, assemble_risk_output
from app.legal.baseline_retriever import BaselineRetriever
from app.legal.corpus_loader import LegalCorpus
from app.legal.data_graph import DataGraph, can_extend_query_labels, get_candidates
from app.legal.protected_retriever import ProtectedRetriever
from app.privacy.masker import mask
from app.privacy.pii_types import MaskResult
from app.result.notices import DATA_NOTICE, DISCLAIMER
from app.risk.citation_validator import CITATION_VALIDATOR_VERSION, CitationStats, effective_provisions, validate_citations
from app.risk.lint import lint_explanation, sanitize_explanation
from app.risk.taxonomy import RISK_TAXONOMY_VERSION, SEVERITY_RUBRIC_VERSION

PIPELINE_VERSION = "pipeline_v1"
INELIGIBLE_LABEL = "OTHER"
INSUFFICIENT_FALLBACK = "Chưa đủ căn cứ pháp lý trong kho luật đóng để kết luận chắc chắn về điều khoản này."
LOCAL_STAGES = (Stage.EXTRACTION, Stage.SCOPE_PRECHECK, Stage.PII_MASKING, Stage.SEGMENTATION, Stage.CLAUSE_GRAPH)
AI_STAGES = (Stage.CLAUSE_CLASSIFICATION, Stage.LEGAL_RETRIEVAL, Stage.RISK_ANALYSIS,
             Stage.CITATION_VALIDATION, Stage.ASSEMBLY)


@dataclass
class PipelineDeps:
    cfg: Any
    provider: LLMProvider
    ledger: CallLedger
    corpus: Optional[LegalCorpus] = None
    retriever: BaselineRetriever | ProtectedRetriever | None = None
    data_graph: Optional[DataGraph] = None
    app_commit: str = "unknown"
    synthetic_fixture_hashes: frozenset[str] | None = None
    wage_annex: dict | None = None


@dataclass
class PipelineArtifacts:
    """Artifact từng stage (RAM). `traces`/`diagnostics` chỉ dev/eval, không vào kết quả sản phẩm."""

    extraction: Optional[ExtractionResult] = None
    masking: Optional[MaskResult] = None
    segmentation: Optional[SegmentationResult] = None
    clause_graph: Optional[ClauseGraph] = None
    graph_diagnostics: list = field(default_factory=list)
    clause_output: Optional[ClauseOutput] = None
    candidates: dict[str, list[str]] = field(default_factory=dict)
    graph_fallbacks: int = 0
    risk_output: Optional[RiskOutput] = None
    citation_stats: Optional[CitationStats] = None
    traces: list[dict] = field(default_factory=list)
    diagnostics: dict = field(default_factory=dict)
    legal_context: Optional[dict] = None
    final_result: Optional[dict] = None
    completed: list[Stage] = field(default_factory=list)


@dataclass(frozen=True)
class ResumeState:
    """Artifact cục bộ giữ lại cho retry giai đoạn AI (TDD §5.5; cut item 2 nếu trễ)."""

    artifacts: PipelineArtifacts
    pins: tuple

    def matches(self, deps: PipelineDeps) -> bool:
        return self.pins == _resume_pins(deps)


def _local_numbering(cfg):
    return getattr(cfg, "APP_ENV", None) == "dev" and getattr(cfg, "DEV_LLM_PROVIDER", None) == "local"


def _numbering_version(cfg):
    if not _local_numbering(cfg):
        return BLANK_PARAGRAPH_SEGMENTATION_VERSION
    return ARTICLE_FIELDS_VERSION if getattr(cfg, "N2_FINAL_372", False) else IRREGULAR_NUMBER_VERSION


def _resume_pins(deps: PipelineDeps) -> tuple:
    cfg = deps.cfg
    return (getattr(cfg, "GEMINI_MODEL_ID", None), getattr(cfg, "CLAUSE_GRAPH_ENABLED", True),
            deps.corpus.corpus_version if deps.corpus else None, DATA_TAXONOMY_VERSION, RISK_TAXONOMY_VERSION,
            deps.synthetic_fixture_hashes is not None,
            _numbering_version(cfg),
            CITATION_VALIDATOR_VERSION)


def _cancel_point(check_cancel: Optional[Callable[[], bool]]) -> None:
    if check_cancel is not None and check_cancel():
        raise StageCancelled()


def _pay_point_text(candidate, effective, text):
    """Restore the active clause governing a point, without creating another citation."""
    from app.legal.data_graph import _dev_wage_exit_query

    key = candidate.citation_id
    if not key.startswith("BLLD2019:art35:cl2:pt") or _dev_wage_exit_query(text) == text:
        return candidate.content
    stem = effective.get(key.rsplit(":", 1)[0])
    if stem is None or stem.version != candidate.version or len(stem.content) > 300:
        return candidate.content
    return stem.content + "\n" + candidate.content


def _document_query_labels(text: str, labels: list[str]) -> list[str]:
    """Dev retrieval only. Keep original classification and use the corpus label map."""
    import re
    import unicodedata

    if not can_extend_query_labels(labels):
        return labels
    query = " ".join(unicodedata.normalize("NFC", text).casefold().split())
    if "WORKING_CONDITIONS" not in labels and re.search(
        r"\bgiữ (?:bản chính|bản gốc) (?:văn bằng|bằng tốt nghiệp|chứng chỉ|giấy tờ tùy thân)\b",
        query,
    ):
        return [*labels, "WORKING_CONDITIONS"]
    # An original can be handed to the employer for retention without "giữ bản chính".
    if ("WORKING_CONDITIONS" not in labels
            and not re.search(r"\b(?:không|chưa|cấm)(?: phải| cần| được| buộc)? giao bản\b", query)
            and re.search(
                r"\bgiao bản (?:chính|gốc) (?:văn bằng|bằng tốt nghiệp|chứng chỉ|giấy tờ tùy thân) "
                r"(?:cho|để) (?:công ty|doanh nghiệp|người sử dụng lao động|nsdlđ) (?:lưu |tạm )?giữ\b(?! bản sao)", query
            )):
        return [*labels, "WORKING_CONDITIONS"]
    return labels


_WEEKDAY_PAY_QUERY = "vào ngày thường ít nhất bằng"


def _weekday_pay_focus(text: str) -> bool:
    """Narrow focus to daytime on ordinary workdays, excluding mixed pay regimes."""
    return (("ngày thường" in text or "ngày làm việc bình thường" in text)
            and not any(t in text for t in ("đêm", "ngày nghỉ", "ngày lễ", "tết", "cuối tuần")))


def _daytime_only(text: str) -> bool:
    import re

    q = " ".join(text.casefold().split())
    # Clock times or a negated rate make the scope uncertain. Keep night candidates.
    if re.search(r"\b\d{1,2}\s*(?:giờ|h|:)|\b(?:không|chưa|trừ|ngoại trừ)\b[^.!?;]*ban ngày", q):
        return False
    return "ban ngày" in q and _weekday_pay_focus(q)


def _dev_retrieval_query(cfg, text: str, labels: list[str]) -> tuple[str, list[str], bool]:
    """Expand the masked search query only. Preserve classifier output and label budget."""
    import unicodedata

    if (getattr(cfg, "APP_ENV", None) != "dev"
            or getattr(cfg, "DEV_LLM_PROVIDER", None) not in ("local", "gemini")
            or not can_extend_query_labels(labels)):
        return text, labels, False
    if cfg.DEV_LLM_PROVIDER == "local":
        from app.risk.entry_terms import entry_deposit, entry_topics
        from app.risk.local_bounds import weekly_day_rate
        from app.risk.local_obligations import target_key
        from app.risk.regional import hourly_target

        if target_key(text) == "BLLD2019:art17:cl2" and not entry_deposit(text):
            return (
                "Yêu cầu người lao động phải thực hiện biện pháp bảo đảm bằng tiền hoặc tài sản khác "
                "cho việc thực hiện hợp đồng lao động.",
                labels, False,
            )
        if hourly_target(text):
            # The offered amount is evidence for comparison, not a search term for the statutory table.
            return (
                "Mức lương tối thiểu tháng và mức lương tối thiểu giờ theo vùng. "
                "Áp dụng mức lương tối thiểu giờ đối với người lao động hưởng lương theo giờ.",
                labels, False,
            )

        if "ngày nghỉ hàng tuần" in text.casefold() and weekly_day_rate(text):
            # Match the consolidated text's spelling and search for the day-specific pay point.
            return "vào ngày nghỉ hằng tuần ít nhất bằng", labels, False
    focus_weekday_pay = False
    if cfg.DEV_LLM_PROVIDER == "local":
        text, labels = entry_topics(text, labels)
    expanded = _document_query_labels(text, labels)
    q = " ".join(unicodedata.normalize("NFC", text).casefold().split())
    hints = []
    if "thử việc" in q:
        hints.append("CONTRACT_TERM")
        if "đại học" in q or "cao đẳng" in q:
            text += " chức danh nghề nghiệp cần trình độ chuyên môn kỹ thuật từ cao đẳng trở lên"
    if "làm thêm giờ" in q or "tăng ca" in q or "giờ làm thêm" in q:
        if any(term in q for term in ("lương", "đơn giá", "trả công")):
            hints.append("COMPENSATION_BENEFITS")
            if _weekday_pay_focus(q):
                focus_weekday_pay = True
                text += " " + _WEEKDAY_PAY_QUERY
        if any(term in q for term in ("đồng ý", "bắt buộc", "ép buộc", "cưỡng ép")):
            hints.append("WORKING_TIME")
            text += " làm thêm giờ phải được sự đồng ý của người lao động"
    for label in hints:
        if label not in expanded and can_extend_query_labels(expanded):
            expanded = [*expanded, label]
    return text, expanded, focus_weekday_pay


async def _prepare_retrieval(retriever, texts, day, check_cancel, allowed_doc_ids=None):
    """Keep per-clause rankers in this analysis only, with cancellation between batches."""
    try:
        return await _prepare_batches(retriever, texts, day, check_cancel, allowed_doc_ids=allowed_doc_ids)
    finally:
        if getattr(retriever, "release_between_stages", False):
            await asyncio.to_thread(retriever.release_cpu_encoder)


async def _prepare_batches(retriever, texts, day, check_cancel, allowed_doc_ids=None):
    prepared = []
    counts = Counter()
    for start in range(0, len(texts), retriever.batch_size):
        _cancel_point(check_cancel)
        batch = texts[start:start + retriever.batch_size]
        if allowed_doc_ids is not None:
            rankers, errors = await asyncio.to_thread(retriever.prepare, batch, day, allowed_doc_ids)
        else:
            rankers, errors = await asyncio.to_thread(retriever.prepare, batch, day)
        prepared.extend(rankers)
        counts.update(errors)
    _cancel_point(check_cancel)
    return prepared, dict(counts)


def _retrieve_clause(retriever, graph, text, query, analysis_date, cfg, focus=None, *, allowed_doc_ids=None):
    if focus is None:
        focus = retriever
        query = _dev_retrieval_query(cfg, text, query)
    query_text, query_labels, focus_weekday_pay = query
    pool, fallback = get_candidates(
        retriever, graph, query_text, query_labels, analysis_date, cfg,
        allowed_doc_ids=allowed_doc_ids,
    )
    if pool and focus_weekday_pay:
        # Short point text is crowded out by longer night-pay provisions.
        focused = focus.retrieve(_WEEKDAY_PAY_QUERY, query_labels, as_of=analysis_date)
        first = next((p for p in focused.baseline_pool if p.citation_id == "BLLD2019:art98:cl1:pta"), None)
        if first is not None and (allowed_doc_ids is None or "BLLD2019" in allowed_doc_ids):
            pool = (first, *(p for p in pool if p.citation_id != first.citation_id))[:len(pool)]
            if _daytime_only(text):
                night = ("BLLD2019:art98:cl2", "BLLD2019:art98:cl3", "ND145_2020:art56:", "ND145_2020:art57:")
                pool = tuple(p for p in pool if not p.citation_id.startswith(night))
    return pool, fallback


async def analyze(
    data: bytes,
    display_name: str,
    role: Role | str,
    *,
    session_id: str,
    analysis_date: date,
    deps: PipelineDeps,
    on_stage: Optional[Callable[[Stage], None]] = None,
    check_cancel: Optional[Callable[[], bool]] = None,
    stop_after: Optional[Stage] = None,
    resume: Optional[ResumeState] = None,
    into: Optional[PipelineArtifacts] = None,
    override_analysis_date: Optional[date] = None,
) -> PipelineArtifacts:
    """`into`: đối tượng artifact do caller giữ, để khi stage AI lỗi vẫn lấy được artifact cục bộ (resume)."""
    role = Role(role)
    cfg = deps.cfg
    if isinstance(deps.corpus, LegalCorpus):
        deps.corpus.require_runtime(analysis_date)
    fixture_hashes = deps.synthetic_fixture_hashes
    synthetic_demo = fixture_hashes is not None
    if synthetic_demo and (getattr(cfg, "APP_ENV", None) != "dev" or sha256(data).hexdigest() not in fixture_hashes):
        raise ValidationReject("N2_DEMO_FIXTURE_REQUIRED")

    def enter(stage: Stage) -> None:
        _cancel_point(check_cancel)
        if on_stage is not None:
            on_stage(stage)

    def done(stage: Stage, art: PipelineArtifacts) -> bool:
        art.completed.append(stage)
        return stop_after == stage

    if resume is not None and resume.matches(deps):
        art = resume.artifacts
        art.completed = [s for s in art.completed if s in LOCAL_STAGES]
    else:
        art = into if into is not None else PipelineArtifacts()
        # ---------------- VALIDATING (cục bộ, chạy trong worker thread để không chặn event loop)
        enter(Stage.EXTRACTION)
        kind = detect_kind_bytes(data, display_name)
        art.extraction = await asyncio.to_thread(
            extract_bytes, data, kind, max_pdf_pages=cfg.MAX_PDF_PAGES, max_docx_chars=cfg.MAX_DOCX_CHARS,
            max_upload_bytes=cfg.MAX_UPLOAD_MB * 1024 * 1024)
        if done(Stage.EXTRACTION, art):
            return art
        canonical = art.extraction.canonical_text

        enter(Stage.SCOPE_PRECHECK)
        if not precheck(canonical, cfg).accept:
            raise ValidationReject("NOT_LABOR_CONTRACT")
        if done(Stage.SCOPE_PRECHECK, art):
            return art

        enter(Stage.PII_MASKING)
        art.masking = await asyncio.to_thread(mask, canonical, preserve_notice_duration=synthetic_demo)
        if done(Stage.PII_MASKING, art):
            return art

        enter(Stage.SEGMENTATION)
        # rules_v1.3 (Data Lead, D1/D2 Dev): `+` là cấp con có cổng khối cha ≥ 160 ký tự + tách đoạn sau
        # dòng trống. Cấu hình này là cấu hình đã đo M1/M2 Dev (merge 14/11, sửa OI-11 §2).
        art.segmentation = await asyncio.to_thread(
            segment, canonical, art.masking.masked_text, art.masking.pii_spans, max_clauses=cfg.MAX_CLAUSES,
            enable_plus_lists=True, enable_blank_line_paragraphs=True, enable_irregular_numbers=_local_numbering(cfg),
            enable_letter_restarts=_numbering_version(cfg) == ARTICLE_FIELDS_VERSION,
            enable_article_body=_numbering_version(cfg) == ARTICLE_FIELDS_VERSION,
            enable_list_prose=_numbering_version(cfg) == ARTICLE_FIELDS_VERSION,
            enable_article_fields=_numbering_version(cfg) == ARTICLE_FIELDS_VERSION)
        if done(Stage.SEGMENTATION, art):
            return art

        enter(Stage.CLAUSE_GRAPH)
        if getattr(cfg, "CLAUSE_GRAPH_ENABLED", True):
            art.clause_graph, art.graph_diagnostics = build_clause_graph(
                art.segmentation.clauses, art.masking.masked_text)
        if done(Stage.CLAUSE_GRAPH, art):
            return art

    allowed_doc_ids = None
    legal_context: dict | None = None
    context_profile = None
    matched_provs = None
    active_prov_count = None
    total_prov_count = None
    active_doc_count = None
    runtime_today = analysis_date
    temporal_enabled = os.getenv("TEMPORAL_CONTRACT_DATE_ENABLED", "").strip().lower() in {"1", "true", "yes"}
    venn_enabled = os.getenv("VENN_SCOPE_FILTER_ENABLED", "").strip().lower() in {"1", "true", "yes"}
    if temporal_enabled or venn_enabled or override_analysis_date is not None:
        from app.legal.context_router import build_contract_context, filter_corpus_venn

        effective_override = override_analysis_date if override_analysis_date is not None else (
            None if temporal_enabled else analysis_date
        )
        context_profile = build_contract_context(
            art.extraction.canonical_text,
            fallback_date=analysis_date,
            override_date=effective_override,
        )
        if temporal_enabled or override_analysis_date is not None:
            analysis_date = context_profile.analysis_date
            if isinstance(deps.corpus, LegalCorpus):
                deps.corpus.require_runtime(analysis_date)
        if isinstance(deps.corpus, LegalCorpus):
            total_prov_count = len(deps.corpus.provisions)
            if venn_enabled:
                matched_provs = filter_corpus_venn(deps.corpus, context_profile)
                allowed_doc_ids = frozenset({p.document_id for p in matched_provs})
                active_prov_count = len(matched_provs)
                active_doc_count = len(allowed_doc_ids)
            else:
                eff_all = effective_provisions(deps.corpus, analysis_date)
                matched_provs = tuple(eff_all.values())
                active_prov_count = len(eff_all)
                active_doc_count = len({p.document_id for p in eff_all.values()})
        legal_context = context_profile.to_public_dict(
            corpus=deps.corpus if isinstance(deps.corpus, LegalCorpus) else None,
            matched_provisions=matched_provs,
            reference_date=runtime_today,
            active_provision_count=active_prov_count,
            total_corpus_provisions=total_prov_count,
            active_document_count=active_doc_count,
        )
        art.legal_context = legal_context

    masked_text = art.masking.masked_text
    clauses = art.segmentation.clauses
    masked_by_id = build_masked_clause_map(art.segmentation, masked_text)

    # ---------------- PROCESSING
    enter(Stage.CLAUSE_CLASSIFICATION)
    art.clause_output = await classify_clauses(
        masked_items_from_segmentation(art.segmentation, masked_text), deps.provider, deps.ledger, cfg,
        cancel=check_cancel)
    labels_by_id = {i.clause_id: list(i.clause_labels) for i in art.clause_output.items}
    # Clause không đủ điều kiện phân loại (phần mở đầu trước Điều 1, khối chữ ký, dòng chỉ có tiêu đề —
    # `app.clause.eligibility`) không gửi LLM #1/#2; trong kết quả mang nhãn OTHER (schema cần ≥ 1 nhãn).
    analyzed = [c for c in clauses if c.clause_id in labels_by_id]
    if done(Stage.CLAUSE_CLASSIFICATION, art):
        return art

    enter(Stage.LEGAL_RETRIEVAL)
    effective = effective_provisions(deps.corpus, analysis_date) if deps.corpus is not None else {}
    if allowed_doc_ids is not None:
        effective = {cid: p for cid, p in effective.items() if p.document_id in allowed_doc_ids}
    local_dev = _local_numbering(cfg)
    gemini_dev = getattr(cfg, "APP_ENV", None) == "dev" and getattr(cfg, "DEV_LLM_PROVIDER", None) == "gemini"
    area = None
    if local_dev and deps.wage_annex:
        from app.legal.workplace import locate
        from app.risk.regional import inferred_unit

        area = locate(deps.wage_annex, effective, analysis_date, art.extraction.canonical_text)
    catalog: dict[str, LegalCandidate] = {}
    provision_clause: dict[str, Optional[str]] = {}
    retrieval_cfg = cfg
    queries = [_dev_retrieval_query(cfg, masked_by_id[c.clause_id], labels_by_id[c.clause_id]) for c in analyzed]
    rankers = [deps.retriever] * len(analyzed)
    focus = deps.retriever
    embedding_fallbacks = {}
    if isinstance(deps.retriever, ProtectedRetriever):
        retrieval_cfg = cfg.model_copy(update={"GRAPH_MIN_BASELINE_BACKUPS": 2})
        texts = [query for query, _, _ in queries]
        needs_focus = any(flag for _, _, flag in queries)
        if needs_focus:
            texts.append(_WEEKDAY_PAY_QUERY)
        rankers, embedding_fallbacks = await _prepare_retrieval(
            deps.retriever, texts, analysis_date, check_cancel, allowed_doc_ids=allowed_doc_ids
        )
        if needs_focus:
            focus = rankers.pop()
    schedule_results = None
    for c, query, ranker in zip(analyzed, queries, rankers, strict=True):
        ids: list[str] = []
        if ranker is not None:
            pool, fallback = _retrieve_clause(
                ranker, deps.data_graph, masked_by_id[c.clause_id], query, analysis_date, retrieval_cfg, focus,
                allowed_doc_ids=allowed_doc_ids,
            )
            art.graph_fallbacks += int(fallback)
            if (gemini_dev
                    and getattr(deps.corpus, "corpus_version", None) in {
                        "n2_guidance_graph_20261219",
                        "acra_temporal_2018_2026_v2",
                    }):
                from app.legal.topic_candidates import focus_topics

                pool = focus_topics(pool, masked_by_id[c.clause_id], effective)
            if local_dev:
                from app.ai.schedule_query import SCHEDULE_QUERY, include_schedule, schedule_topic
                from app.risk.local_bounds import refine

                pool = refine(pool, masked_by_id[c.clause_id], effective)
                if (not fallback and not embedding_fallbacks and isinstance(deps.retriever, ProtectedRetriever)
                        and schedule_topic(masked_by_id[c.clause_id], labels_by_id[c.clause_id])):
                    if schedule_results is None:
                        schedule_results = deps.retriever.base.retrieve(
                            SCHEDULE_QUERY, ["WORKING_TIME"], as_of=analysis_date,
                        ).baseline_pool
                    if schedule_results:
                        pool = include_schedule(pool, schedule_results[0], effective)
            if area and area.get("region") and (unit := inferred_unit(masked_by_id[c.clause_id])):
                # Exact statutory joins for a resolved worksite. Keep semantic candidates in their relative order.
                key = area["ids"][0].split(":")[0] + (":art4:cl2" if unit == "giờ" else ":art4:cl1")
                keys = [*area["ids"], key]
                if len(pool) >= len(keys) and all(k in effective for k in keys):
                    pool = [effective[k] for k in keys] + [p for p in pool if p.citation_id not in keys][:len(pool)-len(keys)]
            for cand in pool:
                ids.append(cand.citation_id)
                expanded = _pay_point_text(cand, effective, masked_by_id[c.clause_id]) if local_dev else cand.content
                if cand.citation_id not in catalog or expanded != cand.content:
                    catalog[cand.citation_id] = LegalCandidate(
                        cand.citation_id, cand.content, cand.document_name, cand.article,
                        scoped_content=expanded if expanded != cand.content else "",
                    )
        art.candidates[c.clause_id] = ids
    if deps.corpus is not None:
        provision_clause = {p.citation_id: p.clause for p in deps.corpus.provisions}
    if done(Stage.LEGAL_RETRIEVAL, art):
        return art

    enter(Stage.RISK_ANALYSIS)
    items: list[RiskItemIn] = []
    qualified = set()
    if local_dev:
        from app.ai.local_review import dependent_children

        qualified = dependent_children(clauses, masked_by_id)
    for c in analyzed:
        context, trace = resolve_risk_context(
            c.clause_id, art.clause_graph, masked_by_id, labels_by_id,
            list_scope=_numbering_version(cfg) == ARTICLE_FIELDS_VERSION and c.structure.number is None,
            max_related=cfg.CLAUSE_GRAPH_MAX_RELATED, max_context_chars=cfg.CLAUSE_GRAPH_MAX_CONTEXT_CHARS)
        art.traces.append(trace.to_dict())
        items.append(RiskItemIn(
            c.clause_id, masked_by_id[c.clause_id], labels_by_id[c.clause_id], art.candidates[c.clause_id],
            [RelatedClause(x.clause_id, x.relation, x.masked_text) for x in context],
            qualified_parent=c.clause_id in qualified, wage_area=area))
    llm_legal_context = (
        {
            "analysis_date": legal_context["analysis_date"],
            "date_source": legal_context["date_source"],
            "active_scopes": legal_context["active_scopes"],
            "crossed_milestones": legal_context["crossed_milestones"],
        }
        if legal_context
        else None
    )
    art.risk_output = await analyze_risks(
        role.value, items, catalog, deps.provider, deps.ledger, cfg,
        cancel=check_cancel, legal_context=llm_legal_context,
    )
    if gemini_dev and getattr(cfg, "DEV_EVIDENCE_FOLLOWUP", False):
        from app.domain.errors import AiOutputInvalid, AiProviderError, AiTimeout
        from app.risk.evidence_followup import supplement

        try:
            revised = await supplement(art.risk_output.items, masked_by_id, effective, art.candidates, catalog, role.value, deps, check_cancel)
            art.risk_output = replace(art.risk_output, items=revised, prompt_version=art.risk_output.prompt_version + "+evidence-v1")
        except (AiOutputInvalid, AiProviderError, AiTimeout, ValueError):
            # Optional evidence followup must never fail a completed primary risk analysis.
            pass
    if done(Stage.RISK_ANALYSIS, art):
        return art

    enter(Stage.CITATION_VALIDATION)
    validated, art.citation_stats = validate_citations(
        art.risk_output.items, art.candidates, effective,
        clause_texts=masked_by_id if synthetic_demo else None,
        masked_clause_texts=masked_by_id, role=role.value, wage_area=area,
        n2_claim_checks=getattr(cfg, "N2_FINAL_372", False),
        local_scope=(getattr(cfg, "APP_ENV", None) == "dev"
                     and getattr(cfg, "DEV_LLM_PROVIDER", None) == "local"),
    )
    cleaned = []
    for it in validated:
        if not it.need_review and lint_explanation(it.explanation, it.citation_ids):
            # Citation vừa bị lọc ⇒ explanation có thể nhắc điều luật không còn hợp lệ: xóa câu đó.
            text = sanitize_explanation(it.explanation, it.citation_ids) or INSUFFICIENT_FALLBACK
            it = replace(it, explanation=text, sanitized=True)
        cleaned.append(it)
    if done(Stage.CITATION_VALIDATION, art):
        return art

    enter(Stage.ASSEMBLY)
    used = {cid for it in cleaned for cid in it.citation_ids}
    citations = []
    for cid in sorted(used):
        cand = catalog[cid]
        entry = {"citation_id": cid, "document_name": cand.document_name, "article": cand.article,
                 "content": cand.content}
        if provision_clause.get(cid):
            entry["clause"] = str(provision_clause[cid])
        citations.append(entry)
    result_labels = {c.clause_id: labels_by_id.get(c.clause_id, [INELIGIBLE_LABEL]) for c in clauses}
    upstream = [{"clause_id": c.clause_id, "clause_number": c.structure.number, "start_char": c.start_char,
                 "end_char": c.end_char, "original_text": c.original_text,
                 "clause_labels": result_labels[c.clause_id]} for c in clauses]
    ai_items = []
    for it in cleaned:
        d = it.to_dict()
        if it.need_review:
            d["need_review"] = True
        ai_items.append(d)
    assembled = assemble_risk_output(
        upstream, {"schema_version": "risk_output_v2", "items": ai_items},
        AssemblerContext(session_id=session_id, role=role.value, clause_stage={}, citations=citations,
                         model_id=art.risk_output.model_id, prompt_version=art.risk_output.prompt_version),
        canonical_text=art.extraction.canonical_text)
    art.diagnostics = {**assembled.diagnostics,
                       "graph": [{"code": d.code, "clause_id": d.clause_id} for d in art.graph_diagnostics],
                       "citations_outside_candidate": art.risk_output.citations_outside_candidate,
                       "citation_stats": art.citation_stats.__dict__,
                       "graph_fallbacks": art.graph_fallbacks,
                       "embedding_fallbacks": embedding_fallbacks,
                       "sanitized": sum(i.sanitized for i in cleaned)}
    if area:
        art.diagnostics["wage_area"] = area
    art.diagnostics["ineligible_clauses"] = len(clauses) - len(analyzed)
    if context_profile is not None:
        cited_docs = {cid.split(":", 1)[0] for cid in used}
        art.legal_context = context_profile.to_public_dict(
            corpus=deps.corpus if isinstance(deps.corpus, LegalCorpus) else None,
            matched_provisions=matched_provs,
            reference_date=runtime_today,
            cited_doc_ids=cited_docs,
            active_provision_count=active_prov_count,
            total_corpus_provisions=total_prov_count,
            active_document_count=active_doc_count,
        )
    art.final_result = _final_result(art, assembled.merged, role, session_id, analysis_date, deps, result_labels)
    done(Stage.ASSEMBLY, art)
    return art


def _result_clauses(clauses, canonical, labels):
    """Project whitespace separators into the v1 partition, leaving model spans untouched."""
    result = []
    for c in clauses:
        start, end = c.start_char, c.end_char
        cursor = result[-1]["end_char"] if result else 0
        if (not cursor <= start < end <= len(canonical)
                or canonical[start:end] != c.original_text or canonical[cursor:start].strip()):
            raise ValueError("Invalid source partition")
        if result:
            result[-1]["end_char"] = start
            result[-1]["original_text"] = canonical[result[-1]["start_char"]:start]
        else:
            start = 0
        result.append(dict(clause_id=c.clause_id, start_char=start, end_char=end,
                           original_text=canonical[start:end], clause_labels=labels[c.clause_id]))
    if not result or canonical[result[-1]["end_char"]:].strip():
        raise ValueError("Incomplete source partition")
    result[-1]["end_char"] = len(canonical)
    result[-1]["original_text"] = canonical[result[-1]["start_char"]:]
    return result


def _final_result(art: PipelineArtifacts, merged: dict, role: Role, session_id: str, analysis_date: date,
                  deps: PipelineDeps, labels_by_id: dict[str, list[str]]) -> dict:
    risk_keys = ("clause_id", "risk_labels", "risk_basis", "severity", "explanation", "evidence_status",
                 "citation_ids", "related_clause_ids", "needs_review")
    risks = [{k: c[k] for k in risk_keys if k in c} for c in merged["clauses"]]
    corpus = deps.corpus
    out = {
        "schema_version": "final_result_v1",
        "offset_unit": "unicode_code_point",
        "session_id": session_id,
        "role": role.value,
        "status": "COMPLETED",
        "analysis_date": analysis_date.isoformat(),
        "canonical_text": art.extraction.canonical_text,
        "clauses": _result_clauses(art.segmentation.clauses, art.extraction.canonical_text, labels_by_id),
        "risks": risks,
        "citations": merged["citations"],
        "disclaimer": DISCLAIMER,
        "data_notice": DATA_NOTICE,
        "version_pins": {
            "extraction_version": art.extraction.extraction_version,
            "clause_taxonomy_version": art.clause_output.taxonomy_version,
            "risk_taxonomy_version": merged["risk_taxonomy_version"],
            "severity_rubric_version": SEVERITY_RUBRIC_VERSION,
            "corpus_version": corpus.corpus_version if corpus else "none",
            "data_graph_version": corpus.graph_version if corpus and deps.data_graph else "disabled",
            "clause_prompt_version": art.clause_output.prompt_version,
            "risk_prompt_version": merged["prompt_version"],
            "model_id": merged["model_id"],
            "temperature": float(getattr(deps.cfg, "TEMPERATURE", 0.0)),
            "app_commit": deps.app_commit,
        },
    }
    legal_ctx = getattr(art, "legal_context", None)
    if legal_ctx is not None:
        out["legal_context"] = legal_ctx
    return out


def resume_state(art: PipelineArtifacts, deps: PipelineDeps) -> Optional[ResumeState]:
    """Giữ artifact cục bộ khi lỗi ở giai đoạn AI để Retry chạy lại từ CLAUSE_CLASSIFICATION."""
    if all(s in art.completed for s in LOCAL_STAGES):
        return ResumeState(art, _resume_pins(deps))
    return None
