# Conditions Fix2, Bridge Fix3 và Risk wiring offline — N2 review

Ba gói và biên nhận N2 đã kiểm được lưu nguyên byte ở các thư mục bên dưới. Đây là tài liệu/code Dev để review, **không cài vào backend hoặc corpus mặc định**.

| Gói | Bằng chứng N2 | Giới hạn |
|---|---|---|
| [Conditions Fix2](conditions-fix2/) | 2 probe đã sửa; 38 lượt mới, 162 assertions/96 ô, 3+7 unit tests đạt | Fact tổng hợp, 16 cặp vẫn HOLD_RUNTIME |
| [Bridge Fix3](bridge-fix3/) | 30/30 fact/span; 60/60 hồi quy; 10 unit tests | Oracle gốc 28/30 + 2 DIFF; bảng phân xử N2 riêng, không ghi đè oracle |
| [Risk wiring offline](risk-wiring-offline/) | 30/30 integration; 3 unit tests; 21 integrity | Stub/provider giả; fact/instance còn ở envelope bên cạnh kết quả, chưa được Risk request tiêu thụ |

ZIP có code, tests, oracle, pin và lệnh tái lập. PACKAGE_INDEX.json ghim SHA-256. Kiểm checksum trước dùng. Các manifest candidate kế thừa trong gói Fix2 là metadata V2 cũ; manifest cấp gói và biên nhận N2 mới là căn cứ byte của gói Fix2. Không coi mọi manifest lồng là snapshot phát hành mới.

## Nhật/N1 đã xác nhận và phần còn mở

Nhật xác nhận trên `61ea97a255ac813604013985cf1631fc2b3e8e86`: Clause v05, OTHER đứng riêng, ghép span/tính FP/FN M7 khớp code. Đồng thời còn sáu gap: quy tắc heading; bug loại câu Điều N có nội dung một dòng; scorer chẩn đoán; scorer đa nhãn kết hợp alignment; topic/context trong prompt; TF-IDF OTHER có fix trong #41 chưa merge. Xem N1_CONFIRMATION_AND_GAPS.json. Không hỏi lại policy N1 và không coi đây là chữ ký cho mọi code Dev mới.

Docs freeze/checklist được cập nhật riêng trên nhánh [n2/progress-checklist](https://github.com/sosadsonar/ai-contract-risk-analyzer-pipeline/tree/n2/progress-checklist). C5 và C6 là hai mốc riêng; OI-10 chưa CLOSED. Sáu gap chưa được sửa bởi lần upload gói này.

Giữ 16 HOLD_RUNTIME, C5 NOT_MEASURED, release PENDING; MODEL_EVAL NOT_RUN. Không merge main, không thay Gold/RC02/corpus mặc định. Các bộ nguồn NĐ145/TT10 đang HOLD không nằm trong lần phát hành gói này. Gói đang giao AI làm request-fact và eligibility cũng không được coi là kết quả đã kiểm.

Các tệp biên nhận dạng text bên ngoài ZIP được chuẩn hóa xuống dòng LF để lưu Git; ba ZIP gốc giữ nguyên byte và SHA-256.
