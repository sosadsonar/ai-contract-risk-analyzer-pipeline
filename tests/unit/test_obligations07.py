import pytest
from app.risk.local_obligations import obligation

TASKS = [
    ("BLLD2019:art61:cl2", "Thời hạn tập nghề không quá 04 tháng.", "Tập nghề để làm việc cho công ty trong 06 tháng.", "06 tháng", True),
    ("BLLD2019:art61:cl2", "Thời hạn tập nghề không quá 06 tháng.", "Tập nghề để làm việc cho công ty trong 06 tháng.", "06 tháng", False),
    (
        "BLLD2019:art61:cl3",
        "Người sử dụng lao động tuyển người vào học nghề, tập nghề để làm việc cho mình thì không được thu học phí.",
        "Bên A tuyển bên B vào tập nghề để làm việc cho mình và thu học phí 850.000 đồng.",
        "thu học phí",
        True,
    ),
    (
        "BLLD2019:art61:cl3",
        "Người sử dụng lao động tuyển người vào học nghề, tập nghề để làm việc cho mình thì không được thu học phí.",
        "Công ty tuyển nhân viên vào học nghề để làm việc cho công ty và không thu học phí.",
        "không thu học phí",
        False,
    ),
    (
        "BLLD2019:art122:cl1:ptd",
        "Việc xử lý kỷ luật lao động phải được ghi thành biên bản.",
        "Việc xử lý kỷ luật lao động không phải lập biên bản.",
        "không phải lập biên bản",
        True,
    ),
    (
        "BLLD2019:art122:cl1:ptd",
        "Việc xử lý kỷ luật lao động phải được ghi thành biên bản.",
        "Việc xử lý kỷ luật lao động phải được ghi thành biên bản.",
        "phải được ghi thành biên bản",
        False,
    ),
    (
        "BLLD2019:art122:cl2",
        "Không được áp dụng nhiều hình thức xử lý kỷ luật lao động đối với một hành vi vi phạm kỷ luật lao động.",
        "Bên A áp dụng hai hình thức kỷ luật đối với một hành vi vi phạm kỷ luật lao động.",
        "áp dụng hai hình thức",
        True,
    ),
    (
        "BLLD2019:art122:cl2",
        "Không được áp dụng nhiều hình thức xử lý kỷ luật lao động đối với một hành vi vi phạm kỷ luật lao động.",
        "Công ty không áp dụng nhiều hình thức kỷ luật đối với cùng một hành vi vi phạm.",
        "không áp dụng nhiều hình thức",
        False,
    ),
    (
        "ND337_2025:art4:cl2",
        "Hợp đồng lao động điện tử phải được gửi cho người lao động và người sử dụng lao động dưới hình thức thông điệp dữ liệu.",
        "Hợp đồng lao động điện tử không được gửi cho người lao động.",
        "không được gửi cho người lao động",
        True,
    ),
    (
        "ND356_2025:art6:cl3",
        "Bên kiểm soát dữ liệu cá nhân không được thiết lập phương thức mặc định đồng ý.",
        "Bên kiểm soát dữ liệu cá nhân mặc định đánh dấu sẵn ô đồng ý.",
        "mặc định đánh dấu sẵn ô đồng ý",
        True,
    ),
    (
        "ND356_2025:art6:cl4",
        "Đối với việc xin sự đồng ý xử lý dữ liệu cá nhân nhạy cảm, "
        "chủ thể dữ liệu phải được thông báo rằng dữ liệu cần xử lý là dữ liệu cá nhân nhạy cảm.",
        "Khi xin sự đồng ý xử lý dữ liệu cá nhân nhạy cảm, bên A không thông báo rằng đây là dữ liệu cá nhân nhạy cảm.",
        "không thông báo",
        True,
    ),
    (
        "ND374_2025:art4:cl1",
        "Người lao động đóng bằng 1% tiền lương tháng.",
        "Người lao động thuộc diện tham gia bảo hiểm thất nghiệp đóng bảo hiểm thất nghiệp bằng 1,5% tiền lương tháng.",
        "1,5%",
        True,
    ),
    (
        "ND374_2025:art4:cl1",
        "Người lao động đóng bằng 2% tiền lương tháng.",
        "Người lao động thuộc diện tham gia bảo hiểm thất nghiệp đóng bảo hiểm thất nghiệp bằng 2% tiền lương tháng.",
        "2%",
        False,
    ),
]


@pytest.mark.parametrize("key,law,text,quote,bad", TASKS)
def test_grounding(key, law, text, quote, bad):
    rule = obligation("2.5. " + text, key, law)
    assert rule and rule.violation is bad
    assert rule.matches(text, dict(quote=quote, previous=""))
    assert not rule.matches(text, dict(quote="suy diễn", previous=""))
    assert not rule.matches(text, dict(quote=quote, previous=quote))
    assert not obligation(text + " Trừ trường hợp đặc biệt.", key, law)
    assert not obligation("Ví dụ: " + text, key, law)
    assert not obligation(text, key, "Tham khảo luật này.")
    assert not obligation(text, "OTHER:art9", law)
    if not bad and "không" in quote:
        assert not rule.matches(text, dict(quote=quote.replace("không ", ""), previous=""))


