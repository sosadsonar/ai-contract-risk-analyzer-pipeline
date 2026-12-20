"""Regressions from the single independent whole-branch review."""
import hashlib
import json
import shutil
from datetime import date

import pytest
import yaml
from app.ai.prompts.risk_v1 import prompt_pin as risk_prompt_pin
from app.legal.corpus_loader import load_corpus
from app.risk.citation_validator import effective_provisions, validate_citations

from scripts import package_n2_review, verify_n2_review
from scripts.build_n2_review_corpus import build
from tests.integration.test_n2_masked_source import CITATION, EXPLANATION, ROOT, warning


def test_review_payload_includes_v2_release_evidence():
    names = package_n2_review.payload_paths(ROOT)
    for evidence in ("review_receipts.json", "sources.json"):
        assert f"data/legal_corpus_v2_draft/{evidence}" in names


@pytest.mark.parametrize("extra_explanation", [False, True])
def test_ppe_guard_does_not_erase_replacement_fee_or_additional_claim(extra_explanation):
    corpus = load_corpus(ROOT / "data/legal_corpus_n2_review_20261208", allow_draft=True)
    text = ("Công ty trang cấp đầy đủ phương tiện bảo vệ cá nhân đạt chuẩn không thu tiền. "
            "Người lao động phải trả phí thay thế phương tiện bảo vệ cá nhân bị hỏng.")
    item = warning(explanation=EXPLANATION + (" Người lao động phải trả phí thay thế bảo hộ." if extra_explanation else ""))
    output, _ = validate_citations([item], {item.clause_id: [CITATION]},
                                   effective_provisions(corpus, date(2026, 12, 8)),
                                   masked_clause_texts={item.clause_id: text})
    assert output == [item]


def test_ppe_guard_requires_a_single_recorded_allegation():
    corpus = load_corpus(ROOT / "data/legal_corpus_n2_review_20261208", allow_draft=True)
    item = warning(explanation=EXPLANATION + " Công ty còn vi phạm nghĩa vụ độc lập khác.")
    output, _ = validate_citations([item], {item.clause_id: [CITATION]},
                                   effective_provisions(corpus, date(2026, 12, 8)), masked_clause_texts={
                                       item.clause_id: "Công ty trang cấp đầy đủ phương tiện bảo vệ cá nhân đạt chuẩn không thu tiền."})
    assert output == [item]


def test_packager_rejects_unreviewed_response_file(tmp_path, monkeypatch):
    reviewed = tmp_path / "review/n2_20261208/known.json"
    reviewed.parent.mkdir(parents=True)
    reviewed.write_bytes(b"{}")
    (reviewed.parent / "response.json").write_bytes(b"{}")
    monkeypatch.setattr(package_n2_review, "payload_paths", lambda root: [reviewed.relative_to(root).as_posix()])
    with pytest.raises(ValueError, match="unexpected review payload"):
        package_n2_review.collect(tmp_path)


def test_packaging_canonicalizes_source_but_preserves_receipt_bytes():
    assert package_n2_review.canonical_payload_bytes("backend/app/x.py", b"x\r\n") == b"x\n"
    assert package_n2_review.canonical_payload_bytes("review/n2_20261208/gold_reference/x.json", b"x\r\n") == b"x\r\n"


@pytest.fixture
def portable_copy(tmp_path):
    pin = json.loads((ROOT / "INTEGRATION_PIN.json").read_bytes())
    # This temporary copy hashes the checked-out sources, so use the prompt
    # from those same sources. Never rewrite the archived execution receipt.
    pin["risk_prompt"] = risk_prompt_pin()
    for name in pin["files"]:
        dest = tmp_path / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, dest)
        # Fixture isolates metadata diagnostics from legitimate checkout changes.
        # Production verifier still checks the original immutable execution pin.
        pin["files"][name] = hashlib.sha256(
            package_n2_review.canonical_payload_bytes(name, dest.read_bytes())
        ).hexdigest()
    (tmp_path / "INTEGRATION_PIN.json").write_bytes(json.dumps(pin).encode())
    return tmp_path, pin


