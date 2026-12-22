"""C-01 (a): segment() — INV-02/03 (SKELETON §9), fallback paragraph, fixture, PII, giới hạn."""

from pathlib import Path

import pytest
from app.clause.segmenter import (
    LONG_CLAUSE_CHARS,
    SEGMENTATION_SCHEMA_VERSION,
    boundary_guard,
    segment,
)
from app.domain.errors import ValidationReject
from app.privacy.masker import mask
from app.privacy.pii_types import PiiSpan, PiiType

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "segmentation"


def load(name: str) -> str:
    return (FIX / name).read_text(encoding="utf-8")


def run(text: str, *, enable_plus_lists: bool = False):
    m = mask(text)
    return segment(text, m.masked_text, m.pii_spans, enable_plus_lists=enable_plus_lists)


def test_blank_line_tail_splits_complete_paragraph_but_not_single_newline():
    first = "- Người lao động thực hiện công việc và báo cáo kết quả theo lịch đã thống nhất."
    second = "Công ty thanh toán đầy đủ tiền lương vào ngày đã thống nhất trong hợp đồng."
    text = f"Điều 1. Nghĩa vụ\n{first}\nMột dòng tiếp nối trong cùng mục.\n\n{second}"
    masked = mask(text)
    result = segment(text, masked.masked_text, masked.pii_spans,
                     enable_blank_line_paragraphs=True)
    check_partition(text, result)
    assert result.segmentation_version == "rules_v1.5"
    assert result.clauses[-1].original_text == second
    assert any("Một dòng tiếp nối" in c.original_text for c in result.clauses[:-1])


def test_blank_line_tail_keeps_short_or_incomplete_following_line():
    first = "- Người lao động thực hiện công việc và báo cáo kết quả theo lịch đã thống nhất."
    for following in ("Ký tên.", "Công ty thanh toán đầy đủ tiền lương vào ngày đã thống nhất trong hợp đồng:"):
        text = f"Điều 1. Nghĩa vụ\n{first}\n\n{following}"
        masked = mask(text)
        baseline = segment(text, masked.masked_text, masked.pii_spans)
        result = segment(text, masked.masked_text, masked.pii_spans,
                         enable_blank_line_paragraphs=True)
        check_partition(text, result)
        assert len(result.clauses) == len(baseline.clauses)


def check_partition(text: str, result):
    """INV-02 + INV-03 + mọi ký tự khác khoảng trắng thuộc đúng một clause."""
    covered = [False] * len(text)
    prev_end = 0
    for c in result.clauses:
        assert text[c.start_char : c.end_char] == c.original_text  # INV-02
        assert c.original_text == c.original_text.strip()
        assert c.start_char >= prev_end and c.end_char > c.start_char  # INV-03
        prev_end = c.end_char
        for i in range(c.start_char, c.end_char):
            covered[i] = True
    for i, ch in enumerate(text):
        assert covered[i] or ch.isspace(), f"ký tự {i}={ch!r} không thuộc clause nào"
    ids = [c.clause_id for c in result.clauses]
    assert ids == [f"cl_{i + 1:04d}" for i in range(len(ids))]  # theo start_char tăng dần


# ---------------------------------------------- fixture nested_article_subclauses
def test_nested_article_subclauses_partition_and_hierarchy():
    text = load("nested_article_subclauses.txt")
    r = run(text)
    check_partition(text, r)
    by_num: dict = {}
    for c in r.clauses:  # số trùng ("1", "2" ở Điều 3): giữ bản đầu tiên = Điều
        by_num.setdefault(c.structure.number, c)

    # Preamble "HỢP ĐỒNG LAO ĐỘNG" (<40 ký tự, không có neighbor) vẫn là clause riêng, không level
    assert r.clauses[0].original_text == "HỢP ĐỒNG LAO ĐỘNG"
    assert r.clauses[0].structure.number is None

    # "Điều 2" chỉ gồm heading + lời dẫn trước 2.1 — KHÔNG bao trùm child (TDD §11.2)
    d2 = by_num["2"]
    assert d2.original_text.startswith("Điều 2. Tiền lương")
    assert d2.original_text.endswith("được thỏa thuận như sau:")
    assert "2.1" not in d2.original_text

    # 2.2 kết thúc trước a); a), b) là con của 2.2; 2.3 là anh em của 2.2
    assert by_num["2.2"].original_text == "2.2 Phụ cấp, gồm:"
    assert by_num["a"].structure.parent_clause_id == by_num["2.2"].clause_id
    assert by_num["b"].structure.level == by_num["a"].structure.level == 3
    assert by_num["2.3"].structure.parent_clause_id == d2.clause_id
    assert by_num["2.1"].structure.parent_clause_id == d2.clause_id

    # Điều 1 chỉ có heading, rồi tới 1.1 (parent chỉ gồm heading — hợp lệ)
    assert by_num["1"].original_text == "Điều 1. Công việc và địa điểm làm việc"

    # numbered "1." / "2." dưới Điều 3 là con của Điều 3
    d3 = by_num["3"]
    numbered = [c for c in r.clauses if c.structure.parent_clause_id == d3.clause_id]
    assert [c.structure.number for c in numbered] == ["1", "2"]
    assert all(c.structure.level == 2 for c in numbered)