def test_context_and_alternate_payer():
    key, law, text, _, _ = TASKS[-1]
    assert not obligation(text.replace("Người lao động", "Người sử dụng lao động"), key, law)
    assert not obligation(text.replace("tiền lương tháng", "mức lương cơ sở"), key, law)
    key, law, text, _, _ = TASKS[0]
    assert not obligation(text.replace("Tập nghề", "Thử việc"), key, law)
    assert not obligation(text.replace("06 tháng", "06 ngày"), key, law)
    key, law, text, _, _ = TASKS[2]
    assert not obligation(text.replace("thu học phí", "hoàn trả học phí"), key, law)


def test_corroboration_and_authority():
    from app.result.drafts import _draft

    key, law, text, _, _ = TASKS[-2]
    sources = {key: dict(article="4", clause="1", document_name="Nghị định số 374/2025/NĐ-CP", content=law)}
    risk = dict(
        risk_labels=["SOCIAL_INSURANCE"],
        evidence_status="SUPPORTED",
        severity="HIGH",
        citation_ids=[key],
        risk_basis=[dict(label="SOCIAL_INSURANCE", basis_type="LEGAL_VIOLATION")],
    )
    assert "1%" in _draft("EMPLOYEE", risk, text, sources)["suggested_text"]
    assert _draft("EMPLOYER", risk, text, sources)["action"] != _draft("EMPLOYEE", risk, text, sources)["action"]
    sources[key]["document_name"] = "Nghị định số 356/2025/NĐ-CP"
    assert _draft("EMPLOYEE", risk, text, sources) is None


def test_refusal_when_fallback_adds_fines():
    from types import SimpleNamespace

    from app.ai.risk_adapter import RiskItemOut
    from app.risk.citation_validator import _local_scope

    key, law, text, _, _ = TASKS[5]
    wrong = "BLLD2019:art127:cl2"
    r = RiskItemOut("cl_0001", "LEGAL_VIOLATION", ["DISCIPLINE_OBLIGATION"], [wrong], "SUPPORTED", "Công ty phạt tiền người lao động.")
    assert _local_scope(r, text, [wrong], {key: SimpleNamespace(content=law)}, "EMPLOYEE") is None


@pytest.mark.parametrize("key,law,text,quote,bad", TASKS)
def test_authority_scope(key, law, text, quote, bad):
    for changed in ["Không có quy định rằng " + law.lower(), law + " Trừ trường hợp khác."]:
        assert not obligation(text, key, changed)


def test_ambiguous():
    key, law, text, *_ = TASKS[2]
    assert not obligation(text.replace("cho mình", "cho công ty"), key, law)
    key, law, text, *_ = TASKS[10]
    assert not obligation(text.replace("thông báo", "thông báo rõ"), key, law)


@pytest.mark.parametrize("case", [0, 2, 4, 5, 6, 8, 9, 10, 11])
def test_refusal_when_law_unavailable(case):
    from types import SimpleNamespace

    from app.ai.risk_adapter import RiskItemOut
    from app.risk.citation_validator import _local_scope

    key, law, text, *_ = TASKS[case]
    wrong = "BLLD2019:art127:cl2"
    r = RiskItemOut("cl_0001", "LEGAL_VIOLATION", [obligation(text, key, law).label], [wrong], "SUPPORTED", "Công ty phạt tiền người lao động.")
    for eff in [{}, {key: SimpleNamespace(content="Tham khảo luật này.")}]:
        assert _local_scope(r, text, [wrong], eff, "EMPLOYEE") is None


def test_fallthrough():
    from types import SimpleNamespace

    from app.ai.risk_adapter import RiskItemOut
    from app.risk.citation_validator import _local_scope

    key, law, text, *_ = TASKS[4]
    r = RiskItemOut("cl_0001", "LEGAL_VIOLATION", ["DISCIPLINE_OBLIGATION"], [key], "SUPPORTED", "Công ty phạt tiền người lao động.", sanitized=True)
    assert _local_scope(r, text, [key], {key: SimpleNamespace(content=law)}, "EMPLOYEE") is None


def test_delivery_positive():
    key, law, text, *_ = TASKS[8]
    assert not obligation(text.replace("không được", "được"), key, law).violation


@pytest.mark.asyncio
async def test_bad_span_cannot_fall_through(monkeypatch):
    from types import SimpleNamespace

    from app.ai import risk_adapter as ra

    key, law, text, *_ = TASKS[4]

    async def mismatch(*args, **kwargs):
        assert not mismatch.ran
        mismatch.ran = True
        return SimpleNamespace(model_id="local"), kwargs["validate"]({"quote": "phạt tiền", "previous": ""})

    mismatch.ran = False
    monkeypatch.setattr(ra, "_use_bounded_local_schema", lambda *args: True)
    monkeypatch.setattr(ra, "call_with_retry", mismatch)
    cfg = SimpleNamespace(GEMINI_MODEL_ID="local", RISK_BATCH_SIZE=1, LLM_PARALLELISM=1, LLM_TIMEOUT_SECONDS=15, LLM_AUTO_RETRY=0)
    item = ra.RiskItemIn("cl_0001", text, ["DISCIPLINE_OBLIGATION"], [key])
    result = await ra.analyze_risks("EMPLOYEE", [item], {key: ra.LegalCandidate(key, law)}, None, None, cfg)
    (r,) = result.items
    assert r.need_review and not r.citation_ids and r.evidence_status == "INSUFFICIENT_EVIDENCE"
