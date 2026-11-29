"""TDD §19.3 API/state tests: rate/quota admission, concurrent HTTP Create, export TTL, mid-flight End."""

import asyncio
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
from uuid import UUID

import pytest
from app import main as app_main
from app.ai.dev_fake_client import DevFakeClient
from app.ai.provider import InMemoryLedger
from app.core.enums import SessionStatus, Stage
from app.pipeline import PipelineDeps
from app.session.orchestrator import make_pipeline_runner
from app.session.store import utcnow
from fastapi.testclient import TestClient

from tests.integration.test_pipeline_e2e import cfg, docx_bytes

BASE = "/api/v1/sessions"
PDF = b"%PDF-1.4\n%%EOF\n"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
STATE_CASES = json.loads(
    (Path(__file__).resolve().parents[1] / "fixtures/api/state_cases.json").read_text(encoding="utf-8")
)


def _create(client: TestClient, *, role: str | None = "EMPLOYEE", data: bytes = PDF, name: str = "sample.pdf"):
    form = {"role": role} if role is not None else {}
    return client.post(BASE, data=form, files={"file": (name, data)})


def _wait_status(client: TestClient, sid: str, targets=("COMPLETED", "FAILED", "REJECTED"), timeout_s: float = 10.0):
    deadline = time.monotonic() + timeout_s
    while True:
        body = client.get(f"{BASE}/{sid}/status").json()
        if body.get("status") in targets:
            return body
        assert time.monotonic() < deadline, f"Timed out waiting for {targets}; last={body}"
        time.sleep(0.02)


def _isolated_sample_settings(monkeypatch, tmp_path: Path, **overrides):
    base = app_main.settings.model_copy(update={
        "APP_ENV": "dev",
        "DEV_LLM_PROVIDER": "gemini",
        "GEMINI_API_KEY": None,
        "GEMINI_MODEL_ID": None,
        "OPS_DB_PATH": str(tmp_path / "ops_tdd193.sqlite3"),
        "RATE_LIMIT_HMAC_SALT": "tdd193-test-salt",
        "RATE_LIMIT_UPLOADS": 5,
        "DAILY_LLM_CALL_QUOTA": None,
        "SESSION_CALL_RESERVE": None,
        **overrides,
    })
    monkeypatch.setattr(app_main, "settings", base)
    return base


def test_state_cases_fixture_covers_tdd193_matrix():
    case_ids = {case["id"] for case in STATE_CASES["cases"]}
    required = {
        "pre_admission_role_required",
        "pre_admission_rate_limited",
        "pre_admission_quota_exceeded",
        "pre_admission_system_busy",
        "rejected_retry_invalid_state",
        "failed_local_retry_validating",
        "failed_processing_retry_processing",
        "failed_retry_limit_exceeded",
        "end_session_idempotent",
        "expired_tombstone_result_gone",
    }
    assert required <= case_ids


def test_rate_limited_pre_admission_creates_no_session_and_holds_no_lease(monkeypatch, tmp_path):
    _isolated_sample_settings(monkeypatch, tmp_path, RATE_LIMIT_UPLOADS=2)
    with TestClient(app_main.app) as client:
        for _ in range(2):
            created = _create(client)
            assert created.status_code == 201
            sid = created.json()["session_id"]
            _wait_status(client, sid)
            assert client.delete(f"{BASE}/{sid}").status_code == 200

        blocked = _create(client)
        assert blocked.status_code == 429
        assert blocked.json()["error"]["code"] == "RATE_LIMITED"
        assert len(app_main.app.state.store.sessions) == 0
        assert app_main.app.state.lease.holder() is None


def test_quota_exceeded_pre_admission_creates_no_session_and_respects_gate_order(monkeypatch, tmp_path):
    _isolated_sample_settings(
        monkeypatch,
        tmp_path,
        RATE_LIMIT_UPLOADS=5,
        DAILY_LLM_CALL_QUOTA=50,
        SESSION_CALL_RESERVE=40,
    )
    with TestClient(app_main.app) as client:
        # Consume 11 calls so remaining = 39 < reserve (40).
        for _ in range(11):
            app_main.app.state.quota.before_call()
            app_main.app.state.quota.after_call(0, 0, 0.0)

        # Gate 1 (ROLE_REQUIRED) must fire before quota.
        missing_role = _create(client, role=None)
        assert missing_role.status_code == 400
        assert missing_role.json()["error"]["code"] == "ROLE_REQUIRED"

        # Gate 3 (QUOTA_EXCEEDED) must fire before lease acquisition and create no session.
        denied = _create(client)
        assert denied.status_code == 429
        assert denied.json()["error"]["code"] == "QUOTA_EXCEEDED"
        assert len(app_main.app.state.store.sessions) == 0
        assert app_main.app.state.lease.holder() is None


