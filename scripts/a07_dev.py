"""Internal A07–A09. Read the pinned N2 Dev package without modifying it."""

import csv
import json
import os
import sys
import unicodedata
from datetime import date
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from uuid import uuid4

if __name__ == "__main__":
    if __package__:
        from scripts.retrieval_env import bootstrap
    else:
        from retrieval_env import bootstrap
    bootstrap()

from app.ai.clause_adapter import masked_items_from_segmentation
from app.clause.segmenter import segment

from ai_pipeline.evaluation.retrieval_benchmark import a10, pins
from ai_pipeline.evaluation.retrieval_benchmark.milestone_a import configure
from ai_pipeline.evaluation.retrieval_benchmark.report import require
from scripts import measure_m8_dev as m
from scripts.retrieval_env import setting


def find_package():
    override = os.environ.get("CRA_M8_DEV_PACKAGE") or setting(pins.ROOT, "CRA_M8_DEV_PACKAGE")
    if override:
        return pins.ROOT / Path(override).expanduser()
    if (pins.ROOT / "hand-off").is_dir():
        return pins.ROOT / "hand-off"
    packages = [p.parents[2] for p in (pins.ROOT / "temp").glob("*/data/processed/clauses_v06.csv")]
    return packages[0] if len(packages) == 1 else None


PACKAGE = find_package()
N2 = Path("other_backend/app/legal/baseline_retriever.py")
DAY = date(2026, 11, 12)
V2 = pins.ROOT / "data/legal_corpus_v2_draft"


def package_hash():
    if PACKAGE is None or not PACKAGE.is_dir():
        raise FileNotFoundError("Set CRA_M8_DEV_PACKAGE in .env to the directory containing data/ and other_backend/")
    files = {p.relative_to(PACKAGE).as_posix(): pins.digest(p.read_bytes()) for p in m.input_paths(PACKAGE)}
    return pins.digest(json.dumps(files, sort_keys=True, separators=(",", ":")).encode())


def verify():
    expected = a10.load()["restricted"]["package_sha256"]
    require(package_hash() == expected, "PACKAGE_DRIFT")
    return expected


def receipt_bytes(data):
    return (json.dumps(data, indent=2) + "\n").encode()


def other(corpus):
    # Only the reviewed retrieval module, never run the archive entry points.
    path = PACKAGE / N2
    require(pins.digest(path.read_bytes()) == "33165ee04615d493c1c2cfbc5ad29406bff028cd0a91f5a21c49c72884dd6795", "N2_DRIFT")
    spec = spec_from_file_location("n2_dev_other", path)
    mod = module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod.BaselineRetriever(corpus), mod.BaselineRetriever(corpus, other_parent_bm25=True)


def ranks(engine, graph, text, labels, target, active):
    pair = []
    lists = []
    for enabled in (False, True):
        pool, fallback = m.get_candidates(engine, graph if enabled else None, text, labels, DAY, configure(enabled))
        ids = [p.citation_id for p in pool]
        require(not fallback and len(set(ids)) == len(ids) <= 8 and set(ids) <= active, "BAD_POOL")
        lists.append(ids)
        pair.append(ids.index(target) + 1 if target in ids else None)
    return pair, pins.digest(json.dumps(lists).encode())


def align(clauses, start, end):
    # Unique greatest overlap, with no credit for ties or missing matches.
    overlaps = [(max(0, min(end, c.end_char) - max(start, c.start_char)), c) for c in clauses]
    best = max((n for n, _ in overlaps), default=0)
    matches = [c for n, c in overlaps if n == best and n]
    return matches[0] if len(matches) == 1 else None


def run():
    return measure(verify())


