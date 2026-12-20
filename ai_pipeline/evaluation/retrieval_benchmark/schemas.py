"""Generate the two standalone Draft 2020-12 contracts from shared types."""

import json
from pathlib import Path

SCHEMAS = Path(__file__).resolve().parents[3] / "evaluation/schemas"
INTERNAL = SCHEMAS / "retrieval_benchmark_v1.schema.json"
PUBLIC = SCHEMAS / "retrieval_n2_export_v1.schema.json"


def obj(**fields):
    return dict(type="object", properties=fields, required=list(fields), additionalProperties=False)


def nullable(field):
    return {"anyOf": [field, {"type": "null"}]}


def arr(item, **limits):
    return dict(type="array", items=item, **limits)


def enum(options):
    return {"enum": options.split()}


def ref(name):
    return {"$ref": "#/$defs/" + name}


def string(pattern, **kwargs):
    return dict(type="string", pattern="^" + pattern + "$", **kwargs)


id_type = string("[A-Za-z0-9_][A-Za-z0-9_đ.:+-]{0,159}")
ids = arr(ref("ID"), uniqueItems=True)
digest = string("[0-9a-fA-F]{64}", maxLength=64)
commit = string("[0-9a-fA-F]{40}", maxLength=40)
uuid = string("[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", format="uuid")
day = string("[0-9]{4}-[0-9]{2}-[0-9]{2}", format="date")
timestamp = string(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?Z", format="date-time"
)
count = dict(type="integer", minimum=0)
positive = dict(type="integer", minimum=1)
number = dict(type="number")
ms = dict(number, minimum=0)
rate = dict(ms, maximum=1)
boolean = dict(type="boolean")
code = nullable(ref("ID"))
mode = enum("PROVIDED AI_ASSIGNED OTHER TFIDF PREDICTED ORACLE")
version = {"const": "1.0.0"}
run = obj(
    run_id=uuid,
    timestamp_utc=timestamp,
    milestone=enum("A B C F"),
    experiment_id=ref("ID"),
    git_commit=commit,
    working_tree_dirty=boolean,
    source_sha256=digest,
    analysis_date=day,
    baseline_run_id=nullable(uuid),
    acceptance_eligible=boolean,
)
dataset = obj(
    name=ref("ID"),
    split=ref("ID"),
    query_sha256=digest,
    reference_sha256=nullable(digest),
    reference_type=enum("NONE PROVISIONAL_DEV VERIFIED_DEV LOCKED_GOLD"),
    review_status=ref("ID"),
    case_count=positive,
    source_group_count=nullable(count),
    label_mode=mode,
    segmentation_mode=ref("ID"),
    model_id=code,
    prompt_sha256=nullable(digest),
    role=code,
)
corpus = obj(
    version=ref("ID"),
    graph_version=ref("ID"),
    release_status=enum("APPROVED DRAFT"),
    provision_count=count,
    active_provision_count=count,
    edge_count=count,
    manifest_sha256=digest,
    provisions_sha256=digest,
    label_map_sha256=digest,
    edges_sha256=digest,
)
graph = obj(
    modes={"const": ["OFF", "ON"]},
    hops={"const": 1},
    max_neighbors_per_seed=positive,
    max_children_per_seed=positive,
    min_baseline_backups=count,
    stem_unfold={"const": False},
    unfold_guides={"const": False},
)
algorithm = obj(
    name=ref("ID"),
    version=ref("ID"),
    config_sha256=digest,
    label_weight=nullable(rate),
    bm25_weight=nullable(rate),
    seed_k={"const": 3},
    final_k={"const": 8},
    query_expansion=boolean,
    expansion_policy_id=code,
    graph=graph,
    rrf=nullable(obj(k=dict(number, exclusiveMinimum=0), branch_k=positive, normalization=ref("ID"))),
    embedding=nullable(
        obj(
            model_id=ref("ID"),
            revision=ref("ID"),
            dimensions=positive,
            index_sha256=digest,
            weight=nullable(rate),
        )
    ),
    reranker=nullable(obj(model_id=ref("ID"), revision=ref("ID"), top_n=positive)),
)
environment = obj(
    machine_id=ref("ID"),
    os=ref("ID"),
    python_version=ref("ID"),
    dependencies_sha256=digest,
    device=ref("ID"),
    warmup_iterations=count,
    measured_iterations=positive,
    timing_scope={"const": "RETRIEVAL"},
)
diagnostics = obj(
    bm25_rank=nullable(positive),
    baseline_rank=nullable(positive),
    label_score=nullable(number),
    bm25_normalized=nullable(rate),
    seed_ids=dict(ids, maxItems=3),
    baseline_ids=dict(ids, maxItems=8),
    graph_before_postprocess_ids=ids,
    edges=arr(obj(from_id=ref("ID"), to_id=ref("ID"), type=ref("ID"), direction=ref("ID"))),
    failure_stage=code,
    trace_status=enum("COMPLETE PARTIAL UNAVAILABLE"),
)
stats = dict(
    total_cases=positive,
    fallback_count=count,
    fallback_rate=rate,
    error_count=count,
    **{f"latency_{key}_ms": nullable(ms) for key in ("mean", "p50", "p95", "max")},
)
quality = dict(
    scored_cases=count,
    hits_at_5=count,
    hits_at_8=count,
    recall_at_5=rate,
    recall_at_8=rate,
    mrr_at_8=rate,
)
summary = obj(
    **stats,
    scored_cases=count,
    evaluation_coverage=rate,
    total_runtime_ms=ms,
    **{f"hits_at_{k}": nullable(count) for k in (1, 3, 5, 8)},
    **{f"recall_at_{k}": nullable(rate) for k in (1, 3, 5, 8)},
    mrr_at_8=nullable(rate),
    recall_at_5_ci95=nullable(
        obj(low=rate, high=rate, clusters=positive, iterations={"const": 1000}, seed={"const": 0})
    ),
    quality_unavailable_reason=code,
    ci_unavailable_reason=code,
)
resources = obj(
    peak_memory_mb=nullable(ms),
    index_size_bytes=nullable(count),
    cold_start_ms=nullable(ms),
    index_build_ms=nullable(ms),
    cost_usd=nullable(ms),
    **{
        key: nullable(obj(p50=ms, p95=ms))
        for key in ("embedding_latency_ms", "cosine_latency_ms", "reranking_latency_ms", "end_to_end_ms")
    },
)
comparison = obj(
    delta_recall_at_5=nullable(number),
    delta_recall_at_8=nullable(number),
    delta_mrr_at_8=nullable(number),
    delta_latency_p95_ms=nullable(number),
    gained_case_ids=nullable(ids),
    lost_case_ids=nullable(ids),
    improved_rank_case_ids=nullable(ids),
    degraded_rank_case_ids=nullable(ids),
    added_candidate_count=count,
    removed_candidate_count=count,
    comparison_valid=boolean,
)
validation = obj(
    status=enum("PASS PARTIAL INVALID"),
    paired_cases=count,
    unmatched_case_ids=ids,
    duplicate_case_ids=ids,
    invalid_case_ids=ids,
    reason_codes=ids,
    privacy_passed=boolean,
)