def test_no_clause_contains_another_clause_span():
    text = load("nested_article_subclauses.txt")
    r = run(text)
    for a, b in zip(r.clauses, r.clauses[1:]):
        assert a.end_char <= b.start_char


# ------------------------------------------------------------------ fixture paragraph_fallback
def test_paragraph_fallback_without_headings():
    text = load("paragraph_fallback.txt")
    r = run(text)
    check_partition(text, r)
    assert all(
        c.structure.number is None and c.structure.parent_clause_id is None for c in r.clauses
    )
    assert all(c.structure.level == 1 for c in r.clauses)
    # "Lương" (<40 ký tự) được gộp với đoạn kế tiếp, không đứng riêng
    texts = [c.original_text for c in r.clauses]
    assert any(t.startswith("Lương\n\nHai bên") for t in texts)
    assert not any(t == "Lương" for t in texts)
    assert len(r.clauses) == 4


def test_no_blank_lines_splits_by_line_never_mid_line():
    text = (
        "Người lao động làm việc tám giờ mỗi ngày tại văn phòng công ty.\n"
        "Công ty trả lương vào ngày năm hằng tháng bằng chuyển khoản ngân hàng.\n"
        "Hợp đồng lập thành hai bản có giá trị pháp lý như nhau giữa các bên."
    )
    r = run(text)
    check_partition(text, r)
    assert [c.original_text for c in r.clauses] == text.split("\n")


def test_short_trailing_paragraph_merges_into_previous():
    long_p = "Người lao động làm việc tám giờ mỗi ngày tại văn phòng công ty."
    text = f"{long_p}\n\nKý tên"
    r = run(text)
    check_partition(text, r)
    assert len(r.clauses) == 1 and r.clauses[0].original_text == text


# ------------------------------------------------------------------ list tin cậy / false positive
def test_lists_false_positives_do_not_create_boundaries():
    text = load("lists_false_positives.txt")
    r = run(text)
    check_partition(text, r)
    nums = [c.structure.number for c in r.clauses]
    # "2.000.000 đồng" và "a)" lẻ nằm trong clause Điều 4; hai gạch đầu dòng thành 2 clause
    assert nums == ["4", "5", None, None]
    d4 = r.clauses[0].original_text
    assert "2.000.000" in d4 and "a) một mục lẻ" in d4
    assert all(c.structure.parent_clause_id == r.clauses[1].clause_id for c in r.clauses[2:])


def test_repeated_plus_list_items_are_individual_clauses():
    item_a = "+ Thực hiện công việc được giao và báo cáo kết quả cho bộ phận liên quan theo lịch đã thỏa thuận."
    item_b = "+ Phối hợp với bộ phận liên quan và hoàn thành các nghĩa vụ được mô tả trong hợp đồng."
    text = (
        "Điều 1. Nhiệm vụ\n"
        f"{item_a}\n"
        f"{item_b}\n"
        "Điều 2. Thời hạn\n"
    )
    result = run(text, enable_plus_lists=True)
    check_partition(text, result)
    assert [c.original_text for c in result.clauses] == [
        "Điều 1. Nhiệm vụ",
        item_a,
        item_b,
        "Điều 2. Thời hạn",
    ]
    assert all(c.structure.parent_clause_id == result.clauses[0].clause_id for c in result.clauses[1:3])


