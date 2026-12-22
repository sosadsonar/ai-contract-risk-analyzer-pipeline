import pytest
from app.result.drafts import project


@pytest.mark.parametrize("ratio", ["92", "85.5"])
def test_worker_heading_keeps_optional_negotiation(ratio):
    k = "BLLD2019:art26"
    text = f"Điều 2. Thử việc\n1. Lương thử việc bằng {ratio}% mức lương của công việc."
    risk = dict(clause_id="cl_0001", risk_labels=["PROBATION"], risk_basis=[dict(label="PROBATION", basis_type="UNFAVORABLE")],
                severity="LOW", evidence_status="SUPPORTED", citation_ids=[k])
    law = dict(citation_id=k, article="26", document_name="Bộ luật Lao động số 45/2019/QH14",
               content="Tiền lương thử việc do hai bên thỏa thuận nhưng ít nhất phải bằng 85% mức lương của công việc đó.")
    data = dict(role="EMPLOYEE", clauses=[dict(clause_id="cl_0001", original_text=text)], citations=[law], risks=[risk])
    out = project(data)
    assert "thương lượng" in out["risks"][0]["recommendation"]["action"]
    assert not project(dict(data, role="EMPLOYER"))["risks"][0].get("recommendation")
    assert not project(dict(data, clauses=[dict(clause_id="cl_0001", original_text=text + " Khi đạt chỉ tiêu.")]))["risks"][0].get("recommendation")
    assert "recommendation" not in data["risks"][0]
