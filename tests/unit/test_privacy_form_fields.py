import pytest
from app.privacy.detector import detect


@pytest.mark.parametrize("sep", [" - ", " — ", ":\r\n", "\n", "   ", "\t"])
def test_identity_fields_keep_contract_terms(sep):
    fields = [
        ("Họ và tên người lao động", "Đinh Hải Bình", "PERSON_NAME"),
        ("Trụ sở chính", "12 đường Mới, phường Đông", "BUSINESS_ADDRESS"),
        ("Nơi ở hiện tại", "25 phố Nam, xã Trung", "RESIDENTIAL_ADDRESS"),
        ("Mã số thuế cá nhân", "0001234567", "TAX_ID"),
        ("Ngày sinh", "03/03/1992", "DATE_OF_BIRTH"),
        ("CCCD", "000123456789", "NATIONAL_ID_OR_PASSPORT"),
        ("TK ngân hàng", "4567 1234 5678", "BANK_ACCOUNT"),
        ("Chữ ký", "Đinh Hải Bình", "SIGNATURE"),
        ("Nơi cấp", "Công an TP. Hà Nội", "ID_ISSUE"),
    ]
    text = "\n".join(k + sep + v for k, v, _ in fields) + ". Thời hạn thử việc 42 ngày."
    assert [(text[s.start:s.end], s.type.value) for s in detect(text)] == [
        (v, kind) for _, v, kind in fields
    ]


def test_empty_fields_do_not_mask_contract_headings():
    text = "Đã ký\nĐIỀU KHOẢN CHUNG\nNơi cấp:\nĐiều 2. Lương 15 triệu đồng."
    assert not detect(text)


def test_missing_value_does_not_consume_next_label():
    text = "Ngày sinh:\nMã số thuế cá nhân — 0001234567"
    assert [text[s.start:s.end] for s in detect(text)] == ["0001234567"]


@pytest.mark.parametrize("field,secret", [
    ("Mã số thuế cá nhân ", "0009876543"),
    ("Người lao động (đã ký): ", "Lê Ánh Mai"),
    ("Chữ ký: ", "Đỗ Thái Hòa"),
    ("Trụ sở chính: ", "tầng 7, tòa nhà Hoa Lan, Hà Nội"),
    ("Trụ sở chính: ", "số 14 đường Bắc, xã Nam"),
    ("Nơi ở hiện tại: ", "số 50 phố Hoa, phường Đông"),
])
def test_numbered_form_fields_preserve_next_sentence(field, secret):
    text = "2.3. " + field + secret + ". Tiền lương là 23.000.000 đồng."
    assert [text[s.start:s.end] for s in detect(text)] == [secret]
