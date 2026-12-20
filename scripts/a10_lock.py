"""Rebuild A10 data hashes. Benchmark runners never write this snapshot."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

if __name__ == "__main__":
    if __package__:
        from scripts.retrieval_env import bootstrap
    else:
        from retrieval_env import bootstrap
    bootstrap()

from ai_pipeline.evaluation.retrieval_benchmark import a10, dev50, pins, report
from ai_pipeline.evaluation.retrieval_benchmark import milestone_a as a
from ai_pipeline.evaluation.retrieval_benchmark.metrics import MODES
from ai_pipeline.evaluation.retrieval_benchmark.report import require
from scripts import a07_dev as d


def report_hash(data):
    cases = data["cases"]
    pools = {r["case_id"]: [(r[m]["ranked_citation_ids"], r[m]["reference_rank"]) for m in MODES] for r in cases}
    require(len(pools) == len(cases) and data["graph_comparison"]["comparison_valid"], "INVALID_CONTROL")
    return a10.pool_hash(pools)


def controls():
    corpus = a.load_corpus(a.V2)
    for mode in ("PROVIDED", "OTHER"):
        plan, texts = a.prepare("X25", mode)
        observations = a.observe(corpus, plan.queries, texts, plan.environment)
        traces, _ = a.diagnose(corpus, plan.queries, texts, observations, plan.targets)
        yield "X25_" + mode, report.build(plan, observations, traces=traces)
    for plan, data, _ in dev50.measure(corpus):
        yield plan.dataset["label_mode"], data


def rebuild(original):
    lock = deepcopy(original)
    require(not {"source_sha256", "files"} & lock.keys(), "LEGACY_LOCK")
    lock["corpus"] = pins.corpus_pin(d.DAY).metadata
    lock["algorithm"] = pins.baseline()
    receipt = d.measure(d.package_hash())
    lock["restricted"]["package_sha256"] = receipt["package"]
    lock["restricted"]["receipt_sha256"] = pins.digest(d.receipt_bytes(receipt))
    lock["dev50"]["lock_sha256"] = dev50.LOCK_SHA
    labels = (a10.ROOT / "qwen_dev50.json").read_bytes().replace(b"\r\n", b"\n")
    spec, queries, _ = dev50.inputs()
    frozen = json.loads(labels)
    require(frozen["query_sha256"] == spec["query_sha256"], "DEV50_QUERY")
    require(set(frozen["labels"]) == {q["case"] for q in queries["cases"]}, "DEV50_LABELS")
    lock["dev50"]["labels_sha256"] = pins.digest(labels)
    for name, data in controls():
        if name == "X25_PROVIDED":
            for key in ("query_sha256", "reference_sha256"):
                lock["x25"][key] = data["dataset"][key]
        lock["control_sha256"][name] = report_hash(data)
    return lock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--list-inputs", action="store_true", help="Print relative paths in the private package")
    mode.add_argument("--write", action="store_true", help="Write verified hashes after review")
    args = parser.parse_args()
    if args.list_inputs:
        for path in [*d.m.input_paths(Path(".")), d.N2]:
            print(path.as_posix())
        return
    original = json.loads((a10.ROOT / "lock.json").read_bytes())
    updated = rebuild(original)
    raw = a10.serialize(updated)
    digest = pins.digest(raw)
    print("A10", digest)
    for section, values in updated.items():
        if original[section] != values:
            for key, value in values.items():
                if original[section].get(key) != value:
                    print(f"Changed: {section}.{key}")
    if not args.write:
        require(updated == a10.load(), "A10_DATA_DRIFT")
        print("A10 OK")
        return
    save(original, updated)


def save(original, updated):
    # A code-only change must never redefine the control on the same inputs.
    if updated["restricted"]["package_sha256"] == original["restricted"]["package_sha256"]:
        require(updated["restricted"]["receipt_sha256"] == original["restricted"]["receipt_sha256"], "A07_RECEIPT_DRIFT")
    for name, digest_before in original["control_sha256"].items():
        if name.startswith("X25_"):
            same_inputs = updated["x25"] == original["x25"]
        else:
            same_inputs = updated["dev50"]["lock_sha256"] == original["dev50"]["lock_sha256"]
        if same_inputs:
            require(updated["control_sha256"][name] == digest_before, f"POOL_DRIFT: {name}")
    raw = a10.serialize(updated)
    digest = pins.digest(raw)
    (a10.ROOT / "lock.json").write_bytes(raw)
    (a10.ROOT / "lock.sha256").write_bytes((digest + "\n").encode())
    a10.load()


if __name__ == "__main__":
    main()
