"""Build after ranking, validate against independent pins, then project by allowlist."""

import json
import re
from copy import deepcopy
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from time import perf_counter_ns

from jsonschema import Draft202012Validator, FormatChecker

from . import schemas
from .metrics import MODES, aggregate, score
from .pins import REPORTS, Plan, config_hash

ERRORS = {"RETRIEVAL_ERROR", "TIMEOUT", "MISSING_RESULT", "UNSTABLE_RANK"}
FALLBACKS = {"GRAPH_ERROR", "TIMEOUT", "EMBEDDING_ERROR", "RERANKER_ERROR"}
PUBLIC_RESULT = (
    "graph_enabled",
    "ranked_citation_ids",
    "fallback",
    "fallback_reason",
    "error_code",
    "latency_ms",
)


def require(condition, code="INVALID_REPORT"):
    if not condition:
        raise ValueError(code)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "DUPLICATE_KEY")
    return result


def read(path):
    try:
        return json.loads(Path(path).read_bytes(), object_pairs_hook=unique)
    except (ValueError, OSError, RecursionError):
        raise ValueError("INVALID_FILE") from None


def check_schema(data, public=False):
    schema = read(schemas.PUBLIC if public else schemas.INTERNAL)
    try:
        json.dumps(data, allow_nan=False)
        require(Draft202012Validator(schema, format_checker=FormatChecker()).is_valid(data))
        if not public:
            datetime.fromisoformat(data["run"]["timestamp_utc"][:-1])
    except (TypeError, ValueError, OverflowError, RecursionError):
        raise ValueError("SCHEMA_ERROR") from None


@dataclass(frozen=True)
class Attempt:
    ids: tuple[str, ...]
    ms: float | None
    fallback_reason: str | None = None
    error_code: str | None = None


def measure(retrieve, *, warmup, iterations):
    """Callback returns (final ID tuple, fallback code). Bind query and mode only."""
    require(warmup >= 0 and iterations > 0, "BAD_BUDGET")
    attempts = []
    for i in range(-warmup, iterations):
        start = perf_counter_ns()
        try:
            ids, fallback = retrieve()
            elapsed = perf_counter_ns() - start
            attempt = Attempt(tuple(ids), elapsed / 1e6, fallback)
        except Exception as exc:
            code = "TIMEOUT" if isinstance(exc, TimeoutError) else "RETRIEVAL_ERROR"
            attempt = Attempt((), (perf_counter_ns() - start) / 1e6, error_code=code)
        if i >= 0:
            attempts.append(attempt)
    return attempts


def collapse(attempts, enabled, plan):
    if not attempts:
        attempts = [Attempt((), None, error_code="MISSING_RESULT")]
    for a in attempts:
        require(
            a.error_code in ERRORS | {None} and a.fallback_reason in FALLBACKS | {None}, "UNKNOWN_CODE"
        )
        require(
            len(a.ids) <= 8 and len(set(a.ids)) == len(a.ids) and set(a.ids) <= plan.corpus.active,
            "BAD_CANDIDATES",
        )
    require(len(attempts) <= plan.environment["measured_iterations"], "BAD_BUDGET")
    error = next((a.error_code for a in attempts if a.error_code), None)
    if any(a.ids != attempts[0].ids for a in attempts):
        error = "UNSTABLE_RANK"
    reason = next((a.fallback_reason for a in attempts if a.fallback_reason), None)
    return dict(
        graph_enabled=enabled,
        ranked_citation_ids=list(attempts[0].ids),
        fallback=bool(reason),
        fallback_reason=reason,
        error_code=error,
        latency_samples_ms=[a.ms for a in attempts if a.ms is not None],
    )


def unavailable():
    return dict(
        bm25_rank=None,
        baseline_rank=None,
        label_score=None,
        bm25_normalized=None,
        seed_ids=[],
        baseline_ids=[],
        graph_before_postprocess_ids=[],
        edges=[],
        failure_stage=None,
        trace_status="UNAVAILABLE",
    )


