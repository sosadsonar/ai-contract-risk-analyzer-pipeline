import copy
import json
from pathlib import Path

import pytest
from app.result.drafts import project
from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[2]


def validator():
    schema = json.loads((ROOT / "ai_pipeline/schemas/final_result_v2.json").read_text("utf8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


def payload():
    d = json.loads((ROOT / "backend/app/session/fixtures/mock_final_result_v1.json").read_text("utf8"))
    return project(d)


def test_optional_recommendation_preserves_v1_fields():
    d = payload()
    v = validator()
    assert not list(v.iter_errors(d))
    d["risks"][0]["recommendation"] = dict(action="Đề nghị làm rõ.", suggested_text="Hai bên thỏa thuận bằng văn bản.")
    assert not list(v.iter_errors(d))
    assert "recommendation" not in payload()["risks"][0] or isinstance(payload()["risks"][0]["recommendation"], dict)
    v1 = json.loads((ROOT / "ai_pipeline/schemas/final_result_v1.json").read_text("utf8"))
    assert list(Draft202012Validator(v1).iter_errors(d))


@pytest.mark.parametrize("value", [None, {}, {"action": "a"}, {"action": " ", "suggested_text": "a"},
                                  {"action": "a", "suggested_text": "b", "extra": "c"}])
def test_invalid_recommendations_rejected(value):
    d = copy.deepcopy(payload())
    d["risks"][0]["recommendation"] = value
    assert list(validator().iter_errors(d))


def test_review_row_cannot_carry_a_suggestion():
    d = payload()
    d["risks"][0].update(needs_review=True, evidence_status="INSUFFICIENT_EVIDENCE", severity=None, citation_ids=[],
                          recommendation=dict(action="a", suggested_text="b"))
    assert list(validator().iter_errors(d))
