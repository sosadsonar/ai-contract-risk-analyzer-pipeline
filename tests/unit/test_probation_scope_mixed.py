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


def test_mixed_claim_needs_separate_active_evidence_after_filtering():
    duration = "BLLD2019:art25:cl2"
    wage = "BLLD2019:art26"
    both = [duration, wage]
    source = {"c": "Thử việc 90 ngày và trả lương thử việc 70%."}
    claim = "Thời gian thử việc 90 ngày vượt giới hạn 60 ngày và lương thử việc chỉ 70%."
    for refs, allowed, active in [
        ([duration], both, both), ([wage], both, both), (both, [duration], both), (both, both, [wage]),
        (both, both, []), (["BLLD2019:art24", wage], ["BLLD2019:art24", wage], ["BLLD2019:art24", wage]),
    ]:
        item = RiskItemOut("c", "LEGAL_VIOLATION", ["PROBATION"], refs, "SUPPORTED", claim)
        for kwargs in ({"clause_texts": source}, {"masked_clause_texts": source}):
            rows, _ = validate_citations([item], {"c": allowed}, dict.fromkeys(active), **kwargs)
            assert rows[0].evidence_status == "INSUFFICIENT_EVIDENCE" and rows[0].need_review
            assert not rows[0].citation_ids and rows[0].explanation != claim

    item = RiskItemOut("c", "LEGAL_VIOLATION", ["PROBATION"], both, "SUPPORTED", claim)
    rows, _ = validate_citations([item], {"c": both}, dict.fromkeys(both), clause_texts=source)
    assert rows[0].evidence_status == "SUPPORTED" and rows[0].citation_ids == both


def test_incidental_wage_does_not_require_a_wage_citation():
    refs = ["BLLD2019:art25:cl2"]
    claim = "Thời gian thử việc 90 ngày vượt giới hạn 60 ngày. Mức lương được giữ nguyên."
    item = RiskItemOut("c", "LEGAL_VIOLATION", ["PROBATION"], refs, "SUPPORTED", claim)
    rows, _ = validate_citations([item], {"c": refs}, dict.fromkeys(refs),
                                 clause_texts={"c": "Thử việc 90 ngày, hưởng đủ mức lương."})
    assert rows[0].evidence_status == "SUPPORTED" and rows[0].citation_ids == refs


def test_short_pay_assertions_require_active_wage_evidence():
    source = {"c": "Công việc yêu cầu cao đẳng. Thử việc 90 ngày và trả lương thử việc 70%."}
    duration, wage = "BLLD2019:art25:cl2", "BLLD2019:art26"
    for phrase in ("lương chỉ 70%, thấp hơn mức quy định", "tiền lương 70 %", "lương dưới mức quy định",
                   "mức trả chỉ 70%", "lương thử việc chỉ 70%",
                   "lương chỉ đạt 70%, thấp hơn mức quy định", "lương thực nhận tương ứng 70,5 %",
                   "lương đang ở mức thấp hơn quy định"):
        claim = f"Thời gian thử việc 90 ngày vượt giới hạn 60 ngày và {phrase}."
        for local in (False, True):
            for refs, active in [([duration], [duration]), ([duration, wage], [duration])]:
                item = RiskItemOut("c", "LEGAL_VIOLATION", ["PROBATION"], refs, "SUPPORTED", claim)
                rows, _ = validate_citations([item], {"c": refs}, dict.fromkeys(active),
                                             masked_clause_texts=source, local_scope=local)
                row, = rows
                assert row.evidence_status == "INSUFFICIENT_EVIDENCE" and row.need_review
                assert not row.citation_ids and row.explanation != claim


def test_wage_percentage_after_comma_is_not_a_new_subject():
    source = {"c": "Công việc yêu cầu cao đẳng. Thử việc 90 ngày và trả lương thử việc 70%."}
    ref = "BLLD2019:art25:cl2"
    for ending, supported in [
        ("Lương thử việc thấp, chỉ bằng 70%.", False),
        ("Lương thử việc thấp, chỉ đạt 70%.", False),
        ("Lương thấp, chỉ 70%.", False),
        ("Lương thử việc, tương ứng với 70,5 %.", False),
        ("Lương thử việc, hiệu suất đạt 70%.", True),
        ("Lương giữ nguyên, hiệu suất đạt 70%.", True),
        ("Lương giữ nguyên, thưởng chỉ bằng 70%.", True),
    ]:
        claim = "Thời gian thử việc 90 ngày vượt giới hạn 60 ngày. " + ending
        item = RiskItemOut("c", "LEGAL_VIOLATION", ["PROBATION"], [ref], "SUPPORTED", claim)
        for local in (False, True):
            rows, _ = validate_citations(
                [item], {"c": [ref]}, {ref: None}, masked_clause_texts=source, local_scope=local,
            )
            assert (rows[0].evidence_status == "SUPPORTED") == supported
            if not supported:
                assert rows[0].need_review and not rows[0].citation_ids


def test_short_pay_statement_with_both_sources_and_unrelated_numbers():
    text = "Thử việc 90 ngày, nhận lương thử việc 70%."
    claim = "Thời gian thử việc 90 ngày vượt 60 ngày và lương chỉ 70%."
    refs = ["BLLD2019:art25:cl2", "BLLD2019:art26"]
    item = RiskItemOut("c", "LEGAL_VIOLATION", ["PROBATION"], refs, "SUPPORTED", claim)
    rows, _ = validate_citations([item], {"c": refs}, dict.fromkeys(refs), masked_clause_texts={"c": text})
    assert rows[0].evidence_status == "SUPPORTED" and rows[0].citation_ids == refs
    for other in ("hiệu suất đạt 70%", "lương giữ nguyên. Hiệu suất đạt 70%", "thưởng chỉ 70%",
                  "lương giữ nguyên và hiệu suất đạt 70%", "mức lương giữ nguyên, doanh số đạt 70%",
                  "lương giữ nguyên, hiệu suất đạt 85%"):
        assert "art26" not in scope(text, f"Thời gian thử việc 90 ngày vượt 60 ngày, {other}.")
