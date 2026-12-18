## PR48 – Kết quả sửa lỗi và kiểm thử F02–F07

**13/13 kiểm tra kỹ thuật offline đã đạt. Nghiệm thu nghiệp vụ vẫn ở trạng thái `PENDING`.** Quá trình kiểm thử không mở T1/T2, không gọi LLM trả phí và không thay đổi corpus hay submodule.

### 1. Các vấn đề đã xử lý

| Finding | Thay đổi |
|---|---|
| **F02 – M10** | Tách `HANDOFF_REPRODUCTION` và `INDEPENDENT_EVALUATION`. Chế độ độc lập yêu cầu Gold riêng có SHA-256 đã khóa, kiểm tra độ bao phủ và không dùng prediction làm nhãn tham chiếu. |
| **F03 – M8** | Tách nhãn tham chiếu khỏi retrieval, chấm đủ **5/5 truy vấn** thay vì 2/5, kiểm tra hai lượt Graph Off/On có cùng tập case và phát hiện graph fallback. |
| **F04 – Privacy** | Dùng chung kết quả privacy cho báo cáo và cổng T7. Kiểm tra rò rỉ PII, offset Unicode, nội dung cần giữ và dữ liệu gửi tới provider giả. |
| **F05 – X-25** | Chặn checksum placeholder, đối chiếu nguồn với biên bản đã duyệt khi có và phát hiện reviewer trùng tên sau chuẩn hóa. |
| **F06 – Retrieval audit** | Kiểm tra schema, checksum, case trùng hoặc thiếu và chạy lại retrieval trên corpus hiện tại để phát hiện sai lệch dù receipt cũ ghi đạt. |
| **F07 – T7** | Tập trung quy tắc cho 13 kiểm tra kỹ thuật. Thiếu bằng chứng bắt buộc sẽ chặn T7. Tách kết quả offline khỏi nghiệm thu nghiệp vụ. |

### 2. Phương pháp kiểm thử

- **Tái hiện lỗi trước khi sửa.** Mã cũ thất bại ở 2 test F04, 8 test F05 và 16 test F06.
- **Kiểm tra trường hợp biên và quan hệ giữa các kết quả.** Thay Gold khi giữ nguyên prediction, đảo thứ tự case, kiểm tra citation ở hạng 5 và 6, mô phỏng Graph On kém hơn Graph Off và thiếu bằng chứng.
- **Kiểm tra masking.** Sinh 500 mẫu có Unicode, ký tự non-BMP, PII lặp lại và trường hợp chỉ che một phần.
- **Mutation testing.** Cố tình đưa từng lỗi vào bản sao cô lập của mã nguồn. Bộ test phát hiện đủ 14/14 lỗi.

### 3. Blind test

Một agent độc lập chuẩn bị 478 ca tổng hợp cùng đáp án kỳ vọng trước khi hoàn thành phần sửa mã. Agent giữ dữ liệu ngoài workspace và khóa bộ test bằng SHA-256. Agent triển khai không xem trước dữ liệu, đáp án hay logic từng ca.

Sau khi khóa phiên bản mã nguồn, agent kiểm thử xác minh cả hai bộ checksum, chạy đánh giá và chỉ trả kết quả tổng hợp. Hai agent hoanf toàn độc lập, tách biệt theo quy trình.

| Finding | Phạm vi blind test | Đạt |
|---|---|---:|
| F02 | Số đếm M10 ở hai chế độ, hai vai trò và hai cấu hình Graph | 48/48 |
| F03 | Chấm điểm paired retrieval | 50/50 |
| F04 | Kiểm tra kết quả masking tổng hợp | 100/100 |
| F05 | Đối chiếu digest với danh sách nguồn tổng hợp | 50/50 |
| F06 | Kiểm tra receipt và mô phỏng chạy lại retrieval | 30/30 |
| F07 | Tổng hợp trạng thái và kiểm tra tích hợp gate | 200/200 |
| **Tổng** | | **478/478** |

Blind test đánh giá logic kỹ thuật trên dữ liệu tổng hợp. Phạm vi này chưa bao gồm chất lượng detector và retriever thực, đường gửi dữ liệu tới provider, toàn bộ quy trình ký hay Gold nghiệp vụ.

### 4. Kết quả kiểm thử và đánh giá

