from app.ai.local_review import guidance
from app.ai.risk_adapter import RelatedClause, RiskItemIn


def hint(text, previous=""):
    related = [RelatedClause("cl_0010", "PREVIOUS", previous)] if previous else []
    return guidance(RiskItemIn("cl_0011", text, [], [], related), "EMPLOYEE")


def test_guidance_distinguishes_paydays_from_charge():
    old = "Công ty chuyển lương vào ngày 02 của tháng kế tiếp."
    assert "hai mốc" in hint("Công ty trả lương vào ngày 07 của tháng kế tiếp.", old)
    assert "hai mốc" not in hint(old, old)
    assert "phí" in hint("Bên B chịu phí chuyển tiền lương.")


def test_no_neighbor_risk_or_quoted_inputs():
    assert "BONUS_BENEFITS" not in hint("Giao ca lúc 17 giờ.", "Mức thưởng dựa vào kỳ vọng.")
    assert "AMBIGUOUS" in hint("Lịch nghỉ hằng năm được thông báo trước một thời gian hợp lý.")
    assert "SECRET" not in hint("Thưởng theo kỳ vọng. SECRET")


def test_false_comparison_needs_same_unit_and_bound():
    from app.ai.local_review import false_comparison

    assert false_comparison("Thử việc 40 ngày vượt mức tối đa 40 ngày.")
    assert false_comparison("Hợp đồng 18 tháng vượt quá giới hạn tối đa 32 tháng.")
    assert not false_comparison("Thử việc 40 ngày vượt quá giới hạn 30 ngày.")
    assert not false_comparison("Thử việc 2 tháng vượt quá 30 ngày.")
    assert not false_comparison("Thử việc 20 ngày không vượt quá giới hạn 30 ngày.")


def test_payday_check_requires_previous_and_direct_source():
    from types import SimpleNamespace

    from app.ai.local_review import evidence_check

    key = "BLLD2019:art97:cl2"
    catalog = {key: SimpleNamespace(content="Thời điểm trả lương do hai bên thỏa thuận và có tính chu kỳ.")}
    for relation, day, active in [("PREVIOUS", "02", True), ("NEXT", "02", False), ("PREVIOUS", "08", False)]:
        prev = RelatedClause("cl_0010", relation, f"Công ty trả lương vào ngày {day} của tháng kế tiếp.")
        item = RiskItemIn("cl_0011", "Công ty trả lương vào ngày 08 của tháng kế tiếp.", [], [key], [prev])
        check = evidence_check(item, "EMPLOYEE", catalog)
        assert bool(check) == active
        if check:
            assert check.link == "cl_0010" and "ngày 2" in check.reason and "ngày 8" in check.reason
            assert not check.resolve(False, item)
            assert check.resolve(True, item)[0].citation_ids == [key]
        assert not evidence_check(item, "EMPLOYEE", {})


def test_no_ambiguous_notice_if_timing_is_precise():
    from types import SimpleNamespace

    from app.ai.local_review import evidence_check

    key = "BLLD2019:art113:cl4"
    catalog = {key: SimpleNamespace(content="Lịch nghỉ hằng năm phải thông báo trước cho người lao động.")}
    for when, expected in [("một thời gian hợp lý", True), ("7 ngày", False), ("một thời gian hợp lý, ít nhất 5 ngày", False)]:
        item = RiskItemIn("cl_0001", f"Lịch nghỉ hằng năm được thông báo trước {when}.", [], [key])
        assert bool(evidence_check(item, "EMPLOYER", catalog)) == expected


def test_routine_gate_never_discards_mixed_obligations():
    from app.ai.local_review import routine_question

    for text in [
        "Hợp đồng xác định thời hạn 48 tháng.",
        "Công ty hướng dẫn và thu phí bảo hộ.",
        "Lương trước khi trừ thuế là 500.000 đồng/tháng.",
        "Thử việc một lần trong 180 ngày.",
        "Hướng dẫn giao ca, người lao động làm thêm giờ hằng đêm.",
    ]:
        assert not routine_question(RiskItemIn("cl_0002", text, []))


