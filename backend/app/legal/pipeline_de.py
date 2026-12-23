"""Medallion Data Engineering Pipeline for ACRA Multi-Era Legal Corpus (2018-2026).

Implements:
  - Bronze: Immutable raw provenance receipts (SHA-256) & idempotent change detection
  - Quarantine (Dead-Letter Queue): Isolates scanned PDFs / unparseable docs without polluting Gold
  - Silver: Canonical NFC parsing, SCD Type 2 effective intervals, and Vietnamese REPLACES/AMENDS detection
  - Quality Gate & Diff Report: Fail-fast `validate_corpus()` + `DataGraph()` + structured added/modified/removed diff
  - Gold Serving: Incremental embedding reuse (by content SHA-256) + atomic SQLite swap with rollback backup
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sqlite3
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from app.legal.corpus_loader import LegalCorpus, load_corpus
from app.legal.corpus_validator import validate_corpus
from app.legal.data_graph import DataGraph

_DOC_REF_RE = re.compile(
    r"(?:Nghị\s+định|Thông\s+tư|Luật|Bộ\s+luật)\s+(?:số\s+)?(\d{1,3}/\d{4}/[A-ZĐ0-9-]+)",
    re.IGNORECASE,
)
_REPLACES_CUE_RE = re.compile(r"\b(?:thay\s+thế|bãi\s+bỏ\s+toàn\s+bộ)\b", re.IGNORECASE)
_AMENDS_CUE_RE = re.compile(r"\b(?:sửa\s+đổi,\s*bổ\s+sung)\b", re.IGNORECASE)


def content_hash(text: str) -> str:
    return hashlib.sha256(unicodedata.normalize("NFC", text).encode("utf-8")).hexdigest()


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass(frozen=True)
class DiffSummary:
    added: tuple[str, ...]
    removed: tuple[str, ...]
    modified: tuple[str, ...]
    unchanged_count: int
    total_after: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "added_count": len(self.added),
            "removed_count": len(self.removed),
            "modified_count": len(self.modified),
            "unchanged_count": self.unchanged_count,
            "total_after": self.total_after,
            "added_sample": list(self.added[:25]),
            "removed_sample": list(self.removed[:25]),
            "modified_sample": list(self.modified[:25]),
        }


def load_bronze_receipts(receipts_path: Path) -> dict[str, dict[str, Any]]:
    """Load latest receipt per document_id from append-only Bronze receipts.jsonl."""
    latest: dict[str, dict[str, Any]] = {}
    if not receipts_path.is_file():
        return latest
    for line in receipts_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        doc_id = rec.get("document_id")
        if doc_id:
            latest[doc_id] = rec
    return latest


def append_jsonl(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def is_unchanged_bronze(
    document_id: str,
    new_sha256: str,
    latest_receipts: dict[str, dict[str, Any]],
) -> bool:
    """Idempotency guard: return True when Bronze already ingested this exact content hash."""
    prev = latest_receipts.get(document_id)
    return bool(prev and prev.get("status") == "INGESTED" and prev.get("sha256") == new_sha256)


def record_quarantine(
    quarantine_path: Path,
    *,
    document_id: str,
    version: str,
    reason: str,
    source_url: str | None = None,
    sha256: str | None = None,
    detail: str = "",
) -> dict[str, Any]:
    """Route unparseable or scanned documents to Dead-Letter Quarantine instead of polluting Gold."""
    entry = {
        "timestamp": utc_now_iso(),
        "document_id": document_id,
        "version": version,
        "reason": reason,
        "source_url": source_url,
        "sha256": sha256,
        "detail": detail,
    }
    append_jsonl(quarantine_path, entry)
    return entry


def extract_relation_candidates(
    provisions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Scan Silver provisions for statutory REPLACES / AMENDS references for review."""
    candidates: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    for rec in provisions:
        text = rec.get("content", "")
        src_doc = rec.get("document_id", "")
        src_ver = (rec.get("version") or "").upper()
        edge_type: str | None = None
        if _REPLACES_CUE_RE.search(text):
            edge_type = "REPLACES"
        elif _AMENDS_CUE_RE.search(text):
            edge_type = "AMENDS"
        if not edge_type:
            continue
        for m in _DOC_REF_RE.finditer(text):
            target_ver = m.group(1).upper()
            if target_ver == src_ver:
                continue
            key = (src_doc, target_ver, edge_type)
            if key in seen:
                continue
            seen.add(key)
            candidates.append({
                "from_document_id": src_doc,
                "from_citation_id": rec.get("citation_id"),
                "to_version_ref": target_ver,
                "edge_type": edge_type,
                "evidence_snippet": text[:180],
            })
    return candidates


