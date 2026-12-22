# KỊCH BẢN THUYẾT TRÌNH CHÍNH THỨC — NHÓM 6 (25 PHÚT TRÌNH BÀY + 5 PHÚT HỎI ĐÁP)

> **File Slide Figma:** https://www.figma.com/slides/TZAPDFSSFCvpH4hmSfJ3A5  
> **Tổng thời lượng:** 25 phút trình bày (gồm 4,5 phút Demo trực tiếp) + 5 phút Q&A.  
> **Nguyên tắc vàng:** Nói tự nhiên, không đọc chữ trên slide; chỉ vào sơ đồ/con số khi nói; giữ nguyên ranh giới khoa học (**Data23 Dev**, chưa chấm tập Test kín T1/T2).

---

## NÊN BỎ HOẶC LƯỢC SLIDE NÀO NẾU SỢ LỐ GIỜ?

| Slide | Trạng thái | Khuyến nghị thực tế |
|---|---|---|
| **Slide 2 (Lộ trình 25+5p)** | 🟡 **Có thể bỏ / lướt 15 giây** | Không cần đọc từng dòng bảng giờ. Chỉ nói 1 câu: *"Bài trình bày của nhóm gồm 4 phần trong 25 phút: Kiến trúc, Kết quả kỹ thuật N1–N3, Demo trực tiếp 4,5 phút, và Đánh giá nghiệm thu."* (Tiết kiệm ~1 phút). |
| **Slide 6 (Cấu trúc mã nguồn)** | 🟡 **Lướt nhanh 30–40 giây** | Không đọc tên từng thư mục! Chỉ chỉ vào sơ đồ `system_context.png` + 3 con số `>2.870 pytest`, `161 Vitest`, `410 Gone` rồi chuyển sang Slide 7. |
| **Slide 12 (Validator, Drafts, Offline)** | 🟢 **Giữ, nói gọn 60 giây** | Chỉ nhấn 3 ý: (1) Validator lọc nguồn sai/hết hạn, (2) Draft mẫu đóng không bịa luật (`85,9%`), (3) Dự phòng Qwen 4B offline (`78,44%`). |
| **Slide 13 (Giao diện Web & Word)** | 🟡 **Gộp chuyển tiếp sang Slide 14** | Nếu Demo chạy mượt, ở Slide 13 chỉ nói 30 giây về `web_flow.png` + `7,8–10,9s` rồi bấm sang Slide 14 mở trình duyệt Demo luôn. |
| **Tuyệt đối KHÔNG bỏ** | 🔴 **Bắt buộc giữ kỹ** | **Slide 3, 4, 7, 8 (D1/D2), 9–10 (380 & Benchmark), 11 (2 vai & Prompt), 14 (Demo), 15 (Rubric & AI-Judge 80%), 16 (Hạn chế & Q&A)**. |

---

## PHẦN 1 · MỞ ĐẦU & BÀI TOÁN (00:00 – 03:00 · Đại diện nhóm: N2 hoặc N5)

### Slide 1 · Trang bìa (00:00 – 00:30)
> *"Kính chào thầy/cô và các bạn. Hôm nay Nhóm 6 gồm 5 thành viên — Nhật, Đức Anh, Tú, Minh và Sang — xin trình bày đồ án **ACRA: Hệ thống Rà soát Rủi ro Hợp đồng Lao động tiếng Việt**. Bài báo cáo gồm 20 phút trình bày kiến trúc, dữ liệu và mô hình, 4,5 phút Demo trực tiếp sản phẩm, và 5 phút hỏi đáp."*

### Slide 2 · Kế hoạch trình bày (00:30 – 00:45 · Lướt nhanh)
> *"Về phân công, Minh sẽ trình bày kiến trúc hệ thống; Nhật trình bày phần tách điều khoản; em/Đức Anh phụ trách dữ liệu luật và đánh giá; Tú phụ trách Risk AI hai vai; và Sang cùng em sẽ Demo trực tiếp giao diện web và xuất báo cáo Word."*

