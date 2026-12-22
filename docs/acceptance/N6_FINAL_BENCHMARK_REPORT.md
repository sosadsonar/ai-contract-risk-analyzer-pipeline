# Báo cáo Tổng hợp Số liệu Thống nhất — Nhóm 6 (ACRA17)

> **Nguồn dữ liệu máy đọc:** `evaluation/nhom6/candidate380/summary.json` (tổng hợp tự động từ kết quả đo thực tế, không chứa văn bản hợp đồng thô, PII hay Gold).

## 1. Thống nhất cấu hình & phiên bản (không trộn số liệu giữa các cấu hình)

| Hạng mục | Bản Demo Gemini (`Start-380.ps1`) | Bản dự phòng Offline (`Qwen 4B`) | Ghi chú |
|---|---|---|---|
| **Tách điều khoản (D2 F1)** | **`rules_v1.5` — `90,66%`** | `rules_v1.12_dev` — `92,49%` | Cả 2 đều vượt chuẩn `≥ 85%`; **không** gán `92,49%` cho bản demo Gemini. |
| **Kho luật** | `candidate380` (380 mục, 9 văn bản) | `376` (376 mục) / `372` gốc | Hiệu lực đến 28/02/2027. |
| **Model LLM** | `google/gemini-3-flash-preview` | `qwen3.5:4b` (Ollama) | `TEMPERATURE=0`, hỗ trợ xuất DOCX & PDF (~156 KB). |

## 2. Lộ trình cải thiện trên Data23 Dev (18 DOCX, 36 phiên, 21 nhãn)

| Mốc phát triển | Retrieval Top-8 | Risk Macro-F1 | Supported Macro-F1 | Đề xuất sửa (`SUPPORTED`) |
|---|---:|---:|---:|---:|
| 1. Nền 372 gốc + Qwen 4B local | 59,05% (124/210) | 65,92% | — | ~0,6% |
| 2. Gemini D + 192/372 (PR #71) | 46,67% | 85,03% | 50,28% | — |
| 3. Gemini D + Mapping 376 (`2132d61`) | 79,05% (166/210) | 90,16% | 72,43% | — |
| **4. Bản chốt Demo (`candidate380` + Followup 21 nhãn + `draft_templates`, 36/36)** | **84,76% (178/210)** | **97,52%** | **95,68%** | **89,8% (184/205)** |

### Chi tiết theo vai trò (Bản chốt 36/36)

| Vai trò | Actual Macro-F1 | Actual Micro-F1 (TP/FP/FN) | Supported Macro-F1 | Supported Micro-F1 (TP/FP/FN) |
|---|---:|---|---:|---|
| Tổng 2 vai | **97.52%** | 97.21% (209/11/1) | **95.68%** | 95.51% (202/11/8) |
| Người lao động | **98.47%** | 98.13% (105/4/0) | **96.35%** | 96.19% (101/4/4) |
| Người sử dụng lao động | **96.71%** | 96.30% (104/7/1) | **95.13%** | 94.84% (101/7/4) |

## 3. Kiểm chứng độc lập ngoài Data23 Dev (`Unseen Holdout v1` — 6 HĐ mới: 4 DOCX + 2 PDF, 12 phiên thật)

- **Actual & Supported Micro-F1:** **98.55%** (`TP=34, FP=1, FN=0`, Precision `97.14%`, Recall `100.00%`).
- **Tỷ lệ thẻ có căn cứ (`SUPPORTED`):** **100.0%** (`34/34`).
- **Đề xuất sửa trên hợp đồng mới:** **88,2%** (`30/34`).
- **An toàn & Vận hành:** `0` rò rỉ PII, `12/12` xuất DOCX thành công, `12/12` xóa phiên trả `410 Gone`.

## 4. Chấm mù AI-as-a-Judge (40 mẫu phân tầng trên bản 380: Gemini 3 Flash vs GPT-4.1)

- **Core (nhận định + căn cứ):** đồng thuận **97.5%** (`39/40`), **Gwet's AC1 = 0.9744** (Cohen's κ = `0.4937`).
- **Complete (nhận định + căn cứ + đề xuất sửa):** đồng thuận **95.0%** (`38/40`), **Cohen's κ = 0.7538**, **Gwet's AC1 = 0.9444**.
- **Đề xuất sửa gây hại:** **0/40** trên cả hai giám khảo.

## 5. Hiện trạng Tập Test khóa T1 / T2

- Đã có báo cáo baseline cục bộ tại `reports/evaluation/t1_t2_equivalent_gate_eval_2026-11-06/acceptance_readout.md` (PII High-sensitivity recall `3/3 = 100%`, Standard `18/18 = 100%`, Preserve `62/63 = 98,41%`, M3a `100%` valid citation, M4 `100%` exact quote trên T2).
- Chưa có runner chấm LLM Risk `M2` chính thức cho `candidate380` trên T1/T2 (T1 risk Gold chỉ có 3 nhãn dương trong 747 điều khoản và yêu cầu đóng băng đồng thuận toàn nhóm trước khi mở chạy 1 lần).

## 6. Bảng F1 chi tiết 21 nhãn trên Data23 Dev (36/36)

| Nhãn rủi ro | Actual F1 | Supported F1 |
|---|---:|---:|
| `BONUS_BENEFITS` | 100.00% | 100.00% |
| `CONTRACT_FORM_RULES` | 100.00% | 100.00% |
| `CONTRACT_TERM_TYPE` | 100.00% | 88.89% |
| `DEPOSIT_DOCUMENT_HELD` | 100.00% | 100.00% |
| `DISCIPLINE_OBLIGATION` | 80.00% | 80.00% |
| `DISCRIMINATION_PROTECTED_GROUPS` | 94.74% | 94.74% |
| `OSH_OBLIGATION` | 100.00% | 100.00% |
| `PAYMENT_TIMING_METHOD` | 100.00% | 88.89% |
| `PENALTY_DEDUCTION_DAMAGES` | 100.00% | 100.00% |
| `PERSONAL_DATA_PRIVACY` | 100.00% | 100.00% |
| `POST_EMPLOYMENT_RESTRICTION` | 100.00% | 94.74% |
| `PROBATION` | 100.00% | 88.89% |
| `REST_AND_LEAVE` | 100.00% | 100.00% |
| `SOCIAL_INSURANCE` | 100.00% | 100.00% |
| `TERMINATION_GROUNDS_NOTICE` | 100.00% | 100.00% |
| `TERMINATION_SETTLEMENT` | 90.91% | 90.91% |
| `TRAINING_COMMITMENT` | 100.00% | 100.00% |
| `UNILATERAL_CHANGE` | 100.00% | 100.00% |
| `WAGE_AMOUNT_COMPONENTS` | 86.96% | 86.96% |
| `WAIVER_RIGHTS_DISPUTE` | 95.24% | 95.24% |
| `WORKING_HOURS_OVERTIME` | 100.00% | 100.00% |
