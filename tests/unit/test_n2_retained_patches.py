from datetime import date
from pathlib import Path
from types import SimpleNamespace

from app.ai.prompts.clause_v1 import prompt_pin
from app.clause.dev_tfidf_baseline import add_source_working_conditions
from app.legal.baseline_retriever import BaselineRetriever
from app.legal.corpus_loader import load_corpus
from app.legal.data_graph import DataGraph

ROOT = Path(__file__).resolve().parents[2]


def test_retained_graph_opt_in_reserves_baseline_and_is_bounded():
    corpus = load_corpus(ROOT / "data/legal_corpus_n2_review_20261208", allow_draft=True)
    baseline = BaselineRetriever(corpus, allow_draft=True).retrieve(
        "Công ty kỷ luật bằng hình thức chuyển công tác và sa thải khi tái phạm.",
        ["EMPLOYEE_OBLIGATIONS_DISCIPLINE"], as_of=date(2026, 12, 8))
    graph = DataGraph(corpus, allow_draft=True)
    cfg = SimpleNamespace(RETRIEVAL_FINAL_K=8, GRAPH_MAX_NEIGHBORS_PER_SEED=4,
                          GRAPH_MAX_CHILDREN_PER_SEED=2, GRAPH_MIN_BASELINE_BACKUPS=2,
                          GRAPH_UNFOLD_GUIDED_CLAUSES=True, GRAPH_STEM_UNFOLD_ENABLED=True)
    audit = {}
    output = graph.expand(baseline.seeds, baseline.baseline_pool, cfg,
                          as_of=date(2026, 12, 8), query_text="kỷ luật sa thải tái phạm", audit=audit)
    assert len(output) <= 8
    assert len({p.citation_id for p in output}) == len(output)
    assert audit["baseline_backups_reserved"] == 2
    assert all(p.citation_id in {o.citation_id for o in output} for p in baseline.baseline_pool[:5])


def test_clause_prompt_keeps_n1_ms3_profile():
    assert prompt_pin() == "clause_prompt_v1+v05+fb57629b"


def test_retained_dev_tfidf_does_not_mix_other_with_specific_label():
    result = add_source_working_conditions(["Công ty giữ bản chính bằng tốt nghiệp."], [("OTHER",)], replace_other=True)
    assert result == (("WORKING_CONDITIONS",),)
