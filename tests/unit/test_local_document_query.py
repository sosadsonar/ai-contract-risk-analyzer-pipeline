from app.pipeline import _document_query_labels


def test_add_topic_without_changing_prediction():
    labels = ["EMPLOYEE_OBLIGATIONS_DISCIPLINE"]
    result = _document_query_labels("Công ty tạm giữ bản gốc chứng chỉ.", labels)
    assert result == labels + ["WORKING_CONDITIONS"]
    assert labels == ["EMPLOYEE_OBLIGATIONS_DISCIPLINE"]


def test_no_duplicate_or_unrelated_topic():
    for text in ["Giữ bản sao bằng tốt nghiệp", "Giữ tiền đặt cọc", "Thử việc"]:
        assert _document_query_labels(text, ["OTHER"]) == ["OTHER"]
    assert _document_query_labels("Giữ bản chính văn bằng", ["WORKING_CONDITIONS"]) == ["WORKING_CONDITIONS"]


def test_original_handed_over_for_retention_without_changing_labels():
    labels = ["EMPLOYEE_OBLIGATIONS_DISCIPLINE"]
    for text in (
        "NLĐ giao bản chính bằng tốt nghiệp để công ty giữ trong suốt thời gian làm việc.",
        "Người lao động giao bản gốc chứng chỉ cho doanh nghiệp lưu giữ.",
    ):
        assert _document_query_labels(text, labels) == labels + ["WORKING_CONDITIONS"]
    assert labels == ["EMPLOYEE_OBLIGATIONS_DISCIPLINE"]


def test_hand_over_is_not_necessarily_retention():
    labels = ["JOB_INFO"]
    for text in (
        "Giao bản sao bằng tốt nghiệp để công ty giữ.",
        "NLĐ không phải giao bản gốc chứng chỉ cho công ty giữ.",
        "NLĐ không giao bản chính văn bằng để doanh nghiệp giữ.",
        "Giao bản gốc chứng chỉ cho công ty giữ bản sao.",
        "Giao bản chính văn bằng để đối chiếu rồi nhận lại.",
        "Giao bản gốc chứng chỉ để đối chiếu, công ty không giữ.",
        "NLĐ giao bản chính bằng tốt nghiệp để công ty kiểm tra. NLĐ giữ bản chính.",
        "Giao bản gốc chứng chỉ cho NLĐ tự giữ.",
        "Giao bản chính văn bằng cho công ty, người lao động giữ bản sao.",
    ):
        assert _document_query_labels(text, labels) == labels


def test_document_topic_respects_classifier_limits():
    from app.clause.taxonomy import validate_labels

    for text in ["Công ty giữ bản chính văn bằng.", "Nhân viên giao bản gốc chứng chỉ cho doanh nghiệp giữ."]:
        for labels in [["OTHER"], ["JOB_INFO", "TERMINATION", "WORKING_TIME"]]:
            before = labels.copy()
            assert validate_labels(_document_query_labels(text, labels)) == before == labels
