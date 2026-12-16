"""Unit tests for ai_pipeline.evaluation.metrics.clause_span_scoring."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ai_pipeline.evaluation.metrics.clause_span_scoring import score

ROOT = Path(__file__).resolve().parents[2]
SUBMODULE_D1_INPUT = ROOT / "ai_pipeline/data/data/evaluation/d1_m7_scorer_input_2026-12-08.json"


def test_score_synthetic_multi_scope_boundaries_and_multilabel() -> None:
    payload = {
        "dataset_kind": "DEV_OFFLINE",
        "min_support": 1,
        "scopes": [
            {"scope_id": "DOC1", "batch": "D1", "session": "DOC1", "role": "ROLE_INDEPENDENT", "document_id": "DOC1", "length": 100},
            {"scope_id": "DOC2", "batch": "D1", "session": "DOC2", "role": "ROLE_INDEPENDENT", "document_id": "DOC2", "length": 100},
        ],
        "gold": [
            {"scope_id": "DOC1", "clause_id": "G1", "start": 0, "end": 20, "labels": ["JOB_INFO"], "primary_label": "JOB_INFO", "original_index": 0},
            {"scope_id": "DOC1", "clause_id": "G2", "start": 25, "end": 50, "labels": ["LEAVE"], "primary_label": "LEAVE", "original_index": 1},
            {
                "scope_id": "DOC2", "clause_id": "G3", "start": 0, "end": 30,
                "labels": ["TERMINATION"], "primary_label": "TERMINATION", "original_index": 0,
            },
        ],
        "predictions": [
            {"scope_id": "DOC1", "clause_id": "P1", "start": 0, "end": 20, "labels": ["JOB_INFO"], "original_index": 0, "origin": "MODEL"},
            {
                "scope_id": "DOC1", "clause_id": "P2", "start": 25, "end": 48,
                "labels": ["LEAVE", "WORKING_TIME"], "original_index": 1, "origin": "MODEL",
            },
            {"scope_id": "DOC2", "clause_id": "P3", "start": 60, "end": 80, "labels": ["OTHER"], "original_index": 0, "origin": "FALLBACK_OTHER"},
        ],
    }
    rep = score(payload)
    assert rep["status"] == "PASS"
    assert rep["metrics"]["micro"]["tp"] == 2
    assert rep["metrics"]["micro"]["fp"] == 2
    assert rep["metrics"]["micro"]["fn"] == 1
    assert rep["diagnostics"]["boundary_counts"] == {
        "EXACT": 1,
        "SHIFTED": 1,
        "GOLD_UNMATCHED": 1,
        "PRED_UNMATCHED": 1,
    }
    assert rep["diagnostics"]["label_status_counts"] == {
        "EXACT_SET": 1,
        "DIFFERENT_SET": 1,
        "UNPAIRED": 2,
    }
    assert rep["diagnostics"]["primary"]["correct"] == 2
    assert rep["diagnostics"]["primary"]["denominator"] == 3
    assert rep["diagnostics"]["mean"]["fallback_other"]["clauses"] == 1
    assert len(rep["alignment"]) == 4


def test_score_reproduces_d1_saved_m7_report_when_submodule_available() -> None:
    if not SUBMODULE_D1_INPUT.is_file():
        pytest.skip("D1 saved scorer input not yet present in submodule")
    payload = json.loads(SUBMODULE_D1_INPUT.read_text(encoding="utf-8"))
    rep = score(payload)
    assert rep["metrics"]["micro"]["tp"] == 123
    assert rep["metrics"]["micro"]["fp"] == 71
    assert rep["metrics"]["micro"]["fn"] == 51
    assert rep["metrics"]["micro"]["f1"] == pytest.approx(0.6684782608695652)
    assert rep["metrics"]["macro"]["f1"]["value"] == pytest.approx(0.6553485441850754)
    assert rep["diagnostics"]["primary"]["accuracy"] == pytest.approx(121 / 174)
    assert rep["diagnostics"]["boundary_counts"] == {
        "SHIFTED": 106,
        "GOLD_UNMATCHED": 37,
        "PRED_UNMATCHED": 41,
        "EXACT": 31,
    }
    assert len(rep["alignment"]) == 215
