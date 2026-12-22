"""Offline Dev ablations. Requires a matching A07 receipt, encoder and archived CPU pools."""

import json
from dataclasses import replace

from app.legal.ranking import CANDIDATE_FAST, Hybrid, RankedRetriever
from app.legal.semantic import Encoder, Index

from scripts import b_dev as b
from scripts.c_build import CACHE, MODEL

V3 = b.pins.ROOT / ".local/n2/N2_To_Tu_Exact5_20261219/corpus_DRAFT"
V3_CACHE = b.pins.REPORTS / "compare_372/v3_368.sqlite3"

GROUPS = ("D1", "D1_runtime", "D2", "D2_runtime")


def retrieve(base, graph, cfg, query, labels, hits):
    engine = Hybrid(base, "protected", hits, None)
    outputs = []
    for active in (None, graph):
        pool, fallback = b.a.get_candidates(engine, active, query, labels, b.d.DAY, cfg)
        ids = [p.citation_id for p in pool]
        b.require(not fallback and len(set(ids)) == len(ids) == 8, "pool")
        outputs.append(ids)
    return outputs


def measure(corpus, index, encoder, inputs, targets, reference, delivery, version):
    from app.pipeline import _dev_retrieval_query

    cfg = b.a.configure(True)
    cfg.APP_ENV = "dev"
    cfg.DEV_LLM_PROVIDER = "gemini"
    cfg.GRAPH_MIN_BASELINE_BACKUPS = 2
    graph = b.a.DataGraph(corpus, allow_draft=True)
    n2 = b.a.BaselineRetriever(corpus, other_parent_bm25=True, allow_draft=True)
    base = RankedRetriever(corpus, CANDIDATE_FAST, n2, allow_draft=True)
    plain = RankedRetriever(corpus, replace(CANDIDATE_FAST, title=False), n2, allow_draft=True)
    output = {}
    for g in GROUPS:
        records = []
        for key, item in inputs[g].items():
            q, labels = item.text, list(item.labels)
            hits = index.search(encoder.encode([q])[0], b.d.DAY)
            pools = {"base": retrieve(base, graph, cfg, q, labels, hits), "no_title": retrieve(plain, graph, cfg, q, labels, hits)}
            expanded, extra, _ = _dev_retrieval_query(cfg, q, labels.copy())
            new_hits = hits if expanded == q else index.search(encoder.encode([expanded])[0], b.d.DAY)
            pools["expanded"] = retrieve(base, graph, cfg, expanded, extra, new_hits)
            cfg.GRAPH_MIN_BASELINE_BACKUPS = 3
            pools["backup3"] = retrieve(base, graph, cfg, q, labels, hits)
            cfg.GRAPH_MIN_BASELINE_BACKUPS = 2
            expected = reference[g][key]
            if version == "V2":
                expected = [v["ids"] for v in expected]
            b.require(pools["base"] == expected, version + " archive drift")
            target = targets[g][key]
            pair = delivery[g, key]
            ranks = {k: [ids.index(target) + 1 if target in ids else None for ids in v] for k, v in pools.items()}
            b.require(ranks["base"][1] == pair[version.lower() + "_graph_on_rank"], "delivery drift")
            if version in pair:
                b.require(pair["gold_citation_id"] == target and [pair[version][x] for x in ("graph_off", "graph_on")] == expected, "detail drift")
            records.append(ranks)
        output[g] = {}
        for arm in records[0]:
            output[g][arm] = []
            for i in (0, 1):
                row = {}
                for k in (5, 8):
                    old = {j for j, r in enumerate(records) if (r["base"][i] or 9) <= k}
                    new = {j for j, r in enumerate(records) if (r[arm][i] or 9) <= k}
                    row[k] = [len(new), len(new - old), len(old - new)]
                output[g][arm].append(row)
    return output


def run(path, prepared):
    _, inputs, targets, *_ = prepared
    data = json.loads(path.read_bytes())
    pairs = {(r["dataset"], r["case_id"]): r for r in data["graph_on_ranks"]}
    b.require(len(pairs) == len(data["graph_on_ranks"]) == 88 and len(data["regressions"]) == 21, "coverage")
    seen = set()
    for r in data["regressions"]:
        row = pairs[r["dataset"], r["case_id"]]
        seen.add((r["dataset"], r["case_id"]))
        b.require(all(row[k] == r[k] for k in row) and (r["v2_graph_on_rank"] or 9) < (r["v3_graph_on_rank"] or 9), "order")
        row.update(r)
    b.require(len(seen) == 21, "duplicate detail")
    b.require(sum((r["v2_graph_on_rank"] or 9) < (r["v3_graph_on_rank"] or 9) for r in pairs.values()) == 21, "declines")
    encoder = Encoder(MODEL, cuda=False)
    report = {}
    for ver, folder, cache, ref in [
        ("V2", b.a.V2, CACHE, "C_20261220_164340_359442/protected.json"),
        ("V3", V3, V3_CACHE, "C_batch_v3_CPUExecutionProvider_20261220_165830_020446/batch_1.json"),
    ]:
        corpus = b.a.load_corpus(folder, allow_draft=True)
        report_file = b.pins.REPORTS / ref
        reference = json.loads(report_file.read_bytes())["rows"]
        if ver == "V3":
            manifest = json.loads(report_file.with_name("manifest.json").read_bytes())
            b.require(b.pins.digest(cache.read_bytes()) == manifest["cache_sha256"], "cache")
            b.require(b.pins.digest((folder / "manifest.yaml").read_bytes()) == manifest["corpus"]["manifest_sha256"], "manifest")
            old = b.pins.REPORTS / "C_20261220_164340_359442/protected.json"
            b.require(b.pins.digest(old.read_bytes()) == manifest["reference_sha256"], "reference")
        report[ver] = measure(corpus, Index(cache, corpus), encoder, inputs, targets, reference, pairs, ver)
    return report
