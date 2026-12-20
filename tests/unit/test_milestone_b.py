from datetime import date
from types import SimpleNamespace

import pytest

from ai_pipeline.evaluation.retrieval_benchmark import milestone_a as a
from ai_pipeline.evaluation.retrieval_benchmark.variants import GRID, Experiment, expand, index_text, rrf
from scripts.b_report import changes


def test_rrf():
    assert rrf([], []) == {}
    assert rrf([("x", 1), ("x", 1), ("y", 0)], []) == {"x": 0.5}
    ids = [(f"{i:02}", 1) for i in reversed(range(20))]
    votes = rrf(ids, [("14", 1), ("00", 0.5)])
    assert list(votes) == [f"{i:02}" for i in range(15)]
    assert votes["00"] > votes["14"] > votes["01"]
    assert rrf([("A", 0.2)], [("A", 1)]) == {"A": 1}


@pytest.mark.parametrize("text", ["Không được giữ bản chính văn bằng", "Giữ bản sao văn bằng", "Giao bản gốc văn bằng để đối chiếu"])
def test_negative_controls(text):
    labels = ("JOB_INFO",)
    for mode in ("hint", "keywords"):
        assert expand(text, labels, (), mode) == (text, labels)


def test_query_budget():
    text = "Công ty giữ bản chính văn bằng"
    for labels in (("OTHER",), ("JOB_INFO", "LEAVE", "TRAINING")):
        assert expand(text, labels, (), "hint") == (text, labels)
    original = ("JOB_INFO",)
    assert expand(text, original, (), "hint") == (text, (*original, "WORKING_CONDITIONS"))
    query, labels = expand(text, original, (), "keywords")
    assert query != text and labels == original


def test_context_is_local_and_unambiguous():
    job = "Chức danh: Kỹ sư trình độ đại học"
    query = "Thời gian thử việc là 90 ngày."
    labels = ("CONTRACT_TERM",)
    assert "đại học" in expand(query, labels, (job,), "context")[0]
    for ctx in ((), (job, "Vị trí: Thư ký")):
        assert expand(query, labels, ctx, "context") == (query, labels)
    for text in ("Lương tháng", "Thử việc vị trí cần bằng đại học"):
        assert expand(text, labels, (job,), "context") == (text, labels)


def test_retrieval_invariants():
    corpus = a.load_corpus(a.V2)
    engine = Experiment(corpus, GRID["rrf_title2"])
    active, _, _ = engine.index(a.DAY)
    assert any(index_text(p, active, True) != p.content for p in active.values())
    q = "thời gian thử việc"
    labels = ("CONTRACT_TERM",)
    assert engine.retrieve(q, labels, as_of=date.min).baseline_pool == ()
    raw = engine.retrieve(q, labels, as_of=a.DAY)
    assert all(p.content == active[p.citation_id].content for p in raw.baseline_pool)
    cfg = a.configure(True)
    cfg.GRAPH_MIN_BASELINE_BACKUPS = 2
    pool, fallback = a.get_candidates(engine, a.DataGraph(corpus), q, labels, a.DAY, cfg)
    assert not fallback
    assert len({p.citation_id for p in pool}) == len(pool) <= 8
    assert pool[:5] == raw.baseline_pool[:5]

    def fail(*args, **kwargs):
        raise RuntimeError

    assert a.get_candidates(engine, SimpleNamespace(expand=fail), q, labels, a.DAY, cfg) == (raw.baseline_pool, True)


def test_paired_regression():
    rows = {"x": [{"rank": None}, {"rank": 5}], "y": [{"rank": 1}, {"rank": 8}]}
    assert changes(rows, rows, 0, 1, 5) == ["x (–→5)", "y (1→8)"]
    assert changes(rows, rows, 0, 1, 8) == ["x (–→5)", "–"]


def test_cached_control_and_reserved_slots():
    corpus = a.load_corpus(a.V2)
    graph = a.DataGraph(corpus)
    engine = Experiment(corpus, GRID["cached"])
    control = a.BaselineRetriever(corpus)
    plan, texts = a.prepare("X25", "PROVIDED")
    for q in plan.queries:
        query = texts[q.case_id]
        raw = engine.retrieve(query, q.labels, as_of=a.DAY)
        assert raw == control.retrieve(query, q.labels, as_of=a.DAY)
        for count in range(3):
            cfg = a.configure(True)
            cfg.GRAPH_MIN_BASELINE_BACKUPS = count
            pool, fallback = a.get_candidates(engine, graph, query, q.labels, a.DAY, cfg)
            assert not fallback
            assert pool[: 3 + count] == raw.baseline_pool[: 3 + count]


def test_term_scores_preserve_query_order_and_ignore_unseen_terms():
    import numpy as np
    from rank_bm25 import BM25Okapi

    from ai_pipeline.evaluation.retrieval_benchmark.variants import TermScores

    index = BM25Okapi([["a", "b"], ["c"], ["a", "c", "a"]])
    lookup = TermScores(index)
    for query in ([], ["a", "unseen", "a", "c", "b"] * 30):
        np.testing.assert_array_equal(lookup.get_scores(query), index.get_scores(query))
    assert "unseen" not in lookup.terms


def test_b_json_unicode(tmp_path):
    import json

    from scripts.b_dev import save_json

    path = tmp_path / "report.json"
    data = {"ids": ["law:ptđ"]}
    save_json(path, data)
    assert "ptđ" in path.read_text("utf8")
    assert json.loads(path.read_bytes()) == data


def test_b09_role_and_separate_support():
    from scripts.b09_dev import d, score_session

    case = dict(role="EMPLOYEE", risk_label="DEPOSIT_DOCUMENT_HELD", gold_citation_id="law", insertion_span=dict(start_char=1, end_char=4))
    clause = SimpleNamespace(clause_id="c", start_char=0, end_char=5)
    risk = dict(clause_id="c", risk_labels=["DEPOSIT_DOCUMENT_HELD"], citation_ids=["other"])
    result = dict(status="COMPLETED", role="EMPLOYEE", analysis_date=d.DAY.isoformat(), risks=[risk])
    art = SimpleNamespace(final_result=result, graph_fallbacks=0, candidates={"c": ["law", "other"]}, segmentation=SimpleNamespace(clauses=[clause]))
    counts, ranks = score_session(art, "EMPLOYEE", [case, dict(case, role="EMPLOYER")], {"law", "other"})
    assert ranks == [1]
    assert counts["m5"] == counts["m8"] == counts["valid"] == counts["n"] == 1
    assert counts["exact_support"] == 0
