import json
from io import BytesIO
from pathlib import Path

import pytest
from app.result.drafts import project
from app.result.export_docx import export_docx
from app.result.report_model import build_report_model
from docx import Document


def fixture():
    d = json.loads(Path("backend/app/session/fixtures/mock_final_result_v1.json").read_text("utf8"))
    d["risks"][0]["citation_ids"] = ["BLLD2019:art17:cl1"]
    d["citations"][0].update(citation_id="BLLD2019:art17:cl1", clause="1")
    return d


def test_version_and_word():
    d = fixture()
    a = project(d)
    assert a["schema_version"] == "final_result_v2" and d == fixture()
    rec = a["risks"][0]["recommendation"]
    assert rec["action"] != project(dict(d, role="EMPLOYER"))["risks"][0]["recommendation"]["action"]
    for obj, show in [(d, False), (a, True)]:
        word = Document(BytesIO(export_docx(build_report_model(obj))))
        assert (rec["suggested_text"] in [p.text for p in word.paragraphs]) == show


@pytest.mark.parametrize(
    "change",
    [
        {"needs_review": True},
        {"severity": None},
        {"evidence_status": "INSUFFICIENT_EVIDENCE"},
        {"citation_ids": []},
        {"risk_labels": ["OTHER"]},
        {"related_clause_ids": ["cl_0002"]},
    ],
)
def test_no_unsupported(change):
    d = fixture()
    d["risks"][0].update(change)
    assert "recommendation" not in project(d)["risks"][0]


def test_wrong_source_or_negation():
    for field, value in [("content", "Không rõ."), ("article", "19"), ("document_name", "Khác")]:
        d = fixture()
        d["citations"][0][field] = value
        assert "recommendation" not in project(d)["risks"][0]
    d = fixture()
    d["clauses"][0]["original_text"] = "Công ty không giữ bản chính văn bằng."
    assert "recommendation" not in project(d)["risks"][0]


@pytest.mark.parametrize(
    "label,locator,law,text",
    [
        ("WORKING_HOURS_OVERTIME", "107:cl2:pta", "a) Phải được sự đồng ý của người lao động;", "Bên B bắt buộc làm thêm theo thông báo."),
        (
            "WAGE_AMOUNT_COMPONENTS",
            "98:cl1:pta",
            "a) Vào ngày thường, ít nhất bằng 150%;",
            "Mỗi giờ làm thêm vào ngày thường được trả 110% tiền lương.",
        ),
        (
            "PENALTY_DEDUCTION_DAMAGES",
            "127:cl2",
            "Phạt tiền, cắt lương thay việc xử lý kỷ luật lao động.",
            "Người lao động đi trễ bị phạt 50.000 đồng.",
        ),
        ("DEPOSIT_DOCUMENT_HELD", "17:cl2", "Biện pháp bảo đảm bằng tiền hoặc tài sản", "Bên B phải đặt cọc 2 triệu đồng."),
    ],
)
def test_families(label, locator, law, text):
    d = fixture()
    r = d["risks"][0]
    key = "BLLD2019:art" + locator
    r.update(risk_labels=[label], risk_basis=[dict(label=label, basis_type="LEGAL_VIOLATION")], citation_ids=[key])
    d["clauses"][0]["original_text"] = text
    d["citations"][0].update(citation_id=key, article=locator.split(":")[0], clause=locator.split(":")[1][2:], content=law)
    assert project(d)["risks"][0]["recommendation"]["suggested_text"]
    if label == "WAGE_AMOUNT_COMPONENTS":
        d["clauses"][0]["original_text"] = text.replace("110%", "170%")
        assert not project(d)["risks"][0].get("recommendation")
        d["clauses"][0]["original_text"] = "Làm thêm vào ngày thường. Mức thưởng 10%."
        assert not project(d)["risks"][0].get("recommendation")


def test_version_schema():
    from jsonschema import Draft202012Validator

    schema = json.loads(Path("ai_pipeline/schemas/final_result_v2.json").read_text("utf8"))
    Draft202012Validator.check_schema(schema)
    data = project(fixture())
    errors = list(Draft202012Validator(schema).iter_errors(data))
    assert not errors, [(list(e.path), e.message[:75]) for e in errors]


