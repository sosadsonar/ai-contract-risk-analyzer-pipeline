"""Unit tests for ACRA Medallion Legal Data Engineering Pipeline (Bronze/Silver/Gold)."""

from __future__ import annotations

import json
from pathlib import Path

from app.legal.pipeline_de import (
    append_jsonl,
    compute_provisions_diff,
    extract_relation_candidates,
    is_unchanged_bronze,
    load_bronze_receipts,
    record_quarantine,
    render_diff_markdown,
)


def test_bronze_idempotency_and_quarantine(tmp_path: Path) -> None:
    receipts_file = tmp_path / "bronze/receipts.jsonl"
    quarantine_file = tmp_path / "quarantine/dead_letter.jsonl"

    append_jsonl(
        receipts_file,
        {"document_id": "ND74_2024", "sha256": "abc123", "status": "INGESTED"},
    )
    latest = load_bronze_receipts(receipts_file)
    assert is_unchanged_bronze("ND74_2024", "abc123", latest) is True
    assert is_unchanged_bronze("ND74_2024", "def456", latest) is False
    assert is_unchanged_bronze("NEW_DOC", "abc123", latest) is False

    entry = record_quarantine(
        quarantine_file,
        document_id="ND219_2025",
        version="219/2025/NĐ-CP",
        reason="SCANNED_NO_TEXT",
        source_url="https://vanban.chinhphu.vn/example",
        sha256="deadbeef",
    )
    assert entry["reason"] == "SCANNED_NO_TEXT"
    rows = [json.loads(l) for l in quarantine_file.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(rows) == 1 and rows[0]["document_id"] == "ND219_2025"


def test_extract_relation_candidates_replaces_and_amends() -> None:
    provs = [
        {
            "citation_id": "ND293_2025:art5:cl2",
            "document_id": "ND293_2025",
            "version": "293/2025/NĐ-CP",
            "content": "2. Nghị định này thay thế Nghị định số 74/2024/NĐ-CP ngày 30/6/2024 của Chính phủ.",
        },
        {
            "citation_id": "ND70_2023:art1",
            "document_id": "ND70_2023",
            "version": "70/2023/NĐ-CP",
            "content": "Điều 1. Sửa đổi, bổ sung một số điều của Nghị định số 152/2020/NĐ-CP.",
        },
    ]
    cands = extract_relation_candidates(provs)
    pairs = {(c["from_document_id"], c["to_version_ref"], c["edge_type"]) for c in cands}
    assert ("ND293_2025", "74/2024/NĐ-CP", "REPLACES") in pairs
    assert ("ND70_2023", "152/2020/NĐ-CP", "AMENDS") in pairs


def test_compute_provisions_diff_and_markdown() -> None:
    before = [
        {"citation_id": "A:art1", "effective_from": "2020-01-01", "effective_to": None, "version": "1", "content": "old"},
        {"citation_id": "A:art2", "effective_from": "2020-01-01", "effective_to": None, "version": "1", "content": "same"},
        {"citation_id": "A:art3", "effective_from": "2020-01-01", "effective_to": None, "version": "1", "content": "drop"},
    ]
    after = [
        {"citation_id": "A:art1", "effective_from": "2020-01-01", "effective_to": "2025-12-31", "version": "1", "content": "old"},
        {"citation_id": "A:art2", "effective_from": "2020-01-01", "effective_to": None, "version": "1", "content": "same"},
        {"citation_id": "B:art1", "effective_from": "2026-01-01", "effective_to": None, "version": "2", "content": "new"},
    ]
    diff = compute_provisions_diff(before, after)
    assert diff.added == ("B:art1@2026-01-01",)
    assert diff.modified == ("A:art1@2020-01-01",)
    assert diff.removed == ("A:art3@2020-01-01",)
    assert diff.unchanged_count == 1

    md = render_diff_markdown(
        diff,
        corpus_version="test_v2",
        quarantined_count=2,
        relation_candidates_count=5,
        reused_vectors=1740,
        encoded_vectors=0,
    )
    assert "Added:** `+1`" in md
    assert "reused `1740` vectors" in md
