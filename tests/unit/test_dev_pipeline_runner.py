"""Dev/eval runner của Data Lead (`app.session.pipeline_runner`), văn bản tổng hợp, provider giả.

Sau merge 14/11: đường sản phẩm là `app.pipeline.analyze` qua orchestrator (X-19); runner này chỉ còn cho
script đo Dev (audit_*, M6), nên được chạy trực tiếp thay vì qua Orchestrator."""

import asyncio
import json
from datetime import date
from types import SimpleNamespace

import pytest
from app.ai.provider import InMemoryLedger, LLMResponse
from app.ai.risk_adapter import LegalCandidate
from app.core.enums import Role, SessionStatus
from app.domain.errors import AiOutputInvalid, StageCancelled
from app.legal.baseline_retriever import BaselineRetriever
from app.legal.corpus_loader import LegalCorpus, LegalProvision
from app.session.lock import ProcessingLease
from app.session.pipeline_runner import make_pipeline_runner, sanitize_advice_sentences
from app.session.store import InMemorySessionStore

SOURCE = (
    "Điều 1. Quy định chung:\n"
    "1.1 Người lao động Ông Nguyễn Văn An, CCCD: 001234567890 thực hiện công việc.\n"
    "Điều 2. Tiền lương:\n"
    "2.1 Tiền lương được áp dụng theo Điều 1 của Hợp đồng này."
)


def test_advice_sanitizer_keeps_non_advice_conjunction_unchanged():
    explanation = "Do quy định chưa rõ nên hai bên dễ tranh chấp."
    assert sanitize_advice_sentences(explanation) == (explanation, False)


@pytest.mark.parametrize("phrase", [
    "Người lao động nên thương lượng lại.",
    "NSDLĐ nên sửa điều khoản.",
    "Nên bổ sung thời hạn.",
    "Đề nghị sửa điều khoản.",
    "Khuyến nghị thay đổi cách tính.",
])
def test_advice_sanitizer_removes_only_advice_sentence(phrase):
    neutral = "Điều khoản chưa xác định thời hạn rõ ràng."
    assert sanitize_advice_sentences(neutral + " " + phrase) == (neutral, True)


def test_advice_sanitizer_fails_when_no_rationale_remains():
    with pytest.raises(AiOutputInvalid):
        sanitize_advice_sentences("Công ty nên sửa.")


def _drive(session, runner):
    """Chạy runner như orchestrator cũ: COMPLETED khi trả kết quả; hủy thì giữ nguyên trạng thái."""
    try:
        session.result = asyncio.run(runner(session, cancel=lambda: session.cancelled))
    except StageCancelled:
        return
    session.status = SessionStatus.COMPLETED


class FakeProvider:
    def __init__(self, kind, citation_id=None):
        self.kind = kind
        self.citation_id = citation_id
        self.requests = []

    async def generate_structured(self, *, model_id, messages, response_schema, timeout_s):
        request = json.loads(messages[1]["content"])
        self.requests.append(request)
        if self.kind == "clause":
            data = {"items": [{"clause_id": item["clause_id"],
                               "clause_labels": ["COMPENSATION_BENEFITS"]}
                              for item in request["items"]]}
        else:
            data = {"schema_version": "risk_output_v2", "items": [
                {"clause_id": item["clause_id"], "basis_type": "LEGAL_VIOLATION",
                 "risk_labels": ["DEPOSIT_DOCUMENT_HELD"],
                 "citation_ids": [self.citation_id] if self.citation_id else [],
                 "evidence_status": "SUPPORTED" if self.citation_id else "INSUFFICIENT_EVIDENCE",
                 "explanation": ("Theo Điều 99, điều khoản có rủi ro cho người lao động."
                                 if self.citation_id == "OUTSIDE_CANDIDATE" else
                                 "Điều khoản chưa rõ điều kiện áp dụng cho vai trò đang xét.")}
                for item in request["items"]]}
        return LLMResponse(data, model_id)


def test_injected_runner_completes_with_masked_context_and_internal_reference():
    store, lease = InMemorySessionStore(), ProcessingLease()
    session = store.create(Role.EMPLOYEE)
    assert lease.try_acquire(session.session_id) == session.session_id
    clause, risk = FakeProvider("clause"), FakeProvider("risk")
    cfg = SimpleNamespace(GEMINI_MODEL_ID="fake-model", CLAUSE_BATCH_SIZE=20,
                          RISK_BATCH_SIZE=6, LLM_PARALLELISM=1,
                          LLM_TIMEOUT_SECONDS=5, LLM_AUTO_RETRY=0,
                          CLAUSE_GRAPH_MAX_RELATED=3, CLAUSE_GRAPH_MAX_CONTEXT_CHARS=6000)
    runner = make_pipeline_runner(SOURCE, clause, risk, {}, InMemoryLedger(), cfg)
    _drive(session, runner)
    assert session.status == SessionStatus.COMPLETED
    assert session.result["schema_version"] == "final_result_v1"
    assert session.result["offset_unit"] == "unicode_code_point"
    assert session.result["canonical_text"] == SOURCE
    assert session.result["risks"]
    assert len(session.result["version_pins"]) == 11
    assert clause.requests and risk.requests
    for request in clause.requests + risk.requests:
        payload = json.dumps(request, ensure_ascii=False)
        assert "Nguyễn Văn An" not in payload
        assert "001234567890" not in payload
    assert any(related["relation"] == "REFERS_TO"
               for request in risk.requests for item in request["items"]
               for related in item["related_clauses"])
    assert any(record["related_clause_ids"] for record in session.result["risks"])


