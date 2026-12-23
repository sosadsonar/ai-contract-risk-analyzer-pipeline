"""End-to-end verification tests for the N1-N5 synchronized 2018-2026 multi-era upgrade."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from app.ai.prompts import risk_v1 as rv
from app.legal.context_router import build_contract_context, filter_corpus_venn
from app.legal.corpus_loader import load_corpus
from app.legal.data_graph import DataGraph
from app.privacy.detector import detect
from app.privacy.pii_types import PiiType
from app.result.draft_templates import _DOC_NAMES, fallback_template
from app.result.export_docx import export_docx
from app.result.export_pdf import export_pdf
from app.result.report_model import build_report_model
from app.risk.evidence_followup import TOPICS

CORPUS_DIR = Path(__file__).resolve().parents[2] / "data" / "legal_corpus_2018_2026"


def test_n1_pii_masks_person_name_after_ben_b_without_false_positive_on_company():
    text = (
        "Bên A: Công ty TNHH Thương mại Minh Phát\n"
        "Bên B: Nguyễn Văn Hùng\n"
        "Bên B (Người lao động): Trần Thị Lan Anh\n"
        "Bên B: có quyền nghỉ hằng năm theo quy định.\n"
    )
    spans = detect(text)
    person_values = {text[s.start:s.end] for s in spans if s.type == PiiType.PERSON_NAME}
    assert "Nguyễn Văn Hùng" in person_values
    assert "Trần Thị Lan Anh" in person_values
    assert all("có quyền" not in v.lower() for v in person_values)
    assert all("công ty" not in v.lower() for v in person_values)


def test_n2_venn_keeps_normal_2026_pool_tight_and_data_graph_enforces_allowed_docs():
    corpus = load_corpus(CORPUS_DIR, allow_draft=True)
    assert len(corpus.provisions) >= 7000

    # Normal 2026 contract: bulky decrees (ND2832026, VL2025, ND374, ND158, ND39, ND356) stay out of common pool
    normal_ctx = build_contract_context(
        "HỢP ĐỒNG LAO ĐỘNG\nKý ngày 15 tháng 03 năm 2026\nMức lương 12.000.000 đồng/tháng.",
        fallback_date=date(2026, 12, 23),
    )
    normal_provs = filter_corpus_venn(corpus, normal_ctx)
    normal_docs = {p.document_id for p in normal_provs}
    assert len(normal_provs) < 950, f"Expected tight normal 2026 pool < 950, got {len(normal_provs)}"
    assert "BLLD2019" in normal_docs and "ND293_2025" in normal_docs and "BHXH2024" in normal_docs
    assert "ND2832026" not in normal_docs
    assert "VL2025" not in normal_docs
    assert "ND219_2025" not in normal_docs

    # Foreign worker + PIT contract on 2026-08-10 (after TTNCN2025 effective 2026-07-01) activates specialized scopes cleanly
    special_ctx = build_contract_context(
        "HỢP ĐỒNG LAO ĐỘNG\nKý ngày 10/08/2026\nNgười lao động nước ngoài có giấy phép lao động và khấu trừ thuế TNCN.",
        fallback_date=date(2026, 12, 23),
    )
    special_provs = filter_corpus_venn(corpus, special_ctx)
    special_docs = {p.document_id for p in special_provs}
    assert "ND219_2025" in special_docs
    assert "TTNCN2025" in special_docs
    assert "TTNCN2007" not in special_docs

    # DataGraph.neighbors strictly respects allowed_doc_ids (no Venn leakage)
    graph = DataGraph(corpus, allow_draft=True)
    only_blld = frozenset({"BLLD2019"})
    neighbors = graph.neighbors("BLLD2019:art20:cl1:ptb", as_of=date(2026, 3, 15), allowed_doc_ids=only_blld)
    assert all(n.citation_id.startswith("BLLD2019:") for n in neighbors)


def test_n3_followup_and_draft_templates_cover_all_53_docs_and_historical_eras():
    corpus = load_corpus(CORPUS_DIR, allow_draft=True)
    corpus_docs = {p.document_id for p in corpus.provisions}
    assert corpus_docs <= set(_DOC_NAMES), f"Missing docs in draft_templates._DOC_NAMES: {corpus_docs - set(_DOC_NAMES)}"

    # Evidence followup has active provisions for 2019 (BLLD2012 + BHXH2014 + ND157_2018)
    by_id = {
        p.citation_id: p
        for p in corpus.provisions
        if p.effective_from <= date(2019, 6, 1) and (p.effective_to is None or date(2019, 6, 1) <= p.effective_to)
    }
    for topic in ("CONTRACT_TERM_TYPE", "PROBATION", "WAGE_AMOUNT_COMPONENTS", "SOCIAL_INSURANCE", "DEPOSIT_DOCUMENT_HELD"):
        active_hits = [k for k in TOPICS[topic] if k in by_id]
        assert active_hits, f"Topic {topic} has no active 2019 provisions in evidence_followup.TOPICS"

    # Draft template works on historical BLLD2012 citation
    p_doc = by_id["BLLD2012:art20:cl1"]
    rec = fallback_template(
        "EMPLOYEE",
        {
            "severity": "HIGH",
            "evidence_status": "SUPPORTED",
            "risk_labels": ["DEPOSIT_DOCUMENT_HELD"],
            "risk_basis": [{"label": "DEPOSIT_DOCUMENT_HELD", "basis_type": "LEGAL_VIOLATION"}],
            "citation_ids": [p_doc.citation_id],
        },
        "Người lao động phải nộp bản chính bằng đại học cho Công ty giữ trong thời gian làm việc.",
        {
            p_doc.citation_id: {
                "citation_id": p_doc.citation_id,
                "document_name": p_doc.document_name,
                "article": p_doc.article,
                "clause": p_doc.clause,
                "content": p_doc.content,
            }
        },
    )
    assert rec is not None and rec["action"] and rec["suggested_text"]

    # Prompt build_request stays backward-compatible and accepts optional legal_context
    req_plain = rv.build_request("EMPLOYEE", [], {})
    assert "legal_context" not in req_plain
    req_ctx = rv.build_request("EMPLOYEE", [], {}, legal_context={"analysis_date": "2019-06-01", "active_scopes": ["common"]})
    assert req_ctx["legal_context"]["analysis_date"] == "2019-06-01"


def test_n4_report_model_docx_and_pdf_render_legal_context_and_milestones():
    ctx = build_contract_context(
        "HỢP ĐỒNG LAO ĐỘNG\nKý ngày 01/08/2024\nThời hạn từ ngày 01/08/2024 đến ngày 31/07/2026.\n"
        "Khấu trừ thuế thu nhập cá nhân theo quy định.",
        fallback_date=date(2026, 12, 23),
    )
    lc = ctx.to_public_dict(active_provision_count=520, total_corpus_provisions=7250, active_document_count=12)
    assert lc["analysis_date"] == "2024-08-01"
    assert lc["crossed_milestones"], "2024-2026 contract should report crossed statutory milestones"

    final_result = {
        "schema_version": "final_result_v2",
        "offset_unit": "unicode_code_point",
        "session_id": "test-multi-era",
        "role": "EMPLOYEE",
        "status": "COMPLETED",
        "analysis_date": "2024-08-01",
        "canonical_text": "Điều 1. Lương 4.000.000 đồng/tháng.",
        "clauses": [
            {
                "clause_id": "cl_0001",
                "start_char": 0,
                "end_char": 35,
                "original_text": "Điều 1. Lương 4.000.000 đồng/tháng.",
                "clause_labels": ["COMPENSATION_BENEFITS"],
            }
        ],
        "risks": [],
        "citations": [],
        "disclaimer": "Chỉ mang tính tham khảo.",
        "data_notice": "Không lưu trữ lâu dài.",
        "version_pins": {"corpus_version": "legal_corpus_2018_2026", "temperature": 0.0},
        "legal_context": lc,
    }
    model = build_report_model(final_result)
    assert model.legal_context == lc
    docx_bytes = export_docx(model)
    pdf_bytes = export_pdf(model)
    assert docx_bytes[:4] == b"PK\x03\x04"
    assert pdf_bytes[:5] == b"%PDF-"


def test_n1_n5_all_three_multi_era_demo_contracts_e2e_logic():
    from app.core.config import Settings
    from app.document.extractor import detect_kind_bytes, extract_bytes
    from app.document.scope_precheck import precheck
    from app.legal.data_graph import get_candidates
    from app.legal.ranking import CANDIDATE_FAST, RankedRetriever
    from app.privacy.masker import mask
    from app.clause.segmenter import segment

    demo_dir = Path(__file__).resolve().parents[2] / "data" / "demo_contracts_multi_era"
    files = sorted(demo_dir.glob("*.docx"))
    assert len(files) == 3

    cfg = Settings()
    corpus = load_corpus(CORPUS_DIR, allow_draft=True)
    graph = DataGraph(corpus, allow_draft=True)
    retriever = RankedRetriever(corpus, CANDIDATE_FAST, allow_draft=True)
    today = date(2026, 12, 23)

    expected_dates = {
        "01_HDLD_2019_LichSu_BLLD2012.docx": "2019-06-15",
        "02_HDLD_2024_GiaoThoi_2024_2026.docx": "2024-08-01",
        "03_HDLD_2026_ChuyenBiet_NuocNgoai_TNCN.docx": "2026-08-15",
    }

    for fp in files:
        raw = fp.read_bytes()
        ext = extract_bytes(raw, detect_kind_bytes(raw, fp.name))
        assert precheck(ext.canonical_text, cfg).accept, f"Scope precheck rejected {fp.name}"

        mk = mask(ext.canonical_text)
        for sensitive in ("Nguyễn Minh Quân", "Trần Hoàng Nam", "001090012345", "0912345678", "079095054321"):
            assert sensitive not in mk.masked_text, f"PII leaked in {fp.name}: {sensitive}"

        seg = segment(ext.canonical_text, mk.masked_text, mk.pii_spans, max_clauses=cfg.MAX_CLAUSES)
        assert len(seg.clauses) >= 6

        ctx_auto = build_contract_context(ext.canonical_text, fallback_date=today)
        provs_auto = filter_corpus_venn(corpus, ctx_auto)
        pub = ctx_auto.to_public_dict(
            corpus=corpus,
            matched_provisions=provs_auto,
            reference_date=today,
            active_provision_count=len(provs_auto),
            total_corpus_provisions=len(corpus.provisions),
            active_document_count=len({p.document_id for p in provs_auto}),
        )
        assert pub["analysis_date"] == expected_dates[fp.name]

        # Every milestone must have human-readable date & title (never raw ID == title!)
        for m in pub["crossed_milestones"]:
            assert m["date"] and len(m["date"]) == 10
            assert "Nghị định" in m["title"] or "Bộ luật" in m["title"] or "Luật" in m["title"]
            assert m["title"] != m["summary"]

        # Verify historical contracts list expired docs with current replacements + newer laws
        if fp.name.startswith("01_"):
            assert pub["is_historical_regime"] is True
            expired_ids = {d["document_id"] for d in pub["applied_documents"] if d["status"] == "EXPIRED_SINCE"}
            assert {"BLLD2012", "ND157_2018", "BHXH2014"} <= expired_ids
            blld12 = next(d for d in pub["applied_documents"] if d["document_id"] == "BLLD2012")
            assert blld12["replaced_by"]["document_id"] == "BLLD2019"
            nd157 = next(d for d in pub["applied_documents"] if d["document_id"] == "ND157_2018")
            assert nd157["replaced_by"]["document_id"] == "ND293_2025"
            assert len(pub["newer_laws_now"]) >= 4
        elif fp.name.startswith("02_"):
            assert pub["is_historical_regime"] is True
            expired_ids = {d["document_id"] for d in pub["applied_documents"] if d["status"] == "EXPIRED_SINCE"}
            assert {"ND74_2024", "BHXH2014", "ND13_2023"} <= expired_ids
            assert len(pub["crossed_milestones"]) >= 2
        elif fp.name.startswith("03_"):
            doc_ids = {d["document_id"] for d in pub["applied_documents"]}
            assert {"BLLD2019", "ND293_2025", "ND219_2025", "TTNCN2025", "CD2024", "BHYT2024"} <= doc_ids
            assert "ND152_2020" not in doc_ids
            assert "TTNCN2007" not in doc_ids

        # Retrieval at auto date vs today override strictly respects each era's documents
        allowed_auto = frozenset({p.document_id for p in provs_auto})
        cand_auto, _ = get_candidates(
            retriever, graph, seg.clauses[-2].original_text, ["COMPENSATION_BENEFITS"],
            ctx_auto.analysis_date, cfg, allowed_doc_ids=allowed_auto,
        )
        assert cand_auto and all(c.citation_id.split(":")[0] in allowed_auto for c in cand_auto)

        # Also test report export (DOCX + PDF) with full legal_context (zero "Venn" jargon!)
        fr = {
            "schema_version": "final_result_v2",
            "offset_unit": "unicode_code_point",
            "session_id": f"e2e-{fp.stem}",
            "role": "EMPLOYEE",
            "status": "COMPLETED",
            "analysis_date": pub["analysis_date"],
            "canonical_text": ext.canonical_text,
            "clauses": [
                {
                    "clause_id": c.clause_id,
                    "start_char": c.start_char,
                    "end_char": c.end_char,
                    "original_text": c.original_text,
                    "clause_labels": ["OTHER"],
                }
                for c in seg.clauses
            ],
            "risks": [],
            "citations": [],
            "disclaimer": "Chỉ mang tính tham khảo.",
            "data_notice": "Không lưu trữ lâu dài.",
            "version_pins": {"corpus_version": "legal_corpus_2018_2026", "temperature": 0.0},
            "legal_context": pub,
        }
        model = build_report_model(fr)
        docx_bytes = export_docx(model)
        pdf_bytes = export_pdf(model)
        assert docx_bytes[:4] == b"PK\x03\x04"
        assert pdf_bytes[:5] == b"%PDF-"
        from docx import Document as DocxRead
        import io
        docx_text = "\n".join(p.text for p in DocxRead(io.BytesIO(docx_bytes)).paragraphs)
        assert "Venn" not in docx_text
        assert "ND12_2022_SANCTIONS" not in docx_text
        assert "ND38_2022_MIN_WAGE" not in docx_text

