"""Replay Dev regression queries. Stored rankings are evidence, never M8 Gold."""

import hashlib
import json
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import yaml
from app.legal.baseline_retriever import BaselineRetriever
from app.legal.data_graph import DataGraph, get_candidates

DEFAULT_SPEC = Path(__file__).with_name("x25_retrieval_cases.json")


def _index(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("Empty retrieval cases")
    result = {}
    for row in rows:
        if not isinstance(row, dict) or not all(
            isinstance(row.get(k), str) and row[k].strip() for k in ("case", "query", "label")
        ):
            raise ValueError("Incomplete retrieval case")
        if row["case"] in result:
            raise ValueError("Duplicate retrieval case")
        result[row["case"]] = row
    return result


def load_cases(path=DEFAULT_SPEC):
    spec = json.loads(path.read_bytes())
    return date.fromisoformat(spec["analysis_date"]), _index(spec["cases"])


def _matches_manifest(raw, receipt):
    manifest = yaml.safe_load(raw)
    if receipt.get("release_status") != "DRAFT":
        return False
    # The receipt predates approval. Reconstruct the original draft using only
    # the loader-verified retrieval inputs, including their exact byte digests.
    draft = {k: manifest[k] for k in ("corpus_version", "graph_version", "timezone")}
    draft["release_status"] = "DRAFT"
    draft["checksums"] = {k: manifest["checksums"][k] for k in (
        "provisions.jsonl", "edges.jsonl", "label_map.yaml"
    )}
    canonical = yaml.safe_dump(draft, sort_keys=False).encode()
    return receipt.get("manifest_sha256") == hashlib.sha256(canonical).hexdigest()


def _meets(case, ids, known):
    required = case.get("required_top8")
    return (
        isinstance(ids, list) and 0 < len(ids) <= 8 and all(isinstance(i, str) for i in ids)
        and len(ids) == len(set(ids)) and set(ids) <= known
        and isinstance(required, list) and bool(required) and set(required) <= set(ids)
        and ("required_first" not in case or ids[0] == case["required_first"])
    )


def replay(corpus, cases, as_of, *, enabled):
    cfg = SimpleNamespace(
        DATA_GRAPH_ENABLED=enabled, RETRIEVAL_SEED_K=3, RETRIEVAL_FINAL_K=8,
        GRAPH_MAX_NEIGHBORS_PER_SEED=4, GRAPH_MAX_CHILDREN_PER_SEED=2,
    )
    retriever = BaselineRetriever(corpus, allow_draft=True)
    graph = DataGraph(corpus, allow_draft=True) if enabled else None
    results = {}
    for key, case in cases.items():
        pool, fallback = get_candidates(retriever, graph, case["query"], [case["label"]], as_of, cfg)
        results[key] = ([item.citation_id for item in pool], fallback)
    return results


def _unique_receipt_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Duplicate receipt key: {key}")
        obj[key] = value
    return obj


def audit_retrieval(folder, corpus, spec_path=DEFAULT_SPEC):
    result = dict(stored_receipt_valid=False, retrieval_replay_passed=False, cases_replayed=0)
    try:
        as_of, cases = load_cases(spec_path)
        receipt = json.loads(
            (folder / "RECEIPT.json").read_bytes(), object_pairs_hook=_unique_receipt_object
        )
        if not isinstance(receipt, dict):
            return result
        rows = _index(receipt.get("retrieval_checks"))
        known = {p.citation_id for p in corpus.provisions}
        if (rows.keys() != cases.keys() or receipt.get("corpus_version") != corpus.corpus_version
                or receipt.get("graph_version") != corpus.graph_version
                or not _matches_manifest((folder / "manifest.yaml").read_bytes(), receipt)):
            return result
        for key, case in cases.items():
            row = rows[key]
            if (case["label"] not in corpus.label_map or row["query"] != case["query"]
                    or row["label"] != case["label"] or row.get("missing") != []
                    or row.get("graph_fallback") is not False or not _meets(case, row.get("top8"), known)):
                return result
    except (FileNotFoundError, ValueError, KeyError, TypeError):
        return result
    result["stored_receipt_valid"] = True
    live = replay(corpus, cases, as_of, enabled=True)
    result["cases_replayed"] = len(live)
    result["failed_cases"] = [
        key for key, case in cases.items()
        if key not in live or live[key][1] is not False or not _meets(case, live[key][0], known)
    ]
    result["retrieval_replay_passed"] = live.keys() == cases.keys() and not result["failed_cases"]
    return result
