"""Private design tests. No user-facing feature flag or change to schema v1."""

import pytest
from compare import SCHEMA
from delta1 import allowed, draft
from jsonschema import Draft202012Validator


def test_v1_unchanged():
    assert "recommendation" not in SCHEMA["$defs"]["risk"]["properties"]
    candidate = draft()
    Draft202012Validator.check_schema(candidate)
    assert "recommendation" not in SCHEMA["$defs"]["risk"]["properties"]
    assert candidate["properties"]["schema_version"] == {"const": "final_result_v2"}


@pytest.mark.parametrize("kind", ["valid", "blank", "extra", "review", "insufficient", "role", "id", "source", "pii", "unverified"])
def test_proposal_requires_independent_review(kind):
    risk = dict(
        clause_id="cl_1234",
        risk_labels=["BONUS_BENEFITS"],
        severity="MEDIUM",
        risk_basis=[dict(label="BONUS_BENEFITS", basis_type="AMBIGUOUS")],
        citation_ids=["x"],
        explanation="Điều kiện chi trả chưa rõ.",
        evidence_status="SUPPORTED",
    )
    suggestion = dict(action="Làm rõ tiêu chí", suggested_text="Hai bên xác nhận tiêu chí bằng văn bản.")
    if kind == "blank":
        suggestion["action"] = "  "
    if kind == "extra":
        suggestion["other"] = True
    if kind == "review":
        risk["needs_review"] = True
    if kind == "insufficient":
        risk.update(evidence_status="INSUFFICIENT_EVIDENCE", citation_ids=[], severity=None)
    checks = dict(role="EMPLOYEE", clause_id="cl_1234", sources=["x"], pii_clear=True, verified=True)
    checks["approved_copy"] = suggestion.copy()
    assert not allowed("EMPLOYEE", risk, dict(suggestion, action="Sửa nội dung sau khi duyệt"), checks)
    if kind == "role":
        checks["role"] = "EMPLOYER"
    if kind == "id":
        checks["clause_id"] = "cl_1235"
    if kind == "source":
        checks["sources"] = ["y"]
    if kind == "pii":
        checks["pii_clear"] = False
    if kind == "unverified":
        checks["verified"] = False
    assert allowed("EMPLOYEE", risk, suggestion, checks) == (kind == "valid")
