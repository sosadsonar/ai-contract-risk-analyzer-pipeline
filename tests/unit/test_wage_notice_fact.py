from dataclasses import replace
from types import SimpleNamespace as NS

import pytest
from app.ai.local_review import confirms_span, evidence_check
from app.risk.citation_validator import validate_citations
from app.risk.local_obligations import obligation

ROOT = "BLLD2019:art35:cl2"
CAUSE = ROOT + ":ptb"
LIMIT = "BLLD2019:art97:cl4"
SOURCES = {
    ROOT: NS(content="2. Người lao động có quyền đơn phương chấm dứt hợp đồng lao động không cần báo trước trong trường hợp sau đây:"),
    CAUSE: NS(content="b) Không được trả đủ lương hoặc trả lương không đúng thời hạn, trừ trường hợp quy định tại khoản 4 Điều 97 của Bộ luật này;"),
    LIMIT: NS(content="4. Trường hợp vì lý do bất khả kháng mà người sử dụng lao động đã tìm mọi biện pháp khắc phục "
                      "nhưng không thể trả lương đúng hạn thì không được chậm quá 30 ngày;"),
}
TEXT = "Người lao động không được nghỉ việc mà không báo trước khi doanh nghiệp nợ lương dù không có lý do bất khả kháng."


def entry(s=TEXT, sources=SOURCES):
    return NS(masked_text=s, candidate_ids=list(sources), related_clauses=[], clause_id="cl_0002", qualified_parent=False)


@pytest.mark.parametrize("role", ["EMPLOYER", "EMPLOYEE"])
def test_notice_salary_restriction_requires_all_three(role):
    item = entry()
    check = evidence_check(item, role, SOURCES)
    assert check and check.label == "TERMINATION_GROUNDS_NOTICE" and set(check.ids) == set(SOURCES)
    assert confirms_span(check, item, {"quote": TEXT, "previous": ""})
    for fragment in ("nợ lương", "không báo trước", "không có lý do bất khả kháng", "được nghỉ việc"):
        assert not confirms_span(check, item, {"quote": fragment, "previous": ""})
    fact, = check.resolve(True, item)

    def validate(row):
        result, _ = validate_citations([row], {item.clause_id: item.candidate_ids}, SOURCES,
                                       masked_clause_texts={item.clause_id: TEXT}, role=role, local_scope=True)
        return result[0]

    assert validate(fact).citation_ids == list(check.ids)
    assert validate(replace(fact, explanation="Cấm mọi trường hợp nghỉ việc.")).need_review
    for key in SOURCES:
        subset = {k: v for k, v in SOURCES.items() if k != key}
        assert not evidence_check(entry(TEXT, subset), role, SOURCES)
        assert validate(replace(fact, citation_ids=list(subset))).need_review


@pytest.mark.parametrize("text", [
    TEXT.replace("không được", "được"), TEXT.replace("nợ lương", "nợ bảo hiểm"), TEXT.replace("không có", "có"),
    TEXT + " Trừ trường hợp luật quy định.", TEXT.replace("nghỉ việc", "nghỉ phép"),
])
def test_notice_context_not_inferred(text):
    assert not evidence_check(entry(text), "EMPLOYEE", SOURCES)


def test_copies_remain_with_worker():
    key = "BLLD2019:art17:cl1"
    law = "1. Giữ bản chính giấy tờ tùy thân, văn bằng, chứng chỉ của người lao động."
    text = "Nhân viên giữ giấy tờ gốc của mình và chỉ nộp bản sao văn bằng."
    assert not obligation(text, key, law).is_finding
    assert not obligation(text.replace("Nhân viên", "Công ty"), key, law)
    assert not obligation(text + " Công ty vẫn giữ bản chính.", key, law)
