# Clause Taxonomy — hồ sơ đóng băng MS-1 và chính sách đa nhãn (OI-10)

Owner: Người 1 (Clause AI). Đồng review: Người 2 (dữ liệu/guideline), Người 3 (risk taxonomy). Ngày: 25/10/2026.
Nguồn: `PROGRESS.md` tuần 2, SRS DEC-10 / OI-10, BRD §8.2 quy tắc 5–6. Tài liệu này **bổ sung** `CLAUSE_TAXONOMY.md` (con trỏ); không thay nó.

> **Cập nhật 08/12/2026:** N1 + N2 (`Ngô Hoàng Nhật`, N1 kiêm nhiệm N2 kế thừa bản công bố N2 `1084c4d` ngày 06/12/2026) đã đồng xác nhận chốt `§2` (quy đổi dataset ↔ M7 theo **greedy one-to-one `IoU ≥ 0.5`** khớp `OPEN_ISSUES_HANDLE_v4.md` §3.1.6) và cả 3 topic ở `§3` (kèm đối chiếu mẫu `HDLD004_C027`), đồng bộ vào `ai_pipeline/data/docs/annotation_guideline_oi10_draft.md` §14 (giữ nguyên `docs/annotation_guideline.md` theo hash đóng băng `current_freeze_2026-11-06`). `C1–C4b` đã khóa trong code (`v05`); `C5` đã kiểm toán là `NOT_MEASURABLE` trên gói D1 đã lưu (`0/138` lượt đầu `768` token + `40` clause thiếu raw body; `0/40` phục hồi ở `2048` token). `OI-10` **chưa đổi sang `CLOSED`** cho tới khi N3 ký đóng bảng `§4` và nhóm chốt xử lý `C5`. M7 bản `v05` không so trực tiếp với số đo `v04`.
>
> **Trạng thái:** §1 (đóng băng kỹ thuật) **đã có hiệu lực** — test khóa chạy trong CI. §2–§3 **có hồ sơ chính sách từ revision cũ; C6 của ứng viên hiện tại vẫn OPEN**, khớp quyết định kỹ thuật N3 tại `OPEN_ISSUES_HANDLE_v4.md` §3.1–§3.2; không đổi `LABEL_DEFINITIONS` (`TAXONOMY_VERSION` giữ nguyên `v05`). Còn chờ N3 ký đóng bảng `§4`.

## 1. Phần đã đóng băng

### 1.1 Nội dung bị khóa

| Hạng mục | Giá trị khóa |
|---|---|
| Taxonomy nguồn của data (`taxonomy_version` trong `clause_output_v3`) | `clause_taxonomy_v03` |
| Revision định nghĩa dùng trong prompt (`clause_prompt_version`) | `v05` (13/11/2026, OI-10 C2: thêm ràng buộc `OTHER` đứng riêng; v04 trước đó) |
| Số nhãn mỗi clause | 1 đến 3, nhãn đầu là nhãn chính, không trùng, `OTHER` chỉ đứng một mình (`validate_labels`) |
| 12 nhãn | `JOB_INFO`, `CONTRACT_TERM`, `COMPENSATION_BENEFITS`, `WORKING_TIME`, `LEAVE`, `INSURANCE_SAFETY`, `WORKING_CONDITIONS`, `TRAINING`, `EMPLOYEE_OBLIGATIONS_DISCIPLINE`, `EMPLOYER_RIGHTS_OBLIGATIONS`, `TERMINATION`, `OTHER` |
| Fingerprint (sha256: dòng version + min/max, rồi từng `nhãn\|định nghĩa` theo thứ tự) | `a1e8a4de0af1d056307a3e84e81289d68b371185e5e8fa5fe3dc2aef314b8051` |

Khóa bằng `tests/unit/test_clause_taxonomy_freeze.py` (cùng kiểu với `test_risk_taxonomy_freeze.py` của N3). Hai test cũ `tests/unit/test_clause_taxonomy.py`, `tests/test_data_lead_review.py` vẫn giữ.

### 1.2 Không đổi (đã đối chiếu)

- 12 nhãn của `taxonomy.py` = 12 nhãn data repo `v06-rc1` (đối chiếu 20/10/2026).
- Enum nhãn trong `ai_pipeline/schemas/clause_output_v3.json` có test đối chiếu với `taxonomy.py` (DEC-20).
- Clause taxonomy **tách biệt** risk taxonomy (`risk_taxonomy_v01`, N3); hai bên không dùng chung nhãn.

### 1.3 Cách đổi sau MS-1 (hiếm, có chủ đích)