def test_two_concurrent_http_creates_only_one_acquires_lease(monkeypatch, tmp_path):
    _isolated_sample_settings(monkeypatch, tmp_path, RATE_LIMIT_UPLOADS=10)
    with TestClient(app_main.app) as client:
        release = threading.Event()
        original_run = app_main.app.state.orchestrator.run

        async def slow_run(session, error_code=None):
            await asyncio.to_thread(release.wait, 5)
            await original_run(session, error_code)

        monkeypatch.setattr(app_main.app.state.orchestrator, "run", slow_run)
        barrier = threading.Barrier(2)

        def post_create():
            barrier.wait(timeout=5)
            return client.post(BASE, data={"role": "EMPLOYEE"}, files={"file": ("concurrent.pdf", PDF)})

        try:
            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = [pool.submit(post_create) for _ in range(2)]
                responses = [future.result(timeout=10) for future in futures]

            statuses = sorted(response.status_code for response in responses)
            assert statuses == [201, 409]
            busy = next(r for r in responses if r.status_code == 409)
            assert busy.json()["error"]["code"] == "SYSTEM_BUSY"
            assert len(app_main.app.state.store.sessions) == 1
        finally:
            release.set()


def test_export_extends_ttl_while_status_polling_does_not(monkeypatch, tmp_path):
    _isolated_sample_settings(monkeypatch, tmp_path)
    with TestClient(app_main.app) as client:
        sid = _create(client).json()["session_id"]
        _wait_status(client, sid)
        session = app_main.app.state.store.get(UUID(sid))
        assert session is not None
        session.last_activity_at = utcnow() - timedelta(minutes=59)
        before = session.last_activity_at

        assert client.get(f"{BASE}/{sid}/status").status_code == 200
        assert session.last_activity_at == before

        exported = client.get(f"{BASE}/{sid}/export?format=docx")
        assert exported.status_code == 200
        assert session.last_activity_at > before


def test_end_session_mid_pipeline_cancels_and_ignores_late_provider_callback(monkeypatch, tmp_path):
    _isolated_sample_settings(monkeypatch, tmp_path)
    entered = threading.Event()
    allow_finish = threading.Event()

    class BlockingProvider:
        def __init__(self):
            self.inner = DevFakeClient(app_env="dev")

        async def generate_structured(self, *, model_id, messages, response_schema, timeout_s):
            entered.set()
            await asyncio.to_thread(allow_finish.wait, 5)
            return await self.inner.generate_structured(
                model_id=model_id,
                messages=messages,
                response_schema=response_schema,
                timeout_s=timeout_s,
            )

    with TestClient(app_main.app) as client:
        legal = app_main.load_legal(app_main.settings.model_copy(update={"APP_ENV": "dev"}))
        provider = BlockingProvider()
        runner = make_pipeline_runner(lambda s: PipelineDeps(cfg(), provider, InMemoryLedger(), *legal, "end-race"))
        client.app.state.orchestrator.runner = runner
        client.app.state.pipeline_enabled = True

        created = client.post(BASE, data={"role": "EMPLOYEE"}, files={"file": ("hd.docx", docx_bytes(), DOCX)})
        assert created.status_code == 201
        sid = created.json()["session_id"]
        assert entered.wait(timeout=5), "Pipeline never reached LLM stage"

        # End session while LLM call is in-flight; must release lease and mark EXPIRED.
        ended = client.delete(f"{BASE}/{sid}")
        assert ended.status_code == 200
        assert ended.json()["status"] == "EXPIRED"
        assert client.app.state.lease.holder() is None

        # Let the blocked provider call return; session must stay EXPIRED and not resurrect.
        allow_finish.set()
        time.sleep(0.15)
        assert client.app.state.store.get(UUID(sid)) is None
        assert client.get(f"{BASE}/{sid}/status").json()["status"] == "EXPIRED"
        assert client.get(f"{BASE}/{sid}/result").status_code == 410
        # Idempotent DELETE on already-expired session still returns 200 EXPIRED.
        assert client.delete(f"{BASE}/{sid}").json()["status"] == "EXPIRED"


@pytest.mark.parametrize(
    ("failed_stage", "expected_status", "expected_stage"),
    [
        (Stage.EXTRACTION, "VALIDATING", "EXTRACTION"),
        (Stage.RISK_ANALYSIS, "PROCESSING", "RISK_ANALYSIS"),
    ],
)
def test_retry_routes_local_and_processing_failures_to_expected_targets(
    monkeypatch, tmp_path, failed_stage, expected_status, expected_stage
):
    _isolated_sample_settings(monkeypatch, tmp_path)
    with TestClient(app_main.app) as client:
        sid = _create(client).json()["session_id"]
        session = app_main.app.state.store.get(UUID(sid))
        assert session is not None
        session.task.cancel()
        app_main.app.state.lease.release(session.session_id)
        if session.status == SessionStatus.UPLOADED:
            app_main.app.state.orchestrator.transition(session, SessionStatus.VALIDATING, Stage.EXTRACTION)
        if failed_stage == Stage.RISK_ANALYSIS and session.status == SessionStatus.VALIDATING:
            app_main.app.state.orchestrator.transition(session, SessionStatus.PROCESSING, Stage.RISK_ANALYSIS)
        app_main.app.state.orchestrator.transition(session, SessionStatus.FAILED, failed_stage, "INTERNAL_ERROR")

        retried = client.post(f"{BASE}/{sid}/retry")
        assert retried.status_code == 200
        body = retried.json()
        assert body["status"] == expected_status
        assert body["stage"] == expected_stage
        assert body["manual_retry_count"] == 1
