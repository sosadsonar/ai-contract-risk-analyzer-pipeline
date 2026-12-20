import pytest

from ai_pipeline.evaluation.metrics.injected_recall import (
    InjectedErrorCase,
    RiskPrediction,
    evaluate_injected_recall,
)


def test_document_mode_rejects_missing_ids_even_on_both_sides():
    key = ("cl_1", "EMPLOYEE", "PROBATION")
    gold = [InjectedErrorCase("g1", *key)]
    prediction = [RiskPrediction(*key)]
    with pytest.raises(ValueError, match="source_document_id"):
        evaluate_injected_recall(gold, prediction, require_document_ids=True)


def test_document_mode_counts_an_absent_document_as_missed():
    key = ("cl_1", "EMPLOYEE", "PROBATION")
    gold = [InjectedErrorCase("a", *key, "A"), InjectedErrorCase("b", *key, "B")]
    prediction = [RiskPrediction(*key, "B")] * 2
    result = evaluate_injected_recall(iter(gold), iter(prediction), require_document_ids=True)
    assert result.hits == 1 and result.missed_injection_ids == ("a",)


def test_document_mode_allows_empty_predictions_with_identified_gold():
    gold = [InjectedErrorCase("a", "cl_1", "EMPLOYEE", "PROBATION", "A")]
    result = evaluate_injected_recall(gold, [], require_document_ids=True)
    assert result.hits == 0 and result.missed_injection_ids == ("a",)


def test_existing_single_document_call_remains_compatible():
    key = ("cl_1", "EMPLOYEE", "PROBATION")
    result = evaluate_injected_recall([InjectedErrorCase("g1", *key)], [RiskPrediction(*key)])
    assert result.hits == 1
