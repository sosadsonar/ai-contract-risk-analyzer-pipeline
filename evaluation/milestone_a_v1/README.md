# Milestone A · Khóa so sánh Dev ngày 20/12/2026

[Biên bản A10](lock.json) · [Nhãn Qwen cố định của Dev50](qwen_dev50.json) · [Mốc Dev50](../MILESTONE_A_BASELINE.md)

Cho phép bắt đầu B01 ngoại tuyến. Không thay retrieval mặc định. Không có kết quả Gemini, Gold nhãn D2 đã ký, tập xác nhận độc lập B08 hoặc nghiệm thu. Không mở Test. Các cặp số dưới đây là số trúng OFF → ON.

## GT02, GT06–07 và A07

Gói Tu_M8_Dev_20261220 khớp 95/95 checksum và có đủ 30 tệp bắt buộc. D1 có 183 nhãn học TF-IDF. D1 và D2 dẫn xuất cùng bốn cụm nguồn. Đã nối SHA cha/con, NFC, mask giữ độ dài, offset code point, 30 injection_id khác nhau theo 8/8/7/7, mỗi lỗi có hai reviewer_id khác nhau ghi VERIFIED. Tất cả đích có hiệu lực trong V2 ngày 12/11/2026. Giữ 14 dòng D1 và 60 dòng D2 cho lịch sử. Mỗi cặp D2 khớp mọi trường trừ ID dòng. Không suy vai từ hai bản sao.

| Tập và điều kiện | N | Top 5 | Top 8 |
|---|---:|---|---|
| D1 ranh giới chuẩn, TF-IDF | 14 | 4 → 5 | 4 → 8 |
| D1 ranh giới chuẩn, nhãn Gold | 14 | 4 → 5 | 4 → 8 |
| D1 phân đoạn runtime, TF-IDF | 14 | 4 → 5 | 4 → 8 |
| D2 ranh giới chuẩn, TF-IDF | 30 | 5 → 5 | 6 → 5 |
| D2 cùng đầu vào, N2 OTHER | 30 | 8 → 8 | 9 → 8 |
| D2 phân đoạn runtime, TF-IDF | 30 | 7 → 6 | 8 → 7 |

[Summary của N2](../../temp/Tu_M8_Dev_20261220/results_uupgnk9i/summary.json) khớp số đo lịch sử 14 → 15 trên 74 dòng, nhánh OTHER đạt 20 → 21. So riêng module N2 trên code hiện tại, tắt tùy chọn cho cùng hạng đích, bật other_parent_bm25 đổi danh sách ở đúng 3 lỗi D2. Cả ba từ ngoài Top 8 lên hạng 2 và không mất ca nào. Không đổi D1. Tệp nguồn và kết quả chi tiết chỉ dùng nội bộ.

### Phân biệt 250 ranh giới và 250 nhãn

[Hướng dẫn N2](../../temp/Tu_M8_Dev_20261220/00_READ_FIRST.md) ghi 236 đoạn candidate và 250 ranh giới đã phân xử. Bốn tệp gold_segmentation có 59 + 64 + 50 + 77 đoạn, chứa mã và offset. run.py chỉ xuất điểm và chi tiết M8. Gói không kèm bản xuất 250 nhãn của N2 hoặc hồ sơ Owner. [Bảng đề xuất cục bộ](../../reports/evaluation/retrieval/D2_proposals_04acc6e68e4647e7a8d467b44c5b578b/proposals.json) gồm 34 đoạn trùng khít nguồn D1, 1 đoạn nằm trong đơn vị nguồn và 215 dự đoán TF-IDF. Không tự chuyển phê duyệt. Cả 30 vị trí mới hoặc thay đổi đều phải dự đoán. Không dùng lại dự đoán làm oracle. Nếu cần Gold, xin riêng bản xuất nhãn và hồ sơ đã ký.

## A08 và A09

Dùng segmenter giống pipeline với plus lists và blank line paragraphs, lọc điều khoản đủ điều kiện phân loại. Ghép đoạn có số code point giao lớn nhất duy nhất với span D1 hoặc vùng chèn D2. Không ghép được tính trượt. Ghép được 14/14 và 30/30, trùng tuyệt đối ranh giới chuẩn lần lượt 0 và 21. Runtime tạo 223 và 253 đoạn. Đây là phép đo trên canonical đã có, chưa đánh giá extraction.

Dev50 dùng 50 vignette cố định, Qwen local chỉ phân loại văn bản đã che, 25 lượt theo cặp hai câu, nhiệt độ 0. Không đưa D1/D2 vào LLM. [Kết quả A08](../../reports/evaluation/retrieval/A08_0a82946fa0854be0aa8e36ba8f16c512.json) đạt 29 → 29 Top 5 và 30 → 30 Top 8. D015 từ 6 lên 5, D039 từ 4 xuống 8. So với nhãn AI ở ON, mất 10 ca và thêm 3. Cả 10 ca mất có điểm nhãn đích bằng 0. Tách biệt với Gemini và TF-IDF.

[Đối chiếu D1/D2](../../reports/evaluation/retrieval/A07_fc80e8f8ced34effbf660f6fdb5f3fd2.json) ghi hạng và hash từng cặp, không lưu câu. D2 ranh giới chuẩn có 25 lỗi trượt Top 5 ON, cả 25 có trọng số nhãn đích bằng 0, chỉ 3 thuộc OTHER. 24 lỗi đã ngoài Top 8 OFF, một lỗi rời Top 8 sau Graph. Chưa tách được lỗi classifier với thiếu mapping khi không có nhãn chuẩn D2.

[Exact5, bằng chứng N2 đã lưu](../fixtures/n2_exact5/diagnostics/README.md) dùng ngày 18/12 và kho khác. 2.2 mất sau sinh risk, 4.1 trượt do Graph hoặc mất sau sinh risk ở OFF. 6.2 thiếu ID trên V2 và trượt pool bản thử. 7.3 cần tách ưu tiên ID, 10.3 là đối chứng. Chưa nhận mã kiểm chứng bổ sung cho kết quả 5/5 mới hoặc pilot F1. Không suy lại hai chỉ số này hay 25/27 từ gói M8.

## A10 · Điều kiện vào B

Ưu tiên D2 duy nhất Top 5 ON, kiểm mọi ca mất, giữ X-25. Tách nhánh N2 OTHER, nhãn và Graph. Dùng seed 3, final 8, một hop, 70/30, cùng máy, 1 warmup và 3 lượt đo cho B. Ngân sách kỹ thuật tạm chọn p95 retrieval CPU tối đa 20 ms mỗi chế độ, không thêm lượt LLM hoặc chi phí API. A07 đo hạng, chưa đo ngân sách độ trễ. Không tính CI độc lập cho D1/D2 hoặc Dev50. Khi thay nguồn hoặc model, lập phiên bản khác.

Từ gốc repo sau khi kích hoạt legal_ai. Chỉ chạy lại Qwen khi cần thí nghiệm mới. Dùng nhãn đã khóa để so sánh B.

```powershell
$env:PYTHONPATH='backend;.'
python -B scripts/a07_dev.py
python -B scripts/d2_dev_proposals.py
python -m pytest tests/unit/test_milestone_a_close.py
# Tùy chọn, cần Ollama local
python -B scripts/a08_dev50.py
```

Runner A07 và tạo đề xuất cần gói nội bộ ở temp. Không sao chép restricted vào Git. Hồ sơ trong reports chỉ có trên máy chạy.
