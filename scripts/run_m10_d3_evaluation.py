"""CLI runner for X-27 M10 D3 contradiction evaluation (Graph Off vs Graph On)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _entry in (str(ROOT), str(ROOT / "backend")):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

from ai_pipeline.evaluation.m10_d3_runner import (  # noqa: E402
    DEFAULT_D3_DIR,
    run_m10_d3_evaluation,
)

DEFAULT_OUTPUT = ROOT / "reports/evaluation/d3_m10_ms3_2026-12-08.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--d3-dir", type=Path, default=DEFAULT_D3_DIR)
    parser.add_argument("--gold", type=Path, help="Independent D3 Dev labels, supplied only at scoring time")
    parser.add_argument("--gold-sha256", help="Previously locked digest of the exact Gold file bytes")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    if args.gold is not None and args.output is None:
        parser.error("Specify a separate --output for independent evaluation")
    args.output = args.output or DEFAULT_OUTPUT
    if args.gold and args.output.resolve() in {DEFAULT_OUTPUT.resolve(), args.gold.resolve()}:
        parser.error("Independent output must be separate from Gold and the handoff report")
    report = run_m10_d3_evaluation(args.d3_dir, gold_path=args.gold, gold_sha256=args.gold_sha256)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "evaluation_mode": report["evaluation_mode"],
        "acceptance_eligible": report["acceptance_eligible"],
        "documents": report["documents_count"],
        "employee": {
            "graph_off_recall": report["m10_brd_primary"]["EMPLOYEE"]["graph_off"]["recall"],
            "graph_on_recall": report["m10_brd_primary"]["EMPLOYEE"]["graph_on"]["recall"],
            "graph_on_false_alarm": report["m10_brd_primary"]["EMPLOYEE"]["graph_on"]["false_alarm_rate"],
        },
        "employer": {
            "graph_off_recall": report["m10_brd_primary"]["EMPLOYER"]["graph_off"]["recall"],
            "graph_on_recall": report["m10_brd_primary"]["EMPLOYER"]["graph_on"]["recall"],
            "graph_on_false_alarm": report["m10_brd_primary"]["EMPLOYER"]["graph_on"]["false_alarm_rate"],
        },
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
