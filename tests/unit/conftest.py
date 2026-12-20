import json

import pytest


@pytest.fixture
def dev50_locked_mask(monkeypatch):
    """Exercise the historical roster contract with its explicit test-only version.

    The real masker still runs, and inputs() verifies its output against the
    immutable query hash. No production version guard or benchmark lock changes.
    A separate test verifies that current runtime drift is rejected normally.
    """
    from ai_pipeline.evaluation.retrieval_benchmark import dev50

    lock = json.loads(dev50.checked(dev50.ROOT / "lock.json", dev50.LOCK_SHA))
    monkeypatch.setattr(dev50, "PII_MASKING_VERSION", lock["mask_version"])
