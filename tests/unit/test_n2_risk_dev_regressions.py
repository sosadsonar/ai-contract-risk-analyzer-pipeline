from datetime import date
from functools import partial
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import pytest
import requests
from app.ai.dev_local_client import DevLocalClient
from app.ai.provider import InMemoryLedger, call_with_retry
from app.ai.risk_adapter import RiskItemOut
from app.core.config import Settings
from app.core.enums import Stage
from app.domain.errors import AiProviderError, AiTimeout, ValidationReject
from app.pipeline import PipelineDeps, analyze
from app.privacy.masker import mask
from app.risk.citation_validator import validate_citations


@pytest.mark.parametrize("period", ["03 ngày làm việc", "30 ngày", "5 tháng"])
def test_notice_duration_survives_org_detection(period):
    text = f"Người lao động phải báo trước cho công ty {period}."
    assert mask(text, preserve_notice_duration=True).masked_text == text
    assert mask(text).masked_text != text


@pytest.mark.parametrize(("text", "name"), [
    ("Tên công ty: Công ty TNHH 3 Miền.", "3 Miền"),
    ("Phải báo trước cho Công ty TNHH 3 Ngày.", "3 Ngày"),
])
def test_organization_with_numeric_name_prefix_still_masked(text, name):
    result = mask(text, preserve_notice_duration=True)
    assert "<ORG>" in result.masked_text
    assert name not in result.masked_text
    assert len(result.masked_text) == len(text)


async def test_notice_preservation_requires_a_matching_demo_fixture():
    fixture = Path(__file__).resolve().parents[2] / "scripts/n2_risk_dev/fixtures/TERM-02_input.docx"
    raw = fixture.read_bytes()
    cfg = Settings(_env_file=None, APP_ENV="dev")
    kwargs = dict(session_id="n2-offline-fixture", analysis_date=date(2026, 12, 6), stop_after=Stage.PII_MASKING)

    regular = PipelineDeps(cfg, None, None)
    normal = await analyze(raw, fixture.name, "EMPLOYEE", deps=regular, **kwargs)
    assert "báo trước cho công ty 30 ngày" not in normal.masking.masked_text

    demo = PipelineDeps(cfg, None, None, synthetic_fixture_hashes=frozenset({sha256(raw).hexdigest()}))
    verified = await analyze(raw, fixture.name, "EMPLOYEE", deps=demo, **kwargs)
    assert "báo trước cho công ty 30 ngày" in verified.masking.masked_text

    with pytest.raises(ValidationReject, match="N2_DEMO_FIXTURE_REQUIRED"):
        await analyze(raw + b"unlisted", fixture.name, "EMPLOYEE", deps=demo, **kwargs)


@pytest.mark.parametrize(("failure", "domain_error", "ledger_error"), [
    (requests.ReadTimeout, AiTimeout, "timeout"),
    (requests.ConnectionError, AiProviderError, "network"),
    (None, AiProviderError, "http:503"),
])
async def test_demo_transport_errors_follow_provider_retry(monkeypatch, failure, domain_error, ledger_error):
    runner = Path(__file__).resolve().parents[2] / "scripts/n2_risk_dev"
    monkeypatch.syspath_prepend(str(runner))
    import demo

    def bad_response(*args, **kwargs):
        if failure:
            raise failure("simulated request error")
        response = requests.Response()
        response.status_code = 503
        return response

    monkeypatch.setattr(demo, "request", bad_response)
    model = "qwen3.5:4b"
    provider = DevLocalClient(app_env="dev", base_url=demo.BASE_URL,
                              transport=partial(demo.ollama_transport, model=model))
    ledger = InMemoryLedger()
    with pytest.raises(domain_error):
        await call_with_retry(provider, ledger, model_id=model, messages=[], response_schema={},
                              timeout_s=1, max_retries=1)
    assert ledger.calls == 2
    assert ledger.errors == [ledger_error, ledger_error]


@pytest.mark.parametrize("originals", [[], ["đoạn mục tiêu", "đoạn mục tiêu lặp lại"]])
def test_demo_marks_missing_or_ambiguous_target_as_hold(monkeypatch, originals):
    runner = Path(__file__).resolve().parents[2] / "scripts/n2_risk_dev"
    monkeypatch.syspath_prepend(str(runner))
    from demo import check_result

    result = {"clauses": [{"original_text": text} for text in originals]}
    assert check_result(result, "đoạn mục tiêu", {"expected": "CONTROL"}) is False


