"""The A10 data and control snapshot. Source hashes belong to run metadata."""

import json

from . import pins
from .report import require

ROOT = pins.ROOT / "evaluation/milestone_a_v1"


def checksum():
    return (ROOT / "lock.sha256").read_text("ascii").strip()


def load():
    raw = (ROOT / "lock.json").read_bytes()
    require(pins.digest(raw) == checksum(), "A10_DRIFT")
    return json.loads(raw)


def serialize(lock):
    return (json.dumps(lock, ensure_ascii=False, indent=2) + "\n").encode()


def pool_hash(pools):
    """Case order is immaterial. Preserve OFF/ON, citation order and target rank."""
    return pins.digest(json.dumps(pools, sort_keys=True, separators=(",", ":")).encode())
