"""Unit tests verifying EV-07 MS-3 version pin manifest stays in sync with live modules."""

from __future__ import annotations

import json

from scripts.freeze_ms3_release_pins import (
    DEFAULT_OUTPUT,
    ROOT,
    collect_version_pins,
)


def test_ms3_version_pins_match_committed_manifest() -> None:
    fresh = collect_version_pins(ROOT)
    assert DEFAULT_OUTPUT.is_file()
    saved = json.loads(DEFAULT_OUTPUT.read_text(encoding="utf-8"))
    assert saved == fresh
    assert fresh["runtime_versions"]["scope_rule_version"] == "scope_rules_v3"
    assert fresh["runtime_versions"]["segmentation_runtime_version"] == "rules_v1.5"
    assert fresh["runtime_versions"]["citation_validator_version"] == "citation_validator_v2"
    assert fresh["runtime_versions"]["segmentation_opt_in_list_reset_version"] == "rules_v1.4"
    assert fresh["corpora"]["runtime_v1_approved"]["release_status"] == "APPROVED"
    candidate = fresh["corpora"]["candidate_v2_draft"]
    assert candidate["release_status"] == "APPROVED"
    assert "review_receipts.json" in candidate["files_sha256"]
    assert set(fresh["schemas_sha256"]) == {
        "clause_output_v3.json",
        "extraction_v1.json",
        "final_result_v1.json",
        "final_result_v2.json",
        "risk_output_v2.json",
    }


def test_release_pin_rejects_different_gitlink(monkeypatch):
    import pytest

    from scripts import freeze_ms3_release_pins as pins

    monkeypatch.setattr(pins, "PINNED_DATA_SUBMODULE_COMMIT", "0" * 40)
    with pytest.raises(ValueError, match="gitlink"):
        pins.collect_version_pins(ROOT)
