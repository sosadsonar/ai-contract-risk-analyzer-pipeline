"""Ephemeral session content; only expiry tombstones survive process restart."""
import asyncio
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from threading import RLock
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from app.core.enums import Role, SessionStatus, Stage
from app.session.receipts import UploadReceipts


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class Session:
    session_id: UUID
    role: Role
    created_at: datetime
    updated_at: datetime
    last_activity_at: datetime
    analysis_date: str
    analysis_date_override: date | None = None
    status: SessionStatus = SessionStatus.UPLOADED
    stage: Stage = Stage.UPLOAD
    failed_stage: Stage | None = None
    error_code: str | None = None
    manual_retry_count: int = 0
    task: asyncio.Task | None = field(default=None, repr=False)
    result: dict | None = field(default=None, repr=False)
    request_tag: bytes | None = field(default=None, repr=False)
    upload_tag: bytes | None = field(default=None, repr=False)
    wage_area: dict | None = field(default=None, repr=False)
    mock_variant: str | None = None
    cancelled: bool = False
    # X-19: đầu vào giữ trong RAM của phiên tới khi COMPLETED/REJECTED/End (cần cho Retry); không ghi đĩa.
    upload: bytes | None = field(default=None, repr=False)
    display_name: str | None = field(default=None, repr=False)
    resume: object | None = field(default=None, repr=False)  # pipeline.ResumeState khi lỗi ở giai đoạn AI


class InMemorySessionStore:
    def __init__(self, metadata=None, *, receipt_seconds: int = 86400):
        self.receipts = UploadReceipts(receipt_seconds)
        self.sessions: dict[UUID, Session] = {}
        self.metadata = metadata
        self.lock = RLock()

    def create(self, role: Role, now: datetime | None = None) -> Session:
        now = now or utcnow()
        # The validated corpus uses Vietnam civil dates. Keep expiry and quota clocks unchanged.
        instant = now if now.tzinfo is not None else now.replace(tzinfo=timezone.utc)
        legal_day = instant.astimezone(ZoneInfo("Asia/Ho_Chi_Minh")).date()
        session = Session(uuid4(), role, now, now, now, legal_day.isoformat())
        with self.lock:
            self.sessions[session.session_id] = session
        return session

    def get(self, sid: UUID) -> Session | None:
        with self.lock:
            return self.sessions.get(sid)

    def touch(self, sid: UUID, now: datetime | None = None) -> None:
        with self.lock:
            session = self.sessions.get(sid)
            if session:
                session.last_activity_at = now or utcnow()

    def delete(self, sid: UUID) -> Session | None:
        with self.lock:
            session = self.sessions.pop(sid, None)
            if session is not None:  # INV-09/BR-13: xóa nội dung ngay, không chờ GC
                if session.request_tag is not None:
                    self.receipts.forget(session.request_tag, sid, accepted=session.upload_tag is not None)
                    session.request_tag = session.upload_tag = None
                session.upload = None
                session.display_name = None
                session.resume = None
                session.result = None
                session.wage_area = None
            return session

    def expired(self, cutoff: datetime) -> list[UUID]:
        with self.lock:
            return [sid for sid, session in self.sessions.items() if session.last_activity_at <= cutoff]
