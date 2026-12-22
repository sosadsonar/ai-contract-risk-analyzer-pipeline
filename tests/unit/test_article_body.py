from app.clause.segmenter import segment


def test_article_body_separate_only_for_standalone_prose():
    head = "Điều 3. Công việc"
    body = "Người lao động thực hiện các nhiệm vụ được ghi tại phụ lục kèm theo hợp đồng."
    def parse(text, enabled=True):
        return segment(text, text, [], enable_blank_line_paragraphs=True, enable_article_body=enabled)
    text = head + "\n" + body
    result = parse(text)
    assert result.segmentation_version == "rules_v1.9_dev"
    assert [x.original_text for x in result.clauses] == [head, body]
    assert result.clauses[1].structure.parent_clause_id == result.clauses[0].clause_id
    assert len(parse(text, False).clauses) == 1
    assert len(parse(text[:-1]).clauses) == 1
    assert len(parse(text + "\nGhi chú").clauses) == 1
    assert len(parse("Điều 1. Công ty sẽ\nthực hiện " + body).clauses) == 1
    assert len(parse("Điều 2. Công ty không được yêu cầu\n" + body).clauses) == 1
    assert len(parse(text + "\n" + body).clauses) == 3
