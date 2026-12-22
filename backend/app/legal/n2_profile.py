"""Identity check shared by the Dev backend and the offline builder."""

from hashlib import sha256
from pathlib import Path

from app.domain.errors import LegalCorpusConflict
from app.legal.corpus_loader import LegalCorpus


def require_n2_372(root: Path, corpus: LegalCorpus) -> None:
    manifest = (root / "manifest.yaml").read_bytes().replace(b"\r\n", b"\n")
    if (corpus.corpus_version != "n2_integration_B_content_20261219_validity1"
            or len(corpus.provisions) != 372 or len(corpus.edges) != 71
            or sha256(manifest).hexdigest() != "41e7ab5bbfaa00c52924514174e929ce272f1a6a833f3c95ebeb75450ede0e12"):
        raise LegalCorpusConflict("Expected N2 372 corpus with 71 edges and pinned manifest")