def metadata(plan):
    run, ds, alg = plan.run, plan.dataset, plan.algorithm
    keys = [q.case_id for q in plan.queries]
    require(
        keys and len(set(keys)) == len(keys) == ds["case_count"] and plan.targets.keys() <= set(keys),
        "BAD_ROSTER",
    )
    groups = {q.source_group_id for q in plan.queries}
    if ds["source_group_count"] is not None:
        require(None not in groups and len(groups) == ds["source_group_count"], "BAD_GROUPS")
    require((ds["reference_type"] == "NONE") == (ds["reference_sha256"] is None), "BAD_REFERENCE")
    require(not plan.targets or ds["reference_type"] != "NONE", "BAD_REFERENCE")
    require(date.fromisoformat(run["analysis_date"]) == plan.corpus.as_of, "DATE_MISMATCH")
    require(
        not run["acceptance_eligible"]
        or (
            ds["reference_type"] == "LOCKED_GOLD"
            and ds["split"] == "T2"
            and ds["label_mode"] == "PREDICTED"
            and plan.corpus.metadata["release_status"] == "APPROVED"
            and run["milestone"] == "F"
        ),
        "INELIGIBLE",
    )
    require(re.fullmatch(r"[A-Za-z0-9_-]+", run["experiment_id"]), "BAD_EXPERIMENT")
    require(config_hash(alg) == alg["config_sha256"], "CONFIG_MISMATCH")
    if alg["name"] == "BASELINE":
        require(
            all(alg[k] is None for k in ("rrf", "embedding", "reranker"))
            and None not in (alg["label_weight"], alg["bm25_weight"])
            and alg["label_weight"] + alg["bm25_weight"] == 1,
            "BAD_WEIGHTS",
        )
    require(alg["query_expansion"] == (alg["expansion_policy_id"] is not None), "BAD_EXPANSION")
    if plan.n2_27:
        by_id = {q.case_id: q.source_group_id for q in plan.queries}
        require(
            plan.doc_pair
            and len(set(plan.doc_pair)) == 2
            and by_id.get(plan.doc_pair[0]) is not None
            and by_id[plan.doc_pair[0]] == by_id.get(plan.doc_pair[1]),
            "BAD_DOC_PAIR",
        )
        require(
            len(keys) == 27
            and ds["reference_type"] == "NONE"
            and not alg["query_expansion"]
            and run["analysis_date"] == "2026-12-08"
            and ds["label_mode"] in ("PROVIDED", "OTHER"),
            "BAD_N2",
        )
    fields = [
        plan.corpus.metadata["version"],
        plan.corpus.metadata["graph_version"],
        run["experiment_id"],
        ds["name"],
        ds["split"],
        ds["review_status"],
        ds["segmentation_mode"],
        ds["model_id"],
        ds["role"],
        alg["name"],
        alg["version"],
        alg["expansion_policy_id"],
        *(plan.environment[k] for k in ("machine_id", "os", "device", "python_version")),
    ]
    for branch in ("rrf", "embedding", "reranker"):
        if alg[branch]:
            fields.extend(alg[branch].get(k) for k in ("normalization", "model_id", "revision"))
    for q in plan.queries:
        fields.extend([q.case_id, q.source_group_id, q.label_source, *q.labels])
        if ds["label_mode"] == "OTHER":
            require(q.labels == ("OTHER",), "BAD_LABEL")
    require(
        set(fields) - {None} <= plan.allowed_ids
        and set(plan.targets.values()) <= plan.corpus.known | plan.allowed_ids,
        "UNKNOWN_ID",
    )
    return dict(
        schema_version="1.0.0",
        run=run,
        dataset=ds,
        environment=plan.environment,
        algorithm=alg,
        corpus=plan.corpus.metadata,
    )


def identity(q, plan):
    target = plan.targets.get(q.case_id)
    reference = (
        None
        if target is None
        else dict(
            citation_id=target,
            in_corpus=target in plan.corpus.known,
            is_effective=target in plan.corpus.active,
        )
    )
    return dict(
        case_id=q.case_id,
        source_group_id=q.source_group_id,
        label_source=q.label_source,
        labels=list(q.labels),
        reference=reference,
    )


