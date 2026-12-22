import pytest
from app.risk.local_bounds import bound
from app.risk.local_obligations import obligation, target_key

PURPOSE = "để bảo đảm thực hiện hợp đồng lao động"
DEPOSIT = "Yêu cầu người lao động phải thực hiện biện pháp bảo đảm bằng tiền hoặc tài sản khác cho việc thực hiện hợp đồng lao động."
CUSTODY = "Giữ bản chính giấy tờ tùy thân, văn bằng, chứng chỉ của người lao động."
DISCIPLINE = "Phạt tiền, cắt lương thay việc xử lý kỷ luật lao động."
WAGE = "Tiền lương của người lao động trong thời gian thử việc do hai bên thỏa thuận nhưng ít nhất phải bằng 87% mức lương của công việc đó."


@pytest.mark.parametrize(
    "key,law,text,span,violation",
    [
        ("17:cl2", DEPOSIT, f"{PURPOSE}, bên B phải ký quỹ 700000 đồng", "phải ký quỹ", True),
        ("17:cl2", DEPOSIT, f"Bên B phải nộp tiền đặt cọc 45.000 đồng {PURPOSE}", "phải nộp tiền đặt cọc", True),
        ("17:cl1", CUSTODY, "Công ty lưu giữ bản chính chứng chỉ của người lao động cho đến khi hợp đồng chấm dứt", "lưu giữ bản chính", True),
        ("17:cl1", CUSTODY, "Công ty kiểm tra bản chính văn bằng rồi trả lại ngay cho người lao động", "trả lại ngay", False),
        ("127:cl2", DISCIPLINE, "Bên A phạt tiền thay vì xử lý kỷ luật", "phạt tiền", True),
        ("26", WAGE, "Tiền lương trong thời gian thử việc bằng 86,5% mức lương của công việc", "86,5%", True),
        ("26", WAGE, "Mức lương trong thời gian thử việc là 98% mức lương của công việc", "98%", False),
    ],
)
def test_changes_in_order_and_compared_values(key, law, text, span, violation):
    pk = "BLLD2019:art" + key
    assert target_key(text) == pk
    fact = obligation(text, pk, law)
    assert fact and fact.violation == violation
    assert fact.matches(text, {"quote": span, "previous": ""})
    assert not fact.matches(text, {"quote": "công việc", "previous": ""})
    for invalid in ("Không áp dụng " + law, law + " Trừ một số trường hợp.", ""):
        assert not obligation(text, pk, invalid)
    assert not obligation(text + " nếu hai bên đồng ý", pk, law)
    assert not obligation("Không bắt buộc " + text, pk, law)
    if key == "26" and violation:
        assert "87%" in fact.wording and not obligation(text, pk, law.replace("87%", "80%")).violation


@pytest.mark.parametrize(
    "text",
    [
        "Bên B phải đặt cọc 600000 đồng để thuê nhà",
        "Bên A trả lại tiền đặt cọc cho bên B",
        "Công ty không phạt tiền thay vì xử lý kỷ luật lao động",
        "Công ty giữ bản sao văn bằng của người lao động cho đến khi hợp đồng chấm dứt",
        "Tiền lương trong thời gian thử việc là 75% mức lương cơ sở",
    ],
)
def test_unrelated(text):
    assert not target_key(text)


def test_weekly_and_between_shifts():
    weekly = "Thời giờ làm việc bình thường không quá 08 giờ trong 01 ngày và không quá 44 giờ trong 01 tuần."
    hours = "Tổng thời gian làm việc bình thường mỗi tuần là 45 giờ, không tính làm thêm giờ."
    assert bound(hours, "BLLD2019:art105:cl1", weekly).violation
    assert not bound(hours.replace("không tính", "bao gồm"), "BLLD2019:art105:cl1", weekly)
    shift = "Người lao động làm việc theo ca được nghỉ ít nhất 10 giờ trước khi chuyển sang ca làm việc khác."
    rest = "Nhân viên được bố trí nghỉ 10 giờ trước khi chuyển ca khác."
    assert not bound(rest, "BLLD2019:art110", shift).violation
    assert bound(rest.replace("10", "08"), "BLLD2019:art110", shift).violation


