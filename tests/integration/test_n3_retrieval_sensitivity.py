"""Offline rank sensitivity only. Archived snapshots are never used to serve sessions."""

from datetime import date
from pathlib import Path

import pytest
from app import pipeline
from app.clause.taxonomy import CLAUSE_LABELS
from app.core.config import Settings
from app.legal.baseline_retriever import BaselineRetriever
from app.legal.corpus_loader import load_corpus
from app.legal.data_graph import DataGraph
from app.legal.ranking import CANDIDATE_FAST, RankedRetriever

DAY = date(2026, 12, 21)


@pytest.fixture(scope="module")
def masked():
    raw = Path("docs/acceptance/synthetic/limit.docx").read_bytes()
    text = pipeline.extract_bytes(
        raw, pipeline.detect_kind_bytes(raw, "input.docx"), max_pdf_pages=30, max_docx_chars=100000, max_upload_bytes=10485760
    ).canonical_text
    m = pipeline.mask(text)
    seg = pipeline.segment(
        text, m.masked_text, m.pii_spans, max_clauses=150, enable_plus_lists=True, enable_blank_line_paragraphs=True, enable_irregular_numbers=True
    )
    assert len(seg.clauses) == 48
    return pipeline.build_masked_clause_map(seg, m.masked_text)


# One digit per taxonomy label, '-' outside the observed pool. Order within
# a row: original OFF/ON then expanded OFF/ON.
@pytest.mark.parametrize(
    "folder,size,expected",
    [
        ("legal_corpus_v2_draft", 192, [["6-7658168876", "7--75817--88", "111111111116", "111111111118"], ["334334331344"] * 4]),
        (None, 372, [["------1----8"] * 2 + ["111111111118"] * 2, ["555546451554", "555547451554"] * 2]),
    ],
)
def test_ranks(masked, tmp_path, folder, size, expected):
    if folder is None:
        configured = Settings().LEGAL_CORPUS_DIR
        if not configured:
            pytest.skip("set LEGAL_CORPUS_DIR for the 372-provision Dev snapshot")
        source = Path(configured)
    else:
        source = Path("data") / folder
    if not source.exists():
        pytest.skip("optional Dev snapshot")
    if size == 372:
        for name in ("manifest.yaml", "label_map.yaml", "provisions.jsonl", "edges.jsonl"):
            (tmp_path / name).write_bytes((source / name).read_bytes().replace(b"\r\n", b"\n"))
        source = tmp_path
    corpus = load_corpus(source, allow_draft=True)
    assert len(corpus.provisions) == size
    cfg = Settings(_env_file=None, APP_ENV="dev", DEV_LLM_PROVIDER="local", GRAPH_MIN_BASELINE_BACKUPS=2)
    base = BaselineRetriever(corpus, other_parent_bm25=True, allow_draft=True)
    ranker = RankedRetriever(corpus, CANDIDATE_FAST, base, allow_draft=True)
    graph = DataGraph(corpus, allow_draft=True)
    for i, (cid, target) in enumerate([("cl_0003", "BLLD2019:art17:cl1"), ("cl_0048", "BLLD2019:art127:cl2")]):
        observed = []
        for expand in (False, True):
            for active in (None, graph):
                ranks = []
                for label in CLAUSE_LABELS:
                    text, labels = masked[cid], [label]
                    if expand:
                        text, labels, _ = pipeline._dev_retrieval_query(cfg, text, labels)
                    pool, fallback = pipeline.get_candidates(ranker, active, text, labels, DAY, cfg)
                    ids = [p.citation_id for p in pool]
                    assert not fallback and len(set(ids)) == len(ids) == 8
                    ranks.append(ids.index(target) + 1 if target in ids else None)
                observed.append("".join(str(rank or "-") for rank in ranks))
        assert observed == expected[i]