def test_separate_clarification_from_legal_correction():
    from app.result.drafts import _draft

    key = "BLLD2019:art113:cl4"
    law = dict(
        article="113", clause="4", content="Lịch nghỉ hằng năm phải thông báo trước cho người lao động.", document_name="Bộ luật Lao động 2019"
    )
    risk = dict(
        risk_labels=["REST_AND_LEAVE"],
        citation_ids=[key],
        severity="MEDIUM",
        evidence_status="SUPPORTED",
        risk_basis=[dict(label="REST_AND_LEAVE", basis_type="AMBIGUOUS")],
    )
    text = "Lịch nghỉ hằng năm được thông báo trước một thời gian hợp lý."
    assert _draft("EMPLOYEE", risk, text, {key: law})
    assert not _draft("EMPLOYEE", risk, text, {key: dict(law, content="Không rõ.")})
    assert not _draft("EMPLOYEE", dict(risk, needs_review=True), text, {key: law})


def test_annual_leave_uses_only_verified_floor():
    from app.result.drafts import _draft

    key = "BLLD2019:art113:cl1:pta"
    law = dict(
        article="113",
        clause="1",
        content="a) 12 ngày làm việc đối với người làm công việc trong điều kiện bình thường;",
        document_name="Bộ luật Lao động 2019",
    )
    risk = dict(
        risk_labels=["REST_AND_LEAVE"],
        citation_ids=[key],
        severity="HIGH",
        evidence_status="SUPPORTED",
        risk_basis=[dict(label="REST_AND_LEAVE", basis_type="LEGAL_VIOLATION")],
    )
    text = "Sau khi làm việc đủ 12 tháng trong điều kiện bình thường, người lao động được nghỉ hằng năm 9 ngày làm việc hưởng nguyên lương."
    assert "12 ngày" in _draft("EMPLOYEE", risk, text, {key: law})["suggested_text"]
    assert not _draft("EMPLOYEE", risk, text.replace("9 ngày", "15 ngày"), {key: law})
    assert not _draft("EMPLOYEE", risk, text.replace("12 tháng", "8 tháng"), {key: law})


def test_verbatim_support_for_paydays_and_qualitative_criteria():
    from app.ai.local_review import Check, confirms_span

    item = RiskItemIn(
        "cl_0002",
        "Trả lương vào ngày 11 của tháng kế tiếp.",
        [],
        [],
        [RelatedClause("cl_0001", "PREVIOUS", "Trả lương vào ngày 03 của tháng kế tiếp.")],
    )
    check = Check("", "PAYMENT_TIMING_METHOD", "AMBIGUOUS", (), "", "cl_0001")
    assert confirms_span(check, item, {"quote": "11", "previous": "03"})
    assert not confirms_span(check, item, {"quote": "1", "previous": "03"})
    assert confirms_span(check, item, {"quote": "ngày 11", "previous": "ngày 03"})
    assert not confirms_span(check, item, {"quote": "ngày 11", "previous": "ngày 04"})
    assert not confirms_span(check, item, {"quote": "ngày 1", "previous": "ngày 03"})
    assert not confirms_span(check, item, {"quote": "ngày 11", "previous": ""})
    leave = Check("", "REST_AND_LEAVE", "AMBIGUOUS", (), "")
    target = RiskItemIn("cl_0004", "Thông báo trước một khoảng thời gian hợp lý.", [])
    assert confirms_span(leave, target, {"quote": "một khoảng thời gian hợp lý", "previous": ""})
    assert not confirms_span(leave, target, {"quote": "hợp lý", "previous": ""})


