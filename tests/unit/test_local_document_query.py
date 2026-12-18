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
