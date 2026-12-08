"""Unit tests for X-26 Leave-One-Group-Out (similarity_group) D1 evaluation."""

from __future__ import annotations

import copy

import pytest

from ai_pipeline.evaluation.x26_d1_logo import evaluate_d1_x26_logo


def _sample_d1_payload() -> dict:
    return {
        "dataset_kind": "DEV_OFFLINE",
        "min_support": 1,
        "scopes": [
            {"scope_id": "HDLD001", "document_id": "HDLD001", "length": 100},
            {"scope_id": "HDLD002", "document_id": "HDLD002", "length": 100},
            {"scope_id": "HDLD003", "document_id": "HDLD003", "length": 100},
            {"scope_id": "HDLD004", "document_id": "HDLD004", "length": 100},
        ],
        "gold": [
            {"scope_id": "HDLD001", "clause_id": "C1", "start": 0, "end": 20, "labels": ["JOB_INFO"], "primary_label": "JOB_INFO"},
            {"scope_id": "HDLD002", "clause_id": "C2", "start": 0, "end": 20, "labels": ["JOB_INFO"], "primary_label": "JOB_INFO"},
            {"scope_id": "HDLD003", "clause_id": "C3", "start": 0, "end": 20, "labels": ["LEAVE"], "primary_label": "LEAVE"},
            {"scope_id": "HDLD004", "clause_id": "C4", "start": 0, "end": 20, "labels": ["TERMINATION"], "primary_label": "TERMINATION"},
        ],
        "predictions": [
            {"scope_id": "HDLD001", "clause_id": "P1", "start": 0, "end": 20, "labels": ["JOB_INFO"], "origin": "MODEL"},
            {"scope_id": "HDLD002", "clause_id": "P2", "start": 0, "end": 20, "labels": ["JOB_INFO"], "origin": "MODEL"},
            {"scope_id": "HDLD003", "clause_id": "P3", "start": 0, "end": 20, "labels": ["LEAVE"], "origin": "MODEL"},
            {"scope_id": "HDLD004", "clause_id": "P4", "start": 0, "end": 20, "labels": ["OTHER"], "origin": "MODEL"},
        ],
    }


def test_x26_logo_produces_three_similarity_group_folds_and_ci() -> None:
    groups = {"HDLD001": "SIM_A", "HDLD002": "SIM_A", "HDLD003": "SIM_B", "HDLD004": "SIM_C"}
    report = evaluate_d1_x26_logo(_sample_d1_payload(), groups, iterations=200, random_seed=0)
    assert sorted(report["folds"]) == ["SIM_A", "SIM_B", "SIM_C"]
    assert report["folds"]["SIM_A"]["held_out_scopes"] == ["HDLD001", "HDLD002"]
    assert report["folds"]["SIM_A"]["held_out_micro_f1"] == pytest.approx(1.0)
    assert report["folds"]["SIM_C"]["held_out_micro_f1"] == pytest.approx(0.0)
    assert report["bootstrap_95_ci"]["micro_f1"]["cluster_count"] == 3
    assert report["bootstrap_95_ci"]["micro_f1"]["valid_replicate_count"] == 200
    assert report["c5_status"] == "NOT_MEASURABLE"
    assert report["c6_status"] == "OPEN"


def test_x26_logo_rejects_hdld005_or_test_leakage() -> None:
    groups = {"HDLD001": "SIM_A", "HDLD002": "SIM_A", "HDLD003": "SIM_B", "HDLD004": "SIM_C", "HDLD005": "SIM_D"}
    leaked = copy.deepcopy(_sample_d1_payload())
    leaked["scopes"].append({"scope_id": "HDLD005", "document_id": "HDLD005", "length": 100})
    with pytest.raises(ValueError, match="Non-D1"):
        evaluate_d1_x26_logo(leaked, groups)
