"""Offline paired Dev replay. No provider, no exports and no changes to production."""

import argparse
import csv
import json
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime

if __name__ == "__main__":
    if __package__:
        from scripts.retrieval_env import bootstrap
    else:
        from retrieval_env import bootstrap
    bootstrap()

from app.clause.graph_builder import build_clause_graph

from ai_pipeline.evaluation.retrieval_benchmark import a10, dev50, pins, report
from ai_pipeline.evaluation.retrieval_benchmark import milestone_a as a
from ai_pipeline.evaluation.retrieval_benchmark.metrics import percentile
from ai_pipeline.evaluation.retrieval_benchmark.report import require
from ai_pipeline.evaluation.retrieval_benchmark.variants import GRID, Experiment, expand
from scripts import a07_dev as d


@dataclass(frozen=True, repr=False)
class Input:
    text: str
    labels: tuple
    context: tuple = ()


def restricted(lock, inputs, targets):
    receipt = d.run()
    require(pins.digest(d.receipt_bytes(receipt)) == lock["receipt_sha256"], "A07_RECEIPT_DRIFT")
    rows = receipt["rows"]
    require(len(rows) == 44 and len({r["locator"] for r in rows if r["dataset"] == "D2"}) == 30)
    root = d.PACKAGE / "data/intake/restricted"
    docs = [f"HDLD00{i}" for i in range(1, 5)]
    with (d.PACKAGE / "data/processed/clauses_v06.csv").open(encoding="utf-8-sig", newline="") as f:
        train = {x["clause_id"]: x["clause_text"] for x in csv.DictReader(f)}
    gold = {
        x["clause_id"]: x["labels"] for doc in docs for x in d.m._json(root / "D1_clause_label_gold_v01" / f"{doc}.gold_clause_labels.json")["items"]
    }
    keys = sorted(train)
    require(len(keys) == 183 and train.keys() == gold.keys())
    model = d.m.DevTfidfBaseline.fit([train[k] for k in keys], [gold[k] for k in keys])

    def predict(text):
        return tuple(d.m.add_source_working_conditions([text], model.predict([text]))[0])

    expected = {}
    for ds, folder, suffix, geometry in [
        ("D1", "D1_m1_runtime_predictions_v01", "canonical_nfc.txt", "D1_m1_gold_v01"),
        ("D2", "D2_candidate_v02", "d2_candidate.txt", "D2_segmentation_gold_v02"),
    ]:
        for group, doc in enumerate(docs, 1):
            geom = d.m._json(root / geometry / f"{doc}.gold_segmentation.json")
            source = d.m._source(root / folder / f"{doc}.{suffix}", geom["source_sha256"])
            masked = d.m.mask(source)
            text = masked.masked_text
            require(len(source) == len(text))
            seg = d.segment(source, text, masked.pii_spans, enable_plus_lists=True, enable_blank_line_paragraphs=True)
            eligible = {x.clause_id for x in d.masked_items_from_segmentation(seg, text)}
            graph, _ = build_clause_graph(seg.clauses, text)
            parts = {c.clause_id: text[c.start_char : c.end_char] for c in seg.clauses}
            spans = {s["gold_clause_ref"]: s for s in geom["segments"]}
            cases = (
                d.m._json(root / "D2_injection_gold_v01" / f"{doc}.injected_error_gold.json")["injections"]
                if ds == "D2"
                else d.m._json(root / "D1_m2_risk_gold_v03" / f"{doc}.risk_gold.json")["items"]
            )
            for i, x in enumerate(cases):
                row = next(r for r in rows if (r["dataset"], r["group"], r["index"]) == (ds, group, i))
                if ds == "D2":
                    require(row["locator"] == pins.digest(x["injection_id"].encode()) and row["oracle"] is None)
                key = f"{group}.{i + 1}"
                expected[ds, key] = row
                span = spans[x["clause_id"]]
                query = text[span["start_char"] : span["end_char"]]
                labels = predict(query)
                require(pins.digest(json.dumps(labels).encode()) == row["label_sha256"])
                region = x.get("insertion_span", span)
                c = d.align(seg.clauses, region["start_char"], region["end_char"])
                require(c and c.clause_id in eligible)
                context = tuple(parts[k] for k in graph.node_ids if k != c.clause_id)
                inputs[ds][key] = Input(query, labels, context)
                inputs[ds + "_runtime"][key] = Input(parts[c.clause_id], predict(parts[c.clause_id]), context)
                if ds == "D1":
                    inputs["D1_gold"][key] = Input(query, tuple(gold[x["clause_id"]]), context)
                targets[ds][key] = x["gold_citation_id"]
        targets[ds + "_runtime"] = targets[ds]
    targets["D1_gold"] = targets["D1"]
    return expected