def test_injected_runner_observes_cancel_callback():
    store, lease = InMemorySessionStore(), ProcessingLease()
    session = store.create(Role.EMPLOYEE)
    assert lease.try_acquire(session.session_id) == session.session_id
    clause, risk = FakeProvider("clause"), FakeProvider("risk")
    cfg = SimpleNamespace(GEMINI_MODEL_ID="fake-model", CLAUSE_BATCH_SIZE=20,
                          RISK_BATCH_SIZE=6, LLM_PARALLELISM=1,
                          LLM_TIMEOUT_SECONDS=5, LLM_AUTO_RETRY=0,
                          CLAUSE_GRAPH_MAX_RELATED=3, CLAUSE_GRAPH_MAX_CONTEXT_CHARS=6000)
    runner = make_pipeline_runner(SOURCE, clause, risk, {}, InMemoryLedger(), cfg)
    session.cancelled = True
    _drive(session, runner)
    assert not clause.requests and not risk.requests
    assert session.status != SessionStatus.COMPLETED


def _corpus(*, effective_to=None):
    provision = LegalProvision("BLLD2019:art17", "BLLD2019", "Bộ luật Lao động",
                               "2019", "17", None, None, ("BLLD2019", "art17"),
                               "Điều cấm về giữ giấy tờ.",
                               date(2021, 1, 1), effective_to)
    return LegalCorpus("v1", "v1", "Asia/Ho_Chi_Minh", "APPROVED", (provision,), (),
                       {"COMPENSATION_BENEFITS": {"BLLD2019:art17": 1.0}})


def _run_with_citation(citation_id, *, corpus=None):
    store, lease = InMemorySessionStore(), ProcessingLease()
    session = store.create(Role.EMPLOYEE)
    assert lease.try_acquire(session.session_id) == session.session_id
    clause, risk = FakeProvider("clause"), FakeProvider("risk", citation_id)
    cfg = SimpleNamespace(GEMINI_MODEL_ID="fake-model", CLAUSE_BATCH_SIZE=20,
                          RISK_BATCH_SIZE=6, LLM_PARALLELISM=1,
                          LLM_TIMEOUT_SECONDS=5, LLM_AUTO_RETRY=0,
                          CLAUSE_GRAPH_MAX_RELATED=3, CLAUSE_GRAPH_MAX_CONTEXT_CHARS=6000)
    candidates = {"BLLD2019:art17": LegalCandidate("BLLD2019:art17",
                                                    "Điều cấm về giữ giấy tờ.")}
    runner = make_pipeline_runner(SOURCE, clause, risk, candidates, InMemoryLedger(), cfg,
                                  corpus=corpus or _corpus(),
                                  candidate_ids_by_clause={f"cl_{i:04d}": ["BLLD2019:art17"]
                                                           for i in range(1, 7)})
    _drive(session, runner)
    assert session.status == SessionStatus.COMPLETED
    return session.result


def test_valid_citation_is_assembled_with_code_severity_and_canonical_quote():
    result = _run_with_citation("BLLD2019:art17")
    assert result["citations"]
    for record in result["risks"]:
        assert record["severity"] == "HIGH"  # taxonomy table, never FakeProvider
        assert record["citation_ids"] == ["BLLD2019:art17"]
        assert SOURCE[record["start_char"]:record["end_char"]] == record["quote"]


def test_outside_candidate_citation_is_dropped_and_severity_cleared():
    result = _run_with_citation("OUTSIDE_CANDIDATE")
    assert result["citations"] == []
    for record in result["risks"]:
        assert record["citation_ids"] == []
        assert record["evidence_status"] == "INSUFFICIENT_EVIDENCE"
        assert record["severity"] is None
        assert "Điều 99" not in record["explanation"]


def test_expired_citation_is_dropped_and_severity_cleared():
    result = _run_with_citation("BLLD2019:art17",
                                corpus=_corpus(effective_to=date(2022, 12, 31)))
    assert result["citations"] == []
    for record in result["risks"]:
        assert record["citation_ids"] == []
        assert record["evidence_status"] == "INSUFFICIENT_EVIDENCE"
        assert record["severity"] is None


