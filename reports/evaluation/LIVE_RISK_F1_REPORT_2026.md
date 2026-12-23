# Báo Cáo Chấm Điểm Risk Classification F1 Thực Chiến (Live LLM End-to-End)

- **Thời điểm chạy:** `2026-12-23T18:00:03`
- **Model LLM thật:** `live-gemini` (chạy qua HTTP API end-to-end trên backend `127.0.0.1:8138`)
- **Kho pháp lý:** `legal_corpus_2018_2026` (**53 văn bản · 7.576 điều khoản · 172 cạnh Data Graph**)

## 1. Bảng Tổng Hợp Risk Classification Precision / Recall / F1 (Chạy LLM Thật)

| Hạng mục đánh giá | Mẫu kiểm định | Precision | Recall | **F1-Score** | Chi tiết (TP/FP/FN/TN) |
|---|---|---:|---:|---:|---|
| **Phát hiện rủi ro tổng hợp (Binary Risk Detection)** | **32 đơn vị** (26 điều khoản đa thời kỳ + 6 ca đối chứng) | 89.47% | 94.44% | **91.89%** | TP=17, FP=2, FN=1, TN=12 |
| **Phát hiện rủi ro trên 3 HĐ đa thời kỳ (2019/2024/2026)** | 26 điều khoản (15 vi phạm / 11 hợp lệ) | 93.33% | 93.33% | **93.33%** | TP=14, FP=1, FN=1, TN=10 |
| **Phân loại đúng nhãn rủi ro (Exact Risk Label — Micro)** | 26 điều khoản (10 nhóm nhãn rủi ro) | 93.33% | 93.33% | **93.33%** | Macro-F1: **88.89%** · TP=14, FP=1, FN=1 |
| **Đối chứng cặp RISK vs CONTROL (PEN/PROB/TERM)** | 6 HĐ cặp (3 vi phạm / 3 hợp lệ đối chứng) | 75.00% | 100.00% | **85.71%** | TP=3, FP=1, FN=0, TN=2 |
| **Tỷ lệ căn cứ pháp lý xác thực (Citation Grounding)** | 15 thẻ rủi ro LLM sinh ra | — | — | **93.33%** | Rò rỉ luật sai thời kỳ: **0.00%** (0/15) |

## 2. Kiểm Chứng Đảo Chiều Pháp Lý Đa Thời Kỳ (2019 vs 2026 trên cùng 1 hợp đồng)

| Điều khoản trong `01_HDLD_2019_LichSu_BLLD2012.docx` | Tại mốc `15/06/2019` (BLLĐ 2012 + NĐ 157/2018) | Tại mốc `23/12/2026` (BLLĐ 2019 + NĐ 293/2025) | Kết quả |
|---|---|---|---|
| **Điều 2.2:** Thử việc 120 ngày (Giám đốc điều hành) | Kỳ vọng: **RISK** → Thực tế: **RISK** | Kỳ vọng: **CLEAN** (≤180 ngày) → Thực tế: **RISK** | **CHƯA ĐẠT** |
| **Điều 3.1:** Lương Vùng I = 4.300.000 đ/tháng | Kỳ vọng: **CLEAN** (>4,18tr) → Thực tế: **RISK** | Kỳ vọng: **RISK** (<5,31tr) → Thực tế: **RISK** | **CHƯA ĐẠT** |

## 3. Chi Tiết Từng Hợp Đồng

| Hợp đồng | Mốc tự nhận | Thời gian chạy | TP | FP | FN | TN |
|---|---|---:|---:|---:|---:|---:|
| `01_HDLD_2019_LichSu_BLLD2012.docx` | `2019-06-15` | 17.53s | 5 | 1 | 0 | 5 |
| `02_HDLD_2024_GiaoThoi_2024_2026.docx` | `2024-08-01` | 11.48s | 4 | 0 | 0 | 5 |
| `03_HDLD_2026_ChuyenBiet_NuocNgoai_TNCN.docx` | `2026-08-15` | 10.73s | 5 | 0 | 1 | 0 |

### Chi tiết cặp đối chứng (Paired RISK vs CONTROL)
| Mã ca | Kỳ vọng | Nhãn mục tiêu | Kết quả thực tế | Nhãn LLM trả về | Thời gian |
|---|---|---|---|---|---:|
| `PEN-01` | RISK | `PENALTY_DEDUCTION_DAMAGES` | **ĐẠT** | `PENALTY_DEDUCTION_DAMAGES` | 4.85s |
| `PEN-02` | CONTROL | `PENALTY_DEDUCTION_DAMAGES` | **ĐẠT** | `(không có rủi ro)` | 4.6s |
| `PROB-01` | RISK | `PROBATION` | **ĐẠT** | `PROBATION` | 4.64s |
| `PROB-02` | CONTROL | `PROBATION` | **ĐẠT** | `(không có rủi ro)` | 5.41s |
| `TERM-01` | RISK | `TERMINATION_GROUNDS_NOTICE` | **ĐẠT** | `TERMINATION_GROUNDS_NOTICE` | 12.15s |
| `TERM-02` | CONTROL | `TERMINATION_GROUNDS_NOTICE` | **LỆCH** | `TERMINATION_GROUNDS_NOTICE` | 7.63s |
