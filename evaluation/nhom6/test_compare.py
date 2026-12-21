"""Synthetic controls only. No contract data, network or model."""

from copy import deepcopy
from datetime import date
from pathlib import Path
from uuid import uuid4

import pytest
from app.legal.corpus_loader import load_corpus
from app.risk.citation_validator import effective_provisions
from compare import check_result, compare, read_targets, source_groups

DAY = date(2026, 12, 20)
ROLE = "EMPLOYEE"
SOURCE = "BLLD2019:art26"


@pytest.fixture
def sample():
    corpus = load_corpus(Path("data/legal_corpus_v2_draft"))
    law = effective_provisions(corpus, DAY)
    p = law[SOURCE]
    text = "📄 Khoản A\nKhoản B"
    clauses = [
        dict(clause_id=f"cl_{i:04}", original_text=text[a:b], start_char=a, end_char=b, clause_labels=["COMPENSATION_BENEFITS"])
        for i, (a, b) in enumerate([(0, 10), (10, len(text))], 1)
    ]
    pins = {
        k: "unit"
        for k in __import__("json").loads(Path("ai_pipeline/schemas/final_result_v1.json").read_bytes())["$defs"]["version_pins"]["required"]
    }
    pins.update(temperature=0, corpus_version=corpus.corpus_version, app_commit="a" * 40)
    risk = dict(
        clause_id="cl_0001",
        risk_labels=["PROBATION"],
        risk_basis=[dict(label="PROBATION", basis_type="UNFAVORABLE")],
        severity="LOW",
        explanation="Mức thử việc thấp hơn lương chính thức.",
        evidence_status="SUPPORTED",
        citation_ids=[SOURCE],
    )
    result = dict(
        schema_version="final_result_v1",
        offset_unit="unicode_code_point",
        session_id=str(uuid4()),
        role=ROLE,
        status="COMPLETED",
        analysis_date=str(DAY),
        canonical_text=text,
        clauses=clauses,
        risks=[risk],
        version_pins=pins,
        disclaimer="Đây là kết quả kiểm thử ứng dụng trong phạm vi nhỏ.",
        data_notice="Đây là dữ liệu hoàn toàn giả lập cho kiểm thử.",
        citations=[dict(citation_id=SOURCE, document_name=p.document_name, article=p.article, content=p.content)],
    )
    control = dict(session_id=result["session_id"], role=ROLE, analysis_date=str(DAY), canonical_text=text, version_pins=deepcopy(pins))
    return result, control, law


def test_valid_and_split_source_groups(sample):
    check_result(*sample)
    assert len(source_groups("Điểm a khoản 2 Điều 107 và Điều 108")) == 2
    with pytest.raises(ValueError):
        source_groups("Nguồn chưa xác định")


@pytest.mark.parametrize(
    "bad",
    [
        "role",
        "session_id",
        "analysis_date",
        "canonical_text",
        "pin",
        "span",
        "source",
        "duplicate",
        "review",
        "basis",
        "related",
        "severity",
        "expired",
    ],
)
def test_fail_closed(sample, bad):
    d, control, law = sample
    risk = d["risks"][0]
    if bad in control:
        d[bad] = {"role": "EMPLOYER", "session_id": str(uuid4()), "analysis_date": "2026-12-21", "canonical_text": "x"}[bad]
    elif bad == "pin":
        d["version_pins"]["model_id"] = "other"
    elif bad == "span":
        d["clauses"][0]["end_char"] -= 1
    elif bad == "source":
        d["citations"][0]["content"] = "Sai"
    elif bad == "duplicate":
        d["risks"].append(dict(risk, explanation="Giải thích không trùng."))
    elif bad == "review":
        risk["needs_review"] = True
    elif bad == "basis":
        risk["risk_basis"][0]["label"] = "TERMINATION_SETTLEMENT"
    elif bad == "related":
        risk["related_clause_ids"] = ["cl_0001"]
    elif bad == "severity":
        risk["severity"] = "HIGH"
    elif bad == "expired":
        law.pop(SOURCE)
    with pytest.raises(ValueError):
        check_result(d, control, law)


def test_compare_keeps_extra_unsupported_and_no_card_separate(sample):
    d, _, _ = sample
    target = dict(anchor="Khoản A", label="PROBATION", basis="UNFAVORABLE", level="LOW", sources=[[SOURCE]], link="", number="A")

    def report():
        return compare(d, [target])

    assert report()["rows"][0]["diff"] == []
    d["risks"][0].update(evidence_status="INSUFFICIENT_EVIDENCE", severity=None, citation_ids=[])
    assert "insufficient" in report()["rows"][0]["diff"]
    d["risks"][0]["needs_review"] = True
    assert "review" in report()["rows"][0]["diff"]
    target.update(level="NO_CARD")
    assert "unexpected_card" in report()["rows"][0]["diff"]
    d["risks"][0]["clause_id"] = "cl_0002"
    assert report()["extra"] == ["cl_0002"]
    assert report()["rows"][0]["diff"] == []
    d["canonical_text"] += " Khoản A"
    assert "anchor" in report()["rows"][0]["diff"]


def test_matrix_rejects_duplicate_and_edited_files(tmp_path):
    f = tmp_path / "changed.csv"
    f.write_text("wrong", encoding="utf8")
    with pytest.raises(ValueError):
        read_targets(f)


def test_only_whitespace_gaps_are_diagnostic(sample):
    d, control, law = sample
    first = d["clauses"][0]
    first["end_char"] = 9
    first["original_text"] = d["canonical_text"][:9]
    with pytest.raises(ValueError):
        check_result(*sample)
    assert check_result(*sample, diagnostic=True) == 1
    first["end_char"] = 8
    first["original_text"] = d["canonical_text"][:8]
    with pytest.raises(ValueError):
        check_result(*sample, diagnostic=True)


def test_reject_trace_not_in_request(sample):
    result, receipt, _ = sample
    risk = result["risks"][0]
    risk["related_clause_ids"] = ["cl_0002"]
    receipt["contexts"] = {"cl_0001": {"cl_0002": "COMMON_JOB_INFO"}}
    with pytest.raises(ValueError):
        check_result(*sample)
    receipt["contexts"]["cl_0001"]["cl_0002"] = "NEXT"
    with pytest.raises(ValueError):  # not AMBIGUOUS
        check_result(*sample)


def test_context_without_contradiction(sample):
    d, _, _ = sample
    d["clauses"][1]["original_text"] = "8.1. Lương"
    t = dict(anchor="Khoản A", number="5.7", label="PROBATION", basis="UNFAVORABLE", level="LOW", sources=[[SOURCE]], link="8.1")
    assert "input_context" in compare(d, [t], contexts={})["rows"][0]["diff"]
    assert not compare(d, [t], contexts={"cl_0001": {"cl_0002": "REFERS_TO"}})["rows"][0]["diff"]


def test_no_removal_without_located_injection(sample):
    from challenge import injection_ids

    d, _, _ = sample
    for needle in ["unknown", "Khoản B"]:
        with pytest.raises(ValueError):
            injection_ids(d, [dict(number="1.4", anchor=needle)], {"cl_0001"}, False)
