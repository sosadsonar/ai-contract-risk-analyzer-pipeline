import json

import pytest


def test_separator_fn_kept_and_same_threshold():
    from scripts.dev_span_audit import summarize

    result = summarize([("Kín\n- ví dụ", [(0, 3), (3, 6), (6, 11)], [(0, 3), (4, 11)]),
                        ("Ví dụ", [(0, 5)], [(0, 4)])])
    assert result == {"documents": 2, "tp": 2, "fp": 1, "fn": 2, "gold": 4, "predicted": 3, "iou": 0.80,
                      "f1": 4 / 7, "fnr": 0.5, "no_alnum": 1, "no_alnum_fn": 1,
                      "content_only_secondary": {"gold": 3, "marker_or_label_gold": 1, "marker_or_label_fn": 1,
                                                 "tp": 2, "fp": 1, "fn": 1, "f1": 4 / 6, "fnr": 1 / 3}}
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



def test_reference_slices_preserve_context_and_report_misses_without_text():
    from scripts.dev_span_audit import reference_slices

    spans = [(0, 3), (3, 6), (6, 11), (11, 14), (14, 15)]
    refs = ["DOC_CONTEXT_1", "DOC_CONTEXT_2", "DOC_C01", "DOC_CONTEXT_3", "DOC_C02"]
    out = reference_slices("Kín\n- ví dụ...;", spans, refs, {0, 2})
    assert out == {
        "context_text": {"gold": 1, "fn": 0},
        "context_marker": {"gold": 1, "fn": 1},
        "clause_text": {"gold": 1, "fn": 0},
        "context_other": {"gold": 1, "fn": 1},
        "clause_other": {"gold": 1, "fn": 1},
    }
    assert "DOC" not in json.dumps(out)


@pytest.mark.parametrize("refs", [[], ["untyped"], ["DOC_CONTEXT_1", "DOC_C02"], [None]])
def test_reject_untyped_or_misaligned_reference_slices(refs):
    from scripts.dev_span_audit import reference_slices

    with pytest.raises(ValueError):
        reference_slices("abc", [(0, 3)], refs, set())


def test_dev_breakdown_conserves_misses_and_never_changes_matching():
    from scripts.dev_span_audit import summarize

    rows = [("abc-ghi", [(0, 3), (3, 4), (4, 7)], [(0, 3), (3, 7)],
             ["A_C1", "A_CONTEXT_2", "A_C02A"]),
            ("abc", [(0, 3)], [], ["B_C01"])]
    scored = summarize(rows, with_references=True)
    parts = scored.pop("reference_slices")
    assert scored == summarize([row[:3] for row in rows])
    assert sum(p["gold"] for p in parts.values()) == scored["gold"]
    assert sum(p["fn"] for p in parts.values()) == scored["fn"]
    assert parts["clause_text"] == {"gold": 3, "fn": 2}


@pytest.mark.parametrize("part,expected", [("-", True), ("  +  ", True), ("a)", True), ("đ)", True), ("(b)", True),
                                           ("2.", True), ("iv)", True), (",", True), ("…", True),
                                           ("Nghĩa vụ", False), ("a) Lương", False), ("2. Quyền lợi:", False)])
def test_marker_only_rows_for_secondary_view(part, expected):
    from scripts.dev_span_audit import marker_only
    assert marker_only(part) is expected


def test_secondary_view_moves_a_matched_marker_to_fp_and_keeps_primary():
    from scripts.dev_span_audit import summarize

    result = summarize([("a) Lương", [(0, 2), (3, 8)], [(0, 2), (3, 8)])])
    assert (result["tp"], result["fp"], result["fn"], result["f1"]) == (2, 0, 0, 1.0)
    content = result["content_only_secondary"]
    assert (content["tp"], content["fp"], content["fn"], content["gold"]) == (1, 1, 0, 1)
