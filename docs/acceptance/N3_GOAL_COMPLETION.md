## Đánh giá N3-lite-D (mói nhất) so với mục tiêu

**D đã đạt mục tiêu chính về phân loại rủi ro trên Dev, nhưng chất lượng căn cứ pháp lý vẫn còn hạn chế.**

### 1. Kết quả thực tế trên Data23

| Chỉ số | Baseline N2 | D mới nhất | Mục tiêu | Đánh giá |
|---|---:|---:|---:|---|
| Macro-F1 actual | 65,75% | **85,03%** | ≥ 80% | ✅ Đạt |
| Micro-F1 actual | 67,63% | 85,64% | Cải thiện | ✅ Đạt |
| Macro-F1 NLĐ | 69,62% | 89,95% | ≥ 80%* | ✅ Đạt |
| Macro-F1 NSDLĐ | 61,88% | 78,55% | ≥ 80%* | 🟡 Thiếu 1,45 điểm |
| Precision | 68,63% | 90,91% | Cải thiện | ✅ Đạt |
| Recall | 66,67% | 80,95% | Cải thiện | ✅ Đạt |
| FN – Bỏ sót | 70 | 40 | Giảm | ✅ Giảm 42,86% |
| FP – Cảnh báo sai | 64 | 17 | Giảm | ✅ Giảm 73,44% |
| FNR | 33,33% | 19,05% | Giảm | ✅ Đạt |
| Macro-F1 supported | 62,15% | 50,28% | Cải thiện | ❌ Giảm 11,87 điểm |
| Micro-F1 supported | 64,77% | 59,75% | Cải thiện | ❌ Giảm 5,02 điểm |
| Thẻ có căn cứ | — | 98/176 (55,68%) | Tăng độ phủ | 🟡 Còn hạn chế |
| Citation hợp lệ | — | 108/108 | 100% | ✅ Đạt trên Dev |
| Phiên hoàn thành | 36/36 | 36/36 | 100% | ✅ Đạt |

* Ngưỡng 80% theo từng vai dùng để tham khảo. Mục tiêu chính thức áp dụng cho Macro-F1 tổng thể. Baseline dùng Qwen, D dùng Gemini.

### 2. Đối chiếu tiêu chí nghiệm thu

| Metric | Mục tiêu | Kết quả hiện tại | Trạng thái |
|---|---|---|---|
| M2 – Risk Classification | ≥ 80% | 85,03% Dev | ✅ Đạt Dev |
| M2b – Phân loại căn cứ | Chấm trên bộ ba khớp | Chưa đo | ⚪ |
| M3a – Citation validity | 100% | 100% Dev | ✅ Đạt Dev |
| M3b – Citation relevance | ≥ 85% | Chưa chấm độc lập | ⚪ |
| M5 – Phát hiện lỗi chèn | ≥ 90% | Chưa đo T2 | ⚪ |
| M8 – Retrieval Recall@5 | ≥ 90% | Chưa đo T2 | ⚪ |
| M9 – Chất lượng giải thích | ≥ 80% | Chưa chấm độc lập | ⚪ |

### 3. Kết luận báo cáo N2

- **Đạt:** Mục tiêu chính Macro-F1 ≥ 80%, vượt 5,03 điểm phần trăm. Giảm đáng kể bỏ sót và cảnh báo sai.
- **Chưa đạt kỳ vọng:** Phân loại phía NSDLĐ còn dưới 80%. Có 44,32% thẻ thiếu căn cứ, supported F1 thấp hơn baseline.
- **Chưa nghiệm thu:** Các chỉ số cần tập T1/T2 và người chấm độc lập.

**Đề xuất chốt N3 ĐÃ hoàn thành giai đoạn cải thiện trên Dev, lấy D làm phiên bản bàn giao cho N2 đánh giá độc lập.**