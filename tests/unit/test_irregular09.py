import pytest
from app.clause.graph_builder import ClauseEdgeType, build_clause_graph
from app.clause.segmenter import segment
from app.privacy.masker import mask
from app.result.report_model import _clause_displays
from app.risk.local_bounds import body


def parse(text):
    m = mask(text)
    seg = segment(text, m.masked_text, m.pii_spans, enable_irregular_numbers=True,
                  enable_blank_line_paragraphs=True, enable_plus_lists=True)
    return seg.clauses, build_clause_graph(seg.clauses, m.masked_text)


@pytest.mark.parametrize("nums", [("1", "1"), ("01", "１"), ("1", "3"), ("1", "2", "5"), ("2", "4", "4")])
@pytest.mark.parametrize("marker", [".", ")"])
def test_recover_article_siblings(nums, marker):
    rows = [f"{n}{marker} Người lao động gửi hồ sơ đợt {i} cho audit09@example.invalid." for i, n in enumerate(nums)]
    text = "Điều 9. Hồ sơ\n" + "\n".join(rows) + "\nĐiều 10. Bàn giao\nTheo khoản 1 Điều 9."
    clauses, (graph, notes) = parse(text)
    parts = clauses[1:-1]
    assert [c.original_text for c in parts] == rows
    assert len(set(c.clause_id for c in parts)) == len(nums)
    assert [c.structure.number for c in parts] == list(nums)
    assert all(c.structure.parent_clause_id == clauses[0].clause_id for c in parts)
    assert all(text[c.start_char:c.end_char] == c.original_text for c in clauses)
    links = graph.edges_of(ClauseEdgeType.REFERS_TO)
    labels = _clause_displays([vars(c) for c in clauses])
    if int(nums[1]) == 1:
        assert not links and any(n.code == "AMBIGUOUS_REFERENCE" for n in notes)
        assert labels[parts[1].clause_id] == f"Khoản {nums[1]} Điều 9 (lần 2)"
    elif nums[0] == "2":
        assert not links and any(n.code == "UNRESOLVED_REFERENCE" for n in notes)
    else:
        assert [link.dst for link in links] == [parts[0].clause_id]


@pytest.mark.parametrize("lines", [
    "1. 000 đồng\n3. 500 đồng",
    "1. ngày làm việc\n3. ngày công",
    "1. Công ty trả lương.\n   1. Công ty thanh toán.",
    "1. Công ty trả lương.\n3) Công ty thanh toán.",
    "0. Hẹn nhận lương.\n3. Hẹn bàn giao.",
    "1. Nội dung\n1. Ghi chú",
])
def test_no_weak_boundary(lines):
    clauses, _ = parse("Điều 1. Ghi chú\n" + lines)
    assert not any(c.structure.parent_clause_id for c in clauses)


def test_right_parenthesis_is_number_not_part_of_obligation():
    assert body("01) Công ty trả lương.") == "công ty trả lương"

@pytest.mark.parametrize("start", ["1. ", "01. "])
def test_unpunctuated_complete_duties_can_still_be_parallel(start):
    lines = ["1. Người lao động được nhận phiếu lương", start + "Công ty phải thông báo lịch làm việc"]
    clauses, _ = parse("Điều 3. Nghĩa vụ\n" + "\n".join(lines))
    assert [c.original_text for c in clauses[1:]] == lines
    assert all(c.structure.parent_clause_id == clauses[0].clause_id for c in clauses[1:])


def test_quantity_unit_at_start_is_not_a_clause():
    text = "Điều 4. Số liệu\n1. VNĐ cho mỗi giờ.\n3. VNĐ cho mỗi lần."
    assert not any(c.structure.parent_clause_id for c in parse(text)[0])
