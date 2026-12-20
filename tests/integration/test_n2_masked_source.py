"""Bounded source transport regression: no live provider or uploaded contracts."""
import asyncio
import io
import json
from dataclasses import replace
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest
from app.ai.dev_fake_client import FAKE_MODEL_ID, DevFakeClient
from app.ai.provider import InMemoryLedger
from app.ai.risk_adapter import RiskItemOut
from app.legal.baseline_retriever import BaselineRetriever
from app.legal.corpus_loader import load_corpus
from app.legal.data_graph import DataGraph
from app.pipeline import PipelineDeps, analyze
from app.result.export_docx import export_docx
from app.result.report_model import build_report_model
from app.risk.citation_validator import effective_provisions, validate_citations
from docx import Document
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[2]

CITATION = "ATVSLD2015:art23:cl3:ptb"
EXPLANATION = ("Điều khoản số 1 của hợp đồng vi phạm quy định về việc không được thu tiền từ "
               "người lao động để mua phương tiện bảo vệ cá nhân theo Luật An toàn, vệ sinh lao động 2015.")


class RecordedWarning(DevFakeClient):
    @staticmethod
    def _classify(request):
        return {"items": [{"clause_id": item["clause_id"], "clause_labels": ["INSURANCE_SAFETY"]}
                          for item in request["items"]]}

    @staticmethod
    def _risk(request):
        item, = [x for x in request["items"] if "phương tiện bảo vệ cá nhân" in x["masked_text"].lower()]
        assert CITATION in item["candidate_ids"]
        return {"schema_version": "risk_output_v2", "items": [{
            "clause_id": item["clause_id"], "basis_type": "LEGAL_VIOLATION",
            "risk_labels": ["OSH_OBLIGATION"], "citation_ids": [CITATION],
            "evidence_status": "SUPPORTED", "explanation": EXPLANATION,
        }]}


def config():
    return SimpleNamespace(
        APP_ENV="dev", GEMINI_MODEL_ID=FAKE_MODEL_ID, CLAUSE_BATCH_SIZE=20,
        RISK_BATCH_SIZE=6, LLM_PARALLELISM=1, LLM_TIMEOUT_SECONDS=5, LLM_AUTO_RETRY=0,
        MAX_PDF_PAGES=30, MAX_DOCX_CHARS=100000, MAX_UPLOAD_MB=10, MAX_CLAUSES=150,
        SCOPE_TITLE_SCAN_CHARS=1000, CLAUSE_GRAPH_ENABLED=True, DATA_GRAPH_ENABLED=True,
        RETRIEVAL_SEED_K=3, RETRIEVAL_FINAL_K=8, GRAPH_MAX_NEIGHBORS_PER_SEED=4,
        GRAPH_MAX_CHILDREN_PER_SEED=2, CLAUSE_GRAPH_MAX_RELATED=3,
        CLAUSE_GRAPH_MAX_CONTEXT_CHARS=6000, TEMPERATURE=0.0,
        GRAPH_MIN_BASELINE_BACKUPS=2, GRAPH_UNFOLD_GUIDED_CLAUSES=True, GRAPH_STEM_UNFOLD_ENABLED=True,
    )


@pytest.mark.parametrize("role", ["EMPLOYEE", "EMPLOYER"])
@pytest.mark.parametrize("free", [True, False])
def test_ordinary_docx_passes_only_masked_source(monkeypatch, role, free):
    import app.pipeline as pipeline

    corpus = load_corpus(ROOT / "data/legal_corpus_n2_review_20261208", allow_draft=True)
    doc = Document()
    for text in [
        "HỢP ĐỒNG LAO ĐỘNG",
        "Hai bên thống nhất giao kết hợp đồng lao động.",
        "Điều 1. Công việc",
        "Người lao động thực hiện công việc kiểm kê hàng hóa tại kho theo phân công của công ty. "
        "Nơi làm việc là kho hàng của công ty, thời giờ làm việc theo lịch đã thỏa thuận. "
        "Hai bên ghi nhận nội dung công việc trong hợp đồng này.",
        "Điều 2. An toàn lao động",
        ("Công ty trang cấp đầy đủ phương tiện bảo vệ cá nhân đạt chuẩn không thu tiền."
         if free else "Công ty buộc người lao động tự mua phương tiện bảo vệ cá nhân.")
        + " Email: n2.synthetic@example.com.",
    ]:
        doc.add_paragraph(text)
    buf = io.BytesIO()
    doc.save(buf)
    seen = {}
    original = pipeline.validate_citations

    def capture(*args, **kwargs):
        seen.update(kwargs)
        return original(*args, **kwargs)

    monkeypatch.setattr(pipeline, "validate_citations", capture)
    deps = PipelineDeps(config(), RecordedWarning(app_env="dev"), InMemoryLedger(max_calls=2),
                        corpus, BaselineRetriever(corpus, allow_draft=True),
                        DataGraph(corpus, allow_draft=True), "n2-local")
    assert deps.synthetic_fixture_hashes is None
    art = asyncio.run(analyze(buf.getvalue(), "ordinary-test.docx", role, session_id="n2-local",
                             analysis_date=date(2026, 12, 8), deps=deps))
    assert seen.get("masked_clause_texts"), "ordinary path omitted the masked source map"
    assert seen.get("clause_texts") is None, "demo heuristics must stay gated"
    texts = " ".join(seen["masked_clause_texts"].values())
    assert "n2.synthetic@example.com" not in texts
    assert "n2.synthetic@example.com" not in art.masking.masked_text
    schema = json.loads((ROOT / "ai_pipeline/schemas/final_result_v1.json").read_bytes())
    Draft202012Validator(schema).validate(art.final_result)
    risk, = art.final_result["risks"]
    assert bool(risk.get("needs_review")) is free
    assert art.citation_stats.contradicted_by_clause == 0
    assert art.citation_stats.ppe_downgraded_by_clause == int(free)
    if not free:
        assert CITATION in risk["citation_ids"]
    assert Document(io.BytesIO(export_docx(build_report_model(art.final_result)))).paragraphs
    assert deps.ledger.calls == 2  # Fake provider calls; no model HTTP request.


