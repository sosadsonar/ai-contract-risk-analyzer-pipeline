"""Synthetic A00 examples. No live queries, Test split or historical timing."""

from copy import deepcopy
from dataclasses import replace
from datetime import date

import pytest
from jsonschema import Draft202012Validator

from ai_pipeline.evaluation.retrieval_benchmark import report as r
from ai_pipeline.evaluation.retrieval_benchmark import schemas
from ai_pipeline.evaluation.retrieval_benchmark.pins import (
    ROOT,
    SOURCES,
    Corpus,
    Plan,
    Query,
    baseline,
    config_hash,
    digest,
    source_hash,
)

FIXTURES = ROOT / "evaluation/fixtures/retrieval_benchmark_v1"
CANDIDATES = tuple(f"L{i}" for i in range(9))
DAY = date(2026, 12, 8)


def example(scored=True):
    run = dict(
        run_id="12345678-1234-4234-8234-12345678900" + str(int(scored)),
        timestamp_utc="2026-12-08T00:00:00Z",
        milestone="A",
        experiment_id="MOCK",
        git_commit="a" * 40,
        working_tree_dirty=True,
        source_sha256=digest(b"mock"),
        analysis_date=DAY.isoformat(),
        baseline_run_id=None,
        acceptance_eligible=False,
    )
    ds = dict(
        name="MOCK",
        split="DEV",
        query_sha256=digest(b"queries"),
        reference_sha256=digest(b"refs") if scored else None,
        reference_type="PROVISIONAL_DEV" if scored else "NONE",
        review_status="MOCK",
        case_count=4,
        source_group_count=3,
        label_mode="PROVIDED",
        segmentation_mode="FIXED",
        model_id=None,
        prompt_sha256=None,
        role=None,
    )
    env = dict(
        machine_id="MOCK",
        os="MOCK",
        python_version="3.12",
        device="CPU",
        dependencies_sha256=digest(b"env"),
        warmup_iterations=1,
        measured_iterations=2,
        timing_scope="RETRIEVAL",
    )
    corpus = Corpus(
        dict(
            version="MOCK",
            graph_version="MOCK",
            release_status="DRAFT",
            provision_count=10,
            active_provision_count=9,
            edge_count=0,
            manifest_sha256=digest(b"manifest"),
            provisions_sha256=digest(b"law"),
            label_map_sha256=digest(b"map"),
            edges_sha256=digest(b"edges"),
        ),
        frozenset((*CANDIDATES, "OLD")),
        frozenset(CANDIDATES),
        DAY,
    )
    queries = tuple(
        Query(f"Q{i}", f"G{max(1, i)}", "PROVIDED", ("A", "B") if i == 0 else ("A",)) for i in range(4)
    )
    allowed = frozenset(
        "MOCK DEV FIXED 3.12 CPU BASELINE v1 PROVIDED A B Q0 Q1 Q2 Q3 G1 G2 G3 ABSENT OTHER".split()
    )
    plan = Plan(
        run,
        ds,
        env,
        baseline(),
        corpus,
        queries,
        {q.case_id: "L0" for q in queries} if scored else {},
        allowed,
        independent=True,
        share_quality=True,
    )

    def attempts(rank, i):
        ids = list(CANDIDATES[1:])
        ids.insert(rank - 1, "L0")
        return [r.Attempt(tuple(ids[:8]), 2 * i + j) for j in (1, 2)]

    obs = {
        f"Q{i}": dict(graph_off=attempts(a, i), graph_on=attempts(b, i))
        for i, (a, b) in enumerate(zip((1, 5, 8, 9), (1, 6, 3, 9), strict=True))
    }
    return plan, obs


def examples():
    for scored in (True, False):
        plan, obs = example(scored)
        data = r.build(plan, obs)
        yield FIXTURES / ("scored" if scored else "unscored"), data, r.project(data, plan), plan


