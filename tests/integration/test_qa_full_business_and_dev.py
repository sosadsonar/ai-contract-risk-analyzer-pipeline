"""Comprehensive QA (Business) + Dev (API/Security/Edge-cases) test suite for upgraded ACRA."""

from __future__ import annotations

import io
import time
from datetime import date
from pathlib import Path

from docx import Document
from fastapi.testclient import TestClient

from app import main
from app.core.config import Settings
from app.core.enums import Stage
from app.document.extractor import detect_kind_bytes, extract_bytes
from app.document.scope_precheck import precheck
from app.legal.context_router import build_contract_context, filter_corpus_venn
from app.legal.corpus_loader import load_corpus
from app.legal.temporal import extract_contract_temporal_context
from app.privacy.masker import mask

ROOT = Path(__file__).resolve().parents[2]
CORPUS_DIR = ROOT / "data" / "legal_corpus_2018_2026"
DEMO_DIR = ROOT / "data" / "demo_contracts_multi_era"


def _make_docx(lines: list[str]) -> bytes:
    doc = Document()
    for line in lines:
        doc.add_paragraph(line)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_qa_relevance_filter_shows_only_contract_specific_changes():
    corpus = load_corpus(CORPUS_DIR, allow_draft=True)
    today = date(2026, 12, 23)

    # 1. 2019 contract (no foreign worker, no PIT, no administrative sanctions)
    raw_19 = (DEMO_DIR / "01_HDLD_2019_LichSu_BLLD2012.docx").read_bytes()
    txt_19 = extract_bytes(raw_19, detect_kind_bytes(raw_19, "01.docx")).canonical_text
    ctx_19 = build_contract_context(txt_19, fallback_date=today)
    provs_19 = filter_corpus_venn(corpus, ctx_19)
    pub_19 = ctx_19.to_public_dict(corpus=corpus, matched_provisions=provs_19, reference_date=today)

    doc_ids_19 = {d["document_id"] for d in pub_19["applied_documents"]}
    assert {"BLLD2012", "ND157_2018", "BHXH2014"} <= doc_ids_19
    assert len(doc_ids_19) <= 6, f"Too many noisy docs shown for 2019 contract: {doc_ids_19}"
    assert "ND05_2015" not in doc_ids_19 and "ND148_2018" not in doc_ids_19
    ms_titles_19 = " | ".join(m["title"] for m in pub_19["crossed_milestones"])
    assert "28/2020" not in ms_titles_19, "Irrelevant sanctions decree leaked into 2019 contract milestones"
    assert "90/2019" in ms_titles_19 and "Bộ luật Lao động 2019" in ms_titles_19
    newer_titles_19 = " | ".join(n["title"] for n in pub_19["newer_laws_now"])
    assert "dữ liệu cá nhân" in newer_titles_19.lower()
    assert "293/2025" in newer_titles_19
    assert "theo giờ" not in newer_titles_19.lower(), "Irrelevant hourly wage note leaked into monthly contract"

    # 2. 2024 transition contract
    raw_24 = (DEMO_DIR / "02_HDLD_2024_GiaoThoi_2024_2026.docx").read_bytes()
    txt_24 = extract_bytes(raw_24, detect_kind_bytes(raw_24, "02.docx")).canonical_text
    ctx_24 = build_contract_context(txt_24, fallback_date=today)
    provs_24 = filter_corpus_venn(corpus, ctx_24)
    pub_24 = ctx_24.to_public_dict(corpus=corpus, matched_provisions=provs_24, reference_date=today)
    ms_titles_24 = " | ".join(m["title"] for m in pub_24["crossed_milestones"])
    assert "BHXH 2024" in ms_titles_24
    assert "293/2025" in ms_titles_24
    assert "219/2025" not in ms_titles_24 and "Thuế" not in ms_titles_24

    # 3. 2026 specialized foreign + PIT contract
    raw_26 = (DEMO_DIR / "03_HDLD_2026_ChuyenBiet_NuocNgoai_TNCN.docx").read_bytes()
    txt_26 = extract_bytes(raw_26, detect_kind_bytes(raw_26, "03.docx")).canonical_text
    ctx_26 = build_contract_context(txt_26, fallback_date=today)
    provs_26 = filter_corpus_venn(corpus, ctx_26)
    pub_26 = ctx_26.to_public_dict(corpus=corpus, matched_provisions=provs_26, reference_date=today)
    expired_26 = [d for d in pub_26["applied_documents"] if d["status"] == "EXPIRED_SINCE"]
    assert not expired_26, f"2026 contract should not list expired documents: {expired_26}"
    doc_ids_26 = {d["document_id"] for d in pub_26["applied_documents"]}
    assert {"BLLD2019", "ND293_2025", "ND219_2025", "TTNCN2025", "CD2024", "BHYT2024"} <= doc_ids_26


