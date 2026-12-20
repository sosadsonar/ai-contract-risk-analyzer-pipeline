import pytest
from app.privacy.masker import mask


@pytest.mark.parametrize("address", [
    "tầng 4, số 28 đường Vịnh Ngọc, TP. Đà Nẵng",
    "số 16 đường Lê Lợi, P. Bến Nghé, Q. 1, TP. Hồ Chí Minh",
    "P. Bến Nghé, Q. 1, TP. Hồ Chí Minh",
    "KP. Bình Minh, TT. An Lạc, H. Bình An",
    "X. An Bình, TX. Đông Hòa",
])
def test_abbreviated_address_does_not_end_at_administrative_period(address):
    for prefix in ("Trụ sở tại ", "Nơi cư trú tại "):
        text = prefix + address + ". Lương 24000000 đồng."
        value = mask(text).masked_text
        assert len(value) == len(text)
        assert value.endswith(". Lương 24000000 đồng.")
        assert address.split()[-1] not in value


def test_uppercase_repeat_is_masked_but_lowercase_prose_is_preserved():
    text = "Ông Lê Quang Duy, đại diện.\nĐứng tên LÊ QUANG DUY.\nLÊ QUANG DUY\nlê quang duy"
    value = mask(text).masked_text
    assert "LÊ QUANG DUY" not in value and value.endswith("lê quang duy")


def test_known_person_is_masked_in_bank_owner_and_joined_signature():
    text = ("Ông Lê Quang Duy, sinh ngày 23/09/1996.\n"
            "Đại diện theo pháp luật là bà Đặng Hoài An.\n"
            "Tài khoản nhận lương số 620000000042 đứng tên Lê Quang Duy.\n"
            "ĐẠI DIỆN BÊN A NGƯỜI LAO ĐỘNG\nĐặng Hoài An Lê Quang Duy")
    value = mask(text).masked_text
    assert len(value) == len(text)
    for raw in ["Lê Quang Duy", "Đặng Hoài An", "620000000042"]:
        assert raw not in value


def test_explicit_at_addresses_preserve_following_salary_sentence():
    text = ("Trụ sở tại tầng 4, số 28 đường Vịnh Ngọc, thành phố Đà Nẵng. Lương 24000000 đồng.\n"
            "Nơi cư trú tại căn hộ 602, số 16 đường Đồi San Hô, thành phố Đà Nẵng.")
    value = mask(text).masked_text
    assert len(value) == len(text)
    assert "Vịnh Ngọc" not in value and "Đồi San Hô" not in value
    assert "Lương 24000000 đồng." in value


def test_unanchored_unknown_name_and_contract_dates_are_preserved():
    text = "Nguyễn Văn Bình làm việc từ ngày 01/01/2027 với lương 24000000 đồng."
    assert mask(text).masked_text == text


@pytest.mark.parametrize("name", ["Lê Quang Duy", "LÊ Quang DUY", "Lê  Quang\tDuy"])
def test_uppercase_anchor_protects_title_case_repeat(name):
    text = f"Họ và tên: LÊ QUANG DUY\nChủ tài khoản: {name}.\nlê quang duy"
    result = mask(text).masked_text
    assert len(result) == len(text)
    assert name not in result and "LÊ QUANG DUY" not in result
    assert result.endswith("\nlê quang duy")


@pytest.mark.parametrize("prefix", ["Nơi cư trú: ", "Địa chỉ thường trú: ", "Trụ sở tại "])
def test_address_stops_before_salary_sentence(prefix):
    salary = "Lương 24000000 đồng."
    text = prefix + "P. An Bình, Q. 1. " + salary
    value = mask(text).masked_text
    assert "An Bình" not in value and "Q. 1" not in value
    assert len(value) == len(text) and value.endswith(". " + salary)
