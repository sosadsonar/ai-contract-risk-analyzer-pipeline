"""Dev ablation. No runtime change, query rewrite or answer lookup."""

import unicodedata
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest
from app.legal.baseline_retriever import BaselineRetriever
from app.legal.corpus_loader import load_corpus
from app.legal.data_graph import DataGraph, get_candidates

DAY = date(2026, 12, 8)
TEXT = "Bị quấy rối tình dục tại nơi làm việc"


@pytest.fixture(scope="module")
def corpus():
    return load_corpus(Path(__file__).resolve().parents[2] / "data/legal_corpus_v2_draft")


@pytest.mark.parametrize("on", [False, True])
def test_unmapped_lexical_hit_survives(corpus, on):
    opts = SimpleNamespace(
        DATA_GRAPH_ENABLED=on,
        RETRIEVAL_SEED_K=3,
        RETRIEVAL_FINAL_K=8,
        GRAPH_MAX_NEIGHBORS_PER_SEED=4,
        GRAPH_MAX_CHILDREN_PER_SEED=2,
    )
    graph = DataGraph(corpus) if on else None
    target = "BLLD2019:art35:cl2:ptd"
    assert target not in corpus.label_map["OTHER"]
    labels = ["OTHER"]
    pool, fallback = get_candidates(
        BaselineRetriever(corpus, other_parent_bm25=True), graph, TEXT, labels, DAY, opts
    )
    assert not fallback and len({c.citation_id for c in pool}) == 8
    assert target in [c.citation_id for c in pool[:3]]
    assert labels == ["OTHER"]


@pytest.mark.parametrize("labels", [["WORKING_TIME"], ["LEAVE", "JOB_INFO"]])
def test_specific_labels_are_unchanged(corpus, labels):
    assert BaselineRetriever(corpus, other_parent_bm25=True).retrieve(TEXT, labels, as_of=DAY) == BaselineRetriever(
        corpus
    ).retrieve(TEXT, labels, as_of=DAY)


@pytest.mark.parametrize("text", ["", "!!!", "xqzxquux"])
def test_no_lexical_signal_retains_default(corpus, text):
    assert BaselineRetriever(corpus, other_parent_bm25=True).retrieve(
        text, ["OTHER"], as_of=DAY
    ) == BaselineRetriever(corpus).retrieve(text, ["OTHER"], as_of=DAY)


def test_invalid_mix_still_fails_and_unicode_is_stable(corpus):
    r = BaselineRetriever(corpus, other_parent_bm25=True)
    with pytest.raises(ValueError):
        r.retrieve(TEXT, ["OTHER", "JOB_INFO"], as_of=DAY)
    assert r.retrieve(TEXT, ("OTHER",), as_of=DAY) == r.retrieve(
        unicodedata.normalize("NFD", TEXT), ["OTHER"], as_of=DAY
    )
    assert not r.retrieve(TEXT, ["OTHER"], as_of=date(1900, 1, 1)).baseline_pool


def test_explicit_opt_in_only(corpus):
    with pytest.raises(TypeError):
        BaselineRetriever(corpus, other_parent_bm25="false")
    default = BaselineRetriever(corpus).retrieve(TEXT, ["OTHER"], as_of=DAY)
    assert default == BaselineRetriever(corpus, other_parent_bm25=False).retrieve(TEXT, ["OTHER"], as_of=DAY)
    assert "BLLD2019:art35:cl2:ptd" not in [c.citation_id for c in default.baseline_pool]


def test_parent_enriches_search_only(corpus):
    from dataclasses import replace

    from app.legal.baseline_retriever import _index_text

    by_id = {p.citation_id: p for p in corpus.provisions}
    point = by_id["BLLD2019:art35:cl2:ptd"]
    stem = by_id["BLLD2019:art35:cl2"]
    assert stem.content in _index_text(point, by_id)
    assert _index_text(point, by_id).endswith(point.content)
    for changed in [
        replace(stem, version="other"),
        replace(stem, effective_from=date(2028, 1, 1)),
        replace(stem, effective_to=date(2020, 1, 1)),
        replace(stem, document_id="OTHER"),
        replace(stem, article="101"),
    ]:
        assert stem.content not in _index_text(point, {stem.citation_id: changed})
    assert _index_text(point, {}) == point.content
    results = BaselineRetriever(corpus, other_parent_bm25=True).retrieve(TEXT, ["OTHER"], as_of=DAY)
    assert all(p.content == by_id[p.citation_id].content for p in results.baseline_pool)
    assert all(p.origin == "SEED_LEXICAL" for p in results.seeds)
