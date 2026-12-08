# Guideline N2 — bản review cùng pin

Nguồn Data `99f7e29141294ae3391754aa122518dfec81e0b9:docs/annotation_guideline_oi10_draft.md`, SHA-256 `6531a23eaabe42a858a09883cc32362c7afed95efdd0591cca8126bd454236fa`. Bản dẫn xuất giữ chính sách, bỏ trích đoạn D1 và ghi đúng xác nhận còn chờ. Không thay bản guideline/Gold gốc.

**Annotation Guideline v1.0 — hướng dẫn Clause Dev & OI-10, cập nhật 08/12/2026**
#### Trạng thái và phiên bản taxonomy
§1–13 mô tả dữ liệu lịch sử một nhãn mỗi dòng. §14 là hướng dẫn OI-10 / Clause `v05` đã được **có hồ sơ chính sách ở revision nguồn; xác nhận chung của ứng viên còn chờ** (trên nền bản công bố N2 ngày 06/12/2026). Taxonomy dữ liệu là `clause_taxonomy_v03`; revision prompt/validator là `v05`. Bản `docs/annotation_guideline.md` gốc được giữ nguyên byte-for-byte theo biên nhận đóng băng `data/releases/current_freeze_2026-11-06/manifest.json`.

#### 1. Mục đích
Tài liệu này quy định cách segment, chuẩn hóa tối thiểu, gán clause_type, review và QC dữ liệu hợp đồng lao động cho project AI Contract Risk Analyzer.
Guideline này phải được dùng thống nhất cho mọi contract mới từ HDLD005 trở đi và khi review lại dữ liệu cũ.
#### 2. Đầu vào và đầu ra
##### 2.1 Đầu vào
File hợp đồng gốc trong: **data/raw/contracts/**
##### 2.2 Đầu ra
Các clause đã annotate trong: **data/processed/clauses_vXX.csv**
Schema clause chuẩn:
clause_id, contract_id, section_title, clause_text, clause_type, annotation_status, notes
Từ snapshot v04, có thêm `start_offset,end_offset` ở cuối mỗi row. Chỉ điền
khi đoạn trong raw text khớp `clause_text` sau chuẩn hóa khoảng trắng; xem
`docs/dataset_schema.md`. Clause được tách hoặc lặp ngữ cảnh mà không có
đoạn nguồn liên tục phải để trống offset và ghi `OFFSET_UNVERIFIED`.
Snapshot v05 có thêm `offset_quality`: các row này dùng span `CONTEXT` của
cụm từ nguồn liên quan và ghi `OFFSET_CONTEXT`; chỉ `EXACT` dùng cho đánh giá
span chuẩn. Xem `docs/HIGHLIGHT_HANDOFF.md` khi đưa dữ liệu cho frontend.
3. Quy trình annotation chuẩn
1. Đọc toàn bộ file gốc trước khi tách clause.
2. Xác định phần hành chính cần bỏ.
3. Xác định cấu trúc Điều/Mục.
4. Segment nội dung thành các semantic clause.
5. Gán clause_type theo taxonomy hiện hành.
6. Ghi notes cho các case đặc biệt.
7. Review toàn bộ contract.
8. Chạy QC cấu trúc và duplicate.
9. Chỉ sau QC mới append vào dataset processed mới.
**Không annotate từng dòng một cách máy móc trước khi hiểu cấu trúc toàn hợp đồng.**
#### 4. Quy tắc inclusion / exclusion
##### 4.1. Nội dung được annotate
Annotate nội dung có ý nghĩa pháp lý/nghĩa vụ/quyền/lợi ích liên quan đến quan hệ lao động, ví dụ:
- công việc, vị trí, địa điểm;
- thời hạn hợp đồng;
- lương, phụ cấp, thưởng;
- thời giờ làm việc;
- nghỉ;
- bảo hiểm/an toàn;
- điều kiện làm việc;
- đào tạo;
- nghĩa vụ/kỷ luật;
- quyền/nghĩa vụ NSDLĐ;
- chấm dứt;
- điều khoản thi hành/sửa đổi.
##### 4.2. Nội dung không annotate
Không đưa vào clause dataset:
- quốc hiệu, tiêu ngữ;
- tên biểu mẫu;
- phần căn cứ pháp lý/preamble nếu không tạo quyền/nghĩa vụ trực tiếp giữa các bên;
- tên, ngày sinh, CCCD, địa chỉ, điện thoại, email;
- thông tin tài khoản;
- chữ ký;
- tên người làm chứng;
- dòng chỉ chứa dấu chấm/chỗ trống;
- heading không có nội dung;
- hướng dẫn điền mẫu/footnote dành cho người soạn, nếu không phải nội dung hợp đồng.
#### 5. Quy tắc segmentation
**Rule S1** — Một clause = một ý nghĩa chính
- Một sample nên mang một semantic topic chính.
- Nếu một câu/bullet chứa nhiều topic độc lập và các topic thuộc các clause_type khác nhau, ưu tiên split.

**Rule S2** — Không mặc định một Điều = một clause
- Một Điều có thể tạo ra nhiều clauses, kể cả nhiều clause_type.

**Rule S3** — Bullet độc lập có thể tách riêng
- _Ví dụ_ trong cùng Điều về tiền lương:
    - mức lương;
    - phụ cấp;
    - hình thức trả lương;
    - kỳ hạn trả lương;

có thể là các clauses độc lập dù cùng label COMPENSATION_BENEFITS.

**Rule S4** — Clause sau split phải đứng độc lập
- Không tạo fragment không đủ ngữ cảnh như:
    - trang bị bảo hộ lao động;
    - và có hiệu lực từ ngày...

- Nếu split làm mất chủ ngữ/vị ngữ/ngữ cảnh chung, được phép lặp lại phần ngữ cảnh tối thiểu từ chính câu nguồn để sample có thể đứng độc lập.

_Ví dụ_:
Nguồn:
- Về bố trí chỗ ăn, ở; trang bị bảo hộ lao động; bồi thường thiệt hại theo thỏa thuận trong hợp đồng lao động: ...

Có thể tách thành:
- Về bố trí chỗ ăn, ở theo thỏa thuận trong hợp đồng lao động: ...
- Về trang bị bảo hộ lao động theo thỏa thuận trong hợp đồng lao động: ...
- Về bồi thường thiệt hại theo thỏa thuận trong hợp đồng lao động: ...

Mọi trường hợp lặp ngữ cảnh phải ghi rõ trong notes.

**Rule S5** — Không paraphrase
- Không được tự viết lại ý nghĩa theo cách khác.

Chỉ cho phép:
- nối các dòng bị ngắt do formatting;
- chuẩn hóa xuống dòng thành một chuỗi;
- lặp ngữ cảnh tối thiểu khi split theo Rule S4.

Không được bổ sung nghĩa mới mà nguồn không có.

**Rule S6** — Heading lưu ở section_title
_Ví dụ_:
- section_title = Điều 4
- nội dung bên dưới mới nằm trong clause_text.
#### 6. Quy tắc gán label
Taxonomy hiện hành gồm 12 class:
- JOB_INFO
- CONTRACT_TERM
- COMPENSATION_BENEFITS
- WORKING_TIME
- LEAVE
- INSURANCE_SAFETY
- WORKING_CONDITIONS
- TRAINING
- EMPLOYEE_OBLIGATIONS_DISCIPLINE
- EMPLOYER_RIGHTS_OBLIGATIONS
- TERMINATION
- OTHER

Chi tiết định nghĩa xem [clause_taxonomy](clause_taxonomy_v03.md).
#### 7. Quy tắc cho các class dễ nhầm
##### 7.1. WORKING_TIME vs LEAVE
WORKING_TIME:
- giờ làm;
- lịch làm/ca làm;
- làm thêm;
- thời gian nghỉ trong ngày/giữa ca.

LEAVE:
- nghỉ hàng tuần;
- nghỉ phép năm;
- nghỉ lễ/Tết;
- nghỉ bù;
- các loại ngày nghỉ khác.

##### 7.2. WORKING_CONDITIONS vs INSURANCE_SAFETY
WORKING_CONDITIONS:
- công cụ;
- thiết bị;
- phương tiện;
- chỗ ăn/ở;
- điều kiện vật chất phục vụ công việc.

INSURANCE_SAFETY:
- BHXH/BHYT/BHTN;
- mức đóng bảo hiểm;
- an toàn/vệ sinh lao động;
- bảo hộ lao động;
- phòng ngừa rủi ro an toàn khi đây là topic chính.
##### 7.3. COMPENSATION_BENEFITS vs EMPLOYER_RIGHTS_OBLIGATIONS
COMPENSATION_BENEFITS (khi clause định nghĩa bản thân quyền lợi tài chính), e.g:
- mức lương;
- phụ cấp;
- thưởng;
- hình thức/kỳ hạn trả lương;
- chế độ nâng lương;
- trợ cấp/quyền lợi.

EMPLOYER_RIGHTS_OBLIGATIONS (khi clause chủ yếu phát biểu nghĩa vụ của NSDLĐ phải thực hiện/đảm bảo/thanh toán các quyền lợi đã thỏa thuận)
##### 7.4. EMPLOYER_RIGHTS_OBLIGATIONS vs TERMINATION
Dùng EMPLOYER_RIGHTS_OBLIGATIONS nếu chấm dứt chỉ là một phần trong danh sách quyền quản lý tổng quát.
Dùng TERMINATION khi trọng tâm trực tiếp là:
- căn cứ chấm dứt;
- quyền đơn phương chấm dứt;
- điều kiện;
- sa thải/chấm dứt;
- thời hạn báo trước;
- nghĩa vụ/quyền lợi phát sinh do chấm dứt.

##### 7.5. Bồi thường thiệt hại
|Example Case|Class|
|-|-|
|NLĐ phải bồi thường/chịu trách nhiệm vật chất| EMPLOYEE_OBLIGATIONS_DISCIPLINE|
|NSDLĐ có quyền yêu cầu bồi thường|EMPLOYER_RIGHTS_OBLIGATIONS|
|NSDLĐ phải bồi thường cho NLĐ|EMPLOYER_RIGHTS_OBLIGATIONS|
|Quyền chung của NLĐ được bồi thường nhưng không có class chuyên biệt phù hợp|OTHER, đồng thời ghi notes|

#### 8. Clause ID
Định dạng mặc định: ```<contract_id>_C<3 chữ số>```
_Ví dụ_:
HDLD005_C001

ID phải:
- unique toàn dataset;
- tăng theo thứ tự xuất hiện trong contract;
- không tái sử dụng ID đã xóa.
Nếu phải split một clause của dataset đã phát hành mà renumber gây ảnh hưởng lớn, có thể dùng hậu tố chữ cái như HDLD003_C018A.
#### 9. Annotation status
Cho phép:
- REVIEWED
- NEEDS_REVIEW

REVIEWED khi:
- segmentation rõ;
- label rõ theo taxonomy;
- text đã đối chiếu nguồn;
- không còn tranh luận đáng kể.

NEEDS_REVIEW khi:
- clause có nhiều topic khó tách;
- ranh giới class chưa rõ;
- text nguồn bị lỗi/thiếu;
- cần đối chiếu thêm guideline/taxonomy.

Không được ép case chưa rõ thành REVIEWED chỉ để đạt 0 pending.
#### 10. Quy tắc notes
notes để trống với case thông thường.
Bắt buộc ghi notes khi:
- lặp ngữ cảnh sau split;
- clause là hard case;
- label dựa trên rule phân biệt dễ nhầm;
- nguồn dẫn chiếu nội quy/tài liệu ngoài;
- source text có lỗi nhưng vẫn giữ nguyên;
- có nguy cơ risk/evaluation đặc biệt;
- quyết định annotation khác trực giác nhưng cần giữ consistency.
#### 11. Duplicate và data leakage
##### 11.1. Không tự động xóa duplicate
- Exact duplicate/near-duplicate vẫn có thể có giá trị để phản ánh các mẫu hợp đồng thực tế.
- Không xóa chỉ vì text giống nhau nếu chưa có quyết định dataset-level.
##### 11.2. Bắt buộc dùng similarity_group
[contracts_metadata.csv](../data/contracts_metadata.csv) lưu similarity_group.
Ví dụ hiện tại:
- HDLD001, HDLD002 → SIM_A
- HDLD005, HDLD006 → SIM_D
##### 11.3. Không split theo clause ngẫu nhiên
Khi tạo train/dev/test:
- không random toàn bộ clause rồi chia;
- phải group theo similarity_group;
- mọi contract trong cùng similarity_group phải nằm cùng một split.

Mục tiêu: tránh một câu/template xuất hiện ở train và gần như y hệt ở test, làm F1 bị inflate.
#### 12. QC checklist trước khi merge dataset
Mỗi batch mới phải đạt:
- [ ] đúng schema của version (v01–v03: 7 cột; v04: 9 cột; v05–v06: 10 cột);
- [ ] không duplicate clause_id;
- [ ] không thiếu contract_id;
- [ ] không thiếu section_title;
- [ ] không có clause_text rỗng;
- [ ] clause_type nằm trong taxonomy;
- [ ] annotation_status hợp lệ;
- [ ] ID theo đúng thứ tự;
- [ ] clause đã đối chiếu file raw;
- [ ] multi-topic đã xử lý đúng;
- [ ] fragment đã được làm standalone nếu cần;
- [ ] notes đủ cho case đặc biệt;
- [ ] contracts_metadata.csv đã cập nhật;
- [ ] data_sources.md đã cập nhật nếu có source/contract mới;
- [ ] đã kiểm tra exact duplicate/near-duplicate;
- [ ] đã gán similarity_group.
#### 13. Quy trình version
Không sửa ngược dataset version đã coi là archived.
Ví dụ:
- clauses_v01.csv → archived
- clauses_v02.csv → archived
- clauses_v03.csv → archived
- clauses_v04.csv → archived
- clauses_v05.csv → archived
- clauses_v06.csv → current
Khi append một batch contract mới đã QC xong, tạo version processed mới (v04, v05, ...), sau đó cập nhật metadata/docs tương ứng.

#### 14. Đối chiếu OI-10 với Pipeline hiện hành
**Ứng viên N2 cục bộ:** giữ chính sách §14.1–§14.3 từ nguồn. C5 lần đầu chưa đầy đủ; C6 OPEN và cần N1/N2/N3 xác nhận cùng pin. Không ký thay Đức Anh; chốt riêng C6 độc lập với C5.

##### 14.1. Số nhãn và nhãn chính
Theo `OPEN_ISSUES_HANDLE_v4` §3.1 và prompt hiện hành:
- Mặc định một nhãn; chỉ thêm nhãn phụ cho một câu/mệnh đề trọn vẹn có chủ đề
  độc lập. Nhắc thoáng một từ khóa không đủ.
- Từ một đến ba nhãn thuộc taxonomy, không trùng. Nhãn đầu là nhãn chính theo
  chủ đề chiếm nhiều nội dung thực chất nhất; nếu hòa, chọn chủ đề xuất hiện trước.
- `OTHER` chỉ dùng khi không nhãn cụ thể nào phù hợp và luôn đứng một mình.
  Validator v05 đã từ chối `OTHER` đi với nhãn khác; adapter dùng đường retry
  hiện hành. Không tự bỏ `OTHER` để sửa đầu ra.
- Phân loại Clause không nhận role; không suy nhãn Risk hoặc severity từ nhãn Clause.
- Eligibility loại các dòng tiêu đề độc lập khớp bộ lọc trước khi gọi Clause. Quy tắc gán theo tiêu đề của prompt chỉ áp dụng nếu đầu vào đã qua lọc và được gửi. Các dòng bị lọc nằm ngoài mẫu số C5.

##### 14.2. Dữ liệu lịch sử và M7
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
- Bản đo offline D1 `v05` ngày `08/12/2026` lưu tại `docs/N2_MS3_EVAL_RECEIPT_2026-12-08.md` (`174` span Gold `EXACT` trên `HDLD001–004`, `178` dự đoán): Macro-F1 `0.655349` (`min_support=5`, 12 nhãn), Micro-F1 `0.668478` (`TP=123, FP=71, FN=51`), Primary Accuracy `0.695402` (`121/174`), kèm kết quả X-26 Leave-One-Group-Out theo `similarity_group` (`SIM_A`, `SIM_B`, `SIM_C`). Số đo này dùng prompt `v05` và không so trực tiếp với báo cáo `v04`.

##### 14.3. Ba topic và phạm vi xác nhận

**Ba topic giữ chính sách đã có hồ sơ; xác nhận trên pin ứng viên còn chờ.**

Bảo mật/không cạnh tranh/SHTT của NLĐ dùng `EMPLOYEE_OBLIGATIONS_DISCIPLINE`. Chỉ thêm `TERMINATION` nếu clause tự nêu hậu quả hoặc điều kiện sau chấm dứt. N3 xác nhận nội dung tại `OPEN_ISSUES_HANDLE_v4` §3.2.

Nguyên văn hai quy tắc trong hồ sơ quyết định N1 + N2:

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

**Đối chiếu mẫu D1 đã kiểm (08/12/2026):**
- Mẫu `HDLD004_C027` (`data/processed/clauses_v06.csv`, `clause_type = OTHER`, `offset_quality = CONTEXT`): [không kèm trích đoạn D1] — phát biểu quyền bồi thường chung của NLĐ, chưa nêu rõ chủ thể nghĩa vụ NSDLĐ → giữ `OTHER` kèm `notes`, khớp nhất quán với quy tắc chủ thể ở trên.
- Mẫu điều khoản thi hành/dẫn chiếu chung trên D1 (`HDLD003_C057`, `HDLD004_C042`) → `OTHER` đứng một mình.

##### 14.4. Điều kiện đóng và nguồn đối chiếu
| Phần | Trạng thái |
|---|---|
| C1–C4b | Đã triển khai ở `v05` và khóa bằng unit test trên repo pipeline (`validate_labels`, prompt `clause_v1`, `greedy_align_spans` `IoU ≥ 0.5`, `clause_span_scoring.py`). |
| C5 | **`NOT_MEASURABLE` (kiểm toán 08/12/2026):** lượt 1 (`num_predict=768`) ghi nhận `0/138` trường hợp `OTHER` trộn nhãn khác ở 10 batch hợp lệ, nhưng 2 batch `HDLD002_B2` & `HDLD003_B2` (40 clause) lỗi parse JSON và không lưu raw HTTP body; lượt `RECOVERY2` (`0/40` mixed-`OTHER`) dùng `num_predict=2048` (`848` & `788` token) nên không gộp vào C5 lượt đầu (xem `docs/N2_MS3_EVAL_RECEIPT_2026-12-08.md`). |
| C6 — guideline trên pin ứng viên | Chính sách kế thừa nguồn; chưa ghi nhận xác nhận của N1/N2/N3 trên pin mới. |
| C6 — ghi nhận freeze chung | OPEN: cần N1/N2/N3 xác nhận cùng pin; C5 tách riêng. Đóng OI-10 cần đủ C1–C6. |

Nguồn ghim:
- [Biên nhận đánh giá D1 M7 / X-26 / C5 (08/12/2026)](N2_MS3_EVAL_RECEIPT_2026-12-08.md)
- [Quyết định OI-10 §3](https://github.com/sosadsonar/ai-contract-risk-analyzer-pipeline/blob/e7b55d7e5e52ac52269d15e09b7d9c8f8ba6da31/docs/decisions/OPEN_ISSUES_HANDLE_v4.md)
- [Hồ sơ freeze](https://github.com/sosadsonar/ai-contract-risk-analyzer-pipeline/blob/e7b55d7e5e52ac52269d15e09b7d9c8f8ba6da31/docs/CLAUSE_TAXONOMY_FREEZE.md)
- [Validator và định nghĩa](https://github.com/sosadsonar/ai-contract-risk-analyzer-pipeline/blob/e7b55d7e5e52ac52269d15e09b7d9c8f8ba6da31/backend/app/clause/taxonomy.py)
- [Prompt Clause](https://github.com/sosadsonar/ai-contract-risk-analyzer-pipeline/blob/e7b55d7e5e52ac52269d15e09b7d9c8f8ba6da31/backend/app/ai/prompts/clause_v1.py)
- [Alignment](https://github.com/sosadsonar/ai-contract-risk-analyzer-pipeline/blob/e7b55d7e5e52ac52269d15e09b7d9c8f8ba6da31/ai_pipeline/evaluation/metrics/alignment.py)

Changelog 2026-11-02: thêm liên kết provenance, tách rõ policy đang dùng với
đề xuất OI-10; chưa thay nhãn, dữ liệu, BRD/SRS hay trạng thái MS-1.

Changelog 2026-12-06: công bố hướng dẫn Dev của N2, gồm hai quy tắc ở §14.3,
alignment M7 và điểm khác nhau giữa dữ liệu lịch sử với đầu vào Clause v05.
C5 chưa đo và C6 còn mở.

Changelog nguồn 08/12: upstream có tuyên bố N1 kiêm nhiệm N2; không dùng làm xác nhận Đức Anh cho ứng viên này.
Bản review giữ chính sách, ID/nhãn và provenance; không kèm trích đoạn hợp đồng hay tạo chữ ký mới.
cập nhật số đo D1 `v05` và kiểm toán `C5 = NOT_MEASURABLE`; giữ nguyên
`docs/annotation_guideline.md` theo hash đóng băng `current_freeze_2026-11-06`.
Chờ N3 ký đóng §4 `CLAUSE_TAXONOMY_FREEZE.md` trước khi đánh dấu `OI-10 CLOSED`.
