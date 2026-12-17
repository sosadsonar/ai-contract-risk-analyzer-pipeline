"""Offline unit tests for X-27 M10 D3 contradiction runner."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from ai_pipeline.evaluation.m10_d3_runner import (
    DEFAULT_D3_DIR,
    run_m10_d3_evaluation,
)
from scripts.run_m10_d3_evaluation import DEFAULT_OUTPUT


def _write_mini_d3_pack(target: Path) -> None:
    files = {
        "CONFIG.json": json.dumps({"scorer_reference_sha256": "0" * 64}),
        "INFERENCE_INPUT.json": json.dumps({
            "schema_version": "d3_mini",
            "documents": [
                {"document_id": "D3_MINI_001"},
                {"document_id": "D3_MINI_002"},
            ],
        }),
        "PAIR_OUTPUT.json": json.dumps({
            "predictions": [
                {"document_id": "D3_MINI_001", "contradictory": True},
                {"document_id": "D3_MINI_002", "contradictory": False},
            ]
        }),
        "PREDICTIONS.json": json.dumps([
            {
                "role": "EMPLOYEE",
                "mode": "graph_off",
                "documents": [
                    {"document_id": "D3_MINI_001", "risks": []},
                    {"document_id": "D3_MINI_002", "risks": []},
                ],
            },
            {
                "role": "EMPLOYEE",
                "mode": "graph_on",
                "documents": [
                    {
                        "document_id": "D3_MINI_001",
                        "risks": [{"clause_id": "cl_0002", "basis_type": "AMBIGUOUS", "related_clause_ids": ["cl_0001"]}],
                    },
                    {"document_id": "D3_MINI_002", "risks": []},
                ],
            },
        ]),
        "RESULT.json": json.dumps({
            "held_out_opened": False,
            "with_pair": {"EMPLOYEE/graph_off": [0, 0], "EMPLOYEE/graph_on": [1, 0]},
            "without_pair_same_risk_calls": {"EMPLOYEE/graph_off": [0, 0], "EMPLOYEE/graph_on": [0, 0]},
        }),
    }
    digests = {}
    for name, body in files.items():
        data = (body + "\n").encode("utf-8")
        (target / name).write_bytes(data)
        digests[name] = hashlib.sha256(data).hexdigest()
    (target / "MANIFEST.json").write_text(
        json.dumps({"scope": "MINI_SYNTHETIC", "files_sha256": digests}) + "\n", encoding="utf-8"
    )


def test_m10_d3_runner_on_inline_synthetic_pack(tmp_path: Path) -> None:
    _write_mini_d3_pack(tmp_path)
    report = run_m10_d3_evaluation(tmp_path, iterations=50, random_seed=0)
    assert report["held_out_opened"] is False
    assert report["documents_count"] == 2
    assert report["m10_brd_primary"]["EMPLOYEE"]["graph_off"]["recall"] == pytest.approx(0.0)
    assert report["m10_brd_primary"]["EMPLOYEE"]["graph_on"]["recall"] == pytest.approx(1.0)
    assert report["m10_brd_primary"]["EMPLOYEE"]["graph_on"]["false_alarm_rate"] == pytest.approx(0.0)
    assert report["m10_fr32_strict_ambiguous"]["EMPLOYEE"]["graph_on"]["detected"] == 1


def test_m10_d3_runner_on_full_submodule_pack() -> None:
    if not (DEFAULT_D3_DIR / "MANIFEST.json").is_file():
        pytest.skip("ai_pipeline/data submodule not checked out")
    report = run_m10_d3_evaluation(DEFAULT_D3_DIR)
    assert report["documents_count"] == 20
    assert report["contradictory_pairs"] == 10
    assert report["control_pairs"] == 10
    assert report["expected_locked_scorer_sha256_match"] is True
    for role in ("EMPLOYEE", "EMPLOYER"):
        assert report["m10_brd_primary"][role]["graph_off"]["detected"] == 0
        assert report["m10_brd_primary"][role]["graph_on"]["detected"] == 10
        assert report["m10_brd_primary"][role]["graph_on"]["false_alarms"] == 0
        assert report["m10_fr32_strict_ambiguous"][role]["graph_on"]["detected"] == 10


def test_m10_d3_saved_report_contract_without_submodule() -> None:
    assert DEFAULT_OUTPUT.is_file()
    saved = json.loads(DEFAULT_OUTPUT.read_text(encoding="utf-8"))
    assert saved["held_out_opened"] is False
    assert saved["documents_count"] == 20
    assert saved["m10_brd_primary"]["EMPLOYEE"]["graph_on"]["recall"] == pytest.approx(1.0)
    assert saved["m10_brd_primary"]["EMPLOYER"]["graph_on"]["recall"] == pytest.approx(1.0)


@pytest.mark.parametrize("case", ["missing_hash", "missing_control", "duplicate_mode", "no_predictions", "bad_bool"])
def test_d3_rejects_incomplete_or_ambiguous_evidence(tmp_path, case):
    _write_mini_d3_pack(tmp_path)
    manifest = tmp_path / "MANIFEST.json"
    meta = json.loads(manifest.read_bytes())
    hashes = meta["files_sha256"]
    if case == "missing_hash":
        del hashes["PREDICTIONS.json"]
    else:
        path = tmp_path / ("PAIR_OUTPUT.json" if case == "bad_bool" else "PREDICTIONS.json")
        data = json.loads(path.read_bytes())
        if case == "missing_control":
            data[0]["documents"].pop()
        elif case == "duplicate_mode":
            data.append(data[0])
        elif case == "no_predictions":
            data.clear()
        else:
            data["predictions"][0]["contradictory"] = "false"
        path.write_bytes(json.dumps(data).encode())
        hashes[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest.write_bytes(json.dumps(meta).encode())
    with pytest.raises(ValueError):
        run_m10_d3_evaluation(tmp_path, iterations=10)
