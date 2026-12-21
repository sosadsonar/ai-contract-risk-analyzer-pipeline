"""Dev upload redelivery and ambiguous multipart bodies. No network or provider required."""

import asyncio
from datetime import timedelta
from types import SimpleNamespace as NS
from uuid import uuid4

import httpx
import pytest
from app.api.routes import sessions
from app.core.enums import Stage
from app.ops.metadata_db import init_db
from app.session.cleanup import CleanupScheduler
from app.session.lock import ProcessingLease
from app.session.orchestrator import Orchestrator
from app.session.store import InMemorySessionStore, utcnow
from fastapi import FastAPI, Request

PATH = "/api/v1/sessions"
FILE = b"%PDF-fake-input-with-test-canary"


@pytest.fixture
async def env():
    app = FastAPI()
    app.include_router(sessions.router)
    s = app.state
    s.test_app = app
    s.settings = NS(MAX_UPLOAD_MB=1, APP_ENV="dev")
    s.db = init_db(":memory:")
    s.store = InMemorySessionStore(s.db)
    s.lease = ProcessingLease()
    s.calls = []
    s.admissions = []
    s.rate = NS(check_and_record=lambda *args: s.admissions.append("rate") is None)
    s.quota = NS(admit_new_session=lambda: s.admissions.append("quota") is None)
    s.pipeline_enabled = True
    s.gate = asyncio.Event()

    async def run(session, on_stage, cancelled):
        s.calls.append(session.session_id)
        on_stage(Stage.RISK_ANALYSIS)
        await s.gate.wait()
        return dict(session_id=str(session.session_id), role=session.role.value, status="COMPLETED", schema_version="final_result_v1")

    s.orchestrator = Orchestrator(s.store, s.lease, run)
    s.cleanup = CleanupScheduler(s.orchestrator, 60, 24)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        try:
            yield s, client
        finally:
            s.gate.set()
            tasks = [x.task for x in s.store.sessions.values() if x.task]
            for sid in list(s.store.sessions):
                s.orchestrator.end(sid)
            await asyncio.gather(*tasks, return_exceptions=True)
            s.db.close()


async def send(client, key, data=FILE, role="EMPLOYEE", name="synthetic.pdf"):
    return await client.post(PATH, data=dict(role=role), files={"file": (name, data)}, headers={"Idempotency-Key": key} if key else {})


async def test_lost_201_and_retry_in_flight_or_after_completion(env):
    s, client = env
    key = str(uuid4())
    first = await send(client, key)
    assert first.status_code == 201
    (session,) = s.store.sessions.values()
    stamp = session.last_activity_at
    second = await send(client, key)
    assert second.status_code == 201 and second.json() == first.json()
    assert second.headers["Idempotency-Replayed"] == "true"
    s.gate.set()
    await session.task
    assert session.status.value == "COMPLETED"
    assert session.upload is None and session.display_name is None
    third = await send(client, key)
    assert third.json() == first.json()
    assert session.last_activity_at == stamp
    assert s.calls == [session.session_id] and s.admissions == ["rate", "quota"]
    assert not any(marker in repr(session) + "\n".join(s.db.connection.iterdump()) for marker in [key, "synthetic.pdf", "test-canary"])


@pytest.mark.parametrize("change", [dict(role="EMPLOYER"), dict(name="other.pdf"), dict(data=FILE + b"x"), dict(data=b"bad")])
async def test_key_conflict_cannot_reveal_original_session(env, change):
    s, client = env
    key = str(uuid4())
    original = await send(client, key)
    (session,) = s.store.sessions.values()
    s.gate.set()
    await session.task
    resp = await send(client, key, **change)
    assert resp.status_code == 409 and resp.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    assert original.json()["session_id"] not in resp.text
    assert s.calls == [session.session_id] and s.admissions == ["rate", "quota"]


@pytest.mark.parametrize("expiry", ["end", "timer", "lazy"])
async def test_deleted_request_cannot_be_recreated(env, expiry):
    s, client = env
    key = str(uuid4())
    first = await send(client, key)
    (session,) = s.store.sessions.values()
    if expiry == "end":
        assert (await client.delete(PATH + "/" + first.json()["session_id"])).status_code == 200
    else:
        session.last_activity_at = utcnow() - timedelta(hours=2)
        if expiry == "timer":
            s.cleanup.run_once()
    replay = await send(client, key)
    assert replay.status_code == 410
    assert not s.store.sessions and session.upload is None and session.result is None
    assert session.upload_tag is None and session.request_tag is None
    assert s.lease.holder() is None


