from types import SimpleNamespace

import pytest
from app.pipeline import _result_clauses


def clause(cid, text, start):
    return SimpleNamespace(clause_id=cid, original_text=text, start_char=start, end_char=start+len(text))


def test_project_only_whitespace_to_preceding_clause_without_mutating_segmentation():
    source = "Đầu📍\n\nTiếp\n"
    items = [clause("a", "Đầu📍", 0), clause("b", "Tiếp", 6)]
    rows = _result_clauses(items, source, {"a": ["OTHER"], "b": ["JOB_INFO"]})
    assert "".join(row["original_text"] for row in rows) == source
    assert [(c["start_char"], c["end_char"]) for c in rows] == [(0, 6), (6, len(source))]
    assert items[0].end_char == 4 and items[0].original_text == "Đầu📍"


@pytest.mark.parametrize("start", [0, 2, 3, 5, 10])
def test_projection_rejects_overlap_foreign_text_and_hidden_content(start):
    with pytest.raises(ValueError):
        _result_clauses([clause("a", "abc", 0), clause("b", "z", start)],
                        "abcXXz", {"a": [], "b": []})
