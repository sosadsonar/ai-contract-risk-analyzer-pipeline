from types import SimpleNamespace

from jsonschema import Draft202012Validator

from scripts.c_exact5 import CASES, constrained, score


def test_exact5_requires_matching_label_and_supported_target_in_same_alert():
    clauses = []
    candidates = {}
    risks = []
    for i, (marker, label, ref) in enumerate(CASES):
        cid = f"cl_{i + 1:04}"
        target = "BLLD2019:art" + ref
        clauses.append(dict(clause_id=cid, original_text=marker))
        candidates[cid] = [target]
        risks.append(dict(clause_id=cid, risk_labels=[label], citation_ids=[target], evidence_status="SUPPORTED"))
    # R1 exact. R2 right article but wrong clause. R3 two alerts, neither complete.
    risks[1]["citation_ids"] = ["BLLD2019:art25:cl1"]
    risks.append(dict(risks[2], risk_labels=["CONTRACT_TERM_TYPE"]))
    risks[2]["citation_ids"] = []
    risks[2]["evidence_status"] = "INSUFFICIENT_EVIDENCE"
    # R4 wrong label. R5 missing.
    risks[3]["risk_labels"] = ["PROBATION"]
    risks.pop(4)
    risks.append(dict(risks[0], clause_id="cl_0099"))
    result = dict(status="COMPLETED", role="EMPLOYEE", clauses=clauses, risks=risks)
    art = SimpleNamespace(final_result=result, graph_fallbacks=0, candidates=candidates, risk_output=SimpleNamespace(items=[]))
    got = score(art, "EMPLOYEE")
    assert [got[k] for k in ("rank", "detected", "article", "exact", "extra")] == [5, 3, 2, 1, 1]
    assert [row["exact"] for row in got["cases"]] == [True, False, False, False, False]
    assert all("original_text" not in row for row in got["cases"])


def test_ollama_evidence_constraints_preserve_abstention_and_all_candidates():
    from app.ai.risk_adapter import _local_response_schema

    original = _local_response_schema([SimpleNamespace(clause_id="cl_0001")])
    query = dict(candidate_ids=["A", "B"], related_clauses=[])
    validator = Draft202012Validator(constrained(original, query))
    item = dict(
        clause_id="cl_0001",
        risk_labels=["PROBATION"],
        basis_type="AMBIGUOUS",
        explanation="Cần kiểm tra thêm điều kiện áp dụng.",
        citation_ids=[],
        evidence_status="INSUFFICIENT_EVIDENCE",
    )
    output = dict(schema_version="risk_output_v2", items=[item])
    assert validator.is_valid(dict(output, items=[]))
    assert validator.is_valid(output)
    item["citation_ids"] = ["A"]
    assert not validator.is_valid(output)
    item["evidence_status"] = "SUPPORTED"
    for ids in (["A"], ["B"], ["B", "A"]):
        item["citation_ids"] = ids
        assert validator.is_valid(output)
    for ids in ([], ["C"]):
        item["citation_ids"] = ids
        assert not validator.is_valid(output)
    assert "anyOf" not in original["properties"]["items"]["items"]
