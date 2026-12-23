"""Session lifecycle HTTP contract (6 operation). Kết quả từ pipeline thật hoặc fixture dev (xem app.main)."""
import hmac
from datetime import date, datetime
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from app.api.errors import api_error
from app.api.runtime import RuntimeInfo
from app.api.upload import parse_upload
from app.core.enums import Role, SessionStatus
from app.result.drafts import project
from app.result.export_docx import DOCX_MEDIA_TYPE, export_docx
from app.result.export_pdf import PDF_MEDIA_TYPE, export_pdf
from app.result.notices import processing_notice
from app.result.report_model import build_report_model
from app.session.store import Session, utcnow

router = APIRouter(prefix="/api/v1/sessions", tags=["sessions"])


def format_timestamp(value):
    return value.isoformat().replace("+00:00", "Z")


def status_payload(session: Session, *, pipeline_enabled: bool) -> dict:
    # Real stages have no measured unit totals. Only the sample simulates three units.
    progress = None
    if not pipeline_enabled:
        completed = {SessionStatus.UPLOADED: 0, SessionStatus.VALIDATING: 1,
                     SessionStatus.PROCESSING: 2, SessionStatus.COMPLETED: 3}.get(session.status, 0)
        progress = {"completed_units": completed, "total_units": 3}
    return {"session_id": str(session.session_id), "status": session.status.value,
            "stage": session.stage.value, "manual_retry_count": session.manual_retry_count,
            "progress": progress,
            "error_code": session.error_code, "updated_at": format_timestamp(session.updated_at)}


def _find_session(request: Request, raw_id: str) -> Session | datetime | None:
    try:
        sid = UUID(raw_id)
        if sid.version != 4 or str(sid) != raw_id.lower():
            raise ValueError("Invalid UUIDv4")
    except ValueError:
        return None
    request.app.state.cleanup.run_once()
    return request.app.state.store.get(sid) or request.app.state.db.tombstone(sid)


def lookup(request: Request, raw_id: str) -> Session | JSONResponse:
    session = _find_session(request, raw_id)
    if isinstance(session, datetime):
        return api_error(410, "SESSION_EXPIRED")
    return session or api_error(404, "SESSION_NOT_FOUND")


def ready(session: Session) -> JSONResponse | None:
    if session.status == SessionStatus.COMPLETED:
        return None
    if session.status == SessionStatus.REJECTED:
        return api_error(409, "SESSION_REJECTED", details={"error_code": session.error_code})
    return api_error(409, "SESSION_NOT_READY")


def _created(session: Session, *, replayed: bool = False):
    headers = {"Idempotency-Replayed": "true"} if replayed else {}
    return JSONResponse(status_code=201, headers=headers, content={
        "session_id": str(session.session_id), "status": "UPLOADED",
        "created_at": format_timestamp(session.created_at)})


@router.post("", status_code=201)
async def create(request: Request):
    state = request.app.state
    session = None
    rejection = None
    previous = None
    key = None
    if getattr(state.settings, "APP_ENV", None) == "dev" or getattr(state.settings, "UPLOAD_REPLAY_ENABLED", False):
        values = request.headers.getlist("idempotency-key")
        if values:
            try:
                key = state.store.receipts.request_tag(values)
            except ValueError:
                return api_error(400, "INVALID_IDEMPOTENCY_KEY")

    def on_role(value):
        nonlocal previous, rejection
        if session is not None or rejection is not None:
            return
        try:
            role = Role(value)
        except ValueError:
            rejection = api_error(400, "ROLE_REQUIRED")
            return
        with state.store.lock:
            if key is not None:
                state.cleanup.run_once()
                sid, ended = state.store.receipts.lookup(key)
                if ended:
                    rejection = api_error(410, "SESSION_EXPIRED")
                    return
                if sid:
                    previous = state.store.get(sid)
                    if previous is None or previous.role != role:
                        rejection = api_error(409, "IDEMPOTENCY_CONFLICT")
                    elif previous.upload_tag is None:
                        rejection = api_error(409, "SYSTEM_BUSY")
                    return
            admit(role)

    def admit(role):
        nonlocal session, rejection
        if not state.rate.check_and_record(request.client.host if request.client else "", utcnow()):
            rejection = api_error(429, "RATE_LIMITED")
        elif not state.quota.admit_new_session():
            rejection = api_error(429, "QUOTA_EXCEEDED")
        else:
            token = state.lease.try_acquire()
            if token is None:
                rejection = api_error(409, "SYSTEM_BUSY")
            else:
                try:
                    session = state.store.create(role)
                    state.lease.assign_owner(session.session_id)
                    if key is not None:
                        state.store.receipts.reserve(key, session.session_id)
                        session.request_tag = key
                except Exception:
                    state.lease.release(token)
                    raise

    try:
        upload = await parse_upload(request, state.settings.MAX_UPLOAD_MB * 1024 * 1024, on_role)
    except BaseException:
        # Admission can already own the lease while the client is still streaming.
        if session is not None:
            state.orchestrator.end(session.session_id)
        raise
    if rejection is not None:
        return rejection
    if upload.disconnected and key is not None:
        if session is not None:
            state.orchestrator.end(session.session_id)
        return api_error(400, "UNSUPPORTED_FILE_TYPE")
    if upload.duplicate_role:
        if session is not None:
            state.orchestrator.end(session.session_id)
        return api_error(400, "ROLE_REQUIRED")
    if previous is not None:
        with state.store.lock:
            state.cleanup.run_once()
            if state.store.get(previous.session_id) is not previous:
                return api_error(410, "SESSION_EXPIRED")
            if not upload.replayable or not previous.upload_tag or not hmac.compare_digest(
                previous.upload_tag, state.store.receipts.upload_tag(key, upload.filename, upload.content)
            ):
                return api_error(409, "IDEMPOTENCY_CONFLICT")
            return _created(previous, replayed=True)
    if session is None:
        return api_error(400, "ROLE_REQUIRED")
    with state.store.lock:
        # The request can take longer than the TTL between role and final part.
        state.cleanup.run_once()
        if state.store.get(session.session_id) is not session:
            return api_error(410, "SESSION_EXPIRED")
        try:
            if getattr(state, "pipeline_enabled", False):
                # X-19: giữ bytes + tên hiển thị trong RAM của phiên (không ghi đĩa); xóa khi xong/End/hết hạn.
                session.upload = bytes(upload.content) if upload.error is None else None
                session.display_name = upload.filename
                if upload.analysis_date:
                    try:
                        session.analysis_date_override = date.fromisoformat(upload.analysis_date)
                    except ValueError:
                        session.analysis_date_override = None
            else:
                # Dev sample selection stores only a fixed variant key, never the raw filename.
                filename = (upload.filename or "").lower()
                session.mock_variant = (
                    "norisk" if "norisk" in filename else
                    "insufficient" if "insufficient" in filename else None
                )
            tag = None
            if key is not None:
                # An incomplete upload can never authenticate a replay.
                tag = b"" if not upload.replayable else state.store.receipts.upload_tag(key, upload.filename, upload.content)
            state.orchestrator.start(session, upload.error)
            session.upload_tag = tag
        except Exception:
            state.orchestrator.end(session.session_id)
            return api_error(500, "INTERNAL_ERROR")
    return _created(session)