def test_contracts_and_examples():
    for path in (schemas.INTERNAL, schemas.PUBLIC):
        schema = r.read(path)
        Draft202012Validator.check_schema(schema)
        assert schema == schemas.contract(path == schemas.PUBLIC)
    for folder, data, public, plan in examples():
        assert r.read(folder / "benchmark.json") == data
        assert r.read(folder / "n2_export.json") == public
        r.verify_pair(data, public, plan)


def test_hand_calculation():
    plan, obs = example()
    data = r.build(plan, obs)
    metrics = data["metrics"]
    for mode, mrr in zip(r.MODES, (0.33125, 0.375), strict=True):
        summary = metrics[mode]
        assert summary["recall_at_5"] == 0.5 and summary["recall_at_8"] == 0.75
        assert summary["mrr_at_8"] == pytest.approx(mrr)
        assert summary["recall_at_5_ci95"]["clusters"] == 3
        assert summary["latency_p95_ms"] == pytest.approx(7.65)
        assert summary["latency_mean_ms"] == summary["latency_p50_ms"] == 4.5
        assert summary["total_runtime_ms"] == 36
    assert data["cases"][0]["graph_on"]["latency_ms"] == 1.5
    assert [m["graph_on"]["total_cases"] for m in metrics["by_label"]] == [4, 1]
    assert metrics["by_label"][1]["graph_off"]["ci_unavailable_reason"] == "ONE_CLUSTER"
    comparison = data["graph_comparison"]
    assert comparison["comparison_valid"]
    assert comparison["gained_case_ids"] == comparison["improved_rank_case_ids"] == ["Q2"]
    assert comparison["lost_case_ids"] == comparison["degraded_rank_case_ids"] == ["Q1"]
    assert comparison["delta_mrr_at_8"] == pytest.approx(0.04375)


def test_reference_is_joined_only_after_ranking():
    plan, obs = example(False)
    data = r.build(plan, obs)
    assert data["graph_comparison"]["comparison_valid"]
    assert data["graph_comparison"]["gained_case_ids"] is None
    assert data["graph_comparison"]["delta_recall_at_5"] is None
    assert data["metrics"]["graph_off"]["hits_at_5"] is None
    assert data["cases"][0]["graph_on"]["hit_at_8"] is None
    assert r.project(data, plan)["metrics"]["graph_on"]["quality"] is None
    scored, _ = example()
    partial = replace(scored, targets={"Q0": "OLD", "Q1": "ABSENT", "Q2": "L1"}, share_quality=False)
    other = r.build(partial, obs)
    assert other["metrics"]["graph_on"]["evaluation_coverage"] == 0.75
    assert other["metrics"]["graph_on"]["hits_at_5"] == 1
    assert r.project(other, partial)["cases"] == r.project(data, plan)["cases"]
    assert r.project(other, partial)["metrics"]["graph_off"]["quality"] is None


@pytest.mark.parametrize("fault", ["missing", "error", "fallback", "unstable", "timing"])
def test_invalid_diagnostics_kept(fault, tmp_path):
    plan, obs = example()
    pair = obs["Q0"]
    seq = pair["graph_on"]
    if fault == "missing":
        del pair["graph_on"]
    if fault == "error":
        seq[1] = replace(seq[1], error_code="TIMEOUT")
    if fault == "fallback":
        seq[1] = replace(seq[1], fallback_reason="GRAPH_ERROR")
    if fault == "unstable":
        seq[1] = replace(seq[1], ids=seq[1].ids[::-1])
    if fault == "timing":
        seq.pop()
    data = r.build(plan, obs)
    assert not data["graph_comparison"]["comparison_valid"]
    assert data["validation"]["status"] == "INVALID"
    summary = data["metrics"]["graph_on"]
    assert summary["scored_cases"] == 4
    assert summary["error_count"] == int(fault in ("missing", "error", "unstable"))
    if fault == "fallback":
        assert summary["fallback_rate"] == 0.25
    if fault == "missing":
        assert data["validation"]["paired_cases"] == 3 and summary["hits_at_5"] == 1
    folder = r.write_internal(data, plan, root=tmp_path)
    with pytest.raises(ValueError):
        r.export(folder, plan)
    assert not (folder / "n2_export.json").exists()


