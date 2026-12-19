"""Offline D1 (HDLD001-004) bug-bash geometry & eligibility audit for MS-3.

Text-free report: records only counts, span lengths, and SHA-256 digests of the
public D1 canonical text snapshots (never T1/T2, never raw contract text).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import unicodedata
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for _entry in (str(ROOT), str(ROOT / "backend")):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

from app.clause.eligibility import (  # noqa: E402
    is_eligible_clause_for_classification,
    source_position_metadata,
)
from app.clause.segmenter import segment  # noqa: E402
from app.privacy.masker import mask  # noqa: E402

D1_DOCS = ("HDLD001", "HDLD002", "HDLD003", "HDLD004")
DEFAULT_RAW_DIR = ROOT / "ai_pipeline/data/data/processed/raw_text"
DEFAULT_OUTPUT = ROOT / "reports/evaluation/d1_bugbash_geometry_2026-12-08.json"


def _load_canonical(path: Path) -> tuple[str, str]:
    raw_bytes = path.read_bytes()
    text = unicodedata.normalize("NFC", raw_bytes.decode("utf-8"))
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text, hashlib.sha256(raw_bytes).hexdigest()


def _summarize_doc(doc_id: str, path: Path) -> dict[str, Any]:
    text, digest = _load_canonical(path)
    masked = mask(text)

    v13 = segment(
        text,
        masked.masked_text,
        masked.pii_spans,
        enable_plus_lists=True,
        enable_blank_line_paragraphs=True,
        enable_list_resets=False,
    )
    v14 = segment(
        text,
        masked.masked_text,
        masked.pii_spans,
        enable_plus_lists=True,
        enable_blank_line_paragraphs=True,
        enable_list_resets=True,
    )

    def _stats(res) -> dict[str, Any]:
        pos_meta = source_position_metadata(res.clauses)
        eligible = [
            c
            for c, meta in zip(res.clauses, pos_meta)
            if is_eligible_clause_for_classification(c.original_text, meta)
        ]
        lengths = [c.end_char - c.start_char for c in res.clauses]
        return {
            "segmentation_version": res.segmentation_version,
            "total_clauses": len(res.clauses),
            "eligible_clauses": len(eligible),
            "ineligible_clauses": len(res.clauses) - len(eligible),
            "max_clause_chars": max(lengths) if lengths else 0,
            "coarse_spans_gt_600": sum(1 for n in lengths if n > 600),
        }

    return {
        "document_id": doc_id,
        "source_sha256": digest,
        "canonical_chars": len(text),
        "rules_v1_3": _stats(v13),
        "rules_v1_4": _stats(v14),
    }


def run_audit(raw_dir: Path = DEFAULT_RAW_DIR) -> dict[str, Any]:
    docs = [_summarize_doc(doc_id, raw_dir / f"{doc_id}.txt") for doc_id in D1_DOCS]
    v13_total = sum(d["rules_v1_3"]["total_clauses"] for d in docs)
    v13_elig = sum(d["rules_v1_3"]["eligible_clauses"] for d in docs)
    v13_coarse = sum(d["rules_v1_3"]["coarse_spans_gt_600"] for d in docs)
    v14_total = sum(d["rules_v1_4"]["total_clauses"] for d in docs)
    v14_elig = sum(d["rules_v1_4"]["eligible_clauses"] for d in docs)
    v14_coarse = sum(d["rules_v1_4"]["coarse_spans_gt_600"] for d in docs)
    return {
        "schema_version": "d1_bugbash_geometry_v1",
        "scope": "D1_PUBLIC_HDLD001_004_ONLY",
        "held_out_opened": False,
        "runtime_default_segmentation_version": "rules_v1.3",
        "opt_in_list_reset_segmentation_version": "rules_v1.4",
        "totals": {
            "rules_v1_3": {
                "total_clauses": v13_total,
                "eligible_clauses": v13_elig,
                "ineligible_clauses": v13_total - v13_elig,
                "coarse_spans_gt_600": v13_coarse,
            },
            "rules_v1_4": {
                "total_clauses": v14_total,
                "eligible_clauses": v14_elig,
                "ineligible_clauses": v14_total - v14_elig,
                "coarse_spans_gt_600": v14_coarse,
            },
        },
        "documents": docs,
        "notes": [
            "Text-free D1-only diagnostic; no T1/T2 files opened and no LLM calls made.",
            "eligibility.py excludes post-Article-1 signature/witness tails (HDLD003/HDLD004) "
            "and dot-only unfilled articles (HDLD004 Điều 10) without changing span partition.",
            "rules_v1.4 is opt-in (enable_list_resets=True) to keep MS-3 runtime pinned at rules_v1.3.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    report = run_audit(args.raw_dir)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["totals"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
