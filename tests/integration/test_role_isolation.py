"""In-process session API with synthetic DOCX and an injected runner. No model or corpus."""

import asyncio
import io
import json
import logging
import threading
import time
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from app import main
from app.core.enums import Stage
from app.pipeline import _final_result
from app.result.notices import DATA_NOTICE, DISCLAIMER
from app.session.store import utcnow
from docx import Document
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator, FormatChecker

BASE = "/api/v1/sessions"
FIRST = "7.6. Đơn vị tiếp nhận thông báo bằng văn bản. 📄"
SECOND = "9.3. Thời gian bàn giao chưa được xác định."
SCHEMA = Path(__file__).resolve().parents[2] / "ai_pipeline/schemas/final_result_v1.json"
VALIDATOR = Draft202012Validator(json.loads(SCHEMA.read_text(encoding="utf-8")), format_checker=FormatChecker())


def _docx(text):
    doc = Document()
    doc.add_paragraph(text)
    stream = io.BytesIO()
    doc.save(stream)
    return stream.getvalue()


async def _runner(session, on_stage, check_cancel):
    """Only fake extraction and analysis. Use the product's result projection."""
    text = Document(io.BytesIO(session.upload)).paragraphs[0].text
    on_stage(Stage.ASSEMBLY)
    clause = SimpleNamespace(clause_id="cl_0001", original_text=text, start_char=0, end_char=len(text))
    art = SimpleNamespace(
        extraction=SimpleNamespace(canonical_text=text, extraction_version="test"),
        segmentation=SimpleNamespace(clauses=[clause]),
        clause_output=SimpleNamespace(taxonomy_version="test", prompt_version="test"),
    )
    merged = {
        "clauses": [{
            "clause_id": clause.clause_id, "risk_labels": ["UNILATERAL_CHANGE"],
            "risk_basis": [{"label": "UNILATERAL_CHANGE", "basis_type": "AMBIGUOUS"}],
            "explanation": "Chưa xác định được phạm vi áp dụng.", "severity": None,
            "evidence_status": "INSUFFICIENT_EVIDENCE", "citation_ids": [], "needs_review": True,
        }],
        "citations": [], "risk_taxonomy_version": "test", "prompt_version": "test", "model_id": "test",
    }
    deps = SimpleNamespace(cfg=SimpleNamespace(), corpus=None, app_commit="test")
    return _final_result(art, merged, session.role, str(session.session_id),
                         date.fromisoformat(session.analysis_date), deps, {clause.clause_id: ["OTHER"]})


@pytest.fixture
def client(monkeypatch, sample_mode):
    cfg = sample_mode.model_copy(update={"OPS_DB_PATH": ":memory:", "SESSION_TTL_MINUTES": 60, "DEV_LLM_PROVIDER": "fake"})
    monkeypatch.setattr(main, "settings", cfg)
    monkeypatch.setattr(main, "build_runner", lambda *args: _runner)
    with TestClient(main.app) as client:
        assert client.app.state.pipeline_enabled
        yield client


def _upload(client, data, role="EMPLOYEE", name="du-thao.docx"):
    return client.post(BASE, data={"role": role}, files={"file": (name, data)})


def _wait(client, sid):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        status = client.get(f"{BASE}/{sid}/status").json()
        if status["status"] in ("COMPLETED", "FAILED", "REJECTED"):
            return status
        time.sleep(0.01)
    pytest.fail("Session did not reach terminal status")


def _assert_gone(client, sid):
    assert client.get(f"{BASE}/{sid}/status").json()["status"] == "EXPIRED"
    for suffix in ("result", "export?format=docx"):
        assert client.get(f"{BASE}/{sid}/{suffix}").status_code == 410


