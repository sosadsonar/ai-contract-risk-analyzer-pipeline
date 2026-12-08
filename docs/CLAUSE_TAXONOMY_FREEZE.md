# Clause Taxonomy — hồ sơ đóng băng MS-1 và chính sách đa nhãn (OI-10)

Owner: Người 1 (Clause AI). Đồng review: Người 2 (dữ liệu/guideline), Người 3 (risk taxonomy). Ngày: 25/10/2026.
Nguồn: `PROGRESS.md` tuần 2, SRS DEC-10 / OI-10, BRD §8.2 quy tắc 5–6. Tài liệu này **bổ sung** `CLAUSE_TAXONOMY.md` (con trỏ); không thay nó.

> **Đối chiếu cục bộ 04/12/2026:** C1–C4b đã có trong code v05 theo hồ sơ kỹ thuật. N3 đã xác nhận policy và topic bảo mật tại `OPEN_ISSUES_HANDLE_v4` §3. N2 đã xác nhận M7/guideline và hai topic còn lại theo chỉ đạo người dùng. Bản này đồng bộ tài liệu, không đổi code, prompt, fingerprint hoặc Gold.
>
> **OI-10 chưa CLOSED:** C5 thiếu biên nhận đếm clause trước validator; bảng §4 phân biệt xác nhận nội dung đã có với ghi nhận cuối của các vai trò. Không tạo chữ ký đóng OI-10 khi C1–C6 chưa đủ. M7 v04 lịch sử không gắn lại cho v05.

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

## 2. Chính sách đa nhãn (OI-10) — đối chiếu v05

**Quy tắc cho người gán nhãn và cho prompt (một nguồn: guideline ↔ `taxonomy.py` ↔ prompt):**

1. **Mặc định 1 nhãn.** Chỉ thêm nhãn phụ khi clause có ít nhất một ý trọn vẹn (một câu hoặc một mệnh đề có chủ đề riêng) thuộc nhãn khác. Nhắc thoáng qua một từ khóa không đủ.
2. Tối đa 3 nhãn. Nhãn đầu = nhãn chính = chủ đề chiếm nhiều nội dung nhất; khi hòa, lấy chủ đề xuất hiện đầu clause. Không trùng nhãn.
3. `OTHER` chỉ dùng một mình (nếu có nhãn cụ thể thì không thêm `OTHER`). **Code đã ép từ `v05`** (OI-10 C1, `validate_labels` raise → adapter chuyển `AI_OUTPUT_INVALID` → retry). C5: đo tỷ lệ output bị từ chối vì quy tắc này trên D1; nếu > 2% số clause thì nhóm quyết định riêng có chuẩn hóa tất định ở adapter hay không.
4. Clause chỉ gồm tiêu đề (ví dụ `Điều 5. Tiền lương` khi các khoản con là clause riêng — TDD §11.2) gán theo chủ đề của tiêu đề, không bỏ trống. Hệ thống không có "nhãn rỗng".
5. Phân loại **không nhận role** (INV-05); nhãn không phụ thuộc NLĐ/NSDLĐ.

**Quy đổi dữ liệu và M7 — N2 đã xác nhận trong phạm vi guideline:**