def measure(package):
    historical = m.evaluate(PACKAGE, V2)
    require(historical["graph_fallback_count"] == 0 and not historical["held_out_used"])
    details = {row["case_id"]: row for row in historical["dev_case_details"]}
    require(len(details) == 74)
    root = PACKAGE / "data/intake/restricted"
    corpus = m.load_corpus(V2)
    active = pins.corpus_pin(DAY).active
    engine, (neutral, alt), graph = m.BaselineRetriever(corpus), other(corpus), m.DataGraph(corpus)
    docs = [f"HDLD00{i}" for i in range(1, 5)]
    with (PACKAGE / "data/processed/clauses_v06.csv").open(encoding="utf-8-sig", newline="") as stream:
        training = {x["clause_id"]: x["clause_text"] for x in csv.DictReader(stream)}
    gold = {
        x["clause_id"]: x["labels"] for doc in docs for x in m._json(root / "D1_clause_label_gold_v01" / f"{doc}.gold_clause_labels.json")["items"]
    }
    keys = sorted(training)
    model = m.DevTfidfBaseline.fit([training[k] for k in keys], [gold[k] for k in keys])
    rows = []
    seen = set()
    counts = {}
    for ds, folder, suffix, geometry in [
        ("D1", "D1_m1_runtime_predictions_v01", "canonical_nfc.txt", "D1_m1_gold_v01"),
        ("D2", "D2_candidate_v02", "d2_candidate.txt", "D2_segmentation_gold_v02"),
    ]:
        d2 = ds == "D2"
        for num, doc in enumerate(docs):
            geom = m._json(root / geometry / f"{doc}.gold_segmentation.json")
            source = m._source(root / folder / f"{doc}.{suffix}", geom["source_sha256"])
            masked = m.mask(source)
            require(len(source) == len(masked.masked_text) and unicodedata.is_normalized("NFC", source), "MASK")
            seg = segment(source, masked.masked_text, masked.pii_spans, enable_plus_lists=True, enable_blank_line_paragraphs=True)
            eligible = {x.clause_id for x in masked_items_from_segmentation(seg, masked.masked_text)}
            clauses = seg.clauses
            spans = {s["gold_clause_ref"]: (s["start_char"], s["end_char"]) for s in geom["segments"]}
            require(len(spans) == len(geom["segments"]) and all(0 <= a < b <= len(source) for a, b in spans.values()), "SPANS")
            counts[f"{ds}_{num + 1}"] = [len(spans), len(clauses)]
            if d2:
                cases = m._json(root / "D2_injection_gold_v01" / f"{doc}.injected_error_gold.json")["injections"]
                require(len(cases) == [8, 8, 7, 7][num])
            else:
                cases = m._json(root / "D1_m2_risk_gold_v03" / f"{doc}.risk_gold.json")["items"]
            for idx, x in enumerate(cases):
                target = x["gold_citation_id"]
                start, end = spans[x["clause_id"]]
                text = masked.masked_text[start:end]
                key = f"{ds}:{doc}:{idx * (2 if d2 else 1)}"
                h = details[key]
                require(h["gold_citation_id"] == target and h["gold_clause_ref"] == x["clause_id"])
                if d2:
                    require(len({y["reviewer_id"] for y in x["verification"] if y["decision"] == "VERIFIED"}) >= 2, "REVIEWS")
                    require(x["injection_id"] not in seen, "DUPLICATE")
                    seen.add(x["injection_id"])
                    twin = details[f"{ds}:{doc}:{2 * idx + 1}"]
                    require(all(twin[k] == v for k, v in h.items() if k != "case_id"), "PAIR")
                    ins = x["insertion_span"]
                    lo, hi = ins["start_char"], ins["end_char"]
                    require(0 <= lo < hi <= len(source) and max(start, lo) < min(end, hi), "INSERT")
                else:
                    lo, hi = start, end
                labels = h["predicted_clause_labels"]
                tf, pool_hash = ranks(engine, graph, text, labels, target, active)
                require(tf == [h["primary_off_rank"], h["primary_on_rank"]], "REPLAY")
                require((tf, pool_hash) == ranks(neutral, graph, text, labels, target, active), "N2_CONTROL")
                match = align(clauses, lo, hi)
                actual = [None, None]
                runtime_hash = None
                if match and match.clause_id in eligible:
                    t = masked.masked_text[match.start_char : match.end_char]
                    predicted = m.add_source_working_conditions([t], model.predict([t]))[0]
                    actual, runtime_hash = ranks(engine, graph, t, predicted, target, active)
                alternate, alt_hash = ranks(alt, graph, text, labels, target, active)
                rows.append(
                    dict(
                        dataset=ds,
                        locator=pins.digest(x["injection_id"].encode()) if d2 else None,
                        group=num + 1,
                        index=idx,
                        active=target in active,
                        other=labels[0] == "OTHER",
                        mapped=h["gold_label_weight"] > 0,
                        aligned=match is not None,
                        eligible=bool(match and match.clause_id in eligible),
                        exact=bool(match and (start, end) == (match.start_char, match.end_char)),
                        tfidf=tf,
                        n2=alternate,
                        pool_sha256=pool_hash,
                        n2_sha256=alt_hash,
                        runtime_sha256=runtime_hash,
                        label_sha256=pins.digest(json.dumps(labels).encode()),
                        runtime=actual,
                        oracle=None if d2 else [h["oracle_off_rank"], h["oracle_on_rank"]],
                    )
                )
    require(len(seen) == 30 and len(rows) == 44 and sum(v[0] for k, v in counts.items() if k.startswith("D2")) == 250)
    return dict(
        historical_hits=[historical[k]["hits"] for k in ("graph_off", "graph_on")],
        package=package,
        corpus=pins.corpus_pin(DAY).metadata,
        segments=counts,
        rows=rows,
    )


if __name__ == "__main__":
    data = run()
    dest = pins.REPORTS / f"A07_{uuid4().hex}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("xb") as stream:
        stream.write(receipt_bytes(data))
    print(dest.name)
