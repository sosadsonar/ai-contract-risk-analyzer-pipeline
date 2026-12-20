from app.clause.segmenter import segment

A='Công ty cung cấp đầy đủ thông tin về công việc đã thỏa thuận trong hợp đồng lao động.'
B='Người lao động thực hiện nhiệm vụ theo phạm vi và các điều kiện được hai bên thỏa thuận.'


def run(text):
    return segment(text,text,[],enable_plus_lists=True,enable_blank_line_paragraphs=True).clauses


def test_independent_complete_lines_can_split():
    text='Điều 1. Nghĩa vụ\n'+A+'\n'+B
    rows=run(text)
    assert len(rows)==2 and rows[1].original_text==B
    assert all(text[x.start_char:x.end_char]==x.original_text for x in rows)


def test_wrapped_sentence_stays_together():
    text='Điều 1. Nghĩa vụ\n'+A[:-1]+'\n'+B
    assert len(run(text))==1


def test_explicit_blank_paragraph_layout_is_preserved():
    text='Điều 1. Nghĩa vụ\n'+A+'\n'+B+'\n\n'+'Công ty và người lao động thỏa thuận đầy đủ những nội dung còn lại bằng văn bản riêng.'
    assert len(run(text))==2


def test_short_labels_do_not_force_split():
    assert len(run('Điều 1. Nội dung\n'+A+'\nGhi chú.'))==1


def test_list_item_sentence_continuation_stays_in_item():
    text='Điều 1. Nội dung\nA) '+A+'\n'+B+'\nB) '+A
    rows=run(text)
    first=next(x for x in rows if x.original_text.startswith('A)'))
    assert B in first.original_text


def test_blank_paragraph_style_elsewhere_in_body_prevents_line_splitting():
    text='Điều 1. Nội dung\n'+A+'\n'+B+'\nĐiều 2. Nội dung tiếp\n'+A+'\n\n'+B
    first=run(text)[0]
    assert B in first.original_text


def test_blank_header_does_not_change_body_line_style():
    text='HỢP ĐỒNG LAO ĐỘNG\n\nCác bên thỏa thuận.\nĐiều 1. Nội dung\n'+A+'\n'+B
    assert any(x.original_text==B for x in run(text))
