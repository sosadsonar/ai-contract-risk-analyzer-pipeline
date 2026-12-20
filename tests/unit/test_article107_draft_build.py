"""Build the Article 107 review fixture in isolation. Never change the runtime corpus."""

import json

import pytest
from app.domain.errors import LegalCorpusConflict
from app.legal.corpus_loader import load_corpus

from data.n2_article107_draft import build as draft


def test_build_preserves_v2_and_requires_explicit_opt_in(tmp_path):
    dest = tmp_path / "dev107"
    draft.build(dest)
    with pytest.raises(LegalCorpusConflict):
        load_corpus(dest)
    merged = load_corpus(dest, allow_draft=True)
    assert merged.release_status == "DRAFT"
    assert len(merged.provisions) == 205

    original = (draft.BASE / "provisions.jsonl").read_bytes().splitlines()
    rows = (dest / "provisions.jsonl").read_bytes().splitlines()
    assert len(original) == 192 and rows[:192] == original
    assert rows[192:] == (draft.HERE / "article107.jsonl").read_bytes().splitlines()
    assert len({json.loads(row)["citation_id"] for row in rows}) == 205
    assert (dest / "edges.jsonl").read_bytes() == (draft.BASE / "edges.jsonl").read_bytes()
    with pytest.raises(FileExistsError):
        draft.build(dest)


def test_build_rejects_drift_before_writing(tmp_path, monkeypatch):
    source = tmp_path / "copy"
    source.mkdir()
    for name in ("provisions.jsonl", "label_map.yaml", "edges.jsonl"):
        (source / name).write_bytes((draft.BASE / name).read_bytes())
    with (source / "label_map.yaml").open("ab") as stream:
        stream.write(b"# changed input\n")
    monkeypatch.setattr(draft, "BASE", source)
    dest = tmp_path / "dev107"
    with pytest.raises(ValueError, match="V2 or delta changed"):
        draft.build(dest)
    assert not dest.exists()
