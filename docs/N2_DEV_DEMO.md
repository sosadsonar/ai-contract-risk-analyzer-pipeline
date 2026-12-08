# Chạy và bàn giao Risk Dev của N2

Ca demo dùng hợp đồng tổng hợp **công ty giữ bản chính bằng tốt nghiệp**. Chạy trên API cục bộ với Ollama, xem đoạn gốc, nhãn, căn cứ và xuất DOCX. Với đoạn giữ bằng đã ghim, Risk lấy đúng vật bị giữ từ câu gốc khi nhãn và citation hợp lệ. Bộ chấm BRD03 vẫn giữ HOLD nếu lời giải thích gọi sai hoặc có cảnh báo dư. Đoạn mô tả công việc đứng riêng không dùng để suy ra loại hợp đồng. Kiểm đoạn gốc trước khi trình bày.

## Chạy từ repo

Cần Python 3.10+, môi trường Pipeline và Ollama đang chạy trên `127.0.0.1:11434` với `qwen3.5:4b`. Runner kiểm digest model và SHA-256 từng DOCX tổng hợp trước khi dùng.

```powershell
python -m pip install -e . jsonschema httpx
$env:PYTHONPATH = "$PWD/backend"
python scripts/n2_risk_dev/demo.py --mode demo
python scripts/n2_risk_dev/demo.py --mode verify
```

- `demo` kiểm ca giữ bằng ở hai vai trò và xuất hai DOCX vào thư mục `runtime/n2-*`.
- `verify` chạy sáu ca trên cả hai vai trò. Thêm `--case TERM-02` để kiểm riêng ca đối chứng báo trước. `VERIFICATION.json` ghi hai trạng thái. `target` chấm điều khoản mục tiêu và ghi `HOLD` nếu không tìm được đúng một đoạn khớp. `status` còn tính cảnh báo dư ở những đoạn khác của tài liệu.
- `serve` mở API Dev tại `http://127.0.0.1:8000/docs`. Tải các DOCX đã ghim trong `scripts/n2_risk_dev/fixtures/` bằng endpoint tạo phiên. Phiên dùng tệp ngoài danh sách SHA-256 bị từ chối với mã `N2_DEMO_FIXTURE_REQUIRED`. Có thể đổi cổng bằng `--port`.

Runner lấy kho mặc định đang có trong repo, thêm năm đoạn căn cứ diễn giải Dev vào bản sao trong RAM và áp bộ lọc theo chủ đề. Hai Graph tắt. Ca mơ hồ hoặc trộn chủ đề giữ cách retrieval thông thường. Quy tắc giữ số ngày báo trước và lọc cảnh báo theo mẫu chỉ chạy với các DOCX đã ghim trong demo. Bản repo dùng corpus nền 16 mục; ZIP ngày 06/12 của nhóm dùng RC02 30 mục làm nền. Giữ kết quả của hai cấu hình tách biệt khi báo cáo.

## Ca và trạng thái Data

| Nhóm | Ca dương | Đối chứng | Thiếu dữ kiện, giữ HOLD |
| --- | --- | --- | --- |
| Báo trước | TERM-01, khoản 1 Điều 35 | TERM-02, 30 ngày | TERM-03, thiếu bên khởi xướng và loại hợp đồng |
| Thử việc | PROB-01, Điều 26 | PROB-02, 45 ngày và 100% lương | PROB-03, thiếu lương của chính công việc |
| Phạt tiền | PEN-01, khoản 2 Điều 127 | PEN-02, chỉ nhắc nhở | PEN-03, thiếu mục đích và căn cứ khấu trừ |

N2 đã chốt [hai quy tắc annotation Clause](https://github.com/24021368-DucAnh/ai-contract-risk-analyzer/blob/main/docs/annotation_guideline_oi10_draft.md). [Bảng tra checkbox #3](https://github.com/sosadsonar/ai-contract-risk-analyzer-pipeline/tree/40e59ffc8a5267e0448a978e519c0f19bfe915ed/docs/checkbox-3) để Tú đối chiếu từng ca; [bảng WP2](https://github.com/sosadsonar/ai-contract-risk-analyzer-pipeline/blob/1eefecb60f0da2c3447846f67ad13490fe38ea35/docs/wp2/MAPPING_REVIEW.csv) đang chờ review theo từng cặp nhãn–citation.

Gold, RC02 và mapping phát hành giữ nguyên. C5 chưa đo, còn thiếu số clause được kiểm và bị từ chối trước validator, theo lần đầu/retry và đúng hash bản văn. Freeze OI-10 còn mở. D3, T1/T2 nằm ngoài luồng demo.
