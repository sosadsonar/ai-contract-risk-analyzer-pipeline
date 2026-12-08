"""Offline D1 M7 & X-26 Leave-One-Group-Out (similarity_group) evaluator.

Pure Python 3.10 stdlib so it runs in the Data repo CI without extra packages.
Strictly restricted to D1 contracts (HDLD001-HDLD004) to prevent T1/T2 leakage.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter
from pathlib import Path
from random import Random
from typing import Any

D1_ALLOWED_CONTRACTS: tuple[str, ...] = (
    "HDLD001",
    "HDLD002",
    "HDLD003",
    "HDLD004",
)
D1_ALLOWED_SET: frozenset[str] = frozenset(D1_ALLOWED_CONTRACTS)

CLAUSE_LABELS: tuple[str, ...] = (
    "JOB_INFO",
    "CONTRACT_TERM",
    "COMPENSATION_BENEFITS",
    "WORKING_TIME",
    "LEAVE",
    "INSURANCE_SAFETY",
    "WORKING_CONDITIONS",
    "TRAINING",
    "EMPLOYEE_OBLIGATIONS_DISCIPLINE",
    "EMPLOYER_RIGHTS_OBLIGATIONS",
    "TERMINATION",
    "OTHER",
)

FORBIDDEN_TEXT_KEYS: frozenset[str] = frozenset(
    {"text", "raw_text", "masked_text", "content", "canonical_text"}
)


def assert_no_text_fields(obj: Any) -> None:
    """Fail if any nested mapping carries raw/masked contract text."""
    if isinstance(obj, dict):
        bad = FORBIDDEN_TEXT_KEYS & set(obj)
        if bad:
            raise ValueError(f"Forbidden text field(s) present: {sorted(bad)}")
        for value in obj.values():
            assert_no_text_fields(value)
    elif isinstance(obj, list):
        for value in obj:
            assert_no_text_fields(value)


def assert_d1_only(payload: dict[str, Any]) -> None:
    """Reject any scope, gold, or prediction row outside D1 (HDLD001-004)."""
    scope_ids: set[str] = set()
    for section in ("scopes", "gold", "predictions"):
        for row in payload.get(section, ()):
            sid = row.get("scope_id")
            if sid not in D1_ALLOWED_SET:
                raise ValueError(
                    f"Non-D1 scope_id {sid!r} in {section}; "
                    "T1/T2 contracts are forbidden in Dev evaluation"
                )
            scope_ids.add(sid)
            doc_id = row.get("document_id")
            if doc_id is not None and doc_id not in D1_ALLOWED_SET:
                raise ValueError(
                    f"Non-D1 document_id {doc_id!r} in {section}; "
                    "T1/T2 contracts are forbidden in Dev evaluation"
                )
    if not scope_ids:
        raise ValueError("Empty D1 payload: no scopes found")


def load_similarity_groups(metadata_csv: Path) -> dict[str, str]:
    """Map D1 contract IDs to their similarity_group from contracts_metadata.csv."""
    groups: dict[str, str] = {}
    with metadata_csv.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            cid = (row.get("contract_id") or "").strip()
            if cid in D1_ALLOWED_SET:
                grp = (row.get("similarity_group") or "").strip()
                if not grp:
                    raise ValueError(f"Missing similarity_group for {cid}")
                groups[cid] = grp
    missing = sorted(D1_ALLOWED_SET - set(groups))
    if missing:
        raise ValueError(f"Missing D1 contracts in metadata: {missing}")
    return groups


def span_iou(left: tuple[int, int], right: tuple[int, int]) -> float:
    """Character IoU for half-open [start, end) Unicode code-point spans."""
    for start, end in (left, right):
        if (
            isinstance(start, bool)
            or isinstance(end, bool)
            or not isinstance(start, int)
            or not isinstance(end, int)
        ):
            raise TypeError("span offsets must be integers")
        if start < 0 or end <= start:
            raise ValueError("span offsets must form a non-empty interval")
    overlap = max(0, min(left[1], right[1]) - max(left[0], right[0]))
    union = max(left[1], right[1]) - min(left[0], right[0])
    return overlap / union


def greedy_align_spans(
    gold: list[tuple[int, int]],
    predicted: list[tuple[int, int]],
    *,
    threshold: float = 0.5,
) -> list[tuple[int, int]]:
    """Greedy one-to-one span alignment matching M7_GREEDY_IOU_0_5."""
    candidates: list[tuple[float, int, int, int, int]] = []
    for gi, gs in enumerate(gold):
        for pi, ps in enumerate(predicted):
            iou = span_iou(gs, ps)
            if iou >= threshold:
                candidates.append((-iou, gs[0], ps[0], gi, pi))
    candidates.sort()
    used_g: set[int] = set()
    used_p: set[int] = set()
    matches: list[tuple[int, int]] = []
    for _, _, _, gi, pi in candidates:
        if gi not in used_g and pi not in used_p:
            matches.append((gi, pi))
            used_g.add(gi)
            used_p.add(pi)
    return matches


def _safe_div(num: int, den: int) -> float:
    return num / den if den else 0.0


def _f1(precision: float, recall: float) -> float:
    return (
        2.0 * precision * recall / (precision + recall)
        if (precision + recall) > 0.0
        else 0.0
    )


def score_m7_scopes(
    payload: dict[str, Any],
    *,
    allowed_scopes: set[str] | None = None,
    min_support: int = 5,
    iou_threshold: float = 0.5,
) -> dict[str, Any]:
    """Compute M7 micro/macro F1, primary accuracy, boundaries, and FP/FN breakdown."""
    assert_d1_only(payload)
    scope_order = [
        s["scope_id"]
        for s in payload.get("scopes", ())
        if allowed_scopes is None or s["scope_id"] in allowed_scopes
    ]
    if not scope_order:
        raise ValueError("No scopes selected for scoring")

    tp: Counter[str] = Counter()
    fp: Counter[str] = Counter()
    fn: Counter[str] = Counter()
    support: Counter[str] = Counter()
    pred_support: Counter[str] = Counter()

    primary_correct = 0
    gold_with_primary = 0
    exact_set = 0
    different_set = 0
    boundary_exact = 0
    boundary_shifted = 0
    unmatched_gold = 0
    unmatched_pred = 0

    fn_unmatched = 0
    fn_wrong_label = 0
    fp_unmatched_no_overlap = 0
    fp_unmatched_with_overlap = 0
    fp_aligned_extra_on_tp = 0
    fp_aligned_wrong_label = 0

    gold_total = 0
    pred_total = 0

    for sid in scope_order:
        g_rows = [g for g in payload["gold"] if g["scope_id"] == sid]
        p_rows = [p for p in payload["predictions"] if p["scope_id"] == sid]
        gold_total += len(g_rows)
        pred_total += len(p_rows)
        pairs = greedy_align_spans(
            [(g["start"], g["end"]) for g in g_rows],
            [(p["start"], p["end"]) for p in p_rows],
            threshold=iou_threshold,
        )
        matched_g = {gi for gi, _ in pairs}
        matched_p = {pi for _, pi in pairs}

        for g in g_rows:
            for lab in g["labels"]:
                support[lab] += 1
            if g.get("primary_label") is not None:
                gold_with_primary += 1
        for p in p_rows:
            for lab in p["labels"]:
                pred_support[lab] += 1

        for gi, pi in pairs:
            g = g_rows[gi]
            p = p_rows[pi]
            if (g["start"], g["end"]) == (p["start"], p["end"]):
                boundary_exact += 1
            else:
                boundary_shifted += 1
            g_set = set(g["labels"])
            p_set = set(p["labels"])
            if g_set == p_set:
                exact_set += 1
            else:
                different_set += 1
            g_primary = g.get("primary_label")
            p_primary = p["labels"][0] if p["labels"] else None
            if g_primary is not None and g_primary == p_primary:
                primary_correct += 1
            for lab in g_set & p_set:
                tp[lab] += 1
            for lab in g_set - p_set:
                fn[lab] += 1
                fn_wrong_label += 1
            extra_fp = p_set - g_set
            for lab in extra_fp:
                fp[lab] += 1
            if g_set & p_set:
                fp_aligned_extra_on_tp += len(extra_fp)
            else:
                fp_aligned_wrong_label += len(extra_fp)

        for gi, g in enumerate(g_rows):
            if gi not in matched_g:
                unmatched_gold += 1
                for lab in g["labels"]:
                    fn[lab] += 1
                    fn_unmatched += 1

        for pi, p in enumerate(p_rows):
            if pi not in matched_p:
                unmatched_pred += 1
                has_ov = any(
                    min(g["end"], p["end"]) > max(g["start"], p["start"])
                    for g in g_rows
                )
                if has_ov:
                    fp_unmatched_with_overlap += len(p["labels"])
                else:
                    fp_unmatched_no_overlap += len(p["labels"])
                for lab in p["labels"]:
                    fp[lab] += 1

    total_tp = sum(tp.values())
    total_fp = sum(fp.values())
    total_fn = sum(fn.values())
    micro_p = _safe_div(total_tp, total_tp + total_fp)
    micro_r = _safe_div(total_tp, total_tp + total_fn)
    micro_f1 = _f1(micro_p, micro_r)

    ordered_labels = list(CLAUSE_LABELS) + sorted(
        (set(support) | set(fp)) - set(CLAUSE_LABELS)
    )
    per_label: dict[str, dict[str, Any]] = {}
    macro_labels: list[str] = []
    below_min: list[str] = []
    zero_sup: list[str] = []
    macro_ps: list[float] = []
    macro_rs: list[float] = []
    macro_f1s: list[float] = []

    for lab in ordered_labels:
        sup = support[lab]
        t_val, fp_val, fn_val = tp[lab], fp[lab], fn[lab]
        prec = _safe_div(t_val, t_val + fp_val)
        rec = _safe_div(t_val, t_val + fn_val)
        f1_val = _f1(prec, rec)
        included = sup >= min_support
        if included:
            macro_labels.append(lab)
            macro_ps.append(prec)
            macro_rs.append(rec)
            macro_f1s.append(f1_val)
        elif sup > 0:
            below_min.append(lab)
        else:
            zero_sup.append(lab)
        per_label[lab] = {
            "tp": t_val,
            "fp": fp_val,
            "fn": fn_val,
            "support": sup,
            "predicted_support": pred_support[lab],
            "precision": prec,
            "recall": rec,
            "f1": f1_val,
            "included_in_macro": included,
        }

    macro_f1 = sum(macro_f1s) / len(macro_f1s) if macro_f1s else None
    macro_p = sum(macro_ps) / len(macro_ps) if macro_ps else None
    macro_r = sum(macro_rs) / len(macro_rs) if macro_rs else None

    return {
        "scopes": scope_order,
        "gold_total": gold_total,
        "pred_total": pred_total,
        "aligned_pairs": boundary_exact + boundary_shifted,
        "micro": {
            "tp": total_tp,
            "fp": total_fp,
            "fn": total_fn,
            "support": sum(support.values()),
            "predicted_support": sum(pred_support.values()),
            "precision": micro_p,
            "recall": micro_r,
            "f1": micro_f1,
        },
        "macro": {
            "precision": macro_p,
            "recall": macro_r,
            "f1": macro_f1,
            "defined_label_count": len(macro_labels),
            "min_support": min_support,
            "macro_labels": macro_labels,
            "labels_below_min_support": below_min,
            "zero_support_labels": zero_sup,
        },
        "primary_accuracy": (
            primary_correct / gold_with_primary if gold_with_primary else None
        ),
        "primary_correct": primary_correct,
        "gold_with_primary": gold_with_primary,
        "boundaries": {
            "EXACT": boundary_exact,
            "SHIFTED": boundary_shifted,
            "GOLD_UNMATCHED": unmatched_gold,
            "PRED_UNMATCHED": unmatched_pred,
        },
        "label_sets": {
            "EXACT_SET": exact_set,
            "DIFFERENT_SET": different_set,
            "UNPAIRED": unmatched_gold + unmatched_pred,
        },
        "fp_fn_breakdown": {
            "fn_unmatched_gold": fn_unmatched,
            "fn_aligned_wrong_label": fn_wrong_label,
            "fp_unmatched_no_overlap": fp_unmatched_no_overlap,
            "fp_unmatched_with_overlap": fp_unmatched_with_overlap,
            "fp_aligned_extra_on_tp": fp_aligned_extra_on_tp,
            "fp_aligned_wrong_label": fp_aligned_wrong_label,
        },
        "per_label": per_label,
    }


def _percentile(sorted_vals: list[float], prob: float) -> float:
    pos = prob * (len(sorted_vals) - 1)
    lo = math.floor(pos)
    hi = min(lo + 1, len(sorted_vals) - 1)
    w = pos - lo
    return sorted_vals[lo] * (1.0 - w) + sorted_vals[hi] * w


def _cluster_bootstrap_ci(
    cluster_stats: dict[str, dict[str, Any]],
    *,
    iterations: int = 1000,
    random_seed: int = 0,
    min_support: int = 5,
) -> dict[str, dict[str, Any]]:
    """Deterministic cluster bootstrap resampling similarity_group clusters."""
    cluster_ids = sorted(cluster_stats)
    rng = Random(random_seed)
    micro_vals: list[float] = []
    macro_vals: list[float] = []
    primary_vals: list[float] = []

    for _ in range(iterations):
        sampled = [rng.choice(cluster_ids) for _ in cluster_ids]
        tp_sum: Counter[str] = Counter()
        fp_sum: Counter[str] = Counter()
        fn_sum: Counter[str] = Counter()
        sup_sum: Counter[str] = Counter()
        prim_c = 0
        prim_n = 0
        for cid in sampled:
            st = cluster_stats[cid]
            prim_c += st["primary_correct"]
            prim_n += st["gold_with_primary"]
            for lab, row in st["per_label"].items():
                tp_sum[lab] += row["tp"]
                fp_sum[lab] += row["fp"]
                fn_sum[lab] += row["fn"]
                sup_sum[lab] += row["support"]
        t_all = sum(tp_sum.values())
        f_p_all = sum(fp_sum.values())
        f_n_all = sum(fn_sum.values())
        mp = _safe_div(t_all, t_all + f_p_all)
        mr = _safe_div(t_all, t_all + f_n_all)
        micro_vals.append(_f1(mp, mr))
        if prim_n:
            primary_vals.append(prim_c / prim_n)
        f1s = []
        for lab, sup in sup_sum.items():
            if sup >= min_support:
                lp = _safe_div(tp_sum[lab], tp_sum[lab] + fp_sum[lab])
                lr = _safe_div(tp_sum[lab], tp_sum[lab] + fn_sum[lab])
                f1s.append(_f1(lp, lr))
        if f1s:
            macro_vals.append(sum(f1s) / len(f1s))

    def summarize(vals: list[float]) -> dict[str, Any]:
        vals_sorted = sorted(vals)
        if len(vals_sorted) < 2:
            low = high = None
        else:
            low = _percentile(vals_sorted, 0.025)
            high = _percentile(vals_sorted, 0.975)
        return {
            "low": low,
            "high": high,
            "confidence_level": 0.95,
            "iterations": iterations,
            "cluster_count": len(cluster_ids),
            "valid_replicate_count": len(vals_sorted),
        }

    return {
        "micro_f1": summarize(micro_vals),
        "macro_f1": summarize(macro_vals),
        "primary_accuracy": summarize(primary_vals),
    }


def _fold_summary(values: list[float]) -> dict[str, float | None]:
    if not values:
        return {"mean": None, "std": None, "min": None, "max": None}
    mean = sum(values) / len(values)
    var = sum((v - mean) ** 2 for v in values) / len(values)
    return {
        "mean": mean,
        "std": math.sqrt(var),
        "min": min(values),
        "max": max(values),
    }


def evaluate_x26_logo(
    payload: dict[str, Any],
    similarity_groups: dict[str, str],
    *,
    bootstrap_iterations: int = 1000,
    random_seed: int = 0,
) -> dict[str, Any]:
    """Run full D1 M7 scoring, X-26 similarity_group LOGO folds, and bootstrap CI."""
    assert_no_text_fields(payload)
    assert_d1_only(payload)

    aggregate = score_m7_scopes(payload, min_support=5)
    all_scopes = set(aggregate["scopes"])

    grouped_scopes: dict[str, list[str]] = {}
    for sid in sorted(all_scopes):
        grp = similarity_groups.get(sid)
        if not grp:
            raise ValueError(f"Scope {sid!r} missing from similarity_groups")
        grouped_scopes.setdefault(grp, []).append(sid)

    folds: dict[str, dict[str, Any]] = {}
    cluster_stats: dict[str, dict[str, Any]] = {}
    held_micro: list[float] = []
    held_macro_min1: list[float] = []
    held_macro_min5: list[float] = []
    comp_macro_min5: list[float] = []

    for grp in sorted(grouped_scopes):
        grp_set = set(grouped_scopes[grp])
        comp_set = all_scopes - grp_set
        held_min1 = score_m7_scopes(
            payload, allowed_scopes=grp_set, min_support=1
        )
        held_min5 = score_m7_scopes(
            payload, allowed_scopes=grp_set, min_support=5
        )
        comp_min5 = score_m7_scopes(
            payload, allowed_scopes=comp_set, min_support=5
        )
        cluster_stats[grp] = held_min1
        held_micro.append(held_min1["micro"]["f1"])
        if held_min1["macro"]["f1"] is not None:
            held_macro_min1.append(held_min1["macro"]["f1"])
        if held_min5["macro"]["f1"] is not None:
            held_macro_min5.append(held_min5["macro"]["f1"])
        if comp_min5["macro"]["f1"] is not None:
            comp_macro_min5.append(comp_min5["macro"]["f1"])
        folds[grp] = {
            "similarity_group": grp,
            "held_out_scopes": sorted(grp_set),
            "complement_scopes": sorted(comp_set),
            "held_out_group_min_support_1": {
                "gold_total": held_min1["gold_total"],
                "pred_total": held_min1["pred_total"],
                "aligned_pairs": held_min1["aligned_pairs"],
                "micro": held_min1["micro"],
                "macro": held_min1["macro"],
                "primary_accuracy": held_min1["primary_accuracy"],
                "boundaries": held_min1["boundaries"],
            },
            "held_out_group_min_support_5": {
                "macro": held_min5["macro"],
            },
            "leave_one_group_out_complement": {
                "gold_total": comp_min5["gold_total"],
                "pred_total": comp_min5["pred_total"],
                "aligned_pairs": comp_min5["aligned_pairs"],
                "micro": comp_min5["micro"],
                "macro": comp_min5["macro"],
                "primary_accuracy": comp_min5["primary_accuracy"],
            },
        }

    bootstrap_ci = _cluster_bootstrap_ci(
        cluster_stats,
        iterations=bootstrap_iterations,
        random_seed=random_seed,
        min_support=5,
    )

    c5_status = {
        "status": "NOT_MEASURABLE",
        "first_attempt_num_predict": 768,
        "first_attempt_observed_items": 138,
        "first_attempt_observed_mixed_other": 0,
        "first_attempt_unparseable_batches": ["HDLD002_B2", "HDLD003_B2"],
        "first_attempt_unparseable_clauses": 40,
        "first_attempt_raw_body_retained": False,
        "recovery_num_predict": 2048,
        "recovery_output_tokens": {"HDLD002_B2": 848, "HDLD003_B2": 788},
        "recovery_observed_items": 40,
        "recovery_mixed_other": 0,
        "reason": (
            "Attempt-1 (num_predict=768) failed JSON parsing on HDLD002_B2 "
            "and HDLD003_B2 (40 input clauses) and run_measure.py did not "
            "retain raw HTTP bodies; RECOVERY2 (0/40 mixed-OTHER) increased "
            "num_predict to 2048 (actual tokens 848 and 788), so token "
            "budgets differ and cannot be pooled into a valid first-attempt "
            "C5 rate without new model calls."
        ),
    }

    return {
        "schema_version": "d1_m7_x26_logo_v1",
        "dataset_kind": payload.get("dataset_kind", "DEV_OFFLINE"),
        "alignment_policy": payload.get(
            "alignment_policy", "M7_GREEDY_IOU_0_5"
        ),
        "offset_unit": payload.get("offset_unit", "UNICODE_CODE_POINT"),
        "d1_contracts": list(D1_ALLOWED_CONTRACTS),
        "similarity_groups": grouped_scopes,
        "aggregate_m7": aggregate,
        "x26_logo": {
            "group_count": len(folds),
            "folds": folds,
            "summary": {
                "held_out_micro_f1": _fold_summary(held_micro),
                "held_out_macro_f1_min1": _fold_summary(held_macro_min1),
                "held_out_macro_f1_min5": _fold_summary(held_macro_min5),
                "complement_macro_f1_min5": _fold_summary(comp_macro_min5),
            },
        },
        "cluster_bootstrap_95_ci": bootstrap_ci,
        "c5_status": c5_status,
        "c6_status": "OPEN",
        "version_pins": {
            "d1_contracts": list(D1_ALLOWED_CONTRACTS),
            "taxonomy_version": "v05",
            "corpus_target_version": "legal_corpus_2026-12-08_n2_v2_rc1_draft",
            "graph_target_version": "data_graph_2026-12-08_n2_v2_rc1",
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run offline D1 M7 & X-26 similarity_group LOGO evaluation."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("data/evaluation/d1_m7_scorer_input_2026-12-08.json"),
    )
    parser.add_argument(
        "--metadata",
        type=Path,
        default=Path("data/contracts_metadata.csv"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("reports/evaluation/d1_m7_x26_ms3_2026-12-08.json"),
    )
    parser.add_argument("--iterations", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)

    payload = json.loads(args.input.read_text(encoding="utf-8"))
    groups = load_similarity_groups(args.metadata)
    report = evaluate_x26_logo(
        payload,
        groups,
        bootstrap_iterations=args.iterations,
        random_seed=args.seed,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    agg = report["aggregate_m7"]
    print(
        f"D1 M7 Macro-F1={agg['macro']['f1']:.6f} "
        f"Micro-F1={agg['micro']['f1']:.6f} "
        f"TP={agg['micro']['tp']} FP={agg['micro']['fp']} "
        f"FN={agg['micro']['fn']} -> {args.output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
