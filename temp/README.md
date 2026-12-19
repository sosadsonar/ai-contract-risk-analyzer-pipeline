# Bàn giao Tú · đúng hợp đồng 042/2026

Đã giải nén ZIP được cho phép, kiểm SHA-256 và chạy nguyên DOCX bằng Qwen3.5:4b local, think=False, temperature=0, context=8192. Ngày phân tích 18/12/2026, ngày bắt đầu hợp đồng 04/01/2027. Mỗi cấu hình một lượt. Không chạy Gemini. Không sửa thuật toán retrieval, không push, không gửi tin nhắn. Gói nội bộ có đáp án Dev đã biết và thông tin synthetic.

ZIP không có tài liệu plan riêng. PLAN_COMPARISON.md đối chiếu phần việc đã biết, không xác nhận theo tài liệu chưa nhận.

|Graph|Vai|Đích trong top8 /5|Cảnh báo /5|Dẫn đúng ID /5|Cảnh báo khác|Giây|Số gọi model|
|---|---|---|---|---|---|---|---|
| OFF | EMPLOYEE | 4 | 5 | 2 | 15 | 154.53 | 47 |
| OFF | EMPLOYER | 4 | 5 | 2 | 11 | 144.05 | 51 |
| ON | EMPLOYEE | 3 | 5 | 2 | 13 | 129.38 | 47 |
| ON | EMPLOYER | 3 | 5 | 2 | 10 | 126.15 | 49 |

Dẫn đúng ID chưa chứng minh giải thích đúng. Xem FINDINGS.md và details.json. other_alerts.csv là danh sách rà, không coi toàn bộ là false positive. Không công bố F1 hay agreement từ 5 ca này. Chạy parser, masking, segmentation, classification, retrieval, risk, citation, assembly, xuất DOCX và mở lại bằng thư viện. Chưa kiểm UI hoặc trình bày bằng Microsoft Word.

Đọc actual/*json, score.csv và summary.csv trước. Các file *_calls.json lưu output model local để phân tích, không công bố lên Git. source SHA và code hash nằm trong pins.json cùng receipt.json. Có bốn DOCX trong actual. Tất cả dùng corpus DRAFT 368 cùng bản code local N2_DataClose58, chưa đại diện main hay trạng thái PR mới. Pin mã nguồn bằng hash vì checkout thử không có Git metadata đủ để nhận là một commit sạch.

retrieval_delta.csv chạy lại chọn căn cứ trên cùng đoạn và cùng nhãn model, so 263 với 368. Đây là kiểm tra riêng retrieval, không phải chạy baseline toàn pipeline bằng model. Graph và mapping AI_PROPOSED, chưa phê duyệt.

## Cách chạy lại

Trên Personal dùng bản run_exact.py gốc tại Handoff/From_Tu/ban_giao_received với Python D:/ACRA17/Runtime/python.exe -B. PYTHONPATH gồm Scratch/N2_DataClose58/backend, Scratch/N2_DataClose58, Runtime/libs, Runtime/libs2, Runtime/extra. Ollama chạy ở localhost:11434 bằng bản cài D. Script tự bỏ qua kết quả có sẵn, vì vậy muốn thực nghiệm mới hãy copy cả thư mục sang nơi mới, sửa root và đường dẫn corpus phù hợp, giữ đầu vào không đổi. Không ghi đè bằng chứng cũ. score.py chấm đúng 5 vị trí, kiểm thủ công giải thích sau đó. Muốn tái lập bit-for-bit còn phụ thuộc backend model và thiết bị. Hash pin để kiểm tra nguồn, không bảo đảm sinh văn bản giống hệt.

Tú chạy Gemini theo provider hiện có của nhóm trên cùng hợp đồng, cùng ngày và corpus đã chốt, lưu model ID/commit/hash. Không dùng kết quả Qwen để suy ra Gemini. Không gửi dữ liệu nội bộ khác kèm theo. N2 bàn giao corpus, citation và nguồn. Tú chủ trì retrieval và thống nhất các mapping ảnh hưởng ranking.

## Quyết định demo

Chưa chốt bản 368 là sẵn sàng demo chính thức. Ưu tiên bản nhóm chạy ổn định và kiểm tra file này trên model dùng trình diễn. Nếu chưa sửa kịp, trình bày rõ lỗi và giới hạn, dùng kết quả lưu có gắn phiên bản để dự phòng. Sau demo mới tích hợp lô pháp lý rộng sau review và đo bộ đánh giá lớn hơn. Không âm thầm sửa hợp đồng hay kỳ vọng để làm đẹp số.

## Chạy bản bàn giao

Run_Local.cmd dùng source_snapshot đi kèm và Python D có sẵn trên máy. Lưu kết quả mới vào rerun, giữ nguyên actual. Trên máy khác thay đường dẫn Python và thư viện phụ thuộc, đặt PYTHONPATH tới source_snapshot/backend và source_snapshot. Yêu cầu Ollama có qwen3.5:4b tại localhost:11434. Để tái hiện bộ điểm, dùng score.py với một bản copy thư mục và đổi thư mục actual sang rerun trong bản copy. Không ghi đè bằng chứng gốc.

Kiểm tra cố định nhãn với cả Graph ON/OFF xác nhận bản 263 tìm đúng 4/5 ID ở hai chế độ, bản 368 tìm đúng 4/5 khi OFF và 3/5 khi ON trên cả bốn bộ nhãn sinh ra. Thiếu Điều 25.2 ở ON và Điều 107.2.a ở mọi chế độ bản mới. Cả bốn lượt model không sinh related_clause_ids nào, nên chưa xác nhận được liên kết R3–R4. Phải xem thêm phần hiển thị nếu nhóm có thay đổi frontend sau snapshot.

Đề xuất giữ lô 368 trên nhánh thử. Trước demo Tú đối chiếu Gemini và thống nhất bản runtime, ưu tiên xử lý các ca này. Tuần sau đo bộ đánh giá của thầy và tích hợp rộng sau kiểm tra hồi quy. Kết quả trên một hợp đồng synthetic không đủ suy rộng cho toàn bộ hệ thống.
