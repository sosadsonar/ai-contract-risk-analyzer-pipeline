# P0/P1 · Kiểm chứng theo điều khoản
Mục tiêu là giảm suy diễn khi đã tìm thấy luật và kiểm lại phần thay đổi bằng Ollama. Giữ nguyên nguồn, thứ hạng, vai, phiên bản phân loại và 5 mốc đã đạt trên các lượt hợp lệ. Đo riêng phần Risk, không gộp thành một phiên E2E.

- [x] Xác minh SHA, lập danh sách 6 thiếu, 31 ngoài mốc, các sai lệch và liên kết lỗi.
- [x] Viết kiểm thử đối chứng trước khi thay hướng dẫn phân tích Dev local. Không suy luận từ câu lân cận, trừ đối chiếu cùng sự kiện.
- [x] Chạy Qwen trên các câu có sai lệch với ứng viên đã lưu. So nhãn, loại, mức, nguồn, liên kết, đọc giải thích.
- [x] Kiểm đề xuất và DOCX trên thay đổi. Kiểm rủi ro mất cảnh báo bằng biến thể trái nghĩa.
- [x] Bàn giao riêng kết quả, hạn chế, patch và checksum. Không phát hành.

## Kết quả và phần chưa chốt

- Kiểm tra bổ sung trên đầu vào mới bằng API với hai vai. Thử giới hạn ngày, lương thử việc, phạt tiền có chữ ký, thời hạn hợp đồng và phủ định.
- Đọc lại ý nghĩa từng giải thích. Kiểm tra riêng hướng của lệnh cấm khi khoản luật bị tách khỏi tiêu đề điều. Đo lại phần thay đổi với Qwen.
- Phân tách kết quả ghép, lượt API đầy đủ và phép kiểm giao diện dùng dữ liệu phát lại. Chưa có xếp hạng theo cặp để kết luận D1/D2. Không suy ra độ chính xác tổng thể.
- Phạm vi đề nghị và yêu cầu nghiệm thu được ghi trong [quyết định dự thảo](../../decisions/N6_LOCAL_REVIEW_DELTA1.md).
