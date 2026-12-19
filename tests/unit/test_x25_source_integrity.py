import hashlib
import json
import shutil

import pytest
import yaml
from app.domain.errors import LegalCorpusConflict

from scripts.prepare_x25_corpus_review import (
    DEFAULT_CORPUS_DIR,
    build_unsigned_review_template,
    verify_signed_receipt,
)


def make_draft_corpus(tmp_path):
    folder = shutil.copytree(DEFAULT_CORPUS_DIR, tmp_path / "draft")
    manifest_path = folder / "manifest.yaml"
    manifest = yaml.safe_load(manifest_path.read_bytes())
    manifest["release_status"] = "DRAFT"
    manifest["checksums"].pop("review_receipts.json", None)
    manifest_path.write_bytes(yaml.safe_dump(manifest, sort_keys=False).encode())
    (folder / "review_receipts.json").unlink(missing_ok=True)
    return folder


@pytest.fixture
def x25_draft_dir(tmp_path):
    return make_draft_corpus(tmp_path)


def resolve_sources(bundle, tmp_path):
    resolved = {}
    for index, source in enumerate(bundle["sources"]):
        artifact = tmp_path / f"artifact-{index}.txt"
        artifact.write_bytes(f"Synthetic source {index}".encode())
        source_id = f"fixture-{index}"
        resolved[source["source_id"]] = source_id
        source.update(source_id=source_id, source_url=f"https://example.org/{artifact.name}",
                      source_sha256=hashlib.sha256(artifact.read_bytes()).hexdigest())
    for row in [*bundle["provisions"], *bundle["edges"], *bundle["labels"]]:
        row["source_id"] = resolved[row["source_id"]]
    for row in bundle["provisions"]:
        row["amendment_chain"] = "Synthetic fixture version 1"


def _complete(template):
    for src in template["sources"]:
        src["rights_status"] = "APPROVED"
    for row in [*template["provisions"], *template["labels"], *template["edges"], template["release"]]:
        row.update(decision="APPROVED", reviewer_independent="Synthetic Reviewer B")
    return template


def _verify(bundle, folder, tmp_path):
    path = tmp_path / "candidate.json"
    path.write_bytes(json.dumps(bundle).encode())
    verify_signed_receipt(folder, path)


def test_draft_cannot_be_signed_by_flipping_status_only(x25_draft_dir, tmp_path):
    bundle = _complete(build_unsigned_review_template(x25_draft_dir, reviewer_n2="Synthetic A"))
    with pytest.raises(LegalCorpusConflict, match="placeholder"):
        _verify(bundle, x25_draft_dir, tmp_path)


def test_draft_with_resolved_synthetic_sources(x25_draft_dir, tmp_path):
    bundle = _complete(build_unsigned_review_template(x25_draft_dir, reviewer_n2="Synthetic A"))
    resolve_sources(bundle, tmp_path)
    _verify(bundle, x25_draft_dir, tmp_path)
    first = bundle["provisions"][0]
    first["source_id"] = next(s["source_id"] for s in bundle["sources"] if s["source_id"] != first["source_id"])
    with pytest.raises(LegalCorpusConflict, match="document/source mismatch"):
        _verify(bundle, x25_draft_dir, tmp_path)


@pytest.mark.parametrize("change", [
    lambda b: b["sources"][0].update(source_sha256="0" * 64),
    lambda b: b["sources"][0].update(source_sha256="a" * 63),
    lambda b: b["sources"].append(b["sources"][0]),
    lambda b: b["release"].update(reviewer_independent="  SYNTHETIC   A "),
    lambda b: b["provisions"][0].update(content_sha256="0" * 64),
    lambda b: b["provisions"][0].update(effective_from="invalid"),
    lambda b: b["provisions"].pop(),
    lambda b: b["edges"].pop(),
    lambda b: b["labels"][0].update(weight=-1),
])
def test_candidate_tampering_rejected(change, tmp_path, x25_draft_dir):
    bundle = _complete(build_unsigned_review_template(x25_draft_dir, reviewer_n2="Synthetic A"))
    resolve_sources(bundle, tmp_path)
    change(bundle)
    with pytest.raises(LegalCorpusConflict):
        _verify(bundle, x25_draft_dir, tmp_path)
