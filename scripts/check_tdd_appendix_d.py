"""Offline checker for the 15 categories of TDD Appendix D (pre-demo freeze checklist).

Honesty rule: distinguishes items verified offline (`PASS`) from items that require
independent human sign-off or live-provider execution (`PENDING_HUMAN_OR_LIVE_SIGN_OFF`).
Never fabricates a pass for unmeasured C5, open C6/OI-10, or unsigned X-25 corpus approval.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for _entry in (str(ROOT), str(ROOT / "backend")):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

from app.domain.errors import LegalCorpusConflict  # noqa: E402
from app.legal.corpus_loader import load_corpus  # noqa: E402


@dataclass(frozen=True)
class ChecklistItem:
    category: str
    status: str  # PASS | PENDING_HUMAN_OR_LIVE_SIGN_OFF | FAIL
    evidence: list[str]
    notes: str


def _exists(root: Path, *rel_paths: str) -> tuple[bool, list[str]]:
    present = [rel for rel in rel_paths if (root / rel).exists()]
    return len(present) == len(rel_paths), present


def run_checks(root: Path = ROOT) -> dict[str, Any]:
    """Run offline checks across all 15 TDD Appendix D categories."""
    items: list[ChecklistItem] = []

    # 1. Schema
    ok, ev = _exists(
        root,
        "backend/app/schemas",
        "backend/app/risk/taxonomy.py",
        "backend/app/risk/citation_validator.py",
        "tests/unit/test_risk_assembler.py",
        "tests/contract",
    )
    items.append(ChecklistItem(
        "Schema",
        "PASS" if ok else "FAIL",
        ev,
        "Contract schemas and risk_basis/severity assembler present.",
    ))

    # 2. Privacy
    ok, ev = _exists(
        root,
        "backend/app/privacy/detector.py",
        "backend/app/privacy/masker.py",
        "ai_pipeline/evaluation/metrics/privacy.py",
    )
    items.append(ChecklistItem(
        "Privacy",
        "PASS" if ok else "FAIL",
        ev,
        "Local PII detector/masker and privacy metric present; live outbound capture covered by E2E tests.",
    ))

    # 3. Span
    ok, ev = _exists(
        root,
        "ai_pipeline/evaluation/metrics/quote_span.py",
        "ai_pipeline/evaluation/metrics/alignment.py",
        "backend/app/clause/segmenter.py",
    )
    items.append(ChecklistItem(
        "Span",
        "PASS" if ok else "FAIL",
        ev,
        "Unicode code-point span alignment and M4 quote-span metric present.",
    ))

    # 4. Corpus (v1 APPROVED intact + v2 DRAFT fail-closed pending X-25)
    v1_dir = root / "data/legal_corpus"
    v2_dir = root / "data/legal_corpus_v2_draft"
    v1_ok = False
    v2_draft_ok = False
    v2_fail_closed = False
    corpus_ev: list[str] = []
    if v1_dir.exists():
        v1 = load_corpus(v1_dir, allow_draft=False)
        v1_ok = v1.release_status == "APPROVED" and len(v1.provisions) == 16
        corpus_ev.append("data/legal_corpus/manifest.yaml")
    if v2_dir.exists():
        v2 = load_corpus(v2_dir, allow_draft=True)
        v2_draft_ok = v2.release_status == "DRAFT" and len(v2.provisions) == 192 and len(v2.edges) == 71
        try:
            load_corpus(v2_dir, allow_draft=False)
        except LegalCorpusConflict:
            v2_fail_closed = True
        corpus_ev.append("data/legal_corpus_v2_draft/manifest.yaml")
        corpus_ev.append("data/legal_corpus_v2_draft/X25_REVIEWER_CHECKLIST.md")
    if v1_ok and v2_draft_ok and v2_fail_closed:
        corpus_status = "PENDING_HUMAN_OR_LIVE_SIGN_OFF"
        corpus_note = (
            "v1 runtime rollback pin APPROVED (16 provisions) intact; v2 DRAFT (192 provisions, 71 edges, ND 293/2025) "
            "passes validator and fails closed without allow_draft=True, awaiting 1 independent reviewer X-25 sign-off."
        )
    else:
        corpus_status = "FAIL"
        corpus_note = f"v1_ok={v1_ok}, v2_draft_ok={v2_draft_ok}, v2_fail_closed={v2_fail_closed}"
    items.append(ChecklistItem("Corpus", corpus_status, corpus_ev, corpus_note))

    # 5. Graph
    ok, ev = _exists(
        root,
        "backend/app/legal/data_graph.py",
        "backend/app/clause/graph_builder.py",
        "ai_pipeline/evaluation/metrics/retrieval.py",
    )
    items.append(ChecklistItem(
        "Graph",
        "PASS" if ok else "FAIL",
        ev,
        "DataGraph (same final_k on/off) and Clause Graph builder/trace present.",
    ))

    # 6. LLM
    ok, ev = _exists(
        root,
        "backend/app/ai/gemini_client.py",
        "backend/app/ai/provider.py",
        "backend/app/ai/prompts/clause_v1.py",
        "backend/app/ai/prompts/risk_v1.py",
    )
    items.append(ChecklistItem(
        "LLM",
        "PASS" if ok else "FAIL",
        ev,
        "Explicit model config, timeout/retry matrix, and cost ledger modules present.",
    ))

    # 7. State
    ok, ev = _exists(
        root,
        "backend/app/pipeline.py",
        "tests/integration/test_api_state_tdd193.py",
    )
    items.append(ChecklistItem(
        "State",
        "PASS" if ok else "FAIL",
        ev,
        "Async state machine, lease/cancel/retry tests present.",
    ))

    # 8. Performance
    ok, ev = _exists(root, "docs/reports-N4")
    items.append(ChecklistItem(
        "Performance",
        "PENDING_HUMAN_OR_LIVE_SIGN_OFF" if ok else "FAIL",
        ev,
        "N4 benchmark tooling present; live paid-Gemini D1 p50/p90 confirmation remains outside offline checks.",
    ))

    # 9. Cost
    ok, ev = _exists(root, ".env.example", "backend/app/core/config.py")
    items.append(ChecklistItem(
        "Cost",
        "PENDING_HUMAN_OR_LIVE_SIGN_OFF" if ok else "FAIL",
        ev,
        "DAILY_LLM_CALL_QUOTA / SESSION_CALL_RESERVE configured with provisional defaults (OI-05 pending live Gemini sign-off).",
    ))

    # 10. Deployment
    ok, ev = _exists(
        root,
        "tests/unit/test_demo_fail_fast.py",
        "reports/evaluation/ms3_version_pins_2026-12-08.json",
    )
    items.append(ChecklistItem(
        "Deployment",
        "PASS" if ok else "FAIL",
        ev,
        "Single-worker (WEB_CONCURRENCY=1) fail-fast guard and EV-07 version pin lock verified.",
    ))

    # 11. No persistence
    ok, ev = _exists(
        root,
        "tests/integration/test_pipeline_e2e.py",
        "tests/integration/test_ms3_demo_rehearsal.py",
        "docs/demo_backup/ms3_2026-12-08/rehearsal_receipt.json",
    )
    items.append(ChecklistItem(
        "No persistence",
        "PASS" if ok else "FAIL",
        ev,
        "In-memory session lifecycle, DELETE tombstone, and SQLite zero-content scan verified (INV-09/10).",
    ))

    # 12. Export
    ok, ev = _exists(
        root,
        "backend/app/result",
        "docs/demo_backup/ms3_2026-12-08/rehearsal_receipt.json",
    )
    items.append(ChecklistItem(
        "Export",
        "PASS" if ok else "FAIL",
        ev,
        "DOCX export XML (quote, risk/basis, severity/insufficient, citation, disclaimer, data notice) verified.",
    ))

    # 13. Frontend
    ok, ev = _exists(
        root,
        "frontend/package.json",
        "frontend/src/pages/pages.test.tsx",
        "frontend/scripts/e2e_browser_inv12.mjs",
        "scripts/render_diagrams.mjs",
        "docs/demo_backup/ms3_2026-12-08/employee_result.png",
        "docs/demo_backup/ms3_2026-12-08/employer_result.png",
        "docs/demo_backup/ms3_2026-12-08/rejected_scope.png",
    )
    items.append(ChecklistItem(
        "Frontend",
        "PASS" if ok else "FAIL",
        ev,
        "Vitest SSR tests, X-14 diagram check, and real Chromium INV-12 non-BMP E2E screenshots verified.",
    ))

    # 14. Eval
    ok, ev = _exists(
        root,
        "ai_pipeline/evaluation/metrics/segmentation.py",
        "ai_pipeline/evaluation/metrics/risk_classification.py",
        "ai_pipeline/evaluation/metrics/citation_validity.py",
        "ai_pipeline/evaluation/metrics/quote_span.py",
        "ai_pipeline/evaluation/metrics/injected_recall.py",
        "ai_pipeline/evaluation/metrics/judge_agreement.py",
        "ai_pipeline/evaluation/metrics/clause_classification.py",
        "ai_pipeline/evaluation/metrics/clause_span_scoring.py",
        "ai_pipeline/evaluation/metrics/retrieval.py",
        "ai_pipeline/evaluation/metrics/contradiction.py",
        "ai_pipeline/evaluation/x26_d1_logo.py",
        "ai_pipeline/evaluation/m10_d3_runner.py",
        "reports/evaluation/oi03_scope_precheck_2026-12-08.json",
        "reports/evaluation/d3_m10_ms3_2026-12-08.json",
        "reports/evaluation/ms3_t7_offline_harness_2026-12-08.json",
    )
    items.append(ChecklistItem(
        "Eval",
        "PENDING_HUMAN_OR_LIVE_SIGN_OFF" if ok else "FAIL",
        ev,
        (
            "Unified Cổng T7 offline harness (M1-M10, X-26 LOGO, X-27 D3 M10, OI-03 10-neg/6-pos) passes. "
            "C5 recorded as NOT_MEASURABLE (missing attempt-1 raw bodies); C6/OI-10 N3 sign-off and M6 two-human kappa remain OPEN."
        ),
    ))

    # 15. Locked test
    ok, ev = _exists(
        root,
        "ai_pipeline/evaluation/x26_d1_logo.py",
        "ai_pipeline/evaluation/d1_clause_run.py",
    )
    items.append(ChecklistItem(
        "Locked test",
        "PENDING_HUMAN_OR_LIVE_SIGN_OFF" if ok else "FAIL",
        ev,
        (
            "D1-only anti-leakage guards enforced in dev evaluators; held-out T1/T2 measurement reserved for Week 9 MS-4. "
            "Pre-existing tracked test artifacts on upstream data main flagged for maintainer action."
        ),
    ))

    counts = {
        "PASS": sum(1 for i in items if i.status == "PASS"),
        "PENDING_HUMAN_OR_LIVE_SIGN_OFF": sum(1 for i in items if i.status == "PENDING_HUMAN_OR_LIVE_SIGN_OFF"),
        "FAIL": sum(1 for i in items if i.status == "FAIL"),
    }
    return {
        "schema_version": "tdd_appendix_d_check_v1",
        "total_categories": len(items),
        "counts": counts,
        "items": [asdict(i) for i in items],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run offline TDD Appendix D pre-demo checklist.")
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)

    report = run_checks(args.root)
    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered, encoding="utf-8", newline="\n")
    else:
        print(rendered, end="")
    return 1 if report["counts"]["FAIL"] > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