### Slide 3 · Bài toán & 4 Trụ cột Giải pháp (00:45 – 03:00)
> *"Trong thực tế, hợp đồng lao động thường dài, nhiều thuật ngữ pháp lý, và cùng một điều khoản có thể bất lợi cho Người lao động nhưng lại là rủi ro vô hiệu, bị xử phạt cho chính Doanh nghiệp.*
>
> *Nếu người dùng dán thẳng hợp đồng lên các LLM đại trà như ChatGPT, sẽ gặp ngay 3 rủi ro lớn (chỉ cột trái): thứ nhất là **lộ thông tin cá nhân (PII)** như CCCD, số điện thoại, tài khoản, lương; thứ hai là **LLM tự bịa điều luật** hoặc trích luật đã hết hiệu lực; và thứ ba là **không định vị được chính xác câu chữ** trên bản gốc.*
>
> *Để giải quyết, ACRA được xây dựng trên 4 trụ cột (chỉ cột phải):*
> *1. Trích xuất DOCX và PDF có chữ, giữ nguyên tọa độ ký tự để highlight chính xác.*
> *2. Che PII cục bộ ngay trên máy trước khi dữ liệu rời đi; phiên chỉ sống trên RAM và xóa sạch trả mã 410 Gone.*
> *3. Truy xuất trên kho luật đóng 376 đến 380 mục còn hiệu lực kết hợp Data Graph, kiểm chứng bắt buộc qua Citation Validator.*
> *4. Phân tích theo đúng vai trò chọn lọc, tách rạch ròi giữa 'Đủ căn cứ' và 'Nhận định cần kiểm chứng', đồng thời xuất báo cáo Word đồng bộ."*

---

## PHẦN 2 · KIẾN TRÚC, WORKFLOW & ĐỘ ỔN ĐỊNH (03:00 – 07:00 · N4 Minh)

### Slide 4 · Kiến trúc 4 tầng (03:00 – 04:30)
> *"Về mặt kiến trúc (chỉ sơ đồ `system_overall.png` bên trái), nhóm tách hệ thống thành 4 tầng với ranh giới bảo mật rõ ràng theo bất biến INV-04:*
> *- **Tầng 1** là giao diện React + Vite giao tiếp qua REST API.*
> *- **Tầng 2** xử lý hoàn toàn cục bộ: đọc file, kiểm tra phạm vi hợp đồng lao động, che PII bằng `pii_draft_0.14`, tách điều khoản và dựng Clause Graph. Văn bản thô và offset không bao giờ đi ra khỏi tầng này.*
> *- **Tầng 3** là kho luật và Hybrid Retrieval chạy embedding cục bộ trên CPU (`Vietnamese_Embedding` ONNX).*
> *- **Tầng 4** mới gọi LLM (Gemini qua API hoặc Qwen 4B offline) và đi qua lớp Citation Validator kiểm chứng lại toàn bộ căn cứ trước khi trả về."*

### Slide 5 · Workflow End-to-End 10 bước & State Machine (04:30 – 06:00)
> *"Luồng xử lý một hợp đồng đi qua 10 bước tuần tự (chỉ trên sơ đồ): từ Upload chọn vai, Extract, Che PII, Tách điều khoản, đến bước 5 gọi LLM phân loại chủ đề, bước 6 truy xuất Hybrid lấy Top-8 điều luật, bước 7 gọi Risk AI, bước 8 kiểm chứng bổ sung căn cứ 21 nhãn, bước 9 lọc Citation Validator và ghép đề xuất sửa, cuối cùng là hiển thị UI và xuất Word.*
>
> *Ở dưới là sơ đồ State Machine (`state_machine.png`): mọi phiên đều hỗ trợ theo dõi tiến trình theo chặng, tự động retry khi lỗi tạm thời tối đa 2 lần, và khi kết thúc phiên sẽ xóa sạch trên RAM."*

### Slide 6 · Cấu trúc mã nguồn & Độ ổn định (06:00 – 07:00 · Nói gọn)
> *"Bên trái là sơ đồ ngữ cảnh hệ thống và cây thư mục mã nguồn được chia đúng theo từng module phụ trách của 5 thành viên. Về độ tin cậy kỹ thuật, toàn hệ thống hiện có hơn **2.870 pytest** (unit, contract, integration) và **161 Vitest** giao diện đều xanh; các cơ chế chống tràn CUDA, giới hạn token và xóa phiên `410 Gone` đều đã được kiểm thử tự động."*

---

## PHẦN 3 · KẾT QUẢ KỸ THUẬT N1–N3 (07:00 – 16:30)

