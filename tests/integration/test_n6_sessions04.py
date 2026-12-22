"""Local session recovery tests. Drive scheduling boundaries explicitly, without sleeps."""

import asyncio
import json
from datetime import timedelta
from types import SimpleNamespace

import pytest
from app.api.routes import sessions
from app.core.enums import Role, SessionStatus, Stage
from app.domain.errors import StageCancelled, ValidationReject
from app.ops.metadata_db import init_db
from app.session.cleanup import CleanupScheduler
from app.session.lock import ProcessingLease
from app.session.orchestrator import Orchestrator
from app.session.store import InMemorySessionStore, utcnow
from fastapi import Request


@pytest.fixture
def state():
    db = init_db(":memory:")
    store = InMemorySessionStore(db)
    lease = ProcessingLease()
    orch = Orchestrator(store, lease)
    try:
        yield SimpleNamespace(
            db=db, store=store, lease=lease, orchestrator=orch,
            cleanup=CleanupScheduler(orch, 60, 24), pipeline_enabled=True,
            settings=SimpleNamespace(MAX_UPLOAD_MB=1),
            rate=SimpleNamespace(check_and_record=lambda *args: True),
            quota=SimpleNamespace(admit_new_session=lambda: True),
        )
    finally:
        db.close()


def admitted(state):
    session = state.store.create(Role.EMPLOYEE)
    session.upload = b"%PDF-"
    assert state.lease.try_acquire(session.session_id)
    return session


@pytest.mark.parametrize("pipeline_enabled", [True, False])
def test_only_sample_status_has_simulated_work_units(state, pipeline_enabled):
    state.pipeline_enabled = pipeline_enabled
    session = state.store.create(Role.EMPLOYEE)
    request = Request({"type": "http", "app": SimpleNamespace(state=state)})
    state.orchestrator.transition(session, SessionStatus.VALIDATING, Stage.EXTRACTION)
    state.orchestrator.set_stage(session, Stage.RISK_ANALYSIS)
    body = sessions.status(request, str(session.session_id))
    assert (body["status"], body["stage"]) == ("PROCESSING", "RISK_ANALYSIS")
    if pipeline_enabled:
        assert body["progress"] is None
    else:
        assert body["progress"] == {"completed_units": 2, "total_units": 3}


async def test_pipeline_retry_keeps_unmeasured_progress_indeterminate(state):
    session = state.store.create(Role.EMPLOYEE)
    request = Request({"type": "http", "app": SimpleNamespace(state=state)})
    state.orchestrator.transition(session, SessionStatus.VALIDATING, Stage.EXTRACTION)
    state.orchestrator.transition(session, SessionStatus.FAILED, Stage.EXTRACTION, "INTERNAL_ERROR")
    body = await sessions.retry(request, str(session.session_id))
    try:
        assert body["manual_retry_count"] == 1
        assert body["stage"] == "EXTRACTION"
        assert body["progress"] is None
    finally:
        state.orchestrator.end(session.session_id)


@pytest.mark.parametrize("interruption", ["before_start", "in_processing", "stage_cancel"])
async def test_interrupted_live_session_can_retry(state, interruption):
    entered = asyncio.Event()

    async def run(session, on_stage, cancelled):
        on_stage(Stage.RISK_ANALYSIS)
        entered.set()
        if interruption == "stage_cancel":
            raise StageCancelled()
        await asyncio.Event().wait()

    session = admitted(state)
    orch = state.orchestrator
    orch.runner = run
    orch.start(session)
    if interruption != "before_start":
        await asyncio.wait_for(entered.wait(), timeout=2)
    if interruption == "stage_cancel":
        await session.task
    else:
        session.task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await session.task
    assert state.lease.holder() is None
    assert session.status == SessionStatus.FAILED
    assert session.error_code == "INTERNAL_ERROR"
    assert session.result is None and session.manual_retry_count == 0
    assert session.upload == b"%PDF-"

    async def recover(session, on_stage, cancelled):
        on_stage(Stage.ASSEMBLY)
        return dict(session_id=str(session.session_id), status="COMPLETED",
                    role=session.role.value, schema_version="final_result_v1")

    orch.runner = recover
    assert orch.retry(session)
    await session.task
    assert session.status == SessionStatus.COMPLETED
    assert session.manual_retry_count == 1
    assert state.lease.holder() is None