def test_approved_corpus_retrieval_populates_risk_candidates():
    store, lease = InMemorySessionStore(), ProcessingLease()
    session = store.create(Role.EMPLOYEE)
    assert lease.try_acquire(session.session_id) == session.session_id
    clause, risk = FakeProvider("clause"), FakeProvider("risk", "BLLD2019:art17")
    cfg = SimpleNamespace(GEMINI_MODEL_ID="fake-model", CLAUSE_BATCH_SIZE=20,
                          RISK_BATCH_SIZE=6, LLM_PARALLELISM=1,
                          LLM_TIMEOUT_SECONDS=5, LLM_AUTO_RETRY=0,
                          CLAUSE_GRAPH_MAX_RELATED=3, CLAUSE_GRAPH_MAX_CONTEXT_CHARS=6000)
    corpus = _corpus()
    retriever = BaselineRetriever(corpus, final_k=1, seed_k=1)
    runner = make_pipeline_runner(SOURCE, clause, risk, {}, InMemoryLedger(), cfg,
                                  corpus=corpus, retriever=retriever)
    _drive(session, runner)
    assert session.status == SessionStatus.COMPLETED
    assert session.result["citations"]
    assert all("BLLD2019:art17" in item["candidate_ids"]
               for request in risk.requests for item in request["items"])


def test_runner_uses_legal_graph_when_enabled(monkeypatch):
    import app.session.pipeline_runner as module

    store, lease = InMemorySessionStore(), ProcessingLease()
    session = store.create(Role.EMPLOYEE)
    assert lease.try_acquire(session.session_id) == session.session_id
    clause, risk = FakeProvider("clause"), FakeProvider("risk", "BLLD2019:art17")
    cfg = SimpleNamespace(GEMINI_MODEL_ID="fake-model", CLAUSE_BATCH_SIZE=20,
                          RISK_BATCH_SIZE=6, LLM_PARALLELISM=1,
                          LLM_TIMEOUT_SECONDS=5, LLM_AUTO_RETRY=0,
                          CLAUSE_GRAPH_MAX_RELATED=3,
                          CLAUSE_GRAPH_MAX_CONTEXT_CHARS=6000,
                          DATA_GRAPH_ENABLED=True, RETRIEVAL_FINAL_K=1,
                          GRAPH_MAX_NEIGHBORS_PER_SEED=4,
                          GRAPH_MAX_CHILDREN_PER_SEED=2)
    corpus = _corpus()
    retriever = BaselineRetriever(corpus, final_k=1, seed_k=1)
    called = []
    original = module.get_candidates

    def record_graph_call(*args):
        called.append(args[1])
        return original(*args)

    monkeypatch.setattr(module, "get_candidates", record_graph_call)
    runner = make_pipeline_runner(SOURCE, clause, risk, {}, InMemoryLedger(), cfg,
                                  corpus=corpus, retriever=retriever)
    _drive(session, runner)
    assert session.status == SessionStatus.COMPLETED
    assert called and all(graph is not None for graph in called)
    assert all("BLLD2019:art17" in item["candidate_ids"]
               for request in risk.requests for item in request["items"])


def test_injected_runner_keeps_backend_review_flag_after_serializing_provider_items():
    from app.result.notices import DATA_NOTICE, DISCLAIMER

    class ConflictingProvider(FakeProvider):
        async def generate_structured(self, *, model_id, messages, response_schema, timeout_s):
            request = json.loads(messages[1]["content"])
            return LLMResponse({"schema_version": "risk_output_v2", "items": [
                {"clause_id": item["clause_id"], "basis_type": "LEGAL_VIOLATION",
                 "risk_labels": ["DEPOSIT_DOCUMENT_HELD"], "citation_ids": [],
                 "evidence_status": "INSUFFICIENT_EVIDENCE",
                 "explanation": "Đây là ví dụ tổng hợp nên không vi phạm."}
                for item in request["items"]]}, model_id)

    session = InMemorySessionStore().create(Role.EMPLOYEE)
    cfg = SimpleNamespace(GEMINI_MODEL_ID="fake-model", CLAUSE_BATCH_SIZE=20, RISK_BATCH_SIZE=6,
                          LLM_PARALLELISM=1, LLM_TIMEOUT_SECONDS=5, LLM_AUTO_RETRY=0,
                          CLAUSE_GRAPH_MAX_RELATED=3, CLAUSE_GRAPH_MAX_CONTEXT_CHARS=6000)
    runner = make_pipeline_runner("Điều 8. Bàn giao:\n8.1 Thủ tục bàn giao thiết bị làm việc được ghi nhận bằng biên bản.",
                                  FakeProvider("clause"), ConflictingProvider("risk"), {}, InMemoryLedger(), cfg)
    _drive(session, runner)
    assert session.result["risks"] and all(risk.get("needs_review") is True for risk in session.result["risks"])
    assert (session.result["disclaimer"], session.result["data_notice"]) == (DISCLAIMER, DATA_NOTICE)
