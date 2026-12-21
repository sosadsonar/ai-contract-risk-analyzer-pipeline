"""Do not infer a denied contract copy from a statement about signing."""

from types import SimpleNamespace

import pytest

from app.ai.risk_adapter import RiskItemOut
from app.risk.citation_validator import validate_citations

KEY = "BLLD2019:art14:cl1"
TEXT = "Các bên giao kết hợp đồng lao động xác định thời hạn 18 tháng bằng hình thức điện tử."
CLAIM = "Chỉ lập 01 bản dù cần lập 02 bản để mỗi bên giữ một bản."
LAW = "Hợp đồng được lập thành 02 bản, bên thuê giữ 01 bản và người làm việc giữ 01 bản."


def check(text=TEXT, claim=CLAIM, *, local=True, role="EMPLOYER", law=LAW):
    item = RiskItemOut("c", "LEGAL_VIOLATION", ["CONTRACT_FORM_RULES"], [KEY], "SUPPORTED", claim)
    return validate_citations(
        [item], {"c": [KEY]}, {KEY: SimpleNamespace(content=law)},
        masked_clause_texts={"c": text}, local_scope=local, role=role,
    )


@pytest.mark.parametrize("role", ["EMPLOYEE", "EMPLOYER"])
@pytest.mark.parametrize("claim", [CLAIM, "Không nêu việc mỗi bên giữ một bản hợp đồng."])
def test_signing_does_not_imply_withheld_copy(role, claim):
    rows, stats = check(claim=claim, role=role)
    assert not rows
    assert stats.contradicted_by_clause == 1


@pytest.mark.parametrize("extra", [
    "Chỉ lập một bản duy nhất.", "Bên B không được tải hợp đồng.",
    "Doanh nghiệp từ chối giao hợp đồng cho người lao động.",
    "Chỉ phía công ty được lưu hợp đồng.", "Người lao động bị chặn truy cập.",
    "Hai bên giao kết bằng lời nói.",
])
def test_explicit_restriction_or_other_form_survives(extra):
    rows, _ = check(TEXT + " " + extra)
    assert rows


def test_no_suppression_outside_scope():
    assert check(local=False)[0]
    assert check(law="Nội dung khác.")[0]
    assert check(claim="Giao kết sai thẩm quyền.")[0]
    assert check(text="Lương trả vào ngày 10.")[0]
