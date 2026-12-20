# Milestone C · SQLite và cosine trên Dev A10

[Bàn giao cho team](C_HANDOFF.md) gồm hướng dẫn từ máy mới và kết quả Exact5 hai vai.

## C07 · Kết luận ngày 20/12/2026

**Đã chốt B + Top đầu cho Milestone C.** Đã tích hợp vào pipeline Gemini. Dùng V3 DRAFT cho Dev, giữ V2 làm đối chứng A10. [Đo trên RTX 4050 và chuyển kho](MILESTONE_C_GPU.md). Trên V2 ở cả 10 nhóm điều kiện Graph ON, Top đầu không làm mất hit B nào ở @5 và @8. RRF mất 3 hit D1 tại @5, cả 3 vẫn trong @8. D2 của cả hai phương án gộp còn dưới mốc 27/30 tại @5.

### Số hit @5 / @8 sau Graph

| Nhóm | B09 | Cosine C02 | B + RRF | B + Top đầu |
|---|---|---|---|---|
| D2 /30 | 23 / 23 | 28 / 28 | 26 / 28 | 25 / 26 |
| D2 runtime /30 | 19 / 19 | 25 / 25 | 25 / 25 | 24 / 24 |
| D1 /14 | 7 / 8 | 0 / 2 | 4 / 8 | 7 / 8 |
| D1 runtime /14 | 7 / 8 | 0 / 5 | 7 / 8 | 7 / 8 |
| Dev50 AI /50 | 40 / 41 | 46 / 47 | 45 / 47 | 45 / 46 |
| Dev50 Qwen /50 | 36 / 38 | 46 / 47 | 45 / 47 | 43 / 45 |
| Dev50 OTHER /50 | 36 / 39 | 46 / 47 | 46 / 47 | 45 / 48 |
| X-25 PROVIDED /5 | 5 / 5 | 5 / 5 | 5 / 5 | 5 / 5 |

Tại @5 và @8, RRF cứu 3 và 5 ca D2, 6 và 6 ca runtime. Top đầu cứu 2 và 3 ca D2, 5 và 5 ca runtime. Không mất ca D2 nào so với B09 ON. Top đầu trên D2 runtime tăng Recall@5 từ 63,3% lên 80,0%. Theo 4 nguồn (8/8/7/7), số hit thay đổi từ 7/6/2/4 sang 8/7/4/5. D2 gốc từ 7/7/4/5 sang 8/7/5/5. Chưa có tập xác nhận độc lập khác họ nguồn. Các biến thể nhãn dùng lại cùng văn bản.

Tại @8 OFF → ON, RRF giữ 28 → 28 ở D2 và 25 → 25 runtime. Top đầu giảm 28 → 26 và 25 → 24. Đây là chi phí khi cho Graph cạnh tranh các vị trí cuối. Cosine thuần tăng mạnh D2 nhưng mất 7 hit D1 @5 và 6 hit D1 @8. Không chọn cosine thuần.

### Độ trễ nóng, ms p50 / p95, Graph ON

| Phương án | D2 tổng | D2 runtime tổng | D2 runtime search |
|---|---|---|---|
| B09 | 0,25 / 5,50 | 0,25 / 0,29 | 0,25 / 0,29 |
| Cosine | 52,08 / 60,33 | 57,21 / 307,17 | 0,49 / 1,11 |
| B + RRF | 52,88 / 61,32 | 57,51 / 308,20 | 0,71 / 1,74 |
| B + Top đầu | 52,81 / 61,29 | 57,49 / 308,63 | 0,70 / 1,78 |

Encode D2 51,59 / 59,85 và runtime 56,61 / 306,02. Cosine gồm lọc ngày và xếp hạng 0,34 / 0,58 và 0,35 / 0,79. Ngay cả khi loại encode, search Top đầu trên OTHER ép toàn bộ có p95 25,04 ms. Thời gian dao động theo tải CPU. Có chạy test trong một phần lượt đo. Không phương án C nào đạt p95 toàn luồng 20 ms.

Cache 1.085.440 byte, ma trận 768 KiB, dựng 86,06 giây sau khi nạp model. Đợt benchmark nạp model kèm kiểm hash 7,08 giây và cache 33,82 ms. Đỉnh tiến trình chung 1.633 MiB. Luật dài nhất 551 token, 9/192 vượt 256 và 2/192 vượt 512. D2 runtime tối đa 200 token. Không fallback, không phí API. Chỉ V2 được đo, cần dựng và đánh giá lại khi thay kho. Có thể quay lui bằng cách chạy candidate_fast trực tiếp, không cần model hoặc SQLite.

## C01 · Đích bị mất ở đâu?

SDD-03 cho phép thử embedding khi M8 D2 chưa đạt. B09 ở đây là bước retrieval của candidate_fast, dùng phân đoạn runtime khi ghi D2 runtime. Mốc tham chiếu 27/30. Không chạy lại phần sinh cảnh báo hai vai.

| Tập /30 | @5 OFF → ON | @8 OFF → ON | @15 OFF | @20 OFF | @50 OFF |
|---|---|---|---|---|---|
| D2 | 23 → 23 | 24 → 23 | 25 | 25 | 26 |
| D2 runtime | 19 → 19 | 20 → 19 | 23 | 23 | 24 |