def test_qa_temporal_edge_cases_and_scope_rejection():
    cfg = Settings()
    today = date(2026, 12, 23)

    # Invalid calendar dates never crash
    bad = extract_contract_temporal_context(
        "HỢP ĐỒNG LAO ĐỘNG\nKý ngày 31/02/2024\nTừ ngày 31/02/2024 đến 99/99/2026",
        fallback_date=today,
    )
    assert bad.resolved_analysis_date == today
    assert bad.resolution_source == "FALLBACK_TODAY"

    # Manual override takes precedence cleanly
    over = extract_contract_temporal_context(
        "HỢP ĐỒNG LAO ĐỘNG\nKý ngày 15/06/2019",
        fallback_date=today,
        override_date=date(2026, 12, 23),
    )
    assert over.resolved_analysis_date == date(2026, 12, 23)
    assert over.resolution_source == "OVERRIDE"

    # Non-labor contracts rejected cleanly
    for bad_text in (
        "HỢP ĐỒNG THUÊ NHÀ\nBên cho thuê và bên thuê nhà thỏa thuận giá thuê 10 triệu/tháng.",
        "HỢP ĐỒNG DỊCH VỤ\nBên A thuê Bên B thiết kế website trọn gói 30 triệu đồng.",
        "PHỤ LỤC HỢP ĐỒNG\nĐiều chỉnh lương cơ bản.",
        "THƯ MỜI NHẬN VIỆC\nChúc mừng bạn đã trúng tuyển vị trí kỹ sư phần mềm.",
    ):
        assert not precheck(bad_text, cfg).accept, f"Should reject non-labor doc: {bad_text[:30]}"


def test_qa_pii_masks_sensitive_data_while_preserving_legal_numbers():
    text = (
        "Hà Nội, ngày 15 tháng 06 năm 2019\n"
        "Bên B: Nguyễn Văn Bình\n"
        "CCCD: 001090088899 — Điện thoại: 0912345678 — Email: binh.nv@example.com\n"
        "Điều 2. Thử việc 120 ngày, hưởng 85% mức lương 4.300.000 đồng/tháng.\n"
        "Điều 3. Thời giờ làm việc 08 giờ/ngày và 48 giờ/tuần.\n"
    )
    masked = mask(text).masked_text
    for secret in ("Nguyễn Văn Bình", "001090088899", "0912345678", "binh.nv@example.com"):
        assert secret not in masked
    for keep in ("15 tháng 06 năm 2019", "120 ngày", "85%", "4.300.000 đồng/tháng", "08 giờ/ngày", "48 giờ/tuần"):
        assert keep in masked


