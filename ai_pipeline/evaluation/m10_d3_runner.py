"""X-27 M10 runner: wire synthetic D3 handoff dataset into contradiction.py."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from ai_pipeline.evaluation.metrics import contradiction as scorer_module
from ai_pipeline.evaluation.metrics.contradiction import (
    ClausePair,
    RiskLink,
    compare_graph_on_off,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_D3_DIR = REPO_ROOT / "ai_pipeline/data/data/evaluation/d3_synthetic_dev_2026-12-01"
EXPECTED_LOCKED_SCORER_SHA256 = (
    "09998c3ffc5b470c11ad2cdee10a25215ba86593282deb0b600d368cc44af26b"
)


def runtime_sources() -> dict[str, str]:
    """Hash current source files separately from the historical dataset reference."""
    return {
        "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "scorer_sha256": hashlib.sha256(Path(scorer_module.__file__).read_bytes()).hexdigest(),
    }


def _index(rows, key):
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"Missing records for {key}")
    indexed = {}
    for row in rows:
        value = row.get(key) if isinstance(row, dict) else None
        if not isinstance(value, str) or not value.strip() or value in indexed:
            raise ValueError(f"Missing or duplicate {key}")
        indexed[value] = row
    return indexed


def _load_pairs(docs, clauses, labels, independent):
    if independent:
        rows = _index(labels.get("pairs"), "pair_id")
    else:
        proxy = _index(labels.get("predictions"), "document_id")
        if proxy.keys() != docs.keys() or any(len(ids) != 2 for ids in clauses.values()):
            raise ValueError("Proxy requires one two-clause document per prediction")
        rows = {
            f"{doc}:{a}-{b}": dict(document_id=doc, clause_a=a, clause_b=b,
                                  contradictory=proxy[doc].get("contradictory"))
            for doc, (a, b) in clauses.items()
        }
    pairs = []
    seen = set()
    for pid, row in rows.items():
        doc, a, b = (row.get(k) for k in ("document_id", "clause_a", "clause_b"))
        flag = row.get("contradictory")
        if not isinstance(flag, bool) or doc not in docs or a not in clauses[doc] or b not in clauses[doc] or a == b:
            raise ValueError("Invalid pair label or clause reference")
        key = doc, frozenset((a, b))
        if key in seen:
            raise ValueError("Duplicate clause pair")
        seen.add(key)
        graph = docs[doc].get("clause_graph")
        if independent and (not graph or not any(
            {edge["src"], edge["dst"]} == {a, b} for edge in graph["edges"]
        )):
            raise ValueError("Gold pair requires a clause graph edge")
        pairs.append(ClausePair(pid, doc, a, b, flag))
    if {p.document_id for p in pairs} != docs.keys():
        raise ValueError("Incomplete pair coverage")
    return pairs


def _predictions(preds, docs, clauses):
    grouped = {}
    for entry in preds:
        role, mode = entry["role"], entry["mode"]
        modes = grouped.setdefault(role, {})
        if mode in modes:
            raise ValueError("Duplicate role/mode")
        records = _index(entry["documents"], "document_id")
        if records.keys() != docs.keys():
            raise ValueError("Incomplete prediction coverage")
        links = []
        for doc, row in records.items():
            if row.get("status", "SUCCESS") != "SUCCESS" or not isinstance(row.get("risks"), list):
                raise ValueError("Missing or failed risk prediction")
            if row.get("source_sha256") != docs[doc].get("source_sha256"):
                raise ValueError("Prediction source mismatch")
            for risk in row["risks"]:
                related = risk.get("related_clause_ids", [])
                if not isinstance(related, list) or any(
                    cid not in clauses[doc] for cid in [risk.get("clause_id"), *related]
                ):
                    raise ValueError("Invalid risk clause reference")
                links.append(RiskLink(doc, risk["clause_id"], tuple(related), risk.get("basis_type", "")))
        modes[mode] = links
    if set(grouped) != {"EMPLOYEE", "EMPLOYER"}:
        raise ValueError("Both roles required")
    return grouped


def run_m10_d3_evaluation(
    d3_dir: Path = DEFAULT_D3_DIR,
    *,
    gold_path: Path | None = None,
    gold_sha256: str | None = None,
    iterations: int = 1000,
    random_seed: int = 0,
) -> dict[str, Any]:
    """Score frozen Dev predictions. Without Gold, only reproduce the handoff.

    External d3_independent_gold_v1 requires held_out_opened=false, inference_sha256
    (LF-normalized input) and pairs containing pair_id, document_id, clause_a,
    clause_b and Boolean contradictory. Pin the exact Gold bytes before inference.
    Independence of annotation must be established outside this scorer.
    """
    manifest = json.loads((d3_dir / "MANIFEST.json").read_text(encoding="utf-8"))
    files_sha256 = manifest.get("files_sha256", {})
    if not isinstance(files_sha256, dict) or not files_sha256:
        raise ValueError("MANIFEST.json missing files_sha256")

    independent = gold_path is not None
    if independent != (gold_sha256 is not None):
        raise ValueError("Independent scoring requires both Gold and its pinned SHA-256")
    required = {"INFERENCE_INPUT.json", "CONFIG.json", "PREDICTIONS.json"}
    if not independent:
        required.update({"PAIR_OUTPUT.json", "RESULT.json"})
    if not required.issubset(files_sha256):
        raise ValueError("Missing required manifest digest")

    verified_digests = {}
    inputs = {}
    for name in sorted(required if independent else files_sha256):
        path = d3_dir / name
        if path.resolve().parent != d3_dir.resolve() or path.name != name or path.is_symlink():
            raise ValueError("Invalid handoff filename")
        raw = path.read_bytes().replace(b"\r\n", b"\n")
        actual = hashlib.sha256(raw).hexdigest()
        if actual != files_sha256[name]:
            raise ValueError(f"SHA-256 mismatch for {name}")
        verified_digests[name] = actual
        if name in required:
            inputs[name] = json.loads(raw)

    config = inputs["CONFIG.json"]
    docs = _index(inputs["INFERENCE_INPUT.json"]["documents"], "document_id")
    clauses = {doc: tuple(_index(row.get("clauses"), "clause_id")) for doc, row in docs.items()}
    grouped_risks = _predictions(inputs["PREDICTIONS.json"], docs, clauses)
    result_ref = inputs.get("RESULT.json", {})
    if independent:
        raw = gold_path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != gold_sha256:
            raise ValueError("Gold SHA-256 mismatch")
        labels = json.loads(raw)
        if (labels.get("schema_version") != "d3_independent_gold_v1"
                or labels.get("held_out_opened") is not False
                or labels.get("inference_sha256") != verified_digests["INFERENCE_INPUT.json"]):
            raise ValueError("Invalid Gold provenance or inference digest")
    else:
        if result_ref.get("held_out_opened") is not False:
            raise ValueError("D3 evaluation must never open held-out T1/T2 data")
        labels = inputs["PAIR_OUTPUT.json"]
    pairs = _load_pairs(docs, clauses, labels, independent)

    brd_results: dict[str, dict[str, Any]] = {}
    fr32_results: dict[str, dict[str, Any]] = {}
    for role, by_mode in sorted(grouped_risks.items()):
        brd = compare_graph_on_off(
            pairs, by_mode, require_ambiguous=False, iterations=iterations, random_seed=random_seed
        )
        fr32 = compare_graph_on_off(
            pairs, by_mode, require_ambiguous=True, iterations=iterations, random_seed=random_seed
        )
        brd_results[role] = brd
        fr32_results[role] = fr32
        if independent:
            continue
        for mode in ("graph_off", "graph_on"):
            expected_pair = result_ref["with_pair"][f"{role}/{mode}"]
            actual_pair = [brd[mode]["detected"], brd[mode]["false_alarms"]]
            if actual_pair != expected_pair:
                raise ValueError(
                    f"M10 count mismatch for {role}/{mode}: actual={actual_pair}, expected={expected_pair}"
                )

    return {
        "schema_version": "d3_m10_ms3_report_v1",
        "runtime_sources": runtime_sources(),
        "scope": manifest.get("scope", "D3_DEV" if independent else "D3_SYNTHETIC_DEV_GITHUB_HANDOFF"),
        "held_out_opened": False,
        "documents_count": len(docs),
        "evaluation_mode": "INDEPENDENT_EVALUATION" if independent else "HANDOFF_REPRODUCTION",
        "independent_gold": independent,
        "gold_sha256": gold_sha256,
        "acceptance_eligible": False,
        "contradictory_pairs": sum(1 for p in pairs if p.contradictory),
        "control_pairs": sum(1 for p in pairs if not p.contradictory),
        "reference_pair_labels_source": "EXTERNAL_GOLD" if independent else "PROXY_PREDICTIONS",
        "locked_scorer_reference_sha256": config.get("scorer_reference_sha256"),
        "expected_locked_scorer_sha256_match": (
            config.get("scorer_reference_sha256") == EXPECTED_LOCKED_SCORER_SHA256
        ),
        "without_pair_same_risk_calls": result_ref.get("without_pair_same_risk_calls"),
        "bootstrap_config": {"iterations": iterations, "random_seed": random_seed},
        "m10_brd_primary": brd_results,
        "m10_fr32_strict_ambiguous": fr32_results,
        "verified_files_sha256": verified_digests,
        "notes": [
            "Evaluated using ai_pipeline.evaluation.metrics.contradiction.compare_graph_on_off.",
            ("External labels require separate provenance review." if independent
             else "Proxy labels come from pair predictions. Reproduction only."),
        ],
    }
