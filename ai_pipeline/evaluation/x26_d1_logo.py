"""X-26 Leave-One-Group-Out (similarity_group) D1 evaluation with cluster bootstrap CI."""

from __future__ import annotations

import csv
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from typing import Any

from ai_pipeline.evaluation.metrics.bootstrap import bootstrap_cluster_interval
from ai_pipeline.evaluation.metrics.clause_span_scoring import score

D1_CONTRACTS: tuple[str, ...] = ("HDLD001", "HDLD002", "HDLD003", "HDLD004")
D1_CONTRACT_SET: frozenset[str] = frozenset(D1_CONTRACTS)


def _assert_d1_only(payload: dict[str, Any]) -> None:
    for section in ("scopes", "gold", "predictions"):
        for row in payload.get(section, ()):
            sid = row.get("scope_id")
            if sid not in D1_CONTRACT_SET:
                raise ValueError(f"Non-D1 scope_id {sid!r} in {section}; T1/T2 contracts are forbidden")
            doc_id = row.get("document_id")
            if doc_id is not None and doc_id not in D1_CONTRACT_SET:
                raise ValueError(f"Non-D1 document_id {doc_id!r} in {section}; T1/T2 contracts are forbidden")


def load_d1_similarity_groups(metadata_csv: Path) -> dict[str, str]:
    """Read similarity_group mapping for D1 contracts (HDLD001-HDLD004) only."""
    groups: dict[str, str] = {}
    with metadata_csv.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            cid = (row.get("contract_id") or "").strip()
            if cid in D1_CONTRACT_SET:
                grp = (row.get("similarity_group") or "").strip()
                if not grp:
                    raise ValueError(f"Missing similarity_group for {cid}")
                groups[cid] = grp
    missing = sorted(D1_CONTRACT_SET - set(groups))
    if missing:
        raise ValueError(f"Missing D1 contracts in metadata CSV: {missing}")
    return groups


def _subset_payload(payload: dict[str, Any], scope_ids: set[str], *, min_support: int) -> dict[str, Any]:
    return {
        **payload,
        "min_support": min_support,
        "scopes": [s for s in payload["scopes"] if s["scope_id"] in scope_ids],
        "gold": [g for g in payload["gold"] if g["scope_id"] in scope_ids],
        "predictions": [p for p in payload["predictions"] if p["scope_id"] in scope_ids],
    }


def _macro_f1_from_reports(reports: tuple[dict[str, Any], ...], *, min_support: int = 5) -> float | None:
    tp: Counter[str] = Counter()
    fp: Counter[str] = Counter()
    fn: Counter[str] = Counter()
    sup: Counter[str] = Counter()
    for rep in reports:
        for lab, row in rep["metrics"]["per_label"].items():
            tp[lab] += row["tp"]
            fp[lab] += row["fp"]
            fn[lab] += row["fn"]
            sup[lab] += row["support"]
    f1s = []
    for lab, s_val in sup.items():
        if s_val >= min_support:
            t_val, f_p, f_n = tp[lab], fp[lab], fn[lab]
            p = t_val / (t_val + f_p) if (t_val + f_p) else 0.0
            r = t_val / (t_val + f_n) if (t_val + f_n) else 0.0
            f1s.append(2.0 * p * r / (p + r) if (p + r) else 0.0)
    return sum(f1s) / len(f1s) if f1s else None


def _micro_f1_from_reports(reports: tuple[dict[str, Any], ...]) -> float:
    t_val = sum(rep["metrics"]["micro"]["tp"] for rep in reports)
    f_p = sum(rep["metrics"]["micro"]["fp"] for rep in reports)
    f_n = sum(rep["metrics"]["micro"]["fn"] for rep in reports)
    p = t_val / (t_val + f_p) if (t_val + f_p) else 0.0
    r = t_val / (t_val + f_n) if (t_val + f_n) else 0.0
    return 2.0 * p * r / (p + r) if (p + r) else 0.0


def evaluate_d1_x26_logo(
    payload: dict[str, Any],
    similarity_groups: dict[str, str],
    *,
    iterations: int = 1000,
    random_seed: int = 0,
) -> dict[str, Any]:
    """Evaluate D1 with M7 aggregate, similarity_group LOGO folds, and cluster bootstrap CI."""
    _assert_d1_only(payload)
    aggregate = score(payload)

    all_scopes = {s["scope_id"] for s in payload["scopes"]}
    grouped: dict[str, list[str]] = {}
    for sid in sorted(all_scopes):
        grp = similarity_groups.get(sid)
        if not grp:
            raise ValueError(f"Scope {sid!r} not mapped in similarity_groups")
        grouped.setdefault(grp, []).append(sid)

    folds: dict[str, dict[str, Any]] = {}
    cluster_rows: dict[str, list[dict[str, Any]]] = {}

    for grp in sorted(grouped):
        grp_set = set(grouped[grp])
        comp_set = all_scopes - grp_set
        held_min1 = score(_subset_payload(payload, grp_set, min_support=1))
        held_min5 = score(_subset_payload(payload, grp_set, min_support=5))
        comp_min5 = score(_subset_payload(payload, comp_set, min_support=5))
        cluster_rows[grp] = [held_min1]
        folds[grp] = {
            "similarity_group": grp,
            "held_out_scopes": sorted(grp_set),
            "complement_scopes": sorted(comp_set),
            "held_out_micro_f1": held_min1["metrics"]["micro"]["f1"],
            "held_out_macro_f1_min1": held_min1["metrics"]["macro"]["f1"]["value"],
            "held_out_macro_f1_min5": held_min5["metrics"]["macro"]["f1"]["value"],
            "held_out_primary_accuracy": held_min1["diagnostics"]["primary"]["accuracy"],
            "complement_micro_f1": comp_min5["metrics"]["micro"]["f1"],
            "complement_macro_f1_min5": comp_min5["metrics"]["macro"]["f1"]["value"],
        }

    micro_ci = bootstrap_cluster_interval(
        cluster_rows,
        lambda rows: _micro_f1_from_reports(tuple(rows)),
        iterations=iterations,
        random_seed=random_seed,
    )
    macro_ci = bootstrap_cluster_interval(
        cluster_rows,
        lambda rows: _macro_f1_from_reports(tuple(rows), min_support=5),
        iterations=iterations,
        random_seed=random_seed,
    )

    return {
        "schema_version": "x26_d1_logo_v1",
        "d1_contracts": list(D1_CONTRACTS),
        "similarity_groups": grouped,
        "aggregate": {
            "macro_f1": aggregate["metrics"]["macro"]["f1"]["value"],
            "micro_f1": aggregate["metrics"]["micro"]["f1"],
            "tp": aggregate["metrics"]["micro"]["tp"],
            "fp": aggregate["metrics"]["micro"]["fp"],
            "fn": aggregate["metrics"]["micro"]["fn"],
            "primary_accuracy": aggregate["diagnostics"]["primary"]["accuracy"],
            "alignment_rows": len(aggregate["alignment"]),
        },
        "folds": folds,
        "bootstrap_95_ci": {
            "micro_f1": asdict(micro_ci),
            "macro_f1": asdict(macro_ci),
        },
        "c5_status": "NOT_MEASURABLE",
        "c6_status": "OPEN",
    }
