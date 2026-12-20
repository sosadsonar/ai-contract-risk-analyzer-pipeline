"""Offline A10 replay for B + protected seeds. CPU and CUDA use one fixed legal matrix."""

import argparse
import json
import sys
from datetime import datetime
from itertools import groupby
from pathlib import Path
from time import perf_counter

if __name__ == "__main__":
    from retrieval_env import bootstrap

    bootstrap()

from ai_pipeline.evaluation.retrieval_benchmark.hybrid import Hybrid
from ai_pipeline.evaluation.retrieval_benchmark.semantic import CONFIG, Encoder, Index
from scripts import b_dev as b
from scripts.c_build import CACHE, MODEL, V3, V3_CACHE


def batches(group, items, size):
    """Keep the original order. No mixing D1/D2 documents, even at a partial batch."""
    restricted = group.startswith(("D1", "D2"))
    for _, keys in groupby(items, lambda k: k.split(".", 1)[0] if restricted else ""):
        keys = list(keys)
        for start in range(0, len(keys), size):
            yield keys[start : start + size]


def timing(samples):
    # Each tuple records actual batch size, wall-clock encode and ON completion time in ms.
    def percentiles(values):
        ordered = sorted(values)
        return [b.percentile(ordered, p) for p in (0.5, 0.95)]

    count = sum(n for n, _, _ in samples)
    return dict(
        batches=len(samples),
        queries=count,
        encode_batch=percentiles(enc for _, enc, _ in samples),
        total_batch=percentiles(total for _, _, total in samples),
        query_wait=percentiles(total for n, _, total in samples for _ in range(n)),
        encode_per_query=sum(enc for _, enc, _ in samples) / count,
        ms_per_query=sum(total for _, _, total in samples) / count,
        samples=samples,
    )


def replay(encoder, index, base, graph, inputs, size, version):
    cfg = b.a.configure(True)
    cfg.GRAPH_MIN_BASELINE_BACKUPS = 2
    rows = {}
    stats = {}
    for group, items in inputs.items():
        day = b.d.DAY if group.startswith(("D1", "D2")) else b.a.DAY
        active = b.pins.corpus_pin(day, version=version).active
        records = rows[group] = {}
        samples = []
        for keys in batches(group, items, size):
            texts = [items[k].text for k in keys]
            for turn in range(4):
                start = perf_counter()
                try:
                    vectors = encoder.encode(texts)
                except Exception:
                    raise RuntimeError("ENCODE_FAILED") from None
                encoded = perf_counter()
                outputs = []
                for key, vector in zip(keys, vectors, strict=True):
                    item = items[key]
                    engine = Hybrid(base, "protected", index.search(vector, day), None)
                    pool, fb = b.a.get_candidates(engine, graph, item.text, item.labels, day, cfg)
                    outputs.append((engine, tuple(p.citation_id for p in pool), fb))
                elapsed = 1000 * (perf_counter() - start)
                if turn:
                    samples.append((len(keys), 1000 * (encoded - start), elapsed))
                # OFF is a quality check outside the measured Graph ON interval.
                for key, (engine, on, fb) in zip(keys, outputs, strict=True):
                    item = items[key]
                    pool, _ = b.a.get_candidates(engine, None, item.text, item.labels, day, cfg)
                    off = tuple(p.citation_id for p in pool)
                    b.require(not fb and on[:3] == off[:3], "GRAPH_DRIFT")
                    for ids in (off, on):
                        b.require(len(ids) == len(set(ids)) <= 8 and set(ids) <= active, "INVALID_POOL")
                    if not turn:
                        records[key] = [list(off), list(on)]
                    else:
                        b.require(records[key] == [list(off), list(on)], "UNSTABLE")
        stats[group] = timing(samples)
        print(group, size, round(stats[group]["ms_per_query"], 2), "ms/query", flush=True)
    return rows, stats


