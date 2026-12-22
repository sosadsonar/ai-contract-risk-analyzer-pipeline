"""Unit tests for upgraded AI-as-a-Judge agreement metrics (Cohen's kappa + Gwet's AC1) and stratified sampler."""

from __future__ import annotations

import json
from pathlib import Path

from evaluation.nhom6.ai_judge_agreement import _agreement, build_items_from_results


def test_agreement_computes_gwet_ac1_under_high_prevalence():
    # Prevalence paradox: both judges agree OK on 36/40 (90%), disagree on 4/40.
    a = {f"id_{i}": ("OK" if i < 38 else "PART") for i in range(40)}
    b = {f"id_{i}": ("OK" if i < 36 else "PART") for i in range(40)}
    res = _agreement(a, b)
    assert res["n"] == 40
    assert res["matches"] == 38
    assert res["agreement"] == 0.95
    assert res["gwet_ac1"] > 0.90


def test_build_items_from_results_stratifies_and_projects_recommendations(tmp_path: Path):
    fixture = Path(__file__).resolve().parents[2] / "backend/app/session/fixtures/mock_final_result_v1.json"
    raw = json.loads(fixture.read_text(encoding="utf-8"))
    (tmp_path / "sample_EMPLOYEE.json").write_text(json.dumps({"result": raw}), encoding="utf-8")
    items = build_items_from_results(tmp_path, limit=10)
    assert len(items) == len(raw["risks"])
    assert items[0]["role"] == "EMPLOYEE"
    assert items[0]["target"]
    assert "recommendation" in items[0]["finding"]