def test_local_files(tmp_path):
    plan, obs = example()
    data = r.build(plan, obs)
    folder = r.write_internal(data, plan, root=tmp_path)
    r.export(folder, plan)
    public = r.read(folder / "n2_export.json")
    r.verify_pair(data, public, plan)
    with pytest.raises(FileExistsError):
        r.write_internal(data, plan, root=tmp_path)
    with pytest.raises(FileExistsError):
        r.export(folder, plan)
    public["cases"][0]["graph_off"]["ranked_citation_ids"].reverse()
    with pytest.raises(ValueError):
        r.verify_pair(data, public, plan)


def test_no_samples_and_no_clusters():
    plan, _ = example()
    data = r.build(replace(plan, independent=False), {})
    summary = data["metrics"]["graph_on"]
    assert summary["ci_unavailable_reason"] == "INDEPENDENCE_UNCONFIRMED"
    assert summary["latency_p95_ms"] is None
    assert summary["recall_at_5"] == 0
    assert data["validation"]["paired_cases"] == 0


def test_clock_and_safe_errors(monkeypatch):
    ticks = iter(range(0, 6000000, 1000000))
    monkeypatch.setattr(r, "perf_counter_ns", lambda: next(ticks))

    def fail():
        raise RuntimeError("private")

    assert (
        r.measure(fail, warmup=1, iterations=2) == [r.Attempt((), 1, error_code="RETRIEVAL_ERROR")] * 2
    )


def test_privacy_and_integrity(tmp_path):
    plan, obs = example()
    data = r.build(plan, obs)
    for path, value in [
        ("run.source_sha256", "0" * 64),
        ("corpus.edges_sha256", "0" * 64),
        ("dataset.query_sha256", "0" * 64),
        ("algorithm.graph.hops", 2),
        ("algorithm.label_weight", 0.5),
        ("run.acceptance_eligible", True),
        ("cases.0.graph_off.graph_enabled", True),
        ("cases.0.graph_off.latency_ms", 9),
        ("cases.0.graph_on.hit_at_5", False),
        ("cases.0.graph_on.error_code", "private"),
        ("cases.0.graph_on.ranked_citation_ids", ["OLD"]),
        ("cases.0.graph_on.ranked_citation_ids", ["L1", "L1"]),
        ("cases.0.graph_on.ranked_citation_ids", list(CANDIDATES)),
        ("cases.0.diagnostics.failure_stage", "private"),
        ("cases.0.diagnostics.query", "private"),
        ("cases.0.case_id", "Q1"),
        ("cases.0.label_source", "private"),
        ("metrics.graph_on.recall_at_5", 0.7),
        ("metrics.resources.cost_usd", float("nan")),
        ("validation.privacy_passed", False),
        ("cases", data["cases"][:-1]),
        ("cases.1.labels", None),
    ]:
        bad = deepcopy(data)
        keys = path.split(".")
        obj = bad
        for key in keys[:-1]:
            obj = obj[int(key) if key.isdigit() else key]
        if value is None:
            del obj[keys[-1]]
        else:
            obj[keys[-1]] = value
        with pytest.raises(ValueError) as error:
            r.write_internal(bad, plan, root=tmp_path)
        assert "private" not in str(error.value)
    assert not list(tmp_path.iterdir())


def test_hashes(tmp_path):
    for name in SOURCES:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((ROOT / name).read_bytes())
    assert source_hash(tmp_path) == source_hash()
    (tmp_path / "backend/app/pipeline.py").write_bytes(b"edited")
    assert source_hash(tmp_path) != source_hash()
    cfg = baseline()
    assert config_hash(dict(reversed(list(cfg.items())))) == cfg["config_sha256"]
    assert config_hash(dict(cfg, label_weight=0.6)) != cfg["config_sha256"]


