import json
from pathlib import Path

import pytest

from app.domain.errors import LegalCorpusConflict
from app.legal.corpus_loader import load_corpus

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "data/legal_corpus_v2_draft"
DRAFT = ROOT / "data/legal_corpus_n2_372_draft"


def test_draft_requires_explicit_opt_in():
    with pytest.raises(LegalCorpusConflict):
        load_corpus(DRAFT)
    assert len(load_corpus(DRAFT, allow_draft=True).provisions) == 372


def test_existing_release_is_unchanged():
    assert len(load_corpus(BASE).provisions) == 192
    old = {p["citation_id"]: p for p in map(json.loads, (BASE / "provisions.jsonl").read_text(encoding="utf-8").splitlines())}
    new = {p["citation_id"]: p for p in map(json.loads, (DRAFT / "provisions.jsonl").read_text(encoding="utf-8").splitlines())}
    assert len(old) == 192
    assert len(new) == 372
    assert old.keys() <= new.keys()
    assert all(new[key] == value for key, value in old.items())


@pytest.mark.parametrize("filename", ["label_map.yaml", "edges.jsonl"])
def test_existing_mapping_and_edges_are_preserved(filename):
    assert (DRAFT / filename).read_bytes() == (BASE / filename).read_bytes()


def test_data_bytes_are_lf():
    for filename in ["manifest.yaml", "provisions.jsonl", "label_map.yaml", "edges.jsonl"]:
        assert bytes([13, 10]) not in (DRAFT / filename).read_bytes()