@pytest.mark.asyncio
@pytest.mark.parametrize("retry,correct", [(0, False), (1, True), (1, False)])
async def test_retry_quotation(retry, correct):
    import json
    from types import SimpleNamespace

    from app.ai import risk_adapter as ra
    from app.ai.dev_local_client import DevLocalClient
    from app.ai.provider import InMemoryLedger

    calls = []

    def transport(url, body, timeout):
        calls.append(body)
        assert "canary@example.invalid" not in str(body)
        quote = "phải ký quỹ" if correct and len(calls) == 2 else "canary@example.invalid"
        if correct and len(calls) == 1:
            quote = "ký quỹ 700000 đồng"
        if correct and len(calls) == 2:
            assert "phải" in body["messages"][-1]["content"] and "700000" not in body["messages"][-1]["content"]
            assert "bắt buộc" in body["messages"][-1]["content"]
        return 200, {
            "message": {"content": json.dumps(dict(quote=quote, previous=""))},
            "done": True,
            "done_reason": "stop",
            "prompt_eval_count": 80,
            "eval_count": 20,
        }

    client = DevLocalClient(app_env="dev", transport=transport, low_memory=True)
    cfg = SimpleNamespace(
        APP_ENV="dev",
        DEV_LLM_PROVIDER="local",
        GEMINI_MODEL_ID="qwen3.5:4b",
        RISK_BATCH_SIZE=1,
        LLM_PARALLELISM=1,
        LLM_TIMEOUT_SECONDS=10,
        LLM_AUTO_RETRY=retry,
    )
    key = "BLLD2019:art17:cl2"
    item = ra.RiskItemIn("cl_0002", f"{PURPOSE}, bên B phải ký quỹ 700000 đồng.", ["OTHER"], [key])
    ledger = InMemoryLedger()
    result = await ra.analyze_risks("EMPLOYEE", [item], {key: ra.LegalCandidate(key, DEPOSIT)}, client, ledger, cfg)
    (row,) = result.items
    assert ledger.calls == len(calls) == 1 + retry
    assert ledger.in_tokens == 80 * (1 + retry)
    assert row.need_review is not correct and bool(row.citation_ids) == correct
    assert "canary" not in row.explanation


@pytest.mark.parametrize("ban", ["nghiêm cấm", "không được", "cấm việc", "nghiêm cấm việc áp dụng hình thức"])
def test_ban_is_not_a_monetary_penalty(ban):
    text = f"Nhân danh công ty, doanh nghiệp {ban} phạt tiền thay việc xử lý kỷ luật lao động."
    key = "BLLD2019:art127:cl2"
    assert not obligation(text, key, DISCIPLINE)
    sentence = text.split(", ")[1]
    rule = obligation(sentence, key, DISCIPLINE)
    assert rule and not rule.violation
    assert not rule.matches(sentence, dict(quote="phạt tiền", previous=""))
    assert rule.matches(sentence, dict(quote=ban + " phạt tiền", previous=""))
    assert not obligation(sentence + " Tuy nhiên công ty vẫn phạt tiền.", key, DISCIPLINE)
    assert not obligation("Công ty không " + sentence, key, DISCIPLINE)


@pytest.mark.asyncio
async def test_numeric_span_is_not_replaced_by_a_model_opinion(caplog):
    import json
    from types import SimpleNamespace

    from app.ai import risk_adapter as ra
    from app.ai.dev_local_client import DevLocalClient
    from app.ai.provider import InMemoryLedger

    calls = []

    def transport(url, body, timeout):
        calls.append(body)
        payload = {"quote": "8 giờ", "previous": ""}
        if len(calls) > 2:
            payload = {"items": [], "schema_version": "risk_output_v2"}
        return 200, {"message": {"content": json.dumps(payload)}, "done": True, "done_reason": "stop", "prompt_eval_count": 21, "eval_count": 9}

    cfg = SimpleNamespace(
        APP_ENV="dev",
        DEV_LLM_PROVIDER="local",
        GEMINI_MODEL_ID="qwen3.5:4b",
        RISK_BATCH_SIZE=1,
        LLM_PARALLELISM=1,
        LLM_TIMEOUT_SECONDS=10,
        LLM_AUTO_RETRY=1,
    )
    key = "BLLD2019:art105:cl1"
    item = ra.RiskItemIn("cl_0002", "Thời giờ làm việc bình thường là 58 giờ mỗi tuần.", ["OTHER"], [key])
    law = "Thời giờ làm việc bình thường không quá 08 giờ trong 01 ngày và không quá 48 giờ trong 01 tuần."
    client = DevLocalClient(app_env="dev", transport=transport, low_memory=True)
    ledger = InMemoryLedger()
    result = await ra.analyze_risks("EMPLOYEE", [item], {key: ra.LegalCandidate(key, law)}, client, ledger, cfg)
    assert ledger.calls == len(calls) == 2
    (row,) = result.items
    assert row.need_review and row.evidence_status == "INSUFFICIENT_EVIDENCE" and not row.citation_ids
    assert "stage=risk" in caplog.text
    assert "58 giờ" not in caplog.text
