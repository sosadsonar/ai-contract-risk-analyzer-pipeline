from types import SimpleNamespace

import pytest
from app import pipeline


def query(text, labels, provider="gemini", env="dev"):
    cfg = SimpleNamespace(APP_ENV=env, DEV_LLM_PROVIDER=provider)
    query_text, expanded, _ = pipeline._dev_retrieval_query(cfg, text, labels)
    return query_text, expanded


@pytest.mark.parametrize("provider", ["gemini", "local"])
def test_dev(provider):
    labels = ["JOB_INFO"]
    assert "WORKING_CONDITIONS" in query("giữ bản chính văn bằng", labels, provider)[1]
    assert "WORKING_TIME" in query("bắt buộc tăng ca không cần đồng ý", labels, provider)[1]
    assert "CONTRACT_TERM" in query("Thử việc cho vị trí yêu cầu đại học", labels, provider)[1]
    assert "COMPENSATION_BENEFITS" in query("Tiền lương tăng ca vào ngày thường", labels, provider)[1]
    assert labels == ["JOB_INFO"]


@pytest.mark.parametrize("labels", [[], ["OTHER"], ["JOB_INFO", "LEAVE", "TRAINING"]])
def test_budget(labels):
    t = "bắt buộc tăng ca"
    assert query(t, labels) == (t, labels)


def test_scope():
    t = "giữ bản chính văn bằng"
    labels = ["JOB_INFO"]
    assert query(t, labels, env="prod") == (t, labels)
    assert query(t, labels, "fake") == (t, labels)
    assert query("làm việc bình thường", labels)[1] == labels

@pytest.mark.parametrize("extra", ["ban đêm", "và ngày nghỉ", "và ngày lễ", "và cuối tuần"])
def test_mixed_pay(extra):
    t = "Tiền lương làm thêm giờ ngày thường " + extra
    assert query(t, ["JOB_INFO"])[0] == t


def test_no_original_or_claim_injection():
    t = "Nhân viên giao bản sao văn bằng"
    assert query(t, ["JOB_INFO"]) == (t, ["JOB_INFO"])
    t = "Thử việc tại cơ sở đào tạo"
    assert query(t, ["JOB_INFO"])[0] == t

@pytest.mark.parametrize("text,drop", [
    ("Tiền lương làm thêm giờ ban ngày vào ngày thường", True),
    ("Tiền lương làm thêm giờ vào ngày thường", False),
    ("Tiền lương làm thêm giờ ban ngày và ban đêm ngày thường", False),
    ("Lương tăng ca ban ngày vào ngày thường và ngày lễ", False),
])
def test_day_only(text, drop):
    assert pipeline._daytime_only(text) == drop


@pytest.mark.parametrize("text", [
    "Tiền lương làm thêm giờ ban ngày vào ngày thường và từ 22 giờ đến 06 giờ đều được trả bằng 150%.",
    "Lương tăng ca ngày thường không áp dụng mức ban ngày.",
    "Lương tăng ca ngày thường ban ngày và ca 22:00–06:00.",
    "Lương tăng ca ngày thường ban ngày và ca 22h-6h.",
])
def test_ambiguous_hours_do_not_imply_daytime_only(text):
    assert not pipeline._daytime_only(text)


@pytest.mark.parametrize("graph_on", [False, True])
@pytest.mark.parametrize("provider", ["gemini", "local"])
def test_final_dev_pool_preserves_both_query_intents(graph_on, provider):
    from datetime import date
    from pathlib import Path

    from app.core.config import Settings
    from app.legal.baseline_retriever import BaselineRetriever
    from app.legal.corpus_loader import load_corpus
    from app.legal.data_graph import DataGraph

    corpus = load_corpus(Path(__file__).resolve().parents[2] / "data/legal_corpus_v2_draft")
    retriever = BaselineRetriever(corpus)
    graph = DataGraph(corpus) if graph_on else None
    cfg = Settings(APP_ENV="dev", DEV_LLM_PROVIDER=provider, DATA_GRAPH_ENABLED=graph_on, RETRIEVAL_FINAL_K=8)

    def pool(text):
        labels = ["WORKING_TIME"]
        rows, fallback = pipeline._retrieve_clause(retriever, graph, text, labels, date(2026, 12, 19), cfg)
        assert not fallback and labels == ["WORKING_TIME"]
        ids = [r.citation_id for r in rows]
        assert len(set(ids)) == len(ids) <= 8
        return ids

    both = pool("Lương tăng ca ban ngày vào ngày thường bằng 100%. Nhân viên bắt buộc tăng ca.")
    assert both[0] == "BLLD2019:art98:cl1:pta"
    mixed = pool("Tiền lương làm thêm giờ ban ngày vào ngày thường và từ 22 giờ đến 06 giờ đều được trả bằng 150%.")
    assert {"BLLD2019:art98:cl3", "ND145_2020:art57:cl1"} <= set(mixed)
