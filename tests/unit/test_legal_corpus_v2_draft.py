"""Tests for the staged legal corpus v2 RC1 draft (X-24, art125->art126, X-29 ND 293/2025)."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest
from app.domain.errors import LegalCorpusConflict
from app.legal.baseline_retriever import BaselineRetriever
from app.legal.corpus_loader import load_corpus
from app.legal.data_graph import DataGraph, get_candidates

ROOT = Path(__file__).resolve().parents[2]
V2_DRAFT = ROOT / "data" / "legal_corpus_v2_draft"


def test_v2_draft_fails_closed_without_allow_draft() -> None:
    with pytest.raises(LegalCorpusConflict, match="awaits Data/Legal reviewer sign-off"):
        load_corpus(V2_DRAFT, allow_draft=False)


def test_v2_draft_structure_x24_uniform_metadata_and_nd293() -> None:
    for name in ("manifest.yaml", "provisions.jsonl", "edges.jsonl", "label_map.yaml"):
        assert b"\r\n" not in (V2_DRAFT / name).read_bytes(), f"{name} must use LF line endings"

    corpus = load_corpus(V2_DRAFT, allow_draft=True)
    assert corpus.release_status == "DRAFT"
    assert corpus.corpus_version == "legal_corpus_2026-12-08_n2_v2_rc1_draft"
    assert corpus.graph_version == "data_graph_2026-12-08_n2_v2_rc1"
    assert len(corpus.provisions) == 192
    assert len(corpus.edges) == 71

    by_id = {p.citation_id: p for p in corpus.provisions}
    assert len(by_id) == 192

    # Uniform (document_name, version) per document_id
    doc_meta: dict[str, set[tuple[str, str]]] = defaultdict(set)
    for p in corpus.provisions:
        doc_meta[p.document_id].add((p.document_name, p.version))
    for doc_id, pairs in doc_meta.items():
        assert len(pairs) == 1, f"Inconsistent metadata for {doc_id}: {pairs}"

    # X-24: art130 and art124 heading-only, absent from label_map; art124 split into cl1..cl4
    assert by_id["BLLD2019:art130"].content == "Điều 130. Xử lý bồi thường thiệt hại"
    assert "BLLD2019:art130" not in corpus.label_map["EMPLOYEE_OBLIGATIONS_DISCIPLINE"]
    assert by_id["BLLD2019:art124"].content == "Điều 124. Hình thức xử lý kỷ luật lao động"
    assert "BLLD2019:art124" not in corpus.label_map["EMPLOYEE_OBLIGATIONS_DISCIPLINE"]
    for cl in ("1", "2", "3", "4"):
        cid = f"BLLD2019:art124:cl{cl}"
        assert cid in by_id
        assert corpus.label_map["EMPLOYEE_OBLIGATIONS_DISCIPLINE"][cid] == 0.98

    # Article 126 verbatim + REFERS_TO edge from art125:cl3
    assert "đương nhiên được xóa kỷ luật" in by_id["BLLD2019:art126"].content
    edges = {(e.from_citation_id, e.to_citation_id, e.edge_type, e.origin) for e in corpus.edges}
    assert ("BLLD2019:art125:cl3", "BLLD2019:art126", "REFERS_TO", "MANUAL") in edges

    # Decree 293/2025 Region IV minimum wage (X-29)
    nd293 = by_id["ND293_2025:art3:cl1"]
    assert nd293.effective_from == date(2026, 1, 1)
    assert "Vùng IV | 3.700.000 | 17.800" in nd293.content
    assert corpus.label_map["COMPENSATION_BENEFITS"]["ND293_2025:art3:cl1"] == 0.85


def test_v2_draft_retrieval_checks_and_hold_receipt() -> None:
    corpus = load_corpus(V2_DRAFT, allow_draft=True)
    cfg = SimpleNamespace(
        RETRIEVAL_FINAL_K=8,
        GRAPH_MAX_NEIGHBORS_PER_SEED=4,
        GRAPH_MAX_CHILDREN_PER_SEED=2,
        DATA_GRAPH_ENABLED=True,
        GRAPH_MIN_BASELINE_BACKUPS=2,
        GRAPH_UNFOLD_GUIDED_CLAUSES=True, GRAPH_STEM_UNFOLD_ENABLED=True,
    )
    retriever = BaselineRetriever(corpus, allow_draft=True)
    graph = DataGraph(corpus, allow_draft=True)

    disc_hits, disc_fb = get_candidates(
        retriever,
        graph,
        "Công ty kỷ luật bằng hình thức chuyển công tác. Người lao động tái phạm trong thời gian chưa xóa kỷ luật sẽ bị sa thải.",
        ["EMPLOYEE_OBLIGATIONS_DISCIPLINE"],
        date(2026, 12, 6),
        cfg,
    )
    disc_ids = [h.citation_id for h in disc_hits]
    assert not disc_fb
    assert {"BLLD2019:art124:cl4", "BLLD2019:art125:cl3", "BLLD2019:art126"} <= set(disc_ids)

    min_wage_hits, min_wage_fb = get_candidates(
        retriever,
        graph,
        "Mức lương cơ bản tháng theo hợp đồng là 3.400.000 đồng/tháng tại địa bàn vùng IV.",
        ["COMPENSATION_BENEFITS"],
        date(2026, 12, 6),
        cfg,
    )
    assert not min_wage_fb
    assert min_wage_hits[0].citation_id == "ND293_2025:art3:cl1"

    receipt = json.loads((V2_DRAFT / "RECEIPT.json").read_text(encoding="utf-8"))
    assert receipt["release_status"] == "DRAFT"
    assert receipt["hold_preserved"]["BR-011"]["status"] == "HOLD"
    assert receipt["hold_preserved"]["BR-015"]["status"] == "HOLD"
    assert receipt["C5"] == "NOT_MEASURABLE"
    assert receipt["C6"] == "OPEN"