def test_invalid_numeric_claim_and_administrative_scope():
    from types import SimpleNamespace

    from app.ai.risk_adapter import RiskItemOut
    from app.risk.local_contradictions import contradicted

    key = "BLLD2019:art20:cl1:ptb"
    issue = RiskItemOut(
        "cl_0011", "LEGAL_VIOLATION", ["CONTRACT_TERM_TYPE"], [key], "SUPPORTED", "Thời hạn 18 tháng vượt quá giới hạn tối đa 36 tháng."
    )
    law = {key: SimpleNamespace(content="Thời hạn không quá 36 tháng.")}
    assert contradicted(issue, "Hợp đồng xác định thời hạn 18 tháng.", law)
    assert not contradicted(issue, "Hợp đồng xác định thời hạn 38 tháng.", law)
    assert not contradicted(issue, "Hợp đồng xác định thời hạn 18 tháng và tự động gia hạn.", law)
    assert not contradicted(issue, "Hợp đồng xác định thời hạn 18 tháng.", {})
    privacy = RiskItemOut("cl_0012", "LEGAL_VIOLATION", ["PERSONAL_DATA_PRIVACY"], [], "SUPPORTED", "Điều khoản cho phép giám sát dữ liệu cá nhân.")
    assert contradicted(privacy, "Khi phát hiện truy cập bất thường, người lao động thông báo cho quản lý.", {})
    assert not contradicted(privacy, "Khi phát hiện truy cập bất thường, người lao động thông báo cho quản lý. Công ty giám sát điện thoại.", {})


def test_trial_check_preserves_missing_or_conflicting_qualification():
    from types import SimpleNamespace

    from app.ai.risk_adapter import RiskItemOut
    from app.risk.local_contradictions import invalid_trial_claim

    key = "BLLD2019:art25:cl2"
    law = {key: SimpleNamespace(content="Không quá 60 ngày đối với công việc cần trình độ cao đẳng trở lên.")}
    text = "Hai bên thỏa thuận thử việc một lần trong 42 ngày kể từ ngày nhận việc."
    ctx = "Công việc yêu cầu trình độ đại học về kinh tế."
    issue = RiskItemOut(
        "cl_0011", "LEGAL_VIOLATION", ["PROBATION"], ["BLLD2019:art24:cl1"], "SUPPORTED", "Thử việc 42 ngày vượt quá mức tối đa 30 ngày."
    )
    assert invalid_trial_claim(issue, text, [ctx, text], law)
    assert not invalid_trial_claim(issue, text, [text], law)
    assert not invalid_trial_claim(issue, text, [text, ctx, "Công việc yêu cầu trình độ trung cấp."], law)
    assert not invalid_trial_claim(issue, text.replace("42", "61"), [ctx, text], law)
    assert not invalid_trial_claim(issue, text + " Lương bằng 65%.", [ctx, text], law)


def test_equal_days_is_not_excess_but_lower_wages_are_independent():
    from types import SimpleNamespace

    from app.ai.risk_adapter import RiskItemOut
    from app.risk.local_contradictions import invalid_trial_claim

    key = "BLLD2019:art25:cl2"
    law = {
        key: SimpleNamespace(content="Không quá 60 ngày đối với công việc cần trình độ cao đẳng trở lên."),
        "BLLD2019:art26": SimpleNamespace(content="Thử việc ít nhất phải bằng 85% mức lương của công việc."),
    }
    text = "Bên B thử việc một lần trong 60 ngày kể từ ngày nhận việc, hưởng 90% mức lương theo chức danh."
    issue = RiskItemOut("cl_0011", "LEGAL_VIOLATION", ["PROBATION"], [key], "SUPPORTED", "Thử việc 60 ngày vượt quá giới hạn tối đa 60 ngày.")
    assert invalid_trial_claim(issue, text, [text], law)
    assert not invalid_trial_claim(issue, text.replace("90%", "60%"), [text], law)
    assert not invalid_trial_claim(issue, text, ["Công việc yêu cầu trình độ trung cấp.", text], law)