def contract(public):
    result = dict(
        ranked_citation_ids=dict(ids, maxItems=8),
        fallback=boolean,
        fallback_reason=code,
        error_code=code,
        latency_ms=nullable(ms),
    )
    case = dict(case_id=ref("ID"))
    if not public:
        result.update(
            reference_rank=nullable(dict(positive, maximum=8)),
            hit_at_5=nullable(boolean),
            hit_at_8=nullable(boolean),
            latency_samples_ms=arr(ms),
        )
        case.update(
            source_group_id=code,
            label_source=ref("ID"),
            labels=ids,
            reference=nullable(obj(citation_id=ref("ID"), in_corpus=boolean, is_effective=boolean)),
            diagnostics=diagnostics,
        )
    for key, enabled in (("graph_off", False), ("graph_on", True)):
        case[key] = obj(graph_enabled={"const": enabled}, **result)
    common = dict(
        schema_version=version, corpus=corpus, algorithm=algorithm, cases=arr(obj(**case), minItems=1)
    )
    pair = dict(graph_off=ref("Summary"), graph_on=ref("Summary"))
    if public:
        root = obj(
            **common,
            run_id=uuid,
            experiment_id=ref("ID"),
            analysis_date=day,
            git_commit=commit,
            source_sha256=digest,
            dataset_name=ref("ID"),
            query_sha256=digest,
            label_mode=mode,
            warmup_iterations=count,
            measured_iterations=positive,
            metrics=obj(**pair),
            comparison_valid=boolean,
        )
    else:
        root = obj(
            **common,
            run=run,
            dataset=dataset,
            environment=environment,
            metrics=obj(**pair, by_label=arr(obj(label=ref("ID"), **pair)), resources=resources),
            graph_comparison=comparison,
            validation=validation,
        )
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$defs": {
            "ID": id_type,
            "Summary": obj(**stats, quality=nullable(obj(**quality))) if public else summary,
        },
        **root,
    }


if __name__ == "__main__":
    for path in (INTERNAL, PUBLIC):
        path.write_text(json.dumps(contract(path == PUBLIC), indent=2) + "\n", encoding="utf8")
