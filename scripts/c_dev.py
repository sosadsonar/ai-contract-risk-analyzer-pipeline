"""Paired A10 Dev. Share identical measured encoder and cosine samples between arms."""

import json
from collections import Counter
from datetime import datetime
from time import perf_counter

import psutil

if __name__ == "__main__":
    from retrieval_env import bootstrap

    bootstrap()

from ai_pipeline.evaluation.retrieval_benchmark.hybrid import Branch, Hybrid
from ai_pipeline.evaluation.retrieval_benchmark.semantic import CONFIG
from scripts import b_dev as b
from scripts.c01_dev import diagnose
from scripts.c_build import CACHE, MODEL


def measure(branch, base, graph, inputs):
    results = {name: {} for name in ("dense", "rrf", "protected")}
    for group, items in inputs.items():
        day = b.d.DAY if group.startswith(("D1", "D2")) else b.a.DAY
        active = b.pins.corpus_pin(day).active
        for arm in results.values():
            arm[group] = {}
        for key, item in items.items():
            for iteration in range(4):
                hits, error, encode, cosine = branch.query(item.text, day)
                for name, arm in results.items():
                    engine = Hybrid(base, name, hits, error)
                    pair = arm[group].setdefault(key, [])
                    for i in (0, 1):
                        cfg = b.a.configure(bool(i))
                        cfg.GRAPH_MIN_BASELINE_BACKUPS = 2
                        start = perf_counter()
                        pool, fb = b.a.get_candidates(engine, graph if i else None, item.text, item.labels, day, cfg)
                        search = (perf_counter() - start) * 1000 + cosine
                        ids = tuple(p.citation_id for p in pool)
                        reason = error or ("GRAPH_ERROR" if fb else None)
                        b.require(len(set(ids)) == len(ids) <= 8 and set(ids) <= active)
                        if not iteration:
                            pair.append(dict(ids=ids, fallback=reason, ms=[], search=[], encode=[], cosine=[]))
                        else:
                            row = pair[i]
                            b.require(row["ids"] == ids and row["fallback"] == reason, "UNSTABLE")
                            for field, value in dict(ms=search + encode, search=search, encode=encode, cosine=cosine).items():
                                row[field].append(value)
        print(group, "done", flush=True)
    return results


def run():
    _, inputs, targets, _, spec, provenance = b.prepare()
    ref = json.loads(b.dev50.checked(b.dev50.ROOT / "references.json", spec["reference_sha256"]))
    for mode in (*b.dev50.LABELS, "QWEN_LOCAL"):
        targets[mode] = {x["case"]: x["citation_id"] for x in ref["annotations"]}
    corpus = b.a.load_corpus(b.a.V2)
    graph = b.a.DataGraph(corpus)
    base = b.Experiment(corpus, b.GRID["candidate_fast"], b.a.BaselineRetriever(corpus, other_parent_bm25=True))
    folder = b.pins.REPORTS / datetime.now().strftime("C_%Y%m%d_%H%M%S_%f")
    folder.mkdir(parents=True)
    print(folder, flush=True)
    control = b.measure(base, graph, inputs, 2)
    summary = b.score(control, targets, inputs, control)
    b.require([summary[g][1]["5"]["hits"] for g in ("D2", "D2_runtime", "D1", "AI_ASSIGNED", "QWEN_LOCAL", "X25_PROVIDED")] == [23, 19, 7, 40, 36, 5])
    b.save_json(folder / "B09.json", dict(summary=summary, rows=control, diagnosis=diagnose(corpus, inputs, targets, control)))
    branch = Branch(corpus, CACHE, MODEL)
    files = (
        "scripts/c_build.py",
        "scripts/c_dev.py",
        "scripts/b_dev.py",
        "scripts/c01_dev.py",
        "backend/app/legal/semantic.py",
        "backend/app/legal/ranking.py",
        "ai_pipeline/evaluation/retrieval_benchmark/hybrid.py",
        "ai_pipeline/evaluation/retrieval_benchmark/variants.py",
    )
    info = dict(**provenance, config=CONFIG, error=branch.error, sources={path: b.pins.digest((b.pins.ROOT / path).read_bytes()) for path in files})
    if not branch.error:
        info.update(
            load_ms=branch.load_ms,
            model_ms=branch.model_ms,
            matrix_bytes=branch.index.matrix.nbytes,
            runtime_max_tokens=max(branch.encoder.lengths([x.text for x in inputs["D2_runtime"].values()])),
        )
    print("branch", branch.error, flush=True)
    for name, out in measure(branch, base, graph, inputs).items():
        summary = b.score(out, targets, inputs, control)
        for group, rows in out.items():
            for i in (0, 1):
                reasons = Counter(pair[i]["fallback"] for pair in rows.values() if pair[i]["fallback"])
                summary[group][i].update(fallback_reasons=reasons, semantic_success=len(rows) - sum(reasons.values()))
                for field in ("encode", "cosine", "search"):
                    samples = sorted(t for pair in rows.values() for t in pair[i][field])
                    summary[group][i][field] = [b.percentile(samples, p) for p in (0.5, 0.95)]
                for key, pair in rows.items():
                    if pair[i]["fallback"] not in (None, "GRAPH_ERROR"):
                        b.require(pair[i]["ids"] == control[group][key][i]["ids"])
        b.save_json(folder / (name + ".json"), dict(summary=summary, rows=out))
        print(name, [v[1]["5"]["hits"] for v in summary.values()])
    mem = psutil.Process().memory_info()
    info.update(peak_bytes=getattr(mem, "peak_wset", mem.rss))
    b.save_json(folder / "manifest.json", info)


if __name__ == "__main__":
    run()
