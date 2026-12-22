"""Unit tests for opt-in PDF report export (ReportModel -> Unicode Vietnamese PDF)."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

import fitz
from fastapi.testclient import TestClient

from app import main
from app.result.export_pdf import PDF_MEDIA_TYPE, export_pdf
from app.result.report_model import build_report_model

FIXTURE = Path(__file__).resolve().parents[2] / "backend/app/session/fixtures/mock_final_result_v1.json"


def test_export_pdf_renders_vietnamese_unicode_and_mandatory_notices():
    raw = json.loads(FIXTURE.read_text(encoding="utf-8"))
    model = build_report_model(raw)
    pdf_bytes = export_pdf(
        model,
        processing_notice="Xử lý trong RAM, tự xóa sau 60 phút.",
        completed_at=datetime(2026, 12, 22, 10, 0, 0, tzinfo=timezone.utc),
    )
    assert pdf_bytes.startswith(b"%PDF-")
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        assert doc.page_count >= 1
        full_text = " ".join("\n".join(page.get_text("text") for page in doc).split())
    finally:
        doc.close()
    assert model.title in full_text
    assert model.disclaimer[:40] in full_text
    assert model.data_notice[:40] in full_text
    assert " ".join(raw["risks"][0]["explanation"].split())[:35] in full_text


def test_export_pdf_route_respects_feature_flag(monkeypatch):
    cfg_on = main.settings.model_copy(update={"OPS_DB_PATH": ":memory:", "PDF_EXPORT_ENABLED": True})
    monkeypatch.setattr(main, "settings", cfg_on)
    monkeypatch.setattr(main, "build_runner", lambda *args: None)
    with TestClient(main.app) as client:
        r = client.post(
            "/api/v1/sessions",
            data={"role": "EMPLOYEE"},
            files={"file": ("sample.pdf", b"%PDF-1.4\n%test", "application/pdf")},
        )
        assert r.status_code == 201
        sid = r.json()["session_id"]
        for _ in range(80):
            if client.get(f"/api/v1/sessions/{sid}/status").json()["status"] == "COMPLETED":
                break
            time.sleep(0.05)
        resp = client.get(f"/api/v1/sessions/{sid}/export?format=pdf")
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith(PDF_MEDIA_TYPE)
        assert resp.content.startswith(b"%PDF-")
        client.delete(f"/api/v1/sessions/{sid}")
