import json

import pytest


def test_separator_fn_kept_and_same_threshold():
    from scripts.dev_span_audit import summarize

    result = summarize([("Kín\n- ví dụ", [(0, 3), (3, 6), (6, 11)], [(0, 3), (4, 11)]),
                        ("Ví dụ", [(0, 5)], [(0, 4)])])
    assert result == {"documents": 2, "tp": 2, "fp": 1, "fn": 2, "gold": 4, "predicted": 3, "iou": 0.80,
                      "f1": 4 / 7, "fnr": 0.5, "no_alnum": 1, "no_alnum_fn": 1}
    assert "Kín" not in json.dumps(result, ensure_ascii=False)


@pytest.mark.parametrize("spans", [[(0, 4)], [(0, 2), (1, 3)], [(2, 3), (0, 1)], [(-1, 1)], [(0, 0)], [(0, True)]])
def test_wrong_offsets_never_contribute(spans):
    from scripts.dev_span_audit import summarize
    with pytest.raises(ValueError):
        summarize([("abc", spans, [(0, 3)])])


def test_never_align_across_documents():
    from scripts.dev_span_audit import summarize
    aggregate = summarize([("abcd", [(0, 2)], [(2, 4)]), ("xxxx", [(2, 4)], [(0, 2)])])
    assert (aggregate["tp"], aggregate["fp"], aggregate["fn"]) == (0, 2, 2)