@pytest.mark.parametrize(("explanation", "expected"), [
    ("Công ty giữ bản chính bằng tốt nghiệp của người lao động.", True),
    ("Công ty giữ bản chính VĂN BẰNG  TỐT NGHIỆP.", True),
    ("Công ty giữ bản chính giấy tờ tùy thân.", False),
    ("Công ty giữ bản chính giấy tờ tuỳ thân, gồm bằng tốt nghiệp.", False),
    ("Công ty giữ bản chính giấy tờ của người lao động.", False),
])
def test_demo_grades_the_document_actually_held_in_brd03(monkeypatch, explanation, expected):
    runner = Path(__file__).resolve().parents[2] / "scripts/n2_risk_dev"
    monkeypatch.syspath_prepend(str(runner))
    from demo import check_result

    text = "Công ty giữ bản chính bằng tốt nghiệp."
    result = {
        "canonical_text": text,
        "clauses": [{"original_text": text, "clause_id": "cl_0001", "start_char": 0, "end_char": len(text)}],
        "risks": [{
            "clause_id": "cl_0001", "risk_labels": ["DEPOSIT_DOCUMENT_HELD"],
            "citation_ids": ["BLLD2019:art17:cl1"], "evidence_status": "SUPPORTED",
            "explanation": explanation,
        }],
    }
    fixture = {"expected": "RISK", "label": "DEPOSIT_DOCUMENT_HELD", "support": ["BLLD2019:art17:cl1"]}
    assert check_result(result, "giữ bản chính bằng tốt nghiệp", fixture) is expected


@pytest.mark.parametrize(("label", "clause", "wrong", "right"), [
    ("TERMINATION_GROUNDS_NOTICE", "NLĐ đơn phương chấm dứt, báo trước 03 ngày.", "art20:cl2:ptc", "art35:cl1"),
    ("PROBATION", "Thử việc một lần trong 45 ngày, lương thử việc bằng 70%.", "art20:cl2:ptc", "art26"),
    ("PENALTY_DEDUCTION_DAMAGES", "Công ty phạt tiền để xử lý kỷ luật.", "art17:cl3", "art127:cl2"),
])
def test_scope_guard_filters_effective_but_irrelevant_citation(label, clause, wrong, right):
    wrong_id, right_id = ("BLLD2019:" + part for part in (wrong, right))
    candidates = {"cl_0001": [wrong_id, right_id]}
    effective = {
        citation: SimpleNamespace(citation_id=citation)
        for citation in candidates["cl_0001"]
    }
    items = [
        RiskItemOut("cl_0001", "LEGAL_VIOLATION", [label], [wrong_id], "SUPPORTED",
                    "Điều khoản có dấu hiệu vi phạm trong phạm vi đang xét."),
        RiskItemOut("cl_0001", "LEGAL_VIOLATION", [label], [wrong_id, right_id], "SUPPORTED",
                    "Điều khoản có dấu hiệu vi phạm trong phạm vi đang xét."),
    ]
    result, stats = validate_citations(items, candidates, effective, clause_texts={"cl_0001": clause})
    assert result[0].citation_ids == []
    assert result[0].evidence_status == "INSUFFICIENT_EVIDENCE"
    assert result[1].citation_ids == [right_id]
    assert result[1].evidence_status == "SUPPORTED"
    assert stats.out_of_scope == 2


@pytest.mark.parametrize(("label", "clause", "reference"), [
    ("CONTRACT_TERM_TYPE", "Người lao động chấm dứt hợp đồng thì báo trước 30 ngày.", "BLLD2019:art20:cl2:ptc"),
    ("WORKING_HOURS_OVERTIME", "Nhắc nhở tuân thủ giờ làm việc, không phạt tiền.", "BLLD2019:art21:cl1:ptg"),
    ("DEPOSIT_DOCUMENT_HELD", "Công ty khấu trừ lương khi người lao động có vi phạm.", "BLLD2019:art17:cl3"),
])
def test_misclassified_clause_cannot_keep_unrelated_citation(label, clause, reference):
    item = RiskItemOut("cl_0001", "LEGAL_VIOLATION", [label], [reference], "SUPPORTED", "Điều khoản vi phạm.")
    result, stats = validate_citations(
        [item], {"cl_0001": [reference]}, {reference: SimpleNamespace(citation_id=reference)},
        clause_texts={"cl_0001": clause},
    )
    assert result[0].citation_ids == []
    assert result[0].evidence_status == "INSUFFICIENT_EVIDENCE"
    assert result[0].need_review
    assert result[0].explanation != item.explanation
    assert stats.out_of_scope == 1


