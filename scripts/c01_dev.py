"""Diagnose the unchanged B ranking before graph truncation."""

if __name__ == "__main__":
    from retrieval_env import bootstrap

    bootstrap()

from ai_pipeline.evaluation.retrieval_benchmark.variants import Variant
from scripts import b_dev as b


def diagnose(corpus, inputs, targets, base):
    n2 = b.a.BaselineRetriever(corpus, other_parent_bm25=True, final_k=50)
    wide = b.Experiment(corpus, b.GRID["candidate_fast"], n2)
    lex = b.Experiment(corpus, Variant(weight=0, title=True, precompute=True))
    wide.final_k = lex.final_k = 50
    result = {}
    for group in ("D2", "D2_runtime"):
        rows = {}
        for key, item in inputs[group].items():
            target = targets[group][key]

            def rank(engine):
                pool = engine.retrieve(item.text, item.labels, as_of=b.d.DAY).baseline_pool
                return next((p.rank for p in pool if p.citation_id == target and p.baseline_score > 0), None)

            rows[key] = dict(
                wide=rank(wide),
                lexical=rank(lex),
                active=wide.has_active(target, b.d.DAY),
                mapped=any(corpus.label_map.get(label, {}).get(target, 0) > 0 for label in item.labels),
                changed=item.text != inputs["D2"][key].text,
                labels_changed=item.labels != inputs["D2"][key].labels,
                off=base[group][key][0]["rank"],
                on=base[group][key][1]["rank"],
            )
        result[group] = rows
        print(group, [sum((r["wide"] or 99) <= k for r in rows.values()) for k in (5, 8, 15, 20, 50)])
    return result


if __name__ == "__main__":
    _, inputs, targets, *_ = b.prepare()
    corpus = b.a.load_corpus(b.a.V2)
    engine = b.Experiment(corpus, b.GRID["candidate_fast"], b.a.BaselineRetriever(corpus, other_parent_bm25=True))
    subset = {g: inputs[g] for g in ("D2", "D2_runtime")}
    out = b.measure(engine, b.a.DataGraph(corpus), subset, 2)
    b.score(out, targets, inputs, out)
    diagnose(corpus, inputs, targets, out)
