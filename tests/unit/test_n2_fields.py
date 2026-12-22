from app.clause.segmenter import segment


def test_fields_keep_title_context_and_offsets():
    lines = ["Điều 2: Điều kiện", "Địa điểm: Hà Nội", "Thời hạn: 12 tháng", "Ca làm: 08:00 đến 17:00"]
    def parse(rows, enabled=True):
        text = "\n".join(rows)
        return segment(text, text, [], enable_blank_line_paragraphs=True, enable_article_fields=enabled)
    new = parse(lines)
    assert [x.original_text for x in new.clauses] == lines
    assert new.segmentation_version == "rules_v1.12_dev"
    assert all(x.structure.parent_clause_id == new.clauses[0].clause_id for x in new.clauses[1:])
    listed = lines + ["Nhiệm vụ:", "- Báo cáo.", "- Đối chiếu."]
    assert [x.original_text for x in parse(listed).clauses] == listed
    for rows in [lines[:2], lines + ["Nhiệm vụ:"], lines + ["Nhiệm vụ:", "Điều 3. Tiền lương"],
                 [lines[0], "Bắt đầu lúc 08:00", "Kết thúc lúc 17:00"], [lines[0], "Bên A cam kết:", "Bàn giao thiết bị."],
                 [lines[0], "Địa điểm: Hà Nội", "nội dung nối tiếp", lines[2]],
                 [lines[0], "Trừ khi: bên kia đồng ý", lines[2]]]:
        assert parse(rows).clauses == parse(rows, False).clauses


def test_signature_is_separate_but_preserved():
    heading = "Điều 4. Thực hiện hợp đồng"
    body = "Hợp đồng có hiệu lực kể từ ngày hai bên cùng ký vào văn bản này."
    sign = "NGƯỜI LAO ĐỘNG      NGƯỜI SỬ DỤNG LAO ĐỘNG\n(Ký ghi rõ họ tên)     (Ký tên và đóng dấu)"
    text = heading + "\n" + body + "\n\n" + sign

    def parse(t):
        return segment(t, t, [], enable_blank_line_paragraphs=True, enable_article_fields=True)

    result = parse(text)
    assert result.clauses[-1].original_text == sign
    assert result.clauses[-1].structure.parent_clause_id is None
    assert result.clauses[-2].original_text.endswith(body)
    assert len(parse(text.replace("Ký tên", "Đại diện")).clauses) == 1
    assert len(parse(text.replace("NGƯỜI LAO ĐỘNG", "THÔNG BÁO")).clauses) == 1
    assert len(parse(text + "\nPhụ lục").clauses) == 1
    nonbreaking = text.replace("      ", "\u00a0" * 6)
    assert parse(nonbreaking).clauses[-1].original_text == sign.replace("      ", "\u00a0" * 6)


def test_two_labelled_values_in_one_bullet():
    head = "Điều 2. Công việc\n- Nhiệm vụ chính.\n- Vị trí: Trợ lý.\n"

    def parse(tail, enabled=True):
        text = head + tail
        return segment(text, text, [], enable_blank_line_paragraphs=True,
                       enable_plus_lists=True, enable_article_fields=enabled).clauses

    line = "Nơi làm việc: Hà Nội"
    clauses = parse(line)
    assert [x.original_text for x in clauses] == (head + line).splitlines()
    assert clauses[-1].structure.parent_clause_id == clauses[-2].clause_id
    assert len(parse(line, False)) == 3
    for tail in ["Trừ khi: có thỏa thuận khác", "Ca 08:00", "Lưu ý:", "nội dung: còn tiếp",
                 "Ví dụ: Hà Nội", "Địa điểm: Hà Nội\nhoặc nơi khác"]:
        assert parse(tail) == parse(tail, False)
