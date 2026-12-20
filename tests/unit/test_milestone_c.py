import sqlite3
from contextlib import closing
from dataclasses import replace
from datetime import date, timedelta
from types import SimpleNamespace

import numpy as np
import pytest

from ai_pipeline.evaluation.retrieval_benchmark import hybrid
from ai_pipeline.evaluation.retrieval_benchmark import milestone_a as a
from ai_pipeline.evaluation.retrieval_benchmark import semantic as s
from ai_pipeline.evaluation.retrieval_benchmark.variants import GRID, Experiment

DAY = date(2026, 11, 12)
SMALL = dict(s.CONFIG, dim=2)


@pytest.fixture
def corpus():
    return a.load_corpus(a.V2)


class Fake:
    def encode(self, texts):
        return np.tile([3.0, 4.0], (len(texts), 1))


def test_reference_boundaries_and_ties(tmp_path, corpus):
    p = corpus.provisions[0]
    provisions = (
        replace(p, citation_id="B", effective_from=DAY, effective_to=None),
        replace(p, citation_id="A", effective_from=DAY, effective_to=DAY),
        replace(p, citation_id="C", effective_from=DAY, effective_to=None),
        replace(p, citation_id="A", version="old", effective_from=DAY - timedelta(days=2), effective_to=DAY - timedelta(days=1)),
    )
    c = replace(corpus, provisions=provisions)
    path = tmp_path / "db"
    enc = SimpleNamespace(encode=lambda _: [[3, 4], [3, 4], [-1, 0], [1, 0]])
    s.build(path, c, enc, SMALL)
    idx = s.Index(path, c, SMALL)
    np.testing.assert_allclose(idx.matrix[0], [0.6, 0.8])
    hits = idx.search([2, 0], DAY)
    assert [k for k, _ in hits] == ["A", "B", "C"]
    assert [v for _, v in hits] == pytest.approx([3 / 5, 3 / 5, -1])
    assert idx.search([2, 0], DAY, 1)[0][0] == "A"
    assert idx.search([2, 0], DAY - timedelta(days=1)) == [("A", 1)]
    assert idx.search([2, 0], DAY - timedelta(days=3)) == []
    with pytest.raises(ValueError):
        s.Index(path, c, dict(SMALL, revision="new"))
    with pytest.raises(ValueError):
        s.Index(path, replace(c, corpus_version="other"), SMALL)


@pytest.mark.parametrize("bad", [[0, 0], [np.nan, 1], [1, np.inf], [1], [1, 2, 3]])
def test_build_atomic(tmp_path, corpus, bad):
    c = replace(corpus, provisions=corpus.provisions[:1])
    path = tmp_path / "db"
    s.build(path, c, Fake(), SMALL)
    before = path.read_bytes()
    with pytest.raises(ValueError):
        s.build(path, c, SimpleNamespace(encode=lambda _: [bad]), SMALL)
    with pytest.raises(sqlite3.IntegrityError):
        s.build(path, replace(c, provisions=c.provisions * 2), Fake(), SMALL)
    assert path.read_bytes() == before


@pytest.mark.parametrize("fault", ["missing", "blob", "hash", "row", "model", "encode", "zero"])
def test_fallback_exact_and_private(tmp_path, corpus, monkeypatch, caplog, fault):
    path = tmp_path / "db"
    marker = "masked_query_only_999"

    class Model:
        def __init__(self, _):
            if fault == "model":
                raise RuntimeError(marker)

        def encode(self, texts):
            if marker in texts:
                if fault == "encode":
                    raise RuntimeError(marker)
                return np.zeros((1, 1024))
            return np.ones((len(texts), 1024))

    if fault != "missing":
        s.build(path, corpus, Model(None) if fault != "model" else SimpleNamespace(encode=lambda texts: np.ones((len(texts), 1024))))
        with closing(sqlite3.connect(path)) as db:
            if fault in ("blob", "hash", "row"):
                db.execute(
                    {"blob": "UPDATE law SET vector=zeroblob(4096)", "hash": "UPDATE law SET indexed='bad'", "row": "DELETE FROM law WHERE rowid=1"}[
                        fault
                    ]
                )
                db.commit()
    monkeypatch.setattr(hybrid, "Encoder", Model)
    branch = hybrid.Branch(corpus, path, None)
    hits, error, *_ = branch.query(marker, DAY)
    assert error == {"encode": "ENCODE_ERROR", "zero": "COSINE_ERROR", "model": "MODEL_ERROR"}.get(fault, "CACHE_ERROR")
    base = Experiment(corpus, GRID["candidate_fast"], a.BaselineRetriever(corpus, other_parent_bm25=True))
    graph = a.DataGraph(corpus)
    for enabled in (True, False):
        cfg = a.configure(enabled)
        cfg.GRAPH_MIN_BASELINE_BACKUPS = 2
        args = (graph if enabled else None, marker, ("JOB_INFO",), DAY, cfg)
        expected = a.get_candidates(base, *args)
        for mode in ("rrf", "protected", "dense"):
            assert a.get_candidates(hybrid.Hybrid(base, mode, hits, error), *args) == expected
    assert marker not in caplog.text
    assert not path.exists() or marker.encode() not in path.read_bytes()


def test_protected_seeds(corpus):
    base = Experiment(corpus, GRID["candidate_fast"])
    args = ("công việc", ("JOB_INFO",))
    original = base.retrieve(*args, as_of=DAY)
    hits = [(p.citation_id, 1.0) for p in base._effective(DAY)[-8:]]
    result = hybrid.Hybrid(base, "protected", hits, None).retrieve(*args, as_of=DAY)
    assert [x.citation_id for x in result.seeds] == [x.citation_id for x in original.seeds]
    assert len(set(x.citation_id for x in result.baseline_pool)) == 8
