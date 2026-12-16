"""Unit tests for the offline TDD Appendix D pre-demo checklist checker."""

from __future__ import annotations

from scripts.check_tdd_appendix_d import run_checks


def test_tdd_appendix_d_covers_all_15_categories_honestly() -> None:
    report = run_checks()
    assert report["total_categories"] == 15
    assert report["counts"]["FAIL"] == 0

    by_cat = {item["category"]: item for item in report["items"]}
    expected_categories = {
        "Schema",
        "Privacy",
        "Span",
        "Corpus",
        "Graph",
        "LLM",
        "State",
        "Performance",
        "Cost",
        "Deployment",
        "No persistence",
        "Export",
        "Frontend",
        "Eval",
        "Locked test",
    }
    assert set(by_cat) == expected_categories
    # Honesty checks: unapproved v2 DRAFT corpus and unmeasured C5/OI-10 must not be falsely marked PASS
    assert by_cat["Corpus"]["status"] == "PENDING_HUMAN_OR_LIVE_SIGN_OFF"
    assert by_cat["Eval"]["status"] == "PENDING_HUMAN_OR_LIVE_SIGN_OFF"
    assert "NOT_MEASURABLE" in by_cat["Eval"]["notes"]
    assert "X-25" in by_cat["Corpus"]["notes"]
