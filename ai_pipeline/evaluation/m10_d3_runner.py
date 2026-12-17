"""X-27 M10 runner: wire synthetic D3 handoff dataset into contradiction.py."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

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


def _sha256_canonical(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def run_m10_d3_evaluation(
    d3_dir: Path = DEFAULT_D3_DIR,
    *,
    iterations: int = 1000,
    random_seed: int = 0,
) -> dict[str, Any]:
    """Verify D3 synthetic handoff pack and score M10 via contradiction.py."""
    manifest = json.loads((d3_dir / "MANIFEST.json").read_text(encoding="utf-8"))
    files_sha256 = manifest.get("files_sha256", {})
    if not isinstance(files_sha256, dict) or not files_sha256:
        raise ValueError("MANIFEST.json missing files_sha256")

    required = {"CONFIG.json", "INFERENCE_INPUT.json", "PAIR_OUTPUT.json", "PREDICTIONS.json", "RESULT.json"}
    if not required.issubset(files_sha256):
        raise ValueError("Missing D3 input hashes")
    verified_digests: dict[str, str] = {}
    for fname, expected in sorted(files_sha256.items()):
        fpath = d3_dir / fname
        if fpath.resolve().parent != d3_dir.resolve() or fpath.is_symlink():
            raise ValueError("D3 evidence must be local to its pack")
        if not fpath.is_file():
            raise FileNotFoundError(f"Missing D3 file: {fname}")
        actual = _sha256_canonical(fpath)
        if actual != expected:
            raise ValueError(f"SHA-256 mismatch for {fname}: expected {expected}, got {actual}")
        verified_digests[fname] = actual

    config = json.loads((d3_dir / "CONFIG.json").read_text(encoding="utf-8"))
    inf = json.loads((d3_dir / "INFERENCE_INPUT.json").read_text(encoding="utf-8"))
    pair_out = json.loads((d3_dir / "PAIR_OUTPUT.json").read_text(encoding="utf-8"))
    preds = json.loads((d3_dir / "PREDICTIONS.json").read_text(encoding="utf-8"))
    result_ref = json.loads((d3_dir / "RESULT.json").read_text(encoding="utf-8"))

    if result_ref.get("held_out_opened") is not False:
        raise ValueError("D3 evaluation must never open held-out T1/T2 data")

    pair_by_doc = {row["document_id"]: row for row in pair_out["predictions"]}
    ids = {doc["document_id"] for doc in inf["documents"]}
    if not ids or len(ids) != len(inf["documents"]) or len(pair_by_doc) != len(pair_out["predictions"]):
        raise ValueError("Missing or duplicate D3 documents")
    if set(pair_by_doc) != ids or any(not isinstance(row["contradictory"], bool) for row in pair_by_doc.values()):
        raise ValueError("Invalid D3 pair labels")
    pairs: list[ClausePair] = []
    for doc in inf["documents"]:
        doc_id = doc["document_id"]
        if doc_id not in pair_by_doc:
            raise ValueError(f"Missing PAIR_OUTPUT record for {doc_id}")
        pairs.append(
            ClausePair(
                pair_id=f"{doc_id}:cl_0001-cl_0002",
                document_id=doc_id,
                clause_a="cl_0001",
                clause_b="cl_0002",
                contradictory=pair_by_doc[doc_id]["contradictory"],
            )
        )

    grouped_risks: dict[str, dict[str, list[RiskLink]]] = {}
    for entry in preds:
        role = entry["role"]
        mode = entry["mode"]
        if role not in {"EMPLOYEE", "EMPLOYER"} or mode not in {"graph_on", "graph_off"}:
            raise ValueError("Unknown D3 role or graph mode")
        if mode in grouped_risks.get(role, {}):
            raise ValueError("Duplicate D3 role and graph mode")
        if len(entry["documents"]) != len(ids) or {d["document_id"] for d in entry["documents"]} != ids:
            raise ValueError("Incomplete D3 prediction coverage")
        links: list[RiskLink] = []
        for doc in entry["documents"]:
            doc_id = doc["document_id"]
            for risk in doc.get("risks", []):
                links.append(
                    RiskLink(
                        document_id=doc_id,
                        clause_id=risk["clause_id"],
                        related_clause_ids=tuple(risk.get("related_clause_ids", [])),
                        basis_type=str(risk.get("basis_type", "")),
                    )
                )
        grouped_risks.setdefault(role, {})[mode] = links

    expected = {f"{role}/{mode}" for role in grouped_risks for mode in ("graph_on", "graph_off")}
    if not expected or set(result_ref["with_pair"]) != expected or any(len(m) != 2 for m in grouped_risks.values()):
        raise ValueError("Incomplete D3 role or graph comparison")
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
        for mode in ("graph_off", "graph_on"):
            expected_pair = result_ref["with_pair"][f"{role}/{mode}"]
            actual_pair = [brd[mode]["detected"], brd[mode]["false_alarms"]]
            if actual_pair != expected_pair:
                raise ValueError(
                    f"M10 count mismatch for {role}/{mode}: actual={actual_pair}, expected={expected_pair}"
                )

    return {
        "schema_version": "d3_m10_ms3_report_v1",
        "scope": manifest.get("scope", "D3_SYNTHETIC_DEV_GITHUB_HANDOFF"),
        "held_out_opened": False,
        "documents_count": len(pairs),
        "contradictory_pairs": sum(1 for p in pairs if p.contradictory),
        "control_pairs": sum(1 for p in pairs if not p.contradictory),
        "reference_pair_labels_source": "D3_SYNTHETIC_HANDOFF_PAIR_OUTPUT_CORROBORATED_BY_RESULT_JSON",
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
            "Synthetic D3 Dev handoff only; no locked Gold or T1/T2 documents opened.",
        ],
    }
