"""Only synthetic contracts. Ranking outcomes are measured separately."""

from types import SimpleNamespace

import pytest
from app.pipeline import _dev_retrieval_query

CFG = SimpleNamespace(APP_ENV="dev", DEV_LLM_PROVIDER="local")


@pytest.mark.parametrize("text", [
    "Người lao động chuyển tiền đặt cọc cho doanh nghiệp khi nhận việc.",
    "Trước khi nhận việc, nhân viên phải chuyển khoản tiền đặt cọc cho công ty.",
    "Bên B nộp tiền đặt cọc cho bên A để được nhận việc.",
    "Nhân viên phải chuyển khoản tiền đặt cọc cho bên A trước khi nhận việc.",
])
def test_job_entry_deposit_retains_original_topic(text):
    prior = ["COMPENSATION_BENEFITS", "WORKING_CONDITIONS"]
    new, labels, pay = _dev_retrieval_query(CFG, text, prior)
    assert new.startswith(text) and "bảo đảm bằng tiền" in new and not pay
    assert labels == prior == ["COMPENSATION_BENEFITS", "WORKING_CONDITIONS"]


@pytest.mark.parametrize("text", [
    "Người lao động không chuyển tiền đặt cọc cho công ty khi nhận việc.",
    "Người lao động chuyển tiền đặt cọc thuê nhà khi nhận việc.",
    "Công ty chuyển tiền đặt cọc cho nhân viên trước khi nhận việc.",
    "Nhân viên được hoàn trả tiền đặt cọc khi nhận việc.",
    "Người lao động chuyển tiền đặt cọc cho công ty trước khi nhận việc nếu thuê xe.",
    "Người lao động chuyển tiền đặt cọc cho công ty khi nhận việc. Có thỏa thuận riêng.",
])
def test_deposit_topic_requires_unconditional_entry_payment(text):
    assert _dev_retrieval_query(CFG, text, ["JOB_INFO"])[0] == text


@pytest.mark.parametrize("text", [
    "Doanh nghiệp yêu cầu nhân viên nộp bản gốc hộ chiếu và giữ lại trong hồ sơ nhân sự.",
    "Bên A yêu cầu nộp bản chính CCCD và lưu giữ lại trong hồ sơ.",
    "Công ty yêu cầu nộp bản chính bằng tốt nghiệp để giữ trong hồ sơ. Nghỉ hai ngày mỗi tuần.",
    "Bên A yêu cầu nộp bản gốc chứng chỉ để lưu giữ trong hồ sơ.",
    "Doanh nghiệp yêu cầu người lao động nộp bản chính văn bằng cho công ty giữ.",
])
def test_surrender_for_retention_adds_topic_without_losing_weekly_rest(text):
    prior = ["LEAVE"]
    query, labels, pay = _dev_retrieval_query(CFG, text, prior)
    assert query == text and not pay
    assert labels == ["LEAVE", "WORKING_CONDITIONS"]
    assert prior == ["LEAVE"]


@pytest.mark.parametrize("text", [
    "Công ty không yêu cầu nộp bản chính bằng tốt nghiệp để giữ trong hồ sơ.",
    "Công ty yêu cầu nộp bản chính bằng tốt nghiệp để đối chiếu, chỉ giữ bản sao.",
    "Công ty yêu cầu nộp bản sao văn bằng để giữ trong hồ sơ.",
    "Công ty yêu cầu nộp bản chính văn bằng rồi trả lại. Nhân viên giữ giấy tờ.",
    "Công ty yêu cầu nộp bản chính chứng chỉ để giữ bản sao.",
    "Công ty yêu cầu nộp bản chính biên bản để giữ trong hồ sơ.",
    "Công ty yêu cầu nộp bản chính hộ chiếu và giữ lại bản sao.",
    "Công ty yêu cầu nộp bản chính thẻ căn cước và giữ lại nếu được ủy quyền.",
    "Công ty yêu cầu nộp bản chính văn bằng để người lao động giữ.",
])
def test_no_retention_inferred(text):
    assert _dev_retrieval_query(CFG, text, ["LEAVE"]) == (text, ["LEAVE"], False)


@pytest.mark.parametrize("text", [
    "Người lao động chuyển tiền đặt cọc cho công ty khi nhận việc.",
    "Công ty yêu cầu nộp bản chính bằng tốt nghiệp để giữ trong hồ sơ.",
])
def test_dev_only(text):
    for labels in [["OTHER"], [], ["WORKING_TIME", "LEAVE", "JOB_INFO"]]:
        assert _dev_retrieval_query(CFG, text, labels) == (text, labels, False)
    for env, provider in [("eval", "local"), ("demo", "local"), ("dev", "fake"), ("dev", "gemini")]:
        cfg = SimpleNamespace(APP_ENV=env, DEV_LLM_PROVIDER=provider)
        assert _dev_retrieval_query(cfg, text, ["LEAVE"]) == (text, ["LEAVE"], False)