def compute_provisions_diff(
    before_provs: list[dict[str, Any]],
    after_provs: list[dict[str, Any]],
) -> DiffSummary:
    """Compute exact provision-level diff keyed by (citation_id, effective_from)."""
    def _index(items: list[dict[str, Any]]) -> dict[str, str]:
        out: dict[str, str] = {}
        for r in items:
            key = f"{r['citation_id']}@{r['effective_from']}"
            sig = content_hash(f"{r['content']}|{r.get('effective_to')}|{r.get('version')}")
            out[key] = sig
        return out

    old_map = _index(before_provs)
    new_map = _index(after_provs)

    added = tuple(sorted(k for k in new_map if k not in old_map))
    removed = tuple(sorted(k for k in old_map if k not in new_map))
    modified = tuple(sorted(k for k in new_map if k in old_map and new_map[k] != old_map[k]))
    unchanged = len(new_map) - len(added) - len(modified)
    return DiffSummary(
        added=added,
        removed=removed,
        modified=modified,
        unchanged_count=unchanged,
        total_after=len(new_map),
    )


def render_diff_markdown(
    diff: DiffSummary,
    *,
    corpus_version: str,
    quarantined_count: int,
    relation_candidates_count: int,
    reused_vectors: int = 0,
    encoded_vectors: int = 0,
) -> str:
    lines = [
        f"# Legal Data Pipeline Diff Report — `{corpus_version}`",
        "",
        f"- **Generated (UTC):** `{utc_now_iso()}`",
        f"- **Total Gold Provisions:** `{diff.total_after}`",
        f"- **Added:** `+{len(diff.added)}` | **Modified:** `~{len(diff.modified)}` | **Removed:** `-{len(diff.removed)}` | **Unchanged:** `{diff.unchanged_count}`",
        f"- **Quarantined (Dead-Letter) Docs:** `{quarantined_count}`",
        f"- **Auto-Detected REPLACES/AMENDS Candidates:** `{relation_candidates_count}`",
        f"- **Incremental Vector Index:** reused `{reused_vectors}` vectors, newly encoded `{encoded_vectors}` vectors",
        "",
    ]
    if diff.added:
        lines.append("## Added Provisions (sample)")
        lines.extend(f"- `{k}`" for k in diff.added[:20])
        lines.append("")
    if diff.modified:
        lines.append("## Modified Provisions (sample)")
        lines.extend(f"- `{k}`" for k in diff.modified[:20])
        lines.append("")
    if diff.removed:
        lines.append("## Removed Provisions (sample)")
        lines.extend(f"- `{k}`" for k in diff.removed[:20])
        lines.append("")
    return "\n".join(lines)


