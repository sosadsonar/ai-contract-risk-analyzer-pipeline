"""Disclaimer + data notice (BRD Phụ lục A, FR-25). Chữ PHẢI trùng `frontend/src/lib/notices.ts`
(test `tests/unit/test_notices_sync.py` khóa). Câu missing-clause theo TDD §16.1."""

DISCLAIMER = (
    "Kết quả do AI tạo ra chỉ mang tính tham khảo, không phải tư vấn pháp lý và không thay thế ý kiến của luật sư. "
    "Hệ thống có thể bỏ sót hoặc đánh giá chưa chính xác một số điều khoản. "
    "Hệ thống không kiểm tra rủi ro do điều khoản bị thiếu trong hợp đồng."
)

DATA_NOTICE = (
    "Hệ thống tự động ẩn thông tin cá nhân nhận dạng được (họ tên, số giấy tờ, địa chỉ, thông tin liên lạc) "
    "trước khi gửi nội dung đi phân tích. Khi kết thúc phiên, ứng dụng yêu cầu máy chủ xóa dữ liệu. "
    "Việc ẩn tự động có thể không đạt tuyệt đối."
)


def processing_notice(mode: str, ttl_minutes: int) -> str:
    """Supplement the two fixed FR-25 notices with the actual API configuration."""
    if mode == "sample":
        route = "Chế độ mẫu trả kết quả có sẵn, không phân tích nội dung tệp."
    else:
        destination = {"gemini": "Gemini", "local": "Ollama", "fake": "bộ phân tích giả lập"}[mode]
        route = f"Hệ thống chuyển nội dung đã che thông tin nhận dạng được tới {destination} để phân tích."
    return (
        f"Tệp được tải lên máy chủ. {route} "
        f"Phiên hết hạn sau {ttl_minutes} phút không hoạt động. "
        "Kết thúc phiên không xóa báo cáo đã tải hoặc nội dung đã sao chép."
    )
