"""Single-command CLI runner for the ACRA Legal Data Engineering Pipeline (Bronze -> Silver -> Gold).

Usage:
  # Local fast run (process drop_docx + validate + diff + incremental index check):
  python scripts/run_legal_de_pipeline.py --skip-web

  # Full scheduled run (also check vanban.chinhphu.vn for updates + rebuild index if changed):
  python scripts/run_legal_de_pipeline.py --with-web

  # CI validation mode (no ONNX model needed):
  python scripts/run_legal_de_pipeline.py --skip-web --skip-embed
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

from app.legal.corpus_loader import load_corpus  # noqa: E402
from app.legal.corpus_validator import validate_corpus  # noqa: E402
from app.legal.data_graph import DataGraph  # noqa: E402
from app.legal.pipeline_de import (  # noqa: E402
    append_jsonl,
    compute_provisions_diff,
    extract_relation_candidates,
    incremental_atomic_index_update,
    load_bronze_receipts,
    record_quarantine,
    render_diff_markdown,
    utc_now_iso,
)

CORPUS_DIR = ROOT / "data/legal_corpus_2018_2026"
BRONZE_RECEIPTS = CORPUS_DIR / "bronze/receipts.jsonl"
QUARANTINE_FILE = CORPUS_DIR / "quarantine/dead_letter.jsonl"
SILVER_RELATIONS = CORPUS_DIR / "silver/relation_candidates.json"
GOLD_DIFF_JSON = CORPUS_DIR / "gold/diff_report.json"
GOLD_DIFF_MD = CORPUS_DIR / "gold/DIFF_REPORT.md"
RUNS_DIR = CORPUS_DIR / "runs"
INDEX_PATH = CORPUS_DIR / "legal.sqlite3"


def _load_provs(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def main() -> None:
    parser = argparse.ArgumentParser(description="Run ACRA Medallion Legal Data Pipeline")
    parser.add_argument("--with-web", action="store_true", help="Also poll vanban.chinhphu.vn for planned docs")
    parser.add_argument("--skip-web", action="store_true", help="Skip network polling (local/CI mode)")
    parser.add_argument("--skip-embed", action="store_true", help="Skip SQLite vector index update")
    args = parser.parse_args()

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    before_provs = _load_provs(CORPUS_DIR / "provisions.jsonl")

    # 1. Bronze: process any drop-in local .docx/.txt/.pdf files + optional web ingestion
    import ingest_local_docs

    ingest_local_docs.main()

    quarantined_now = 0
    raw_receipts_path = CORPUS_DIR / "raw_sources/receipts.json"
    latest_bronze = load_bronze_receipts(BRONZE_RECEIPTS)

    if args.with_web and not args.skip_web:
        import ingest_chinhphu

        ingest_chinhphu.ingest_from_registry()

    if raw_receipts_path.is_file():
        raw_receipts = json.loads(raw_receipts_path.read_text(encoding="utf-8"))
        for r in raw_receipts:
            doc_id = r.get("document_id", "")
            status = r.get("status", "")
            sha = r.get("sha256")
            if status in {"NO_TEXT_LAYER", "SCANNED_NO_TEXT", "PARSE_EMPTY", "NOT_FOUND"}:
                record_quarantine(
                    QUARANTINE_FILE,
                    document_id=doc_id,
                    version=r.get("version", ""),
                    reason=status,
                    source_url=r.get("source_url") or r.get("pdf_url"),
                    sha256=sha,
                    detail="Routed to Dead-Letter Queue: requires verified text/DOCX source (no blind OCR).",
                )
                quarantined_now += 1
            elif status == "INGESTED" and (doc_id not in latest_bronze or latest_bronze[doc_id].get("sha256") != sha):
                append_jsonl(
                    BRONZE_RECEIPTS,
                    {
                        "timestamp": utc_now_iso(),
                        "document_id": doc_id,
                        "version": r.get("version", ""),
                        "source_url": r.get("source_url") or r.get("pdf_url"),
                        "sha256": sha,
                        "status": "INGESTED",
                        "provisions": r.get("provisions", 0),
                    },
                )

    # 2. Silver -> Gold build + strict Data Contract Quality Gate
    import build_corpus_2018_2026

    build_corpus_2018_2026.build()

    after_provs = _load_provs(CORPUS_DIR / "provisions.jsonl")
    corpus = load_corpus(CORPUS_DIR, allow_draft=True)
    validate_corpus(corpus)
    graph = DataGraph(corpus, allow_draft=True)

    # 3. Silver: extract REPLACES/AMENDS candidates for audit/review
    rel_candidates = extract_relation_candidates(after_provs)
    SILVER_RELATIONS.parent.mkdir(parents=True, exist_ok=True)
    SILVER_RELATIONS.write_text(json.dumps(rel_candidates, ensure_ascii=False, indent=2), encoding="utf-8")

    # 4. Gold: compute provision-level diff
    diff = compute_provisions_diff(before_provs, after_provs)

    # 5. Gold Serving: incremental embedding check + atomic SQLite swap
    index_stats: dict = {"status": "SKIPPED", "reused_vectors": 0, "encoded_vectors": 0}
    if not args.skip_embed:
        model_dir = Path(
            os.getenv(
                "EMBEDDING_MODEL_DIR",
                r"D:\ACRA17\Work\Tu_B_review\admin_ce2e1ed\runtime\ait-dea33aa1ab339f38d66ae0a40e6c40e0a9249568",
            )
        )
        encoder = None
        if model_dir.is_dir():
            from app.legal import semantic as s

            os.environ.setdefault("HF_HUB_OFFLINE", "1")
            encoder = s.Encoder(model_dir, cuda=False)
        index_stats = incremental_atomic_index_update(CORPUS_DIR, INDEX_PATH, encoder)

    # 6. Persist Gold Diff Report + Run Telemetry
    GOLD_DIFF_JSON.parent.mkdir(parents=True, exist_ok=True)
    GOLD_DIFF_JSON.write_text(json.dumps(diff.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    GOLD_DIFF_MD.write_text(
        render_diff_markdown(
            diff,
            corpus_version=corpus.corpus_version,
            quarantined_count=quarantined_now,
            relation_candidates_count=len(rel_candidates),
            reused_vectors=index_stats.get("reused_vectors", 0),
            encoded_vectors=index_stats.get("encoded_vectors", 0),
        ),
        encoding="utf-8",
    )

    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    run_summary = {
        "run_id": run_id,
        "timestamp": utc_now_iso(),
        "corpus_version": corpus.corpus_version,
        "documents_count": len({p.document_id for p in corpus.provisions}),
        "provisions_count": len(corpus.provisions),
        "manual_edges_count": len(corpus.edges),
        "graph_relations_count": len(graph.relations),
        "quarantined_docs": quarantined_now,
        "relation_candidates": len(rel_candidates),
        "diff": diff.to_dict(),
        "vector_index": index_stats,
    }
    (RUNS_DIR / f"run_{run_id}.json").write_text(json.dumps(run_summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(run_summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
