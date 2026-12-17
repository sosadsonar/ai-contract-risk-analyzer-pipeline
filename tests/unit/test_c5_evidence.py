import pytest

from scripts.audit_c5_evidence import audit, historical_bounds


def packet(n=50):
    expected = {"HDLD001": [f"cl_{i:04d}" for i in range(n)]}
    rows = [
        {"scope_id": "HDLD001", "clause_id": cid, "attempt": 1, "clause_labels": ["OTHER"], "run_id": "dev-01", "prompt": "v05", "token_budget": 768}
        for cid in expected["HDLD001"]
    ]
    return expected, rows


def test_threshold_is_strict_and_not_signoff():
    expected, rows = packet()
    rows[0]["clause_labels"].append("JOB_INFO")
    assert audit(expected, rows)["above_two_percent"] is False
    rows[1]["clause_labels"].append("JOB_INFO")
    assert audit(expected, rows)["above_two_percent"] is True


@pytest.mark.parametrize(
    "key,value",
    [
        ("attempt", 2),
        ("scope_id", "HDLD005"),
        ("run_id", "other"),
        ("token_budget", 2048),
        ("prompt", "other"),
        ("clause_labels", ["OTHER", "BAD"]),
        ("clause_labels", ["OTHER", "OTHER"]),
    ],
)
def test_reject_ineligible_rows(key, value):
    expected, rows = packet()
    rows[1][key] = value
    with pytest.raises(ValueError):
        audit(expected, rows)


def test_missing_or_duplicate_does_not_score():
    expected, rows = packet()
    with pytest.raises(ValueError):
        audit(expected, rows[:-1])
    with pytest.raises(ValueError):
        audit(expected, rows + [rows[0]])


def test_historical_result_is_not_decidable():
    result = historical_bounds(178, 138, 0)
    assert result["first_count_above_two_percent"] == 4
    assert result["possible_mixed"] == [0, 40]
    assert result["status"] == "NOT_MEASURABLE"
