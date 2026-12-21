from dataclasses import replace

import pytest
from app.ai.risk_adapter import RelatedClause, RiskItemIn, RiskItemOut, _local_response_schema, finalize_items, semantic_problems
from app.clause.context_resolver import resolve_risk_context
from app.clause.graph_builder import ClauseEdge, ClauseGraph
from app.core.enums import ClauseEdgeType
from jsonschema import Draft202012Validator

DIRECT = "BLLD2019:art107:cl2:pta"
EXCEPTION = "BLLD2019:art108"
HOURS = "WORKING_HOURS_OVERTIME"
WRONG = "UNILATERAL_CHANGE"
SOURCE = "Nhân viên bắt buộc làm thêm giờ để hoàn tất đơn hàng dù đã từ chối."
ITEM = RiskItemIn("cl_0001", SOURCE, ["WORKING_TIME"], [DIRECT, EXCEPTION])
OUT = RiskItemOut(ITEM.clause_id, "LEGAL_VIOLATION", [WRONG], [EXCEPTION], "SUPPORTED", "Nghĩa vụ làm thêm áp dụng kể cả khi nhân viên không đồng ý.")


def test_masked_time_anchor():
    a, b, c = ("cl_0001", "cl_0002", "cl_0003")
    graph = ClauseGraph((a, b, c), (ClauseEdge(a, b, ClauseEdgeType.NEXT), ClauseEdge(c, b, ClauseEdgeType.REFERS_TO)))
    masked = {
        a: "8.4. <NAME>___ chốt sổ vào ngày làm việc bình thường.",
        b: "8.5. Làm thêm trong ngày đó.",
        c: "9.1. Trả tiền làm thêm theo khoản 8.5.",
    }
    ctx, trace = resolve_risk_context(c, graph, masked, {})
    assert [(x.clause_id, x.relation) for x in ctx] == [(b, "REFERS_TO"), (a, "COMMON_TIME_ANCHOR")]
    assert ctx[1].masked_text == masked[a] and "<NAME>" not in str(trace.to_dict())
    small, t = resolve_risk_context(c, graph, masked, {}, max_context_chars=len(masked[b]))
    assert len(small) == 1 and t.truncated
    for change in [{a: "7.4. Chốt sổ vào ngày thường."}, {b: "8.5. Làm thêm theo lịch."}, {a: "8.4. Tiền lương theo ngày thường."}]:
        assert len(resolve_risk_context(c, graph, {**masked, **change}, {})[0]) == 1


@pytest.mark.parametrize("role", ["EMPLOYEE", "EMPLOYER"])
@pytest.mark.parametrize("labels,ids", [([WRONG], [EXCEPTION]), ([WRONG], [DIRECT]), ([HOURS], [EXCEPTION])])
def test_misclassified_compulsion_goes_to_review(role, labels, ids):
    out = replace(OUT, risk_labels=labels, citation_ids=ids)
    errors = semantic_problems(role, [out], [ITEM])
    assert errors and SOURCE not in str(errors)
    fixed = finalize_items(role, [out], [ITEM])[0]
    assert fixed.need_review and not fixed.citation_ids and fixed.sanitized
    assert fixed.evidence_status == "INSUFFICIENT_EVIDENCE" and fixed.explanation != out.explanation


@pytest.mark.parametrize(
    "source",
    [
        "Không bắt buộc làm thêm giờ.",
        "Người lao động không bị bắt buộc làm thêm giờ.",
        "Bắt buộc làm thêm giờ trong tình huống thiên tai.",
        "Công ty đơn phương thay đổi ca làm và bắt buộc làm thêm giờ.",
        "Làm thêm nếu đồng ý.",
        "Phụ cấp bắt buộc cho người làm thêm giờ.",
    ],
)
def test_not_an_isolated_consent_issue(source):
    assert not semantic_problems("EMPLOYEE", [OUT], [replace(ITEM, masked_text=source)])


def test_right_label_and_source_or_abstain():
    ok = replace(OUT, risk_labels=[HOURS], citation_ids=[DIRECT])
    assert not semantic_problems("EMPLOYEE", [ok], [ITEM])
    assert not semantic_problems("EMPLOYEE", [replace(ok, evidence_status="INSUFFICIENT_EVIDENCE", citation_ids=[])], [ITEM])
    assert semantic_problems("EMPLOYEE", [ok], [replace(ITEM, candidate_ids=[EXCEPTION])])


@pytest.mark.parametrize("has_candidates", [False, True])
def test_local_evidence_schema(has_candidates):
    row = replace(
        ITEM,
        candidate_ids=[DIRECT] if has_candidates else [],
        related_clauses=[RelatedClause("cl_0002", "COMMON_TIME_ANCHOR", "ngày"), RelatedClause("cl_0003", "REFERS_TO", "ca")],
    )
    schema = Draft202012Validator(_local_response_schema([row]))

    def valid(status, ids, related=()):
        item = dict(OUT.to_dict(), evidence_status=status, citation_ids=ids, related_clause_ids=list(related))
        return schema.is_valid(dict(schema_version="risk_output_v2", items=[item]))

    assert valid("INSUFFICIENT_EVIDENCE", [])
    assert not valid("INSUFFICIENT_EVIDENCE", [DIRECT])
    assert not valid("SUPPORTED", [])
    assert not valid("SUPPORTED", [EXCEPTION])
    assert not valid("SUPPORTED", [DIRECT], ["cl_0002"])
    assert valid("SUPPORTED", [DIRECT], ["cl_0003"]) == has_candidates


def test_exact5_runner_accepts_native_singleton_schema():
    from scripts.c_exact5 import constrained

    native = _local_response_schema([ITEM])
    assert constrained(native, ITEM.to_payload()) == native


def test_missing_direct_and_duration_scopes():
    source = replace(ITEM, candidate_ids=[EXCEPTION])
    assert semantic_problems("EMPLOYEE", [OUT], [source])
    assert semantic_problems("EMPLOYEE", [replace(OUT, risk_labels=[HOURS])], [source])
    assert not semantic_problems("EMPLOYEE", [replace(OUT, risk_labels=[HOURS])], [replace(ITEM, masked_text="Bắt buộc làm thêm 6 giờ/ngày.")])


def test_pay_base_is_not_time_context():
    a, b, c = ("cl_0001", "cl_0002", "cl_0003")
    graph = ClauseGraph((a, b, c), (ClauseEdge(a, b, ClauseEdgeType.NEXT), ClauseEdge(c, b, ClauseEdgeType.REFERS_TO)))
    masked = {
        a: "8.4. Tiền lương của công việc đang làm vào ngày làm việc bình thường.",
        b: "8.5. Làm thêm trong ngày đó.",
        c: "9.1. Trả tiền làm thêm theo khoản 8.5.",
    }
    assert len(resolve_risk_context(c, graph, masked, {})[0]) == 1