- D1 v06 ghim HDLD001–004 có 183 dòng nhãn, gồm 174 EXACT và chín CONTEXT. Dataset không phải partition canonical; không biến nhãn lịch sử thành Gold segmentation hoặc tự adjudicate đa nhãn.
- Chỉ dùng Gold span hợp lệ để chấm; CONTEXT không dùng như exact. Khi span khác nhau, ghép greedy one-to-one IoU ≥0,5: IoU giảm dần, gold_start tăng dần, predicted_start tăng dần, cuối cùng original indices. Mỗi span ghép tối đa một lần, theo OPEN_ISSUES_HANDLE_v4 §3.1 và implementation hiện hành.
- Nhãn thừa = FP, nhãn thiếu = FN; M7 Macro-F1 theo ngưỡng support cấu hình (mặc định ≥5). Báo nhãn dưới ngưỡng; nhãn chính đúng và số nhãn trung bình là chẩn đoán.
- Không lấy hợp nhãn mọi span giao nhau hoặc containment để thay M7 chính thức. Không tính lại báo cáo lịch sử trong lượt tài liệu này.
- Gold, split và quy trình held-out giữ nguyên; không mở T1/T2. Bản nháp hướng dẫn OI-10 đã đồng bộ trên `main` của repo Data qua [PR #33](https://github.com/24021368-DucAnh/ai-contract-risk-analyzer/pull/33). Guideline lịch sử vẫn giữ nguyên.

## 3. Ba topic — trạng thái xác nhận theo bằng chứng

Giữ nguyên 12 nhãn và các định nghĩa code. Không suy rủi ro pháp lý từ nhãn Clause.

**Bảo mật/không cạnh tranh/SHTT của NLĐ:** chính `EMPLOYEE_OBLIGATIONS_DISCIPLINE`; thêm `TERMINATION` chỉ khi clause tự nêu hậu quả/điều kiện sau chấm dứt. N3 đã xác nhận tại `OPEN_ISSUES_HANDLE_v4` §3.2. Không yêu cầu xác nhận lại nội dung này.

**Hai topic N2 đã xác nhận cục bộ ngày 04/12/2026:** nguyên văn quyết định đã trình và áp dụng theo chỉ đạo người dùng:

**1. Giải quyết tranh chấp / luật áp dụng**

Gán `OTHER` đứng riêng khi nội dung chính là cơ chế giải quyết tranh chấp hoặc luật áp dụng. Không thêm nhãn mới.

Nếu nội dung chính là một quyền/nghĩa vụ đã có nhãn cụ thể, còn khiếu nại hoặc dẫn chiếu pháp luật chỉ là phần phụ, dùng nhãn cụ thể đó. Không gán theo từ khóa và không ghép `OTHER` với nhãn khác.

**2. Quyền được bồi thường của NLĐ**

Gán theo nội dung chính và chủ thể được xác định từ câu hoặc ngữ cảnh Điều/Mục trực tiếp:

- NSDLĐ có nghĩa vụ bồi thường cho NLĐ → `EMPLOYER_RIGHTS_OBLIGATIONS`.
- Quyền chung của NLĐ được bồi thường, chưa rõ nghĩa vụ NSDLĐ và không có nhãn cụ thể phù hợp → `OTHER`, kèm notes.
- Nếu trọng tâm là chế độ tài chính hoặc hậu quả chấm dứt, áp dụng ranh giới `COMPENSATION_BENEFITS` hoặc `TERMINATION` hiện có.
- Không suy thêm chủ thể khi nguồn chưa rõ; ca chưa rõ giữ `NEEDS_REVIEW`.

Giữ nguyên 12 nhãn, định nghĩa code/prompt và Gold lịch sử. Đây là quyết định annotation Clause, không xác nhận rủi ro hay tính hợp pháp của điều khoản.

Căn cứ: taxonomy v03 §4.3/4.5/4.6, code v05, đề xuất N1 và đối chiếu 12 dòng D1. HDLD004_C041 hỗ trợ ranh giới nghĩa vụ NSDLĐ; HDLD003_C033 là ca chế độ tài chính. HDLD004_C027 chỉ là mẫu chung còn chỗ trống, offset CONTEXT, không dùng làm Gold exact.

## 4. Ghi nhận theo vai trò và phần còn thiếu

| Vai trò | Phạm vi đã có căn cứ | Ghi nhận còn thiếu |
|---|---|---|
| N1 Nhật | Đề xuất kỹ thuật và đa nhãn trong hồ sơ gốc; v05 đã triển khai | Chưa có ghi nhận chấp nhận bản hồ sơ/guideline thống nhất cập nhật 04/12. Không yêu cầu đề xuất lại bộ nhãn |
| N2 Đức Anh | Đã xác nhận phạm vi annotation, M7 và hai topic trong [guideline Data](https://github.com/24021368-DucAnh/ai-contract-risk-analyzer/blob/main/docs/annotation_guideline_oi10_draft.md) | Ghi nhận đóng OI-10 còn chờ C5 và xác nhận chung |
| N3 Tú | Đã xác nhận policy §3.1 và topic bảo mật §3.2 của OPEN_ISSUES_HANDLE_v4 | Bảng freeze thống nhất chưa có ghi nhận cuối; không xem đây là thiếu quyết định topic bảo mật hoặc yêu cầu review lại WP2/Risk |

C5 còn thiếu: đúng nguồn canonical/hash, clause thực sự đủ điều kiện gửi vào model, tổng số clause kiểm và số vi phạm OTHER đi kèm nhãn khác theo từng tài liệu/stream và lần đầu/retry. Báo cáo tổng hợp #43 không đủ. N2 có scorer và mẫu receipt; không tự điền số 0.

Khi C5 có số, ghi nhận cuối N1/N2/N3 trên đúng revision tài liệu theo C6. Nếu tỷ lệ đầy đủ lần đầu vượt 2%, nhóm quyết định riêng có chuẩn hóa adapter hay không.

Changelog 2026-12-04: sửa phần overlap-union M7 lỗi thời; ghi xác nhận nội dung N2/N3 đã có và phân tách ghi nhận cuối còn thiếu. Giữ §1/fingerprint/code/Gold; không đóng OI-10, không tạo chữ ký hoặc số C5.
