from pathlib import Path

import pytest
from app.domain.errors import LegalCorpusConflict
from app.legal.corpus_loader import load_corpus
from app.legal.corpus_validator import validate_corpus

ROOT = Path(__file__).resolve().parents[2]
TARGET = ROOT / "data/legal_corpus_n2_review_20261208"


def test_review_snapshot_excludes_nd293_and_preserves_reference():
    corpus = load_corpus(TARGET, allow_draft=True)
    validate_corpus(corpus)
    assert len(corpus.provisions) == 191
    assert len(corpus.edges) == 71
    assert not any(p.document_id == "ND293_2025" for p in corpus.provisions)
    assert not any("ND293" in cid for values in corpus.label_map.values() for cid in values)
    reference = load_corpus(ROOT / "data/legal_corpus_v2_draft", allow_draft=True)
    assert len(reference.provisions) == 192
    assert any(p.document_id == "ND293_2025" for p in reference.provisions)
    assert len(load_corpus(ROOT / "data/legal_corpus").provisions) == 16


def test_review_snapshot_stays_draft():
    with pytest.raises(LegalCorpusConflict):
        load_corpus(TARGET)
