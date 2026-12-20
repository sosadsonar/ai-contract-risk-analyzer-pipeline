"""Offline D1 C5 coverage checks. No provider calls, text logging or release decisions."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
from app.clause.taxonomy import OTHER_LABEL, validate_labels  # noqa: E402

from ai_pipeline.evaluation.x26_d1_logo import D1_CONTRACT_SET  # noqa: E402

SOURCE = ROOT / "ai_pipeline/data/data/evaluation/d1_m7_scorer_input_2026-12-08.json"
PIN = "200416fdc0475293756737bda5ab915696932f621d29c99c12a2cec0b07f4811"


def historical_bounds(total, parsed, mixed):
    if not (0 <= mixed <= parsed < total):
        raise ValueError("Expected incomplete observations")
    return {
        "status": "NOT_MEASURABLE",
        "total": total,
        "observed": parsed,
        "possible_mixed": [mixed, mixed + total - parsed],
        "first_count_above_two_percent": total * 2 // 100 + 1,
    }


def scope():
    raw = SOURCE.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != PIN:
        raise ValueError("Unexpected D1 input")
    expected = {name: [] for name in sorted(D1_CONTRACT_SET)}
    for item in json.loads(raw)["predictions"]:
        expected[item["scope_id"]].append(item["clause_id"])
    return expected


def audit(expected, rows):
    keys = {(s, c) for s, ids in expected.items() for c in ids}
    if not keys or len(keys) != sum(map(len, expected.values())) or not set(expected) <= D1_CONTRACT_SET:
        raise ValueError("Invalid D1 scope")
    seen = set()
    runs = set()
    mixed = 0
    for row in rows:
        key = (row["scope_id"], row["clause_id"])
        if key not in keys or key in seen or type(row["attempt"]) is not int or row["attempt"] != 1:
            raise ValueError("Expected exactly one first attempt per D1 item")
        seen.add(key)
        budget = row["token_budget"]
        if type(budget) is not int or budget <= 0 or not all(isinstance(row[k], str) and row[k].strip() for k in ("prompt", "run_id")):
            raise ValueError("Missing run metadata")
        runs.add((row["run_id"], row["prompt"], budget))
        labels = row["clause_labels"]
        if not isinstance(labels, list) or not all(isinstance(x, str) for x in labels):
            raise ValueError("Malformed labels")
        if OTHER_LABEL in labels and len(labels) > 1:
            if len(labels) > 3 or labels.count(OTHER_LABEL) != 1:
                raise ValueError("Malformed mixed OTHER")
            validate_labels([x for x in labels if x != OTHER_LABEL])
            mixed += 1
        else:
            validate_labels(labels)
    if seen != keys or len(runs) != 1:
        raise ValueError("Incomplete or mixed run")
    return {
        "scope": "FIRST_ATTEMPT_INPUT_ONLY",
        "items": len(keys),
        "mixed": mixed,
        "above_two_percent": 100 * mixed > 2 * len(keys),
        "release_authorized": False,
    }


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Duplicate field")
    return dict(pairs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path)
    args = parser.parse_args()
    try:
        expected = scope()
        if args.input:
            rows = json.loads(args.input.read_bytes(), object_pairs_hook=unique)
            pins = json.loads((ROOT / "reports/evaluation/ms3_version_pins_2026-12-17.json").read_bytes())
            if not isinstance(rows, list) or any(r["prompt"] != pins["runtime_versions"]["clause_prompt_pin"] for r in rows):
                raise ValueError("Unexpected prompt")
            result = audit(expected, rows)
        else:
            # The 8 Dec N2 receipt documents 138 parsed items and no mixed OTHER among them.
            result = historical_bounds(sum(map(len, expected.values())), 138, 0)
            result["expected_by_scope"] = {k: len(v) for k, v in expected.items()}
            result["source_sha256_lf"] = PIN
    except (KeyError, TypeError, OSError, ValueError):
        parser.exit(1, "Incomplete or incompatible D1 evidence. No score issued.\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