Chỉ mở rộng giới hạn trả về để chẩn đoán. Giữ nguyên hai danh sách tối đa 15 phiếu dương trong RRF của B. Vì vậy @50 đo độ phủ của chính B, có thể có ít hơn 50 ID. Với N2 chỉ tính điểm dương.

- Cả 7 ca trượt D2 ON đều trượt runtime. Trong 7 ca này có 1 ca Graph loại từ hạng 6, 2 ca xếp hạng 15 và 21, 4 ca ngoài danh sách rộng. Trong 4 ca sau có 2 ca vẫn tìm thấy bằng BM25 tiêu đề Top 50.
- 4 ca mất thêm khi đổi phân đoạn đều thay đổi đoạn đầu vào. 2 ca đổi cả nhãn. Ba đích ở hạng 9, 11, 14 và một đích ngoài Top 50. Chưa thể quy toàn bộ nguyên nhân cho mất ngữ cảnh.
- Tính trên 11 ca trượt runtime, không có đích thiếu hoặc hết hiệu lực. Không nhãn dự đoán nào cho điểm dương trực tiếp tới đích ở 11 ca. Đây là tín hiệu kiểm tra ánh xạ, chưa chứng minh classifier sai. Sáu ca ngoài Top 50 B, trong đó 2 ca cũng ngoài Top 50 BM25 tiêu đề. Chưa có nhãn độc lập xác nhận lỗi diễn đạt hoặc phụ thuộc. ID và các cờ chẩn đoán theo ca chỉ nằm trong B09.json nội bộ.

## C02 và C03 · Cấu hình cố định

Một model AITeamVN/Vietnamese_Embedding v1 ONNX CPU 6 luồng. CLS 1024 chiều, không prefix. Ghép tên văn bản, điều, khoản, điểm nếu có vào nội dung chỉ mục. Không đổi nội dung trả về. Luật theo lô 4, truy vấn đã mask theo lô 1 để đo độ trễ từng đoạn. Không cắt token. Dùng ngày A10 12/11/2026 cho D1 và D2, 08/12/2026 cho Dev50 và X-25. Chọn phiên bản hiệu lực gồm cả hai ngày biên trước khi xếp hạng. Hòa điểm theo ID tăng.

SQLite lưu từng BLOB float32 little-endian chuẩn L2. Khóa gồm cấu hình chứa phiên bản kho và model, ID, phiên bản căn cứ. Kiểm tra SHA-256 nguồn, văn bản chỉ mục, BLOB và ba file model. Chỉ thay file sau khi đọc kiểm tra thành công. Khi nạp hoặc truy vấn lỗi, dùng nguyên B09 và ghi mã lỗi. Không ghi truy vấn hoặc vector hợp đồng. Lỗi kho nguồn vẫn dừng runner.

C02 đo cosine thuần để chẩn đoán. C03 chỉ có hai phương án so với B09. Mỗi nhánh lấy tối đa 8 ID. RRF dùng phiếu 1/(60+hạng), chỉ nhận điểm dương, nhân 61/2 như B. Top đầu cố định 3 seed của B rồi lấy các ID còn lại theo cùng RRF. Cả hai đưa tối đa 8 ID vào Graph, giữ 2 backup. Không điều chỉnh tham số theo kết quả.

## Tái lập

Cần đầu vào nội bộ của [B](MILESTONE_B.md). Chạy từ gốc dự án. Chỉ bước lấy model và cài phụ thuộc cần mạng.

```powershell
conda activate legal_ai
python -m pip install -e ".[dev,retrieval-c]"
$rev = "dea33aa1ab339f38d66ae0a40e6c40e0a9249568"
$dir = "runtime/ait-$rev"
New-Item -ItemType Directory -Force $dir
foreach ($file in "model.onnx","model.onnx_data","tokenizer.json") {
    curl.exe -fLsS --retry 2 "https://huggingface.co/AITeamVN/Vietnamese_Embedding/resolve/$rev/onnx/$file" -o "$dir/$file"
}
python -B scripts/c01_dev.py
python -B scripts/c_build.py
python -B scripts/c_dev.py
```

Báo cáo chi tiết ở `reports/evaluation/retrieval/C_*`. Dùng summary theo từng nhóm, phần tử 0 OFF và 1 ON. Không cộng mẫu số giữa điều kiện lặp. Mỗi ca làm nóng một lần, đo ba lần. Các nhánh C dùng chung mẫu encode và cosine, tổng thời gian mỗi lượt là tổng các bước đo riêng. Search gồm cosine, lọc, gộp nếu có và Graph nếu bật. Ngân sách A10 tính cả encode.

## C04–C06 · Giới hạn

C04 tạm bỏ qua theo phạm vi một model. Chỉ 4/11 ca runtime trượt ON có đích trong Top 20 B trước Graph. C05 đối chiếu SDD §6, prompt risk_v1, risk_output_v2 và API frontend. FR-32 dùng related_clause_ids chung, UI hiển thị “Liên quan”. Cặp 6.2 và 7.3 chỉ nên liên kết khi điều kiện làm thêm chi phối khoản trả tương ứng. Hai điều khoản cùng phạm vi quy định hai mức trả loại trừ nhau là ví dụ mâu thuẫn. Thời gian nghỉ và địa chỉ nhận thông báo độc lập thì không liên kết. Không suy loại quan hệ từ ID. C06 chưa mở do chưa có yêu cầu phân loại quan hệ mới. Giữ M8 và M10.
