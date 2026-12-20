"""Synthetic regression tests, runnable after applying the scorer patches."""
import unittest
from datetime import date
from types import SimpleNamespace

from ai_pipeline.evaluation.metrics.citation_validity import CitationCheck, evaluate_citation_validity
from ai_pipeline.evaluation.metrics.contradiction import ClausePair, evaluate_contradiction
from ai_pipeline.evaluation.metrics.injected_recall import InjectedErrorCase, RiskPrediction, evaluate_injected_recall


class MetricGuards(unittest.TestCase):
    def test_recall_is_document_scoped(self):
        key = ('cl_1', 'EMPLOYEE', 'PROBATION')
        gold = [InjectedErrorCase('a', *key, 'A'), InjectedErrorCase('b', *key, 'B')]
        pred = [RiskPrediction(*key, 'B')] * 2
        score = evaluate_injected_recall(gold, pred)
        self.assertEqual((score.hits, score.missed_injection_ids), (1, ('a',)))

    def test_candidate_string_cannot_match_a_substring(self):
        provision = SimpleNamespace(citation_id='LAW:art1', effective_from=date(2020, 1, 1), effective_to=None)
        corpus = SimpleNamespace(provisions=[provision])
        with self.assertRaises(ValueError):
            evaluate_citation_validity([CitationCheck('LAW:art1', 'LAW:art10')], corpus, as_of=date(2026, 1, 1))

    def test_duplicate_pair_is_rejected(self):
        for label in (True, False):
            with self.subTest(label=label), self.assertRaises(ValueError):
                evaluate_contradiction([ClausePair('one', 'A', 'x', 'y', True),
                                        ClausePair('two', 'A', 'y', 'x', label)], [], iterations=10)

    def test_pair_may_repeat_in_other_document(self):
        result = evaluate_contradiction([ClausePair('one', 'A', 'x', 'y', True),
                                        ClausePair('two', 'B', 'y', 'x', False)], [], iterations=10)
        self.assertEqual((result.contradictory_total, result.control_total), (1, 1))


if __name__ == '__main__':
    unittest.main()
