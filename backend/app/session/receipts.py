"""Process-local delivery receipts. All access is under the session store lock."""

import hmac
import secrets
from collections import OrderedDict
from time import monotonic
from uuid import UUID


class UploadReceipts:
    """Key tags identify live sessions. Retain only retired key tags after End, never payload tags."""

    def __init__(self, retention_seconds: int = 86400):
        self._salt = secrets.token_bytes(32)
        self._active: dict[bytes, UUID] = {}
        self._ended: OrderedDict[bytes, float] = OrderedDict()
        self._retention = retention_seconds

    def request_tag(self, values: list[str]) -> bytes:
        if len(values) != 1 or len(values[0]) != 36:
            raise ValueError("expected one UUIDv4")
        key = UUID(values[0])
        if key.version != 4 or str(key) != values[0].lower():
            raise ValueError("expected a UUIDv4")
        return hmac.digest(self._salt, b"key:" + key.bytes, "sha256")

    def upload_tag(self, request_tag: bytes, filename: str, content: bytearray) -> bytes:
        tag = hmac.new(self._salt, b"payload:" + request_tag, "sha256")
        name = filename.encode("utf-8")
        tag.update(len(name).to_bytes(8, "big"))
        tag.update(name)
        tag.update(content)
        return tag.digest()

    def lookup(self, key: bytes) -> tuple[UUID | None, bool]:
        self.prune()
        return self._active.get(key), key in self._ended

    def reserve(self, key: bytes, sid: UUID):
        if key in self._active or key in self._ended:
            raise RuntimeError("duplicate reservation")
        self._active[key] = sid

    def forget(self, key: bytes, sid: UUID, accepted: bool):
        if self._active.get(key) == sid:
            del self._active[key]
            if accepted:
                self._ended[key] = monotonic() + self._retention
                self.prune()

    def prune(self):
        now = monotonic()
        while self._ended and (next(iter(self._ended.values())) <= now or len(self._ended) > 8192):
            self._ended.popitem(last=False)
