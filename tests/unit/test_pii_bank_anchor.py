"""PR #30 note: anchor "TK ngân hàng:" bị sót ở P1 realistic (50/65) → pii_draft_0.5.

Chỉ là test hồi quy trên chuỗi viết tay. Số recall phải đo lại trên P1 bằng seed KHÁC 17 và trên T1 gold
(OI-12 §5.3); không báo lại số trên seed 17 sau khi đã sửa detector theo chính seed đó."""

import pytest
from app.privacy.detector import detect
from app.privacy.masker import PII_MASKING_VERSION
from app.privacy.pii_types import PiiType


def _bank(text):
    return [text[s.start:s.end] for s in detect(text) if s.type == PiiType.BANK_ACCOUNT]


@pytest.mark.parametrize("text,value", [
    ("TK ngân hàng: 0123456789012", "0123456789012"),
    ("Số TK: 0123 456 789", "0123 456 789"),
    ("tk ngân hàng 9704 1234 5678", "9704 1234 5678"),
    ("Số tài khoản: 0011002233", "0011002233"),
])
def test_bank_account_short_anchor(text, value):
    assert _bank(text) == [value]


def test_tk_inside_word_is_not_anchor():
    assert _bank("Mã TKB ngân hàng 20261111") == []


def test_version_bumped():
    assert PII_MASKING_VERSION == "pii_draft_0.13"


@pytest.mark.parametrize("bank", ["Ngoại thương", "Công thương", "Thương mại cổ phần"])
def test_incomplete_bank_designation_does_not_mask_one_fragment(bank):
    text = f"Số TK: 0023456798 tại Ngân hàng {bank}. Lương 12 triệu."
    assert [(s.type, text[s.start:s.end]) for s in detect(text)] == [
        (PiiType.BANK_ACCOUNT, "0023456798"),
    ]


@pytest.mark.parametrize("prefix", ["tại Ngân hàng ", "Ngân hàng | "])
@pytest.mark.parametrize("bank", ["Ngoại thương Đông Hà", "Thương mại cổ phần Mây Tím", "VPBank"])
def test_complete_bank_designation_keeps_payment_terms(prefix, bank):
    text = prefix + bank + (" | " if "|" in prefix else " ") + "vào ngày 7."
    assert [(s.type, text[s.start:s.end]) for s in detect(text)] == [(PiiType.LEGAL_ENTITY, bank)]


def test_bank_label_does_not_consume_negotiation_verb():
    text = "Bên mở tài khoản tại Ngân hàng VPBank thương lượng lại ngày nhận lương."
    assert [text[s.start:s.end] for s in detect(text)] == ["VPBank"]
