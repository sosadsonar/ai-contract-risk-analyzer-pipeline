"""Fresh synthetic contract fields. Offsets refer to the original NFC text."""

import pytest
from app.privacy.masker import mask
from app.privacy.pii_types import PiiSpan, PiiType


@pytest.mark.parametrize("label", ["Chức vụ: Kỹ sư", "MST: …"])
def test_alignment_whitespace_does_not_truncate_name_or_miss_repeat(label):
    first = "Đinh   Hoài\tLan"
    repeat = "ĐINH HOÀI LAN"
    prefix = "Họ và tên: "
    middle = f"  {label}\nĐứng tên "
    tail = ". Báo trước 37 ngày.\nđinh hoài lan"
    text = prefix + first + middle + repeat + tail
    result = mask(text)
    assert [text[s.start:s.end] for s in result.pii_spans] == [first, repeat]
    assert all(s.type == PiiType.PERSON_NAME for s in result.pii_spans)
    assert len(result.masked_text) == len(text)
    assert middle in result.masked_text and result.masked_text.endswith(tail)
    assert first not in result.masked_text and repeat not in result.masked_text


@pytest.mark.parametrize(
    "label,secret,kind",
    [
        ("STK ngân hàng: ", "6213 9841 5267", PiiType.BANK_ACCOUNT),
        ("Điện thoại: ", "(+84) 937 408 562", PiiType.PHONE),
        ("Liên hệ: ", "+84 (0) 786-304-915", PiiType.PHONE),
        ("CCCD số: ", "079 299 659 314", PiiType.NATIONAL_ID_OR_PASSPORT),
        ("CMND: ", "256.830.194", PiiType.NATIONAL_ID_OR_PASSPORT),
        ("Nơi thường trú: ", "41/8 Đồi Mây, P.6, Q.11", PiiType.RESIDENTIAL_ADDRESS),
        ("Trụ sở tại ", "42 Suối Ngọc, P.An Lạc, Q.Bình Tân", PiiType.BUSINESS_ADDRESS),
    ],
)
def test_whole_value_only_with_alternate_format(label, secret, kind):
    tail = ". Hiệu lực 13/02/2028. Lương 18.540.000 đồng/tháng, 44 giờ/tuần."
    text = label + secret + tail
    result = mask(text)
    assert result.pii_spans == [PiiSpan(kind, len(label), len(label + secret))]
    assert len(result.masked_text) == len(text)
    assert result.masked_text.startswith(label) and result.masked_text.endswith(tail)
    assert secret not in result.masked_text
    assert not mask(result.masked_text).pii_spans


def test_cmnd_does_not_absorb_next_numeric_column():
    result = mask("CMND: 284905371 120 giờ làm thêm")
    assert result.pii_spans == [PiiSpan(PiiType.NATIONAL_ID_OR_PASSPORT, 6, 15)]
    assert result.masked_text.endswith(" 120 giờ làm thêm")


@pytest.mark.parametrize("label", ["3.7. Số tài khoản ngân hàng | ", "STK: | ", "Số TK|"])
def test_bank_cell_stops_at_next_column(label):
    account = "607 159 428 632"
    tail = " | Phụ cấp | 1.920.000 đồng/tháng"
    text = label + account + tail
    result = mask(text)
    assert result.pii_spans == [PiiSpan(PiiType.BANK_ACCOUNT, len(label), len(label + account))]
    assert account not in result.masked_text and result.masked_text.endswith(tail)


@pytest.mark.parametrize("bank", ["Sơn Hà Mẫu", "BÌNH MINH MẪU"])
def test_named_bank_after_account_retains_generic_terms_and_payment_facts(bank):
    prefix = "2.5. Tài khoản nhận lương số 706568124599 tại Ngân hàng "
    tail = ". Ngân hàng chuyển 12.304.000 đồng vào ngày 07 mỗi tháng."
    text = prefix + bank + tail
    result = mask(text)
    assert [(s.type, text[s.start:s.end]) for s in result.pii_spans] == [
        (PiiType.BANK_ACCOUNT, "706568124599"),
        (PiiType.LEGAL_ENTITY, bank),
    ]
    assert bank not in result.masked_text and result.masked_text.endswith(tail)
    assert "tại Ngân hàng " in result.masked_text


@pytest.mark.parametrize(
    "prefix,secret,tail,kind",
    [
        ("Nơi thường trú: ", "41/8 Đồi Mây, P.6, Q.11", " | Lương | 18.540.000 đồng/tháng", PiiType.RESIDENTIAL_ADDRESS),
        ("CMND: ", "284 905 371", " 120 giờ làm thêm", PiiType.NATIONAL_ID_OR_PASSPORT),
        ("CCCD | ", "079 299 659 314", " | Lương | 18.540.000 đồng/tháng", PiiType.NATIONAL_ID_OR_PASSPORT),
        ("tại Ngân hàng ", "VPBank", " vào ngày 12 mỗi tháng.", PiiType.LEGAL_ENTITY),
        ("tại Ngân hàng ", "TMCP Ngoại thương Việt Nam", ". Giờ làm việc 08 giờ/ngày.", PiiType.LEGAL_ENTITY),
    ],
)
def test_review_privacy_field_boundary(prefix, secret, tail, kind):
    text = prefix + secret + tail
    result = mask(text)
    assert result.pii_spans == [PiiSpan(kind, len(prefix), len(prefix + secret))]
    assert result.masked_text.startswith(prefix) and result.masked_text.endswith(tail)
    assert secret not in result.masked_text
    assert len(result.masked_text) == len(text)
    assert not mask(result.masked_text).pii_spans


@pytest.mark.parametrize("prefix", ["Nơi thường trú: | ", "Địa chỉ | "])
def test_address_in_separate_cell_preserves_following_terms(prefix):
    secret = "16/2 Mây Xanh, P.7, Q.12"
    tail = " | Thời gian thử việc | 42 ngày"
    result = mask(prefix + secret + tail)
    assert result.pii_spans == [PiiSpan(PiiType.RESIDENTIAL_ADDRESS, len(prefix), len(prefix + secret))]
    assert result.masked_text.startswith(prefix) and result.masked_text.endswith(tail)
    assert secret not in result.masked_text
