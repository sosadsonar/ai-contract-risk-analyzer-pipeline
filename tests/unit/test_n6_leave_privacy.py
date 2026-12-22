"""Independent leave and access incident variants on the bounded local path."""

from types import SimpleNamespace

import pytest
from app.ai.local_review import confirms_span, evidence_check, span_messages
from app.ai.risk_adapter import RiskItemIn, RiskItemOut
from app.risk.citation_validator import validate_citations
from app.risk.local_contradictions import contradicted

BASE = "BLLD2019:art113:cl1"
POINT = BASE + ":pta"
DELAY = "BLLD2019:art97:cl4"
LAW = {
    DELAY: SimpleNamespace(content="Trường hợp vì lý do bất khả kháng"),
    BASE: SimpleNamespace(content="1. Người lao động làm việc đủ 12 tháng cho một người sử dụng lao động thì được nghỉ hằng năm, "
                          "hưởng nguyên lương theo hợp đồng lao động như sau:"),
    POINT: SimpleNamespace(content="a) 12 ngày làm việc đối với người làm công việc trong điều kiện bình thường;"),
}
TERM = ("8.2. Sau khi làm việc đủ 12 tháng cho công ty trong điều kiện bình thường, người lao động được nghỉ hằng năm "
        "09 ngày làm việc hưởng nguyên lương.")


def finding(text, role="EMPLOYEE", sources=LAW):
    item = RiskItemIn("cl_0012", text, ["LEAVE"], list(sources))
    return item, evidence_check(item, role, sources)


@pytest.mark.parametrize("role", ["EMPLOYEE", "EMPLOYER"])
def test_ground_annual_leave_in_both_candidate_texts(role):
    item, check = finding(TERM, role)
    assert check and check.ids == (POINT,) and check.label == "REST_AND_LEAVE"
    assert "09 ngày" in check.reason and "12 ngày" in check.reason
    assert "ngày" in span_messages(check, item)[0]["content"]
    for quote in ("9 ngày", "12 tháng", "12 ngày", "09 ngày nghỉ"):
        assert not confirms_span(check, item, dict(quote=quote, previous=""))
    assert confirms_span(check, item, dict(quote="09 ngày làm việc", previous=""))
    [row], _ = validate_citations(check.resolve(True, item), {item.clause_id: list(LAW)}, LAW,
                                  masked_clause_texts={item.clause_id: TERM}, role=role, local_scope=True)
    assert row.citation_ids == [POINT] and not row.need_review


@pytest.mark.parametrize("variant", [
    TERM.replace("09", "12"), TERM.replace("09", "16"), TERM.replace("đủ", "chưa đủ"),
    TERM.replace("bình thường", "độc hại"), TERM+" Đợt sau nghỉ thêm 5 ngày.",
    TERM.replace("hưởng nguyên lương", "không hưởng lương"),
])
def test_no_annual_floor_without_exclusive_facts(variant):
    assert not finding(variant)[1]


def test_annual_floor_depends_on_active_scope_and_amount():
    for k in (BASE, POINT):
        assert not finding(TERM, sources={k: LAW[k]})[1]
    assert not finding(TERM, sources={**LAW, POINT: SimpleNamespace(content=LAW[POINT].content.replace("12", "08"))})[1]
    assert not finding(TERM, sources={**LAW, BASE: SimpleNamespace(content=LAW[BASE].content.replace("12", "14"))})[1]


def test_access_incident_notification_does_not_imply_sensitive_processing():
    source = ("Người lao động chỉ sử dụng tài khoản được cấp để thực hiện nhiệm vụ. "
              "Khi phát hiện truy cập bất thường, người lao động thông báo cho bộ phận an ninh.")
    issue = RiskItemOut("cl_0012", "LEGAL_VIOLATION", ["PERSONAL_DATA_PRIVACY"], ["ND356_2025:art6:cl4"],
                        "SUPPORTED", "Cho phép công ty xử lý dữ liệu cá nhân nhạy cảm mà không thông báo.")
    assert contradicted(issue, source, {})
    for extra in (" Công ty theo dõi vị trí.", " Bên A xử lý dữ liệu cá nhân nhạy cảm."):
        assert not contradicted(issue, source+extra, {})
    assert not contradicted(issue, source.replace("tài khoản", "dữ liệu cá nhân nhạy cảm"), {})


def test_settlement_obligation_is_not_transferred_from_company_to_worker():
    source = ("6.3. Khi hợp đồng chấm dứt, người lao động bàn giao thiết bị và hồ sơ. "
              "Công ty xác nhận việc bàn giao, thanh toán các khoản còn phải trả và hoàn thành "
              "thủ tục xác nhận thời gian tham gia bảo hiểm theo quy định.")
    row = RiskItemOut("a", "LEGAL_VIOLATION", ["TERMINATION_SETTLEMENT", "SOCIAL_INSURANCE"], ["BLLD2019:art48:cl3:pta"],
                      "SUPPORTED", "Yêu cầu người lao động hoàn thành thủ tục xác nhận thời gian tham gia bảo hiểm trước khi bàn giao.")
    assert contradicted(row, source, {})
    assert not contradicted(row, source.replace("Công ty", "Người lao động"), {})
    assert not contradicted(row, source+" Công ty được giữ giấy tờ.", {})


def test_brought_forward_payday_and_company_paid_fee_do_not_transfer_costs():
    source = ("Công ty trả lương bằng chuyển khoản vào ngày 14 của tháng kế tiếp và chịu phí chuyển tiền. "
              "Nếu ngày 14 trùng ngày nghỉ, công ty trả vào ngày làm việc liền trước.")
    row = RiskItemOut("a", "LEGAL_VIOLATION", ["PAYMENT_TIMING_METHOD"], [DELAY], "SUPPORTED",
                      "Trả lương vào ngày 14 là chậm trả lương. Việc chịu phí chuyển tiền cũng trái quy định.")
    assert contradicted(row, source, LAW)
    assert not contradicted(row, source.replace("và chịu", "và Bên B chịu"), LAW)
    assert not contradicted(row, source.replace("liền trước", "sau đó"), LAW)
    assert not contradicted(row, source+" Trừ phí vào lương.", LAW)


def test_absent_settlement_deadline_does_not_grant_a_delay():
    clause = ("Khi hợp đồng chấm dứt, Bên B bàn giao thiết bị. Bên A xác nhận việc bàn giao, thanh toán các khoản còn phải trả "
              "và hoàn thành thủ tục xác nhận thời gian tham gia bảo hiểm theo quy định.")
    row = RiskItemOut("b", "LEGAL_VIOLATION", ["TERMINATION_SETTLEMENT", "SOCIAL_INSURANCE"], ["BLLD2019:art48:cl3:pta"],
                      "SUPPORTED", "Không nêu cụ thể thời hạn thanh toán bảo hiểm.")
    assert contradicted(row, clause, {})
    assert not contradicted(row, clause.replace("theo quy định", "trong vòng 100 ngày"), {})