@pytest.mark.parametrize(("enabled", "configured", "expected"), [
    (False, "gemini", "sample"),
    (True, "fake", "fake"),
    (True, "local", "local"),
    (True, "gemini", "gemini"),
])
def test_runtime_info_reports_only_active_mode_and_ttl(monkeypatch, sample_mode, enabled, configured, expected):
    cfg = sample_mode.model_copy(update={
        "OPS_DB_PATH": ":memory:", "SESSION_TTL_MINUTES": 37, "DEV_LLM_PROVIDER": configured,
        "GEMINI_API_KEY": "synthetic-key", "RATE_LIMIT_HMAC_SALT": "synthetic-salt",
    })
    monkeypatch.setattr(main, "settings", cfg)
    monkeypatch.setattr(main, "build_runner", lambda *args: _runner if enabled else None)
    with TestClient(main.app) as api:
        response = api.get("/api/v1/runtime-info")
        assert response.status_code == 200
        assert response.json() == {"mode": expected, "ttl_minutes": 37}
        assert api.post("/api/v1/runtime-info").status_code == 405
        assert not api.app.state.store.sessions and api.app.state.lease.holder() is None


def test_report_timestamp_is_session_completion_and_does_not_change_result_schema(client, monkeypatch):
    completion = utcnow() - timedelta(minutes=3)
    monkeypatch.setattr("app.session.store.utcnow", lambda: completion - timedelta(seconds=5))
    monkeypatch.setattr("app.session.orchestrator.utcnow", lambda: completion)
    sid = _upload(client, _docx(FIRST)).json()["session_id"]
    status = _wait(client, sid)
    assert status["status"] == "COMPLETED"
    assert status["updated_at"] == completion.isoformat().replace("+00:00", "Z")
    result = client.get(f"{BASE}/{sid}/result").json()
    VALIDATOR.validate(result)
    report = client.get(f"{BASE}/{sid}/export?format=docx")
    paragraphs = [p.text for p in Document(io.BytesIO(report.content)).paragraphs]
    assert f"Hoàn tất phân tích: {completion:%H:%M:%S %d/%m/%Y} UTC" in paragraphs
    assert f"Ngày phân tích: {result['analysis_date']}" in paragraphs


def test_same_name_renamed_upload_and_switch_get_separate_results_and_reports(client, caplog):
    caplog.set_level(logging.INFO)
    first, second = _docx(FIRST), _docx(SECOND)
    ids = set()
    for data, name, role, current, absent in [
        (first, "du-thao.docx", "EMPLOYEE", FIRST, SECOND),
        (second, "du-thao.docx", "EMPLOYER", SECOND, FIRST),
        (second, "ban-khac.docx", "EMPLOYEE", SECOND, FIRST),
    ]:
        response = _upload(client, data, role, name)
        assert response.status_code == 201
        sid = response.json()["session_id"]
        assert sid not in ids
        ids.add(sid)
        assert _wait(client, sid)["status"] == "COMPLETED"
        result = client.get(f"{BASE}/{sid}/result").json()
        VALIDATOR.validate(result)
        assert (result["session_id"], result["role"], result["schema_version"]) == (sid, role, "final_result_v1")
        assert result["canonical_text"] == current
        assert result["risks"][0]["needs_review"] is True
        assert (result["disclaimer"], result["data_notice"]) == (DISCLAIMER, DATA_NOTICE)
        report = client.get(f"{BASE}/{sid}/export?format=docx&filter=HIGH")
        assert report.status_code == 200
        text = "\n".join(p.text for p in Document(io.BytesIO(report.content)).paragraphs)
        role_label = "Người lao động" if role == "EMPLOYEE" else "Người sử dụng lao động"
        assert f"Vai trò phân tích: {role_label}" in text and current in text and absent not in text
        assert "Cần xem xét: 1" in text and "Mức độ:" not in text
        assert DISCLAIMER in text and DATA_NOTICE in text
        assert "máy chủ" in text and "60 phút không hoạt động" in text and "giả lập" in text
        if current == FIRST:
            assert client.delete(f"{BASE}/{sid}").status_code == 200
            _assert_gone(client, sid)
    assert all(value not in caplog.text for value in (FIRST, SECOND, "du-thao.docx", "ban-khac.docx"))