def prepare():
    lock = a10.load()
    require(pins.baseline() == lock["algorithm"], "A10_BASELINE_DRIFT")
    require(pins.corpus_pin(d.DAY).metadata == lock["corpus"], "A10_CORPUS_DRIFT")
    require(d.DAY.isoformat() == lock["restricted"]["day"] and a.DAY.isoformat() == lock["dev50"]["day"] == lock["x25"]["day"])
    require(dev50.LOCK_SHA == lock["dev50"]["lock_sha256"], "DEV50_DRIFT")
    inputs, targets = defaultdict(dict), defaultdict(dict)
    expected = restricted(lock["restricted"], inputs, targets)
    spec, queries, _ = dev50.inputs()
    qwen = json.loads(dev50.checked(a10.ROOT / "qwen_dev50.json", lock["dev50"]["labels_sha256"]))
    require(qwen["query_sha256"] == spec["query_sha256"])
    for mode in (*dev50.LABELS, "QWEN_LOCAL"):
        roster, texts = a.roster(queries, mode)
        for q in roster:
            key = q.case_id
            labels = qwen["labels"][key] if mode == "QWEN_LOCAL" else q.labels
            inputs[mode][key] = Input(texts[key], tuple(labels))
    for mode in ("PROVIDED", "OTHER"):
        plan, texts = a.prepare("X25", mode)
        require(all(plan.dataset[key] == lock["x25"][key] for key in ("query_sha256", "reference_sha256")), "X25_DRIFT")
        name = "X25_" + mode
        inputs[name] = {q.case_id: Input(texts[q.case_id], q.labels) for q in plan.queries}
        targets[name] = plan.targets
    # Keep the code revision for diagnosis, never as a condition of comparison with A10.
    provenance = {key: plan.run[key] for key in ("git_commit", "working_tree_dirty", "source_sha256")}
    provenance["a10"] = a10.checksum()
    return lock, inputs, targets, expected, spec, provenance


def measure(engine, graph, inputs, backups=0):
    out = {}
    for name, items in inputs.items():
        day = d.DAY if name.startswith(("D1", "D2")) else a.DAY
        active = pins.corpus_pin(day).active
        group = out[name] = {}
        for key, item in items.items():
            pair = group[key] = []
            for enabled in (False, True):
                cfg = a.configure(enabled)
                cfg.GRAPH_MIN_BASELINE_BACKUPS = backups

                def retrieve():
                    text, labels = item.text, item.labels
                    if isinstance(engine, Experiment) and engine.variant.expansion:
                        text, labels = expand(text, labels, item.context, engine.variant.expansion)
                    pool, fb = a.get_candidates(engine, graph if enabled else None, text, labels, day, cfg)
                    return tuple(p.citation_id for p in pool), "GRAPH_ERROR" if fb else None

                attempts = report.measure(retrieve, warmup=1, iterations=3)
                ids = attempts[0].ids
                require(
                    len(set(ids)) == len(ids) <= 8
                    and set(ids) <= active
                    and all(not t.error_code and t.ids == ids and t.fallback_reason == attempts[0].fallback_reason for t in attempts),
                    "UNSTABLE",
                )
                pair.append(dict(ids=ids, ms=[t.ms for t in attempts], fallback=attempts[0].fallback_reason))
            require(pair[0]["ids"][:3] == pair[1]["ids"][:3])
            if pair[1]["fallback"]:
                require(pair[0]["ids"] == pair[1]["ids"])
            elif pair[0]["ids"] != pair[1]["ids"]:
                pair[1]["edges"] = inspect_edges(engine, graph, item, day, pair, cfg)
    return out


