import pytest

from scripts.n2_boundary_audit import compare_lists


def test_prefix_split_compared_only_on_same_unique_line():
    left = "Hợp đồng\n- Ca sáng\n- Ca trưa\n- Ca trưa"
    right = "Hợp đồng\n\n- Ca sáng\n- Ca trưa\n+ Ca tối"
    result = compare_lists(left, [(0, 8), (8, 11), (11, 18), (18, len(left))],
                           right, [(0, 8), (10, 19), (20, len(right))])
    assert result["shared_unique"] == result["left_separate"] == 1
    assert result["right_separate"] == 0
    assert result["different"] == 1
    assert "sáng" not in str(result)


def test_no_guess_for_partial_or_overlapping_reference():
    with pytest.raises(ValueError):
        compare_lists("- ABC", [(0, 3), (2, 5)], "- ABC", [(0, 5)])
    result = compare_lists("- ABC", [(2, 5)], "- ABC", [(0, 5)])
    assert not result["comparable"]


def test_same_line_and_prefix_with_whitespace():
    left = " a) Ký nhận"
    right = "a) Ký nhận\r\n"
    result = compare_lists(left, [(1, len(left))], right, [(0, len(right))])
    assert result["comparable"] == 1
    assert result["different"] == 0