def test_plus_list_candidate_is_disabled_by_default():
    text = "Điều 1. Nhiệm vụ\n+ Việc A.\n+ Việc B.\nĐiều 2. Thời hạn\n"
    default = run(text)
    candidate = run(text, enable_plus_lists=True)
    check_partition(text, default)
    check_partition(text, candidate)
    assert len(default.clauses) == 2
    assert default.segmentation_version == "rules_v1.1"
    assert len(candidate.clauses) == 2  # parent block shorter than 160 characters
    assert candidate.segmentation_version == "rules_v1.2"


def test_lone_plus_line_stays_with_parent_clause():
    text = "Điều 1. Nội dung\n+ Một dòng đơn lẻ.\nĐiều 2. Kết thúc\n"
    result = run(text, enable_plus_lists=True)
    check_partition(text, result)
    assert len(result.clauses) == 2
    assert "+ Một dòng đơn lẻ." in result.clauses[0].original_text


def test_plus_items_can_be_children_of_a_dash_item():
    item_a = "+ Thực hiện việc A theo yêu cầu đã được hai bên thống nhất trong hợp đồng và báo cáo kết quả."
    item_b = "+ Thực hiện việc B theo yêu cầu đã được hai bên thống nhất trong hợp đồng và báo cáo kết quả."
    text = (
        "Điều 1. Nhiệm vụ\n"
        "- Nhóm công việc thứ nhất:\n"
        f"{item_a}\n"
        f"{item_b}\n"
        "- Nhóm công việc thứ hai.\n"
    )
    result = run(text, enable_plus_lists=True)
    check_partition(text, result)
    assert len(result.clauses) == 5
    dash = result.clauses[1]
    assert all(c.structure.parent_clause_id == dash.clause_id for c in result.clauses[2:4])


# ------------------------------------------------------------------ PII / placeholder
def test_boundary_not_inside_placeholder_and_len_preserved():
    text = "Điều 1. Các bên\nEmail của người lao động: nguyenvana@example.com\nĐiều 2. Lương\n"
    m = mask(text)
    assert len(m.masked_text) == len(text)
    r = segment(text, m.masked_text, m.pii_spans)
    check_partition(text, r)
    for c in r.clauses:
        assert boundary_guard(c.start_char, m.pii_spans) and boundary_guard(c.end_char, m.pii_spans)
    # clause_text lấy từ canonical (còn email thật), không phải masked
    assert "nguyenvana@example.com" in r.clauses[0].original_text


def test_heading_inside_placeholder_is_not_a_boundary():
    # PII span giả: phủ trọn "Điều 2..." nên heading ở giữa placeholder phải bị bỏ.
    text = "Điều 1. A\nxx Điều 2. B yy\nĐiều 3. C\n"
    start = text.index("xx")
    span = PiiSpan(PiiType.LEGAL_ENTITY, start, start + len("xx Điều 2. B yy"))
    masked = text[:start] + "<ORG>" + "_" * (span.end - span.start - 5) + text[span.end :]
    r = segment(text, masked, [span])
    check_partition(text, r)
    assert [c.structure.number for c in r.clauses] == ["1", "3"]


def test_mismatched_length_is_rejected():
    with pytest.raises(ValueError, match="INV-01"):
        segment("abc", "ab", [])


# ------------------------------------------------------------------ giới hạn
def test_too_many_clauses_rejects():
    text = "\n".join(f"Điều {i}. Nội dung điều khoản số {i}" for i in range(1, 152))
    with pytest.raises(ValidationReject) as e:
        run(text)
    assert e.value.code == "TOO_MANY_CLAUSES"


def test_exactly_max_clauses_is_ok():
    text = "\n".join(f"Điều {i}. Nội dung điều khoản số {i}" for i in range(1, 151))
    r = run(text)
    assert len(r.clauses) == 150
    check_partition(text, r)


def test_long_clause_kept_whole_with_warning():
    body = "Điều 1. Dài\n" + ("Người lao động có nghĩa vụ tuân thủ nội quy. " * 120)
    assert len(body) > LONG_CLAUSE_CHARS
    r = run(body)
    assert len(r.clauses) == 1 and r.clauses[0].original_text == body.strip()
    assert r.warnings and "cl_0001" in r.warnings[0]


