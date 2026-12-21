from types import SimpleNamespace

import pytest
from app.result.drafts import project

KEY = "ND399_2026"
IDS = [KEY + ":art3:cl1", KEY + ":art4:cl1"]
TABLE = """Vùng | Mức lương tối thiểu tháng (Đơn vị: đồng/tháng) | Mức lương tối thiểu giờ (Đơn vị: đồng/giờ)
Vùng I | 6.020.000 | 28.000
Vùng II | 5.850.000 | 24.000
Vùng III | 4.220.000 | 22.000
Vùng IV | 3.990.000 | 18.000"""
RULE = ("Điều 4. Áp dụng mức lương tối thiểu 1. Mức lương tối thiểu tháng là mức lương thấp nhất làm cơ sở để thỏa thuận và "
        "trả lương đối với người lao động áp dụng hình thức trả lương theo tháng, bảo đảm mức lương theo công việc hoặc chức danh "
        "của người lao động làm việc đủ thời giờ làm việc bình thường trong tháng và hoàn thành định mức lao động hoặc công việc "
        "đã thỏa thuận không được thấp hơn mức lương tối thiểu tháng.")
TEXT = ("2) Nhân viên làm việc tại vùng III, hưởng lương theo tháng. Mức lương theo công việc là 4.100.000 đồng/tháng "
        "khi làm đủ thời giờ làm việc bình thường trong tháng và hoàn thành công việc đã thỏa thuận.")


def draft(t, rules, ids=IDS, *, area=None):
    sources = [dict(citation_id=k, document_name="Nghị định số 399/2026/NĐ-CP", article=str(i), clause="1", content=law)
               for i, (k, law) in enumerate(zip(ids, rules), 3)]
    label = "WAGE_AMOUNT_COMPONENTS"
    risk = dict(clause_id="c", citation_ids=ids, risk_labels=[label], risk_basis=[dict(label=label, basis_type="LEGAL_VIOLATION")],
                severity="HIGH", evidence_status="SUPPORTED")
    result = project(dict(role="EMPLOYEE", clauses=[dict(clause_id="c", original_text=t)], citations=sources, risks=[risk]), area=area)
    return result["risks"][0].get("recommendation")


def test_new_minimum_comes_from_correct_monthly_column_and_active_pair():
    assert "4.220.000 đồng/tháng" in draft(TEXT, [TABLE, RULE])["suggested_text"]
    assert not draft(TEXT.replace("III", "IV"), [TABLE, RULE])
    assert not draft(TEXT, [TABLE.replace("4.220.000", "4.100.000"), RULE])
    assert not draft(TEXT, [TABLE, RULE.replace("không được", "được")])
    assert not draft(TEXT, [TABLE.replace("đồng/tháng", "đồng/giờ"), RULE])
    assert not draft(TEXT, [TABLE, RULE], [IDS[0], "ND293_2025:art4:cl1"])


@pytest.mark.parametrize("variant", [TEXT.replace("tại vùng III", "tạm thời ở vùng III"), TEXT.replace("khi làm đủ", "khi chưa làm đủ"),
                                    TEXT.replace("tháng.", "giờ."), TEXT + " Công ty có nghĩa vụ khác."])
def test_no_monthly_draft_if_conditions_are_missing(variant):
    assert not draft(variant, [TABLE, RULE])


def test_quote_requires_both_region_and_pay_in_the_source():
    from app.risk.regional import monthly_comparison

    catalog = {key: SimpleNamespace(content=content) for key, content in zip(IDS, [TABLE, RULE])}
    fact = monthly_comparison(TEXT, IDS, catalog)
    assert fact.violation and "4.220.000" in fact.reason
    assert fact.matches(TEXT, {"quote": TEXT[3:TEXT.index(" khi")], "previous": ""})
    assert not fact.matches(TEXT, {"quote": "4.100.000 đồng/tháng", "previous": ""})
    assert not fact.matches(TEXT, {"quote": TEXT.replace("III", "II"), "previous": ""})
    assert not monthly_comparison(TEXT, IDS[:1], catalog)


@pytest.mark.asyncio
async def test_retry_requests_both_values_without_echoing_an_untrusted_quote():
    import json

    from app.ai import risk_adapter as ra
    from app.ai.dev_local_client import DevLocalClient
    from app.ai.provider import InMemoryLedger

    calls = []

    def transport(url, payload, timeout):
        calls.append(payload)
        if len(calls) == 2:
            feedback = payload["messages"][-1]["content"].casefold()
            assert "vùng" in feedback and "đồng/tháng" in feedback and "canary@" not in feedback
        quote = "canary@example.invalid" if len(calls) == 1 else TEXT[3:TEXT.index(" khi")]
        return 200, {"message": {"content": json.dumps(dict(quote=quote, previous=""))}, "done": True,
                     "done_reason": "stop", "prompt_eval_count": 95, "eval_count": 22}

    provider = DevLocalClient(app_env="dev", transport=transport, low_memory=True)
    cfg = SimpleNamespace(APP_ENV="dev", DEV_LLM_PROVIDER="local", GEMINI_MODEL_ID="qwen3.5:4b",
                          RISK_BATCH_SIZE=1, LLM_PARALLELISM=1, LLM_TIMEOUT_SECONDS=10, LLM_AUTO_RETRY=1)
    catalog = {k: ra.LegalCandidate(k, v) for k, v in zip(IDS, [TABLE, RULE])}
    output = await ra.analyze_risks("EMPLOYEE", [ra.RiskItemIn("cl_0001", TEXT, ["OTHER"], IDS)], catalog, provider, InMemoryLedger(), cfg)
    assert len(calls) == 2 and output.items[0].citation_ids == IDS and not output.items[0].need_review


@pytest.mark.asyncio
@pytest.mark.parametrize("area", [
    {"status": "unresolved"}, {"status": "manual_review"}, {"status": "verify_unit"},
    {"status": "table_only", "region": "I"}, {"status": "incomplete_source"},
])
async def test_declared_pay_cannot_override_unverified_site(area):
    from app.ai import risk_adapter as ra
    from app.ai.dev_local_client import DevLocalClient
    from app.ai.provider import InMemoryLedger

    def transport(*args):
        pytest.fail("No model fallback for an unresolved or conflicting worksite")

    provider = DevLocalClient(app_env="dev", transport=transport, low_memory=True)
    cfg = SimpleNamespace(APP_ENV="dev", DEV_LLM_PROVIDER="local", GEMINI_MODEL_ID="qwen3.5:4b",
                          RISK_BATCH_SIZE=1, LLM_PARALLELISM=1, LLM_TIMEOUT_SECONDS=10, LLM_AUTO_RETRY=1)
    catalog = {k: ra.LegalCandidate(k, v) for k, v in zip(IDS, [TABLE, RULE])}
    item = ra.RiskItemIn("cl_0001", TEXT, ["OTHER"], IDS, wage_area=area)
    output = await ra.analyze_risks("EMPLOYEE", [item], catalog, provider, InMemoryLedger(), cfg)
    row, = output.items
    assert row.need_review and row.evidence_status == "INSUFFICIENT_EVIDENCE" and not row.citation_ids
    assert not draft(TEXT, [TABLE, RULE], area=area)