def score(out, targets, inputs, base):
    summary = {}
    for name, group in out.items():
        require(group.keys() == targets[name].keys())
        pair = summary[name] = []
        for i in (0, 1):
            samples = []
            for key, p in group.items():
                ids = p[i]["ids"]
                t = targets[name][key]
                p[i]["rank"] = ids.index(t) + 1 if t in ids else None
                samples.extend(p[i]["ms"])
            samples.sort()
            row = dict(
                n=len(group),
                p50=percentile(samples, 0.5),
                p95=percentile(samples, 0.95),
                fallback=sum(bool(p[i]["fallback"]) for p in group.values()),
            )
            for k in (5, 8):
                hits = {key for key, p in group.items() if (p[i]["rank"] or 9) <= k}
                before = {key for key, p in base[name].items() if (p[i]["rank"] or 9) <= k}
                delta = defaultdict(int)
                for key in group:
                    for label in inputs[name][key].labels:
                        delta[label] += int(key in hits) - int(key in before)
                row[str(k)] = dict(
                    hits=len(hits), recall=len(hits) / len(group), saved=sorted(hits - before), lost=sorted(before - hits), delta=delta
                )
            pair.append(row)
    return summary


def check(out, expected, lock, n2):
    for (ds, key), r in expected.items():
        for suffix, field, h in [("", "n2", "n2_sha256")] if n2 else [("", "tfidf", "pool_sha256"), ("_runtime", "runtime", "runtime_sha256")]:
            p = out[ds + suffix][key]
            require([x["rank"] for x in p] == r[field] and pins.digest(json.dumps([x["ids"] for x in p]).encode()) == r[h], "A07_DRIFT")
        if not n2 and ds == "D1":
            require([x["rank"] for x in out["D1_gold"][key]] == r["oracle"])
    if n2:
        return
    require({k: [x["rank"] for x in p] for k, p in out["QWEN_LOCAL"].items()} == lock["dev50"]["qwen_ranks"])
    for name in (*dev50.LABELS, "X25_PROVIDED", "X25_OTHER"):
        pools = {key: [(x["ids"], x["rank"]) for x in pair] for key, pair in out[name].items()}
        require(a10.pool_hash(pools) == lock["control_sha256"][name], f"POOL_DRIFT: {name}")


def inspect_edges(engine, graph, item, day, pair, cfg):
    """Replay accepted one-hop edges outside timing. Keep only edges reaching final candidates."""
    text, labels = item.text, item.labels
    if isinstance(engine, Experiment):
        text, labels = expand(text, labels, item.context, engine.variant.expansion)
    result = engine.retrieve(text, labels, as_of=day)
    audit = {}
    final = graph.expand(result.seeds, result.baseline_pool, cfg, as_of=day, query_text=text, audit=audit)
    require(tuple(x.citation_id for x in final) == pair[1]["ids"], "TRACE_DRIFT")
    scores = {p.citation_id: p.baseline_score for p in result.baseline_pool}
    seeds = list(scores)[:3]
    edges = []
    for seed in seeds:
        neighbors = sorted(
            graph.neighbors(seed, as_of=day),
            key=lambda n: (not (n.edge_type == "REFERS_TO" and n.direction == "FORWARD"), -scores.get(n.citation_id, 0), n.citation_id),
        )
        used = children = 0
        for n in neighbors:
            if used == cfg.GRAPH_MAX_NEIGHBORS_PER_SEED:
                break
            if n.citation_id in seeds:
                continue
            if n.edge_type == "PARENT_OF" and n.direction == "FORWARD":
                if children == cfg.GRAPH_MAX_CHILDREN_PER_SEED:
                    continue
                children += 1
            used += 1
            edges.append((seed, n.edge_type, n.direction, n.citation_id))
    require(len(edges) == audit["neighbors_accepted"])
    return [e for e in edges if e[-1] in pair[1]["ids"]]