### Slide 7 · N1 — Tách điều khoản & Clause Graph (07:00 – 08:30 · N1 Nhật)
> *"Ở phần tiền xử lý, hợp đồng lao động tiếng Việt rất đa dạng từ Chương, Điều, Khoản, Điểm cho tới gạch đầu dòng và bảng điền mẫu. Segmenter của nhóm tách chính xác từng đoạn và giữ nguyên `[start_char, end_char]` để highlight không bị lệch.*
>
> *Điểm quan trọng là **Clause Graph** (chỉ hình `graphs.png`): đồ thị nối quan hệ cha-con và tham chiếu chéo — ví dụ khi Điều 2 nói 'lương thử việc bằng 75% mức lương tại Điều 3', Context Resolver tự đính kèm Điều 3 vào ngữ cảnh để Risk AI tính đúng mà không báo nhầm. Đồng thời bộ lọc `eligibility.py` loại bỏ tiêu đề trống và khối chữ ký với **0 khoản Gold bị lọc nhầm**."*

### Slide 8 · N1 + N2 — Kết quả Segmentation D1 & D2 (08:30 – 10:00 · N1 Nhật)
> *"Đo bằng IoU ≥ 0,80 trên 4 hợp đồng Gold khóa, cấu hình runtime của bản demo Gemini (`rules_v1.5`) đạt **90,66% F1 trên tập D2** — vượt chuẩn 85% tới 5,66 điểm phần trăm (cấu hình mở rộng `rules_v1.12_dev` trên nhánh local Qwen đạt **92,49%**), và không làm trôi ranh giới bất kỳ file nào trong 18 hợp đồng Data23.*
>
> *Riêng tập D1, nhóm xin giải trình rõ một điểm kỹ thuật: D1 và D2 là **cùng 4 văn bản nguồn**, nhưng Gold D1 tách riêng **93 dòng chỉ chứa ký hiệu trần** như dấu gạch đầu dòng hoặc `a)` và gộp phần mở đầu ngược với D2. Khi khớp quy ước phần mở đầu, chỉ số `content-only` của D1 đạt **88,79%** (> 85%). Nhóm giữ cấu hình `rules_v1.5` (D2 90,66%) để đảm bảo toàn vẹn câu chữ cho AI."*

### Slide 9 · N2 — Kho luật 376 → 380 & Bài học 532 (10:00 – 12:00 · N2 Đức Anh)
> *"Về dữ liệu pháp luật, kho nâng cấp của nhóm gồm **380 mục từ 9 văn bản còn hiệu lực** đến 28/02/2027, trọng tâm là BLLĐ 2019 (209 mục), Nghị định 145 (100 mục) cùng BHXH 2024, ATVSLĐ, Lương tối thiểu vùng NĐ 293/2025 và Luật BVDLCN 2025.*
>
> *Một bài học thực nghiệm rất đáng giá (chỉ hình `retrieval.png` và 3 thẻ bên dưới): khi thử mở rộng lên **532 điều luật**, độ nhiễu tăng lên làm Risk Macro-F1 trên Qwen bị tụt từ 78,44% xuống 70,34%. Thay vì nhồi 532 điều, nhóm giữ nền **376** (đã rà phủ 93,82% `label_map`) và chắt lọc bổ sung **đúng 4 điều luật thiếu đã xác minh** (Điều 62 khoản 2 & điểm c về đào tạo; Điều 5 khoản 1a & Điều 10 khoản 1 về tự do việc làm) cùng chỉnh trọng số Điều 35 khoản 2b. Kết quả Top-8 Retrieval trên Data23 nhảy từ **46,67% → 79,05% → 84,76%** (+12 ca lên, **0 ca rớt**)."*

### Slide 10 · N2 + N3 — Bước nhảy vọt Benchmark Data23 Dev & Unseen Holdout (12:00 – 13:30 · N2 Đức Anh)
> *"Trên cùng 18 hợp đồng Data23 Dev, 2 vai trò, bảng này thể hiện bước tiến qua 3 mốc:*
> *- Từ bản D cũ của Tú (`85,03%` nhận diện, nhưng `Supported F1` chỉ `50,28%`), khi ghép mapping 376 của nhóm, Risk Macro-F1 lên **90,16%** và Supported lên **72,43%**.*
> *- Ở bản nâng cấp chốt dùng `Gemini 3 Flash + corpus 380 + Followup 21 nhãn + thư viện đề xuất sửa`, nhóm đã hoàn tất đủ **36/36 phiên (0 lỗi)** với Risk Macro-F1 đạt **97,52%** và Supported Macro-F1 đạt **95,68%**, cả 21/21 nhóm rủi ro đều vượt 80%.*
> *- Để kiểm chứng khả năng tổng quát hóa ngoài Data23 Dev, nhóm tiếp tục tạo mới hoàn toàn bộ **Unseen Holdout v1** gồm **6 hợp đồng mới (4 DOCX + 2 PDF nhiều trang, 12 phiên)** và chạy trực tiếp qua hệ thống, đạt **98,55% Micro-F1**, **100% thẻ đủ căn cứ**, **0 rò rỉ PII** và **12/12 xuất báo cáo & xóa phiên 410 Gone**."*

