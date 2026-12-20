from types import SimpleNamespace

import pytest
from app.ai.risk_adapter import RiskItemOut
from app.risk.citation_validator import validate_citations


@pytest.mark.parametrize("text,expected", [
    ("2.2. Công ty giữ bản chính bằng tốt nghiệp đại học của người lao động.", "cl1"),
    ("Bên A giữ bản chính CCCD của Bên B.", "cl1"),
    ("Bên A lưu giữ bản gốc chứng chỉ hành nghề.", "cl1"),
    ("Phòng Nhân sự nhận và lưu giữ bản chính bằng tốt nghiệp đại học của Bên B.", "cl1"),
    ("Bên B làm việc để trả nợ cho Bên A.", "cl3"),
])
def test_upload_retention_variants(text, expected):
    refs = ["BLLD2019:art17:cl1", "BLLD2019:art17:cl3"]
    item = RiskItemOut("c", "LEGAL_VIOLATION", ["DEPOSIT_DOCUMENT_HELD"], [refs[1]],
                       "SUPPORTED", "Đánh giá nghĩa vụ theo hợp đồng.")
    rows, _ = validate_citations([item], {"c": refs}, {cid: SimpleNamespace(content="Luật") for cid in refs},
                                 masked_clause_texts={"c": text}, local_scope=False, role="EMPLOYEE")
    row, = rows
    assert row.citation_ids == ([] if expected == "cl1" else [refs[1]])
    if expected == "cl1":
        assert row.need_review and row.evidence_status == "INSUFFICIENT_EVIDENCE"


@pytest.mark.parametrize("refs,expected", [
    (["BLLD2019:art17:cl3", "BLLD2019:art17:cl1"], ["BLLD2019:art17:cl1"]),
    (["BLLD2019:art17:cl3"], []),
])
def test_fake_retention_uses_present_retention_source_without_inventing_it(refs, expected):
    from app.ai.dev_fake_client import DevFakeClient

    request = {"items": [{"clause_id": "c", "masked_text":
                         "Công ty giữ bản chính văn bằng tốt nghiệp của người lao động.",
                         "candidate_ids": refs}]}
    row, = DevFakeClient._risk(request)["items"]
    assert row["citation_ids"] == expected
    assert row["evidence_status"] == ("SUPPORTED" if expected else "INSUFFICIENT_EVIDENCE")


@pytest.mark.parametrize("role", ["EMPLOYEE", "EMPLOYER"])
@pytest.mark.parametrize("refs", [["BLLD2019:art17:cl3"], ["BLLD2019:art17:cl1"],
                                  ["BLLD2019:art17:cl3", "BLLD2019:art17:cl1"]])
def test_upload_retention_uses_only_the_cited_retention_scope(role, refs):
    text = "Công ty giữ bản chính bằng tốt nghiệp của người lao động trong thời gian làm việc."
    item = RiskItemOut("c", "LEGAL_VIOLATION", ["DEPOSIT_DOCUMENT_HELD"], refs,
                       "SUPPORTED", "Công ty giữ bản chính bằng tốt nghiệp của người lao động.")
    allowed = ["BLLD2019:art17:cl1", "BLLD2019:art17:cl3"]
    laws = {cid: SimpleNamespace(content="Luật") for cid in allowed}
    rows, _ = validate_citations([item], {"c": allowed}, laws,
                                 masked_clause_texts={"c": text}, local_scope=False, role=role)
    row, = rows
    expected = ["BLLD2019:art17:cl1"] if "BLLD2019:art17:cl1" in refs else []
    assert row.citation_ids == expected
    assert row.evidence_status == ("SUPPORTED" if expected else "INSUFFICIENT_EVIDENCE")
    assert row.need_review == (not expected)


