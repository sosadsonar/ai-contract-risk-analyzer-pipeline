"""A00 paired summaries. The caller supplies every locked row, including misses."""

from statistics import median

from ai_pipeline.evaluation.metrics.retrieval import RetrievalCase, evaluate_retrieval

MODES = ("graph_off", "graph_on")


def score(case, mode):
    result = case[mode]
    ref = case["reference"]
    ids = result["ranked_citation_ids"]
    rank = None
    if ref and not result["error_code"] and ref["citation_id"] in ids:
        rank = ids.index(ref["citation_id"]) + 1
    samples = result["latency_samples_ms"]
    return dict(
        reference_rank=rank,
        hit_at_5=None if not ref else (rank or 9) <= 5,
        hit_at_8=None if not ref else rank is not None,
        latency_ms=median(samples) if samples else None,
    )


def percentile(values, p):
    position = (len(values) - 1) * p
    lower = int(position)
    weight = position - lower
    return values[lower] * (1 - weight) + values[min(lower + 1, len(values) - 1)] * weight


def summarize(rows, independent):
    scored = [row for row in rows if row["reference"]]
    groups = {row["source_group_id"] for row in scored}
    reason = None
    if not scored:
        reason = "NO_REFERENCE"
    elif None in groups:
        reason = "MISSING_GROUP"
    elif len(groups) < 2:
        reason = "ONE_CLUSTER"
    elif not independent:
        reason = "INDEPENDENCE_UNCONFIRMED"

    def candidates(row, mode):
        return [] if row[mode]["error_code"] else row[mode]["ranked_citation_ids"]

    m8 = (
        evaluate_retrieval(
            [
                RetrievalCase(
                    row["case_id"],
                    row["reference"]["citation_id"],
                    candidates(row, MODES[0]),
                    candidates(row, MODES[1]),
                    None if reason else row["source_group_id"],
                )
                for row in scored
            ],
            final_k=8,
        )
        if scored
        else None
    )
    pair = {}
    n, s = len(rows), len(scored)
    for mode in MODES:
        results = [row[mode] for row in rows]
        ranks = [row[mode]["reference_rank"] for row in scored]
        ci = None
        if m8:
            summary = getattr(m8, mode)
            if not reason:
                ci = dict(
                    low=summary.ci95_low,
                    high=summary.ci95_high,
                    clusters=m8.bootstrap_cluster_count,
                    iterations=m8.bootstrap_iterations,
                    seed=0,
                )
        samples = sorted(t for result in results for t in result["latency_samples_ms"])
        total = sum(samples)
        fallback = sum(result["fallback"] for result in results)
        pair[mode] = out = dict(
            total_cases=n,
            scored_cases=s,
            evaluation_coverage=s / n,
            quality_unavailable_reason=None if s else "NO_REFERENCE",
            ci_unavailable_reason=reason,
            recall_at_5_ci95=ci,
            mrr_at_8=sum(1 / r for r in ranks if r) / s if s else None,
            latency_mean_ms=total / len(samples) if samples else None,
            latency_p50_ms=percentile(samples, 0.5) if samples else None,
            latency_p95_ms=percentile(samples, 0.95) if samples else None,
            latency_max_ms=max(samples, default=None),
            total_runtime_ms=total,
            fallback_count=fallback,
            fallback_rate=fallback / n,
            error_count=sum(result["error_code"] is not None for result in results),
        )
        for k in (1, 3, 5, 8):
            hits = summary.hits if k == 5 and m8 else sum((r or 9) <= k for r in ranks)
            out[f"hits_at_{k}"] = hits if s else None
            out[f"recall_at_{k}"] = hits / s if s else None
    return pair


def aggregate(rows, independent, valid, resources):
    metrics = summarize(rows, independent)
    labels = sorted({label for row in rows for label in row["labels"]})
    metrics["by_label"] = [
        dict(label=label, **summarize([r for r in rows if label in r["labels"]], independent))
        for label in labels
    ]
    metrics["resources"] = resources
    comparison = dict(comparison_valid=valid, added_candidate_count=0, removed_candidate_count=0)
    for key in ("recall_at_5", "recall_at_8", "mrr_at_8", "latency_p95_ms"):
        off, on = (metrics[m][key] for m in MODES)
        comparison["delta_" + key] = None if None in (off, on) else on - off
    changes = {key + "_case_ids": [] for key in ("gained", "lost", "improved_rank", "degraded_rank")}
    for row in rows:
        off, on = (row[m] for m in MODES)
        a, b = (set(result["ranked_citation_ids"]) for result in (off, on))
        comparison["added_candidate_count"] += len(b - a)
        comparison["removed_candidate_count"] += len(a - b)
        r, t = (result["reference_rank"] or 9 for result in (off, on))
        if r != t:
            changes["improved_rank_case_ids" if t < r else "degraded_rank_case_ids"].append(
                row["case_id"]
            )
        if (r <= 5) != (t <= 5):
            changes["gained_case_ids" if t <= 5 else "lost_case_ids"].append(row["case_id"])
    comparison.update(
        {key: ids if metrics["graph_off"]["scored_cases"] else None for key, ids in changes.items()}
    )
    return metrics, comparison