def test_qwen_dev_profile_is_opt_in_and_bounded(monkeypatch):
    import asyncio

    import pytest
    from app.ai.factory import make_provider
    from app.core.config import Settings, validate_for_env

    cfg = Settings(
        _env_file=None,
        APP_ENV="dev",
        DEV_LLM_PROVIDER="local",
        GEMINI_MODEL_ID="qwen3.5:4b",
        DEV_QWEN_LOW_MEMORY=True,
        RISK_BATCH_SIZE=1,
        LLM_PARALLELISM=1,
    )
    validate_for_env(cfg)
    with pytest.raises(ValueError):
        validate_for_env(cfg.model_copy(update={"RISK_BATCH_SIZE": 5}))
    for enabled in [False, True]:
        sent = []
        client = make_provider(cfg.model_copy(update={"DEV_QWEN_LOW_MEMORY": enabled}))
        monkeypatch.setattr(client, "_transport", lambda u, b, t: (sent.append(b) or 200, {"message": {"content": "{}"}}))
        asyncio.run(client.generate_structured(model_id=cfg.GEMINI_MODEL_ID, messages=[], response_schema={}, timeout_s=10))
        if enabled:
            assert sent[0]["think"] is False
            assert sent[0]["options"]["num_batch"] == 128 and sent[0]["options"]["num_ctx"] == 6144
        else:
            assert "think" not in sent[0] and "num_ctx" not in sent[0]["options"]


def test_local_protected_uses_existing_retriever_only_on_opt_in(monkeypatch):
    from app import main
    from app.core.config import Settings

    cfg = Settings(_env_file=None, APP_ENV="dev", DEV_LLM_PROVIDER="local", DATA_GRAPH_ENABLED=False)
    monkeypatch.setattr(main, "load_corpus", lambda *a, **k: object())
    monkeypatch.setattr(main, "ProtectedRetriever", lambda *a, **k: "protected")
    monkeypatch.setattr(main, "BaselineRetriever", lambda *a, **k: "baseline")
    assert main.load_legal(cfg)[1] == "baseline"
    assert main.load_legal(cfg.model_copy(update={"DEV_LOCAL_PROTECTED": True}))[1] == "protected"


def test_trial_validation_uses_job_requirement_not_custody_or_notice():
    from types import SimpleNamespace

    from app.ai.risk_adapter import RiskItemOut
    from app.risk.citation_validator import validate_citations

    a, b = "BLLD2019:art25:cl2", "BLLD2019:art24:cl1"
    law = {a: SimpleNamespace(content="Không quá 60 ngày đối với công việc cần trình độ cao đẳng trở lên."), b: SimpleNamespace(content="Thử việc.")}
    issue = RiskItemOut("cl_0011", "LEGAL_VIOLATION", ["PROBATION"], [b], "SUPPORTED", "Thử việc 40 ngày vượt quá mức tối đa 30 ngày.")
    source = "Bên B thử việc một lần trong 40 ngày kể từ ngày nhận việc."
    role = "Vị trí chuyên môn không giữ chức vụ quản lý, yêu cầu tốt nghiệp đại học ngành kinh tế hoặc luật."

    def remains(job, notice):
        mapping = {"cl_0011": source, "cl_0003": "Phòng nhân sự giữ bản chính bằng tốt nghiệp đại học.", "cl_0005": job, "cl_0020": notice}
        return validate_citations([issue], {"cl_0011": [b]}, law, masked_clause_texts=mapping, local_scope=True)[0]

    assert not remains(role, "Khi thay đổi hợp đồng cần báo trước 04 ngày.")
    assert remains(role, "Hợp đồng lao động xác định thời hạn 20 ngày.")
    assert remains("Không yêu cầu tốt nghiệp đại học.", "")
    assert remains("Nhân viên đã tốt nghiệp đại học.", "")