def quality(rows, reference, targets):
    """Compare every ordered pool and exact target rank separately from hit counts."""
    result = {}
    b.require(rows.keys() == reference.keys(), "REFERENCE_GROUPS")
    for group, items in rows.items():
        b.require(items.keys() == reference[group].keys() == targets[group].keys(), "REFERENCE_CASES")
        result[group] = []
        for i in (0, 1):
            changed = []
            rank_changes = []
            before = {5: set(), 8: set()}
            after = {5: set(), 8: set()}
            for key, pair in items.items():
                old = reference[group][key][i]
                target = targets[group][key]
                ids = pair[i]
                rank = ids.index(target) + 1 if target in ids else None
                prior = old["ids"] if isinstance(old, dict) else old
                prior_rank = prior.index(target) + 1 if target in prior else None
                if isinstance(old, dict):
                    b.require(not old["fallback"] and old["rank"] == prior_rank, "REFERENCE_DRIFT")
                if prior != ids:
                    changed.append(key)
                if prior_rank != rank:
                    rank_changes.append(key)
                for k in before:
                    if (prior_rank or 9) <= k:
                        before[k].add(key)
                    if (rank or 9) <= k:
                        after[k].add(key)
            metrics = {str(k): dict(hits=len(after[k]), saved=sorted(after[k] - before[k]), lost=sorted(before[k] - after[k])) for k in before}
            result[group].append(dict(n=len(items), changed=changed, rank_changes=rank_changes, **metrics))
    return result


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument("reference", type=Path, help="CPU report folder from c_dev.py or c_batch.py --cpu")
    parser.add_argument("--v3", action="store_true", help="Use V3 draft in Dev only")
    parser.add_argument("--cpu", action="store_true", help="Repeat the single-query CPU measurement")
    parser.add_argument("--reverse-runtime", action="store_true", help="Recheck D2 runtime with CUDA batch sizes in descending order")
    args = parser.parse_args()
    if args.reverse_runtime and args.cpu:
        parser.error("--reverse-runtime requires CUDA")
    if not args.cpu:
        sys.path.insert(0, str(CACHE.parent / "ort-gpu"))
    import onnxruntime as ort

    _, inputs, targets, _, spec, provenance = b.prepare()
    ref = json.loads(b.dev50.checked(b.dev50.ROOT / "references.json", spec["reference_sha256"]))
    for mode in (*b.dev50.LABELS, "QWEN_LOCAL"):
        targets[mode] = {x["case"]: x["citation_id"] for x in ref["annotations"]}
    manifest = json.loads((args.reference / "manifest.json").read_bytes())
    version = "v3" if args.v3 else "v2"
    path = V3_CACHE if args.v3 else CACHE
    cache_hash = b.pins.digest(path.read_bytes())
    pin = b.pins.corpus_pin(b.d.DAY, version=version).metadata
    b.require(manifest["a10"] == provenance["a10"] and manifest["config"] == CONFIG and manifest.get("error") is None, "REFERENCE_CONFIG")
    if "provider" in manifest:
        b.require(
            manifest["provider"] == "CPUExecutionProvider" and manifest["cache_sha256"] == cache_hash and manifest["corpus"] == pin, "REFERENCE_CACHE"
        )
        payload = (args.reference / "batch_1.json").read_bytes()
    else:
        b.require(not args.v3 or args.cpu, "V3_NEEDS_CPU_CONTROL")
        payload = (args.reference / "protected.json").read_bytes()
    reference = json.loads(payload)["rows"]
    corpus = b.a.load_corpus(V3 if args.v3 else b.a.V2, allow_draft=args.v3)
    n2 = b.a.BaselineRetriever(corpus, other_parent_bm25=True, allow_draft=args.v3)
    base = b.Experiment(corpus, b.GRID["candidate_fast"], n2, allow_draft=args.v3)
    graph = b.a.DataGraph(corpus, allow_draft=args.v3)
    index = Index(path, corpus)
    start = perf_counter()
    encoder = Encoder(MODEL, cuda=not args.cpu)
    load_s = perf_counter() - start
    device = encoder.session.get_providers()[0]
    sizes = [1] if args.cpu else [1, 2, 4, 8]
    prefix = "C_batch"
    if args.reverse_runtime:
        prefix = "C_reverse"
        sizes.reverse()
        inputs = {"D2_runtime": inputs["D2_runtime"]}
        reference = {"D2_runtime": reference["D2_runtime"]}
    folder = b.pins.REPORTS / datetime.now().strftime(f"{prefix}_{version}_{device}_%Y%m%d_%H%M%S_%f")
    folder.mkdir(parents=True)
    print(folder, flush=True)
    b.save_json(
        folder / "manifest.json",
        dict(
            **provenance,
            config=CONFIG,
            provider=device,
            ort=ort.__version__,
            model_s=load_s,
            reference_sha256=b.pins.digest(payload),
            cache_sha256=cache_hash,
            corpus=pin,
            comparison="V3_vs_V2" if args.v3 and "provider" not in manifest else "same_corpus",
            tf32=False,
            graph="ON",
            sizes=sizes,
            warmup=1,
            iterations=3,
        ),
    )
    for size in sizes:
        rows, stats = replay(encoder, index, base, graph, inputs, size, version)
        summary = quality(rows, reference, targets)
        print("changed pools", sum(len(r["changed"]) for pair in summary.values() for r in pair), flush=True)
        b.save_json(folder / f"batch_{size}.json", dict(timing=stats, quality=summary, rows=rows))


if __name__ == "__main__":
    run()
