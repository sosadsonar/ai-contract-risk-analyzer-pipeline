import pytest
from app.ai.risk_adapter import RiskItemIn, RiskItemOut, finalize_items


def item(text, basis='LEGAL_VIOLATION'):
    return RiskItemOut('cl_1', basis, ['PROBATION'], ['BLLD2019:art25:cl3'], 'SUPPORTED', text)


def finish(value):
    batch = [RiskItemIn('cl_1', 'Điều khoản thử việc.', ['CONTRACT_FORMATION'], ['BLLD2019:art25:cl3'])]
    return finalize_items('EMPLOYEE', [value], batch)[0]


@pytest.mark.parametrize('text', [
    'Thời hạn dưới mức tối đa nên không vi phạm pháp luật.',
    'Thời hạn đáp ứng ngưỡng nên không bị coi là vi phạm.',
    'Thời hạn đáp ứng ngưỡng. Vì vậy không vi phạm pháp luật.',
    'Thời hạn dưới ngưỡng nên không vi phạm pháp luật về thời hạn thử việc.',
])
def test_conflicting_conclusion_keeps_record_for_review(text):
    src = item(text)
    out = finish(src)
    assert out.need_review
    assert out.evidence_status == 'INSUFFICIENT_EVIDENCE'
    assert out.citation_ids == []
    assert out.risk_labels == src.risk_labels
    assert out.clause_id == src.clause_id
    assert src.evidence_status == 'SUPPORTED'


@pytest.mark.parametrize('text,basis', [
    ('Thời hạn vượt ngưỡng nên vi phạm pháp luật.', 'LEGAL_VIOLATION'),
    ('Thời hạn không vi phạm nhưng việc lặp lại thử việc tạo rủi ro.', 'LEGAL_VIOLATION'),
    ('Thời hạn dưới ngưỡng nên không vi phạm pháp luật về thời hạn nhưng vi phạm quy định khác.', 'LEGAL_VIOLATION'),
    ('Công ty khẳng định: “nên không vi phạm pháp luật.”', 'LEGAL_VIOLATION'),
    ('Điều khoản ghi rằng nên không vi phạm pháp luật.', 'LEGAL_VIOLATION'),
    ('Thỏa thuận gây bất lợi dù không vi phạm pháp luật.', 'UNFAVORABLE'),
])
def test_no_unsupported_suppression(text, basis):
    assert not finish(item(text, basis)).need_review
