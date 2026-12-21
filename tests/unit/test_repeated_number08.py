import pytest
from app.clause.graph_builder import ClauseEdgeType, build_clause_graph
from app.clause.segmenter import segment
from app.privacy.masker import mask


def parts(nums, enabled=True):
    text = "Điều 3. Trách nhiệm\n" + "\n".join(f"{n}. Chuyển biên bản số {i} qua test{i}@example.invalid." for i, n in enumerate(nums))
    text += "\nĐiều 4. Tiền công\nThực hiện theo khoản 2 Điều 3."
    m = mask(text)
    seg = segment(text, m.masked_text, m.pii_spans, enable_plus_lists=True, enable_blank_line_paragraphs=True, enable_repeated_numbers=enabled)
    cursor = 0
    for c in seg.clauses:
        assert not text[cursor : c.start_char].strip()
        assert text[c.start_char : c.end_char] == c.original_text
        cursor = c.end_char
    assert not text[cursor:].strip()
    return seg, build_clause_graph(seg.clauses, m.masked_text)


@pytest.mark.parametrize("nums", [(1, 2, 1, 2), (1, 2, 2, 3), (1, 1, 2, 2), (1, 2, 3, 1, 2)])
def test_unique_ids_and_no_arbitrary_reference(nums):
    seg, (graph, notes) = parts(nums)
    rows = seg.clauses[1:-1]
    assert [c.structure.number for c in rows] == list(map(str, nums))
    assert len(set(c.clause_id for c in rows)) == len(nums)
    assert all(c.structure.parent_clause_id == seg.clauses[0].clause_id for c in rows)
    assert not graph.edges_of(ClauseEdgeType.REFERS_TO)
    assert any(n.code == "AMBIGUOUS_REFERENCE" for n in notes)
    assert len(parts(nums, False)[0].clauses) == 2


@pytest.mark.parametrize("nums", [(1, 1), (1, 2, 1), (1, 3, 1, 2), (2, 3, 2), (1, 2, 4, 4)])
def test_incomplete_sequences_not_evidence(nums):
    assert parts(nums)[0].clauses == parts(nums, False)[0].clauses


def test_unambiguous_reference():
    seg, (graph, _) = parts([1, 1, 2])
    (edge,) = graph.edges_of(ClauseEdgeType.REFERS_TO)
    assert edge.dst == seg.clauses[-2].clause_id


@pytest.mark.parametrize("nums", [(1, 2, "２"), (1, 2, "02", 3), ("01", "02", 1, 2)])
def test_padded_numbers_preserve_printed_form_but_not_false_uniqueness(nums):
    seg, (graph, notes) = parts(nums)
    assert [c.structure.number for c in seg.clauses[1:-1]] == list(map(str, nums))
    assert not graph.edges_of(ClauseEdgeType.REFERS_TO)
    assert any(n.code == "AMBIGUOUS_REFERENCE" for n in notes)


@pytest.mark.parametrize("ref", ["khoản 3.2", "khoản 3.02", "khoản 02 Điều 03", "khoản 2 Điều 3"])
def test_padded_decimal_aliases(ref):
    text = "Điều 03. Tiền lương\n3.2. Bên A nhận.\n03.02. Bên B nhận.\nĐiều 4. Thời hạn\nXem " + ref + "."
    seg = segment(text, text, [])
    graph, notes = build_clause_graph(seg.clauses, text)
    assert not graph.edges_of(ClauseEdgeType.REFERS_TO)
    assert any(n.code == "AMBIGUOUS_REFERENCE" for n in notes)


@pytest.mark.parametrize("mention", ["tài khoản 2 tại Điều 3", "tài  khoản 3.2", "tài\tkhoản 3.2"])
def test_account_never_resolves_to_subclause(mention):
    text = "Điều 3. Công việc\n3.1. Công việc A.\n3.2. Công việc B.\nĐiều 4. Lương\nThanh toán vào " + mention + "."
    seg = segment(text, text, [])
    graph, _ = build_clause_graph(seg.clauses, text)
    assert not any(e.dst == seg.clauses[2].clause_id for e in graph.edges_of(ClauseEdgeType.REFERS_TO))
