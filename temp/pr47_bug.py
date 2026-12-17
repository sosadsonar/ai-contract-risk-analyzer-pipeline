import sys
sys.path.insert(0, "backend")

##################
#     TEST 1     #
##################

from app.clause.eligibility import (
    is_eligible_clause_for_classification,
    source_position_metadata,
)
from app.clause.segmenter import segment

text = (
    "Điều 1. Công việc\nThực hiện kiểm toán.\n"
    "Điều 2. Nghĩa vụ\nNgười làm chứng xác nhận việc bàn giao.\n"
    "Điều 3. Tiền lương\nLương được trả hàng tháng."
)

result = segment(
    text,
    text,
    [],
    enable_plus_lists=True,
    enable_blank_line_paragraphs=True,
)

print("[Result 1]")
for clause, meta in zip(result.clauses, source_position_metadata(result.clauses)):
    print(
        clause.original_text.splitlines()[0],
        "signature=", meta["in_signature_block"],
        "eligible=", is_eligible_clause_for_classification(clause.original_text, meta),
    )

print(
    "[Kì vọng 1]\n",
    "Cả ba điều đều có signature=False và eligible=True\n",  
    "Câu về người làm chứng nằm trong nội dung Điều 2, và Điều 3 vẫn là điều khoản tiền lương."
)
print()

##################
#     TEST 2     #
##################

from app.clause.structure_parser import parse_structure

text_heads = (
    "Điều 3. Nội dung\n"
    "I. Mục đầu lượt một\n"
    "II. Mục hai lượt một\n"
    "I. Mục đầu lượt hai\n"
    "II. Mục hai lượt hai"
)

marks = parse_structure(text_heads, allow_list_resets=True)
print("[Result 2]")
print([(mark.kind, mark.number) for mark in marks])
print("[Kì vọng 2]")
print("[('article', '3'), ('roman', 'I'), ('roman', 'II'), ('roman', 'I'), ('roman', 'II')]")

