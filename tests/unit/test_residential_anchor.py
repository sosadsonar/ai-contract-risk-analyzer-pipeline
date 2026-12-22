import pytest
from app.privacy.masker import mask


@pytest.mark.parametrize("prefix", ["Địa chỉ cư trú tại", "ĐỊA CHỈ THƯỜNG TRÚ TẠI", "Địa chỉ tạm trú tại", "Nơi cư trú tại"])
def test_stated_residence_stops_before_pay_and_masks_adjacent_email(prefix):
    text = prefix + " căn hộ 21, số 9 phố Hoa, P. Mới, TP. Hà Nội. Email abc@example.test. Lương 19 triệu đồng."
    result = mask(text).masked_text
    assert len(result) == len(text)
    assert "<ADDR>" in result and "phố Hoa" not in result and "Hà Nội" not in result
    assert "<EMAIL>" in result and "abc@" not in result
    assert result.endswith("Lương 19 triệu đồng.")


@pytest.mark.parametrize("value", ["thành phố Hà Nội", "do bên sử dụng lao động bố trí", "nơi làm việc"])
def test_preserve_incomplete_or_unspecified_residence(value):
    text = "Địa chỉ cư trú tại " + value + "."
    assert mask(text).masked_text == text