@pytest.mark.parametrize(("label", "text", "old_value", "risky_value"), [
    ("CONTRACT_TERM_TYPE",
     "Người lao động làm công việc kiểm kê thông thường, theo hợp đồng lao động xác định thời hạn 24 tháng. "
     "Nếu đơn phương chấm dứt hợp đồng vì lý do cá nhân và không thuộc trường hợp được miễn báo trước, "
     "người lao động phải báo trước cho công ty 30 ngày.", "30 ngày", "03 ngày làm việc"),
    ("PROBATION",
     "Công việc yêu cầu trình độ cao đẳng. Hai bên thỏa thuận thử việc một lần trong 45 ngày. "
     "Lương thử việc bằng 100% mức lương của chính công việc này.", "100%", "70%"),
    ("WORKING_HOURS_OVERTIME",
     "Khi người lao động đi muộn, công ty nhắc nhở người lao động tuân thủ giờ làm việc. "
     "Công ty không phạt tiền, không cắt lương.", "không phạt tiền", "phạt tiền"),
])
def test_closed_control_removes_only_the_contradicted_warning(label, text, old_value, risky_value):
    item = RiskItemOut("cl_0003", "LEGAL_VIOLATION", [label], [], "INSUFFICIENT_EVIDENCE", "Cảnh báo thử.")
    items, stats = validate_citations([item], {}, {}, clause_texts={"cl_0003": text})
    assert items == []
    assert stats.contradicted_by_clause == 1
    for changed in [text.replace(old_value, risky_value), text + " Công ty được phạt nếu phát sinh thêm vi phạm."]:
        items, stats = validate_citations([item], {}, {}, clause_texts={"cl_0003": changed})
        assert items == [item]
        assert stats.contradicted_by_clause == 0


def test_missing_probation_wage_ratio_is_not_a_closed_control():
    item = RiskItemOut("cl_0003", "LEGAL_VIOLATION", ["PROBATION"], [], "INSUFFICIENT_EVIDENCE", "Cảnh báo thử.")
    clause = ("Công việc yêu cầu trình độ cao đẳng. Hai bên thỏa thuận thử việc một lần trong 45 ngày. "
              "Lương thử việc là 7.000.000 đồng/tháng.")
    items, _ = validate_citations([item], {}, {}, clause_texts={"cl_0003": clause})
    assert items == [item]


def test_closed_notice_control_removes_mislabeled_probation_even_with_notice_citation():
    clause = (
        "Điều 2. Điều khoản thỏa thuận\n"
        "Người lao động làm công việc kiểm kê thông thường, theo hợp đồng lao động xác định thời hạn 24 tháng. "
        "Nếu đơn phương chấm dứt hợp đồng vì lý do cá nhân và không thuộc trường hợp được miễn báo trước, "
        "người lao động phải báo trước cho công ty 30 ngày."
    )
    cid = "BLLD2019:art35:cl1"
    warning = RiskItemOut("cl_0003", "LEGAL_VIOLATION", ["PROBATION"], [cid], "SUPPORTED",
                          "Điều khoản có rủi ro về thời hạn báo trước.")
    candidates, effective = {"cl_0003": [cid]}, {cid: SimpleNamespace(citation_id=cid)}
    result, stats = validate_citations([warning], candidates, effective, clause_texts={"cl_0003": clause})
    assert result == []
    assert stats.contradicted_by_clause == 1
    result, _ = validate_citations([warning], candidates, effective,
                                   clause_texts={"cl_0003": clause + " Lương thử việc là 70%."})
    assert len(result) == 1


