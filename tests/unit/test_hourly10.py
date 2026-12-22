from types import SimpleNamespace

import pytest
from app.risk.regional import hourly_comparison


def test_hourly_needs_same_decree_and_explicit_unit():
    ids = ["ND399_2026:art3:cl1", "ND399_2026:art4:cl2"]
    rule = ("Điều 4. Áp dụng mức lương tối thiểu 2. Mức lương tối thiểu giờ là mức lương thấp nhất làm cơ sở để thỏa thuận "
            "và trả lương đối với người lao động áp dụng hình thức trả lương theo giờ, bảo đảm mức lương theo công việc hoặc "
            "chức danh của người lao động làm việc trong một giờ và hoàn thành định mức lao động hoặc công việc đã thỏa thuận "
            "không được thấp hơn mức lương tối thiểu giờ.")
    table = "Vùng | Mức lương tối thiểu tháng (Đơn vị: đồng/tháng) | Mức lương tối thiểu giờ (Đơn vị: đồng/giờ)"
    table += "".join(f"\nVùng {k} | {v}.000.000 | 2{v}.000" for k, v in zip(("I", "II", "III", "IV"), (6, 5, 4, 3), strict=True))
    catalog = {ids[0]: SimpleNamespace(content=table), ids[1]: SimpleNamespace(content=rule)}
    target = ("3) Bên B làm việc tại vùng II, nhận lương theo giờ. Mức lương theo công việc là 24.999 đồng/giờ "
              "khi làm việc trong một giờ và hoàn thành công việc đã thỏa thuận.")
    low = hourly_comparison(target, ids, catalog)
    assert low.minimum == 25000 and low.violation
    assert low.matches(target, {"quote": target, "previous": ""})
    assert not low.matches(target, {"quote": "24.999 đồng/giờ", "previous": ""})
    assert not hourly_comparison(target.replace("24.999", "25.000"), ids, catalog).violation
    for old, new in [("đồng/giờ", "đồng/tháng"), ("theo giờ", "theo tháng"), ("một giờ", "hai giờ"), ("vùng II", "vùng V")]:
        assert not hourly_comparison(target.replace(old, new), ids, catalog)
    assert not hourly_comparison(target, ids[:1], catalog)
    assert not hourly_comparison(target, [*ids, "ND293_2025:art3:cl1"], catalog)
    catalog[ids[1]].content = rule.replace("không được", "được")
    assert not hourly_comparison(target, ids, catalog)

SAMPLE = ("2. Người lao động làm việc tại vùng II, hưởng lương theo giờ. Mức lương theo công việc là 24.400 đồng/giờ "
          "khi làm việc trong một giờ và hoàn thành công việc đã thỏa thuận.")


def test_regional_query_does_not_rank_by_offered_price():
    from app.pipeline import _dev_retrieval_query

    cfg = SimpleNamespace(APP_ENV="dev", DEV_LLM_PROVIDER="local")
    labels = ["COMPENSATION_BENEFITS"]
    q = _dev_retrieval_query(cfg, SAMPLE, labels)
    assert "tối thiểu giờ" in q[0] and q[1] == labels
    assert q == _dev_retrieval_query(cfg, SAMPLE.replace("24.400", "32.100"), labels)
    mixed = SAMPLE + " Thỏa thuận khác áp dụng vào thứ Bảy."
    assert _dev_retrieval_query(cfg, mixed, labels)[0] == mixed
    cfg.DEV_LLM_PROVIDER = "gemini"
    assert _dev_retrieval_query(cfg, SAMPLE, labels)[0] == SAMPLE


@pytest.mark.asyncio
async def test_no_table_no_invented_wage_threshold():
    from app.ai import risk_adapter as ra
    from app.ai.dev_local_client import DevLocalClient
    from app.ai.provider import InMemoryLedger

    def transport(*args):
        pytest.fail("missing table cannot support a pay comparison")

    provider = DevLocalClient(app_env="dev", transport=transport, low_memory=True)
    cfg = SimpleNamespace(APP_ENV="dev", DEV_LLM_PROVIDER="local", GEMINI_MODEL_ID="qwen3.5:4b",
                          RISK_BATCH_SIZE=1, LLM_PARALLELISM=1, LLM_TIMEOUT_SECONDS=10, LLM_AUTO_RETRY=1)
    keys = ["ND293_2025:art4:cl2", "BLLD2019:art91:cl2"]
    catalog = {k: ra.LegalCandidate(k, "Mức lương tối thiểu theo vùng.") for k in keys}
    item = ra.RiskItemIn("cl_0001", SAMPLE, ["COMPENSATION_BENEFITS"], keys)
    output = await ra.analyze_risks("EMPLOYEE", [item], catalog, provider, InMemoryLedger(), cfg)
    assert len(output.items) == 1
    row = output.items[0]
    assert row.need_review and row.evidence_status == "INSUFFICIENT_EVIDENCE" and not row.citation_ids
