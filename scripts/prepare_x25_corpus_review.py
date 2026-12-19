"""X-25 fail-closed review bundle auditor, template generator, and verifier for legal_corpus_v2_draft.

Never fabricates human signatures: generated templates use decision='PENDING' and empty
reviewer_independent, so app.legal.corpus_review.validate_review_bundle() rejects them until
an independent human reviewer (distinct from reviewer_n2) completes and signs them.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
for _entry in (str(ROOT), str(ROOT / "backend")):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

from app.domain.errors import LegalCorpusConflict  # noqa: E402
from app.legal.corpus_loader import load_corpus  # noqa: E402
from app.legal.corpus_review import validate_review_bundle  # noqa: E402

from scripts.x25_retrieval import audit_retrieval  # noqa: E402

DEFAULT_CORPUS_DIR = ROOT / "data/legal_corpus_v2_draft"
OFFICIAL_SOURCES_KNOWN: dict[str, dict[str, str]] = {
    "BLLD2019": {
        "source_id": "SRC_BLLD2019_PHAPLUAT_20261208",
        "source_url": "https://phapluat.gov.vn/legal-documents/139264?tabName=noidung",
        "source_sha256": "efa68ae8c16997748c2dc4d4178e1be02e357faa7c8f525c8564548e7f0a2dd0",
        "accessed_on": "2026-12-08",
        "amendment_chain": (
            "45/2019/QH14; checked 71/2025/QH15, 113/2025/QH15, 124/2025/QH15 "
            "(art29/36/124/125/126/130 unamended)"
        ),
    },
    "ND293_2025": {
        "source_id": "SRC_ND293_2025_PHAPLUAT_20261208",
        "source_url": "https://phapluat.gov.vn/legal-documents/183939?tabName=noidung",
        "source_sha256": "5243e0e27881686bdc478a8af6182e11c41a94ec9d1f9a0da4405a497fff2016",
        "accessed_on": "2026-12-08",
        "amendment_chain": "293/2025/NĐ-CP effective 2026-01-01 (replaces 74/2024/NĐ-CP)",
    },
}


def audit_corpus_v2_draft(corpus_dir: Path = DEFAULT_CORPUS_DIR) -> dict[str, Any]:
    """Verify structural, X-24, X-29, and release policy for corpus v2."""
    corpus = load_corpus(corpus_dir, allow_draft=True)
    policy = None
    try:
        strict = load_corpus(corpus_dir, allow_draft=False)
    except LegalCorpusConflict:
        if corpus.release_status != "DRAFT":
            raise
        policy_ok = True
    else:
        policy_ok = strict.release_status == corpus.release_status == "APPROVED"
        policy = json.loads((corpus_dir / "review_receipts.json").read_bytes()).get("approval_policy")

    prov_by_id = {p.citation_id: p for p in corpus.provisions}
    doc_meta: dict[str, set[tuple[str, str]]] = {}
    for p in corpus.provisions:
        doc_meta.setdefault(p.document_id, set()).add((p.document_name, p.version))
    uniform_doc_meta = all(len(pairs) == 1 for pairs in doc_meta.values())

    art130 = prov_by_id.get("BLLD2019:art130")
    art130_heading_only = art130 is not None and len(art130.content.strip()) < 120
    art130_not_in_label_map = all(
        "BLLD2019:art130" not in weights for weights in corpus.label_map.values()
    )
    art124_split_ok = all(f"BLLD2019:art124:cl{i}" in prov_by_id for i in range(1, 5))
    art126_edge_ok = any(
        e.from_citation_id == "BLLD2019:art125:cl3"
        and e.to_citation_id == "BLLD2019:art126"
        and e.edge_type == "REFERS_TO"
        for e in corpus.edges
    )
    nd293 = prov_by_id.get("ND293_2025:art3:cl1")
    nd293_ok = (
        nd293 is not None
        and nd293.effective_from.isoformat() == "2026-01-01"
        and "3.700.000" in nd293.content
        and "17.800" in nd293.content
        and corpus.label_map.get("COMPENSATION_BENEFITS", {}).get("ND293_2025:art3:cl1") == 0.85
    )

    retrieval = audit_retrieval(corpus_dir, corpus)

    checks = {
        "release_policy_enforced": policy_ok,
        "provision_count_192": len(corpus.provisions) == 192,
        "edge_count_71": len(corpus.edges) == 71,
        "label_count_12": len(corpus.label_map) == 12,
        "uniform_document_name_and_version": uniform_doc_meta,
        "x24_art130_heading_only_and_excluded": art130_heading_only and art130_not_in_label_map,
        "x24_art124_split_cl1_to_cl4": art124_split_ok,
        "x24_art125_cl3_refers_to_art126": art126_edge_ok,
        "x29_nd293_region_iv_and_weight": nd293_ok,
        "receipt_retrieval_checks_clean": retrieval["stored_receipt_valid"],
        "retrieval_replay_passed": retrieval["retrieval_replay_passed"],
    }
    return {
        "corpus_version": corpus.corpus_version,
        "graph_version": corpus.graph_version,
        "release_status": corpus.release_status,
        "document_ids": sorted(doc_meta),
        "approval_policy": policy,
        "retrieval": retrieval,
        "checks": checks,
        "all_technical_checks_passed": all(checks.values()),
    }


def _approved_reference(folder: Path) -> dict:
    """Read the exact receipt pinned by the already validated release manifest."""
    manifest = yaml.safe_load((folder / "manifest.yaml").read_bytes())
    raw = (folder / "review_receipts.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != manifest["checksums"].get("review_receipts.json"):
        raise LegalCorpusConflict("Approved review receipt checksum mismatch")
    return json.loads(raw)


def _unsigned_copy(reference: dict, reviewer: str, reviewed_on: str) -> dict:
    # Copy evidence only. Never carry forward an approval or a previous signer's identity.
    pending = dict(decision="PENDING", reviewer_n2=reviewer, reviewer_independent="", reviewed_on=reviewed_on)
    fields = {
        "provisions": ("citation_id", "version", "content_sha256", "effective_from", "effective_to", "amendment_chain"),
        "edges": ("from_citation_id", "to_citation_id", "edge_type", "origin"),
        "labels": ("label", "citation_id", "weight"),
    }
    result = {}
    for section, keys in fields.items():
        result[section] = [
            {**pending, **{key: row.get(key) for key in (*keys, "source_id", "source_locator")}}
            for row in reference[section]
        ]
    result["sources"] = [
        {**{key: row[key] for key in ("source_id", "document_id", "source_url", "source_sha256", "accessed_on")},
         "rights_status": "PENDING_INDEPENDENT_HUMAN_VERIFICATION"}
        for row in reference["sources"]
    ]
    result["release"] = {**pending, "note": "Pending independent review of the approved corpus."}
    return result


def build_unsigned_review_template(
    corpus_dir: Path = DEFAULT_CORPUS_DIR,
    *,
    reviewer_n2: str = "Ngô Hoàng Nhật (N1 covering N2)",
    reviewed_on: str = "2026-12-08",
) -> dict[str, Any]:
    """Build an unsigned review_receipts template matching app.legal.corpus_review schema."""
    corpus = load_corpus(corpus_dir, allow_draft=True)
    if corpus.release_status == "APPROVED":
        return _unsigned_copy(_approved_reference(corpus_dir), reviewer_n2, reviewed_on)
    doc_ids = sorted({p.document_id for p in corpus.provisions})

    sources: list[dict[str, Any]] = []
    source_id_by_doc: dict[str, str] = {}
    for doc_id in doc_ids:
        known = OFFICIAL_SOURCES_KNOWN.get(doc_id)
        if known:
            source_id_by_doc[doc_id] = known["source_id"]
            sources.append({
                "source_id": known["source_id"],
                "document_id": doc_id,
                "source_url": known["source_url"],
                "source_sha256": known["source_sha256"],
                "accessed_on": known["accessed_on"],
                "rights_status": "PENDING_INDEPENDENT_HUMAN_VERIFICATION",
            })
        else:
            sid = f"SRC_{doc_id}_PENDING_OFFICIAL_SHA256"
            source_id_by_doc[doc_id] = sid
            sources.append({
                "source_id": sid,
                "document_id": doc_id,
                "source_url": "https://phapluat.gov.vn/he-thong-van-ban-phap-luat",
                "source_sha256": "0" * 64,
                "accessed_on": reviewed_on,
                "rights_status": "PENDING_INDEPENDENT_HUMAN_VERIFICATION",
            })

    prov_by_id = {p.citation_id: p for p in corpus.provisions}
    provisions: list[dict[str, Any]] = []
    for p in corpus.provisions:
        known = OFFICIAL_SOURCES_KNOWN.get(p.document_id)
        provisions.append({
            "citation_id": p.citation_id,
            "version": p.version,
            "source_id": source_id_by_doc[p.document_id],
            "source_locator": f"Điều {p.article}" + (f" Khoản {p.clause}" if p.clause else ""),
            "content_sha256": hashlib.sha256(p.content.encode("utf-8")).hexdigest(),
            "effective_from": p.effective_from.isoformat(),
            "effective_to": p.effective_to.isoformat() if p.effective_to else None,
            "amendment_chain": (
                known["amendment_chain"] if known else f"{p.version} (pending independent amendment check)"
            ),
            "decision": "PENDING",
            "reviewer_n2": reviewer_n2,
            "reviewer_independent": "",
            "reviewed_on": reviewed_on,
        })

    edges: list[dict[str, Any]] = []
    for e in corpus.edges:
        src_doc = prov_by_id[e.from_citation_id].document_id
        edges.append({
            "from_citation_id": e.from_citation_id,
            "to_citation_id": e.to_citation_id,
            "edge_type": e.edge_type,
            "origin": e.origin,
            "source_id": source_id_by_doc[src_doc],
            "source_locator": f"{e.from_citation_id} -> {e.to_citation_id}",
            "decision": "PENDING",
            "reviewer_n2": reviewer_n2,
            "reviewer_independent": "",
            "reviewed_on": reviewed_on,
        })

    labels: list[dict[str, Any]] = []
    for label, weights in sorted(corpus.label_map.items()):
        for cid, weight in sorted(weights.items()):
            doc_id = prov_by_id[cid].document_id
            labels.append({
                "label": label,
                "citation_id": cid,
                "weight": weight,
                "source_id": source_id_by_doc[doc_id],
                "source_locator": f"{label} -> {cid}",
                "decision": "PENDING",
                "reviewer_n2": reviewer_n2,
                "reviewer_independent": "",
                "reviewed_on": reviewed_on,
            })

    return {
        "sources": sources,
        "provisions": provisions,
        "edges": edges,
        "labels": labels,
        "release": {
            "decision": "PENDING",
            "reviewer_n2": reviewer_n2,
            "reviewer_independent": "",
            "reviewed_on": reviewed_on,
            "note": (
                "Template generated for X-25 independent review of legal_corpus_v2_draft. "
                "Fail-closed until a distinct human reviewer verifies sources/text/effectivity and signs."
            ),
        },
    }


def verify_signed_receipt(corpus_dir: Path, receipt_path: Path) -> None:
    """Validate a signed review_receipts.json against corpus using app.legal.corpus_review."""
    corpus = load_corpus(corpus_dir, allow_draft=True)
    approved = _approved_reference(corpus_dir) if corpus.release_status == "APPROVED" else None
    validate_review_bundle(corpus, receipt_path.read_bytes(), approved=approved)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus-dir", type=Path, default=DEFAULT_CORPUS_DIR)
    parser.add_argument("--audit", action="store_true")
    parser.add_argument("--emit-template", type=Path, default=None)
    parser.add_argument("--verify-signed", type=Path, help="Independent review only. Use --audit for the manifest-bound release.")
    args = parser.parse_args()

    if args.emit_template is not None:
        template = build_unsigned_review_template(args.corpus_dir)
        args.emit_template.parent.mkdir(parents=True, exist_ok=True)
        args.emit_template.write_text(
            json.dumps(template, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps({
            "emitted": str(args.emit_template),
            "provisions": len(template["provisions"]),
            "edges": len(template["edges"]),
            "labels": len(template["labels"]),
        }))
        return 0

    if args.verify_signed is not None:
        verify_signed_receipt(args.corpus_dir, args.verify_signed)
        print(json.dumps({"verified": True, "receipt": str(args.verify_signed)}))
        return 0

    summary = audit_corpus_v2_draft(args.corpus_dir)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if summary["all_technical_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
