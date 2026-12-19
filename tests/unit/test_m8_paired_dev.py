import json

import pytest

from scripts import m8_paired_dev as m8
from scripts.run_ms3_offline_harness import ROOT, load_corpus


@pytest.fixture
def paired():
    inputs = {f"item-{i}": {} for i in range(17)}
    off = {k: (list("abcdefgh"), False) for k in inputs}
    on = {k: (list("abcdfegh"), False) for k in inputs}
    refs = [{"case": key, "citation_id": "e"} for key in inputs]
    return inputs, off, on, refs


def test_rank_boundary_and_negative_delta(paired):
    result = m8.score_paired(*paired)
    assert result["cases"] == 17
    assert result["delta_recall_at_5"] == -1
    paired[-1].reverse()
    assert m8.score_paired(*paired) == result
    for row in paired[-1]:
        row["citation_id"] = "f"
    assert m8.score_paired(*paired)["delta_recall_at_5"] == 1


@pytest.mark.parametrize("mutation", [
    lambda i, a, b, g: i.clear(),
    lambda i, a, b, g: g.pop(),
    lambda i, a, b, g: g.append(g[0]),
    lambda i, a, b, g: g.append(dict(case="extra", citation_id="e")),
    lambda i, a, b, g: a.popitem(),
    lambda i, a, b, g: b.popitem(),
    lambda i, a, b, g: b["item-0"][0].append("z"),
])
def test_invalid_coverage_or_budget(paired, mutation):
    mutation(*paired)
    with pytest.raises(ValueError):
        m8.score_paired(*paired)


def test_fallback_invalidates_comparison(paired):
    paired[2]["item-1"] = (["e"], True)
    result = m8.score_paired(*paired)
    assert result["fallback_case_ids"] == ["item-1"]
    assert result["graph_on_recall_at_5"] is result["delta_recall_at_5"] is None


def test_annotations_never_reach_retriever(monkeypatch, tmp_path):
    corpus = load_corpus(ROOT / "data/legal_corpus_v2_draft", allow_draft=True)
    original = m8.replay
    seen = []

    def trace(corpus, inputs, as_of, *, enabled):
        assert all(set(row) == {"query", "label"} for row in inputs.values())
        result = original(corpus, inputs, as_of, enabled=enabled)
        seen.append((inputs, enabled, result))
        return result

    monkeypatch.setattr(m8, "replay", trace)
    report = m8.evaluate_dev(corpus)
    assert report["input_cases"] == report["cases"] == 5
    assert report["acceptance_eligible"] is False
    annotations = json.loads(m8.DEFAULT_REFERENCES.read_bytes())
    annotations["annotations"][0]["citation_id"] = annotations["annotations"][1]["citation_id"]
    path = tmp_path / "other.json"
    path.write_bytes(json.dumps(annotations).encode())
    m8.evaluate_dev(corpus, reference_path=path)
    assert [x[1] for x in seen] == [False, True, False, True]
    assert seen[:2] == seen[2:]
