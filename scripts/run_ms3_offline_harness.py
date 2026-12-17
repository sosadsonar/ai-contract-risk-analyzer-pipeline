"""Unified Cổng T7 / MS-3 offline evaluation harness (M1-M10, Privacy, OI-03, Appendix D).

Runs 100% offline with DevFakeClient and deterministic fixtures/committed Dev reports:
- Never opens held-out T1/T2 documents.
- Never makes paid live Gemini API calls.
- Never claims human M6 acceptance, X-25 sign-off, or live Paid Tier completion.
"""

from __future__ import annotations

import argparse
import asyncio
import io
import json
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for _entry in (str(ROOT), str(ROOT / "backend")):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

from app.ai.dev_fake_client import FAKE_MODEL_ID, DevFakeClient  # noqa: E402
from app.ai.provider import InMemoryLedger  # noqa: E402
from app.legal.baseline_retriever import BaselineRetriever  # noqa: E402
from app.legal.corpus_loader import load_corpus  # noqa: E402
from app.legal.data_graph import DataGraph, get_candidates  # noqa: E402
from app.pipeline import PipelineDeps, analyze  # noqa: E402
from app.privacy.masker import mask  # noqa: E402
from app.privacy.pii_types import TYPE_SHORT_CODE, TYPE_TAG, MaskResult, PiiType  # noqa: E402
from app.risk.lint import detect_advice, sanitize_explanation  # noqa: E402
from docx import Document  # noqa: E402
from jsonschema import Draft202012Validator  # noqa: E402

from ai_pipeline.evaluation.m10_d3_runner import (  # noqa: E402
    DEFAULT_D3_DIR,
    run_m10_d3_evaluation,
)
from ai_pipeline.evaluation.metrics.citation_validity import (  # noqa: E402
    CitationCheck,
    evaluate_citation_validity,
)
from ai_pipeline.evaluation.metrics.explanation_quality import (  # noqa: E402
    ExplanationRating,
    evaluate_explanation_quality,
)
from ai_pipeline.evaluation.metrics.injected_recall import (  # noqa: E402
    InjectedErrorCase,
    RiskPrediction,
    evaluate_injected_recall,
)
from ai_pipeline.evaluation.metrics.judge_agreement import (  # noqa: E402
    PairedRating,
    evaluate_judge,
)
from ai_pipeline.evaluation.metrics.privacy import (  # noqa: E402
    PreserveSpan,
    PrivacySpan,
    evaluate_privacy,
)
from ai_pipeline.evaluation.metrics.quote_span import (  # noqa: E402
    QuoteSpanCase,
    evaluate_quote_spans,
)
from ai_pipeline.evaluation.metrics.retrieval import (  # noqa: E402
    RetrievalCase,
    evaluate_retrieval,
)
from ai_pipeline.evaluation.metrics.risk_classification import (  # noqa: E402
    RiskRecord,
    evaluate_risk_classification,
)
from ai_pipeline.evaluation.metrics.segmentation import (  # noqa: E402
    CharacterSpan,
    evaluate_segmentation,
)
from ai_pipeline.evaluation.x26_d1_logo import (  # noqa: E402
    evaluate_d1_x26_logo,
    load_d1_similarity_groups,
)
from scripts.check_tdd_appendix_d import run_checks as run_appendix_d  # noqa: E402
from scripts.prepare_x25_corpus_review import audit_corpus_v2_draft  # noqa: E402

DEFAULT_X26_INPUT = ROOT / "ai_pipeline/data/data/evaluation/d1_m7_scorer_input_2026-12-08.json"
DEFAULT_X26_METADATA = ROOT / "ai_pipeline/data/data/contracts_metadata.csv"
DEFAULT_OUTPUT = ROOT / "reports/evaluation/ms3_t7_offline_harness_2026-12-08.json"
CONTACT = "offline-check@example.org"
SYNTHETIC_NON_BMP_CONTRACT_LINES = [
    "HỢP ĐỒNG LAO ĐỘNG",
    "Người sử dụng lao động: Công ty TNHH Ánh Dương. Người lao động: Trần Thị B, SĐT 0987654321.",
    "Điều 1. Công việc và địa điểm 😀",
    f"Người lao động làm chuyên viên vận hành tại chi nhánh 𠀀 theo phân công của công ty. Email: {CONTACT}",
    "Điều 2. Thử việc",
    "Thời gian thử việc là 90 ngày với mức lương 75% lương chính.",
    "Điều 3. Giấy tờ tùy thân",
    "Công ty giữ bản chính văn bằng tốt nghiệp của người lao động trong thời gian làm việc.",
]