async def test_retry_launch_failure_preserves_failed_attempt(state, monkeypatch):
    session = admitted(state)
    orch = state.orchestrator
    orch.transition(session, SessionStatus.VALIDATING, Stage.EXTRACTION)
    orch.transition(session, SessionStatus.FAILED, Stage.PII_MASKING, "INTERNAL_ERROR")
    state.lease.release(session.session_id)

    def reject_start(*args):
        raise RuntimeError("private scheduler diagnostics")

    monkeypatch.setattr(orch, "start", reject_start)
    request = Request({"type": "http", "app": SimpleNamespace(state=state)})
    response = await sessions.retry(request, str(session.session_id))
    assert response.status_code == 500 and json.loads(response.body)["error"]["code"] == "INTERNAL_ERROR"
    assert b"diagnostics" not in response.body
    assert session.status == SessionStatus.FAILED and session.failed_stage == Stage.PII_MASKING
    assert session.manual_retry_count == 0
    assert state.lease.holder() is None


def test_expiry_candidate_refreshed_before_deletion(state, monkeypatch):
    now = utcnow()
    session = state.store.create(Role.EMPLOYEE, now - timedelta(minutes=60))
    expired = state.store.expired

    def scan(cutoff):
        candidates = expired(cutoff)
        assert session.session_id in candidates
        state.store.touch(session.session_id, now)
        return candidates

    monkeypatch.setattr(state.store, "expired", scan)
    state.cleanup.run_once(now)
    assert state.store.get(session.session_id) is session
    assert state.db.tombstone(session.session_id) is None


@pytest.mark.parametrize("interrupt", ["request_cancel", "ttl", "no_tick"])
async def test_interrupted_multipart_after_admission(state, interrupt):
    parts = iter([
        b'--x\r\nContent-Disposition: form-data; name="role"\r\n\r\nEMPLOYEE\r\n--x\r\n',
        b'Content-Disposition: form-data; name="file"; filename="test.pdf"\r\n\r\n%PDF-1.4\r\n--x--\r\n',
    ])
    admitted_sessions = []

    async def receive():
        chunk = next(parts)
        if state.store.sessions:
            session = next(iter(state.store.sessions.values()))
            admitted_sessions.append(session)
            if interrupt == "request_cancel":
                raise asyncio.CancelledError()
            if interrupt == "no_tick":
                session.last_activity_at = session.created_at = utcnow() - timedelta(minutes=60, seconds=3)
            else:
                state.cleanup.run_once(session.last_activity_at + timedelta(minutes=60))
        return {"type": "http.request", "body": chunk, "more_body": not admitted_sessions}

    request = Request({"type": "http", "app": SimpleNamespace(state=state),
                       "headers": [(b"content-type", b"multipart/form-data; boundary=x")]}, receive)
    if interrupt == "request_cancel":
        with pytest.raises(asyncio.CancelledError):
            await sessions.create(request)
    else:
        response = await sessions.create(request)
        assert response.status_code == 410
    (session,) = admitted_sessions
    assert state.lease.holder() is None
    assert not state.store.sessions
    assert session.task is None and session.upload is None and session.display_name is None
    assert state.db.tombstone(session.session_id) is not None


async def test_retry_with_stale_artifacts_can_reject_during_revalidation(state):
    session = admitted(state)
    orch = state.orchestrator
    orch.transition(session, SessionStatus.VALIDATING, Stage.EXTRACTION)
    orch.set_stage(session, Stage.RISK_ANALYSIS)
    orch.transition(session, SessionStatus.FAILED, Stage.RISK_ANALYSIS, "AI_TIMEOUT")
    state.lease.release(session.session_id)
    session.resume = object()

    async def revalidate(session, on_stage, cancelled):
        # A version mismatch restarts the pipeline at extraction.
        on_stage(Stage.EXTRACTION)
        raise ValidationReject("UNSUPPORTED_FILE_TYPE")

    orch.runner = revalidate
    assert orch.retry(session)
    await session.task
    assert session.status == SessionStatus.REJECTED
    assert session.error_code == "UNSUPPORTED_FILE_TYPE"
    assert session.resume is None and session.upload is None
    assert state.lease.holder() is None


async def test_end_before_dispatch_skips_runner_and_keeps_new_owner(state):
    calls = []

    async def run(session, on_stage, cancelled):
        calls.append(session.session_id)

    session = admitted(state)
    state.orchestrator.runner = run
    state.orchestrator.start(session)
    state.orchestrator.end(session.session_id)
    replacement = admitted(state)
    await asyncio.gather(session.task, return_exceptions=True)
    assert calls == []
    assert state.lease.holder() == replacement.session_id
    assert session.status == SessionStatus.EXPIRED and session.upload is None


def test_status_remains_consistent_during_tombstone_prune(state, monkeypatch):
    session = admitted(state)
    sid = session.session_id
    state.orchestrator.end(sid)
    lookup = state.db.tombstone

    def read_then_prune(key):
        when = lookup(key)
        state.db.prune_tombstones(utcnow())
        return when

    monkeypatch.setattr(state.db, "tombstone", read_then_prune)
    request = Request({"type": "http", "app": SimpleNamespace(state=state)})
    response = sessions.status(request, str(sid))
    assert response["status"] == "EXPIRED"
    assert response["updated_at"] == sessions.format_timestamp(session.updated_at)
    assert sessions.status(request, str(sid)).status_code == 404


