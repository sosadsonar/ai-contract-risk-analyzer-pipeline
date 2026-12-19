import json
import sys

import pytest

from scripts import ms3_gate_policy as policy
from scripts import run_ms3_offline_harness as harness


@pytest.fixture(scope="module")
def baseline():
    result = harness.run_harness(allow_missing_submodule=True)
    assert result["all_offline_gates_green"]
    assert result["acceptance_status"] == "PENDING"
    assert set(result["offline_gates"]) == policy.REQUIRED
    return result


@pytest.mark.parametrize("gate", sorted(policy.REQUIRED))
@pytest.mark.parametrize("status", ["FAIL", "PENDING", "ERROR", "NOT_EVALUATED", None])
def test_every_required_gate_blocks(baseline, gate, status):
    scores = dict(reversed(list(baseline["offline_gates"].items())))
    assert policy.aggregate(scores)
    if status is None:
        del scores[gate]
    else:
        scores[gate] = status
    assert not policy.aggregate(scores)


@pytest.mark.parametrize("key,path,value", [
    ("M1", "M1.synthetic_f1", 0),
    ("M2_M2b", "M2_M2b.negative_control_passed", False),
    ("M2_M2b", "M2_M2b.synthetic_basis_type_accuracy", 0),
    ("M3a_M4", "M3a_M4_dual_role_pipeline.roles.EMPLOYER.contains_non_bmp", False),
    ("M3a_M4", "M3a_M4_dual_role_pipeline.m3a.total", 0),
    ("M3a_M4", "M3a_M4_dual_role_pipeline.m4.total", 0),
    ("M5", "M5.total", 0),
    ("M6_framework", "M6.framework_kappa", 0),
    ("M7", "M7_X26.schema_version", "obsolete"),
    ("M7", "M7_X26.macro_f1", float("nan")),
    ("M8", "M8.coverage", 0.5),
    ("M8", "M8.fallback_case_ids", ["test"]),
    ("M9", "M9.advice_lint_detected", False),
    ("M9", "M9.synthetic_correct_rate", 0),
    ("M10_reproduction", "M10_X27.evidence_valid", False),
])
def test_metric_evidence_propagates(baseline, key, path, value, monkeypatch):
    row = baseline["metrics"]
    *parents, leaf = path.split(".")
    for parent in parents:
        row = row[parent]
    monkeypatch.setitem(row, leaf, value)
    scores = policy.evaluate_gates(baseline, "PASS")
    assert scores[key] == "FAIL" and not policy.aggregate(scores)


def test_no_invented_threshold_for_dev(baseline, monkeypatch):
    monkeypatch.setitem(baseline["metrics"]["M8"], "graph_on_recall_at_5", 0.25)
    assert policy.aggregate(policy.evaluate_gates(baseline, "PASS"))
    data = json.loads((harness.DEFAULT_OUTPUT.parent / "d3_m10_ms3_2026-12-08.json").read_bytes())
    row = data["m10_brd_primary"]["EMPLOYEE"]["graph_on"]
    row.update(detected=0, recall=0, false_alarms=1, false_alarm_rate=1/data["control_pairs"])
    assert policy.valid_reproduction(data)
    row["false_alarm_rate"] = None
    assert not policy.valid_reproduction(data)


@pytest.mark.parametrize("body,expected", [(None, "NOT_EVALUATED"), (b"bad", "ERROR"), (b"{}", "ERROR")])
def test_oi03_missing_or_broken(tmp_path, monkeypatch, body, expected):
    path = tmp_path / "scope.json"
    if body:
        path.write_bytes(body)
    monkeypatch.setattr(harness, "OI03_PATH", path)
    result = harness.run_harness(allow_missing_submodule=True)
    assert result["offline_gates"]["OI03"] == expected
    assert not result["all_offline_gates_green"]


def test_no_submodule_and_cli_exit(tmp_path, monkeypatch):
    monkeypatch.setattr(harness, "DEFAULT_D3_DIR", tmp_path)
    monkeypatch.setattr(harness, "DEFAULT_X26_INPUT", tmp_path / "absent")
    cached = harness.run_harness(allow_missing_submodule=True)
    for key in ("M7_X26", "M10_X27"):
        assert cached["metrics"][key]["source"] == "committed_report"
    assert cached["all_offline_gates_green"]
    output = tmp_path / "out.json"
    monkeypatch.setattr(sys, "argv", ["run", "--output", str(output)])
    assert harness.main() == 1
    assert json.loads(output.read_bytes())["offline_gates"]["collection"] == "ERROR"
