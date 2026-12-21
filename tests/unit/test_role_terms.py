from dataclasses import replace
from types import SimpleNamespace as NS

import pytest
from app.ai.local_review import Check
from app.risk.citation_validator import _local_scope
from app.risk.local_bounds import refine
from app.risk.local_obligations import obligation, target_key

NOTICE = "BLLD2019:art35:cl1:ptb"
PARENT = NOTICE.rsplit(":", 1)[0]
ROOT = "1. Người lao động có quyền đơn phương chấm dứt hợp đồng lao động nhưng phải báo trước cho người sử dụng lao động như sau:"
LIMIT = "b) Ít nhất 30 ngày nếu làm việc theo hợp đồng lao động xác định thời hạn có thời hạn từ 12 tháng đến 36 tháng;"
TERM = "8.2. Hợp đồng lao động 18 tháng; người lao động chỉ cần báo trước 05 ngày khi nghỉ việc."
WEEK = "BLLD2019:art105:cl1"
CAP = "1. Thời giờ làm việc bình thường không quá 08 giờ trong 01 ngày và không quá 48 giờ trong 01 tuần."
HOURS = "Thời giờ làm việc bình thường là 48 giờ mỗi tuần."
DOC = "BLLD2019:art17:cl1"
HELD = "1. Giữ bản chính giấy tờ tùy thân, văn bằng, chứng chỉ của người lao động."
FINE = "BLLD2019:art127:cl2"
BAN = "2. Phạt tiền, cắt lương thay việc xử lý kỷ luật lao động."
PAY = "BLLD2019:art26"
FLOOR = "Tiền lương của người lao động trong thời gian thử việc do hai bên thỏa thuận nhưng ít nhất phải bằng 85% mức lương của công việc đó."


@pytest.mark.parametrize("source,key,law,quote", [
    ("NLĐ giao bản chính chứng chỉ để doanh nghiệp giữ trong thời gian làm việc.", DOC, HELD, "giao bản chính chứng chỉ để doanh nghiệp giữ"),
    ("Mỗi lần đi làm trễ, nhân viên bị phạt 230.000 đồng, trừ trực tiếp vào lương tháng.", FINE, BAN, "bị phạt 230.000 đồng"),
    ("Lương thử việc bằng 73% mức lương chính thức.", PAY, FLOOR, "73%"),
])
def test_employment_duties(source, key, law, quote):
    assert target_key(source) == key
    duty = obligation(source, key, law)
    assert duty and duty.is_finding and duty.matches(source, {"quote": quote, "previous": ""})
    assert duty.explanation("EMPLOYEE") != duty.explanation("EMPLOYER")
    assert not obligation(source + " Trừ trường hợp khác.", key, law)
    assert not obligation(source.replace("giao", "không giao").replace("bị", "không bị").replace("bằng", "không bằng"), key, law)
    assert not obligation(source, key, "Tham khảo.")


@pytest.mark.parametrize("source,key,law,role,other", [
    (TERM, NOTICE, LIMIT, "EMPLOYER", "EMPLOYEE"),
    (HOURS, WEEK, CAP, "EMPLOYEE", "EMPLOYER"),
])
def test_unfavorable_never_illegal(source, key, law, role, other):
    from app.risk.local_obligations import perspective
    duty = perspective(source, key, law, role)
    assert duty and duty.is_finding and not duty.violation and duty.basis == "UNFAVORABLE"
    assert not perspective(source, key, law, other).is_finding
    assert not perspective(source, key, "", role)
    assert duty.matches(source, {"quote": source, "previous": ""})
    assert not duty.matches(source, {"quote": "05 ngày", "previous": ""})
    item, = Check("", duty.label, duty.basis, (key,), duty.reason).resolve(True, NS(clause_id="cl_0001"))
    active = {key: NS(content=law)}
    assert _local_scope(item, source, [key], active, role)
    for altered in [replace(item, basis_type="LEGAL_VIOLATION"), replace(item, sanitized=False), replace(item, explanation="Sai")]:
        assert not _local_scope(altered, source, [key], active, role)
    assert not _local_scope(item, source, [key], active, other)


def test_notice_requires_same_version_parent_and_non_exceptional_text():
    parent = NS(document_id="d", content=ROOT, citation_id=PARENT, version="v")
    child = NS(document_id="d", content=LIMIT, citation_id=NOTICE, version="v")
    keep = NS(citation_id="keep")
    active = {PARENT: parent, NOTICE: child}
    assert refine((keep, parent), TERM, active) == (keep, child)
    assert refine((keep,), TERM, active) == (keep,)
    assert refine((parent, child), TERM, active) == (parent, child)
    for text in [TERM.replace("18", "11"), TERM.replace("18", "37"), TERM.replace("05", "30"),
                 TERM.replace("người lao động", "công ty"), TERM + " Ngoại lệ khi thử việc."]:
        assert refine((parent,), text, active) == (parent,)
    child.version = "z"
    assert refine((parent,), TERM, active) == (parent,)


def test_week_and_notice_boundary():
    from app.risk.local_obligations import perspective
    for n in ["40", "51"]:
        assert not perspective(HOURS.replace("48", n), WEEK, CAP, "EMPLOYEE")
    assert not perspective(HOURS, WEEK, CAP.replace("48", "45"), "EMPLOYEE")
    assert not perspective(TERM, NOTICE, LIMIT.replace("30 ngày", "04 ngày"), "EMPLOYER")
    assert not obligation("Lương thử việc bằng 100% mức lương chính thức.", PAY, FLOOR).is_finding