def test_verifier_rejects_extra_portable_file(portable_copy):
    root, pin = portable_copy
    names = [*pin["files"], "INTEGRATION_PIN.json"]
    sums = "".join(f"{hashlib.sha256((root / n).read_bytes()).hexdigest()}  {n}\n" for n in names)
    (root / "SHA256SUMS").write_bytes(sums.encode())
    (root / "unreviewed_response.json").write_bytes(b"{}")
    with pytest.raises(ValueError, match="unexpected portable payload"):
        verify_n2_review.verify(root)


def test_verifier_checks_risk_prompt_metadata(portable_copy):
    root, pin = portable_copy
    pin["risk_prompt"] = "unreviewed_prompt"
    (root / "INTEGRATION_PIN.json").write_bytes(json.dumps(pin).encode())
    with pytest.raises(ValueError, match="risk prompt pin mismatch"):
        verify_n2_review.verify(root)


def test_corpus_builder_rejects_a_different_internally_valid_manifest(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    for name in ["manifest.yaml", "provisions.jsonl", "edges.jsonl", "label_map.yaml"]:
        shutil.copyfile(ROOT / "data/legal_corpus_v2_draft" / name, source / name)
    manifest = yaml.safe_load((source / "manifest.yaml").read_bytes())
    manifest["corpus_version"] += "_UNREVIEWED"
    (source / "manifest.yaml").write_bytes(yaml.safe_dump(manifest).encode())
    with pytest.raises(ValueError, match="source manifest pin mismatch"):
        build(source, tmp_path / "target")
    assert not (tmp_path / "target").exists()


def test_common_pin_includes_the_annotation_guideline():
    pin = json.loads((ROOT / "INTEGRATION_PIN.json").read_bytes())
    path = "review/n2_20261208/guideline/annotation_guideline_n2_review_20261208.md"
    assert path in pin["files"]
    assert path in json.loads((ROOT / "review/n2_20261208/C6_REVISION_PACKET.json").read_bytes())["guideline_files"]


def test_verifier_does_not_pin_progress_report(portable_copy):
    root, pin = portable_copy
    assert "PROGRESS.md" not in pin["files"]
    assert verify_n2_review.verify(root)["integrity"] == "PASS"
    (root / "PROGRESS.md").write_text("Updated team progress, no execution change.\n", encoding="utf8")
    assert verify_n2_review.verify(root)["integrity"] == "PASS"


def test_portable_fixture_rehashes_changed_source(tmp_path, monkeypatch):
    # Simulate a legitimate checkout edit without changing a real repository file.
    source, pin = portable_copy.__wrapped__(tmp_path / "source")
    (source / "README_N2_REVIEW.md").write_bytes((source / "README_N2_REVIEW.md").read_bytes() + b"\nLocal fixture documentation edit.\n")
    monkeypatch.setattr(__import__(__name__, fromlist=["ROOT"]), "ROOT", source)
    root, copied_pin = portable_copy.__wrapped__(tmp_path / "target")
    copied_pin["risk_prompt"] = "unreviewed_prompt"
    (root / "INTEGRATION_PIN.json").write_bytes(json.dumps(copied_pin).encode())
    with pytest.raises(ValueError, match="risk prompt pin mismatch"):
        verify_n2_review.verify(root)


def test_approved_source_reproduces_dev191_without_approval(tmp_path):
    target = tmp_path / "dev191"
    build(ROOT / "data/legal_corpus_v2_draft", target)
    snapshot = ROOT / "data/legal_corpus_n2_review_20261208"
    for name in ("manifest.yaml", "provisions.jsonl", "edges.jsonl", "label_map.yaml"):
        assert (target / name).read_bytes() == (snapshot / name).read_bytes().replace(b"\r\n", b"\n")
    assert not (target / "review_receipts.json").exists()
