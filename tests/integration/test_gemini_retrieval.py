"""No network: exercise real FastAPI and Gemini serialization against an in-memory transport."""

import asyncio
import json
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from app import main, pipeline
from app.ai import gemini_client
from app.ai.dev_fake_client import DevFakeClient
from app.ai.provider import InMemoryLedger
from app.core.config import Settings
from app.domain.errors import StageCancelled
from app.legal import protected_retriever as runtime
from app.legal.baseline_retriever import BaselineRetriever
from app.legal.corpus_loader import load_corpus
from app.legal.data_graph import DataGraph
from app.legal.ranking import Hybrid
from fastapi.testclient import TestClient

from tests.integration.test_pipeline_e2e import docx_bytes
from tests.integration.test_pipeline_http import URL, create, wait

ROOT = Path(__file__).resolve().parents[2]
DAY = date(2026, 12, 18)


@pytest.fixture
def config(tmp_path, monkeypatch):
    for key in Settings.model_fields:
        monkeypatch.delenv(key, raising=False)
    return Settings(
        _env_file=None,
        DEV_LLM_PROVIDER="gemini",
        GEMINI_MODEL_ID="gemini-offline",
        GEMINI_API_KEY="test-only",
        OPS_DB_PATH=str(tmp_path / "ops.sqlite3"),
    )


@pytest.fixture
def corpus():
    return load_corpus(ROOT / "data/legal_corpus_v2_draft")


class FakeIndex:
    def __init__(self, path, corpus):
        self.base = BaselineRetriever(corpus, allow_draft=True)

    def search(self, vector, day):
        return [(p.citation_id, 1 - i / 10) for i, p in enumerate(self.base._effective(day)[-8:])]


@pytest.mark.parametrize("fault", ["none", "startup", "inference", "cpu", "cache", "model", "cosine"])
def test_auto_fallback(config, corpus, tmp_path, monkeypatch, caplog, fault):
    devices = []
    marker = "private-marker"

    def load(folder, packages, cuda):
        devices.append(cuda)
        if fault == "model" or (cuda and fault in ("startup", "cpu")):
            raise RuntimeError(marker)

        def encode(batch):
            if (cuda and fault == "inference") or fault == "cpu":
                raise RuntimeError(marker)
            return np.ones((len(batch), 2))

        return SimpleNamespace(encode=encode)

    if fault != "cache":
        monkeypatch.setattr(runtime, "Index", FakeIndex)
    if fault == "cosine":

        def fail(*_):
            raise ValueError(marker)

        monkeypatch.setattr(FakeIndex, "search", fail)
    monkeypatch.setattr(runtime, "load_encoder", load)
    retriever = runtime.ProtectedRetriever(corpus, config, tmp_path)
    engines, counts = retriever.prepare([marker] * 5, DAY)
    assert len(engines) == 5
    assert devices == {"none": [True], "cache": [], "cosine": [True]}.get(fault, [True, False])
    reason = {"cpu": "ENCODE_ERROR", "cache": "CACHE_ERROR", "model": "MODEL_ERROR", "cosine": "COSINE_ERROR"}.get(fault)
    if reason:
        assert counts == {reason: 5}
        assert all(e is retriever.base for e in engines)
    else:
        assert not counts
        assert all(isinstance(e, Hybrid) and e.mode == "protected" for e in engines)
        assert retriever.device == ("cuda" if fault == "none" else "cpu")
    assert marker not in caplog.text


def test_token_limit_keeps_cuda_session_and_falls_back_single_batch(config, corpus, tmp_path, monkeypatch):
    devices = []

    def load(folder, packages, cuda):
        devices.append(cuda)

        def encode(batch):
            if any("too-long" in t for t in batch):
                raise ValueError("TOKEN_LIMIT")
            return np.ones((len(batch), 2))

        return SimpleNamespace(encode=encode)

    monkeypatch.setattr(runtime, "Index", FakeIndex)
    monkeypatch.setattr(runtime, "load_encoder", load)
    retriever = runtime.ProtectedRetriever(corpus, config, tmp_path)
    engines, counts = retriever.prepare(["too-long", "ok1", "ok2", "ok3", "next-batch"], DAY)
    assert devices == [True]
    assert retriever.device == "cuda"
    assert counts == {"ENCODE_ERROR": 4}
    assert all(e is retriever.base for e in engines[:4])
    assert isinstance(engines[4], Hybrid) and engines[4].mode == "protected"