if __name__ == "__main__":
    for folder, data, public, _ in examples():
        folder.mkdir(exist_ok=True)
        r._save(folder / "benchmark.json", data)
        r._save(folder / "n2_export.json", public)


def test_n2_pair():
    plan, obs = example(False)
    queries = tuple(Query(f"Q{i}", f"G{max(1, i)}", "PROVIDED", ("A",)) for i in range(27))
    catalog = plan.allowed_ids | {t for q in queries for t in (q.case_id, q.source_group_id)}
    plan = replace(
        plan,
        queries=queries,
        allowed_ids=catalog,
        n2_27=True,
        doc_pair=("Q0", "Q1"),
        dataset=dict(plan.dataset, case_count=27, source_group_count=26),
    )
    other = replace(
        plan,
        run=dict(plan.run, run_id="12345678-1234-4234-8234-123456789002"),
        dataset=dict(plan.dataset, label_mode="OTHER"),
        queries=tuple(replace(q, labels=("OTHER",), label_source="OTHER") for q in queries),
    )

    def files(p):
        data = r.build(p, {q.case_id: obs["Q0"] for q in queries})
        return data, r.project(data, p)

    first, second = files(plan), files(other)
    r.verify_n2_experiment(first, plan, second, other)
    assert first[1]["metrics"]["graph_on"]["quality"] is None
    with pytest.raises(ValueError, match="BAD_DOC_PAIR"):
        files(replace(plan, doc_pair=("Q0", "Q2")))
    changed = replace(other, environment=dict(other.environment, warmup_iterations=2))
    with pytest.raises(ValueError, match="EXPERIMENT_MISMATCH"):
        r.verify_n2_experiment(first, plan, files(changed), changed)


def test_complete_trace_and_resources():
    plan, obs = example()
    plan = replace(plan, required_resources=("index_size_bytes",))
    traces = {}
    for key, pair in obs.items():
        ids = list(pair["graph_off"][0].ids)
        traces[key] = dict(
            r.unavailable(),
            trace_status="COMPLETE",
            baseline_ids=ids,
            seed_ids=ids[:3],
            baseline_rank=ids.index("L0") + 1 if "L0" in ids else None,
            bm25_rank=1,
            label_score=0.5,
            bm25_normalized=0.7,
        )
    with pytest.raises(ValueError, match="MISSING_RESOURCE"):
        r.build(plan, obs, traces=traces)
    data = r.build(plan, obs, traces=traces, resources={"index_size_bytes": 123})
    assert data["validation"]["status"] == "PASS"
    data["cases"][0]["diagnostics"]["seed_ids"].reverse()
    with pytest.raises(ValueError, match="BAD_BASE"):
        r.validate(data, plan)


def test_missing_group_and_candidate_deltas():
    plan, obs = example()
    plan = replace(
        plan,
        dataset=dict(plan.dataset, source_group_count=None),
        queries=(replace(plan.queries[0], source_group_id=None), *plan.queries[1:]),
    )
    for key in ("Q0", "Q1"):
        obs[key]["graph_on"] = [replace(a, ids=("L8",)) for a in obs[key]["graph_on"]]
    data = r.build(plan, obs)
    assert data["metrics"]["graph_on"]["ci_unavailable_reason"] == "MISSING_GROUP"
    assert data["graph_comparison"]["added_candidate_count"] == 2
    assert data["graph_comparison"]["removed_candidate_count"] == 16


def test_vietnamese_point_id_and_actual_corpus_pins():
    from ai_pipeline.evaluation.retrieval_benchmark.pins import corpus_pin

    validator = Draft202012Validator(schemas.id_type)
    assert validator.is_valid("TESTLAW:art1:cl1:ptđ")
    for version in ("v2", "v3"):
        if not (ROOT / f"data/legal_corpus_{version}_draft/manifest.yaml").exists():
            continue
        corpus = corpus_pin(DAY, version=version)
        assert corpus.active and all(validator.is_valid(key) for key in corpus.active)
        if version == "v2":
            assert corpus == corpus_pin(DAY)
