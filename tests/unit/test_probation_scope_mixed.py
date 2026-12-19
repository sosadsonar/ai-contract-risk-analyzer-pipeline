from types import SimpleNamespace

from app.ai.risk_adapter import RiskItemOut
from app.risk.citation_validator import _citation_scope, validate_citations


def scope(text, claim):
    return _citation_scope(SimpleNamespace(risk_labels=['PROBATION'], explanation=claim), text)


def test_duration_not_routed_to_pay_by_incidental_wage():
    assert 'art25' in scope('Thử việc 90 ngày, hưởng đủ mức lương.', 'Thời gian thử việc 90 ngày vượt giới hạn 60 ngày. Mức lương được giữ nguyên.')


def test_mixed_claim_keeps_both_scopes():
    got = scope('Thử việc 90 ngày và trả lương thử việc 70%.', 'Thời gian thử việc vượt 60 ngày và lương thử việc chỉ 70%.')
    assert 'art25' in got and 'art26' in got


def test_pure_pay_keeps_pay_scope():
    assert scope('Thử việc 30 ngày với lương thử việc 70%.', 'Lương thử việc 70% thấp hơn 85%.') == ('art26',)


def test_pure_duration_does_not_include_pay():
    assert 'art26' not in scope('Thử việc 90 ngày hưởng đủ lương.', 'Thời gian thử việc vượt 60 ngày.')


def test_membership_and_effectivity_still_enforced():
    item = RiskItemOut('c', 'LEGAL_VIOLATION', ['PROBATION'], ['BLLD2019:art25:cl2'], 'SUPPORTED',
                       'Thời gian thử việc 90 ngày vượt 60 ngày. Mức lương giữ nguyên.')
    for candidates, effective in [([], {'BLLD2019:art25:cl2': None}), (['BLLD2019:art25:cl2'], {})]:
        got, _ = validate_citations([item], {'c': candidates}, effective, clause_texts={'c': 'Thử việc 90 ngày với mức lương đầy đủ.'})
        assert not got[0].citation_ids and got[0].evidence_status == 'INSUFFICIENT_EVIDENCE'


def test_duration_without_category_stays_unverified_local():
    item = RiskItemOut('c', 'LEGAL_VIOLATION', ['PROBATION'], ['BLLD2019:art25:cl2'], 'SUPPORTED',
                       'Thời gian thử việc 90 ngày vượt 60 ngày. Mức lương giữ nguyên.')
    got, _ = validate_citations([item], {'c': item.citation_ids}, dict.fromkeys(item.citation_ids),
                                masked_clause_texts={'c': 'Thử việc 90 ngày với mức lương đầy đủ.'}, local_scope=True)
    assert got[0].evidence_status == 'INSUFFICIENT_EVIDENCE'
