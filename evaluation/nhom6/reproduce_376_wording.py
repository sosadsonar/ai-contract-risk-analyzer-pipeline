from types import SimpleNamespace

import pytest
from app.result.drafts import _draft
from app.risk.regional import wrong_regional_rate


def wording(text,label,refs,role="EMPLOYEE"):
    risk=dict(risk_labels=[label],risk_basis=[dict(label=label,basis_type="LEGAL_VIOLATION")],
              citation_ids=list(refs),severity="HIGH",evidence_status="SUPPORTED")
    sources={}
    for key,body in refs.items():
        _,art,*cl=key.split(":")
        sources[key]=dict(article=art[3:],clause=cl[0][2:] if cl else None,content=body,document_name="Bộ luật Lao động 2019")
    return _draft(role,risk,text,sources)

@pytest.mark.parametrize("role",["EMPLOYEE","EMPLOYER"])
def test_explicit_probation_wage_passive(role):
    refs={"BLLD2019:art26":"Tiền lương thử việc ít nhất phải bằng 85% mức lương của công việc đó."}
    def get(s):return wording(s,"PROBATION",refs,role)
    clause="4.2. Trong thời gian thử việc, Bên B chỉ được trả 78% mức lương của công việc."
    assert "85%" in get(clause)["suggested_text"]
    assert not get(clause.replace("78","90"))
    assert not get(clause.replace("chỉ","không"))
    assert not get(clause.replace("78%","78% phụ cấp và 100%"))
    assert not get(clause+" Có ngoại lệ.")

def test_weekly_cap_two_sources():
    refs={"BLLD2019:art105:cl1":"1. Thời giờ làm việc bình thường không quá 08 giờ trong 01 ngày và không quá 48 giờ trong 01 tuần.",
          "BLLD2019:art105:cl2":"2. Trường hợp theo tuần thì thời giờ làm việc bình thường không quá 10 giờ trong 01 ngày và không quá 48 giờ trong 01 tuần."}
    def get(s):return wording(s,"WORKING_HOURS_OVERTIME",refs)
    t="3.2. Nhân viên làm việc bình thường 52 giờ mỗi tuần."
    assert "48 giờ" in get(t)["suggested_text"]
    assert not get(t.replace("52","48"))
    assert not get(t.replace("52","không quá 52"))
    assert not get(t.replace("bình thường","bao gồm cả làm thêm"))
    refs["BLLD2019:art105:cl2"]="Không xác định giới hạn"
    assert not get(t)

def test_parenthesized_rate_mismatch(monkeypatch):
    monkeypatch.setattr('app.risk.regional.regional_rates',lambda ids,effective:{"i":(5000000,24000)})
    item=SimpleNamespace(risk_labels=["WAGE_AMOUNT_COMPONENTS"],citation_ids=["table"],
                         explanation="Mức tối thiểu vùng I (5.000.000 đồng/giờ) bị áp sai.")
    assert wrong_regional_rate(item,{})
    item.explanation=item.explanation.replace("/giờ","/tháng")
    assert not wrong_regional_rate(item,{})