@pytest.mark.parametrize("headers", [[("Idempotency-Key", "123")], [("Idempotency-Key", str(uuid4()))] * 2])
async def test_invalid_or_duplicate_key(env, headers):
    s, client = env
    response = await client.post(PATH, data={"role": "EMPLOYEE"}, files={"file": ("x.pdf", FILE)}, headers=headers)
    assert response.status_code == 400 and not s.admissions and not s.store.sessions


async def test_simultaneous_pending_body_and_client_cancel(env):
    s, client = env
    key = str(uuid4())
    head = b'--x\r\nContent-Disposition: form-data; name="role"\r\n\r\nEMPLOYEE\r\n--x\r\n'
    entered = asyncio.Event()

    async def receive():
        if not entered.is_set():
            entered.set()
            return {"type": "http.request", "body": head, "more_body": True}
        await asyncio.Event().wait()

    req = Request(
        dict(type="http", app=s.test_app, headers=[(b"idempotency-key", key.encode()), (b"content-type", b"multipart/form-data; boundary=x")]),
        receive,
    )
    task = asyncio.create_task(sessions.create(req))
    await asyncio.wait_for(entered.wait(), 1)
    try:
        response = await send(client, key)
        assert response.status_code == 409 and response.json()["error"]["code"] == "SYSTEM_BUSY"
        assert s.admissions == ["rate", "quota"]
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    assert not s.calls and not s.store.sessions and not s.lease.holder()
    assert (await send(client, key)).status_code == 201


async def test_duplicate_roles_do_not_dispatch(env):
    s, client = env
    form = [("role", (None, "EMPLOYEE")), ("role", (None, "EMPLOYER")), ("file", ("x.pdf", FILE))]
    res = await client.post(PATH, files=form)
    assert res.status_code == 400 and res.json()["error"]["code"] == "ROLE_REQUIRED"
    assert not s.calls and not s.store.sessions and not s.lease.holder()


async def test_fragmented_oversized_role_cannot_pass_as_prefix(env):
    s, client = env
    chunks = iter([b'--x\r\nContent-Disposition: form-data; name="role"\r\n\r\nEMPLOYEE', b"Z" * 150 + b"\r\n--x--\r\n"])

    async def recv():
        part = next(chunks)
        return {"type": "http.request", "body": part, "more_body": not part.endswith(b"--\r\n")}

    req = Request(dict(type="http", app=s.test_app, headers=[(b"content-type", b"multipart/form-data; boundary=x")]), recv)
    response = await sessions.create(req)
    assert response.status_code == 400 and not s.admissions and not s.store.sessions


async def test_dispatch_failure06_no_acceptance_allows_same_key(env, monkeypatch):
    s, client = env
    key = str(uuid4())

    def fail(*args):
        raise RuntimeError("must not escape")

    with monkeypatch.context() as m:
        m.setattr(s.orchestrator, "start", fail)
        resp = await send(client, key)
    assert resp.status_code == 500 and "escape" not in resp.text
    assert not s.store.sessions and s.lease.holder() is None
    assert (await send(client, key)).status_code == 201


async def test_cleanup_during_slow06_redelivery(env):
    s, client = env
    key = str(uuid4())
    first = await send(client, key)
    sid = first.json()["session_id"]
    calls = 0

    async def recv():
        nonlocal calls
        calls += 1
        if calls == 1:
            return {
                "type": "http.request",
                "body": b'--y\r\nContent-Disposition: form-data; name="role"\r\n\r\nEMPLOYEE\r\n--y\r\n',
                "more_body": True,
            }
        assert (await client.delete(PATH + "/" + sid)).status_code == 200
        return {
            "type": "http.request",
            "body": b'Content-Disposition: form-data; name="file"; filename="synthetic.pdf"\r\n\r\n' + FILE + b"\r\n--y--\r\n",
            "more_body": False,
        }

    req = Request(
        dict(type="http", app=s.test_app, headers=[(b"idempotency-key", key.encode()), (b"content-type", b"multipart/form-data; boundary=y")]), recv
    )
    resp = await sessions.create(req)
    assert resp.status_code == 410 and not s.store.sessions and not s.lease.holder()