def test_local_trial_handles_two_sentences_and_legal_pay_reduction():
    from types import SimpleNamespace

    from app.ai.risk_adapter import RiskItemOut
    from app.result.drafts import _draft
    from app.risk.citation_validator import validate_citations

    cap, wage = "BLLD2019:art25:cl2", "BLLD2019:art26"
    basis = "Tiền lương thử việc ít nhất phải bằng 85% mức lương của công việc đó."
    rules = {cap: SimpleNamespace(content="Không quá 60 ngày đối với công việc cần trình độ cao đẳng trở lên."), wage: SimpleNamespace(content=basis)}

    def check(text, key, kind):
        issue = RiskItemOut("cl_0002", kind, ["PROBATION"], [key], "SUPPORTED", "Câu so sánh sai.")
        return validate_citations([issue], {"cl_0002": [key]}, rules, masked_clause_texts={"cl_0002": text}, role="EMPLOYEE", local_scope=True)[0]

    trial = "Công việc yêu cầu trình độ đại học. Hai bên thỏa thuận thử việc một lần trong 58 ngày."
    assert not check(trial, cap, "LEGAL_VIOLATION")
    assert check(trial.replace("58", "68"), cap, "LEGAL_VIOLATION")
    source = "Trong thời gian thử việc, người lao động nhận 93% mức lương của công việc."
    [checked] = check(source, wage, "UNFAVORABLE")
    assert "93%" in checked.explanation and "7%" in checked.explanation and "85%" in checked.explanation
    risk = dict(checked.to_dict(), severity="LOW", risk_basis=[dict(label="PROBATION", basis_type="UNFAVORABLE")])
    law = {wage: dict(article="26", document_name="Bộ luật Lao động 2019", content=basis)}
    assert "thương lượng" in _draft("EMPLOYEE", risk, source, law)["action"]
    assert not _draft("EMPLOYER", risk, source, law)
    assert not _draft("EMPLOYEE", risk, source.replace("93%", "100%"), law)
    assert not _draft("EMPLOYEE", risk, source.replace("93%", "70%"), law)


def test_signed_fine_preserves_other_obligations():
    from types import SimpleNamespace

    from app.ai.risk_adapter import RiskItemOut
    from app.result.drafts import _draft
    from app.risk.citation_validator import validate_citations
    from app.risk.closed_clause_controls import single_lateness_fine

    source = (
        "Mỗi lần đi trễ quá 12 phút không có lý do chính đáng, công ty phạt tiền 80.000 đồng thay xử lý kỷ luật."
        "\nNGƯỜI LAO ĐỘNG       NGƯỜI SỬ DỤNG LAO ĐỘNG"
    )
    assert single_lateness_fine(source)
    assert not single_lateness_fine(source + " phải ký cam kết.")
    assert not single_lateness_fine(source.replace("phạt tiền", "không phạt tiền"))
    key = "BLLD2019:art127:cl2"
    text = "Phạt tiền, cắt lương thay việc xử lý kỷ luật lao động."
    item = RiskItemOut(
        "cl_0021", "LEGAL_VIOLATION", ["PENALTY_DEDUCTION_DAMAGES", "DISCIPLINE_OBLIGATION"], [key], "SUPPORTED", "Phạt tiền thay xử lý kỷ luật."
    )
    [checked], _ = validate_citations(
        [item], {"cl_0021": [key]}, {key: SimpleNamespace(content=text)}, masked_clause_texts={"cl_0021": source}, local_scope=True
    )
    assert checked.risk_labels == ["PENALTY_DEDUCTION_DAMAGES"]
    risk = dict(checked.to_dict(), severity="HIGH", risk_basis=[dict(label=checked.risk_labels[0], basis_type="LEGAL_VIOLATION")])
    assert _draft("EMPLOYEE", risk, source, {key: dict(article="127", clause="2", content=text, document_name="Bộ luật Lao động 2019")})


