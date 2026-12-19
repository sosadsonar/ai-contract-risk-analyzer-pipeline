"""CI-safe integration tests for MS-3 dual-role demo rehearsal, INV-09/10/12, DOCX XML, and backup artifacts."""

from __future__ import annotations

import io
import json
import time
import zipfile
from pathlib import Path

import app.main as main_mod
from app.core.config import Settings
from app.result.notices import DATA_NOTICE, DISCLAIMER
from docx import Document
from fastapi.testclient import TestClient

from scripts.rehearse_ms3_e2e_demo import (
    ARCHIVED_OUT_DIR,
    SYNTHETIC_NON_BMP_LINES,
    SYNTHETIC_REJECTED_LINES,
    inspect_docx_xml,
    inspect_sqlite_no_content,
)

PNG_SIG = b"\x89PNG\r\n\x1a\n"


def _docx_bytes(lines: list[str]) -> bytes:
    doc = Document()
    for line in lines:
        doc.add_paragraph(line)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _poll_until_terminal(client: TestClient, session_id: str, timeout_s: float = 10.0) -> dict:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        resp = client.get(f"/api/v1/sessions/{session_id}/status")
        assert resp.status_code == 200
        body = resp.json()
        if body["status"] in ("COMPLETED", "REJECTED", "FAILED", "EXPIRED"):
            return body
        time.sleep(0.05)
    raise AssertionError(f"Session {session_id} did not reach terminal status within {timeout_s}s")


def test_ms3_dual_role_api_e2e_inv12_docx_and_no_persistence(tmp_path: Path, monkeypatch) -> None:
    ops_db = tmp_path / "ops_ms3.sqlite3"
    cfg = Settings(
        _env_file=None,
        APP_ENV="dev",
        DEV_LLM_PROVIDER="fake",
        OPS_DB_PATH=str(ops_db),
        LEGAL_CORPUS_DIR="data/legal_corpus",
        RATE_LIMIT_UPLOADS=50,
    )
    monkeypatch.setattr(main_mod, "settings", cfg)

    contract_bytes = _docx_bytes(SYNTHETIC_NON_BMP_LINES)
    rejected_bytes = _docx_bytes(SYNTHETIC_REJECTED_LINES)

    with TestClient(main_mod.app) as client:
        for role in ("EMPLOYEE", "EMPLOYER"):
            create = client.post(
                "/api/v1/sessions",
                data={"role": role},
                files={"file": ("ms3_non_bmp.docx", contract_bytes)},
            )
            assert create.status_code == 201
            sid = create.json()["session_id"]
            terminal = _poll_until_terminal(client, sid)
            assert terminal["status"] == "COMPLETED"

            result_resp = client.get(f"/api/v1/sessions/{sid}/result")
            assert result_resp.status_code == 200
            result = result_resp.json()
            canonical = result["canonical_text"]
            assert any(ord(ch) > 0xFFFF for ch in canonical)
            for cl in result["clauses"]:
                assert canonical[cl["start_char"]:cl["end_char"]] == cl["original_text"]

            export_resp = client.get(f"/api/v1/sessions/{sid}/export?format=docx")
            assert export_resp.status_code == 200
            docx_file = tmp_path / f"export_{role.lower()}.docx"
            docx_file.write_bytes(export_resp.content)
            xml_check = inspect_docx_xml(docx_file, role)
            other = "EMPLOYER" if role == "EMPLOYEE" else "EMPLOYEE"
            assert not inspect_docx_xml(docx_file, other)["all_passed"]
            assert xml_check["all_passed"] is True
            with zipfile.ZipFile(docx_file, "r") as zf:
                xml = zf.read("word/document.xml").decode("utf-8")
                assert DISCLAIMER[:40] in xml
                assert DATA_NOTICE[:40] in xml

            end_resp = client.delete(f"/api/v1/sessions/{sid}")
            assert end_resp.status_code == 200
            after_end = client.get(f"/api/v1/sessions/{sid}/result")
            assert after_end.status_code in (404, 410)

        # Out-of-scope job offer letter must be REJECTED (NOT_LABOR_CONTRACT)
        rej = client.post(
            "/api/v1/sessions",
            data={"role": "EMPLOYEE"},
            files={"file": ("offer.docx", rejected_bytes)},
        )
        assert rej.status_code == 201
        rej_status = _poll_until_terminal(client, rej.json()["session_id"])
        assert rej_status["status"] == "REJECTED"
        assert rej_status["error_code"] == "NOT_LABOR_CONTRACT"

    sqlite_check = inspect_sqlite_no_content(
        ops_db,
        ["Trần Thị Minh", "0987654321", "giữ bản chính văn bằng", "ms3_non_bmp.docx", "Ánh Dương"],
    )
    assert sqlite_check["clean"] is True


def test_ms3_backup_rehearsal_receipt_and_screenshots_exist() -> None:
    receipt_path = ARCHIVED_OUT_DIR / "rehearsal_receipt.json"
    assert receipt_path.is_file()
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    assert receipt["all_checks_passed"] is True
    assert receipt["held_out_t1_t2_opened"] is False
    assert receipt["live_paid_llm_called"] is False
    assert receipt["browser"]["employee"]["inv12_dom_exact_match"] is True
    assert receipt["browser"]["employer"]["inv12_dom_exact_match"] is True
    assert receipt["browser"]["rejected"]["retry_button_count"] == 0
    assert receipt["docx_export_verification"]["all_passed"] is True
    assert receipt["inv09_inv10_no_persistence"]["sqlite_scan"]["clean"] is True
    for png_name in ("employee_result.png", "employer_result.png", "rejected_scope.png"):
        png_path = ARCHIVED_OUT_DIR / png_name
        assert png_path.is_file()
        assert png_path.read_bytes()[:8] == PNG_SIG