@router.get("/{session_id}/status")
def status(request: Request, session_id: str):
    with request.app.state.store.lock:
        session = _find_session(request, session_id)
        if isinstance(session, datetime):
            return {"session_id": session_id, "status": "EXPIRED", "stage": None,
                    "manual_retry_count": 0, "progress": {"completed_units": 0, "total_units": 0},
                    "error_code": None, "updated_at": format_timestamp(session)}
        if session is None:
            return api_error(404, "SESSION_NOT_FOUND")
        return status_payload(session, pipeline_enabled=request.app.state.pipeline_enabled)


def _view(request, result, area=None):
    if request.app.state.settings.APP_ENV == "dev" and request.query_params.get("view") == "draft":
        return project(result, area=area)
    return result


@router.get("/{session_id}/result")
def result(request: Request, session_id: str):
    with request.app.state.store.lock:
        session = lookup(request, session_id)
        if isinstance(session, JSONResponse):
            return session
        request.app.state.store.touch(session.session_id)
        if error := ready(session):
            return error
        snapshot = session.result
        area = getattr(session, "wage_area", None)
    if request.app.state.settings.APP_ENV == "dev" and request.query_params.get("view") == "wage-area":
        return area or {"status": "unavailable"}
    return _view(request, snapshot, area)


@router.post("/{session_id}/retry")
async def retry(request: Request, session_id: str):
    state = request.app.state
    with state.store.lock:
        session = lookup(request, session_id)
        if isinstance(session, JSONResponse):
            return session
        state.store.touch(session.session_id)
        if session.status != SessionStatus.FAILED:
            return api_error(409, "INVALID_SESSION_STATE", details={"status": session.status.value})
        if session.manual_retry_count >= 2:
            return api_error(409, "RETRY_LIMIT_EXCEEDED")
        try:
            if not state.orchestrator.retry(session):
                return api_error(409, "SYSTEM_BUSY")
        except Exception:
            return api_error(500, "INTERNAL_ERROR")
        return status_payload(session, pipeline_enabled=state.pipeline_enabled)


@router.get("/{session_id}/export")
def export(request: Request, session_id: str, format: str = "docx"):
    with request.app.state.store.lock:
        session = lookup(request, session_id)
        if isinstance(session, JSONResponse):
            return session
        request.app.state.store.touch(session.session_id)
        if error := ready(session):
            return error
        if format == "pdf" and not getattr(request.app.state.settings, "PDF_EXPORT_ENABLED", False):
            return api_error(501, "FEATURE_NOT_ENABLED")
        if format not in ("docx", "pdf"):
            return api_error(501, "FEATURE_NOT_ENABLED")
        # Snapshot the completed view before End can clear it. Render outside the lock.
        snapshot, completed_at = session.result, session.updated_at
        area = getattr(session, "wage_area", None)
    try:
        runtime = RuntimeInfo.from_state(request.app.state)
        notice = processing_notice(runtime.mode, runtime.ttl_minutes)
        report = build_report_model(_view(request, snapshot, area))
        if format == "pdf":
            data = export_pdf(report, processing_notice=notice, completed_at=completed_at)
            return Response(data, media_type=PDF_MEDIA_TYPE,
                            headers={"Content-Disposition": 'attachment; filename="bao-cao-rui-ro.pdf"'})
        data = export_docx(report, processing_notice=notice, completed_at=completed_at)
    except ValueError:
        return api_error(500, "INTERNAL_ERROR")
    return Response(data, media_type=DOCX_MEDIA_TYPE,
                    headers={"Content-Disposition": 'attachment; filename="bao-cao-rui-ro.docx"'})


@router.delete("/{session_id}")
def end(request: Request, session_id: str):
    session = lookup(request, session_id)
    if isinstance(session, JSONResponse) and session.status_code != 410:
        return session
    if not isinstance(session, JSONResponse):
        request.app.state.store.touch(session.session_id)
        request.app.state.orchestrator.end(session.session_id)
    return {"session_id": session_id, "status": "EXPIRED",
            "message": "Phiên đã kết thúc và dữ liệu phiên đã được xóa."}
