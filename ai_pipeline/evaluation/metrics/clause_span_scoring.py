"""Multi-scope M7 clause span scorer compatible with D1 saved scoring payloads."""

from __future__ import annotations

from collections import Counter
from typing import Any

from app.clause.taxonomy import CLAUSE_LABELS

from ai_pipeline.evaluation.metrics.alignment import greedy_align_spans, span_iou

DEFAULT_IOU_THRESHOLD = 0.5
DEFAULT_MIN_SUPPORT = 5


def _safe_div(num: int, den: int) -> float:
    return num / den if den else 0.0


def _f1(precision: float, recall: float) -> float:
    return 2.0 * precision * recall / (precision + recall) if (precision + recall) > 0.0 else 0.0


def score(payload: dict[str, Any]) -> dict[str, Any]:
    """Score a multi-scope M7 payload using M7_GREEDY_IOU_0_5 and produce an M7 report."""
    scopes = list(payload.get("scopes", ()))
    if not scopes:
        raise ValueError("payload must include at least one scope")
    iou_threshold = float(payload.get("iou_threshold", DEFAULT_IOU_THRESHOLD))
    min_support = int(payload.get("min_support", DEFAULT_MIN_SUPPORT))

    gold_all = list(payload.get("gold", ()))
    pred_all = list(payload.get("predictions", ()))

    tp: Counter[str] = Counter()
    fp: Counter[str] = Counter()
    fn: Counter[str] = Counter()
    support: Counter[str] = Counter()
    pred_support: Counter[str] = Counter()

    primary_correct = 0
    gold_with_primary = 0
    exact_set_count = 0
    different_set_count = 0
    boundary_counts: Counter[str] = Counter()
    alignment_rows: list[dict[str, Any]] = []

    model_clauses = 0
    model_labels = 0
    valid_clauses = 0
    valid_labels = 0
    fallback_clauses = 0
    fallback_labels = 0
    missing_output_clauses = 0

    for pred in pred_all:
        origin = pred.get("origin", "MODEL")
        labels = list(pred.get("labels", ()))
        if not labels:
            missing_output_clauses += 1
        if origin == "FALLBACK_OTHER":
            fallback_clauses += 1
            fallback_labels += len(labels)
        else:
            valid_clauses += 1
            valid_labels += len(labels)
            if origin == "MODEL":
                model_clauses += 1
                model_labels += len(labels)

    for scope in scopes:
        sid = scope["scope_id"]
        g_rows = [g for g in gold_all if g["scope_id"] == sid]
        p_rows = [p for p in pred_all if p["scope_id"] == sid]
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

        scope_meta = {
            "scope_id": sid,
            "batch": scope.get("batch"),
            "session": scope.get("session"),
            "role": scope.get("role"),
            "document_id": scope.get("document_id"),
            "canonical_sha256": scope.get("canonical_sha256"),
            "length": scope.get("length"),
        }

        for gi, pi in pairs:
            g = g_rows[gi]
            p = p_rows[pi]
            g_span = (g["start"], g["end"])
            p_span = (p["start"], p["end"])
            iou_val = span_iou(g_span, p_span)
            boundary = "EXACT" if g_span == p_span else "SHIFTED"
            boundary_counts[boundary] += 1

            g_set = set(g["labels"])
            p_set = set(p["labels"])
            tp_labs = sorted(g_set & p_set)
            fp_labs = sorted(p_set - g_set)
            fn_labs = sorted(g_set - p_set)
            for lab in tp_labs:
                tp[lab] += 1
            for lab in fp_labs:
                fp[lab] += 1
            for lab in fn_labs:
                fn[lab] += 1

            if g_set == p_set:
                label_status = "EXACT_SET"
                exact_set_count += 1
            else:
                label_status = "DIFFERENT_SET"
                different_set_count += 1

            g_primary = g.get("primary_label")
            p_primary = p["labels"][0] if p["labels"] else None
            if g_primary is not None and g_primary == p_primary:
                primary_correct += 1

            alignment_rows.append({
                **scope_meta,
                "status": "MATCHED",
                "gold_id": g.get("clause_id"),
                "pred_id": p.get("clause_id"),
                "gold_original_index": g.get("original_index"),
                "pred_original_index": p.get("original_index"),
                "gold_span": [g["start"], g["end"]],
                "pred_span": [p["start"], p["end"]],
                "iou": iou_val,
                "boundary": boundary,
                "label_status": label_status,
                "tp_labels": tp_labs,
                "fp_labels": fp_labs,
                "fn_labels": fn_labs,
                "gold_primary": g_primary,
                "pred_primary": p_primary,
                "prediction_origin": p.get("origin", "MODEL"),
            })

        for gi, g in enumerate(g_rows):
            if gi not in matched_g:
                boundary_counts["GOLD_UNMATCHED"] += 1
                fn_labs = sorted(set(g["labels"]))
                for lab in fn_labs:
                    fn[lab] += 1
                alignment_rows.append({
                    **scope_meta,
                    "status": "GOLD_UNMATCHED",
                    "gold_id": g.get("clause_id"),
                    "pred_id": None,
                    "gold_original_index": g.get("original_index"),
                    "pred_original_index": None,
                    "gold_span": [g["start"], g["end"]],
                    "pred_span": None,
                    "iou": 0.0,
                    "boundary": "GOLD_UNMATCHED",
                    "label_status": "UNPAIRED",
                    "tp_labels": [],
                    "fp_labels": [],
                    "fn_labels": fn_labs,
                    "gold_primary": g.get("primary_label"),
                    "pred_primary": None,
                    "prediction_origin": None,
                })

        for pi, p in enumerate(p_rows):
            if pi not in matched_p:
                boundary_counts["PRED_UNMATCHED"] += 1
                fp_labs = sorted(set(p["labels"]))
                for lab in fp_labs:
                    fp[lab] += 1
                alignment_rows.append({
                    **scope_meta,
                    "status": "PRED_UNMATCHED",
                    "gold_id": None,
                    "pred_id": p.get("clause_id"),
                    "gold_original_index": None,
                    "pred_original_index": p.get("original_index"),
                    "gold_span": None,
                    "pred_span": [p["start"], p["end"]],
                    "iou": 0.0,
                    "boundary": "PRED_UNMATCHED",
                    "label_status": "UNPAIRED",
                    "tp_labels": [],
                    "fp_labels": fp_labs,
                    "fn_labels": [],
                    "gold_primary": None,
                    "pred_primary": p["labels"][0] if p["labels"] else None,
                    "prediction_origin": p.get("origin", "MODEL"),
                })

    total_tp = sum(tp.values())
    total_fp = sum(fp.values())
    total_fn = sum(fn.values())
    micro_p = _safe_div(total_tp, total_tp + total_fp)
    micro_r = _safe_div(total_tp, total_tp + total_fn)
    micro_f1 = _f1(micro_p, micro_r)

    ordered_labels = list(CLAUSE_LABELS) + sorted((set(support) | set(fp)) - set(CLAUSE_LABELS))
    per_label: dict[str, dict[str, Any]] = {}
    macro_labels: list[str] = []
    labels_below: list[str] = []
    zero_support: list[str] = []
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
            labels_below.append(lab)
        else:
            zero_support.append(lab)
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

    macro_count = len(macro_labels)
    total_alignment = len(alignment_rows)
    unpaired = boundary_counts["GOLD_UNMATCHED"] + boundary_counts["PRED_UNMATCHED"]

    def _mean_block(clauses: int, labels: int) -> dict[str, Any]:
        return {
            "clauses": clauses,
            "labels": labels,
            "mean": (labels / clauses) if clauses else None,
        }

    return {
        "status": "PASS",
        "metadata": {
            "dataset_kind": payload.get("dataset_kind", "DEV_OFFLINE"),
            "alignment_policy": payload.get("alignment_policy", "M7_GREEDY_IOU_0_5"),
            "offset_unit": payload.get("offset_unit", "UNICODE_CODE_POINT"),
            "iou_threshold": iou_threshold,
            "document_scopes": len(scopes),
            "canonical_text_verified_scopes": sum(1 for s in scopes if s.get("canonical_text_verified")),
        },
        "metrics": {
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
                "precision": {
                    "value": sum(macro_ps) / macro_count if macro_count else None,
                    "defined_label_count": macro_count,
                },
                "recall": {
                    "value": sum(macro_rs) / macro_count if macro_count else None,
                    "defined_label_count": macro_count,
                },
                "f1": {
                    "value": sum(macro_f1s) / macro_count if macro_count else None,
                    "defined_label_count": macro_count,
                },
            },
            "macro_labels": macro_labels,
            "min_support": min_support,
            "labels_below_min_support": labels_below,
            "zero_support_labels": zero_support,
            "per_label": per_label,
        },
        "diagnostics": {
            "primary": {
                "status": "AVAILABLE" if gold_with_primary else "UNAVAILABLE",
                "correct": primary_correct,
                "denominator": len(gold_all),
                "gold_with_primary": gold_with_primary,
                "accuracy": _safe_div(primary_correct, len(gold_all)) if gold_all else None,
            },
            "exact": {
                "correct": exact_set_count,
                "denominator": total_alignment,
                "accuracy": _safe_div(exact_set_count, total_alignment) if total_alignment else None,
            },
            "mean": {
                "prediction_rows": len(pred_all),
                "model_emitted": _mean_block(model_clauses, model_labels),
                "valid_output": _mean_block(valid_clauses, valid_labels),
                "fallback_other": _mean_block(fallback_clauses, fallback_labels),
                "missing_output_clauses": missing_output_clauses,
            },
            "boundary_counts": {
                "SHIFTED": boundary_counts["SHIFTED"],
                "GOLD_UNMATCHED": boundary_counts["GOLD_UNMATCHED"],
                "PRED_UNMATCHED": boundary_counts["PRED_UNMATCHED"],
                "EXACT": boundary_counts["EXACT"],
            },
            "label_status_counts": {
                "EXACT_SET": exact_set_count,
                "DIFFERENT_SET": different_set_count,
                "UNPAIRED": unpaired,
            },
            "C5": payload.get("c5_status", "NOT_MEASURED"),
        },
        "alignment": alignment_rows,
    }
