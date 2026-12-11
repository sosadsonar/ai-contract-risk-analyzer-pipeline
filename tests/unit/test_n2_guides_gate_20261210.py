"""Independent synthetic GUIDES regressions for PR50 head7b3af3c; no product edits."""
from datetime import date
from types import SimpleNamespace

import pytest
from app.core.config import Settings
from app.legal.baseline_retriever import BaselineCandidate
from app.legal.corpus_loader import LegalCorpus, LegalEdge, LegalProvision
from app.legal.data_graph import DataGraph


def guided_inputs():
    records = []
    for cid, content in [
        ("TESTLAW:art21", "Điều giả lập."),
        ("TESTLAW:art21:cl1", "Khoản hướng dẫn giả lập không kết thúc bằng dấu hai chấm."),
        ("TESTLAW:art21:cl1:ptc", "Điểm giả lập về công việc."),
        ("TESTLAW:art22", "Nguồn hướng dẫn giả lập."),
    ]:
        parts = cid.split(":")
        records.append(LegalProvision(
            cid, "TESTLAW", "Luật giả lập", "v1", parts[1][3:],
            parts[2][2:] if len(parts) > 2 else None,
            parts[3][2:] if len(parts) > 3 else None,
            tuple(parts), content, date(2021, 1, 1), None,
        ))
    corpus = LegalCorpus(
        "guides_fixture_v1", "guides_fixture_graph_v1", "Asia/Ho_Chi_Minh", "APPROVED",
        tuple(records), (LegalEdge("TESTLAW:art22", "TESTLAW:art21:cl1", "GUIDES", "MANUAL"),),
        {"JOB_INFO": {"TESTLAW:art22": 1.0}},
    )
    p = records[-1]
    seed = BaselineCandidate(
        citation_id=p.citation_id, content=p.content, document_name=p.document_name,
        article=p.article, version=p.version, effective_from=p.effective_from,
        effective_to=None, origin="BASELINE", rank=1, baseline_score=1.0, bm25_normalized=1.0,
    )
    return DataGraph(corpus), (seed,)


def config(stem_flag=None, *, guides=True):
    cfg = SimpleNamespace(
        RETRIEVAL_FINAL_K=8, GRAPH_MAX_NEIGHBORS_PER_SEED=4,
        GRAPH_MAX_CHILDREN_PER_SEED=2, GRAPH_UNFOLD_GUIDED_CLAUSES=guides,
    )
    if stem_flag is not None:
        cfg.GRAPH_STEM_UNFOLD_ENABLED = stem_flag
    return cfg


@pytest.mark.parametrize("mode", ["missing_flag", "explicit_false", "settings_false"])
def test_guides_cannot_bypass_stem_gate(mode):
    graph, seeds = guided_inputs()
    cfg = (Settings(_env_file=None, GRAPH_STEM_UNFOLD_ENABLED=False, GRAPH_UNFOLD_GUIDED_CLAUSES=True)
           if mode == "settings_false" else config(False if mode == "explicit_false" else None))
    audit = {}
    result = graph.expand(seeds, seeds, cfg, as_of=date(2026, 12, 10),
                          query_text="công việc", audit=audit)
    assert [p.citation_id for p in result] == ["TESTLAW:art22", "TESTLAW:art21:cl1"]
    assert audit["depth_reached"] == 1
    assert audit["stems_discovered"] == 1  # A real GUIDES stem reached the gate.
    assert audit["stem_children_added"] == 0
    assert audit["guided_children_reserved"] == 0


@pytest.mark.parametrize(("guides", "query", "adds_child"), [
    (True, "công việc", True),
    (False, "công việc", False),
    (True, "   ", False),
])
def test_guides_depth_two_requires_both_flags_and_nonempty_query(guides, query, adds_child):
    graph, seeds = guided_inputs()
    audit = {}
    result = graph.expand(seeds, seeds, config(True, guides=guides),
                          as_of=date(2026, 12, 10), query_text=query, audit=audit)
    assert ("TESTLAW:art21:cl1:ptc" in {p.citation_id for p in result}) is adds_child
    assert audit["depth_reached"] == (2 if adds_child else 1)
    assert audit["stem_children_added"] == int(adds_child)
    assert len(result) <= 8
    assert len({p.citation_id for p in result}) == len(result)
