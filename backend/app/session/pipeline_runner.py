"""Explicit dev/eval runner for local preprocessing and injected LLM providers.

The caller owns the canonical source and provider/ledger lifecycle. This runner
is opt-in; its result enters the in-memory session only after masked provider
calls finish.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from datetime import date

from app.ai.clause_adapter import classify_clauses, masked_items_from_segmentation
from app.ai.provider import CallLedger, LLMProvider, LocalContextExceeded
from app.ai.risk_adapter import LegalCandidate, RiskItemIn, analyze_risks, attach_graph_context
from app.clause.context_resolver import build_masked_clause_map
from app.clause.graph_builder import build_clause_graph
from app.clause.segmenter import segment
from app.domain.errors import AiOutputInvalid, AiProviderError, AiTimeout, StageCancelled, ValidationReject
from app.integrations.risk_assembler import AssemblerContext, assemble_risk_output
from app.legal.corpus_loader import LegalCorpus
from app.legal.data_graph import DataGraph, get_candidates
from app.privacy.masker import mask
from app.session.final_result import build_final_result_v1, resolve_app_commit
from app.session.store import Session

_ADVICE = re.compile(
    r"(?:bạn|người\s+lao\s+động|nlđ|người\s+sử\s+dụng\s+lao\s+động|nsdlđ|"
    r"hai\s+bên|công\s+ty)\s+nên\b|"
    r"\bnên\s+(?:sửa|bổ\s+sung|thương\s+lượng|yêu\s+cầu|đàm\s+phán|"
    r"bỏ|xóa|thay\s+đổi|quy\s+định\s+lại)\b|"
    r"\b(?:đề\s+nghị\s+sửa|khuyến\s+nghị)\b",
    re.IGNORECASE,
)
_SENTENCE = re.compile(r"[^.!?]+[.!?]?", re.DOTALL)


def sanitize_advice_sentences(explanation: str) -> tuple[str, bool]:
    """Remove advice sentences, preserving factual rationale or fail closed."""
    kept = []
    removed = False
    for match in _SENTENCE.finditer(explanation):
        sentence = match.group()
        if _ADVICE.search(sentence):
            removed = True
        else:
            kept.append(sentence)
    if not removed:
        return explanation, False
    neutral = "".join(kept).strip()
    if len(neutral) < 10:
        raise AiOutputInvalid("explanation lost its neutral rationale after advice removal")
    return neutral, True


def _failure_category(stage: str, exc: BaseException) -> str:
    if isinstance(exc, StageCancelled):
        return "cancelled"
    if isinstance(exc, ValidationReject):
        return "input_limit"
    if isinstance(exc, AiTimeout):
        return "timeout"
    if isinstance(exc, LocalContextExceeded):
        return "context_limit"
    if isinstance(exc, AiProviderError):
        return "provider_error"
    if isinstance(exc, AiOutputInvalid):
        return "render_error" if stage in ("citation_filter", "assembly") else "generation_invalid"
    return "render_error" if stage in ("citation_filter", "assembly") else "internal_error"


def _config_trace(cfg) -> dict:
    return {
        "model_id": getattr(cfg, "GEMINI_MODEL_ID", None),
        "clause_batch_size": getattr(cfg, "CLAUSE_BATCH_SIZE", None),
        "risk_batch_size": getattr(cfg, "RISK_BATCH_SIZE", None),
        "llm_parallelism": getattr(cfg, "LLM_PARALLELISM", None),
        "llm_timeout_seconds": getattr(cfg, "LLM_TIMEOUT_SECONDS", None),
        "llm_auto_retry": getattr(cfg, "LLM_AUTO_RETRY", None),
        "data_graph_enabled": getattr(cfg, "DATA_GRAPH_ENABLED", None),
        "clause_graph_enabled": getattr(cfg, "CLAUSE_GRAPH_ENABLED", True),
        "max_clauses": getattr(cfg, "MAX_CLAUSES", 150),
        "dev_qwen_low_memory": getattr(cfg, "DEV_QWEN_LOW_MEMORY", False),
        "dev_qwen_batch": getattr(cfg, "DEV_QWEN_BATCH", None),
    }


def make_pipeline_runner(
    canonical_text: str,
    clause_provider: LLMProvider,
    risk_provider: LLMProvider,
    candidates: Mapping[str, LegalCandidate],
    ledger: CallLedger,
    cfg,
    *,
    corpus: LegalCorpus | None = None,
    retriever=None,
    candidate_ids_by_clause: Mapping[str, list[str]] | None = None,
    enable_plus_lists: bool = True,
    enable_blank_line_paragraphs: bool = True,
    trace_out: dict | None = None,
):
    """Bind a canonical source to an async runner without persisting it in Session."""
    if retriever is not None and corpus is None:
        raise ValueError("retrieval requires a validated legal corpus")
    legal_graph = (DataGraph(corpus) if retriever is not None
                   and getattr(cfg, "DATA_GRAPH_ENABLED", False) else None)

    async def run(session: Session, *, cancel: Callable[[], bool]) -> dict:
        stage = "masking"
        if trace_out is not None:
            trace_out.clear()
            trace_out.update(
                config=_config_trace(cfg),
                role=session.role.value,
                stages_completed=[],
                error=None,
            )

        def mark(name: str) -> None:
            if trace_out is not None:
                trace_out["stages_completed"].append(name)

        try:
            if cancel():
                raise StageCancelled()
            masked = mask(canonical_text)
            mark("masking")

            stage = "segmentation"
            segmented = segment(canonical_text, masked.masked_text, masked.pii_spans,
                                max_clauses=getattr(cfg, "MAX_CLAUSES", 150),
                                enable_plus_lists=enable_plus_lists,
                                enable_blank_line_paragraphs=enable_blank_line_paragraphs)
            graph, _ = build_clause_graph(segmented.clauses, masked.masked_text)
            all_masked = build_masked_clause_map(segmented, masked.masked_text)
            eligible = masked_items_from_segmentation(segmented, masked.masked_text)
            if trace_out is not None:
                eligible_ids = [item.clause_id for item in eligible]
                eligible_set = set(eligible_ids)
                lengths = {c.clause_id: len(all_masked[c.clause_id]) for c in segmented.clauses}
                trace_out["input_segmentation"] = {
                    "canonical_chars": len(canonical_text),
                    "pii_span_count": len(masked.pii_spans),
                    "clause_count": len(segmented.clauses),
                    "eligible_clause_ids": eligible_ids,
                    "ineligible_clause_ids": [c.clause_id for c in segmented.clauses if c.clause_id not in eligible_set],
                    "max_clause_chars": max(lengths.values(), default=0),
                    "long_clause_ids": [cid for cid, n in lengths.items() if n > 4000],
                    "warnings_count": len(getattr(segmented, "warnings", ())),
                }
            mark("segmentation")

            stage = "classification"
            classified = await classify_clauses(eligible, clause_provider, ledger, cfg, cancel=cancel)
            if trace_out is not None:
                trace_out["classification"] = {
                    "labels_by_clause": {item.clause_id: list(item.clause_labels) for item in classified.items},
                }
            mark("classification")

            stage = "retrieval"
            ids = dict(candidate_ids_by_clause or {})
            catalog = dict(candidates)
            analysis_date = date.fromisoformat(session.analysis_date)
            if retriever is not None:
                for item in classified.items:
                    if legal_graph is None:
                        selected_candidates = retriever.retrieve(
                            all_masked[item.clause_id], item.clause_labels,
                            as_of=analysis_date).baseline_pool
                    else:
                        selected_candidates, _ = get_candidates(
                            retriever, legal_graph, all_masked[item.clause_id],
                            item.clause_labels, analysis_date, cfg)
                    for candidate in selected_candidates:
                        catalog[candidate.citation_id] = LegalCandidate(
                            candidate.citation_id, candidate.content,
                            candidate.document_name, candidate.article)
                    ids[item.clause_id] = [c.citation_id for c in selected_candidates]
            risk_items = [RiskItemIn(item.clause_id, all_masked[item.clause_id], item.clause_labels,
                                     list(ids.get(item.clause_id, ())))
                          for item in classified.items]
            related = attach_graph_context(
                risk_items, graph, all_masked,
                max_related=cfg.CLAUSE_GRAPH_MAX_RELATED,
                max_context_chars=cfg.CLAUSE_GRAPH_MAX_CONTEXT_CHARS,
            )
            if trace_out is not None:
                trace_out["retrieval"] = {
                    "candidates_by_clause": {item.clause_id: list(item.candidate_ids) for item in related},
                    "missing_candidate_clause_ids": [item.clause_id for item in related if not item.candidate_ids],
                    "context_chars_by_clause": {
                        item.clause_id: sum(len(rel.masked_text) for rel in item.related_clauses)
                        for item in related
                    },
                }
            mark("retrieval")

            stage = "risk_generation"
            output = await analyze_risks(session.role.value, related, catalog,
                                         risk_provider, ledger, cfg, cancel=cancel)
            if trace_out is not None:
                trace_out["risk_generation"] = {
                    "emitted_clause_ids": [item.clause_id for item in output.items],
                    "items_before_filter": [
                        {
                            "clause_id": item.clause_id,
                            "risk_labels": list(item.risk_labels),
                            "evidence_status": item.evidence_status,
                            "citation_ids": list(item.citation_ids),
                            "need_review": bool(item.need_review),
                        }
                        for item in output.items
                    ],
                }
            mark("risk_generation")

            stage = "citation_filter"
            selected = {item.clause_id: set(item.candidate_ids) for item in related}
            provisions = {p.citation_id: p for p in corpus.provisions} if corpus else {}
            validated = output.to_dict()
            used: set[str] = set()
            downgraded: list[str] = []
            dropped_by_clause: dict[str, list[str]] = {}
            sanitized_ids: list[str] = []
            for item, analyzed in zip(validated["items"], output.items, strict=True):
                # This backend flag is deliberately excluded from the provider schema by to_dict().
                if analyzed.need_review:
                    item["need_review"] = True
                selected_before_filter = list(item["citation_ids"])
                valid = []
                for cid in item["citation_ids"]:
                    provision = provisions.get(cid)
                    if (cid in selected[item["clause_id"]] and provision is not None
                            and provision.effective_from <= analysis_date
                            and (provision.effective_to is None
                                 or analysis_date <= provision.effective_to)
                            and cid not in valid):
                        valid.append(cid)
                dropped = [cid for cid in selected_before_filter if cid not in valid]
                if dropped:
                    dropped_by_clause[item["clause_id"]] = dropped
                item["citation_ids"] = valid
                if not valid:
                    if item.get("evidence_status") == "SUPPORTED" or selected_before_filter:
                        downgraded.append(item["clause_id"])
                    item["evidence_status"] = "INSUFFICIENT_EVIDENCE"
                    if selected_before_filter:
                        item["explanation"] = (
                            "Chưa đủ căn cứ pháp lý đã xác thực để kết luận về điều khoản này.")
                item["explanation"], advice_removed = sanitize_advice_sentences(item["explanation"])
                if advice_removed:
                    sanitized_ids.append(item["clause_id"])
                used.update(valid)
            if trace_out is not None:
                trace_out["citation_filter"] = {
                    "downgraded_clause_ids": downgraded,
                    "dropped_citations_by_clause": dropped_by_clause,
                    "advice_sanitized_clause_ids": sanitized_ids,
                }
            mark("citation_filter")

            stage = "assembly"
            citation_objects = [
                {"citation_id": cid, "document_name": p.document_name,
                 "article": p.article, "content": p.content}
                for cid, p in provisions.items() if cid in used
            ]
            upstream = [
                {"clause_id": c.clause_id, "clause_number": c.structure.number,
                 "start_char": c.start_char, "end_char": c.end_char,
                 "original_text": c.original_text,
                 "clause_labels": next((x.clause_labels for x in classified.items
                                        if x.clause_id == c.clause_id), [])}
                for c in segmented.clauses
            ]
            ctx = AssemblerContext(
                session_id=str(session.session_id), role=session.role.value,
                clause_stage={"model_id": classified.model_id,
                              "prompt_version": classified.prompt_version,
                              "taxonomy_version": classified.taxonomy_version},
                citations=citation_objects, model_id=output.model_id,
                prompt_version=output.prompt_version,
            )
            assembled = assemble_risk_output(upstream, validated, ctx, canonical_text=canonical_text)
            related_ids = {item.clause_id: [c.clause_id for c in item.related_clauses]
                           for item in related}
            pins = {
                "extraction_version": getattr(cfg, "EXTRACTION_VERSION", "caller_canonical_v1"),
                "clause_taxonomy_version": classified.taxonomy_version,
                "risk_taxonomy_version": output.risk_taxonomy_version,
                "severity_rubric_version": output.severity_rubric_version,
                "corpus_version": corpus.corpus_version if corpus else "not_loaded",
                "data_graph_version": corpus.graph_version if corpus else "not_loaded",
                "clause_prompt_version": classified.prompt_version,
                "risk_prompt_version": output.prompt_version,
                "model_id": output.model_id,
                "temperature": getattr(cfg, "TEMPERATURE", 0.0),
                "app_commit": resolve_app_commit(cfg),
            }
            final_result = build_final_result_v1(
                session_id=str(session.session_id), role=session.role.value,
                analysis_date=session.analysis_date, canonical_text=canonical_text,
                clauses=upstream, merged=assembled.merged,
                related_clause_ids=related_ids, version_pins=pins,
            )
            if trace_out is not None:
                final_risks = final_result.get("risks", [])
                trace_out["assembly"] = {
                    "final_risk_clause_ids": [r["clause_id"] for r in final_risks],
                    "final_risk_count": len(final_risks),
                    "final_supported_count": sum(1 for r in final_risks if r.get("evidence_status") == "SUPPORTED"),
                    "final_needs_review_count": sum(1 for r in final_risks if r.get("needs_review")),
                }
            mark("assembly")
            return final_result
        except BaseException as exc:
            if trace_out is not None:
                trace_out["error"] = {
                    "stage": stage,
                    "category": _failure_category(stage, exc),
                    "code": getattr(exc, "code", type(exc).__name__),
                }
            raise

    return run