@pytest.mark.parametrize("role", ["EMPLOYEE", "EMPLOYER"])
@pytest.mark.parametrize("graph_on", [False, True])
@pytest.mark.parametrize("folder", ["legal_corpus", "legal_corpus_v2_draft"])
def test_wrong_retention_id_does_not_reach_the_docx(role, graph_on, folder):
    import asyncio
    import io
    from datetime import date
    from pathlib import Path

    from app.ai.dev_fake_client import FAKE_MODEL_ID, DevFakeClient
    from app.ai.provider import InMemoryLedger
    from app.core.config import Settings
    from app.legal.baseline_retriever import BaselineRetriever
    from app.legal.corpus_loader import load_corpus
    from app.legal.data_graph import DataGraph
    from app.pipeline import PipelineDeps, analyze
    from app.result.export_docx import export_docx
    from app.result.report_model import build_report_model
    from docx import Document

    class RecordedWrongSource(DevFakeClient):
        @staticmethod
        def _risk(request):
            rows = [x for x in request["items"] if "giữ bản chính" in x["masked_text"]]
            item, = rows
            ref = "BLLD2019:art17:cl3"
            assert ref in item["candidate_ids"]
            return {"schema_version": "risk_output_v2", "items": [{
                "clause_id": item["clause_id"], "basis_type": "LEGAL_VIOLATION",
                "risk_labels": ["DEPOSIT_DOCUMENT_HELD"], "citation_ids": [ref],
                "evidence_status": "SUPPORTED", "explanation": "Công ty giữ bản chính văn bằng tốt nghiệp trái quy định.",
            }]}

    root = Path(__file__).resolve().parents[2]
    corpus = load_corpus(root / "data" / folder, allow_draft=True)
    cfg = Settings(_env_file=None, APP_ENV="dev", DEV_LLM_PROVIDER="gemini", GEMINI_MODEL_ID=FAKE_MODEL_ID,
                   DATA_GRAPH_ENABLED=graph_on, RISK_BATCH_SIZE=6, CLAUSE_BATCH_SIZE=20)
    deps = PipelineDeps(cfg, RecordedWrongSource(app_env="dev"), InMemoryLedger(), corpus,
                        BaselineRetriever(corpus, allow_draft=True), DataGraph(corpus, allow_draft=True), "local-review")
    doc = Document()
    for line in ["HỢP ĐỒNG LAO ĐỘNG", "Người lao động và người sử dụng lao động giao kết hợp đồng lao động này.",
                 "Điều 1. Giấy tờ", "Công ty giữ bản chính văn bằng tốt nghiệp của người lao động trong thời gian làm việc."]:
        doc.add_paragraph(line)
    buffer = io.BytesIO()
    doc.save(buffer)
    result = asyncio.run(analyze(buffer.getvalue(), "test.docx", role, session_id="retention-test",
                                 analysis_date=date(2026, 12, 18), deps=deps)).final_result
    risk, = result["risks"]
    assert risk["evidence_status"] == "INSUFFICIENT_EVIDENCE" and risk["needs_review"]
    assert not risk["citation_ids"] and risk["severity"] is None
    report = Document(io.BytesIO(export_docx(build_report_model(result))))
    text = "\n".join(p.text for p in report.paragraphs)
    assert "Khoản 3 Điều 17" not in text
    assert "Nghi ngờ, cần xem xét" in text


@pytest.mark.parametrize("suffix,keep", [("cl3", False), ("cl1", True)])
def test_upload_handed_over_diploma(suffix, keep):
    text = "Người lao động giao bản chính bằng tốt nghiệp để công ty giữ trong suốt thời gian làm việc."
    cid = "BLLD2019:art17:" + suffix
    item = RiskItemOut("c", "LEGAL_VIOLATION", ["DEPOSIT_DOCUMENT_HELD"], [cid],
                       "SUPPORTED", "Điều khoản yêu cầu giao bằng tốt nghiệp.")
    rows, _ = validate_citations([item], {"c": [cid]}, {cid: None}, masked_clause_texts={"c": text})
    assert rows[0].citation_ids == ([cid] if keep else [])
    assert rows[0].need_review == (not keep)
