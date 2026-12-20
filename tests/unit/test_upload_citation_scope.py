from app.ai.risk_adapter import RiskItemOut
from app.risk.citation_validator import validate_citations


def make(cites, labels=None):
    return RiskItemOut('c', 'LEGAL_VIOLATION', labels or ['PROBATION'], cites,
                       'SUPPORTED', 'Thời gian thử việc 90 ngày vượt giới hạn 60 ngày.')


def run(item, text, allowed=None, effective=None):
    return validate_citations([item], {'c': item.citation_ids if allowed is None else allowed},
                              dict.fromkeys(item.citation_ids) if effective is None else effective,
                              masked_clause_texts={'c': text})


def test_upload_wrong_probation_article_is_reviewed_not_deleted():
    out, stats = run(make(['BLLD2019:art13']), 'Thử việc 90 ngày.')
    assert len(out) == 1 and out[0].need_review
    assert out[0].citation_ids == [] and out[0].evidence_status == 'INSUFFICIENT_EVIDENCE'
    assert stats.out_of_scope == 1


def test_upload_correct_family_is_retained_without_promotion():
    item = make(['BLLD2019:art25:cl2'])
    out, _ = run(item, 'Thử việc 90 ngày.')
    assert out[0].citation_ids == item.citation_ids
    item = RiskItemOut('c', 'LEGAL_VIOLATION', ['PROBATION'], item.citation_ids,
                       'INSUFFICIENT_EVIDENCE', item.explanation)
    assert run(item, 'Thử việc 90 ngày.')[0][0].evidence_status == 'INSUFFICIENT_EVIDENCE'


def test_upload_does_not_drop_unknown_document_family():
    item = make(['ND145_2020:art1'])
    assert run(item, 'Thử việc 90 ngày.')[0][0].citation_ids == item.citation_ids


def test_upload_does_not_apply_scope_to_independent_mixed_labels():
    item = make(['BLLD2019:art127:cl2'], ['PROBATION','PENALTY_DEDUCTION_DAMAGES'])
    assert run(item, 'Thử việc 90 ngày và phạt tiền.')[0][0].citation_ids == item.citation_ids


def test_upload_does_not_activate_fixture_suppression():
    item = RiskItemOut('c', 'UNFAVORABLE', ['CONTRACT_TERM_TYPE'], [],
                       'INSUFFICIENT_EVIDENCE', 'Điều khoản cần xem xét.')
    out, _ = run(item, 'Người lao động làm công việc kiểm kê tại kho của công ty.')
    assert len(out) == 1


def test_upload_membership_and_effectivity_still_apply():
    item = make(['BLLD2019:art25:cl2'])
    for allowed,effective in [([],dict.fromkeys(item.citation_ids)),(item.citation_ids,{})]:
        out, _ = run(item,'Thử việc 90 ngày.',allowed,effective)
        assert out[0].citation_ids == [] and out[0].evidence_status == 'INSUFFICIENT_EVIDENCE'


def test_upload_notice_rejects_unrelated_debt_article():
    item = make(['BLLD2019:art17:cl3'], ['TERMINATION_GROUNDS_NOTICE'])
    out, _ = run(item, 'Người lao động phải báo trước 30 ngày khi chấm dứt hợp đồng.')
    assert out[0].need_review and not out[0].citation_ids


def test_upload_fine_rejects_probation_pay_article():
    item = make(['BLLD2019:art26'], ['PENALTY_DEDUCTION_DAMAGES'])
    out, _ = run(item, 'Công ty phạt tiền khi nhân viên đi muộn.')
    assert out[0].need_review and not out[0].citation_ids


def test_upload_fine_retains_correct_article_without_fixture_rewrite():
    item = make(['BLLD2019:art127:cl2'], ['PENALTY_DEDUCTION_DAMAGES'])
    out, _ = run(item, 'Công ty phạt tiền khi nhân viên đi muộn.')
    assert out[0].citation_ids == item.citation_ids
    assert out[0].explanation == item.explanation


def test_duration_claim_without_day_count_is_not_supported_by_probation_pay():
    source = "Thử việc 90 ngày, mức lương bằng 100% lương của công việc."
    pay, duration = "BLLD2019:art26", "BLLD2019:art25:cl2"
    for refs in ([pay], [duration], [duration, pay]):
        item = RiskItemOut("c", "LEGAL_VIOLATION", ["PROBATION"], refs,
                           "SUPPORTED", "Thử việc kéo dài quá giới hạn cho phép.")
        rows, _ = run(item, source)
        assert rows[0].citation_ids == ([duration] if duration in refs else [])
        assert rows[0].need_review == (duration not in refs)


def test_probation_wage_only_claim_keeps_wage_source():
    item = RiskItemOut("c", "LEGAL_VIOLATION", ["PROBATION"], ["BLLD2019:art26"],
                       "SUPPORTED", "Mức lương thử việc chỉ bằng 70% lương của công việc.")
    rows, _ = run(item, "Thử việc 30 ngày, mức lương bằng 70% lương của công việc.")
    assert rows[0].citation_ids == item.citation_ids
