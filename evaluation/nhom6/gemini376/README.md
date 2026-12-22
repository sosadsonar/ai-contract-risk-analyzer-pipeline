# Nhóm 6 · Gemini D và mapping 376 · Bàn giao 22/12/2026

Đây là nhánh bàn giao Dev. Bản D dùng prompt bfc935ab tại bc80bc8 của Tú. Phần N2 lấy từ checkpoint 928ef0c. Nhánh không bao gồm prompt mới ở 967d500. Bộ tách điều khoản giữ thay đổi N2 và tùy chọn tương thích công cụ A07 của N3. Kho 372 giữ mốc validity1 của N2, không ghi đè bằng dữ liệu 376.

## Bằng chứng

[So sánh theo vai](comparison.csv) · [Theo nhãn](by_label.csv) · [Lời thoại và giới hạn](TAP_THUYET_TRINH.md).

- Đã chấm đủ 36 phiên của 18 DOCX tổng hợp, dùng lại cache B và cùng model Gemini 3.5 Flash-Lite. Nhận diện Macro-F1 85,03% → 90,16%, có căn cứ 50,28% → 72,43%. Kết quả thuộc lần chạy Data23 Dev trên bản nguồn D khớp SHA256 d319327147be544d5e980453053d2f456343f080a57e63070ad1881746b636a2 trước khi tích hợp. Không tính là nghiệm thu E2E của nhánh này. Cấu hình mới thay cả chỉ mục chính và kho bổ sung.
- Bản tích hợp local đã build frontend draft, 226 kiểm thử liên quan đạt. Kiểm tra offline xác nhận đúng prompt, mapping, embedding, cấu hình Gemini và đọc được DOCX/PDF. Không gọi lại benchmark.
- Chưa hoàn tất E2E trình duyệt với Gemini thật. Phiên PowerShell chứa khóa đã đóng. Qwen local đã tải DOCX, đổi vai, hiển thị nguồn và tải Word cả hai vai. Kiểm thử chỉ ghi nhận một trong hai phản hồi DELETE dù cả hai phiên không truy cập được sau khi kết thúc. Chưa kiểm nội dung Word, sao chép đề xuất và E2E PDF.
- Bốn ca tái hiện còn đỏ gồm đề xuất cho cách diễn đạt lương thử việc bị động ở hai vai, giờ làm theo tuần dẫn hai khoản và kiểm tra đơn vị lương vùng trong ngoặc. Chạy riêng bằng `python -m pytest evaluation/nhom6/reproduce_376_wording.py`. File này là bộ tái hiện thủ công. Chưa xử lý hồi quy nhãn TERMINATION_GROUNDS_NOTICE.
- Mục tiêu tiếp theo là xử lý các ca trên và nghiệm thu hai vai, gồm xác nhận xóa phiên và đối chiếu file Word. Chưa phê duyệt phát hành.

## Chạy nội bộ

Dùng môi trường Python của dự án và Node theo README gốc. Từ thư mục gốc, đặt bản sao được phép của provisions.jsonl và edges.jsonl thuộc n2_dev_376_delta4_v1 trong runtime/gemini376 cùng label_map.yaml và manifest.yaml từ thư mục này. Dùng SQLite tương ứng ở runtime/gemini376/legal.sqlite3. Có thể trỏ N6_CORPUS_DIR và N6_EMBEDDINGS tới tài nguyên có sẵn. Không trộn chỉ mục 372, 532 hoặc D-368. Đặt EMBEDDING_MODEL_DIR tới encoder AITeamVN/Vietnamese_Embedding bản dea33aa1ab339f38d66ae0a40e6c40e0a9249568.

1. Chạy `python scripts/local376.py` trong terminal backend. Nhập khóa khi được hỏi hoặc đặt GEMINI_API_KEY riêng trong tiến trình backend. Kiểm tra http://127.0.0.1:8138/api/v1/runtime-info trả mode gemini.
2. Mở terminal khác, vào frontend, chạy `npm ci` rồi `npm run build -- --mode draft`. Quay lại gốc và chạy `.\Start-UI.ps1`. Mở http://127.0.0.1:5138.
3. Chỉ dùng dữ liệu tổng hợp được phép. Phân tích và đổi vai gửi nội dung đã che cùng căn cứ tới Gemini, có thể phát sinh chi phí. Không đưa khóa vào biến VITE, Git hoặc log. Dừng từng tiến trình bằng Ctrl+C.

Không đính kèm cache, embedding, model, tệp đầu vào, Gold, dự đoán từng ca, log hoặc corpus thử nghiệm. Tệp manifest dùng để kiểm tra tài nguyên riêng. Cần có các tài nguyên đó mới chạy được cấu hình này.
