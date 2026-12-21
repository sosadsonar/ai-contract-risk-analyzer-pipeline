from datetime import date
from types import SimpleNamespace

import pytest
from app.legal.workplace import locate
from app.risk.regional import inferred_unit


@pytest.fixture
def find():
    entries = {"thành phố hà nội": {"phường hoàn kiếm": {"mode": "named", "row": 0, "code": "00070"},
                                    "xã tân": {"mode": "remaining", "row": 1, "code": "00200"}}}
    annex = {"ND293_2025": {"places": entries, "rows": [{"zone": "I", "number": 1, "first": 5, "last": 6}, {"zone": "II"}]}}
    rates = "Vùng | Mức lương tối thiểu tháng (Đơn vị: đồng/tháng) | Mức lương tối thiểu giờ (Đơn vị: đồng/giờ)"
    rates += "".join(f"\nVùng {k} | {v}.000.000 | 20.000" for k, v in zip(("I", "II", "III", "IV"), (6, 5, 4, 3), strict=True))
    ids = ["ND293_2025:art3:cl" + str(i) for i in range(1, 4)]
    catalog = {k: SimpleNamespace(content=rates, effective_from=date(2026, 1, 1), effective_to=date(2026, 12, 31)) for k in ids}
    return lambda text: locate(annex, catalog, date(2026, 12, 21), text)


SITE = "Công ty hoạt động tại phường Hoàn Kiếm, thành phố Hà Nội."


def test_exact_site_no_personal_address_in_output(find):
    result = find("Thường trú: phường Khác, tỉnh X\n1. " + SITE)
    assert result["region"] == "I" and result["hour"] == 20000 and result["code"] == "00070"
    assert "hoàn kiếm" not in str(result).lower() and "Thường trú" not in str(result)
    assert find(SITE.replace("phường Hoàn Kiếm", "xã Tân"))["status"] == "verify_unit"


@pytest.mark.parametrize("text", [
    "Địa chỉ thường trú: phường Hoàn Kiếm, thành phố Hà Nội.", "Ví dụ: " + SITE,
    "Công ty không hoạt động tại phường Hoàn Kiếm, thành phố Hà Nội.",
    SITE + "\nĐịa điểm làm việc: xã Tân, thành phố Hà Nội.",
    SITE.replace("Kiếm", "Kiêm"), SITE + "\nBên B làm việc tại khu công nghiệp thuộc hai vùng.",
])
def test_no_unsafe_inference(find, text):
    assert "region" not in find(text)


def test_unzoned_hourly():
    text = ("Người lao động hưởng lương theo giờ. Mức lương theo công việc là 21.000 đồng/giờ "
            "khi làm việc trong một giờ và hoàn thành công việc đã thỏa thuận.")
    assert inferred_unit(text) == "giờ"
    assert not inferred_unit(text.replace("theo giờ", "theo tháng"))
    assert not inferred_unit(text + " Trừ khi có thỏa thuận khác.")


@pytest.mark.parametrize("text", [
    "Nơi làm việc: phường Hoàn Kiếm, thành phố Hà Nội.",
    "Bên B làm việc tại phường Hoàn Kiếm, thành phố Hà Nội.",
    "Ví dụ:\n" + SITE,
    SITE + "\nChi nhánh 2 ở xã Tân, thành phố Hà Nội.",
    SITE + "\nNhân viên làm việc ở nhà.",
    SITE + "\nHình thức hybrid.",
    SITE + "\nBên B làm việc tại\nxã Tân, thành phố Hà Nội.",
    SITE + "\nKCN nằm giữa hai tỉnh.",
    SITE + "\nThay đổi địa giới hành chính.",
    SITE + "\nMức lương tối thiểu được bảo lưu.",
    SITE + "\nNgười lao động được tuyển dụng từ ngày 31 tháng 12 năm 2025.",
    SITE + "\nNgày tuyển dụng: 31/12/2025.",
    SITE + "\nNgày vào làm: 2024-01-03.",
    SITE + "\nTheo thỏa ước lao động tập thể có lợi hơn.",
    SITE + "\nMức lương tối thiểu vùng II.",
    "Bên B làm việc tại vùng I.\nBên B làm việc tại vùng II.",
])
def test_ambiguous_location_or_entitlement_is_private_and_unresolved(find, text):
    assert find(text) == {"status": "manual_review"}


def test_employer_branch_and_consistent_site(find):
    for text in [
        "Bên B làm việc tại chi nhánh của bên A tại phường Hoàn Kiếm, thành phố Hà Nội.",
        "Nơi làm việc: nhà máy của công ty tại phường Hoàn Kiếm, thành phố Hà Nội.",
        SITE + "\nNơi làm việc: phường Hoàn Kiếm, thành phố Hà Nội.",
        SITE + "\nNgày tuyển dụng: 01/01/2026.",
        SITE + "\nThường trú: xã Tân, thành phố Hà Nội.",
    ]:
        assert find(text)["region"] == "I"
    assert find("Thường trú: xã Tân, thành phố Hà Nội.") == {"status": "no_site"}


def test_bac_ninh_transition_and_later_annex():
    from app.legal.workplace import locate

    entries = {"xã yên phong": {"mode": "named", "row": 0, "code": "09193"}}
    rows = [{"zone": "II", "number": 11, "first": 7, "last": 7}]
    annex = {
        "ND293_2025": {"places": {"tỉnh bắc ninh": entries}, "rows": rows},
        "ND399_2026": {"places": {"thành phố bắc ninh": entries}, "rows": rows},
    }
    rates = "Vùng | Mức lương tối thiểu tháng (Đơn vị: đồng/tháng) | Mức lương tối thiểu giờ (Đơn vị: đồng/giờ)"
    rates += "".join(f"\nVùng {k} | 5.000.000 | 20.000" for k in ("I", "II", "III", "IV"))
    provision = SimpleNamespace(content=rates, effective_from=date(2026, 1, 1), effective_to=None)
    catalog = {f"{doc}:art3:cl{i}": provision for doc in annex for i in range(1, 4)}
    old = "Bên A hoạt động tại xã Yên Phong, tỉnh Bắc Ninh."
    new = "Bên A hoạt động tại phường Yên Phong, thành phố Bắc Ninh."
    assert locate(annex, catalog, date(2026, 9, 19), old)["region"] == "II"
    assert "region" not in locate(annex, catalog, date(2026, 9, 19), new)
    assert locate(annex, catalog, date(2026, 9, 20), new)["code"] == "09193"
    for site in (old.replace("tỉnh", "thành phố"), new):
        assert "region" not in locate(annex, catalog, date(2027, 1, 1), site)


def test_malformed_area_does_not_crash_replay():
    from app.risk.regional import workplace_pay

    text = ("Người lao động hưởng lương theo giờ. Mức lương theo công việc là 21.000 đồng/giờ "
            "khi làm việc trong một giờ và hoàn thành công việc đã thỏa thuận.")
    assert workplace_pay(text, {"status": "table_only", "ids": []}, [], {}) is None
