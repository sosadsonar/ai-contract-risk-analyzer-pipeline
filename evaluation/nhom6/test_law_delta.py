from dataclasses import replace
from datetime import date
from hashlib import sha256

import numpy as np
import pytest
from app.legal.corpus_loader import LegalCorpus, LegalProvision
from app.legal.semantic import CONFIG, Index, build, identity, passage
from law_delta import additions, extend_index


def row(n):
    return LegalProvision(f"X:art{n}", "X", "Dữ liệu giả", "v", str(n), None, None, ("X", f"art{n}"), f"Điều {n}. Mẫu", date(2026, 1, 1), None)


def case():
    base = LegalCorpus("base", "graph", "Asia/Ho_Chi_Minh", "DRAFT", (row(1), row(2)), (), {})
    changed = replace(base, corpus_version="trial", provisions=(row(3), row(2), row(1)))
    return base, changed


def test_only_new_documents_require_proof():
    base, trial = case()
    key = row(3).citation_id
    proof = {
        key: dict(
            content_digest=sha256(row(3).content.encode()).hexdigest(),
            match="verbatim_whitespace",
            source="doc.pdf",
            digest="6" * 64,
            page=3,
            provision_digest=identity(row(3))[2],
        )
    }
    assert additions(base, trial, proof) == [row(3)]
    for rejected in [{}, {key: dict(proof[key], match="review")}, {key: dict(proof[key], content_digest="a" * 64)}]:
        with pytest.raises(ValueError):
            additions(base, trial, rejected)


@pytest.mark.parametrize(
    "change",
    [
        {"release_status": "APPROVED"},
        {"timezone": "UTC"},
        {"provisions": (row(2), row(3))},
        {"provisions": (row(1), row(1), row(2), row(3))},
        {"provisions": (replace(row(1), effective_from=date(2025, 1, 1)), row(2), row(3))},
    ],
)
def test_no_rewriting_base(change):
    base, trial = case()
    with pytest.raises(ValueError):
        additions(
            base,
            replace(trial, **change),
            {
                row(3).citation_id: dict(
                    content_digest=sha256(row(3).content.encode()).hexdigest(),
                    match="verbatim_whitespace",
                    source="doc.pdf",
                    digest="6" * 64,
                    page=3,
                    provision_digest=identity(row(3))[2],
                )
            },
        )


def test_index_reuse_checked_by_identity(tmp_path):
    base, trial = case()
    src = tmp_path / "old.db"
    dst = tmp_path / "new.db"

    class Encoder:
        def __init__(self):
            self.sent = []

        def encode(self, items):
            self.sent.extend(items)
            return np.array([[len(x), 1] + [0] * (CONFIG["dim"] - 2) for x in items])

    encoder = Encoder()
    build(src, base, encoder)
    encoder.sent.clear()
    old = sha256(src.read_bytes()).digest()
    assert extend_index(src, base, trial, encoder, dst) == 1
    assert sha256(src.read_bytes()).digest() == old
    assert encoder.sent == [passage(row(3))]
    assert np.array_equal(Index(src, base).matrix, Index(dst, trial).matrix[:2])
    with pytest.raises(FileExistsError):
        extend_index(src, base, trial, encoder, src)
    assert sha256(src.read_bytes()).digest() == old
    with pytest.raises(ValueError):
        extend_index(src, base, replace(trial, provisions=(row(1), replace(row(2), content="other"), row(3))), encoder, tmp_path / "alt.db")


@pytest.mark.parametrize("bad", [dict(page=True), dict(page=0), dict(source=""), dict(digest="3"), dict(provision_digest="f" * 64)])
def test_bad_receipt(bad):
    base, trial = case()
    receipt = dict(
        content_digest=sha256(row(3).content.encode()).hexdigest(),
        match="verbatim_whitespace",
        source="doc.pdf",
        digest="6" * 64,
        page=3,
        provision_digest=identity(row(3))[2],
    )
    receipt.update(bad)
    with pytest.raises(ValueError):
        additions(base, trial, {row(3).citation_id: receipt})