def _make_docx_bytes(lines: list[str]) -> bytes:
    doc = Document()
    for line in lines:
        doc.add_paragraph(line)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _offline_cfg() -> SimpleNamespace:
    return SimpleNamespace(
        GEMINI_MODEL_ID=FAKE_MODEL_ID,
        CLAUSE_BATCH_SIZE=20,
        RISK_BATCH_SIZE=6,
        LLM_PARALLELISM=2,
        LLM_TIMEOUT_SECONDS=5,
        LLM_AUTO_RETRY=1,
        MAX_PDF_PAGES=30,
        MAX_DOCX_CHARS=100000,
        MAX_UPLOAD_MB=10,
        MAX_CLAUSES=150,
        SCOPE_TITLE_SCAN_CHARS=1000,
        CLAUSE_GRAPH_ENABLED=True,
        DATA_GRAPH_ENABLED=True,
        RETRIEVAL_SEED_K=3,
        RETRIEVAL_FINAL_K=8,
        GRAPH_MAX_NEIGHBORS_PER_SEED=4,
        GRAPH_MAX_CHILDREN_PER_SEED=2,
        CLAUSE_GRAPH_MAX_RELATED=3,
        CLAUSE_GRAPH_MAX_CONTEXT_CHARS=6000,
        TEMPERATURE=0.0,
        APP_ENV="dev",
    )


class PrivacyProbe(DevFakeClient):
    """Inspect synthetic messages in memory before the fake provider consumes them."""

    def __init__(self, sensitive: tuple[str, ...]):
        super().__init__(app_env="dev")
        self.sensitive = sensitive
        self.stages: set[str] = set()
        self.leaked = False

    async def generate_structured(self, *, messages, **kwargs):
        request = json.loads(messages[1]["content"])
        self.stages.add(request["schema_version"].partition("_")[0])
        for value in (request, messages):
            body = json.dumps(value, ensure_ascii=False)
            if any(token in body for token in self.sensitive):
                self.leaked = True
                raise ValueError("Synthetic privacy check failed at provider boundary")
        return await super().generate_structured(messages=messages, **kwargs)


def check_masking(text: str, masked: MaskResult, gold: list[PrivacySpan],
                  preserve: list[PreserveSpan]) -> dict[str, Any]:
    result = {
        "length_preserved": len(masked.masked_text) == len(text),
        "pii_removed": False,
        "fields_preserved": False,
        "spans_detected": len(masked.pii_spans),
    }
    if not result["length_preserved"]:
        return result
    score = evaluate_privacy(
        text, masked.masked_text,
        predicted_spans=[PrivacySpan(s.type.value, s.start, s.end) for s in masked.pii_spans],
        gold_pii_spans=gold, preserve_spans=preserve,
    )
    result["fields_preserved"] = score.preserved_count == len(preserve)
    # A changed span alone does not prove that the entire value was redacted.
    for span in gold:
        kind = PiiType(span.kind)
        width = span.end - span.start
        tag = TYPE_TAG[kind]
        expected = tag.ljust(width, "_") if width >= len(tag) else TYPE_SHORT_CODE[kind] * width
        if masked.masked_text[span.start:span.end] != expected or text[span.start:span.end] in masked.masked_text:
            return result
    result["pii_removed"] = bool(gold) and all(
        group.masked_count == group.gold_count for group in (score.high_sensitivity, score.standard_sensitivity)
    )
    return result