1. Sửa `backend/app/clause/taxonomy.py`, tăng `TAXONOMY_VERSION` (đổi chữ định nghĩa) hoặc `DATA_TAXONOMY_VERSION` (đổi từ vựng/semantics nguồn — phải có bản data tương ứng của N2).
2. Sửa hằng `FROZEN_*` trong test khóa; cập nhật bảng §1.1 ở đây; ghi lý do vào `PROGRESS.md` §9.
3. Review bắt buộc N1 + N2 + N3. Báo N2 trước nếu đã có gold gán theo bản cũ (không đổi tên/xóa nhãn khi còn dữ liệu annotate).
4. Mọi số đo M7 lấy trước đó không còn so sánh được — ghi rõ trong báo cáo.

## 2. Chính sách đa nhãn (OI-10) — [N1 + N2 đã xác nhận, khớp `OPEN_ISSUES_HANDLE_v4` §3.1]

**Quy tắc cho người gán nhãn và cho prompt (một nguồn: guideline ↔ `taxonomy.py` ↔ prompt):**

1. **Mặc định 1 nhãn.** Chỉ thêm nhãn phụ khi clause có ít nhất một ý trọn vẹn (một câu hoặc một mệnh đề có chủ đề riêng) thuộc nhãn khác. Nhắc thoáng qua một từ khóa không đủ.
2. Tối đa 3 nhãn. Nhãn đầu = nhãn chính = chủ đề chiếm nhiều nội dung nhất; khi hòa, lấy chủ đề xuất hiện đầu clause. Không trùng nhãn.
3. `OTHER` chỉ dùng một mình (nếu có nhãn cụ thể thì không thêm `OTHER`). **Code đã ép từ `v05`** (OI-10 C1, `validate_labels` raise → adapter chuyển `AI_OUTPUT_INVALID` → retry). C5: đo tỷ lệ output bị từ chối vì quy tắc này trên D1; nếu > 2% số clause thì nhóm quyết định riêng có chuẩn hóa tất định ở adapter hay không.
4. Clause chỉ gồm tiêu đề (ví dụ `Điều 5. Tiền lương` khi các khoản con là clause riêng — TDD §11.2) gán theo chủ đề của tiêu đề, không bỏ trống. Hệ thống không có "nhãn rỗng".
5. Phân loại **không nhận role** (INV-05); nhãn không phụ thuộc NLĐ/NSDLĐ.

**Quy đổi dataset single-label ↔ dự đoán đa nhãn (cho harness M7, C-18 — N1 + N2 đã xác nhận 08/12/2026):**

- Dataset `clauses_v06.csv` có một dòng cho một nhãn và không phải partition của `canonical_text` (xem `DATA_PLAN.md` §4). Trên D1 (`HDLD001–004`), chỉ dùng 174 dòng `EXACT` làm Gold span chuẩn; 9 dòng `CONTEXT` (span không khớp nguyên văn) **không** dùng để chấm span chính thức.
- Khi span dự đoán khác Gold, ghép **một-một tham lam (greedy one-to-one) với `IoU ≥ 0.5`** theo `OPEN_ISSUES_HANDLE_v4.md` §3.1 quy tắc 6 (`ai_pipeline/evaluation/metrics/alignment.py`, `clause_classification.py`, `clause_span_scoring.py`): xếp các cặp ứng viên theo `IoU` giảm dần, tie-break lần lượt `gold_start` tăng dần → `predicted_start` tăng dần → chỉ số gốc (`gold_idx`, `pred_idx`). Mỗi span Gold và mỗi span dự đoán chỉ ghép tối đa một lần (bỏ đề xuất nháp 25/10 lấy hợp nhãn của mọi span giao nhau; containment chỉ dùng để chẩn đoán).
- M7 (BRD §8.3) chấm trên các cặp sau ghép: nhãn dự đoán khớp nhãn Gold của cặp = `TP`; nhãn dự đoán thừa (kể cả trên span dự đoán không ghép được) = `FP`; nhãn Gold bị thiếu hoặc span Gold không ghép được = `FN`. Macro-F1 tính trên các nhãn có `support ≥ 5` (mặc định).
- Báo kèm chỉ số chẩn đoán "nhãn chính đúng" (`primary_label == pred.labels[0]`) và số nhãn trung bình mỗi clause dự đoán, **không** thay M7.
- Gold T1/T2 gán trực tiếp theo quy tắc §2 (1–3 nhãn, có nhãn chính), không dùng quy đổi lịch sử v06.

## 3. Ba topic chưa có nhãn riêng — [N1 + N2 đã xác nhận 08/12/2026; Topic 1 khớp N3 `OPEN_ISSUES_HANDLE_v4` §3.2]

