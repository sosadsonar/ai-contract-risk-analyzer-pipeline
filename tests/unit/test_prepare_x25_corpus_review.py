"""Offline unit tests for X-25 corpus v2 draft audit and fail-closed review bundle tooling."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from app.domain.errors import LegalCorpusConflict
from test_x25_source_integrity import make_draft_corpus, resolve_sources

from scripts.prepare_x25_corpus_review import (
    DEFAULT_CORPUS_DIR,
    audit_corpus_v2_draft,
    build_unsigned_review_template,
    verify_signed_receipt,
)


def test_audit_corpus_v2_draft_passes_all_technical_checks() -> None:
    summary = audit_corpus_v2_draft(DEFAULT_CORPUS_DIR)
    assert summary["release_status"] == "APPROVED"
    assert summary["approval_policy"] == "OWNER_SINGLE_APPROVER_AI_ASSISTED_V1"
    assert summary["all_technical_checks_passed"] is True
    assert summary["checks"]["release_policy_enforced"] is True
    assert summary["checks"]["x29_nd293_region_iv_and_weight"] is True


def test_owner_receipt_does_not_count_as_independent_review() -> None:
    with pytest.raises(LegalCorpusConflict):
        verify_signed_receipt(DEFAULT_CORPUS_DIR, DEFAULT_CORPUS_DIR / "review_receipts.json")


def test_draft_requires_opt_in(tmp_path: Path) -> None:
    folder = shutil.copytree(DEFAULT_CORPUS_DIR, tmp_path / "draft")
    manifest = folder / "manifest.yaml"
    text = manifest.read_text().replace("release_status: APPROVED", "release_status: DRAFT")
    manifest.write_text(text.split("  review_receipts.json:")[0], newline="\n")
    (folder / "review_receipts.json").unlink()
    summary = audit_corpus_v2_draft(folder)
    assert summary["release_status"] == "DRAFT"
    assert summary["approval_policy"] is None
    assert summary["all_technical_checks_passed"]


def test_modified_approval_fails_audit(tmp_path: Path) -> None:
    folder = shutil.copytree(DEFAULT_CORPUS_DIR, tmp_path / "modified")
    receipt = folder / "review_receipts.json"
    receipt.write_bytes(receipt.read_bytes() + b" ")
    with pytest.raises(LegalCorpusConflict):
        audit_corpus_v2_draft(folder)


def test_unsigned_template_is_rejected_fail_closed(tmp_path: Path) -> None:
    template = build_unsigned_review_template(DEFAULT_CORPUS_DIR)
    out = tmp_path / "review_receipts.template.json"
    out.write_text(json.dumps(template, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with pytest.raises(LegalCorpusConflict):
        verify_signed_receipt(DEFAULT_CORPUS_DIR, out)


def test_same_person_reviewer_is_rejected_fail_closed(tmp_path: Path) -> None:
    x25_draft_dir = make_draft_corpus(tmp_path)
    bundle = build_unsigned_review_template(x25_draft_dir, reviewer_n2="Reviewer A")
    resolve_sources(bundle, tmp_path)
    for src in bundle["sources"]:
        src["rights_status"] = "APPROVED"
    for section in ("provisions", "edges", "labels"):
        for row in bundle[section]:
            row["decision"] = "APPROVED"
            row["reviewer_independent"] = "Reviewer A"
    bundle["release"]["decision"] = "APPROVED"
    bundle["release"]["reviewer_independent"] = "Reviewer A"

    out = tmp_path / "same_reviewer.json"
    out.write_text(json.dumps(bundle, ensure_ascii=False) + "\n", encoding="utf-8")
    with pytest.raises(LegalCorpusConflict, match="two distinct named reviewers"):
        verify_signed_receipt(x25_draft_dir, out)


def test_distinct_signed_bundle_in_tmp_path_passes_validation(tmp_path: Path) -> None:
    x25_draft_dir = make_draft_corpus(tmp_path)
    # Synthetic unit test in tmp_path only — never writes signed receipts into repository.
    bundle = build_unsigned_review_template(
        x25_draft_dir, reviewer_n2="Test Author N2", reviewed_on="2026-12-08"
    )
    resolve_sources(bundle, tmp_path)
    for src in bundle["sources"]:
        src["rights_status"] = "APPROVED"
    for section in ("provisions", "edges", "labels"):
        for row in bundle[section]:
            row["decision"] = "APPROVED"
            row["reviewer_independent"] = "Test Independent Reviewer N3"
    bundle["release"]["decision"] = "APPROVED"
    bundle["release"]["reviewer_independent"] = "Test Independent Reviewer N3"

    out = tmp_path / "signed_test_only.json"
    out.write_text(json.dumps(bundle, ensure_ascii=False) + "\n", encoding="utf-8")
    verify_signed_receipt(x25_draft_dir, out)