# ------------------------------------------------------------------ tổng quát
@pytest.mark.parametrize("text", ["", "   \n\n  ", "\n"])
def test_blank_input_gives_no_clauses(text):
    assert run(text).clauses == []


def test_unicode_offsets_are_code_points_not_utf16():
    # 😀 (U+1F600) ngoài BMP: 1 code point, 2 đơn vị UTF-16 — offset phải theo code point (INV-04).
    text = "Điều 1. Vui 😀 vẻ\nĐiều 2. Tiếp\n"
    r = run(text)
    check_partition(text, r)
    assert r.clauses[0].original_text == "Điều 1. Vui 😀 vẻ"
    assert r.clauses[1].start_char == len("Điều 1. Vui 😀 vẻ\n")


def test_nfc_decomposed_input_is_still_a_partition():
    import unicodedata

    text = unicodedata.normalize("NFC", "Điều 1. Công việc\nĐiều 2. Lương\n")
    r = run(text)
    check_partition(text, r)


def test_to_dict_matches_segmentation_v1_shape():
    text = load("nested_article_subclauses.txt")
    d = run(text).to_dict()
    assert d["schema_version"] == SEGMENTATION_SCHEMA_VERSION == "segmentation_v1"
    assert d["segmentation_version"] == "rules_v1.1" and d["offset_unit"] == "unicode_code_point"
    c0 = d["clauses"][0]
    assert set(c0) == {"clause_id", "original_text", "start_char", "end_char", "structure"}
    assert set(c0["structure"]) == {"level", "number", "parent_clause_id"}


def test_segmentation_is_deterministic():
    text = load("nested_article_subclauses.txt")
    assert run(text).to_dict() == run(text).to_dict()


def test_list_resets_rules_v14_splits_multi_run_article_and_keeps_partition():
    text = (
        "Điều 3. Nghĩa vụ và quyền lợi\n"
        "Nghĩa vụ\n"
        "a) Thực hiện đúng công việc được giao.\n"
        "b) Chấp hành kỷ luật lao động.\n"
        "Quyền lợi\n"
        "a) Hưởng lương theo thỏa thuận.\n"
        "b) Nghỉ phép năm có hưởng lương.\n"
    )
    masked = mask(text)
    v13 = segment(text, masked.masked_text, masked.pii_spans, enable_plus_lists=True, enable_blank_line_paragraphs=True)
    v14 = segment(
        text, masked.masked_text, masked.pii_spans,
        enable_plus_lists=True, enable_blank_line_paragraphs=True, enable_list_resets=True,
    )
    check_partition(text, v13)
    check_partition(text, v14)
    assert v13.segmentation_version == "rules_v1.5"
    assert len(v13.clauses) == 1
    assert v14.segmentation_version == "rules_v1.4"
    assert len(v14.clauses) == 5
    assert [c.structure.number for c in v14.clauses] == ["3", "a", "b", "a", "b"]


# ---- rules_v1.9_dev (issue #69, N1): opt-in line items, signature block, preamble block ----

V19_BASE = dict(enable_plus_lists=True, enable_blank_line_paragraphs=True,
                enable_irregular_numbers=True, enable_letter_restarts=True)
V19_ALL = dict(V19_BASE, enable_line_items=True, enable_signature_block=True, enable_preamble_block=True)


def run_v19(text: str, **flags):
    masked = mask(text)
    result = segment(text, masked.masked_text, masked.pii_spans, **{**V19_BASE, **flags})
    check_partition(text, result)
    return result


def texts(result):
    return [c.original_text for c in result.clauses]


def test_v19_flags_are_off_by_default_and_versioned():
    text = "Điều 1. Điều khoản chung\nLoại hợp đồng: không xác định thời hạn.\nĐịa điểm làm việc: Hà Nội."
    masked = mask(text)
    assert segment(text, masked.masked_text, masked.pii_spans).segmentation_version == "rules_v1.1"
    assert run_v19(text).segmentation_version == "rules_v1.8_dev"
    assert run_v19(text, **V19_ALL).segmentation_version == "rules_v1.9_dev+lines+signature+preamble"
    assert run_v19(text, enable_line_items=True).segmentation_version == "rules_v1.9_dev+lines"


