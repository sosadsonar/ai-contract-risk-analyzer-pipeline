# Clause Taxonomy — hồ sơ đóng băng MS-1 và chính sách đa nhãn (OI-10)

Owner: Người 1 (Clause AI). Đồng review: Người 2 (dữ liệu/guideline), Người 3 (risk taxonomy). Ngày: 25/10/2026.
Nguồn: `PROGRESS.md` tuần 2, SRS DEC-10 / OI-10, BRD §8.2 quy tắc 5–6. Tài liệu này **bổ sung** `CLAUSE_TAXONOMY.md` (con trỏ); không thay nó.

> **Đối chiếu N2 ngày 07/12/2026.** C1–C4b đã có trong Pipeline v05. N2 đã công bố guideline §14 trên Data tại commit 1084c4d. N3 đã xác nhận nội dung bảo mật/không cạnh tranh tại quyết định OI-10 §3.2.
>
> **Trạng thái:** §1 tiếp tục là phiên bản kỹ thuật đã khóa. C5 chưa đo. N1 đã xác nhận trên 61ea97a và nêu sáu gap ở §6. C6 còn mở do cần đồng bộ/kiểm các chỗ lệch; C5 là mốc đo riêng, không phải điều kiện tiên quyết nội tại của C6. OI-10 chỉ CLOSED khi đủ C1–C6.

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

## 2. Chính sách đa nhãn (OI-10)

**Quy tắc cho người gán nhãn và cho prompt (một nguồn: guideline ↔ `taxonomy.py` ↔ prompt):**

1. **Mặc định 1 nhãn.** Chỉ thêm nhãn phụ khi clause có ít nhất một ý trọn vẹn (một câu hoặc một mệnh đề có chủ đề riêng) thuộc nhãn khác. Nhắc thoáng qua một từ khóa không đủ.
2. Tối đa 3 nhãn. Nhãn đầu = nhãn chính = chủ đề chiếm nhiều nội dung nhất; khi hòa, lấy chủ đề xuất hiện đầu clause. Không trùng nhãn.
3. `OTHER` chỉ dùng một mình (nếu có nhãn cụ thể thì không thêm `OTHER`). **Code đã ép từ `v05`** (OI-10 C1, `validate_labels` raise → adapter chuyển `AI_OUTPUT_INVALID` → retry). C5: đo tỷ lệ output bị từ chối vì quy tắc này trên D1; nếu > 2% số clause thì nhóm quyết định riêng có chuẩn hóa tất định ở adapter hay không.
4. Chỉ gán nhãn theo chủ đề của tiêu đề nếu clause qua eligibility và được gửi vào bước Clause. Tiêu đề độc lập bị loại theo eligibility nằm ngoài mẫu số C5.
5. Phân loại **không nhận role** (INV-05); nhãn không phụ thuộc NLĐ/NSDLĐ.

### 2.1. Dữ liệu lịch sử và M7

- `clauses_v06.csv` có một nhãn mỗi dòng, không phải partition của canonical.
  D1 ghim HDLD001–004 có 183 dòng nhãn, trong đó chín dòng `CONTEXT` không dùng
  làm Gold exact để chấm nhãn theo span. Không đọc toàn bộ CSV hỗn hợp như D1.
- Khi span dự đoán khác Gold, dùng greedy one-to-one với IoU ≥ 0,5 theo quyết định
  hiện hành: xếp cặp theo IoU giảm dần, rồi `gold_start` tăng dần,
  `predicted_start` tăng dần, cuối cùng original indices. Mỗi span chỉ ghép một lần.
- Chấm các cặp (clause, label) sau alignment: nhãn thừa là FP, nhãn thiếu là FN;
  báo Macro-F1 M7 theo ngưỡng support của cấu hình (mặc định ≥ 5 mẫu Gold/nhãn),
  kèm nhãn dưới ngưỡng. Độ đúng nhãn chính và số nhãn trung bình/clause là chẩn đoán.