def test_dev_api_upload_date_override_validation_and_session_cleanup(monkeypatch, sample_mode):
    seen_override = []

    async def fake_runner(session, on_stage, check_cancel):
        seen_override.append(session.analysis_date_override)
        on_stage(Stage.ASSEMBLY)
        return {
            "schema_version": "final_result_v1",
            "offset_unit": "unicode_code_point",
            "session_id": str(session.session_id),
            "role": session.role.value,
            "status": "COMPLETED",
            "analysis_date": (session.analysis_date_override or date.fromisoformat(session.analysis_date)).isoformat(),
            "canonical_text": "Điều 1. Lương 5.000.000 đồng/tháng.",
            "clauses": [
                {
                    "clause_id": "cl_0001",
                    "start_char": 0,
                    "end_char": 35,
                    "original_text": "Điều 1. Lương 5.000.000 đồng/tháng.",
                    "clause_labels": ["COMPENSATION_BENEFITS"],
                }
            ],
            "risks": [],
            "citations": [],
            "disclaimer": "Chỉ mang tính tham khảo.",
            "data_notice": "Không lưu dữ liệu.",
            "version_pins": {
                "extraction_version": "t", "clause_taxonomy_version": "t", "risk_taxonomy_version": "t",
                "severity_rubric_version": "t", "corpus_version": "t", "data_graph_version": "t",
                "clause_prompt_version": "t", "risk_prompt_version": "t", "model_id": "t",
                "temperature": 0.0, "app_commit": "t",
            },
        }

    cfg = sample_mode.model_copy(update={
        "OPS_DB_PATH": ":memory:", "SESSION_TTL_MINUTES": 60,
        "DEV_LLM_PROVIDER": "fake", "PDF_EXPORT_ENABLED": True,
    })
    monkeypatch.setattr(main, "settings", cfg)
    monkeypatch.setattr(main, "build_runner", lambda *args: fake_runner)

    docx_bytes = _make_docx(["HỢP ĐỒNG LAO ĐỘNG", "Điều 1. Lương 5.000.000 đồng/tháng."])

    with TestClient(main.app) as client:
        # 1. Missing role -> 400 ROLE_REQUIRED
        r_bad_role = client.post("/api/v1/sessions", files={"file": ("hd.docx", docx_bytes)})
        assert r_bad_role.status_code == 400
        assert r_bad_role.json()["error"]["code"] == "ROLE_REQUIRED"

        # 2. Fake .docx with bad magic bytes -> REJECTED UNSUPPORTED_FILE_TYPE
        r_bad_sig = client.post("/api/v1/sessions", data={"role": "EMPLOYEE"}, files={"file": ("hd.docx", b"not-a-zip")})
        assert r_bad_sig.status_code == 201
        sid_bad = r_bad_sig.json()["session_id"]
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            st = client.get(f"/api/v1/sessions/{sid_bad}/status").json()
            if st["status"] in ("REJECTED", "FAILED", "COMPLETED"):
                break
            time.sleep(0.01)
        assert st["status"] == "REJECTED"
        assert st["error_code"] == "UNSUPPORTED_FILE_TYPE"
        client.delete(f"/api/v1/sessions/{sid_bad}")

        # 3. Valid upload WITH explicit analysis_date override -> completes, exports DOCX & PDF, then DELETE -> 410 Gone
        r_ok = client.post(
            "/api/v1/sessions",
            data={"role": "EMPLOYEE", "analysis_date": "2026-12-23"},
            files={"file": ("hd.docx", docx_bytes)},
        )
        assert r_ok.status_code == 201
        sid = r_ok.json()["session_id"]
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            st = client.get(f"/api/v1/sessions/{sid}/status").json()
            if st["status"] in ("COMPLETED", "FAILED", "REJECTED"):
                break
            time.sleep(0.01)
        assert st["status"] == "COMPLETED"
        assert seen_override[-1] == date(2026, 12, 23)

        res = client.get(f"/api/v1/sessions/{sid}/result?view=draft")
        assert res.status_code == 200
        assert res.json()["analysis_date"] == "2026-12-23"

        r_docx = client.get(f"/api/v1/sessions/{sid}/export?format=docx&view=draft")
        assert r_docx.status_code == 200 and r_docx.content[:4] == b"PK\x03\x04"

        r_pdf = client.get(f"/api/v1/sessions/{sid}/export?format=pdf&view=draft")
        assert r_pdf.status_code == 200 and r_pdf.content[:5] == b"%PDF-"

        r_del = client.delete(f"/api/v1/sessions/{sid}")
        assert r_del.status_code == 200 and r_del.json()["status"] == "EXPIRED"

        assert client.get(f"/api/v1/sessions/{sid}/result").status_code == 410
        assert client.get(f"/api/v1/sessions/{sid}/export?format=docx").status_code == 410