def inspect_trace(row, plan):
    d = row["diagnostics"]
    base = d["baseline_ids"]
    require(
        set(base + d["seed_ids"] + d["graph_before_postprocess_ids"]) <= plan.corpus.active, "BAD_TRACE"
    )
    if base or d["trace_status"] == "COMPLETE":
        require(
            base == row["graph_off"]["ranked_citation_ids"] and d["seed_ids"] == base[:3], "BAD_BASE"
        )
    target = plan.targets.get(row["case_id"])
    if d["baseline_rank"] is not None and base:
        require(target in base and base.index(target) + 1 == d["baseline_rank"], "BAD_RANK")
    if not target or target not in plan.corpus.active:
        require(
            all(d[k] is None for k in ("bm25_rank", "baseline_rank", "label_score", "bm25_normalized")),
            "BAD_TRACE",
        )
    elif d["trace_status"] == "COMPLETE":
        require(
            all(d[k] is not None for k in ("bm25_rank", "label_score", "bm25_normalized")), "BAD_TRACE"
        )
        require(d["baseline_rank"] == (base.index(target) + 1 if target in base else None), "BAD_TRACE")
    require(d["failure_stage"] is None or d["failure_stage"] in plan.allowed_ids, "UNKNOWN_STAGE")
    for edge in d["edges"]:
        require(
            {edge["from_id"], edge["to_id"]} <= plan.corpus.active
            and edge["type"] in {"PARENT_OF", "GUIDES", "REFERS_TO"}
            and edge["direction"] in {"FORWARD", "REVERSE"},
            "BAD_EDGE",
        )


def derive(rows, plan, resources):
    reasons = set()
    unmatched = []
    invalid = []
    for row, q in zip(rows, plan.queries, strict=True):
        require(all(row[k] == v for k, v in identity(q, plan).items()), "ROSTER_MISMATCH")
        inspect_trace(row, plan)
        errors = set()
        for mode in MODES:
            result = row[mode]
            require(set(result["ranked_citation_ids"]) <= plan.corpus.active, "INACTIVE_ID")
            require(
                result["fallback"] == (result["fallback_reason"] is not None)
                and result["fallback_reason"] in FALLBACKS | {None}
                and result["error_code"] in ERRORS | {None},
                "BAD_CODE",
            )
            require(all(result[k] == v for k, v in score(row, mode).items()), "SCORE_MISMATCH")
            if result["error_code"]:
                errors.add(result["error_code"])
            if result["fallback"]:
                errors.add("FALLBACK")
            if len(result["latency_samples_ms"]) != plan.environment["measured_iterations"]:
                errors.add("MEASUREMENT_COUNT")
        if "MISSING_RESULT" in errors:
            unmatched.append(q.case_id)
        if errors:
            invalid.append(q.case_id)
        reasons.update(errors)
    require(all(resources[k] is not None for k in plan.required_resources), "MISSING_RESOURCE")
    for value in resources.values():
        if isinstance(value, dict):
            require(value["p50"] <= value["p95"], "BAD_PERCENTILES")
    if any(row["diagnostics"]["trace_status"] != "COMPLETE" for row in rows):
        reasons.add("INCOMPLETE_TRACE")
    status = "INVALID" if invalid else "PARTIAL" if reasons else "PASS"
    validation = dict(
        status=status,
        paired_cases=len(rows) - len(unmatched),
        unmatched_case_ids=unmatched,
        duplicate_case_ids=[],
        invalid_case_ids=invalid,
        reason_codes=sorted(reasons),
        privacy_passed=True,
    )
    metrics, comparison = aggregate(rows, plan.independent, not invalid, resources)
    return dict(metrics=metrics, graph_comparison=comparison, validation=validation)