def test_v19_line_items_split_unmarked_lines_under_article_and_keep_parent():
    text = (
        "Điều 1: Điều khoản chung\n"
        "Loại hợp đồng lao động: không xác định thời hạn.\n"
        "Địa điểm làm việc: trụ sở công ty.\n"
        "Nhiệm vụ công việc như sau:\n"
        "– Thực hiện công việc theo đúng chức danh chuyên môn.\n"
        "– Hoàn thành công việc khác theo yêu cầu của công ty.\n"
    )
    before, after = run_v19(text), run_v19(text, enable_line_items=True)
    assert before.clauses[0].original_text.count("\n") == 3  # heading swallows three lines
    assert texts(after)[:4] == [
        "Điều 1: Điều khoản chung",
        "Loại hợp đồng lao động: không xác định thời hạn.",
        "Địa điểm làm việc: trụ sở công ty.",
        "Nhiệm vụ công việc như sau:",
    ]
    article_id = after.clauses[0].clause_id
    assert all(c.structure.parent_clause_id == article_id for c in after.clauses[1:4])
    assert all(c.structure.parent_clause_id == article_id for c in after.clauses[4:])


def test_v19_last_letter_item_does_not_swallow_following_paragraphs():
    text = (
        "Điều 5: Đơn phương chấm dứt hợp đồng\n"
        "a) Người lao động thường xuyên không hoàn thành công việc.\n"
        "b) Người lao động vi phạm pháp luật.\n"
        "Khi đơn phương chấm dứt hợp đồng phải báo trước theo quy định.\n"
        "Người lao động\n"
        "Người lao động có quyền đơn phương chấm dứt hợp đồng theo luật.\n"
    )
    result = run_v19(text, enable_line_items=True)
    assert texts(result)[2:] == [
        "b) Người lao động vi phạm pháp luật.",
        "Khi đơn phương chấm dứt hợp đồng phải báo trước theo quy định.",
        "Người lao động",
        "Người lao động có quyền đơn phương chấm dứt hợp đồng theo luật.",
    ]


def test_v19_repeated_letter_lists_take_their_subheading():
    text = (
        "Điều 3: Nghĩa vụ và quyền lợi của người lao động\n"
        "Nghĩa vụ\n"
        "a) Thực hiện công việc được giao đúng thời hạn.\n"
        "b) Chấp hành kỷ luật lao động của công ty.\n"
        "Quyền lợi\n"
        "a) Tiền lương và phụ cấp:\n"
        "– Mức lương chính: theo thỏa thuận.\n"
        "– Phụ cấp trách nhiệm: theo quy chế.\n"
        "b) Các quyền lợi khác:\n"
        "– Khen thưởng theo kết quả công việc.\n"
        "– Nghỉ phép năm theo quy định.\n"
    )
    result = run_v19(text, enable_line_items=True)
    out = texts(result)
    assert out[0] == "Điều 3: Nghĩa vụ và quyền lợi của người lao động\nNghĩa vụ"
    assert out[2] == "b) Chấp hành kỷ luật lao động của công ty."  # `Quyền lợi` left this item
    assert out[3] == "Quyền lợi\na) Tiền lương và phụ cấp:"
    assert "b) Các quyền lợi khác:" in out
    assert [c.structure.number for c in result.clauses if c.structure.number] == ["3", "a", "b", "a", "b"]


def test_v19_numbered_subheading_missed_by_parser_is_split_from_dash_item():
    text = (
        "Điều 5: Nghĩa vụ và quyền lợi của người sử dụng lao động\n"
        "1.\u00a0 Nghĩa vụ :\n"
        "- Thực hiện đầy đủ những điều kiện cần thiết đã cam kết.\n"
        "- Thanh toán đầy đủ, đúng hạn các chế độ cho người lao động.\n"
        "2. Quyền lợi:\n"
        "- Điều hành người lao động hoàn thành công việc theo hợp đồng.\n"
        "- Có quyền đòi bồi thường theo quy định của pháp luật.\n"
    )
    before, after = run_v19(text), run_v19(text, enable_line_items=True)
    assert any(c.original_text.endswith("\n2. Quyền lợi:") for c in before.clauses)
    assert texts(after)[0] == "Điều 5: Nghĩa vụ và quyền lợi của người sử dụng lao động\n1.\u00a0 Nghĩa vụ :"
    assert "2. Quyền lợi:" in texts(after)
    assert "- Thanh toán đầy đủ, đúng hạn các chế độ cho người lao động." in texts(after)