def incremental_atomic_index_update(
    corpus_dir: Path,
    index_path: Path,
    encoder: Any | None,
) -> dict[str, Any]:
    """Incrementally update SQLite vector index reusing unchanged embeddings, then atomic swap.

    Reads ACRA's exact `law(config, id, version, source, indexed, vector, checksum)` table,
    reuses BLOBs whose `semantic.identity(p)` is unchanged, encodes only new/modified provisions
    in safe batches of 4, verifies candidate via `semantic.Index`, backs up prior index to `.bak`,
    and performs `os.replace()` for zero-downtime atomic promotion.
    """
    from app.legal import semantic as s

    corpus: LegalCorpus = load_corpus(corpus_dir, allow_draft=True)
    validate_corpus(corpus)
    DataGraph(corpus, allow_draft=True)
    config = s.CONFIG
    meta_str = s.metadata(corpus, config)

    # Fast-path: already 100% up-to-date and verified
    if index_path.is_file():
        try:
            idx = s.Index(index_path, corpus, config)
            return {
                "status": "UP_TO_DATE",
                "total_vectors": len(idx.provisions),
                "reused_vectors": len(idx.provisions),
                "encoded_vectors": 0,
                "index_bytes": index_path.stat().st_size,
            }
        except Exception:
            pass

    # Load reusable vectors keyed by exact semantic.identity(p) = (id, version, source, indexed)
    cached: dict[tuple[str, str, str, str], tuple[bytes, str]] = {}
    if index_path.is_file():
        con = sqlite3.connect(str(index_path))
        try:
            tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "law" in tables:
                for key, ver, src, idx_hash, blob, csum in con.execute(
                    "SELECT id, version, source, indexed, vector, checksum FROM law"
                ):
                    if len(blob) == 4 * config["dim"] and hashlib.sha256(blob).hexdigest() == csum:
                        cached[(key, ver, src, idx_hash)] = (blob, csum)
        finally:
            con.close()

    provisions = sorted(corpus.provisions, key=lambda p: len(p.content))
    reused_rows: list[tuple[Any, bytes, str]] = []
    missing_provs: list[Any] = []
    for p in provisions:
        ident = s.identity(p)
        hit = cached.get(ident)
        if hit is not None:
            reused_rows.append((p, hit[0], hit[1]))
        else:
            missing_provs.append(p)

    encoded_rows: list[tuple[Any, bytes, str]] = []
    if missing_provs:
        if encoder is None:
            raise RuntimeError(f"Encoder required to embed {len(missing_provs)} new/modified provisions")
        for i in range(0, len(missing_provs), 4):
            batch = missing_provs[i : i + 4]
            matrix = s.normalize(encoder.encode([s.passage(p) for p in batch]), len(batch), config["dim"])
            for p, row in zip(batch, matrix, strict=True):
                blob = row.astype("<f4").tobytes()
                encoded_rows.append((p, blob, hashlib.sha256(blob).hexdigest()))
            if (i // 4 + 1) % 100 == 0 or i + 4 >= len(missing_provs):
                print(f"  [embed] {min(i + 4, len(missing_provs))}/{len(missing_provs)} new vectors encoded", flush=True)

    tmp_path = index_path.with_suffix(".sqlite3.tmp")
    if tmp_path.exists():
        tmp_path.unlink()
    try:
        con = sqlite3.connect(str(tmp_path))
        try:
            con.execute(
                "CREATE TABLE law(config TEXT,id TEXT,version TEXT,source TEXT,indexed TEXT,"
                "vector BLOB,checksum TEXT,PRIMARY KEY(config,id,version))"
            )
            for p, blob, csum in reused_rows + encoded_rows:
                con.execute("INSERT INTO law VALUES(?,?,?,?,?,?,?)", (meta_str, *s.identity(p), blob, csum))
            con.commit()
        finally:
            con.close()

        verified = s.Index(tmp_path, corpus, config)
        if index_path.is_file():
            shutil.copy2(index_path, index_path.with_suffix(".sqlite3.bak"))
        os.replace(tmp_path, index_path)
    finally:
        tmp_path.unlink(missing_ok=True)

    return {
        "status": "SWAPPED",
        "total_vectors": len(verified.provisions),
        "reused_vectors": len(reused_rows),
        "encoded_vectors": len(encoded_rows),
        "index_bytes": index_path.stat().st_size,
    }
