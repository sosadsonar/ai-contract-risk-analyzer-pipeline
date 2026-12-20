from app.privacy.masker import mask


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