### Slide 11 · N3 — Phân tích 2 vai trò & Thử nghiệm Prompt (13:30 – 15:00 · N3 Tú)
> *"Ở tầng Risk AI, hệ thống không chỉ đổi cách xưng hô mà phân tích đúng bản chất rủi ro từng vai: với Người lao động đạt **98,47%** (chú trọng quyền lợi bị thấp hơn sàn luật), còn với Doanh nghiệp đạt **96,71%** (chú trọng nguy cơ điều khoản vô hiệu, bị xử phạt hoặc tranh chấp).*
>
> *Về thiết kế Prompt, nhóm đã thử nghiệm 3 biến thể D, E và F1: Prompt E tăng độ nhạy cho doanh nghiệp nhưng làm báo nhầm FP tăng vọt từ 17 lên 42; Prompt F1 giữ doanh nghiệp tốt nhưng làm tụt vai người lao động. Vì vậy nhóm chốt **Prompt D** làm nền kết hợp Mapping 380 để giữ báo nhầm cực thấp mà vẫn bao phủ đều cả hai vai."*

### Slide 12 · N3 — Kiểm chứng căn cứ, Đề xuất sửa & Offline (15:00 – 16:30 · N3 Tú)
> *"Để đảm bảo kỷ luật pháp lý, kết quả từ LLM luôn đi qua 3 chốt chặn:*
> *1. **Citation Validator & Claim Checks**: loại bỏ 100% trích dẫn ngoài danh sách hoặc hết hiệu lực, chặn suy diễn ngược.*
> *2. **Đề xuất sửa mẫu đóng (`draft_templates.py`)**: chỉ sinh câu sửa khi thẻ đã `SUPPORTED`, khớp tên văn bản, số Điều và vượt qua guard phủ định/KPI — nâng độ phủ đề xuất sửa từ ~0,6% lên **85,9% trên các thẻ đủ căn cứ** mà không bao giờ chèn chữ thô từ hợp đồng.*
> *3. **Dự phòng Offline 0đ**: ngoài Cloud 7–11 giây, hệ thống có thể chuyển ngay sang **Ollama Qwen 3.5 4B** chạy 100% offline đạt **78,44% Macro-F1**."*

---

## PHẦN 4 · GIAO DIỆN WEB & DEMO TRỰC TIẾP (16:30 – 22:00 · N5 Sang + N2 Đức Anh)

### Slide 13 · N5 — Giao diện Web & Báo cáo Word (16:30 – 17:30 · N5 Sang)
> *"Về giao diện (chỉ `web_flow.png`), nhóm tối ưu luồng thao tác cho người không chuyên: chọn vai, tải file, xem tiến trình từng chặng kèm hoạt họa kính lúp soi hợp đồng, rồi đối chiếu 2 cột nguyên văn và rủi ro. Đặc biệt UI và file Word xuất ra đồng bộ tuyệt đối: thẻ thiếu nguồn luôn hiển thị 'Nhận định cần kiểm chứng' và ẩn đề xuất sửa."*

### Slide 14 · Demo Trực tiếp (17:30 – 22:00 · 4,5 phút · N5 Sang thao tác, N2 thuyết minh)
- **00:00–00:45:** Bấm *"Bắt đầu kiểm tra ↓"* → chọn vai **Người lao động** → thả file hợp đồng mẫu → bấm *"Phân tích hợp đồng"*.
- **00:45–01:15:** Chỉ thanh tiến trình chạy từng chặng thật về 100% và chuyển cảnh mượt sang Kết quả.
- **01:15–02:45:** Lọc theo mức độ → bấm 1 thẻ `SUPPORTED`: chỉ highlight khớp nguyên văn bên trái, mở popup **Căn cứ pháp lý**, bấm **Sao chép đề xuất sửa** → chỉ 1 thẻ *Nhận định cần kiểm chứng* (nếu có).
- **02:45–03:30:** Bấm **Xuất báo cáo DOCX** và **Xuất PDF** → mở nhanh file báo cáo cho thầy xem bảng rủi ro, trích dẫn và đề xuất sửa đồng bộ với giao diện.
- **03:30–04:30:** Bấm **Đổi vai ⇄** sang **Người sử dụng lao động** (chỉ cách giải thích đổi sang rủi ro pháp lý cho doanh nghiệp) → bấm **Kết thúc phiên** xóa dữ liệu trên RAM.