def test_v19_filler_lines_and_short_dash_items():
    text = (
        "Điều 2. Chế độ làm việc\n"
        "Thời gian làm việc: 8 giờ mỗi ngày.\n"
        "Từ ngày thứ hai đến ngày thứ sáu:\n"
        "– Buổi sáng : ...\n"
        "– Buổi chiều: ...\n"
        "Công ty cấp phát công cụ, thiết bị phục vụ công việc.\n"
        "Điều 8. Kỷ luật lao động\n"
        "- Các trường hợp người sử dụng lao động được áp dụng hình thức khiển trách:\n"
        "..............................................\n"
        "- Các trường hợp người sử dụng lao động được áp dụng hình thức sa thải:\n"
        "..............................................\n"
    )
    out = texts(run_v19(text, enable_line_items=True))
    assert "Từ ngày thứ hai đến ngày thứ sáu:\n– Buổi sáng : ...\n– Buổi chiều: ..." in out
    assert "Công ty cấp phát công cụ, thiết bị phục vụ công việc." in out
    assert "- Các trường hợp người sử dụng lao động được áp dụng hình thức khiển trách:" in out
    assert out.count("..............................................") == 2


def test_v19_line_items_skip_paragraph_layouts():
    lines = [f"Câu số {i} của điều khoản có nội dung đầy đủ." for i in range(6)]
    text = "Điều 1. Điều khoản chung\n" + "\n\n".join(lines)
    assert texts(run_v19(text, enable_line_items=True)) == texts(run_v19(text))


def test_v19_signature_and_preamble_blocks_are_single_ineligible_spans():
    from app.clause.eligibility import is_eligible_clause_for_classification, source_position_metadata

    text = (
        "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM\n"
        "Độc lập - Tự do - Hạnh phúc\n"
        "HỢP ĐỒNG LAO ĐỘNG\n"
        "Hôm nay, chúng tôi gồm có các bên dưới đây cùng thỏa thuận.\n"
        "Điều 1. Thời hạn hợp đồng\n"
        "- Hợp đồng lao động: không xác định thời hạn.\n"
        "- Thời gian thử việc: hai tháng kể từ ngày bắt đầu.\n"
        "Điều 2. Điều khoản thi hành\n"
        "- Hợp đồng này được lập thành 02 bản có giá trị như nhau.\n"
        "- Hai bên cam kết thực hiện đúng các điều khoản trên.\n"
        "\n"
        "NGƯỜI LAO ĐỘNG                NGƯỜI SỬ DỤNG LAO ĐỘNG\n"
        "- Họ tên: ..........................\n"
        "- Ký tên:\n"
    )
    before = run_v19(text)
    result = run_v19(text, enable_signature_block=True, enable_preamble_block=True)
    assert len(result.clauses) < len(before.clauses)
    first, last = result.clauses[0], result.clauses[-1]
    assert first.original_text.startswith("CỘNG HÒA") and first.original_text.endswith("cùng thỏa thuận.")
    assert last.original_text.startswith("NGƯỜI LAO ĐỘNG") and last.original_text.endswith("- Ký tên:")
    assert result.clauses[-2].original_text == "- Hai bên cam kết thực hiện đúng các điều khoản trên."
    positions = source_position_metadata(result.clauses)
    assert positions[0]["before_first_article"]
    assert not is_eligible_clause_for_classification(first.original_text, positions[0])
    assert not is_eligible_clause_for_classification(last.original_text, positions[-1])


def test_v19_all_flags_keep_pii_boundaries():
    text = (
        "Điều 1. Thông tin liên hệ\n"
        "Email liên hệ: nguyen.van.a@example.com.\n"
        "Điện thoại: 0912345678.\n"
        "\n"
        "NGƯỜI LAO ĐỘNG\n"
        "Nguyễn Văn A\n"
    )
    masked = mask(text)
    result = segment(text, masked.masked_text, masked.pii_spans, **V19_ALL)
    check_partition(text, result)
    for c in result.clauses:
        assert boundary_guard(c.start_char, masked.pii_spans)
        assert boundary_guard(c.end_char, masked.pii_spans)