- Mỗi dòng Gold được ghép tối đa một lần. Hai dòng Gold cùng span sẽ cạnh tranh cho cùng một dự đoán. Các nhãn đúng trên dòng Gold thứ hai vẫn có thể thành FP/FN. Xem biên nhận kiểm span để biết phạm vi D1 đã kiểm.
- Bỏ đề xuất cũ lấy hợp tất cả nhãn của các span giao nhau làm M7. Containment
  chỉ là chẩn đoán; không dùng để thay điểm chính thức.
- Giữ nguyên báo cáo cũ với phương pháp, nguồn và prompt của lần đo. M7 D1
  0,4999 dùng 198 dự đoán cũ với prompt v04; không gắn điểm này cho v05/#43.
  Không biến v06 thành Gold đa nhãn đã adjudicate hoặc sửa Gold để hợp dự đoán.

## 3. Ba topic theo guideline Data §14.3

Bảo mật/không cạnh tranh/SHTT của NLĐ dùng `EMPLOYEE_OBLIGATIONS_DISCIPLINE`. Chỉ thêm `TERMINATION` nếu clause tự nêu hậu quả hoặc điều kiện sau chấm dứt. N3 xác nhận nội dung tại OPEN_ISSUES_HANDLE_v4 §3.2.

Nguyên văn hai quy tắc trong hồ sơ quyết định N2:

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

**Ghi chú triển khai annotation mới, bổ sung ngày 05/12.** Với hai ý trọn vẹn, tách khi mỗi đoạn đủ nghĩa và có offset hợp lệ. Nếu không tách được, giữ nhãn cụ thể phù hợp cho đơn vị hiện có, ghi notes về ý tranh chấp và giữ NEEDS_REVIEW khi còn mơ hồ. Điều khoản gộp tranh chấp với thi hành hoặc số bản vẫn là OTHER nếu toàn bộ nội dung không có nhãn cụ thể phù hợp.

Xét trọng tâm trước, chủ thể sau. Ví dụ tổng hợp: điều khoản quy định hậu quả trực tiếp của việc chấm dứt, có khoản bồi thường do NSDLĐ trả, dùng TERMINATION nếu hậu quả chấm dứt là trọng tâm. Một nghĩa vụ bồi thường chung mà NSDLĐ được xác định rõ dùng EMPLOYER_RIGHTS_OBLIGATIONS. Hai định nghĩa EMPLOYER_RIGHTS_OBLIGATIONS và OTHER có phần giao nhau về bồi thường, nên cần chủ thể, ngữ cảnh và notes. Ví dụ là minh họa, chưa có xác minh Gold exact cho tranh chấp hoặc nhánh bồi thường chung OTHER.

Guideline cũ từng yêu cầu phối hợp N3 cho bồi thường. OPEN_ISSUES_HANDLE_v4 §3.2 giao N2 xác nhận hai topic này. N3 vẫn có vai trò ghi nhận freeze chung. Giữ một bộ nhãn thống nhất cho bảo mật, không tạo nhóm ngầm. Prompt v05 có quy tắc OTHER chung, còn hai ví dụ và hướng dẫn chi tiết nằm trong guideline. Gold tiếp tục theo policy đã được xác nhận trước đó cho đến khi có ghi nhận chung.

## 4. Sign-off

| Người | Nội dung có căn cứ | Ghi nhận cùng revision |
|---|---|---|
| N1 Nhật | Đã review policy tại Data #25; xác nhận trên revision 61ea97a: v05, OTHER đứng riêng, alignment và FP/FN M7 khớp code. | Đã nhận phản hồi N1; còn sáu gap kỹ thuật/docs ở §6. Không coi là phê duyệt mọi revision sau hoặc đóng OI-10. |
| N2 | §2 M7 và §3 hai topic đã chốt trong guideline Data §14. | N2 đã đối chiếu guideline; còn xử lý các gap code/docs. C5 được theo dõi riêng. |
| N3 Tú | Đã xác nhận policy §3.1 và topic bảo mật §3.2 trong OPEN_ISSUES_HANDLE_v4. Tú nhắc lại qua Zalo ngày 07/12/2026 rằng N2 cập nhật docs theo quyết định này. | N2 ghi nhận đối chiếu nội dung theo phản hồi Tú; không chờ Tú quyết định lại topic hay làm lại WP2/Risk. Không suy thành phê duyệt mọi thay đổi kỹ thuật sau này. |