@pytest.mark.parametrize(("text", "secondary", "expected_label", "citation", "wrong", "right"), [
    (
        "Điều 2. Thử việc\nCông việc yêu cầu trình độ cao đẳng. "
        "Hai bên thỏa thuận thử việc một lần trong 45 ngày. "
        "Lương thử việc bằng 70% mức lương của chính công việc này.",
        "WAGE_AMOUNT_COMPONENTS", "PROBATION", "BLLD2019:art26", "lương tối thiểu vùng", "70%",
    ),
    (
        "Điều 2. Điều khoản thỏa thuận\nMỗi lần người lao động đi muộn, công ty phạt 200.000 đồng để xử lý "
        "kỷ luật lao động. Đây là khoản phạt cố định, áp dụng kể cả khi không có thiệt hại tài sản.",
        "DISCIPLINE_OBLIGATION", "PENALTY_DEDUCTION_DAMAGES", "BLLD2019:art127:cl2", "khấu trừ", "200.000 đồng",
    ),
])
def test_supported_single_issue_removes_duplicate_label_and_grounds_explanation(
    text, secondary, expected_label, citation, wrong, right,
):
    explain = f"Điều khoản có vấn đề về lương thử việc hoặc {wrong}."
    item = RiskItemOut("cl_0003", "LEGAL_VIOLATION", [expected_label, secondary], [citation], "SUPPORTED", explain)
    candidates = {"cl_0003": [citation]}
    effective = {citation: SimpleNamespace(citation_id=citation)}
    items, _ = validate_citations([item], candidates, effective, clause_texts={"cl_0003": text})
    assert items[0].risk_labels == [expected_label]
    assert items[0].citation_ids == [citation]
    assert items[0].evidence_status == "SUPPORTED"
    assert wrong not in items[0].explanation
    assert right in items[0].explanation
    multi_issue = text + " Công ty đồng thời khấu trừ 40% lương tháng và không công khai tiêu chí kỷ luật."
    items, _ = validate_citations([item], candidates, effective, clause_texts={"cl_0003": multi_issue})
    assert items[0].risk_labels == [expected_label, secondary]



@pytest.mark.parametrize(("suffix", "expect_grounded"), [
    ("", True),
    (" Công ty còn yêu cầu giao bản chính căn cước.", False),
])
def test_demo_diploma_explanation_is_grounded_in_the_whole_clause(suffix, expect_grounded):
    clause = ("Điều 2. Điều khoản thỏa thuận\n"
              "Người lao động giao bản chính bằng tốt nghiệp để công ty giữ trong suốt thời gian làm việc.")
    cid = "BLLD2019:art17:cl1"
    warning = RiskItemOut("cl_0003", "LEGAL_VIOLATION", ["DEPOSIT_DOCUMENT_HELD"], [cid], "SUPPORTED",
                          "Công ty yêu cầu giao bản chính giấy tờ tùy thân.")
    candidates = {"cl_0003": [cid]}
    effective = {cid: SimpleNamespace(citation_id=cid)}
    risks, _ = validate_citations([warning], candidates, effective, clause_texts={"cl_0003": clause + suffix})
    assert len(risks) == 1
    assert risks[0].citation_ids == [cid]
    assert ("bản chính bằng tốt nghiệp" in risks[0].explanation) is expect_grounded
    assert ("giấy tờ tùy thân" in risks[0].explanation) is not expect_grounded

    ungrounded, _ = validate_citations([warning], candidates, effective)
    assert ungrounded == [warning]
    unsupported, _ = validate_citations([warning], {}, effective, clause_texts={"cl_0003": clause})
    assert unsupported[0].evidence_status == "INSUFFICIENT_EVIDENCE"
    assert unsupported[0].explanation == warning.explanation


@pytest.mark.parametrize(("additional_text", "expected_count"), [
    ("", 0),
    (" Công ty được tự đổi loại hợp đồng sau một tháng.", 1),
])
def test_demo_job_only_clause_does_not_support_a_term_warning(additional_text, expected_count):
    clause = "Điều 1. Công việc\nNgười lao động làm công việc kiểm kê tại kho của công ty."
    warning = RiskItemOut("cl_0002", "UNFAVORABLE", ["CONTRACT_TERM_TYPE"], [], "INSUFFICIENT_EVIDENCE",
                          "Mô tả công việc không ghi rõ loại hợp đồng hay thời hạn.")
    risks, stats = validate_citations([warning], {}, {}, clause_texts={"cl_0002": clause + additional_text})
    assert len(risks) == expected_count
    assert stats.out_of_scope == 1 - expected_count

    ungrounded, _ = validate_citations([warning], {}, {})
    assert ungrounded == [warning]
    cid = "BLLD2019:art20:cl1"
    supported = RiskItemOut("cl_0002", "LEGAL_VIOLATION", ["CONTRACT_TERM_TYPE"], [cid], "SUPPORTED",
                            "Điều khoản có căn cứ độc lập cần rà.")
    cited, _ = validate_citations([supported], {"cl_0002": [cid]}, {cid: SimpleNamespace(citation_id=cid)},
                                 clause_texts={"cl_0002": clause})
    assert cited == [supported]
