"""Masked offsets stay in the original NFC coordinate system, including line breaks."""
import pytest
from app.privacy.masker import mask
from app.privacy.pii_types import PiiType


@pytest.mark.parametrize("prefix,left,right,kind", [
    ("Mã số thuế: ", "12345", "67890-321", PiiType.TAX_ID),
    ("Số CMND: ", "123456", "789", PiiType.NATIONAL_ID_OR_PASSPORT),
    ("CCCD số: ", "085 321", "654 987", PiiType.NATIONAL_ID_OR_PASSPORT),
    ("Số tài khoản: ", "1223 4321 85", "29 111", PiiType.BANK_ACCOUNT),
    ("TK ngân hàng: ", "851251", "4391", PiiType.BANK_ACCOUNT),
    ("Điện thoại: ", "073.26", "19.876", PiiType.PHONE),
    ("ĐT: ", "0918", "405 416", PiiType.PHONE),
])
def test_wrapped_value_preserves_offsets(prefix, left, right, kind):
    text = prefix + left + "\n" + right + "\n2. Lương 11.245.000 đồng."
    result = mask(text)
    assert [(s.type, text[s.start:s.end]) for s in result.pii_spans] == [(kind, left), (kind, right)]
    assert len(result.masked_text) == len(text) and result.masked_text.index("\n") == text.index("\n")
    assert result.masked_text.endswith("\n2. Lương 11.245.000 đồng.")
    assert not mask(result.masked_text).pii_spans


@pytest.mark.parametrize("value", ["123 456 789 0", "982 341 546 0-178"])
def test_tax_groups(value):
    text = "MST: "+value+"; 120 giờ."
    assert [(s.type, text[s.start:s.end]) for s in mask(text).pii_spans] == [(PiiType.TAX_ID, value)]


@pytest.mark.parametrize("tail", ["120 giờ", "2.1. Phụ cấp", "01/06/2026", "5.000.000 đồng", "30 ngày", "Điều 12. Lương"])
def test_next_line_is_not_part_of_complete_identifier(tail):
    text = "STK: 7182936140\n"+tail
    assert mask(text).masked_text.endswith("\n"+tail)


def test_explicit_full_name_and_repeated_identity():
    text = "Họ và tên: Ông Minh Tuấn\nChủ tài khoản: Minh Tuấn\nÔng được nghỉ 12 ngày."
    assert mask(text).masked_text.splitlines() == ["Họ và tên: <NAME>_______", "Chủ tài khoản: <NAME>___", "Ông được nghỉ 12 ngày."]


@pytest.mark.parametrize("label", ["Mã số doanh nghiệp ", "MSDN: ", "MÃ SỐ DOANH NGHIỆP | "])
def test_business_identifier_anchor(label):
    text = label+"0741234567. Lương 17.500.000 đồng."
    assert [(s.type, text[s.start:s.end]) for s in mask(text).pii_spans] == [(PiiType.TAX_ID, "0741234567")]


def test_company_number_column_and_wrapped_number():
    text = "Mã số doanh nghiệp | Lương\n0412345678 | 17000000\nMSDN: 04387\n37251"
    assert [text[s.start:s.end] for s in mask(text).pii_spans] == ["0412345678", "04387", "37251"]
    assert "17000000" in mask(text).masked_text
