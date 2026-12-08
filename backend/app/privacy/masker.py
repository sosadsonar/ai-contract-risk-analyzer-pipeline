"""Che PII trên toàn bộ canonical_text và tiện ích biên (TDD §10.1, §10.3). Bản đầu của C-09 (a).

Quy tắc: chạy trên TOÀN BỘ canonical_text trước segmentation; placeholder cùng độ dài theo code
point; không có bảng ánh xạ placeholder về giá trị gốc; không NER hoặc LLM; từ chỉ vai trò
(NLĐ, NSDLĐ, "Công ty" dùng như đại từ) không bị mask, chỉ mask phần giá trị sau anchor.

boundary_guard và adjust_boundary đã chuyển về clause/segmenter.py (X-20, W4, SKELETON §5.6);
re-export ở đây để giữ tương thích import.
"""

from __future__ import annotations

from app.clause.segmenter import adjust_boundary, boundary_guard  # noqa: F401  (X-20: gốc ở segmenter)
from app.privacy.detector import detect
from app.privacy.pii_types import TYPE_SHORT_CODE, TYPE_TAG, MaskResult, PiiType

# 0.5: anchor "TK ngân hàng"/"TK:" cho BANK_ACCOUNT (PR #30 note: P1 realistic sót 50/65 TK). Số đo của 0.4
# không tự nghiệm thu bản này; đo lại P1 bằng seed KHÁC 17 và chạy eval_pii_gold trên T1 (OI-12 §5.3).
PII_MASKING_VERSION = "pii_draft_0.5"


# ==============================================================================
# 4. MASKER VÀ BOUNDARY GUARD
# ==============================================================================


def mask_value(text: str, pii_type: PiiType) -> str:
    """Placeholder cùng độ dài với `text` (TDD §10.1): tag + '_', hoặc mã 1 chữ nếu quá ngắn."""
    n = len(text)
    tag = TYPE_TAG[pii_type]
    if n >= len(tag):
        return tag + "_" * (n - len(tag))
    return TYPE_SHORT_CODE[pii_type] * n


def mask(canonical_text: str, *, preserve_notice_duration: bool = False) -> MaskResult:
    """Che PII trên toàn bộ canonical_text. len(masked_text) == len(canonical_text) (INV-01)."""
    spans = detect(canonical_text, preserve_notice_duration=preserve_notice_duration)
    pieces: list[str] = []
    cursor = 0
    for span in spans:
        pieces.append(canonical_text[cursor : span.start])
        pieces.append(mask_value(canonical_text[span.start : span.end], span.type))
        cursor = span.end
    pieces.append(canonical_text[cursor:])
    masked = "".join(pieces)
    if len(masked) != len(canonical_text):  # không dùng assert: -O sẽ bỏ qua
        raise RuntimeError("Vi phạm INV-01: độ dài masked_text khác canonical_text")
    return MaskResult(masked_text=masked, pii_spans=spans)
