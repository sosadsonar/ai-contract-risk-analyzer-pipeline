"""Offline unit tests for OI-03 10-negative / 6-positive scope precheck suite."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.evaluate_oi03_scope_precheck import (
    DEFAULT_FIXTURE,
    DEFAULT_OUTPUT,
    DEFAULT_SUBMODULE,
    evaluate_oi03,
)


def test_oi03_ten_negatives_and_synthetic_pdf_docx_positives() -> None:
    report = evaluate_oi03(DEFAULT_FIXTURE, DEFAULT_SUBMODULE, allow_missing_submodule=True)
    cm = report["confusion_matrix"]
    assert report["scope_rule_version"] == "scope_rules_v3"
    assert cm["tn"] == 10
    assert cm["fp"] == 0
    assert cm["fn"] == 0
    assert cm["tp"] >= 2


def test_oi03_full_sixteen_case_suite_with_d1_submodule() -> None:
    if not (DEFAULT_SUBMODULE / "data/raw/contracts/HDLD004.docx").is_file():
        pytest.skip("ai_pipeline/data submodule not checked out")
    report = evaluate_oi03(DEFAULT_FIXTURE, DEFAULT_SUBMODULE, allow_missing_submodule=False)
    assert report["full_suite_ran"] is True
    assert report["confusion_matrix"] == {"tp": 6, "tn": 10, "fp": 0, "fn": 0}
    assert report["meets_oi03_technical_gate"] is True

    if DEFAULT_OUTPUT.is_file():
        saved = json.loads(DEFAULT_OUTPUT.read_text(encoding="utf-8"))
        assert saved["confusion_matrix"] == report["confusion_matrix"]
        assert saved["scope_rule_version"] == report["scope_rule_version"]


def test_oi03_saved_report_contract_without_submodule() -> None:
    assert Path(DEFAULT_OUTPUT).is_file()
    saved = json.loads(Path(DEFAULT_OUTPUT).read_text(encoding="utf-8"))
    assert saved["scope_rule_version"] == "scope_rules_v3"
    assert saved["confusion_matrix"] == {"tp": 6, "tn": 10, "fp": 0, "fn": 0}
    assert saved["meets_oi03_technical_gate"] is True
