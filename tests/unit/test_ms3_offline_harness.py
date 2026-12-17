"""Offline unit tests for the unified Cổng T7 / MS-3 evaluation harness."""

from __future__ import annotations

import json

import pytest

from scripts.run_ms3_offline_harness import DEFAULT_OUTPUT, run_harness


def test_ms3_offline_harness_passes_all_offline_gates_without_submodule() -> None:
    report = run_harness(allow_missing_submodule=True)
    assert report["held_out_t1_t2_opened"] is False
    assert report["live_paid_llm_called"] is False
    assert report["all_offline_gates_green"] is True
    assert report["metrics"]["M3a_M4_dual_role_pipeline"]["m3a"]["rate"] == pytest.approx(1.0)
    assert report["metrics"]["M3a_M4_dual_role_pipeline"]["m4"]["rate"] == pytest.approx(1.0)
    assert report["metrics"]["M6"]["m6_acceptance_met"] is False
    assert report["metrics"]["M7_X26"]["macro_f1"] == pytest.approx(0.6553485442, rel=1e-6)
    assert report["metrics"]["M8"]["graph_on_recall_at_5"] == pytest.approx(1.0)
    assert report["metrics"]["M10_X27"]["employee_graph_on_recall"] == pytest.approx(1.0)
    assert report["metrics"]["M10_X27"]["employer_graph_on_recall"] == pytest.approx(1.0)
    assert report["tdd_appendix_d_summary"]["FAIL"] == 0


def test_ms3_offline_harness_saved_report_matches_contract() -> None:
    assert DEFAULT_OUTPUT.is_file()
    saved = json.loads(DEFAULT_OUTPUT.read_text(encoding="utf-8"))
    assert saved["all_offline_gates_green"] is True
    assert saved["held_out_t1_t2_opened"] is False
    assert saved["metrics"]["M6"]["m6_acceptance_met"] is False
    assert saved["x25_corpus_v2_draft_audit"]["release_status"] == "APPROVED"


@pytest.mark.parametrize("key,value", [
    ("held_out_opened", True),
    ("expected_locked_scorer_sha256_match", False),
    ("locked_scorer_reference_sha256", "0" * 64),
])
def test_harness_rejects_ineligible_m10_report(monkeypatch, tmp_path, key, value):
    from scripts import run_ms3_offline_harness as harness

    report = json.loads((harness.ROOT / "reports/evaluation/d3_m10_ms3_2026-12-08.json").read_bytes())
    report[key] = value
    (tmp_path / "MANIFEST.json").touch()
    monkeypatch.setattr(harness, "DEFAULT_D3_DIR", tmp_path)
    monkeypatch.setattr(harness, "run_m10_d3_evaluation", lambda _: report)
    assert not harness.run_harness(allow_missing_submodule=True)["all_offline_gates_green"]
