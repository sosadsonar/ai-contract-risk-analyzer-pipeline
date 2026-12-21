"""Review-only schema proposal. Not connected to the API, a provider, the UI, or export."""

from copy import deepcopy

from compare import SCHEMA
from jsonschema import Draft202012Validator


def draft():
    schema = deepcopy(SCHEMA)
    schema["$id"] = "urn:nhom6:proposal:final_result_v2"
    schema["title"] = "Proposed final_result_v2 (not approved)"
    schema["properties"]["schema_version"] = {"const": "final_result_v2"}
    risk = schema["$defs"]["risk"]
    risk["properties"]["recommendation"] = {
        "type": "object",
        "additionalProperties": False,
        "required": ["action", "suggested_text"],
        "properties": {key: {"type": "string", "pattern": r"\S"} for key in ("action", "suggested_text")},
    }
    risk["allOf"].append(
        {
            "if": {"required": ["recommendation"]},
            "then": {"properties": {"evidence_status": {"const": "SUPPORTED"}}, "not": {"required": ["needs_review"]}},
        }
    )
    return schema


def allowed(role, risk, suggestion, checks):
    """Contract example only. Checks model independent trusted verification, not end-user input."""
    schema = draft()
    validator = Draft202012Validator({"$defs": schema["$defs"], "$ref": "#/$defs/risk"})
    return (
        role in ("EMPLOYEE", "EMPLOYER")
        and role == checks.get("role")
        and checks.get("verified") is True
        and checks.get("pii_clear") is True
        and risk.get("clause_id") == checks.get("clause_id")
        and risk.get("citation_ids") == checks.get("sources")
        and checks.get("approved_copy") == suggestion
        and validator.is_valid(dict(risk, recommendation=suggestion))
    )