def verify_controls(summary, lock, name):
    for ds in ("D1", "D2"):
        for mode, counts in lock["restricted"]["metrics"][ds].items():
            if (mode == "n2") != (name == "n2"):
                continue
            group = ds + {"oracle": "_gold", "runtime": "_runtime"}.get(mode, "")
            require([[x[k]["hits"] for x in summary[group]] for k in ("5", "8")] == counts, "A10_COUNTS")
    require(not any(x["fallback"] for pair in summary.values() for x in pair))
    if name == "baseline":
        for group, counts in {
            "AI_ASSIGNED": [[37, 36], [39, 37]],
            "QWEN_LOCAL": lock["dev50"]["qwen_hits"],
            "X25_PROVIDED": [[5, 5], [5, 5]],
        }.items():
            require([[x[k]["hits"] for x in summary[group]] for k in ("5", "8")] == counts, "A10_DEV")


def save_json(path, data):
    with path.open("x", encoding="utf8", newline="\n") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument("names", nargs="*", help="Optional variants. The two controls always run first.")
    args = parser.parse_args()
    require(set(args.names) <= GRID.keys(), "UNKNOWN_VARIANT")
    lock, inputs, targets, expected, spec, provenance = prepare()
    corpus = a.load_corpus(a.V2)
    graph = a.DataGraph(corpus)
    folder = pins.REPORTS / datetime.now().strftime(f"B_so_sanh_{len(set(args.names or GRID)) + 2}_cau_hinh_%Y%m%d_%H%M%S_%f")
    folder.mkdir(parents=True)
    print(folder.name, flush=True)
    n2 = a.BaselineRetriever(corpus, other_parent_bm25=True)
    engines = {"baseline": a.BaselineRetriever(corpus), "n2": n2}
    for name in args.names or GRID:
        engines[name] = Experiment(corpus, GRID[name], n2)
    files = [
        "scripts/a07_dev.py",
        "scripts/b_dev.py",
        "scripts/b_report.py",
        "ai_pipeline/evaluation/retrieval_benchmark/variants.py",
        "backend/app/legal/ranking.py",
        "backend/app/clause/graph_builder.py",
    ]
    sources = {k: pins.digest((pins.ROOT / k).read_bytes()) for k in files}
    save_json(folder / "manifest.json", dict(**provenance, environment=a.environment(), variants=list(engines), sources=sources))
    base = None
    for name, engine in engines.items():
        variant = GRID.get(name)
        out = measure(engine, graph, inputs, variant.backups if variant else 0)
        if base is None:
            ref = json.loads(dev50.checked(dev50.ROOT / "references.json", spec["reference_sha256"]))
            for mode in (*dev50.LABELS, "QWEN_LOCAL"):
                targets[mode] = {x["case"]: x["citation_id"] for x in ref["annotations"]}
            base = out
        summary = score(out, targets, inputs, base)
        if not variant:
            check(out, expected, lock, name == "n2")
            verify_controls(summary, lock, name)
        if name == "cached":
            require(
                all(x["ids"] == base[ds][key][i]["ids"] for ds, group in out.items() for key, p in group.items() for i, x in enumerate(p)),
                "CACHE_DRIFT",
            )
        save_json(folder / (name + ".json"), dict(summary=summary, rows=out, config=asdict(variant) if variant else name))
        print(name, [x["5"]["hits"] for x in summary["D2"]], flush=True)
    from scripts.b_report import render

    render(folder)


if __name__ == "__main__":
    run()
