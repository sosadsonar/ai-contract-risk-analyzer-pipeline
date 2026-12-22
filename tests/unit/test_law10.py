from datetime import date
from types import SimpleNamespace
from unicodedata import normalize

import pytest
from app.risk.local_obligations import obligation, target_key

KEY = "NQ28_2026:art2:cl1"
LAW = "1. Ngày 24 tháng 11 hằng năm là Ngày Văn hóa Việt Nam; người lao động được nghỉ làm việc và hưởng nguyên lương."


@pytest.mark.parametrize("pay,bad", [("không hưởng lương", True), ("hưởng nguyên lương", False)])
def test_paid_holiday(pay, bad):
    phrase = f"nghỉ {pay}"
    text = f"2. Ngày 24 tháng 11 hằng năm, người lao động được {phrase}."
    assert target_key(text) == KEY
    duty = obligation(text, KEY, LAW)
    assert duty.violation == bad and duty.label == "REST_AND_LEAVE"
    assert duty.matches(text, {"quote": phrase, "previous": ""})
    assert not duty.matches(text, {"quote": "hưởng lương", "previous": ""})
    assert not obligation(text, KEY, LAW.replace("hưởng nguyên", "không hưởng"))
    assert not obligation(text, "BLLD2019:art112:cl1", LAW)
    assert not target_key(text.replace("24", "25"))
    assert not target_key(text + " Trừ trường hợp có thỏa thuận khác.")


def test_territories():
    from app.legal.wage_areas import resolve

    entries = {"thành phố hà nội": {"phường hoàn kiếm": {"mode": "named", "row": 0, "code": "00004"},
                                    "xã tân": {"mode": "remaining", "row": 1, "code": "00200"}}}
    annex = {"ND293_2025": {"places": entries, "rows": [{"zone": "I"}, {"zone": "II"}]}}
    rates = "Vùng | Mức lương tối thiểu tháng (Đơn vị: đồng/tháng) | Mức lương tối thiểu giờ (Đơn vị: đồng/giờ)"
    rates += "".join(f"\nVùng {k} | {v}.000.000 | 20.000" for k, v in zip(("I", "II", "III", "IV"), (6, 5, 4, 3), strict=True))
    ids = ["ND293_2025:art3:cl" + str(i) for i in range(1, 4)]
    catalog = {k: SimpleNamespace(content=rates, effective_from=date(2026, 1, 1), effective_to=date(2026, 12, 31)) for k in ids}

    def get(unit, year=2026, province="Thành phố Hà Nội", **kw):
        return resolve(annex, catalog, date(year, 1, 1), province, unit, **kw)

    result = get(normalize("NFD", " Phường HOÀN   KIẾM "))
    assert result["month"] == 6000000 and result["hour"] == 20000 and result["ids"] == ids
    assert get("xã tân")["status"] == "verify_unit"
    assert get("xã tân", unchanged=True)["month"] == 5000000
    for unit in ("xã hoàn kiếm", "phường hoàn kiêm", "", "hoàn kiếm", "xã tân x"):
        assert "month" not in get(unit, unchanged=True)
    assert "month" not in get("phường hoàn kiếm", province="tỉnh hà nội")
    assert "month" not in get("phường hoàn kiếm", special_case=True)
    assert "month" not in get("phường hoàn kiếm", year=2027)
    catalog.pop(ids[2])
    assert "month" not in get("phường hoàn kiếm")


@pytest.mark.parametrize("title", ["Điều 5. Chế độ nghỉ", "Điều 22: Nghỉ lễ"])
def test_single_term_under_neutral_heading(title):
    from app.risk.regional import hourly_target

    leave = "\n1. Vào ngày 24 tháng 11 hằng năm, nhân viên được nghỉ không hưởng lương."
    pay = ("\n1. Bên B làm việc tại vùng I, nhận lương theo giờ. Mức lương theo chức danh là 25.490 đồng/giờ "
           "khi làm việc trong một giờ và hoàn thành định mức lao động đã thỏa thuận.")
    assert target_key(title + leave) == KEY
    assert obligation(title + leave, KEY, LAW).violation
    assert hourly_target("Điều 6. Tiền lương" + pay)
    assert not hourly_target(title + pay)
    assert not target_key("Điều 2. Hình thức trả lương" + leave)
    for heading in ["Điều 1. Ngoại lệ", title + " trong thời gian thử việc", "Điều 6. Tiền lương khi nghỉ"]:
        assert not target_key(heading + leave)
        assert not hourly_target(heading + pay)
    assert not target_key(title + leave + "\n2. Quy định khác.")


def test_check_declared_work_region_does_not_echo_contract():
    from app.legal.wage_areas import check_declaration

    lookup = {"status": "table_only", "as_of": "2026-12-31", "appendix": {"zone": "I"}}
    text = ("1. Bên B làm việc tại vùng II, nhận lương theo giờ. Mức lương theo chức danh là 26.100 đồng/giờ "
            "khi làm việc trong một giờ và hoàn thành định mức lao động đã thỏa thuận.")
    result = dict(analysis_date="2026-12-31", version_pins={"corpus_version": "abc"}, clauses=[
        dict(clause_id="cl_0001", original_text="Nơi cư trú phường Hoàn Kiếm"),
        dict(clause_id="cl_0002", original_text=text),
    ])
    rows = check_declaration(lookup, result, "abc")
    assert rows == [{"clause_id": "cl_0002", "declared": "II", "status": "region_mismatch"}]
    lookup["appendix"]["zone"] = "II"
    assert check_declaration(lookup, result, "abc")[0]["status"] == "same_region"
    with pytest.raises(ValueError):
        check_declaration(lookup, result, "other")
    result["analysis_date"] = "2027-01-01"
    with pytest.raises(ValueError):
        check_declaration(lookup, result, "abc")
    assert check_declaration({"status": "unresolved"}, result, "abc") == []
