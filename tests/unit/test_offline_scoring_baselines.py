"""Public synthetic regression cases. No handoff predictions or saved scores as gold."""

from dataclasses import replace
from itertools import product

import pytest

from ai_pipeline.evaluation.metrics.contradiction import ClausePair, RiskLink, compare_graph_on_off
from ai_pipeline.evaluation.metrics.retrieval import RetrievalCase, evaluate_retrieval


@pytest.fixture
def pairs() -> tuple[ClausePair, ...]:
    # Same local IDs in different documents, two pairs per document.
    return (
        ClausePair("a", "west", "x", "y", True),
        ClausePair("b", "east", "x", "z", True),
        ClausePair("c", "east", "x", "y", False),
        ClausePair("d", "west", "x", "z", False),
    )


@pytest.mark.parametrize("flags", tuple(product((False, True), repeat=4)))
def test_m10_all_detection_patterns(pairs, flags):
    links = [
        RiskLink(pair.document_id, pair.clause_b, (pair.clause_a,), "AMBIGUOUS")
        for pair, hit in zip(pairs, flags, strict=True)
        if hit
    ]
    results = compare_graph_on_off(
        reversed(pairs), {"graph_off": [], "graph_on": links}, iterations=100, random_seed=42
    )
    on = results["graph_on"]
    assert on["cluster_count"] == 2
    assert on["recall"] == sum(flags[:2]) / 2
    assert on["false_alarm_rate"] == sum(flags[2:]) / 2
    assert results["graph_off"]["recall"] == results["graph_off"]["false_alarm_rate"] == 0


def test_m10_relabel_without_changing_predictions(pairs):
    predictions = {"graph_off": [], "graph_on": [RiskLink("west", "x", ("y",))]}
    inverted = [replace(pair, contradictory=not pair.contradictory) for pair in pairs]
    before = compare_graph_on_off(pairs, predictions)["graph_on"]
    after = compare_graph_on_off(inverted, predictions)["graph_on"]
    assert (before["recall"], before["false_alarm_rate"]) == (0.5, 0.0)
    assert (after["recall"], after["false_alarm_rate"]) == (0.0, 0.5)


def test_m8_graph_can_hurt_at_cutoff_and_relabeling_changes_only_scores():
    # For every query the same two candidates swap ranks 5 and 6.
    cases = []
    for i in range(17):
        off = tuple(f"doc-{i}/article-{j}" for j in range(8))
        on = (*off[:4], off[5], off[4], *off[6:])
        cases.append(RetrievalCase(f"query-{i}", off[4], off, on, f"source-{i // 3}"))

    def score(rows):
        result = evaluate_retrieval(rows, k=5, final_k=8)
        assert result.graph_on.total == result.graph_off.total == 17
        assert result.bootstrap_cluster_count == 6
        assert result.graph_added_candidate_count == 0
        return result.graph_off.hits, result.graph_on.hits

    assert score(cases) == score(reversed(cases)) == (17, 0)
    assert score(replace(row, gold_citation_id=row.baseline_candidate_ids[5]) for row in cases) == (0, 17)
