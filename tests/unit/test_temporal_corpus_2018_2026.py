"""Unit tests for 2018-2026 multi-era legal corpus, REPLACES/AMENDS edges, and contract date extraction."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
import yaml

from app.domain.errors import LegalCorpusConflict
from app.legal.baseline_retriever import BaselineRetriever
from app.legal.corpus_loader import LegalCorpus, LegalEdge, LegalProvision, load_corpus
from app.legal.corpus_validator import validate_corpus
from app.legal.data_graph import DataGraph
from app.legal.temporal import extract_contract_temporal_context

ROOT = Path(__file__).resolve().parents[2]
CORPUS_DIR = ROOT / "data/legal_corpus_2018_2026"


def test_temporal_corpus_loads_validates_and_isolates_eras() -> None:
    corpus = load_corpus(CORPUS_DIR, allow_draft=True)
    validate_corpus(corpus)
    graph = DataGraph(corpus, allow_draft=True)
    retriever = BaselineRetriever(corpus, allow_draft=True)

    assert len(corpus.provisions) >= 1700
    assert len(corpus.edges) >= 100

    # 2018-06-01: BLLD2012, CD2012, ND141_2017 & ND95_2013 active; BLLD2019 & newer decrees excluded
    assert retriever.has_active("BLLD2012:art15", date(2018, 6, 1))
    assert retriever.has_active("CD2012:art1", date(2018, 6, 1))
    assert retriever.has_active("ND141_2017:art3:cl1", date(2018, 6, 1))
    assert retriever.has_active("ND95_2013:art13:cl2", date(2018, 6, 1))
    assert not retriever.has_active("BLLD2019:art13:cl1", date(2018, 6, 1))
    assert not retriever.has_active("CD2024:art1", date(2018, 6, 1))
    assert not retriever.has_active("ND293_2025:art3:cl1", date(2018, 6, 1))
    assert not retriever.has_active("ND12_2022:art17:cl2", date(2018, 6, 1))

    # 2022-01-10: BLLD2019, ND90_2019 & ND28_2020 active; BLLD2012, ND38_2022 & ND12_2022 excluded
    assert retriever.has_active("BLLD2019:art13:cl1", date(2022, 1, 10))
    assert not retriever.has_active("BLLD2012:art15", date(2022, 1, 10))
    assert retriever.has_active("ND90_2019:art3:cl1", date(2022, 1, 10))
    assert retriever.has_active("ND28_2020:art16:cl2", date(2022, 1, 10))
    assert not retriever.has_active("ND38_2022:art3:cl1", date(2022, 1, 10))
    assert not retriever.has_active("ND12_2022:art17:cl2", date(2022, 1, 10))

    # 2024-09-01: ND74_2024, ND12_2022, ND13_2023, TTNCN2007 active
    assert retriever.has_active("ND74_2024:art3:cl1", date(2024, 9, 1))
    assert retriever.has_active("ND12_2022:art17:cl2", date(2024, 9, 1))
    assert retriever.has_active("ND13_2023:art11:cl1", date(2024, 9, 1))
    assert retriever.has_active("TTNCN2007:art1", date(2024, 9, 1))
    assert not retriever.has_active("ND293_2025:art3:cl1", date(2024, 9, 1))
    assert not retriever.has_active("BVDLCN2025:art25:cl1", date(2024, 9, 1))

    # 2026-12-23: only current 2026 laws active; historical laws cause zero noise
    assert retriever.has_active("ND293_2025:art3:cl1", date(2026, 12, 23))
    assert retriever.has_active("ND2832026:art23:cl2", date(2026, 12, 23))
    assert retriever.has_active("BVDLCN2025:art25:cl1", date(2026, 12, 23))
    assert retriever.has_active("CD2024:art1", date(2026, 12, 23))
    assert retriever.has_active("BHYT2024:art1:cl1", date(2026, 12, 23))
    for old_id in (
        "BLLD2012:art15",
        "CD2012:art1",
        "TTNCN2007:art1",
        "ND141_2017:art3:cl1",
        "ND157_2018:art3:cl1",
        "ND90_2019:art3:cl1",
        "ND38_2022:art3:cl1",
        "ND74_2024:art3:cl1",
        "ND95_2013:art13:cl2",
        "ND28_2020:art16:cl2",
        "ND12_2022:art17:cl2",
        "ND13_2023:art11:cl1",
    ):
        assert not retriever.has_active(old_id, date(2026, 12, 23))

    # Supersession chain works across eras, while neighbors(as_of=...) never leaks superseded nodes
    chain = graph.supersession_chain("ND293_2025:art3:cl1")
    assert any(r.edge_type == "REPLACES" and r.to_citation_id == "ND74_2024:art3:cl1" for r in chain)
    blld_chain = graph.supersession_chain("BLLD2019:art13:cl1")
    assert any(r.edge_type == "REPLACES" and r.to_citation_id == "BLLD2012:art15" for r in blld_chain)
    bhyt_chain = graph.supersession_chain("BHYT2024:art1:cl1")
    assert any(r.edge_type == "AMENDS" and r.to_citation_id == "BHYT2008:art2:cl1" for r in bhyt_chain)
    active_neighbors = graph.neighbors("ND293_2025:art3:cl1", as_of=date(2026, 12, 23))
    assert all(n.citation_id != "ND74_2024:art3:cl1" for n in active_neighbors)


def test_validator_rejects_overlapping_replaces_edge() -> None:
    p_old = LegalProvision(
        citation_id="OLDLAW:art1:cl1",
        document_id="OLDLAW",
        document_name="Luật cũ",
        version="1/2020",
        article="1",
        clause="1",
        point=None,
        parent_path=("OLDLAW", "art1", "cl1"),
        content="Quy định cũ.",
        effective_from=date(2020, 1, 1),
        effective_to=None,  # invalid for REPLACES target
    )
    p_new = LegalProvision(
        citation_id="NEWLAW:art1:cl1",
        document_id="NEWLAW",
        document_name="Luật mới",
        version="2/2025",
        article="1",
        clause="1",
        point=None,
        parent_path=("NEWLAW", "art1", "cl1"),
        content="Quy định mới.",
        effective_from=date(2025, 1, 1),
        effective_to=None,
    )
    bad_corpus = LegalCorpus(
        corpus_version="test_v1",
        graph_version="g_v1",
        release_status="DRAFT",
        timezone="Asia/Ho_Chi_Minh",
        provisions=(p_old, p_new),
        edges=(LegalEdge("NEWLAW:art1:cl1", "OLDLAW:art1:cl1", "REPLACES", "MANUAL"),),
        label_map={"COMPENSATION_BENEFITS": {"NEWLAW:art1:cl1": 0.9}},
    )
    with pytest.raises(LegalCorpusConflict, match="REPLACES"):
        validate_corpus(bad_corpus)


def test_extract_contract_temporal_context_detects_historical_and_cross_era() -> None:
    text_2022 = (
        "TPHCM, ngày 10 tháng 01 năm 2022\n"
        "HỢP ĐỒNG LAO ĐỘNG\n"
        "Từ ngày 10/01/2022 đến 10/01/2023\n"
    )
    ctx_2022 = extract_contract_temporal_context(text_2022, fallback_date=date(2026, 12, 23))
    assert ctx_2022.signed_date == date(2022, 1, 10)
    assert ctx_2022.effective_from == date(2022, 1, 10)
    assert ctx_2022.effective_to == date(2023, 1, 10)
    assert ctx_2022.resolved_analysis_date == date(2022, 1, 10)
    assert ctx_2022.spans_multiple_regimes is True
    assert "ND38_2022_MIN_WAGE" in ctx_2022.crossed_milestones

    text_2027 = (
        "Hà Nội, ngày 18 tháng 12 năm 2026\n"
        "Hợp đồng lao động xác định thời hạn 24 tháng kể từ ngày 01/01/2027 đến hết ngày 31/12/2028.\n"
    )
    ctx_2027 = extract_contract_temporal_context(text_2027, fallback_date=date(2026, 12, 23))
    assert ctx_2027.resolved_analysis_date == date(2027, 1, 1)
    assert ctx_2027.spans_multiple_regimes is False


def test_registry_ingested_documents_match_corpus() -> None:
    reg = yaml.safe_load((CORPUS_DIR / "registry.yaml").read_text(encoding="utf-8"))
    corpus = load_corpus(CORPUS_DIR, allow_draft=True)
    corpus_docs = {p.document_id for p in corpus.provisions}
    all_docs = [doc for cluster in reg["clusters"] for doc in cluster["documents"]]
    assert len(all_docs) >= 45
    ingested_ids = {doc["document_id"] for doc in all_docs if doc["status"] == "ingested"}
    assert ingested_ids.issubset(corpus_docs)