def test_cpu_only_and_cancel_between_batches(config, corpus, tmp_path, monkeypatch):
    calls = []

    def load(folder, packages, cuda):
        assert not cuda

        def encode(batch):
            calls.append(len(batch))
            return np.ones((len(batch), 2))

        return SimpleNamespace(encode=encode)

    monkeypatch.setattr(runtime, "Index", FakeIndex)
    monkeypatch.setattr(runtime, "load_encoder", load)
    config.EMBEDDING_DEVICE = "cpu"
    engine = runtime.ProtectedRetriever(corpus, config, tmp_path)
    with pytest.raises(StageCancelled):
        asyncio.run(pipeline._prepare_retrieval(engine, ["mask"] * 9, DAY, lambda: bool(calls)))
    assert calls == [4]


def test_local_provider_unchanged(config):
    config.DEV_LLM_PROVIDER = "local"
    _, engine, _ = main.load_legal(config)
    assert type(engine) is BaselineRetriever


def test_missing_embeddings_match_b09_after_graph(config, corpus, tmp_path):
    retriever = runtime.ProtectedRetriever(corpus, config, tmp_path)

    def run(engine, cfg):
        deps = pipeline.PipelineDeps(cfg, DevFakeClient(app_env="dev"), InMemoryLedger(), corpus, engine, DataGraph(corpus))
        return asyncio.run(pipeline.analyze(docx_bytes(), "test.docx", "EMPLOYEE", session_id="offline", analysis_date=DAY, deps=deps))

    actual = run(retriever, config)
    expected = run(retriever.base, config.model_copy(update={"GRAPH_MIN_BASELINE_BACKUPS": 2}))
    assert actual.candidates == expected.candidates
    assert actual.diagnostics["embedding_fallbacks"] == {"CACHE_ERROR": len(actual.candidates)}
    assert not actual.graph_fallbacks


def test_api_gemini_runs_hybrid_with_masked_batches(config, corpus, monkeypatch):
    # CI doesn't ship V3. Assert resolution and use the checked-in law fixture.
    def fixture(path, *, allow_draft):
        assert path == ROOT / "data/legal_corpus_v3_draft" and allow_draft
        return corpus

    monkeypatch.setattr(main, "load_corpus", fixture)
    monkeypatch.setattr(main, "settings", config)
    monkeypatch.setattr(runtime, "Index", FakeIndex)
    encodes = []
    encoded_texts = []
    loads = []

    def load(folder, packages, cuda):
        loads.append(cuda)

        def encode(batch):
            encodes.append(len(batch))
            encoded_texts.extend(batch)
            return np.ones((len(batch), 2))

        return SimpleNamespace(encode=encode)

    monkeypatch.setattr(runtime, "load_encoder", load)
    seen = []

    def transport(url, headers, body, timeout):
        assert headers["x-goog-api-key"] == "test-only" and "gemini-offline:generateContent" in url
        assert "0912345678" not in json.dumps(body)
        req = json.loads(body["contents"][0]["parts"][0]["text"])
        if req["schema_version"].startswith("risk_"):
            seen.append(req["role"])
            for item in req["items"]:
                ids = item["candidate_ids"]
                assert 0 < len(ids) == len(set(ids)) <= 8 and set(ids) <= req["candidates"].keys()
            data = DevFakeClient._risk(req)
        else:
            data = DevFakeClient._classify(req)
        return 200, {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": json.dumps(data)}]}}]}

    monkeypatch.setattr(gemini_client, "_requests_transport", transport)
    expand = DataGraph.expand
    reserves = []

    def track(graph, seeds, pool, cfg, **kw):
        result = expand(graph, seeds, pool, cfg, **kw)
        reserves.append((cfg.GRAPH_MIN_BASELINE_BACKUPS, tuple(result[:5]) == tuple(pool[:5])))
        return result

    monkeypatch.setattr(DataGraph, "expand", track)
    with TestClient(main.app) as client:
        for role in ("EMPLOYEE", "EMPLOYER"):
            sid = create(client, role=role)
            status = wait(client, sid)
            assert status["status"] == "COMPLETED"
            result = client.get(f"{URL}/{sid}/result").json()
            assert result["role"] == role and result["version_pins"]["corpus_version"] == corpus.corpus_version
            assert result["risks"]
    assert loads == [True] and set(seen) == {"EMPLOYEE", "EMPLOYER"}
    assert all("0912345678" not in text for text in encoded_texts)
    assert max(encodes) == 4 and sum(encodes) == len(reserves) and set(reserves) == {(2, True)}
    assert config.GRAPH_MIN_BASELINE_BACKUPS == 0
