"""Tests for closed fallback recommendation templates and expanded evidence followup."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from app.result.drafts import project
from app.risk.evidence_followup import TOPICS
from app.risk.taxonomy import RISK_LABELS


def _run(label: str, cid: str, doc: str, art: str, clause_no: str | None, law_text: str, clause_text: str, *, role="EMPLOYEE", basis="LEGAL_VIOLATION"):
    data = {
        "session_id": "s1",
        "schema_version": "final_result_v1",
        "role": role,
        "canonical_text": clause_text,
        "clauses": [{"clause_id": "cl_0001", "original_text": clause_text, "start": 0, "end": len(clause_text)}],
        "citations": [{
            "citation_id": cid,
            "document_name": doc,
            "article": art,
            "clause": clause_no,
            "content": law_text,
        }],
        "risks": [{
            "clause_id": "cl_0001",
            "risk_labels": [label],
            "risk_basis": [{"label": label, "basis_type": basis}],
            "severity": "HIGH",
            "evidence_status": "SUPPORTED",
            "citation_ids": [cid],
            "explanation": "Điều khoản có dấu hiệu bất lợi.",
            "needs_review": False,
        }],
    }
    return project(data)["risks"][0].get("recommendation")


@pytest.mark.parametrize(
    "label,cid,doc,art,cl,law,clause",
    [
        ("CONTRACT_TERM_TYPE", "BLLD2019:art20:cl2:pta", "Bộ luật Lao động số 45/2019/QH14", "20", "2", "Khi hợp đồng hết hạn, trong thời hạn 30 ngày hai bên phải ký hợp đồng mới.", "Hợp đồng xác định thời hạn được gia hạn tự động vô số lần."),
        ("TRAINING_COMMITMENT", "BLLD2019:art62:cl2:ptc", "Bộ luật Lao động số 45/2019/QH14", "62", "2", "c) Thời hạn cam kết phải làm việc sau khi được đào tạo;", "Nhân viên được công ty đào tạo phải phục vụ đến khi đủ lâu."),
        ("POST_EMPLOYMENT_RESTRICTION", "BLLD2019:art10:cl1", "Bộ luật Lao động số 45/2019/QH14", "10", "1", "1. Được tự do lựa chọn việc làm, làm việc cho bất kỳ người sử dụng lao động nào.", "Cấm làm cho mọi công ty cùng ngành trong 3 năm sau nghỉ việc."),
        ("TERMINATION_GROUNDS_NOTICE", "BLLD2019:art35:cl2:ptb", "Bộ luật Lao động số 45/2019/QH14", "35", "2", "b) Không được trả đủ lương hoặc trả lương không đúng thời hạn.", "Nhân viên nghỉ việc do trả thiếu lương vẫn phải báo trước 14 ngày."),
        ("TERMINATION_SETTLEMENT", "BLLD2019:art48:cl1", "Bộ luật Lao động số 45/2019/QH14", "48", "1", "Trong thời hạn 14 ngày làm việc thanh toán đầy đủ, đặc biệt không quá 30 ngày.", "Mọi khoản lương cuối cùng chỉ được quyết toán sau 90 ngày."),
        ("DISCIPLINE_OBLIGATION", "BLLD2019:art122:cl2", "Bộ luật Lao động số 45/2019/QH14", "122", "2", "2. Không được áp dụng nhiều hình thức xử lý kỷ luật lao động đối với một hành vi vi phạm.", "Một lần vắng mặt bị cả khiển trách lẫn kéo dài nâng lương."),
        ("WAIVER_RIGHTS_DISPUTE", "BLLD2019:art5:cl1:ptc", "Bộ luật Lao động số 45/2019/QH14", "5", "1", "c) Thành lập, gia nhập, hoạt động trong tổ chức đại diện người lao động, công đoàn.", "Thợ không được tham gia sinh hoạt công đoàn tại đơn vị."),
        ("SOCIAL_INSURANCE", "BHXH2024:art13:cl4", "Luật Bảo hiểm xã hội số 41/2024/QH15", "13", "4", "4. Đóng bảo hiểm xã hội bắt buộc cho người lao động theo quy định.", "Công ty không đóng bảo hiểm xã hội cho nhân viên trong năm đầu."),
        ("OSH_OBLIGATION", "ATVSLD2015:art21:cl6", "Luật An toàn, vệ sinh lao động số 84/2015/QH13", "21", "6", "6. Chi phí khám sức khỏe định kỳ, khám bệnh nghề nghiệp do người sử dụng lao động chi trả.", "Lao động phải trả viện phí khám sức khỏe định kỳ."),
        ("PERSONAL_DATA_PRIVACY", "BVDLCN2025:art25:cl2", "Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15", "25", "2", "Xử lý dữ liệu cá nhân của người lao động phải đúng mục đích và được đồng ý.", "Bên A được dùng hồ sơ cá nhân của Bên B cho mục đích khác chưa xác định."),
        ("UNILATERAL_CHANGE", "BLLD2019:art33:cl3", "Bộ luật Lao động số 45/2019/QH14", "33", "3", "3. Trường hợp hai bên không thỏa thuận được việc sửa đổi, bổ sung hợp đồng thì tiếp tục thực hiện.", "Bản bổ sung giảm phụ cấp có hiệu lực dù Bên B không đồng ý."),
        ("CONTRACT_FORM_RULES", "BLLD2019:art14:cl1", "Bộ luật Lao động số 45/2019/QH14", "14", "1", "1. Hợp đồng lập thành 02 bản, mỗi bên giữ 01 bản.", "Hợp đồng lao động giấy chỉ phát hành một bản cho chủ sử dụng."),
    ],
)
def test_template_coverage_and_role_distinction(label, cid, doc, art, cl, law, clause):
    emp = _run(label, cid, doc, art, cl, law, clause, role="EMPLOYEE")
    er = _run(label, cid, doc, art, cl, law, clause, role="EMPLOYER")
    assert emp is not None and er is not None
    assert emp["action"] != er["action"]
    assert len(emp["suggested_text"]) >= 30


def test_compliant_guards_block_false_suggestions():
    assert _run(
        "DISCIPLINE_OBLIGATION", "BLLD2019:art122:cl2", "Bộ luật Lao động số 45/2019/QH14", "122", "2",
        "2. Không được áp dụng nhiều hình thức xử lý kỷ luật lao động đối với một hành vi vi phạm.",
        "Công ty không được cộng dồn nhiều hình thức kỷ luật cho cùng một hành vi.",
    ) is None
    assert _run(
        "OSH_OBLIGATION", "ATVSLD2015:art21:cl6", "Luật An toàn, vệ sinh lao động số 84/2015/QH13", "21", "6",
        "6. Chi phí khám sức khỏe định kỳ do người sử dụng lao động chi trả.",
        "Kinh phí khám sức khỏe định kỳ do người sử dụng lao động chi trả toàn bộ.",
    ) is None


def test_evidence_followup_covers_all_21_risk_labels():
    assert set(RISK_LABELS).issubset(set(TOPICS.keys()))


def test_schema_v2_valid_for_template_output():
    from jsonschema import Draft202012Validator

    schema = json.loads(Path("ai_pipeline/schemas/final_result_v2.json").read_text("utf8"))
    rec = _run(
        "TERMINATION_SETTLEMENT", "BLLD2019:art48:cl1", "Bộ luật Lao động số 45/2019/QH14", "48", "1",
        "Trong thời hạn 14 ngày làm việc thanh toán đầy đủ, đặc biệt không quá 30 ngày.",
        "Mọi khoản lương cuối cùng chỉ được quyết toán sau 90 ngày.",
    )
    assert rec is not None
    sample = json.loads(Path("backend/app/session/fixtures/mock_final_result_v1.json").read_text("utf8"))
    sample["schema_version"] = "final_result_v2"
    sample["risks"][0]["recommendation"] = rec
    assert list(Draft202012Validator(schema).iter_errors(sample)) == []
