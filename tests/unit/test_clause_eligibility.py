from app.ai.clause_adapter import masked_items_from_segmentation
from app.clause.eligibility import is_eligible_clause_for_classification, source_position_metadata
from app.clause.segmenter import ClauseStructure, SegmentationResult, SegmentedClause


def test_source_only_eligibility():
    assert not is_eligible_clause_for_classification("Điều 1: Nghĩa vụ", {})
    assert not is_eligible_clause_for_classification("ĐẠI DIỆN BÊN A", {})
    assert not is_eligible_clause_for_classification("Nhóm công việc:\nCác việc sau:", {})
    assert not is_eligible_clause_for_classification(
        "Bên A có trách nhiệm trả lương", {"before_first_article": True})
    assert is_eligible_clause_for_classification("Bên A có trách nhiệm trả lương", {})


def test_ascii_dieu_heading_and_first_article_position():
    assert not is_eligible_clause_for_classification("DIEU 1: Nghĩa vụ", {})
    clauses = [
        SegmentedClause("cl_0001", "Thông tin hai bên", 0, 17, ClauseStructure(1, None, None)),
        SegmentedClause("cl_0002", "DIEU 1. Công việc", 18, 35, ClauseStructure(1, "1", None)),
    ]
    positions = source_position_metadata(clauses)
    assert positions[0]["before_first_article"] is True
    assert positions[1]["before_first_article"] is False


def test_adapter_excludes_preamble_and_heading_without_changing_partition():
    parts = ["HỢP ĐỒNG LAO ĐỘNG", "Điều 1: Tiền lương", "Bên A trả lương đúng hạn"]
    source = "\n".join(parts)
    spans = []
    offset = 0
    for index, part in enumerate(parts, 1):
        spans.append(SegmentedClause(f"cl_{index:04d}", part, offset, offset + len(part),
                                     ClauseStructure(1, None, None)))
        offset += len(part) + 1
    result = SegmentationResult(spans)
    items = masked_items_from_segmentation(result, source)
    assert [item.clause_id for item in items] == ["cl_0003"]
    assert len(result.clauses) == 3


def test_blank_placeholder_article_and_dots_only_are_ineligible():
    assert not is_eligible_clause_for_classification("................\n…………", {})
    assert not is_eligible_clause_for_classification(
        "Điều 10. Thỏa thuận khác (nếu có)\n..............\n………………", {}
    )
    assert is_eligible_clause_for_classification(
        "Điều 10. Thỏa thuận khác (nếu có)\nNgười lao động hưởng phụ cấp ăn trưa.", {}
    )


def test_post_article_signature_and_witness_blocks_do_not_swallow_preamble():
    clauses = [
        SegmentedClause("cl_0001", "NGƯỜI LAO ĐỘNG\n(BÊN B)", 0, 22, ClauseStructure(1, None, None)),
        SegmentedClause("cl_0002", "Điều 1. Công việc", 23, 40, ClauseStructure(1, "1", None)),
        SegmentedClause("cl_0003", "Bên B làm việc toàn thời gian.", 41, 71, ClauseStructure(2, None, "cl_0002")),
        SegmentedClause("cl_0004", "NGƯỜI LAO ĐỘNG\n(BÊN B)\nNGƯỜI SỬ DỤNG LAO ĐỘNG\n(BÊN A)", 72, 125, ClauseStructure(1, None, None)),
        SegmentedClause("cl_0005", "- Họ tên: ............", 126, 148, ClauseStructure(2, None, "cl_0004")),
        SegmentedClause("cl_0006", "NGƯỜI LÀM CHỨNG (nếu có):", 149, 174, ClauseStructure(1, None, None)),
        SegmentedClause("cl_0007", "- Ký tên:", 175, 184, ClauseStructure(2, None, "cl_0006")),
    ]
    positions = source_position_metadata(clauses)
    assert positions[0] == {"before_first_article": True, "in_signature_block": False}
    assert positions[1] == {"before_first_article": False, "in_signature_block": False}
    assert positions[2] == {"before_first_article": False, "in_signature_block": False}
    assert all(p["in_signature_block"] is True for p in positions[3:])


def test_hdld003_style_closing_signature_cue_is_excluded():
    clauses = [
        SegmentedClause("cl_0001", "Điều 1. Công việc\nLàm kế toán.", 0, 30, ClauseStructure(1, "1", None)),
        SegmentedClause(
            "cl_0002",
            "NGƯỜI LAO ĐỘNG        NGƯỜI SỬ DỤNG LAO ĐỘNG\n(Ký, ghi rõ họ tên)   (Ký, ghi rõ họ tên)",
            31, 117, ClauseStructure(1, None, None),
        ),
    ]
    positions = source_position_metadata(clauses)
    assert positions[0]["in_signature_block"] is False
    assert positions[1]["in_signature_block"] is True
