from probe import labels, pay_days


def test_dates_not_fees_or_duration():
    a = "Chuyển lương vào ngày 05 của tháng kế tiếp. Phí là 12 đồng."
    b = "Trả lương vào ngày 10 của tháng kế tiếp."
    assert pay_days(a, b) == [5, 10]
    assert pay_days(a, b.replace("10", "05")) == []
    assert not pay_days(a, "Nghỉ 10 ngày.")
    assert "COMPENSATION_BENEFITS" in labels(a)


def test_unknown_is_not_an_answer():
    assert labels("Một câu trung lập.") == ["OTHER"]


def test_config_isolated_from_environment(monkeypatch):
    monkeypatch.setenv("RETRIEVAL_FINAL_K", "1")
    monkeypatch.setenv("DATA_GRAPH_ENABLED", "false")
    from probe import offline_config

    cfg = offline_config()
    assert cfg.RETRIEVAL_FINAL_K == 8 and cfg.DATA_GRAPH_ENABLED