def test_guard_wrong_rate_and_unrelated_percentage():
    d = fixture()
    r = d["risks"][0]
    label = "WAGE_AMOUNT_COMPONENTS"
    key = "BLLD2019:art98:cl1:pta"
    r.update(risk_labels=[label], risk_basis=[dict(label=label, basis_type="LEGAL_VIOLATION")], citation_ids=[key])
    d["citations"][0].update(citation_id=key, article="98", clause="1", content="a) Vào ngày thường, ít nhất bằng 150%;")
    for text in [
        "Làm thêm ngày thường. Tỷ lệ hoàn thành 80%.",
        "Làm thêm ngày thường từ 22 giờ đến 23 giờ được trả 110% tiền lương.",
        "Làm thêm ngày thường được trả thêm 50% tiền lương.",
    ]:
        d["clauses"][0]["original_text"] = text
        assert "recommendation" not in project(d)["risks"][0]


@pytest.mark.parametrize("mode,view,version", [("demo", "draft", 1), ("eval", "draft", 1), ("dev", "", 1), ("dev", "draft", 2)])
def test_explicit_dev_only(mode, view, version):
    from types import SimpleNamespace as Obj

    from app.api.routes.sessions import _view

    data = fixture()
    request = Obj(app=Obj(state=Obj(settings=Obj(APP_ENV=mode))), query_params={"view": view})
    result = _view(request, data)
    assert result["schema_version"] == f"final_result_v{version}"
    assert ("recommendation" in result["risks"][0]) == (version == 2)
    assert data == fixture()


@pytest.mark.parametrize(
    "malformed",
    [
        None,  # Simulate a raised exception instead of a bad return value.
        {"action": "PRIVATE-CONTRACT"},
        {"action": "PRIVATE-CONTRACT", "suggested_text": " \t\n"},
        {"action": "PRIVATE-CONTRACT", "suggested_text": 42},
        {"action": "PRIVATE-CONTRACT", "suggested_text": "bad\x00xml"},
        {"action": "PRIVATE-CONTRACT", "suggested_text": "extra", "source": "unexpected"},
        "PRIVATE-CONTRACT",
    ],
)
def test_bad_suggestion_keeps_every_finding_and_other_suggestions(monkeypatch, caplog, malformed):
    from app.result import drafts

    source = fixture()
    original = drafts._draft
    other = next(c["clause_id"] for c in source["clauses"] if c["clause_id"] != source["risks"][0]["clause_id"])
    source["risks"] = [source["risks"][0], dict(source["risks"][0], clause_id=other, severity="LOW", explanation="Second finding.")]

    def fail_one(role, risk, *args):
        if risk["severity"] == "LOW":
            if malformed is None:
                raise ValueError("PRIVATE-CONTRACT")
            return malformed
        return original(role, risk, *args)

    monkeypatch.setattr(drafts, "_draft", fail_one)
    output = project(source)
    assert len(output["risks"]) == 2 and output["risks"][0].get("recommendation")
    assert output["risks"][1] == source["risks"][1]
    assert all("recommendation" not in r for r in source["risks"])
    # The report builder can also receive an already projected v2 record.
    if malformed is not None:
        output["risks"][1]["recommendation"] = malformed
    model = build_report_model(output)
    assert model.risks[1].recommendation is None
    text = "\n".join(p.text for p in Document(BytesIO(export_docx(model))).paragraphs)
    assert output["risks"][0]["recommendation"]["suggested_text"] in text
    assert "PRIVATE-CONTRACT" not in caplog.text + text and source["risks"][1]["explanation"] in text


@pytest.mark.parametrize("change", [{"citation_ids": []}, {"citation_ids": ["unknown"]}, {"evidence_status": "UNKNOWN"}])
def test_report_omits_suggestion_without_supported_source(change):
    output = project(fixture())
    output["risks"][0].update(change)
    model = build_report_model(output)
    assert model.risks[0].recommendation is None
    assert model.risks[0].explanation == output["risks"][0]["explanation"]