def test_duration_draft_from_source_only():
    from app.result.drafts import _draft

    source = "5.4. Công việc yêu cầu trình độ cao đẳng. Hai bên thỏa thuận thử việc một lần trong 69 ngày."
    key = "BLLD2019:art25:cl2"
    risk = dict(
        severity="HIGH",
        evidence_status="SUPPORTED",
        risk_labels=["PROBATION"],
        citation_ids=[key],
        risk_basis=[dict(label="PROBATION", basis_type="LEGAL_VIOLATION")],
    )
    law = {
        key: dict(
            article="25",
            clause="2",
            content="Không quá 60 ngày đối với công việc cần trình độ từ cao đẳng trở lên;",
            document_name="Bộ luật Lao động 2019",
        )
    }
    for role in ["EMPLOYER", "EMPLOYEE"]:
        assert "60 ngày" in _draft(role, risk, source, law)["suggested_text"]
        for other in [source.replace("69", "60"), source.replace("cao đẳng", "trung cấp"), source + " Lương được thỏa thuận sau."]:
            assert not _draft(role, risk, other, law)
    law[key]["content"] = "Không quá 60 ngày."
    assert not _draft("EMPLOYEE", risk, source, law)


def test_neutral_months_excludes_mixed_terms():
    from types import SimpleNamespace

    from app.ai.local_review import routine_question

    key = "BLLD2019:art20:cl1:ptb"
    law = {key: SimpleNamespace(content="Thời hạn không quá 36 tháng kể từ thời điểm có hiệu lực của hợp đồng.")}

    def check(source, catalog=law):
        return routine_question(SimpleNamespace(masked_text=source, candidate_ids=[key]), catalog)

    plain = "Hợp đồng có thời hạn 15 tháng kể từ ngày ký."
    assert not check("Hợp đồng xác định thời hạn 15 tháng. Người lao động phải làm thêm 55 giờ mỗi tháng.")
    assert check(plain)
    assert not check(plain, {})
    assert not check(plain.replace("15", "45"))
    assert not check(plain + " Sau đó tự gia hạn.")


def test_deposit_polarity_requires_direct_grounding():
    from types import SimpleNamespace

    from app.ai.risk_adapter import RiskItemOut
    from app.risk.citation_validator import validate_citations

    key = "BLLD2019:art17:cl2"
    law = "Yêu cầu người lao động phải thực hiện biện pháp bảo đảm bằng tiền hoặc tài sản khác cho việc thực hiện hợp đồng lao động."
    bad = "Người sử dụng lao động có quyền yêu cầu đặt cọc."
    text = "Người lao động phải đặt cọc 900.000 đồng để bảo đảm thực hiện hợp đồng."

    def check(source, content=law, allowed=True):
        item = RiskItemOut("cl_0003", "LEGAL_VIOLATION", ["DEPOSIT_DOCUMENT_HELD"], [key], "SUPPORTED", bad)
        rules = {key: SimpleNamespace(content=content)}
        return validate_citations([item], {"cl_0003": [key] if allowed else []}, rules, masked_clause_texts={"cl_0003": source}, local_scope=True)[0][
            0
        ]

    assert "không được yêu cầu" in check(text).explanation
    assert check(text).citation_ids == [key]
    for other in [check(text.replace("phải", "không phải")), check(text, "Nội dung khác."), check(text, allowed=False)]:
        assert other.evidence_status == "INSUFFICIENT_EVIDENCE"
        assert "có quyền yêu cầu" not in other.explanation


def test_closed_months_require_same_limit_and_source():
    from types import SimpleNamespace

    from app.ai.risk_adapter import RiskItemOut
    from app.risk.citation_validator import validate_citations

    key = "BLLD2019:art20:cl1:ptb"
    rule = SimpleNamespace(content="Thời hạn không quá 36 tháng.")
    text = "1.3. Hợp đồng lao động có thời hạn 22 tháng kể từ ngày ký."

    def check(source, allowed=True):
        item = RiskItemOut("cl_0003", "LEGAL_VIOLATION", ["CONTRACT_TERM_TYPE"], [key], "SUPPORTED", "22 tháng vượt quá mức tối đa 36 tháng.")
        return validate_citations(
            [item], {"cl_0003": [key] if allowed else []}, {key: rule}, masked_clause_texts={"cl_0003": source}, local_scope=True
        )[0]

    assert not check(text)
    assert check(text + " Hai bên gia hạn 4 lần.")
    assert check(text, False)
    assert check(text.replace("22", "44"))