## 5. Điều kiện ghi nhận C6

Guideline ghim Data commit 1084c4df6cbe2bf397993060d5e04ab7cac397c6, blob 6fb42ddaacc5bbd7845cfd269cc32ae09ffedf79. Bản freeze được dựng từ Pipeline main 1494b8267f6658895ddc3cdfbd8d4348f7af1612, blob 75f55a83cd79d00dc72e98d38f903627d583e785.

C5 chưa đo. Ghi riêng số Clause đã kiểm và số có OTHER đi kèm nhãn khác trước validator ở lần đầu và retry. Ghim phiên, SHA canonical, batch/Clause ID và phiên bản chạy. Nếu đủ bằng chứng và tỷ lệ lần đầu vượt 2%, ghi quyết định riêng về xử lý adapter. N3 đã có căn cứ xác nhận policy như §4; N2 cập nhật hồ sơ này để ghi nhận, không yêu cầu N3 chốt lại nội dung đã quyết định. Theo OPEN_ISSUES_HANDLE_v4 §3.4, C6 gồm guideline và ghi nhận freeze, tách với phép đo C5. Đã nhận phản hồi N1 trên 61ea97a và ghi nhận N3 như §4; C6 chưa được đóng vì các gap kỹ thuật/docs ở §6 cần xử lý. C5 vẫn là NOT_MEASURED; OI-10 chưa CLOSED. Phản hồi N3 không phải phê duyệt kỹ thuật cho các bản Dev khác.

## 6. Phản hồi N1 trên 61ea97a và các gap còn mở — 07/12/2026

Nguồn: phản hồi Nhật qua Zalo do N2 tiếp nhận. Xác nhận có phạm vi trên revision `61ea97a255ac813604013985cf1631fc2b3e8e86`, không phải phê duyệt code/guideline của mọi bản Dev sau này. N2 đã đối chiếu sáu điểm với đúng code revision đó.

| Gap | Trạng thái / xử lý |
|---|---|
| §2 quy tắc 4 và prompt nói phân loại heading; eligibility loại heading thuần | OPEN: cần đồng bộ docs/prompt với eligibility, không coi fallback OTHER là model prediction |
| Điều N có nội dung quy phạm cùng dòng bị loại theo prefix | OPEN: tái hiện câu Điều 9 về bồi thường đào tạo; sửa riêng, kiểm Clause/Risk bằng stub, không thay offset/Gold |
| Chẩn đoán nhãn chính đúng/số nhãn trung bình chưa có scorer | OPEN: định nghĩa mẫu số và bổ sung scorer offline riêng; không thay M7 lịch sử |
| Gold đa nhãn và ghép span chưa trong cùng scorer | OPEN: có hai thành phần riêng nhưng chưa kết hợp; cần fixture TP/FP/FN/tie-break riêng |
| Topic §3 chưa đầy đủ trong prompt; model chưa nhận ngữ cảnh Điều/Mục | OPEN: cần context đã mask và policy đồng bộ, không gửi canonical/raw hợp đồng |
| TF-IDF có thể tạo OTHER + WORKING_CONDITIONS | OPEN trên 61ea97a/main; PR #41 có guard, cần đối chiếu/reuse thay vì viết lại hoặc tự merge |

Chưa chạy model hoặc tính lại D1/D2. Xác nhận N1 đã được ghi nhận, không yêu cầu Nhật quyết định lại policy. Việc khép các gap vẫn cần bằng chứng code/docs/test tương ứng.
