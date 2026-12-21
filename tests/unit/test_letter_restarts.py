"""Opt-in recovery of complete letter lists under the same heading."""

import pytest

from app.clause.segmenter import segment
from app.privacy.masker import mask


def parse(lines, *, candidate=True):
    text = "Điều 8. Công việc\n" + "\n".join(lines)
    masked = mask(text)
    return segment(
        text, masked.masked_text, masked.pii_spans, enable_plus_lists=True,
        enable_blank_line_paragraphs=True, enable_irregular_numbers=True,
        enable_letter_restarts=candidate,
    )


def test_complete_runs_preserve_parent_and_offsets():
    rows = [f"{letter}) Gửi phiếu đợt {i} tới demo@example.invalid." for i, letter in enumerate("abcdđab")]
    result = parse(rows)
    assert result.segmentation_version == "rules_v1.8_dev"
    heading, *items = result.clauses
    assert [c.original_text for c in items] == rows
    assert all(c.structure.parent_clause_id == heading.clause_id for c in items)
    assert [c.structure.number for c in items] == list("abcdđab")
    assert len(parse(rows, candidate=False).clauses) == 1


@pytest.mark.parametrize("markers", [
    "a) b) a)", "a) c) a) b)", "a) b) a. b.", "a) b) a) c)", "1) 3) 1) 2)",
])
def test_reject_weak_or_mixed_runs(markers):
    rows = [f"{marker} Ghi chú" for marker in markers.split()]
    assert len(parse(rows).clauses) == 1


def test_explicit_paragraph_layout_keeps_existing_boundaries():
    rows = [f"{letter}) Gửi phiếu đợt {i}." for i, letter in enumerate("abcab")]
    rows.append("\nNội dung trong đoạn độc lập tiếp theo cần được xác nhận khi nhận bàn giao.")
    assert parse(rows).clauses == parse(rows, candidate=False).clauses