def build(plan: Plan, observations, *, traces=None, resources=None):
    """Observations map case_id to graph_off/graph_on lists of Attempt."""
    header = metadata(plan)
    traces = traces or {}
    require(set(observations) | set(traces) <= {q.case_id for q in plan.queries}, "UNKNOWN_CASE")
    rows = []
    for q in plan.queries:
        row = identity(q, plan)
        pair = observations.get(q.case_id, {})
        require(set(pair) <= set(MODES), "BAD_MODE")
        for mode in MODES:
            row[mode] = collapse(pair.get(mode), mode == "graph_on", plan)
            row[mode].update(score(row, mode))
        row["diagnostics"] = traces.get(q.case_id, unavailable())
        require(set(row["diagnostics"]) == schemas.diagnostics["properties"].keys(), "BAD_TRACE")
        rows.append(row)
    data = dict(
        header,
        cases=rows,
        **derive(rows, plan, {**dict.fromkeys(schemas.resources["properties"]), **(resources or {})}),
    )
    check_schema(data)
    return deepcopy(data)


def validate(data, plan):
    check_schema(data)
    require(len(data["cases"]) == len(plan.queries), "ROSTER_MISMATCH")
    expected = dict(
        metadata(plan), cases=data["cases"], **derive(data["cases"], plan, data["metrics"]["resources"])
    )
    require(data == expected, "PIN_OR_METRIC_MISMATCH")


def pick(source, keys):
    return {key: source[key] for key in keys}


def project(data, plan):
    validate(data, plan)
    require(data["validation"]["status"] != "INVALID", "EXPORT_BLOCKED")
    result = dict(
        schema_version="1.0.0",
        **pick(data["run"], ("run_id", "experiment_id", "analysis_date", "git_commit", "source_sha256")),
        dataset_name=data["dataset"]["name"],
        **pick(data["dataset"], ("query_sha256", "label_mode")),
        **pick(data, ("corpus", "algorithm")),
        **pick(data["environment"], ("warmup_iterations", "measured_iterations")),
        comparison_valid=data["graph_comparison"]["comparison_valid"],
        metrics={},
        cases=[],
    )
    for row in data["cases"]:
        result["cases"].append(
            dict(case_id=row["case_id"], **{m: pick(row[m], PUBLIC_RESULT) for m in MODES})
        )
    for mode in MODES:
        summary = data["metrics"][mode]
        quality = None
        if plan.share_quality and summary["scored_cases"]:
            quality = pick(summary, schemas.quality)
        result["metrics"][mode] = dict(**pick(summary, schemas.stats), quality=quality)
    check_schema(result, True)
    return deepcopy(result)


def verify_pair(data, public, plan):
    check_schema(public, True)
    require(public == project(data, plan), "EXPORT_MISMATCH")


def _save(path, data):
    with path.open("x", encoding="utf8", newline="\n") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write("\n")


def write_internal(data, plan, *, root=REPORTS, grouped=False):
    validate(data, plan)
    folder = root / data["run"]["experiment_id"]
    if not grouped:
        folder /= data["run"]["run_id"]
    folder.mkdir(parents=True, exist_ok=False)
    _save(folder / "benchmark.json", data)
    return folder


def export(folder, plan):
    data = read(folder / "benchmark.json")
    public = project(data, plan)
    _save(folder / "n2_export.json", public)
    verify_pair(data, read(folder / "n2_export.json"), plan)


def verify_n2_experiment(provided, provided_plan, other, other_plan):
    """Check the 108 lists together without merging the two runs."""
    for data, plan, mode in ((provided, provided_plan, "PROVIDED"), (other, other_plan, "OTHER")):
        require(plan.n2_27 and plan.dataset["label_mode"] == mode, "BAD_N2")
        verify_pair(data[0], data[1], plan)
    a, b = provided_plan, other_plan
    require(
        a.run["run_id"] != b.run["run_id"]
        and all(
            a.run[k] == b.run[k]
            for k in ("experiment_id", "analysis_date", "source_sha256", "git_commit")
        )
        and a.corpus == b.corpus
        and a.algorithm == b.algorithm
        and a.environment == b.environment
        and a.doc_pair == b.doc_pair
        and all(
            a.dataset[k] == b.dataset[k]
            for k in ("name", "split", "query_sha256", "role", "segmentation_mode")
        )
        and [(q.case_id, q.source_group_id) for q in a.queries]
        == [(q.case_id, q.source_group_id) for q in b.queries],
        "EXPERIMENT_MISMATCH",
    )
