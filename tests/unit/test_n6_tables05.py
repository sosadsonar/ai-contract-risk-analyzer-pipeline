"""Synthetic key/value cells only. Verify both the span and its neighbors."""

import pytest
from app.privacy.masker import mask


@pytest.mark.parametrize(
    "label,value",
    [
        ("Họ tên", "Lê Thu Hà"),
        ("Họ và tên", "hoàng văn nhân"),
        ("Người lao động", "Tô Phương Quỳnh"),
        ("Ngày sinh", "17/11/1995"),
        ("Ngày cấp", "11/02/2020"),
        ("MST", "1245672319-001"),
        ("Hộ chiếu", "a9876452"),
        ("Nơi cấp", "Phòng quản lý xuất nhập cảnh"),
        ("Mã số BHXH", "1245780931"),
        ("Số sổ bảo hiểm xã hội", "110 250 4312"),
        ("Ngân hàng", "TMCP Ngoại thương Việt Nam"),
    ],
)
def test_table_field(label, value):
    start, end = label + " | ", " | Ngày ký | 01/11/2026 | Lương | 26.500.000 đồng"
    text = start + value + end
    result = mask(text)
    assert [(s.start, s.end) for s in result.pii_spans] == [(len(start), len(start + value))]
    assert value not in result.masked_text
    assert result.masked_text.endswith(end)
    assert result.masked_text.startswith(start)


@pytest.mark.parametrize(
    "value,tail",
    [
        ("1224546125", " 120 giờ làm thêm"),
        ("001 229 813 958", " 52 giờ/tuần"),
        ("4567815629", " 150% lương"),
        ("123456789101", " 24 tháng làm việc"),
    ],
)
def test_number_after_account(value, tail):
    text = "STK: " + value + tail
    result = mask(text)
    assert [(s.start, s.end) for s in result.pii_spans] == [(5, 5 + len(value))]
    assert result.masked_text.endswith(tail)


def test_table_headings_are_not_values():
    text = "Họ và tên | Ngày sinh | Số CCCD | Lương\nNgân hàng | Số tài khoản | Lương\nNgười lao động | Được nghỉ 24 giờ"
    assert mask(text).masked_text == text


@pytest.mark.parametrize("suffix", ["Ngày cấp: 01/07/2024", "ngày sinh 17/05/1995", "Ngày ký: 04/05/2025", "Tháng sinh: 04"])
def test_review05_preserves_full_account(suffix):
    assert "321" not in mask("STK: 123 456 789 321 " + suffix).masked_text


def test_review05_rows():
    header = "Họ tên | Mã số BHXH | Ngày sinh | Lương\n"
    text = header + "Phan Thu Hương | 1245780931 | 05/07/1992 | 17.000.000\n" + "Tạ Quang Lâm | 1246017222 | 10/05/1999 | 22.000.000"
    m = mask(text)
    assert m.masked_text.startswith(header)
    assert [text[s.start : s.end] for s in m.pii_spans] == ["Phan Thu Hương", "1245780931", "05/07/1992", "Tạ Quang Lâm", "1246017222", "10/05/1999"]
    assert "22.000.000" in m.masked_text


def test_review05_party_anchor():
    text = "Họ tên | Bên A | Bên B\nBên A giữ bản chính chứng chỉ của bên B trong thời hạn hợp đồng."
    assert mask(text).masked_text == text
