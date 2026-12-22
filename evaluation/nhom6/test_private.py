"""Commit-under-test controls on a private worktree. No live model or reference answers."""

import os
from pathlib import Path

import pytest
from app.legal.corpus_loader import load_corpus
from probe import run


@pytest.mark.skipif(not os.getenv("N6_SPEC"), reason="provide verified synthetic reference directory")
@pytest.mark.parametrize("case", ["042", "043"])
def test_gapless_product_and_linked_inputs(case):
    raw = (Path(os.environ["N6_SPEC"]) / "moc-quay" / f"HDLD-{case}-2026.docx").read_bytes()
    _, sink, _ = run(raw, "renamed.docx", "EMPLOYEE", load_corpus(Path("data/legal_corpus_v2_draft")))
    assert sink.gaps == 0
    assert any(x["relation"] == "REFERS_TO" and "." in x["masked_text"] for item in sink.requests.values() for x in item["related_clauses"])
