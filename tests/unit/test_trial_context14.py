from types import SimpleNamespace as Obj

import pytest
from app.ai.local_review import evidence_check


@pytest.mark.parametrize("context", ["Hợp đồng lao động có thời hạn 20 ngày.", "Lương thử việc bằng 70% mức lương của công việc."])
def test_optional_pay_check_defers_to_other_contract_terms(context):
    key = "BLLD2019:art26"
    item = Obj(clause_id="cl_0001", masked_text="Lương thử việc bằng 92% mức lương của công việc.",
               candidate_ids=[key], qualified_parent=False, related_clauses=[])
    other = Obj(clause_id="cl_0002", masked_text=context)
    sources = {key: Obj(content="Lương thử việc ít nhất phải bằng 85% mức lương của công việc đó.")}
    assert evidence_check(item, "EMPLOYEE", sources, contract=[item, other]) is None
