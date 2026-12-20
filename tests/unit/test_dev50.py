import json
from dataclasses import replace

import pytest

from ai_pipeline.evaluation.retrieval_benchmark import dev50 as d
from ai_pipeline.evaluation.retrieval_benchmark import milestone_a as a
from ai_pipeline.evaluation.retrieval_benchmark import pins, report


def test_dev50_roster(dev50_locked_mask):
    lock, spec, _ = d.inputs()
    queries, texts = a.roster(spec, "AI_ASSIGNED")
    assert len(queries) == len(texts) == 50
    assert len(set(q.source_group_id for q in queries)) == 38
    assert all(q.source_group_id for q in queries)
    assert set(lock["excluded"]).isdisjoint(texts)
    assert set(lock["excluded"]) == {f"C{i:03}" for i in range(1, 9)}
    assert {k for k, v in texts.items() if "\n" in v} == {"P003", "P004"}
    assert len({q.labels for q in queries}) == 12
    assert a.roster(spec, "OTHER")[1] == texts
    assert all(set(row) == {"case", "query", "source_document_id", "label"} for row in spec["cases"])


def test_dev50_pin(tmp_path):
    path = tmp_path / "edited.json"
    path.write_bytes(b"{}\r\n")
    assert d.checked(path, pins.digest(b"{}\n")) == b"{}\n"
    with pytest.raises(ValueError, match="DEV50_DRIFT"):
        d.checked(path, d.LOCK_SHA)


def test_dev50_rejects_runtime_mask_version_drift(monkeypatch):
    from app.privacy.masker import PII_MASKING_VERSION

    lock = json.loads(d.checked(d.ROOT / "lock.json", d.LOCK_SHA))
    assert d.PII_MASKING_VERSION == PII_MASKING_VERSION
    if PII_MASKING_VERSION != lock["mask_version"]:
        with pytest.raises(ValueError, match="DEV50_VERSION"):
            d.inputs()
    monkeypatch.setattr(d, "PII_MASKING_VERSION", "unrecognized_mask_version")
    with pytest.raises(ValueError, match="DEV50_VERSION"):
        d.inputs()


def test_dev50_blind_order(monkeypatch, dev50_locked_mask):
    events = []
    checked = d.checked

    def track(path, expected):
        if path.name == "references.json":
            events.append("answers")
        return checked(path, expected)

    def observe(corpus, queries, texts, env):
        events.append(queries[0].label_source)
        return {}

    monkeypatch.setattr(d, "checked", track)
    monkeypatch.setattr(a, "observe", observe)
    with pytest.raises(ValueError, match="DEV50_JOIN"):
        d.measure(None)  # Empty observations must fail on join, after both ranking passes.
    assert events == ["AI_ASSIGNED", "OTHER", "answers"]


def test_dev50_replay_and_rescore(monkeypatch, dev50_locked_mask):
    # Exercise the actual ranking path once per pair without timing repetitions.
    environment = a.environment()
    monkeypatch.setattr(a, "environment", lambda: dict(environment, warmup_iterations=0, measured_iterations=1))
    baseline = report.read(a.DEV / "baseline.json")["runs"]
    corpus = a.load_corpus(a.V2)
    for plan, data, audits in d.measure(corpus):
        mode = plan.dataset["label_mode"]
        assert not plan.run["acceptance_eligible"] and not plan.independent
        assert plan.dataset["reference_type"] == "PROVISIONAL_DEV"
        assert len(set(plan.targets.values())) == 38 and set(plan.targets.values()) <= plan.corpus.active
        assert len(audits) == 50
        ranks = {c["case_id"]: [c[m]["reference_rank"] for m in a.MODES] for c in data["cases"]}
        snapshot = report.read(d.ROOT / "baseline.json")
        assert snapshot["lock_sha256"] == d.LOCK_SHA
        assert ranks == snapshot["runs"][mode]["ranks"]
        expected = baseline["FORCE_OTHER" if mode == "OTHER" else mode]["ranks"]
        assert {k: ranks[k] for k in expected} == expected
        assert data["validation"]["status"] == "PASS"
        serialized = json.dumps(data, ensure_ascii=False)
        queries, texts = a.roster(d.inputs()[1], mode)
        assert all(t not in serialized for t in texts.values())
        if mode == "AI_ASSIGNED":
            sample = (queries[0],)
            obs = a.observe(corpus, sample, texts, plan.environment)
            key = sample[0].case_id
            first = replace(plan, queries=sample, dataset=dict(plan.dataset, case_count=1, source_group_count=1), targets={key: plan.targets[key]})
            changed = replace(first, targets={key: plan.targets["D002"]})
            left, right = [report.build(p, obs)["cases"][0] for p in (first, changed)]
            for m in a.MODES:
                assert left[m]["ranked_citation_ids"] == right[m]["ranked_citation_ids"]
                assert left[m]["reference_rank"] != right[m]["reference_rank"]
