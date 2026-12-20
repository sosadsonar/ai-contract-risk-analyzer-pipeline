"""N1 review regressions: one-hop default and disjoint citation diagnostics."""
from datetime import date
from types import SimpleNamespace

import pytest
from app.ai.prompts.clause_v1 import prompt_pin
from app.core.config import Settings
from app.legal.baseline_retriever import BaselineCandidate
from app.legal.corpus_loader import LegalCorpus, LegalEdge, LegalProvision
from app.legal.data_graph import DataGraph
from app.risk.citation_validator import validate_citations

from tests.integration.test_n2_masked_source import CITATION, warning


def graph_inputs():
    records = []
    for cid, content in [("TESTLAW:art21", "Danh mục giả lập:"),
                         ("TESTLAW:art21:cl1", "Khoản giả lập."),
                         ("TESTLAW:art21:cl1:ptc", "Điểm giả lập."),
                         ("TESTLAW:art22", "Điều giả lập.")]:
        parts = cid.split(":")
        records.append(LegalProvision(cid, "TESTLAW", "Luật giả lập", "v1", parts[1][3:],
            parts[2][2:] if len(parts) > 2 else None, parts[3][2:] if len(parts) > 3 else None,
            tuple(parts), content, date(2021, 1, 1), None))
    corpus = LegalCorpus("fixture_v1", "fixture_graph_v1", "Asia/Ho_Chi_Minh", "APPROVED",
        tuple(records), (LegalEdge("TESTLAW:art22", "TESTLAW:art21", "REFERS_TO", "MANUAL"),),
        {"JOB_INFO": {"TESTLAW:art21": 1.0}})
    p = next(p for p in corpus.provisions if p.citation_id == "TESTLAW:art22")
    seed = BaselineCandidate(citation_id=p.citation_id, content=p.content, document_name=p.document_name,
                             article=p.article, version=p.version, effective_from=p.effective_from,
                             effective_to=p.effective_to, origin="BASELINE", rank=1,
                             baseline_score=1.0, bm25_normalized=1.0)
    return DataGraph(corpus), (seed,)


@pytest.mark.parametrize("explicit", [False, True])
def test_graph_default_matches_pr47_one_hop_output(explicit):
    graph, seeds = graph_inputs()
    cfg = SimpleNamespace(RETRIEVAL_FINAL_K=8, GRAPH_MAX_NEIGHBORS_PER_SEED=4,
                          GRAPH_MAX_CHILDREN_PER_SEED=2)
    if explicit:
        cfg.GRAPH_STEM_UNFOLD_ENABLED = False
        cfg.GRAPH_UNFOLD_GUIDED_CLAUSES = True
    audit = {}
    output = graph.expand(seeds, seeds, cfg, as_of=date(2026, 12, 8), audit=audit)
    # PR47: only seed art22 and its direct REFERS_TO neighbor art21.
    assert [p.citation_id for p in output] == ["TESTLAW:art22", "TESTLAW:art21"]
    assert audit["depth_reached"] == 1
    assert audit["stem_children_added"] == 0


def test_graph_stem_unfold_requires_explicit_opt_in():
    graph, seeds = graph_inputs()
    cfg = Settings(_env_file=None, GRAPH_STEM_UNFOLD_ENABLED=True)
    audit = {}
    output = graph.expand(seeds, seeds, cfg, as_of=date(2026, 12, 8), audit=audit)
    assert "TESTLAW:art21:cl1" in {p.citation_id for p in output}
    assert audit["depth_reached"] == 2


def test_settings_expose_disabled_graph_experiments():
    cfg = Settings(_env_file=None)
    assert cfg.GRAPH_STEM_UNFOLD_ENABLED is False
    assert cfg.GRAPH_UNFOLD_GUIDED_CLAUSES is False
    assert cfg.GRAPH_MIN_BASELINE_BACKUPS == 0


def test_clause_prompt_keeps_n1_ms3_pin():
    assert prompt_pin() == "clause_prompt_v1+v05+fb57629b"


def test_ppe_downgrade_is_not_counted_as_a_removed_item():
    item = warning()
    output, stats = validate_citations([item], {item.clause_id: [CITATION]},
        {CITATION: SimpleNamespace(citation_id=CITATION)}, masked_clause_texts={
            item.clause_id: "Công ty trang cấp đầy đủ phương tiện bảo vệ cá nhân đạt chuẩn không thu tiền."})
    assert len(output) == 1 and output[0].need_review
    assert output[0].explanation == "Chưa đủ căn cứ phù hợp để kết luận về điều khoản này."
    assert stats.contradicted_by_clause == 0
    assert stats.ppe_downgraded_by_clause == 1
    assert stats.downgraded_to_insufficient == 1
