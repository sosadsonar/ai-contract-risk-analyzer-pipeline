# PR48 — The commits

## 1. `added baseline tests for M8 and M10 scoring`

- `tests/unit/test_offline_scoring_baselines.py`

## 2. `fixed privacy gate and added tests for PII leakage`

- `scripts/run_ms3_offline_harness.py`
- `tests/unit/test_offline_privacy_gate.py`

## 3. `ensure signed receipt integrity; added tests for source integrity`

- `backend/app/legal/corpus_review.py`
- `scripts/prepare_x25_corpus_review.py` (phần F05)
- `tests/unit/test_prepare_x25_corpus_review.py` (bổ sung nguồn tổng hợp cho test trên DRAFT)
- `tests/unit/test_x25_source_integrity.py`

Dùng [bản vá 03](pr48-03.patch) cho nhánh PR48 tại `c0efe40`. Bản này tự tạo nguồn kiểm thử và không cần fixture F01. Loader gốc đã gọi `validate_review_bundle`.

~~**Riêng khi tích hợp với nhánh có PR47** cần giữ thay đổi F05 trong `backend/app/legal/corpus_loader.py` và `tests/unit/test_legal_corpus_v2_release.py` vì loader sau merge có validator riêng. Test trên working copy dùng fixture của F01 và kiểm tra cả nguồn APPROVED.~~

## 4. `separated M10 handoff reproduction from independent evaluation; added tests`

- `ai_pipeline/evaluation/m10_d3_runner.py`
- `scripts/run_m10_d3_evaluation.py`
- `scripts/run_ms3_offline_harness.py` (phần M10 sau F04)
- `tests/unit/test_m10_d3_evaluation.py`
- `reports/evaluation/d3_m10_ms3_2026-12-08.json`

## 5. `validated X-25 retrieval receipts and replayed corpus checks`

- `scripts/prepare_x25_corpus_review.py` (phần audit retrieval sau commit 3)
- `scripts/x25_retrieval.py`
- `scripts/x25_retrieval_cases.json`
- `tests/unit/test_x25_retrieval.py`

Các yêu cầu top 8 là tiêu chí hồi quy Dev, không dùng làm Gold M8.

## 6. `scored all paired M8 cases and checked retrieval coverage`

- `scripts/m8_dev_references.json`
- `scripts/m8_paired_dev.py`
- `scripts/run_ms3_offline_harness.py`
- `tests/unit/test_m8_paired_dev.py`

Các nhãn tham chiếu Dev đã được đối chiếu với nội dung corpus, chưa được reviewer độc lập phê duyệt. Khi Graph fallback, báo cáo không công bố điểm Graph On.

## 7. `made offline gates fail on missing evidence and separated acceptance status`

- `scripts/ms3_gate_policy.py`
- `scripts/run_ms3_offline_harness.py`
- `tests/unit/test_ms3_gate_policy.py`

## 8. `refreshed the T7 offline report for the PR48 draft corpus`

- `reports/evaluation/ms3_t7_offline_harness_2026-12-08.json`

Report ở commit này được chạy từ bản sao PR48 với corpus DRAFT. Working copy sau merge có report APPROVED riêng.

## Kiểm thử độc lập

Agent giữ bộ test xác nhận 478/478 trường hợp synthetic đạt, sau khi test những sửa đổi.

| Phần | Ca đạt | Phạm vi |
|---|---:|---|
| F02 | 48 | Đếm kết quả M10 |
| F03 | 50 | Chấm paired retrieval |
| F04 | 100 | Kết quả masking tổng hợp |
| F05 | 50 | Đối chiếu digest với register tổng hợp |
| F06 | 30 | Kiểm tra receipt và replay giả lập |
| F07 | 200 | Tổng hợp trạng thái gate |

Blind test không đánh giá chất lượng detector, retriever thực, đường gửi provider, quy trình ký đầy đủ hay Gold nghiệp vụ. T1/T2 nằm ngoài phạm vi.