def _privacy_smoke() -> dict[str, Any]:
    text = "😀 Lương 5.000.000 đồng. "
    preserve = [PreserveSpan(0, len(text))]
    gold = []
    for label, kind, value in (
        ("Email", "EMAIL", "nguyenvana@example.com"),
        ("SĐT", "PHONE", "0912345678"),
        ("CCCD", "NATIONAL_ID_OR_PASSPORT", "012345678901"),
    ):
        text += f"{label}: "
        gold.append(PrivacySpan(kind, len(text), len(text) + len(value)))
        text += value + ". "
    return check_masking(text, mask(text), gold, preserve)


def _run_dual_role_pipeline_m3a_m4() -> dict[str, Any]:
    cfg = _offline_cfg()
    docx_bytes = _make_docx_bytes(SYNTHETIC_NON_BMP_CONTRACT_LINES)
    corpus = load_corpus(ROOT / "data/legal_corpus", allow_draft=False)
    schema = json.loads((ROOT / "ai_pipeline/schemas/final_result_v1.json").read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    as_of = date(2026, 12, 8)

    role_summaries: dict[str, Any] = {}
    quote_cases: list[QuoteSpanCase] = []
    citation_checks: list[CitationCheck] = []

    for role in ("EMPLOYEE", "EMPLOYER"):
        probe = PrivacyProbe((CONTACT, "0987654321", "Trần Thị B"))
        deps = PipelineDeps(
            cfg=cfg,
            provider=probe,
            ledger=InMemoryLedger(),
            corpus=corpus,
            retriever=BaselineRetriever(corpus, allow_draft=False),
            data_graph=DataGraph(corpus, allow_draft=False),
            app_commit="ms3-offline-harness",
        )
        art = asyncio.run(
            analyze(
                docx_bytes,
                "ms3_synthetic_non_bmp.docx",
                role,
                session_id=f"ms3-harness-{role.lower()}",
                analysis_date=as_of,
                deps=deps,
            )
        )
        result = art.final_result
        assert result is not None
        schema_errors = [err.message for err in validator.iter_errors(result)]
        canonical = result["canonical_text"]
        for cl in result["clauses"]:
            quote_cases.append(
                QuoteSpanCase(
                    source_text=canonical,
                    quote_text=cl["original_text"],
                    start_char=cl["start_char"],
                    end_char=cl["end_char"],
                    document_id=f"SYNTH_{role}",
                )
            )
        for rk in result["risks"]:
            cands = tuple(art.candidates.get(rk["clause_id"], []))
            for cid in rk["citation_ids"]:
                citation_checks.append(
                    CitationCheck(
                        citation_id=cid,
                        candidate_citation_ids=cands,
                        analysis_date=as_of,
                        source_document_id=f"SYNTH_{role}",
                    )
                )
        role_summaries[role] = {
            "clauses": len(result["clauses"]),
            "risks": len(result["risks"]),
            "citations": len(result["citations"]),
            "llm_calls": deps.ledger.calls,
            "provider_privacy_ok": not probe.leaked and probe.stages == {"clause", "risk"},
            "schema_errors": schema_errors,
            "contains_non_bmp": any(ord(ch) > 0xFFFF for ch in canonical),
        }

    m4 = evaluate_quote_spans(quote_cases)
    m3a = evaluate_citation_validity(citation_checks, corpus, as_of=as_of)
    return {
        "roles": role_summaries,
        "m3a": {"valid": m3a.valid, "total": m3a.total, "rate": m3a.rate},
        "m4": {"valid": m4.valid, "total": m4.total, "rate": m4.rate},
    }


def _run_m8_paired_retrieval_on_v2_draft() -> dict[str, Any]:
    v2_dir = ROOT / "data/legal_corpus_v2_draft"
    corpus = load_corpus(v2_dir, allow_draft=True)
    retriever = BaselineRetriever(corpus, allow_draft=True)
    graph = DataGraph(corpus, allow_draft=True)
    receipt = json.loads((v2_dir / "RECEIPT.json").read_text(encoding="utf-8"))
    as_of = date(2026, 12, 8)
    cfg_off = SimpleNamespace(
        DATA_GRAPH_ENABLED=False, RETRIEVAL_SEED_K=3, RETRIEVAL_FINAL_K=8,
        GRAPH_MAX_NEIGHBORS_PER_SEED=4, GRAPH_MAX_CHILDREN_PER_SEED=2,
    )
    cfg_on = SimpleNamespace(
        DATA_GRAPH_ENABLED=True, RETRIEVAL_SEED_K=3, RETRIEVAL_FINAL_K=8,
        GRAPH_MAX_NEIGHBORS_PER_SEED=4, GRAPH_MAX_CHILDREN_PER_SEED=2,
    )
    expected_gold = {
        "PENALTY_FINE": "BLLD2019:art127:cl2",
        "DOC_RETENTION": "BLLD2019:art17:cl1",
        "NOTICE_UNILATERAL": "BLLD2019:art35:cl1",
        "MIN_WAGE_REGION_IV": "ND293_2025:art3:cl1",
        "TRIAL_CONTROL": "BLLD2019:art25:cl2",
    }
    cases: list[RetrievalCase] = []
    for row in receipt["retrieval_checks"]:
        case_name = row["case"]
        gold_cid = expected_gold.get(case_name)
        if not gold_cid:
            continue
        pool_off, _ = get_candidates(retriever, None, row["query"], [row["label"]], as_of, cfg_off)
        pool_on, _ = get_candidates(retriever, graph, row["query"], [row["label"]], as_of, cfg_on)
        cases.append(
            RetrievalCase(
                case_id=case_name,
                gold_citation_id=gold_cid,
                baseline_candidate_ids=[c.citation_id for c in pool_off],
                graph_candidate_ids=[c.citation_id for c in pool_on],
                source_document_id=case_name,
            )
        )
    res = evaluate_retrieval(cases, final_k=8, k=5)
    return {
        "scope": "DEV_OFFLINE_CORPUS_V2_DRAFT_RECEIPT_QUERIES",
        "corpus_version": corpus.corpus_version,
        "k": res.k,
        "final_k": res.final_k,
        "cases": len(cases),
        "graph_off_recall_at_5": res.graph_off.recall,
        "graph_on_recall_at_5": res.graph_on.recall,
        "graph_added_candidate_count": res.graph_added_candidate_count,
    }


def run_harness(*, allow_missing_submodule: bool = False) -> dict[str, Any]:
    # M1 synthetic smoke + D1 bugbash report summary
    m1_smoke = evaluate_segmentation(
        [CharacterSpan(0, 40), CharacterSpan(41, 100)],
        [CharacterSpan(0, 40), CharacterSpan(41, 100)],
    )
    d1_geom_path = ROOT / "reports/evaluation/d1_bugbash_geometry_2026-12-08.json"
    d1_geom = json.loads(d1_geom_path.read_text(encoding="utf-8")) if d1_geom_path.is_file() else None

    # M2 + M2b offline sanity
    m2_gold = [
        RiskRecord("cl_0001", "EMPLOYEE", "DEPOSIT_DOCUMENT_HELD", "LEGAL_VIOLATION", 0, 50, "SYNTH_1"),
        RiskRecord("cl_0002", "EMPLOYEE", "UNILATERAL_CHANGE", "AMBIGUOUS", 51, 120, "SYNTH_1"),
    ]
    m2_res = evaluate_risk_classification(m2_gold, m2_gold)

    # M3a + M4 live DevFakeClient dual-role pipeline
    dual_role = _run_dual_role_pipeline_m3a_m4()

    # M5 offline metric sanity
    m5_res = evaluate_injected_recall(
        [InjectedErrorCase("INJ-01", "cl_0001", "EMPLOYEE", "DEPOSIT_DOCUMENT_HELD", "SYNTH_1")],
        [RiskPrediction("cl_0001", "EMPLOYEE", "DEPOSIT_DOCUMENT_HELD", "SYNTH_1")],
    )

    # M6 judge calibration framework check (honestly NOT human acceptance)
    m6_framework = evaluate_judge([
        PairedRating("o1", "DUNG", "DUNG"),
        PairedRating("o2", "DUNG_MOT_PHAN", "DUNG_MOT_PHAN"),
        PairedRating("o3", "SAI", "SAI"),
    ])

    # M7 & X-26
    x26_saved_path = ROOT / "reports/evaluation/d1_m7_x26_ms3_2026-12-08.json"
    if DEFAULT_X26_INPUT.is_file() and DEFAULT_X26_METADATA.is_file():
        x26_payload = json.loads(DEFAULT_X26_INPUT.read_text(encoding="utf-8"))
        x26_groups = load_d1_similarity_groups(DEFAULT_X26_METADATA)
        x26_report = evaluate_d1_x26_logo(x26_payload, x26_groups)
        x26_source = "live_submodule"
    elif allow_missing_submodule and x26_saved_path.is_file():
        x26_report = json.loads(x26_saved_path.read_text(encoding="utf-8"))
        x26_source = "committed_report"
    else:
        raise FileNotFoundError(f"Missing X-26 input: {DEFAULT_X26_INPUT}")

    # M8 paired graph_off vs graph_on on v2 draft
    m8_summary = _run_m8_paired_retrieval_on_v2_draft()

    # M9 explanation quality metric + lint check
    m9_metric = evaluate_explanation_quality(
        [
            ExplanationRating("e1", "SYNTH_1", "CORRECT", "synthetic_check"),
            ExplanationRating("e2", "SYNTH_2", "CORRECT", "synthetic_check"),
        ],
        iterations=50,
        random_seed=0,
    )
    advice_detected = bool(detect_advice("Người lao động nên khởi kiện công ty ra tòa án."))
    sanitized = sanitize_explanation(
        "Điều khoản giữ bằng gốc trái Điều 17. Tham khảo thêm Điều 999.", ["BLLD2019:art17:cl1"]
    )

    # M10 D3 Graph Off vs Graph On
    d3_saved_path = ROOT / "reports/evaluation/d3_m10_ms3_2026-12-08.json"
    if (DEFAULT_D3_DIR / "MANIFEST.json").is_file():
        m10_report = run_m10_d3_evaluation(DEFAULT_D3_DIR)
        m10_source = "live_submodule"
    elif allow_missing_submodule and d3_saved_path.is_file():
        m10_report = json.loads(d3_saved_path.read_text(encoding="utf-8"))
        m10_source = "committed_report"
    else:
        raise FileNotFoundError(f"Missing D3 handoff dir: {DEFAULT_D3_DIR}")

    # Privacy INV-01 + OI-03 + X-25 corpus draft audit + Appendix D
    privacy = _privacy_smoke()
    privacy["provider_privacy_ok"] = all(r["provider_privacy_ok"] for r in dual_role["roles"].values())
    privacy["passed"] = all(privacy[key] for key in (
        "length_preserved", "pii_removed", "fields_preserved", "provider_privacy_ok"
    ))
    oi03_path = ROOT / "reports/evaluation/oi03_scope_precheck_2026-12-08.json"
    oi03_report = json.loads(oi03_path.read_text(encoding="utf-8")) if oi03_path.is_file() else None
    x25_audit = audit_corpus_v2_draft()
    appendix_d = run_appendix_d(ROOT)

    all_offline_gates_green = (
        m1_smoke.f1 == 1.0
        and dual_role["m3a"]["rate"] == 1.0
        and dual_role["m4"]["rate"] == 1.0
        and all(not r["schema_errors"] for r in dual_role["roles"].values())
        and m5_res.recall == 1.0
        and advice_detected
        and "999" not in sanitized
        and privacy["passed"]
        and m8_summary["graph_on_recall_at_5"] == 1.0
        and m10_report.get("evaluation_mode") == "HANDOFF_REPRODUCTION"
        and m10_report.get("acceptance_eligible") is False
        and x25_audit["all_technical_checks_passed"]
        and appendix_d["counts"]["FAIL"] == 0
        and (oi03_report is None or oi03_report["meets_oi03_technical_gate"])
    )

    return {
        "schema_version": "ms3_t7_offline_harness_v1",
        "scope": "OFFLINE_DEV_SYNTHETIC_AND_COMMITTED_D1_D3_REPORTS",
        "held_out_t1_t2_opened": False,
        "live_paid_llm_called": False,
        "all_offline_gates_green": all_offline_gates_green,
        "metrics": {
            "M1": {
                "synthetic_f1": m1_smoke.f1,
                "d1_bugbash_totals": d1_geom["totals"] if d1_geom else None,
            },
            "M2_M2b": {
                "synthetic_micro_f1": m2_res["micro_f1"],
                "synthetic_basis_type_accuracy": m2_res["basis_type_accuracy"],
                "basis_type_verified": m2_res["basis_type_accuracy"] == 1.0,
            },
            "M3a_M4_dual_role_pipeline": dual_role,
            "M5": {"synthetic_recall": m5_res.recall, "hits": m5_res.hits, "total": m5_res.total},
            "M6": {
                "framework_agreement": m6_framework["agreement"],
                "framework_kappa": m6_framework["cohen_kappa"],
                "m6_acceptance_met": False,
                "note": "Offline framework check only; real M6 acceptance requires 2 independent human raters.",
            },
            "M7_X26": {
                "source": x26_source,
                "macro_f1": x26_report["aggregate"]["macro_f1"],
                "micro_f1": x26_report["aggregate"]["micro_f1"],
                "logo_folds": len(x26_report["folds"]),
                "C5": "NOT_MEASURABLE",
                "C6": "OPEN",
            },
            "M8": m8_summary,
            "M9": {
                "synthetic_correct_rate": m9_metric["correct_rate"],
                "advice_lint_detected": advice_detected,
                "unsupported_ref_sanitized": "999" not in sanitized,
                "human_m9_pending_ms4": True,
            },
            "M10_X27": {
                "source": m10_source,
                "evaluation_mode": m10_report.get("evaluation_mode"),
                "acceptance_eligible": False,
                "documents": m10_report["documents_count"],
                "employee_graph_off_recall": m10_report["m10_brd_primary"]["EMPLOYEE"]["graph_off"]["recall"],
                "employee_graph_on_recall": m10_report["m10_brd_primary"]["EMPLOYEE"]["graph_on"]["recall"],
                "employer_graph_on_recall": m10_report["m10_brd_primary"]["EMPLOYER"]["graph_on"]["recall"],
                "false_alarm_rate_graph_on": m10_report["m10_brd_primary"]["EMPLOYEE"]["graph_on"]["false_alarm_rate"],
            },
        },
        "privacy_inv01": privacy,
        "oi03_scope_precheck": (
            {
                "scope_rule_version": oi03_report["scope_rule_version"],
                "confusion_matrix": oi03_report["confusion_matrix"],
                "meets_oi03_technical_gate": oi03_report["meets_oi03_technical_gate"],
            }
            if oi03_report
            else None
        ),
        "x25_corpus_v2_draft_audit": {
            "corpus_version": x25_audit["corpus_version"],
            "release_status": x25_audit["release_status"],
            "all_technical_checks_passed": x25_audit["all_technical_checks_passed"],
        },
        "tdd_appendix_d_summary": appendix_d["counts"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--allow-missing-submodule", action="store_true")
    args = parser.parse_args()

    report = run_harness(allow_missing_submodule=args.allow_missing_submodule)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "all_offline_gates_green": report["all_offline_gates_green"],
        "m3a": report["metrics"]["M3a_M4_dual_role_pipeline"]["m3a"]["rate"],
        "m4": report["metrics"]["M3a_M4_dual_role_pipeline"]["m4"]["rate"],
        "m7_macro_f1": round(report["metrics"]["M7_X26"]["macro_f1"], 6),
        "m8_graph_on": report["metrics"]["M8"]["graph_on_recall_at_5"],
        "m10_graph_on": report["metrics"]["M10_X27"]["employee_graph_on_recall"],
        "appendix_d": report["tdd_appendix_d_summary"],
    }))
    return 0 if report["all_offline_gates_green"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