---

## PHẦN 5 · TỔNG KẾT RUBRIC, HẠN CHẾ & Q&A (22:00 – 30:00 · N2 Đức Anh)

### Slide 15 · Đối chiếu Rubric & AI-as-a-Judge (22:00 – 23:30)
> *"Đối chiếu lại toàn bộ tiêu chí môn học:*
> *- Luồng E2E hoàn chỉnh: **Đạt vững** (7,8–10,9 giây, >2.870 pytest + 161 Vitest xanh).*
> *- Risk Classification F1 ≥ 0,80: **Vượt chuẩn trên Dev** (`90,16%` bản 376 và >95% ở bản Demo 380).*
> *- Tách điều khoản F1 ≥ 0,85: **Đạt 90,66% trên D2 ở bản demo Gemini (`rules_v1.5`)**, nhánh mở rộng local đạt 92,49%, D1 content-only đạt 88,79%.*
> *- Agreement ≥ 80%: Nhóm đã chạy chấm mù **AI-as-a-Judge** (Gemini 3 Flash vs GPT-4.1 trên 40 thẻ phân tầng từ bản 380 theo đúng rubric), đạt **97,5% (39/40, Gwet's AC1 = 0,9744)** ở mức `core`, **95,0% (38/40, Cohen's κ = 0,7538, AC1 = 0,9444)** ở mức `complete`, và **0/40 đề xuất sửa gây hại**.*
> *- Riêng **Expert Review**, nhóm đã đối chiếu kỹ thuật 68 lượt với văn bản luật chính thống nhưng chưa có chữ ký luật sư độc lập."*

### Slide 16 · Hạn chế, Lộ trình & Mở Q&A (23:30 – 25:00)
> *"Cuối cùng, nhóm xin thẳng thắn nêu 3 giới hạn: số liệu benchmark lớn nhất hiện tại là trên Data23 Dev (36 phiên) kèm bộ Unseen Holdout mới tạo (12 phiên DOCX + PDF), chưa mở chấm tập Test kín T1/T2 của môn học; chưa hoàn tất ký xác nhận bởi luật sư độc lập; và hệ thống chủ động từ chối PDF scan ảnh (không bật OCR mù để tránh lỗi nhận nhầm số liệu pháp lý như 85% hay 36 tháng). Hướng tiếp theo sau đồ án là nghiệm thu tập Test kín T1/T2, bổ sung OCR có kiểm chứng số liệu và chuyển phiên sang Redis/Queue cho môi trường thương mại.*
>
> *Nhóm 6 xin kết thúc phần trình bày và rất mong nhận được câu hỏi phản biện từ thầy/cô ạ."*

---

## BỘ TRẢ LỜI NHANH 5 CÂU HỎI PHẢN BIỆN (25:00 – 30:00)
1. **D1 vs D2:** *"Cùng 4 văn bản, nhưng Gold D1 tách 93 dòng ký hiệu trần (`-`, `a)`) và gộp phần mở đầu ngược với D2. Khi khớp quy ước mở đầu, D1 content-only đạt 88,79%. Bản demo Gemini giữ `rules_v1.5` (D2 90,66%, nhánh mở rộng local 92,49%) để không làm gãy câu chữ đưa vào LLM."*
2. **Actual vs Supported F1:** *"Actual đo nhận diện đúng loại rủi ro; Supported siết chặt hơn: phải có trích dẫn hợp lệ trong kho đóng và đạt trạng thái SUPPORTED. Nhờ kho 380 + Followup 21 nhãn, Supported đã tăng từ 50,28% lên >95%."*
3. **Tại sao không dùng bản 532?** *"Thử nghiệm thực tế trên Qwen cho thấy nhồi 532 điều làm nhiễu truy xuất và tụt F1 từ 78,44% xuống 70,34%. Nhóm chọn chắt lọc đúng 4 điều thiếu vào 380 để đạt 84,76% Top-8 mà không có ca nào bị tụt."*
4. **Bảo mật dữ liệu lên API ngoài:** *"Tầng 2 che PII cục bộ (`pii_draft_0.14`) trước khi gọi API; phiên chỉ nằm trên RAM và xóa sạch trả `410 Gone` khi kết thúc."*
5. **Mất mạng lúc demo / triển khai nội bộ:** *"Bật Ollama `qwen3.5:4b` chạy 100% offline trên máy, đạt 78,44% Macro-F1 và 0đ chi phí API."*
