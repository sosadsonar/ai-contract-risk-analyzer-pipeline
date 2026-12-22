import pytest
from app.ai.clause_adapter import masked_items_from_segmentation
from app.clause.eligibility import is_eligible_clause_for_classification, source_position_metadata
from app.clause.segmenter import ClauseStructure, SegmentationResult, SegmentedClause, segment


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


@pytest.mark.parametrize("body", [
    "Người làm chứng xác nhận việc bàn giao.",
    "Người làm chứng (nếu có) phải ký biên bản.",
    "Đại diện bên A chịu trách nhiệm lập biên bản.",
    "Người làm chứng:\nHai bên thống nhất mời người chứng kiến việc bàn giao.",
])
def test_signature_cues_in_article_body_do_not_exclude_following_articles(body):
    source = (
        "Điều 1. Công việc\nThực hiện kiểm toán.\n"
        f"Điều 2. Nghĩa vụ\n{body}\n"
        "Điều 3. Tiền lương\nLương được trả hàng tháng."
    )
    result = segment(source, source, [], enable_plus_lists=True, enable_blank_line_paragraphs=True)
    assert len(result.clauses) == 3
    assert all(not meta["in_signature_block"] for meta in source_position_metadata(result.clauses))
    assert [item.clause_id for item in masked_items_from_segmentation(result, source)] == [
        clause.clause_id for clause in result.clauses
    ]


def test_mixed_last_article_keeps_obligation_and_excludes_separate_form_tail():
    parts = [
        "Thông tin người sử dụng lao động\nĐẠI DIỆN BÊN A",
        "Điều 1. Công việc\nBên B thực hiện kiểm kê.",
        "Điều 2. Hiệu lực\nHai bên giữ một bản.\nNGƯỜI LAO ĐỘNG\n(BÊN B)",
        "Họ và tên: ........................",
        "NGƯỜI LÀM CHỨNG (nếu có):\n- Ký tên:",
    ]
    source = "\n".join(parts)
    clauses = []
    offset = 0
    for index, part in enumerate(parts, 1):
        clauses.append(SegmentedClause(
            f"cl_{index:04d}", part, offset, offset + len(part), ClauseStructure(1, None, None),
        ))
        offset += len(part) + 1

    positions = source_position_metadata(clauses)
    assert [p["in_signature_block"] for p in positions] == [False, False, False, True, True]
    assert [item.clause_id for item in masked_items_from_segmentation(SegmentationResult(clauses), source)] == [
        "cl_0002", "cl_0003",
    ]


def test_standalone_witness_label_only_starts_signature_tail_after_last_article():
    parts = [
        "Điều 1. Công việc\nThực hiện kiểm toán.",
        "Người làm chứng:\nHai bên mời đại diện công đoàn dự bàn giao.",
        "Điều 2. Tiền lương\nThanh toán vào cuối tháng.",
        "NGƯỜI LÀM CHỨNG (nếu có):",
        "Họ và tên: ........................",
    ]
    clauses = [SegmentedClause(str(i), part, 0, len(part), ClauseStructure(1, None, None))
               for i, part in enumerate(parts)]
    assert [p["in_signature_block"] for p in source_position_metadata(clauses)] == [
        False, False, False, True, True,
    ]


@pytest.mark.parametrize("line", [
    "Điều 2. Công ty giữ bản gốc hộ chiếu của người lao động.",
    "ĐIỀU 7: Bên B làm việc tại Hà Nội",
    "Điều 3. Thời gian làm việc 48 giờ/tuần",
    "Điều 5. Mỗi lần đi trễ, nhân viên bị trừ tiền lương.",
    "Điều 6: Khi bàn giao, người lao động phải hoàn trả thiết bị",
    "Điều 10. Việc nhận hàng thực hiện theo biên bản kèm theo hợp đồng này.",
])
def test_article_with_inline_obligation_survives(line):
    assert is_eligible_clause_for_classification(line, {})


@pytest.mark.parametrize("line", [
    "Điều 2. Nghĩa vụ của người lao động.", "Điều 5: Hình thức trả lương",
    "Điều 1. Bên A:", "Điều 3. Tiền lương, tiền thưởng và các khoản phụ cấp khác.",
    "Điều 4. ........................", "Điều 7. Quyền và nghĩa vụ của Bên B",
])
def test_inline_titles_remain_excluded(line):
    assert not is_eligible_clause_for_classification(line, {})


def test_inline_prose_with_multiple_sentences_is_not_a_heading():
    line = ("Điều 11. Đối với mỗi ca, thủ kho kiểm tra số lượng hàng và lập phiếu bàn giao. "
            "Trưởng ca ký phiếu và lưu tại phòng trực.")
    assert is_eligible_clause_for_classification(line, {})


def test_equipment_in_article_title_is_not_a_passive_obligation():
    assert not is_eligible_clause_for_classification("Điều 12. Thiết bị được cấp và công cụ làm việc", {})
    assert not is_eligible_clause_for_classification("Điều 6. Trang thiết bị và đào tạo", {})
    assert is_eligible_clause_for_classification("Điều 6. Người lao động được cấp thiết bị.", {})


@pytest.mark.parametrize("span", [
    "Điều 3: Nghĩa vụ và quyền lợi của người lao động\nNghĩa vụ",
    "Điều 5: Nghĩa vụ và quyền lợi của Người sử dụng lao động\n1.  Nghĩa vụ :",
    "Điều 7. Quyền và nghĩa vụ của người sử dụng lao động\n1. Quyền của người sử dụng lao động:",
    "Người lao động",
    "Quyền lợi",
    "- Nhiệm vụ công việc như sau:",
    "- Chế độ nghỉ ngơi các ngày lễ, tết, phép năm:",
])
def test_headings_and_labels_are_not_classified(span):
    assert not is_eligible_clause_for_classification(span, {})


@pytest.mark.parametrize("span", [
    "- Các trường hợp người sử dụng lao động được áp dụng hình thức khiển trách:",
    "- Công việc phải làm (ghi rõ các công việc người lao động phải thực hiện hằng ngày):",
    "Điều 3: Tiền lương\nMức lương: 10.000.000 đồng/tháng.",
    "Điều 4: Nghĩa vụ\nNgười lao động phải tuân thủ nội quy.",
    "Lương: 10 triệu",
    "Người lao động được nghỉ phép năm.",
])
def test_substantive_lines_stay_classified(span):
    assert is_eligible_clause_for_classification(span, {})