async def test_competing_retries_one_slot_no_counter_loss(state):
    started = asyncio.Event()
    finish = asyncio.Event()

    async def run(session, on_stage, cancelled):
        started.set()
        await finish.wait()
        raise RuntimeError("private failure")

    orch = state.orchestrator
    orch.runner = run
    first = admitted(state)
    second = state.store.create(Role.EMPLOYER)
    for session in (first, second):
        orch.transition(session, SessionStatus.VALIDATING, Stage.EXTRACTION)
        orch.transition(session, SessionStatus.FAILED, Stage.EXTRACTION, "INTERNAL_ERROR")
    state.lease.release(first.session_id)
    request = Request({"type": "http", "app": SimpleNamespace(state=state)})

    submissions = [sessions.retry(request, str(item.session_id)) for item in (first, first, second)]
    accepted, duplicate, busy = await asyncio.gather(*submissions)
    await asyncio.wait_for(started.wait(), 2)
    try:
        assert accepted["manual_retry_count"] == 1 and accepted["status"] == "VALIDATING"
        assert duplicate.status_code == busy.status_code == 409
        assert json.loads(duplicate.body)["error"]["code"] == "INVALID_SESSION_STATE"
        assert json.loads(busy.body)["error"]["code"] == "SYSTEM_BUSY"
        assert state.lease.holder() == first.session_id and second.manual_retry_count == 0
    finally:
        finish.set()
        await first.task
    assert state.lease.holder() is None
    assert first.error_code == "INTERNAL_ERROR"
    assert orch.retry(first)
    await first.task
    limit = await sessions.retry(request, str(first.session_id))
    assert limit.status_code == 409 and json.loads(limit.body)["error"]["code"] == "RETRY_LIMIT_EXCEEDED"
    assert first.manual_retry_count == 2 and state.lease.holder() is None


async def test_exact_ttl_during_processing_discards_late_artifacts(state):
    started = asyncio.Event()

    async def run(session, on_stage, cancelled):
        on_stage(Stage.RISK_ANALYSIS)
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            session.resume = object()

    session = admitted(state)
    state.orchestrator.runner = run
    state.orchestrator.start(session)
    await asyncio.wait_for(started.wait(), 2)
    expiry = session.last_activity_at + timedelta(hours=1)
    state.cleanup.run_once(expiry - timedelta(microseconds=1))
    assert state.lease.holder() == session.session_id
    state.cleanup.run_once(expiry)
    with pytest.raises(asyncio.CancelledError):
        await session.task
    assert session.status == SessionStatus.EXPIRED and state.lease.holder() is None
    assert session.resume is session.upload is session.result is None
    assert state.db.tombstone(session.session_id) == expiry
    state.cleanup.run_once(expiry + timedelta(hours=24))
    assert state.db.tombstone(session.session_id) is None


async def test_recovered_result_and_export_use_completed_snapshot(state):
    from app.session.mock import sample_result

    session = admitted(state)
    state.pipeline_enabled = False
    state.settings = SimpleNamespace(APP_ENV="dev", SESSION_TTL_MINUTES=60)
    request = Request({"type": "http", "app": SimpleNamespace(state=state), "query_string": b"view=draft"})
    sid = str(session.session_id)
    state.orchestrator.transition(session, SessionStatus.VALIDATING, Stage.EXTRACTION)
    state.orchestrator.transition(session, SessionStatus.FAILED, Stage.EXTRACTION, "INTERNAL_ERROR")
    state.lease.release(session.session_id)

    async def recover(session, on_stage, cancelled):
        on_stage(Stage.ASSEMBLY)
        return sample_result(session)

    state.orchestrator.runner = recover
    assert state.orchestrator.retry(session)
    await session.task
    assert sessions.result(request, sid)["session_id"] == sid
    document = sessions.export(request, sid)
    assert document.status_code == 200 and document.body.startswith(b"PK")
    assert sessions.end(request, sid)["status"] == "EXPIRED"
    assert sessions.result(request, sid).status_code == sessions.export(request, sid).status_code == 410


@pytest.mark.parametrize("during", [False, True])
async def test_cancel_rejection_is_not_retryable(state, during):
    session = admitted(state)
    state.orchestrator.start(session, "FILE_TOO_LARGE")
    if during:
        await asyncio.sleep(0)
    session.task.cancel()
    await asyncio.gather(session.task, return_exceptions=True)
    assert state.lease.holder() is None
    assert session.error_code == "FILE_TOO_LARGE"
    assert session.status == SessionStatus.REJECTED and session.upload is None
    assert not state.orchestrator.retry(session)
