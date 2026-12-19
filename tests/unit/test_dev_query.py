from types import SimpleNamespace

import pytest
from app import pipeline


def query(text, labels, provider="gemini", env="dev"):
    cfg = SimpleNamespace(APP_ENV=env, DEV_LLM_PROVIDER=provider)
    return pipeline._dev_retrieval_query(cfg, text, labels)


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