| Hạng mục | Kết quả |
|---|---:|
| Regression offline trên bản sao working copy | **1.486 passed**, 19 skipped, 4 deselected, 1 warning |
| Regression trên bản sao nhánh PR48 tại `c0efe40` sau khi áp dụng 8 patch | **175/175 passed** |
| Blind test độc lập | **478/478 đạt** |
| Mutation testing | **14/14 lỗi được phát hiện** |
| T7 offline | **13/13 kiểm tra kỹ thuật đạt** |
| X-25 chạy lại retrieval | **5/5 đạt** |
| M8 Recall@5 trên Dev, Graph Off / On | **1,0 / 1,0** |
| M10 tái hiện D3, recall Graph Off / On | **0,0 / 1,0** |
| M10 tái hiện D3, tỷ lệ báo nhầm Graph On | **0,0** |
| Ruff | Đạt |

### 5. Trạng thái nghiệm thu

```json
{
  "all_offline_gates_green": true,
  "acceptance_status": "PENDING",
  "held_out_t1_t2_opened": false,
  "live_paid_llm_called": false
}
```

**Khi nào hết `PENDING`?** Cần có kết luận nghiệm thu dựa trên bằng chứng theo BRD §8.6. Hiện `scripts/run_ms3_offline_harness.py` luôn gán `acceptance_status = "PENDING"`, kể cả khi 13/13 kiểm tra đạt. Chạy lại T7 sẽ không tự đổi trạng thái. Để phản ánh kết luận trong JSON, cần bổ sung bước đọc kết quả nghiệm thu chính thức và phân biệt **đạt**, **không đạt** và **chưa đủ bằng chứng**.

#### Điều kiện để kết luận nghiệm thu cơ sở (BRD §8.6)

- [ ] **Khóa dữ liệu và phiên bản đánh giá.** Xác minh Gold theo §8.2, gán nhãn độc lập ít nhất 20% số item để đo Cohen’s κ. Không điều chỉnh hệ thống dựa trên T1/T2.
- [ ] **Chạy toàn bộ T1 cho cả hai vai trò.** Mỗi hợp đồng phải hoàn thành sau tối đa 2 lần thử lại thủ công mỗi phiên. Người phụ trách dữ liệu xác nhận cả 6 ca mẫu BO-3 (§3.3) cho kết quả khác nhau giữa hai vai trò đúng như kỳ vọng.
- [ ] **Báo cáo các phép đo cơ sở.** Trên T1 đo M1, M2, M7. Trên cả T1 và T2 đo M3a, M4. Trên T2 đo M5 và M8, gồm Recall@5 khi bật và tắt Graph. Đánh giá bảo vệ PII theo §7.3. Kết quả 5 truy vấn Dev của M8 không thay thế T2.
- [ ] **Kiểm tra BR-01 đến BR-18** và ghi kết quả từng yêu cầu. Báo cáo nêu phương pháp, nguồn Gold, cỡ mẫu, giới hạn, trạng thái đạt/không đạt/chưa chạy của từng chỉ số và giải trình mọi điểm dưới ngưỡng.

#### Bằng chứng riêng trước khi công bố hoàn thành từng hạng mục

- **M3b, M6, M9:** Hai người chấm độc lập trên mẫu 40 output T1. Chỉ dùng judge cho phần còn lại khi mức đồng thuận với người ≥ 80% **và** Cohen’s κ ≥ 0,6. Nếu M6 không đạt, dùng kết quả chấm tay và công bố cỡ mẫu thực tế.
- **M2b, BL-1, M10:** Báo cáo độ chính xác loại căn cứ kèm khoảng tin cậy, so sánh tỷ lệ trích dẫn sai với baseline và đánh giá D3 bằng nhãn độc lập. M10 báo recall và tỷ lệ báo nhầm khi bật/tắt Graph, không có ngưỡng đạt riêng. Kết quả tái hiện handoff hiện tại chưa đủ bằng chứng cho M10.

Theo BRD §8.6, thiếu bằng chứng cho các hạng mục riêng không làm mất hiệu lực kết quả kỹ thuật cơ sở. Trước khi khóa demo, cần đối chiếu thêm các mục còn chờ xác nhận trong TDD Phụ lục D, gồm hiệu năng và quota khi chạy thật, hồ sơ đánh giá và tập test đã khóa. Riêng nhánh PR48 còn dùng corpus v2 `DRAFT` nên cần hoàn tất X-25 trước khi đưa v2 vào runtime.