def warning(**changes):
    return replace(RiskItemOut("cl_0001", "LEGAL_VIOLATION", ["OSH_OBLIGATION"],
                              [CITATION], "SUPPORTED", EXPLANATION), **changes)


def test_guard_keeps_independent_warning_and_multiclaim():
    corpus = load_corpus(ROOT / "data/legal_corpus_n2_review_20261208", allow_draft=True)
    eff = effective_provisions(corpus, date(2026, 12, 8))
    independent = warning(clause_id="cl_0002", risk_labels=["PAYMENT_TIMING_METHOD"],
                          citation_ids=["BLLD2019:art94:cl1"],
                          explanation="Công ty không trả lương đúng hạn.")
    multi = warning(clause_id="cl_0003", risk_labels=["OSH_OBLIGATION", "PAYMENT_TIMING_METHOD"],
                    citation_ids=[CITATION, "BLLD2019:art94:cl1"])
    items = [warning(), independent, multi]
    allowed = {x.clause_id: x.citation_ids for x in items}
    result, stats = validate_citations(items, allowed, eff, masked_clause_texts={
        x.clause_id: "Công ty trang cấp đầy đủ phương tiện bảo vệ cá nhân đạt chuẩn không thu tiền. "
        "Công ty không trả lương đúng hạn." for x in items})
    assert len(result) == 3
    assert result[0].need_review and result[0].evidence_status == "INSUFFICIENT_EVIDENCE"
    assert result[1] == independent
    assert result[2] == multi
    assert stats.contradicted_by_clause == 0
    assert stats.ppe_downgraded_by_clause == 1


def test_missing_source_keeps_legacy_behavior():
    corpus = load_corpus(ROOT / "data/legal_corpus_n2_review_20261208", allow_draft=True)
    item = warning()
    result, _ = validate_citations([item], {item.clause_id: [CITATION]},
                                   effective_provisions(corpus, date(2026, 12, 8)))
    assert result == [item]


def test_masked_source_does_not_enable_demo_suppression():
    item = warning(risk_labels=["PENALTY_DEDUCTION_DAMAGES"],
                   citation_ids=["BLLD2019:art127:cl2"])
    corpus = load_corpus(ROOT / "data/legal_corpus_n2_review_20261208", allow_draft=True)
    result, _ = validate_citations(
        [item], {item.clause_id: item.citation_ids},
        effective_provisions(corpus, date(2026, 12, 8)), masked_clause_texts={
            item.clause_id: "Khi người lao động đi muộn, công ty nhắc nhở người lao động "
            "tuân thủ giờ làm việc. Công ty không phạt tiền, không cắt lương."})
    assert result == [item]


def test_legacy_demo_ppe_guard_is_preserved():
    item = warning()
    corpus = load_corpus(ROOT / "data/legal_corpus_n2_review_20261208", allow_draft=True)
    result, stats = validate_citations(
        [item], {item.clause_id: [CITATION]},
        effective_provisions(corpus, date(2026, 12, 8)), clause_texts={
            item.clause_id: "Công ty trang cấp đầy đủ phương tiện bảo vệ cá nhân đạt chuẩn không thu tiền."})
    assert result[0].need_review
    assert stats.contradicted_by_clause == 0
    assert stats.ppe_downgraded_by_clause == 1


_FREE = "Công ty trang cấp đầy đủ phương tiện bảo vệ cá nhân đạt chuẩn không thu tiền."


@pytest.mark.parametrize("source,claim,eligible,active,reason", [
    (_FREE, EXPLANATION, True, True, "ppe"),
    (_FREE, "Cần xem xét chi phí.", True, True, "keep"),
    (_FREE + " Người lao động phải trả phí thay thế.", EXPLANATION, True, True, "keep"),
    ("Công ty thu tiền mua bảo hộ.", EXPLANATION, True, True, "keep"),
    ("", EXPLANATION, True, True, "keep"),
    (_FREE.replace("ty trang", "ty không trang"), EXPLANATION, True, True, "keep"),
    ("Nếu được đồng ý, " + _FREE, EXPLANATION, True, True, "keep"),
    (_FREE, EXPLANATION, False, True, "outside"),
    (_FREE, EXPLANATION, True, False, "expired"),
    (_FREE[:-1] + " nếu được duyệt.", EXPLANATION, True, True, "keep"),
    ("Chỉ khi có ngân sách, công ty " + _FREE[8:], EXPLANATION, True, True, "keep"),
])
def test_ppe_scope_and_rejection_order(source, claim, eligible, active, reason):
    item = warning(explanation=claim)
    rows, stats = validate_citations(
        [item], {item.clause_id: [CITATION] if eligible else []},
        {CITATION: object()} if active else {}, masked_clause_texts={item.clause_id: source},
    )
    assert stats.outside_candidate == int(reason == "outside")
    assert stats.not_effective == int(reason == "expired")
    assert stats.ppe_downgraded_by_clause == int(reason == "ppe")
    assert stats.downgraded_to_insufficient == int(reason != "keep")
    if reason == "keep":
        assert rows == [item]
    else:
        assert rows[0].need_review and not rows[0].citation_ids
        assert rows[0].evidence_status == "INSUFFICIENT_EVIDENCE"
