import json
from dataclasses import replace

import pytest

from ai_pipeline.evaluation.retrieval_benchmark import milestone_a as a
from ai_pipeline.evaluation.retrieval_benchmark import report


@pytest.fixture(scope="module")
def corpus():
    return a.load_corpus(a.V2)


def test_blind_callback_and_changed_reference(corpus, monkeypatch):
    plan, texts = a.prepare("X25", "PROVIDED")
    seen = []
    original = a.retrieve

    def spy(engine, graph, text, labels, cfg):
        assert type(text) is str and text in texts.values()
        assert type(labels) is tuple and all(label in a.LABEL_DEFINITIONS for label in labels)
        assert vars(cfg) == vars(a.configure(graph is not None))
        seen.append(text)
        return original(engine, graph, text, labels, cfg)

    monkeypatch.setattr(a, "retrieve", spy)
    obs = a.observe(corpus, plan.queries, texts, plan.environment)
    assert len(seen) == 40
    traces, audits = a.diagnose(corpus, plan.queries, texts, obs, plan.targets)
    first = report.build(plan, obs, traces=traces)
    changed = replace(plan, targets={**plan.targets, "DISCIPLINE": plan.targets["DAMAGE"]})
    second = report.build(changed, obs)
    for mode in a.MODES:
        assert first["metrics"][mode]["hits_at_5"] == 5
        assert first["metrics"][mode]["recall_at_5_ci95"] is None
        assert (
            first["cases"][0][mode]["reference_rank"] != second["cases"][0][mode]["reference_rank"]
        )
        for x, y in zip(first["cases"], second["cases"], strict=True):
            assert x[mode]["ranked_citation_ids"] == y[mode]["ranked_citation_ids"]
    assert sum(len(x["added_ids"]) for x in audits.values()) == 7
    serialized = json.dumps([first, audits, report.project(first, plan)], ensure_ascii=False)
    assert all(t not in serialized for t in texts.values())


def test_input_guards():
    row = dict(case="X", query="sample", label="OTHER", required_top8=["secret"])
    with pytest.raises(ValueError, match="DATE_MISMATCH"):
        a.roster(dict(analysis_date="2026-12-09", cases=[row]), "OTHER")
    with pytest.raises(ValueError, match="DUPLICATE_CASE"):
        a.roster(dict(analysis_date=a.DAY.isoformat(), cases=[row, row]), "OTHER")


def test_dev_clusters_and_wide_trace(corpus):
    plan, texts = a.prepare("retrieval_synthetic_v1", "AI_ASSIGNED")
    assert len({q.source_group_id for q in plan.queries}) == 32
    qs = tuple(q for q in plan.queries if q.case_id in {"D002", "D039"})
    obs = a.observe(corpus, qs, texts, plan.environment)
    traces, audits = a.diagnose(corpus, qs, texts, obs, plan.targets)
    assert audits["D002"]["full_baseline_rank"] > 8
    assert traces["D002"]["baseline_rank"] is None
    assert traces["D039"]["baseline_rank"] == 4
    assert obs["D039"]["graph_on"][0].ids[7] == plan.targets["D039"]


def test_inventory(corpus):
    inv = a.inventory(corpus)
    assert inv["active"] == sum(v["count"] for v in inv["topics"].values()) == 192
    assert len(inv["labels"]) == 12
    assert sum(v["fills_top8"] for v in inv["labels"].values()) == 7
    assert len(inv["unmapped"]) == 26
    assert set(inv["unmapped"]).isdisjoint(i for v in inv["labels"].values() for i in v["ids"])


def test_history_compares_completed_batches_only(tmp_path):
    for day in (1, 2, 3):
        batch = tmp_path / f"2026-12-0{day}_12-34-56_ICT_A"
        batch.mkdir()
        results = []
        for name in a.FILES:
            for label in ("PROVIDED" if name == "X25" else "AI_ASSIGNED", "OTHER"):
                folder = batch / f"A_{name}_{label}"
                folder.mkdir()
                data = dict(
                    run=dict(experiment_id=folder.name, source_sha256="a" * 64),
                    dataset=dict(name=name, label_mode=label),
                    metrics={
                        m: dict(
                            hits_at_5=day + i, hits_at_8=4, scored_cases=5, latency_p95_ms=day + 0.5
                        )
                        for i, m in enumerate(a.MODES)
                    },
                )
                report._save(folder / "benchmark.json", data)
                results.append(data)
        if day != 3:
            a.write_index(batch, results)
    history = tmp_path / "README.md"
    text = history.read_text(encoding="utf8")
    assert text.index("02/12/2026 12:34:56") < text.index("01/12/2026")
    assert "03/12/2026" not in text
    assert "2/5 → 3/5" in text and "2.50 → 2.50" in text
    a.write_history(tmp_path)
    assert history.read_text(encoding="utf8") == text
