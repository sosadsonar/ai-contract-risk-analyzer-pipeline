"""CLI runner for X-26 D1 Leave-One-Group-Out evaluation."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _entry in (str(ROOT), str(ROOT / "backend")):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

from ai_pipeline.evaluation.x26_d1_logo import evaluate_d1_x26_logo, load_d1_similarity_groups  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run X-26 D1 Leave-One-Group-Out evaluation.")
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("ai_pipeline/data/data/evaluation/d1_m7_scorer_input_2026-12-08.json"),
    )
    parser.add_argument(
        "--metadata",
        type=Path,
        default=Path("ai_pipeline/data/data/contracts_metadata.csv"),
    )
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--iterations", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)

    payload = json.loads(args.input.read_text(encoding="utf-8"))
    groups = load_d1_similarity_groups(args.metadata)
    result = evaluate_d1_x26_logo(payload, groups, iterations=args.iterations, random_seed=args.seed)
    rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered, encoding="utf-8", newline="\n")
    else:
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
