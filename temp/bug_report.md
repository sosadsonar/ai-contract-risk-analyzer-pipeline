### Review PR #48 — Request changes

**Kết quả kiểm thử**
Có 7 findings cần xử lý trước khi approve.

---

**F01 — X-25 không tương thích với corpus sau merge**

`scripts/prepare_x25_corpus_review.py:92–93`

Audit hardcode trạng thái `DRAFT`, trong khi `data/legal_corpus_v2_draft/manifest.yaml` trên nhánh đích đã là `APPROVED`.

Chạy `python scripts/prepare_x25_corpus_review.py --audit` thu được:

```json
{
  "release_status": "APPROVED",
  "release_status_is_draft": false,
  "fail_closed_without_allow_draft": false,
  "all_technical_checks_passed": false
}
```

Hai test fail tương ứng:

```text
FAILED test_audit_corpus_v2_draft_passes_all_technical_checks
FAILED test_ms3_offline_harness_passes_all_offline_gates_without_submodule
```

→ Tách structural audit khỏi release-state validation, hỗ trợ cả DRAFT/APPROVED theo đúng invariant từng trạng thái và regenerate report.

**F02 — M10 có nguy cơ circular evaluation**

`ai_pipeline/evaluation/m10_d3_runner.py:58–70`

Runner sử dụng `PAIR_OUTPUT.json → predictions[].contradictory` làm nhãn tham chiếu. Kiểm tra trực tiếp tập document có `related_clause_ids` trong `PREDICTIONS.json` với tập positive của `PAIR_OUTPUT.json`:

| Role | Graph Off | Graph On | Graph On trùng tập positive |
|---|---:|---:|---|
| EMPLOYEE | 0 | 10 | 10/10 |
| EMPLOYER | 0 | 10 | 10/10 |

`RESULT.json` cũng ghi nhận `without_pair_same_risk_calls = [0,0]` cho cả bốn tổ hợp. Handoff không chứa Gold độc lập.

→ Kết quả hiện xác nhận khả năng reproduce số liệu handoff, chưa đủ chứng minh M10 recall trên ground truth độc lập. Cần sử dụng independent labels hoặc đánh dấu rõ `proxy_labels`, `acceptance_eligible: false`. Bootstrap CI không giải quyết được bias này.

**F03 — M8 chỉ chấm 2/5 retrieval cases**

`scripts/run_ms3_offline_harness.py:221–233`

`expected_gold` không khớp `RECEIPT.json`. Ba case `DISCIPLINE`, `DAMAGE`, `WAGE_CONTROL` bị bỏ qua bởi `if not gold_cid: continue`.

→ Đồng bộ gold mapping, fail khi thiếu case, assert đủ 5 case ID và chạy lại evaluation.

**F04 — Privacy INV-01 có thể false positive**

`scripts/run_ms3_offline_harness.py:347–348, 407`

Gate chỉ kiểm tra độ dài và số điện thoại, trong khi `pii_removed` kiểm tra cả email, SĐT và CCCD.

Đã mock masker chỉ che SĐT, giữ nguyên email/CCCD và cô lập lỗi X-25 ở F01. Output thực tế:

```json
{
  "length_preserved": true,
  "pii_removed": false,
  "spans_detected": 1,
  "all_offline_gates_green": true
}
```

→ Dùng chung kết quả `pii_removed` cho report và gate. Bổ sung negative test cho từng loại PII bị bỏ sót. Finding này thuộc harness, chưa kết luận masker production bị lỗi.

**F05 — `--verify-signed` chấp nhận SHA-256 placeholder**

`scripts/prepare_x25_corpus_review.py:139–148`

7/9 document chưa có trong `OFFICIAL_SOURCES_KNOWN`, được sinh `source_sha256 = "0" * 64`. Validator hiện chỉ kiểm tra định dạng digest.

`test_distinct_signed_bundle_in_tmp_path_passes_validation` **PASSED** dù chỉ cập nhật approval và reviewer, vẫn giữ nguyên checksum placeholder.

→ Cho phép placeholder khi emit template nhưng từ chối khi verify signed. Bổ sung negative test với hai reviewer hợp lệ và checksum chưa xác minh.

**F06 — X-25 chưa thực sự kiểm định 5/5 retrieval queries**

`scripts/prepare_x25_corpus_review.py:84–89`

`retrieval_all_clean` chỉ đọc `missing` và `graph_fallback` từ receipt, không kiểm tra đủ case, uniqueness hoặc chạy lại retrieval. Theo logic hiện tại, input `{"retrieval_checks":[{}]}` vẫn trả `True` vì cả hai `.get()` đều trả `None`.

→ Validate schema, đủ 5 unique case ID và replay retrieval trên corpus hiện tại. Có thể dùng chung fixture với M8.

**F07 — `all_offline_gates_green` chưa phản ánh đầy đủ kết quả**

`scripts/run_ms3_offline_harness.py:339–355`

Kiểm tra trực tiếp biểu thức gate cho thấy:

- Thiếu OI-03 report vẫn pass do `oi03_report is None or ...`.
- M2/M2b, M6 framework, M7, M9 correct rate và M10 false alarm rate không tham gia quyết định gate.
- M2 đang tự so sánh gold với chính nó: `evaluate_risk_classification(m2_gold, m2_gold)`, nên chỉ kiểm tra scorer trên dữ liệu tự đối chiếu.

→ Phân biệt rõ required gate, scorer smoke test và pending acceptance theo đặc tả. Các gate bắt buộc phải fail-closed khi thiếu evidence. Giữ M6 human acceptance ở trạng thái pending như hiện tại.

---

**Đề nghị trước khi approve:** xử lý 7 findings trên, bổ sung negative tests tương ứng, chạy lại toàn bộ test liên quan và regenerate report từ working copy sau merge. Đặc biệt cần phân biệt rõ **offline scorer verification, handoff reproduction và acceptance evidence** để tránh diễn giải quá mức kết quả cổng T7.