12 nhãn đã đóng băng nên **không thêm nhãn**. Ba quy tắc dưới đây đã được N1 + N2 đồng xác nhận và ghi vào `ai_pipeline/data/docs/annotation_guideline_oi10_draft.md` §14.3 mà **không** cần sửa `LABEL_DEFINITIONS` (`TAXONOMY_VERSION` giữ `v05`). Không dùng nhãn Clause để suy ra mức rủi ro pháp lý (risk taxonomy của N3 là nơi quyết định rủi ro).

| Topic | Quy tắc đã chốt (N1 + N2) | Căn cứ & đối chiếu |
|---|---|---|
| Bảo mật thông tin, không cạnh tranh, sở hữu trí tuệ của NLĐ (nhãn `CONFIDENTIALITY_IP` v1 đã mất) | Nhãn chính `EMPLOYEE_OBLIGATIONS_DISCIPLINE`; thêm `TERMINATION` làm nhãn phụ **chỉ khi** clause tự nêu hậu quả/điều kiện sau chấm dứt hợp đồng | **N1, N2, N3 đã xác nhận nội dung.** Khớp `RISK_TAXONOMY_v0.1.md` (`POST_EMPLOYMENT_RESTRICTION` → `EMPLOYEE_OBLIGATIONS_DISCIPLINE`, N3 xác nhận tại `OPEN_ISSUES_HANDLE_v4.md` §3.2; N2 công bố tại `annotation_guideline_oi10_draft.md` §14.3). Giữ một bộ nhãn thống nhất, không tách ngầm trong guideline. |
| Giải quyết tranh chấp / luật áp dụng (`DISPUTE_RESOLUTION` v1 đã mất) | Gán `OTHER` (đứng một mình) khi nội dung chính là cơ chế giải quyết tranh chấp hoặc luật áp dụng; nếu khiếu nại/dẫn chiếu luật chỉ là phần phụ của một quyền/nghĩa vụ đã có nhãn cụ thể thì giữ nhãn cụ thể đó (không ghép `OTHER`) | **Chính sách kế thừa; xác nhận trên revision ứng viên còn chờ.** Khớp `annotation_guideline_oi10_draft.md` §14.3; đã đối chiếu các điều khoản thi hành/dẫn chiếu chung trên D1 (`HDLD003_C057`, `HDLD004_C042` → `OTHER`). |
| Quyền được bồi thường của NLĐ | Xét trọng tâm trước, chủ thể sau: nghĩa vụ NSDLĐ phải bồi thường rõ chủ thể ("NSDLĐ phải bồi thường…") → `EMPLOYER_RIGHTS_OBLIGATIONS`; quyền chung của NLĐ chưa rõ chủ thể nghĩa vụ NSDLĐ → `OTHER` kèm `notes`; nếu trọng tâm là chế độ tài chính hoặc hậu quả trực tiếp khi chấm dứt thì áp ranh giới `COMPENSATION_BENEFITS` / `TERMINATION` hiện có | **Chính sách kế thừa; xác nhận trên revision ứng viên còn chờ.** Đã đối chiếu mẫu `HDLD004_C027` (`clauses_v06.csv`: `"- Về bồi thường thiệt hại theo thỏa thuận trong hợp đồng lao động: …"`, `OTHER`, `OFFSET_CONTEXT`) khớp quy tắc chủ thể; ca nguồn chưa rõ giữ `NEEDS_REVIEW`. |

## 4. Sign-off

| Người | Việc xác nhận | Trạng thái |
|---|---|---|
| N1 | §1 đóng băng kỹ thuật + §2 chính sách đa nhãn (greedy `IoU ≥ 0.5`) + §3 ba topic | **Đã có xác nhận policy ở revision cũ; chưa ghi nhận xác nhận trên pin tích hợp này** (`Ngô Hoàng Nhật`) |
| N2 | §2 quy đổi dataset ↔ M7 (greedy `IoU ≥ 0.5`); §3 ba topic (đã kiểm `HDLD004_C027`); đồng bộ `annotation_guideline_oi10_draft.md` §14 | **Chưa ghi nhận xác nhận của Đức Anh trên ứng viên này.** Bản hướng dẫn N2 `1084c4d` giữ làm bằng chứng lịch sử; câu N1 kiêm nhiệm N2 ở upstream không thay xác nhận của người dùng |
| N3 | §3 topic bảo mật/không cạnh tranh khớp risk taxonomy & ký đóng freeze chung `OI-10` | **Đã chốt kỹ thuật tại `OPEN_ISSUES_HANDLE_v4.md` §3.2 (13/11/2026); chờ N3 ký đóng bảng §4** |

> N2 local integration 08/12: giữ nguyên nội dung chính sách, không tạo chữ ký. Xác nhận §4 phải trỏ cùng INTEGRATION_PIN.json; C6 mở độc lập với C5.