@pytest.mark.parametrize("role", ["", "UNKNOWN"])
def test_invalid_role_never_allocates_a_session(client, role):
    response = _upload(client, _docx(FIRST), role)
    assert response.status_code == 400 and response.json()["error"]["code"] == "ROLE_REQUIRED"
    assert not client.app.state.store.sessions and client.app.state.lease.holder() is None


@pytest.mark.parametrize(("field", "wrong"), [
    ("role", "EMPLOYER"), ("session_id", str(uuid4())), ("schema_version", "unexpected"), ("status", "FAILED"),
])
def test_orchestrator_rejects_mismatched_result_before_publication(client, field, wrong):
    async def mismatched(*args):
        return {**await _runner(*args), field: wrong}

    client.app.state.orchestrator.runner = mismatched
    sid = _upload(client, _docx(FIRST)).json()["session_id"]
    status = _wait(client, sid)
    assert status["status"] == "FAILED" and status["error_code"] == "INTERNAL_ERROR"
    assert client.app.state.store.get(UUID(sid)).result is None
    for suffix in ("result", "export?format=docx"):
        assert client.get(f"{BASE}/{sid}/{suffix}").status_code == 409


def test_failed_switch_keeps_previous_role_until_ttl_and_clears_upload_on_delete(client):
    state = client.app.state
    data = _docx(FIRST)
    old = _upload(client, data).json()["session_id"]
    assert _wait(client, old)["status"] == "COMPLETED"

    async def failed(session, on_stage, check_cancel):
        on_stage(Stage.RISK_ANALYSIS)
        session.resume = object()
        raise RuntimeError("synthetic failure")

    state.orchestrator.runner = failed
    new = _upload(client, data, "EMPLOYER").json()["session_id"]
    assert _wait(client, new)["status"] == "FAILED"
    pending = state.store.get(UUID(new))
    assert pending.upload and pending.resume
    assert client.delete(f"{BASE}/{new}").status_code == 200
    assert pending.upload is pending.display_name is pending.resume is pending.result is None
    _assert_gone(client, new)
    assert client.get(f"{BASE}/{old}/result").json()["role"] == "EMPLOYEE"
    previous = state.store.get(UUID(old))
    previous.last_activity_at = utcnow() - timedelta(minutes=59)
    before = previous.last_activity_at
    assert client.get(f"{BASE}/{old}/status").json()["status"] == "COMPLETED"
    assert previous.last_activity_at == before
    state.cleanup.run_once(before + timedelta(minutes=60))
    assert previous.upload is previous.display_name is previous.resume is previous.result is None
    _assert_gone(client, old)


def test_busy_switch_and_late_result_after_delete(client):
    entered, finished = threading.Event(), threading.Event()

    async def delayed(session, on_stage, check_cancel):
        result = await _runner(session, on_stage, check_cancel)
        entered.set()
        try:
            await asyncio.sleep(5)
        except asyncio.CancelledError:
            # Simulate the runner preparing an AI retry after the session was already removed.
            session.resume = object()
            finished.set()
        return result

    state = client.app.state
    state.orchestrator.runner = delayed
    data = _docx(SECOND)
    sid = _upload(client, data).json()["session_id"]
    assert entered.wait(3)
    busy = _upload(client, data, "EMPLOYER")
    assert busy.status_code == 409 and busy.json()["error"]["code"] == "SYSTEM_BUSY"
    assert len(state.store.sessions) == 1
    pending = state.store.get(UUID(sid))
    assert client.get(f"{BASE}/{sid}/result").status_code == 409
    assert client.delete(f"{BASE}/{sid}").status_code == 200
    assert finished.wait(3)
    assert state.lease.holder() is None and not state.store.sessions
    _assert_gone(client, sid)
    assert pending.upload is pending.resume is pending.result is pending.display_name is None