@pytest.mark.parametrize("mode", ["dev", "demo"])
async def test_plain06_same_content_is_not_a_secret_recovery_key(env, mode):
    s, client = env
    s.settings.APP_ENV = mode
    key = None if mode == "dev" else str(uuid4())
    s.gate.set()
    first = await send(client, key)
    (session,) = s.store.sessions.values()
    await session.task
    second = await send(client, key)
    assert first.json()["session_id"] != second.json()["session_id"]
    assert len(s.store.sessions) == 2 and len(s.admissions) == 4


def test_retire06_only_for_configured_lifetime(monkeypatch):
    from app.session import receipts

    now = [55.0]
    monkeypatch.setattr(receipts, "monotonic", lambda: now[0])
    reg = receipts.UploadReceipts(90)
    tag = reg.request_tag([str(uuid4())])
    sid = uuid4()
    reg.reserve(tag, sid)
    reg.forget(tag, sid, True)
    assert reg.lookup(tag) == (None, True)
    now[0] += 90
    assert reg.lookup(tag) == (None, False)


async def test_stream06_real_asgi_disconnect_releases_pending_key(env):
    s, client = env
    key = str(uuid4())
    chunks = iter(
        [
            {"type": "http.request", "body": b'--y\r\nContent-Disposition: form-data; name="role"\r\n\r\nEMPLOYEE\r\n--y\r\n', "more_body": True},
            {"type": "http.disconnect"},
        ]
    )

    async def receive():
        return next(chunks)

    req = Request(
        dict(type="http", app=s.test_app, headers=[(b"idempotency-key", key.encode()), (b"content-type", b"multipart/form-data; boundary=y")]),
        receive,
    )
    await sessions.create(req)
    assert not s.lease.holder() and not s.store.sessions and not s.calls
    assert (await send(client, key)).status_code == 201


async def test_rejected06_complete_invalid_identical_replay(env):
    s, client = env
    key = str(uuid4())
    first = await send(client, key, data=b"invalid")
    (session,) = s.store.sessions.values()
    await session.task
    assert session.status.value == "REJECTED" and not s.calls
    again = await send(client, key, data=b"invalid")
    assert again.status_code == 201 and again.json() == first.json()
    assert (await send(client, key, data=b"invalid-2")).status_code == 409


async def test_changed06_duplicate_file_cannot_replay_valid_session(env):
    s, client = env
    key = str(uuid4())
    assert (await send(client, key)).status_code == 201
    form = [("role", (None, "EMPLOYEE")), ("file", ("synthetic.pdf", FILE)), ("file", ("synthetic.pdf", b""))]
    response = await client.post(PATH, files=form, headers={"Idempotency-Key": key})
    assert response.status_code == 409
    assert len(s.store.sessions) == 1

@pytest.mark.parametrize("mode", ["demo", "eval"])
async def test_recovery_outside_dev_requires_explicit_enablement(env, mode):
    state, client = env
    state.settings.APP_ENV = mode
    state.settings.UPLOAD_REPLAY_ENABLED = True
    key = str(uuid4())
    first = await send(client, key)
    assert first.status_code == 201
    replay = await send(client, key)
    assert replay.status_code == 201 and replay.headers["Idempotency-Replayed"] == "true"
    assert first.json() == replay.json()
    conflict = await send(client, key, role="EMPLOYER")
    assert conflict.status_code == 409 and conflict.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    assert state.admissions == ["rate", "quota"]

async def test_retry_burst_preserves_one_upload_and_discloses_no_session_to_conflicts(env):
    s, client = env
    key = str(uuid4())
    first = await send(client, key)
    assert first.status_code == 201
    sid = first.json()["session_id"]
    for _ in range(8):
        replies = await asyncio.gather(
            *(send(client, key) for _ in range(8)),
            *(send(client, key, role="EMPLOYER") for _ in range(8)),
        )
        for response in replies[:8]:
            assert response.status_code == 201
            assert response.json() == first.json()
            assert response.headers["Idempotency-Replayed"] == "true"
        for response in replies[8:]:
            assert response.status_code == 409
            assert "IDEMPOTENCY_CONFLICT" in response.text
            assert sid not in response.text
    s.gate.set()
    (session,) = s.store.sessions.values()
    await session.task
    assert session.upload is None
    assert s.calls == [session.session_id]
    assert s.admissions == ["rate", "quota"]
    assert (await client.delete(f"{PATH}/{sid}")).status_code == 200
    assert (await send(client, key)).status_code == 410
    assert not s.store.sessions
