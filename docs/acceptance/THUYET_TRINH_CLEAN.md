# SCRIPT THUYẾT TRÌNH CHÍNH THỨC — NHÓM 6 (ACRA · 16 SLIDE)

> **Thời lượng:** **25 phút** (20,5 phút trình bày Slide 1–15 + 4,5 phút Demo trực tiếp ở Slide 16) + **5 phút Hỏi đáp (Q&A)**.  
> **Nguyên tắc nói:** Nói tự nhiên như đang trao đổi kỹ thuật, **không đọc lại chữ trên slide** — slide hiện con số/ý ngắn, người nói giải thích *vì sao làm vậy* và *đo bằng cách nào*. Trình bày xong toàn bộ mới Demo trực tiếp.

---

## PHÂN CÔNG MẠCH NÓI (CHỈ 3 LƯỢT ĐỔI MIC · KHÔNG CẮT SLIDE)

| Mạch | Slide | Thời gian | Người nói | Mạch nội dung |
|---|---|---|---|---|
| **1** | **1–6** | 00:00 – 07:00 (7p) | **Minh (N4)** | Giới thiệu nhóm, Bài toán, Kiến trúc tổng thể, Bảo mật, Luồng 10 bước & State Machine. |
| **2** | **7–8** | 07:00 – 10:15 (3p15) | **Nhật (N1)** | Trọn gói `Clause Graph` + `Data Graph` và Kết quả tách điều khoản `D1 / D2`. |
| **3** | **9–15** | 10:15 – 20:30 (10p15) | **Đức Anh (N2)** | Kho luật & Retrieval → Benchmark → Risk AI 2 vai & Kiểm chứng → Ảnh giao diện 2 vai (30s) → 4 Failure Cases → Checklist 7 yếu tố → Kết luận. |
| **4** | **16** | 20:30 – 25:00 (4p30) | **Sang (N5) thao tác · Đức Anh dẫn** | Demo trực tiếp sản phẩm trên web thật đến khi xóa RAM (`410 Gone`). |
| **Q&A** | — | 25:00 – 30:00 (5p) | **Cả 5 người** | Thầy hỏi mảng nào thì bạn phụ trách mảng đó trả lời sâu (N2 chốt số liệu tổng). |

*(Nếu môn bắt buộc cả 5 người lên mic trong 20 phút đầu: chỉ cần để **Tú (N3)** nói riêng **Slide 11** — Risk AI, Kiểm chứng & Gợi ý sửa — rồi Đức Anh nối tiếp từ Slide 12 đến 15.)*

---

## MẠCH 1 · MỞ ĐẦU, KIẾN TRÚC & VẬN HÀNH (00:00 – 07:00 · Minh N4)

### Slide 1 · Trang bìa (00:00 – 00:30)
> "Em chào thầy/cô và các bạn ạ. Hôm nay Nhóm 6 gồm 5 thành viên — Nhật, Đức Anh, Tú, Minh và Sang — xin trình bày đồ án **ACRA: Hệ thống Rà soát Rủi ro Hợp đồng Lao động tiếng Việt**.
>
> Trong 25 phút trình bày, nhóm sẽ đi lần lượt từ bài toán thực tế, kiến trúc bảo mật, kỹ thuật tách điều khoản, kho luật và kết quả đo kiểm, các tình huống lỗi thật đã gặp, rồi chốt lại bằng 4,5 phút Demo trực tiếp trên hệ thống thật trước khi bước sang phần hỏi đáp ạ."

### Slide 2 · Bài toán thực tế & 4 Trụ cột Giải pháp (00:30 – 02:15)
> "Bắt đầu từ bài toán thực tế: hợp đồng lao động thường dài, câu chữ dẫn chiếu qua lại, và cùng một điều khoản có thể gây thiệt thòi cho Người lao động nhưng đồng thời lại là rủi ro vô hiệu hoặc bị xử phạt hành chính cho chính Doanh nghiệp.
>
> Nhiều người hay copy hợp đồng dán thẳng lên các LLM đại trà, nhưng cách đó vướng ngay 3 rủi ro lớn như ở cột trái: thứ nhất là **lộ thông tin cá nhân** như CCCD, số điện thoại, số tài khoản, mức lương ra dịch vụ ngoài; thứ hai là **ảo giác pháp lý** — AI dễ tự bịa điều luật, dẫn văn bản hết hiệu lực hoặc nhầm góc nhìn hai bên; và thứ ba là **không định vị được câu chữ** trên bản gốc để đối chiếu.
>
> Vì vậy, ACRA được thiết kế quanh 4 trụ cột ở cột phải: xử lý bảo mật cục bộ che PII và chỉ giữ phiên trên RAM; bảo toàn tọa độ từng ký tự của file DOCX và PDF có chữ; khóa truy xuất trên kho luật đóng còn hiệu lực kèm kiểm chứng cứng; và phân tích độc lập theo từng vai, xuất báo cáo đồng bộ."

### Slide 3 · Kiến trúc Tổng thể — High-Level Overview (02:15 – 03:30)
> "Về kiến trúc tổng thể như sơ đồ trên màn hình, toàn bộ quy trình đi qua 5 bước khép kín trong máy chủ FastAPI: từ lúc người dùng tải hợp đồng và chọn vai → Tiền xử lý cục bộ → LLM #1 phân loại chủ đề → Truy xuất trên kho luật đóng → LLM #2 phân tích rủi ro theo vai → cuối cùng qua lớp Kiểm chứng trích dẫn trước khi trả kết quả.
>
> Điểm cốt lõi nhất ở đây là **ranh giới bảo mật INV-04**: văn bản hợp đồng thô và tọa độ ký tự không bao giờ rời khỏi máy chủ; mô hình AI bên ngoài chỉ nhận phiên bản đã che thông tin cá nhân. Ngoài ra, nhóm tách bạch rõ cấu hình: nhánh `main` mặc định chạy kho 372 mục, còn bản demo hôm nay dùng kho mở rộng `candidate380` gồm 380 mục chạy Cloud Gemini 3 Flash mất khoảng 6 đến 13 giây mỗi phiên, và luôn có phương án dự phòng chạy 100% Offline bằng Ollama Qwen 4B."

### Slide 4 · Ngữ cảnh Hệ thống & Các Bất biến Bảo mật (03:30 – 04:45)
> "Nhìn sang sơ đồ ngữ cảnh hệ thống bên trái, dữ liệu hợp đồng gốc và kết quả phân tích chỉ sống tạm trên **RAM**, tự động dọn sau 60 phút hoặc xóa ngay lập tức và trả mã **`410 Gone`** khi người dùng bấm kết thúc phiên; ổ đĩa chỉ lưu log vận hành kỹ thuật và chỉ mục luật đã đóng gói.
>
> Về hiệu quả bảo vệ PII ở thẻ xanh bên phải, trên tập kiểm tra `T1 real 9`, hệ thống che đúng **100%** các trường nhạy cảm cao (`3/3`) và chuẩn (`18/18`), bảo toàn cấu trúc câu chữ đạt **98,41%**, và ghi nhận **0 ca rò rỉ** trên cả tập phát triển lẫn tập hợp đồng mới. Toàn bộ mã nguồn cũng được bọc bằng **232+ bài kiểm thử backend trọng tâm** và **161 bài kiểm thử giao diện** đều xanh, bao gồm kiểm thử cách ly dữ liệu giữa 2 vai."

### Slide 5 · Luồng Xử lý Dữ liệu End-to-End 10 Bước (04:45 – 06:00)
> "Cụ thể hơn, một hợp đồng đi qua 2 pha xử lý rõ ràng.
> **Pha 1 (`VALIDATING`)** chạy 100% cục bộ, chưa hề tốn token AI: trích xuất văn bản chuẩn giữ nguyên tọa độ ký tự, chạy cổng kiểm tra phạm vi hợp đồng lao động `OI-03` (đạt 6/6 nhận đúng, 10/10 từ chối đúng tài liệu ngoài phạm vi), che PII giữ nguyên độ dài chuỗi để không lệch highlight, rồi tách điều khoản và dựng `Clause Graph`.
> Sang **Pha 2 (`PROCESSING`)**, hệ thống mới gọi AI phân loại 1 đến 3 nhãn chủ đề, truy xuất Hybrid lấy tối đa 8 điều luật ứng viên, gọi Risk AI phân tích theo vai, rà bổ sung căn cứ, lọc qua Citation Validator và ghép đề xuất sửa."

### Slide 6 · Vòng đời Phiên & Cơ chế Chịu lỗi — State Machine (06:00 – 07:00)
> "Để hệ thống chạy ổn định khi gặp file lỗi hoặc API chập chờn, nhóm quản lý vòng đời phiên bằng State Machine ở bên trái. File PDF scan ảnh, font cũ hay tài liệu không phải hợp đồng lao động sẽ bị chặn ngay ở trạng thái **`REJECTED`** trước khi tốn chi phí AI. Nếu chỉ gặp lỗi tạm thời ở bước AI, cơ chế **Stage Resume** cho phép thử lại tối đa 2 lần mà tái sử dụng nguyên phần tiền xử lý cục bộ. Kết hợp khóa chống gửi trùng và lớp chuẩn hóa JSON đầu ra OpenRouter (tự làm sạch lỗi nhẹ và thử lại ở nhiệt độ `0,15`), cả **36/36 phiên phát triển** lẫn **12/12 phiên hợp đồng mới** đều hoàn tất với **0 lỗi**.
>
> Tiếp theo, Nhật sẽ trình bày phần xử lý liên điều khoản và tách điều khoản ạ."

---

## MẠCH 2 · KỸ THUẬT TIỀN XỬ LÝ: ĐỒ THỊ & TÁCH ĐIỀU KHOẢN (07:00 – 10:15 · Nhật N1)

### Slide 7 · Clause Graph & Data Graph (07:00 – 08:30)
> "Ở tầng tiền xử lý, nếu chỉ cắt hợp đồng thành từng đoạn rời rạc thì AI sẽ rất dễ hiểu sai ngữ cảnh. Vì vậy nhóm dựng **Clause Graph** như sơ đồ bên trái để nối quan hệ cha-con và tham chiếu chéo ngay trong hợp đồng.
>
> Ví dụ thực tế ngay trên hình: khi Điều 2 chỉ ghi *'lương thử việc bằng 75% mức lương tại Khoản 1 Điều 3'*, nếu đọc riêng Điều 2 thì AI không biết lương chính thức là bao nhiêu. Nhờ `Clause Graph` tự động đính kèm nội dung Điều 3 vào ngữ cảnh, AI tính ra ngay `75% < 85%` theo Điều 26 Bộ luật Lao động 2019.
>
> Tương ứng ở phía dữ liệu luật bên phải là **Data Graph**: từ các điều luật ứng viên tìm được, đồ thị tự mở rộng thêm 1 bước sang các nghị định hướng dẫn thi hành (`GUIDES`) và các điều khoản dẫn chiếu (`REFERS_TO`), giúp AI không bị sót ngoại lệ pháp lý quan trọng."

### Slide 8 · Kết quả Tách Điều khoản (Segmentation) — IoU ≥ 0,80 (08:30 – 10:15)
> "Về bước tách điều khoản, đánh giá theo chuẩn **IoU ≥ 0,80** trên bộ hợp đồng chuẩn của nhóm, cấu hình đang chạy trong bản demo Gemini (`rules_v1.5`) đạt **90,66% F1** — vượt mục tiêu `85%` tới 5,66 điểm phần trăm. Nhóm cũng tách bạch rõ con số **92,49%** là của nhánh mở rộng `rules_v1.12_dev` trên cấu hình local Qwen, không gán chung cho bản demo Gemini.
>
> Điểm quan trọng trong thiết kế bộ tách là **giữ trọn ngữ cảnh cho AI**: thay vì cắt rời các ký hiệu đầu dòng như dấu `-` hay `a)`, hệ thống gộp liền với câu chữ phía sau để AI đọc không bị đứt ý, đồng thời giữ nguyên tọa độ ký tự trên bản gốc để tô sáng chuẩn xác. Cuối cùng, bộ lọc `eligibility.py` tự động loại các dòng tiêu đề trống và khối chữ ký trước khi gọi AI — giúp tiết kiệm token mà **0 điều khoản quan trọng nào bị lọc nhầm**.
>
> Sau đây Đức Anh sẽ trình bày phần kho luật, kết quả đánh giá và tổng kết toàn hệ thống ạ."

---

## MẠCH 3 · KHO LUẬT, BENCHMARK, MÔ HÌNH, FAILURE CASES & KẾT LUẬN (10:15 – 20:30 · Đức Anh N2)

### Slide 9 · Kho Luật Đóng & Hybrid Retrieval (10:15 – 12:15)
> "Đi vào tầng dữ liệu pháp luật, trong phạm vi project, nhóm tập trung làm thật sâu cho HĐLĐ phổ thông giai đoạn 2026–2027, nên chắt lọc 9 văn bản cốt lõi nhất (380 mục). Nếu làm thương mại mọi ngành nghề và cả hợp đồng cũ thì con số này còn hẹp trên **kho luật đóng gồm 9 văn bản (380 mục) còn hiệu lực đến 28/02/2027**, chia thành 3 nhóm rõ ràng như thẻ trên cùng bên phải:
> - Nhóm lao động cốt lõi gồm **Bộ luật Lao động 2019** (209 mục), **Nghị định 145/2020** hướng dẫn thi hành (100 mục) và **Thông tư 10/2020** về nội dung hợp đồng (16 mục).
> - Nhóm lương, bảo hiểm và an toàn gồm **Nghị định 293/2025** về lương tối thiểu vùng (15 mục), **Luật BHXH 2024** (13 mục) và **Luật ATVSLĐ 2015** (12 mục).
> - Nhóm dân sự, xử phạt và dữ liệu gồm **Bộ luật Dân sự 2015** về điều kiện có hiệu lực (6 mục), **Nghị định 283/2026** xử phạt vi phạm hành chính (5 mục) và **Luật Bảo vệ dữ liệu cá nhân 2025** (4 mục).
>
> Tất cả được liên kết sẵn qua **71 cạnh Data Graph** (37 cạnh hướng dẫn từ Thông tư 10, Nghị định 145 trỏ vào BLLĐ 2019 và 34 cạnh tham chiếu chéo) cùng **385 liên kết theo 12 nhóm chủ đề** (`label_map`).
>
> Ở thẻ giữa là một bài học thực nghiệm rất đáng giá: ban đầu nhóm từng thử nạp rộng toàn văn các nghị định lên **532 điều luật**, nhưng những điều ngoài trọng tâm lại gây nhiễu bước tìm kiếm, khiến độ chính xác nhận diện trên Qwen tụt từ **78,44% xuống còn 70,34%**. Vì vậy nhóm chọn lọc vừa đủ: giữ nền **376 mục** đã chuẩn hóa trọng số, rồi đối chiếu lỗi thực tế để bổ sung đúng **4 điều hay bị sót** (Điều 62 về đào tạo nghề; Điều 5 và Điều 10 về tự do chọn việc làm) tạo thành bản demo `candidate380`.
>
> Về cơ chế truy xuất, thầy có thể nhìn theo sơ đồ bên trái đi từ trái sang phải. Với mỗi điều khoản hợp đồng đã che PII và gắn nhãn chủ đề, hệ thống không tìm theo một kiểu duy nhất mà chạy 3 nhánh song song: đầu tiên gộp nhánh **tìm từ khóa BM25** với **bảng ánh xạ từ nhãn chủ đề sang điều luật liên quan** (ô `label_map` trên hình) bằng thuật toán **trộn xếp hạng RRF** — tức là cộng dồn thứ hạng thay vì cộng điểm thô — rồi trộn tiếp với nhánh **Embedding tiếng Việt** để so khớp theo ngữ nghĩa.
>
> Từ danh sách đã xếp hạng, như ô tiếp theo trên hình, hệ thống **giữ chắc 3 kết quả đứng đầu làm hạt giống** — 5 điều kế tiếp giữ làm dự phòng — rồi đưa qua **Data Graph mở rộng thêm 1 bước** để kéo theo các điều luật hướng dẫn thi hành, tham chiếu chéo hoặc điều cha-con còn hiệu lực. Nếu đồ thị gặp lỗi hoặc bị tắt, hệ thống tự quay về dùng nguyên 8 kết quả ban đầu nên không bao giờ làm gãy luồng.
>
> Đầu ra cuối cùng ở ô xanh lá là **tối đa 8 điều luật ứng viên cho riêng từng điều khoản hợp đồng**. Khi chuyển sang bước phân tích rủi ro, AI **chỉ được phép chọn căn cứ nằm trong đúng 8 mã này**, rồi qua lớp kiểm chứng lọc lại trước khi ráp thành trích dẫn hiển thị cho người dùng. Nhờ cấu trúc này mà **tỷ lệ tìm đúng điều luật nằm trong 8 ứng viên (Top-8)** tăng gần gấp đôi: từ **46,67%** ở phiên bản ban đầu (khi lượt tìm đầu chỉ quét 192 điều và chưa tối ưu bảng ánh xạ), lên **79,05%** sau khi chuẩn hóa bảng ánh xạ trên kho 376 mục, và đạt **84,76%** ở kho 380 hiện tại."
> *(Ghi chú nhỏ phòng thầy hỏi sâu về trọng số mở rộng Data Graph: `REFERS_TO +0,30`, `GUIDES +0,25`, `PARENT_OF +0,15`, cộng thêm `+0,05` nếu xuôi chiều `FORWARD`.)*

### Slide 10 · Lộ trình Cải thiện & Kiểm chứng Độc lập (12:15 – 14:00)
> "Nhìn sang biểu đồ chúng ta là bước nhảy chất lượng qua 3 mốc trên cùng bộ phát triển **Data23 Dev** (18 hợp đồng × 2 vai = 36 lượt chạy):
> - Từ bản gốc Gemini D (cột xám) nhận diện đạt **85,03%** nhưng tỷ lệ có đủ căn cứ chuẩn (`Supported Macro-F1`) mới chỉ **50,28%**;
> - Khi ghép kho 376 và mapping mới (cột nâu), Risk F1 lên **90,16%** và có căn cứ lên **72,43%**;
> - Đến bản chốt Demo dùng `Gemini 3 Flash + kho 380 + bước rà bổ sung căn cứ` (cột xanh), cả **36/36 phiên đều chạy 0 lỗi**: điểm nhận diện đạt **97,52%** (`TP=209, FP=11`, chỉ bỏ sót đúng **1 trên 210** ca rủi ro), điểm có đủ căn cứ vọt lên **95,68%**, và cả **21/21 nhóm rủi ro đều đạt từ 80% trở lên**.
>
> Để chứng minh hệ thống không học vẹt trên 18 hợp đồng phát triển, nhóm tự dựng bộ kiểm chứng độc lập **`Unseen Holdout v1`** ở thẻ nâu bên phải gồm **6 hợp đồng hoàn toàn mới** (4 DOCX và 2 PDF nhiều trang, chạy 12 phiên): kết quả đạt **98,55% Micro-F1**, **100% thẻ đủ căn cứ**, **0 ca rò rỉ PII** và **12/12 lượt xuất báo cáo + xóa RAM đều thành công**.
>
> Còn ở thẻ dưới cùng, nhóm chạy chấm mù chéo độc lập (**AI-as-a-Judge**) trên **40 mẫu phân tầng** giữa `Gemini 3 Flash` và `GPT-4.1`: hai mô hình đồng thuận **97,5%** (`39/40`, `Gwet's AC1 = 0,9744`) về nhận định và căn cứ, **95,0%** (`38/40`, `Cohen's κ = 0,7538`) khi chấm cả đề xuất sửa, và **0/40 đề xuất gây hại**. Ngoài ra thì em cũng đã nhờ **chị em đang học đh luật kiểm tra thử thực tế** và nhận được phản hồi đồng tình với các nhận định, căn cứ trích dẫn; tuy nhiên về mặt học thuật nhóm vẫn ghi nhận rõ là chưa có biên bản ký thẩm định chính thức của luật sư hành nghề độc lập."

### Slide 11 · Phân tích 2 vai trò, Kiểm chứng căn cứ & Gợi ý sửa (14:00 – 15:45)
> "Đi vào tầng mô hình AI ở Slide 11, hệ thống giữ chất lượng và an toàn pháp lý qua 3 phần chính:
> - **Cột 1 — Phân tích theo vai trò:** Hệ thống đánh giá riêng theo lợi ích từng bên: **Người lao động** đạt **98,47% F1** (`0` bỏ sót) tập trung vào quyền lợi bị trả dưới sàn luật; **Doanh nghiệp** đạt **96,71% F1** (`1` bỏ sót) tập trung vào nguy cơ điều khoản vô hiệu hoặc bị xử phạt hành chính. Nhóm đã thử 3 phiên bản prompt và chốt phiên bản cân bằng nhất và ít sai sót nhất.
> - **Cột 2 — Kiểm chứng căn cứ pháp lý:** Nếu AI phát hiện rủi ro nhưng thiếu điều luật, hệ thống chạy thêm 1 lượt để tìm đúng điều luật cho loại rủi ro đó (`Evidence Followup`), sau đó đối chiếu mọi trích dẫn với kho 380 mục để loại sạch điều luật không có thật hoặc đã hết hiệu lực. Kết quả trên 212 thẻ sinh ra có **205 thẻ (96,7%) đủ căn cứ hợp lệ** (tương ứng `95,68%` Supported Macro-F1); 7 thẻ thiếu nguồn chỉ được đánh dấu `'Cần kiểm chứng'`, không kết luận vi phạm.
> - **Cột 3 — Gợi ý sửa & Chế độ Offline:** Thay vì để AI tự viết lại hợp đồng dễ sai pháp lý, nhóm dùng bộ mẫu sửa soạn sẵn theo từng điều luật (`draft_templates.py`), chỉ hiện khi đã xác định rõ điều luật vi phạm — đạt độ phủ **89,8% trên Dev (`184/205`)** và **88,2% trên hợp đồng mới (`30/34`)** với **0/40 đề xuất gây hại**. Ngoài ra hệ thống có chế độ chạy offline trên máy bằng **Qwen 4B** đạt **78,44% F1**, không tốn phí API."

### Slide 12 · Giao diện rà soát thực tế theo 2 vai trò (15:45 – 16:15 · 30 giây, không giảng code FE)
> "Trên màn hình là giao diện thực tế khi chạy cùng một hợp đồng ở hai vai trò khác nhau: bên trái là góc nhìn Người lao động, bên phải là góc nhìn Doanh nghiệp. Người dùng chỉ cần bấm vào từng thẻ rủi ro bên phải là câu chữ tương ứng bên trái tự động được tô sáng, kèm điều luật gốc và gợi ý sửa, sau đó có thể xuất thẳng ra báo cáo Word hoặc PDF. Lát nữa ở cuối buổi nhóm sẽ thao tác trực tiếp toàn bộ luồng này trên máy thật ạ."

### Slide 13 · Failure Cases Đã Tái Hiện & Cách Xử lý An toàn (16:15 – 17:45)
> "Bên cạnh các con số đạt cao, nhóm cũng muốn chia sẻ thẳng **4 tình huống lỗi thật** mà nhóm gặp trong lúc test, và cách hệ thống chọn xử lý an toàn thay vì làm liều:
>
> 1. **Sót che tên khi hợp đồng ghi kiểu `'Bên B: Nguyễn Văn An'`:** Ví dụ ở đầu hợp đồng có dòng *'Bên B: Nguyễn Văn An, CCCD: 001234..., SĐT: 0912...'*. Bộ lọc che sạch số CCCD và số điện thoại rồi, nhưng **riêng cái tên `'Nguyễn Văn An'`** đặt ngay sau chữ `'Bên B:'` lại bị lọt — vì quy tắc hiện tại đang bắt quen các nhãn như *'Ông/Bà:'* hay *'Họ và tên:'* chứ chưa bao gồm *'Bên B:'*. Vì biết trước giới hạn này, nhóm luôn hiện rõ cảnh báo trên giao diện lẫn file báo cáo để người dùng kiểm tra lại trước khi gửi, và đã ghi nhận bổ sung mẫu *'Bên A/B:'* ở bản tới.
>
> 2. **Phần chữ ký bị dính vào điều khoản cuối:** Ở cuối hợp đồng, nếu người soạn không chừa dòng trống giữa câu cuối cùng của điều khoản với dòng *'ĐẠI DIỆN BÊN A / BÊN B'*, bộ tách đoạn sẽ gom cả hai vào chung một khối (ví dụ đoạn `cl_0014`). Rất may là cách lưu vị trí ký tự tách biệt nên **không làm lệch chỗ tô sáng nguyên văn**, AI cũng tự hiểu và bỏ qua phần chữ ký khi chấm rủi ro — hướng sửa tiếp theo là thêm quy tắc tự nhận diện và tách riêng khối ký tên.
>
> 3. **Gặp điều khoản khó không có luật trực tiếp trong kho (7/212 thẻ, khoảng 3%):** Ví dụ một điều khoản bảo mật đặc thù, hay một câu phải suy luận chéo nhiều bước như ca `X07_EMPLOYER_cl_0009_6` mà trong 380 mục luật không có câu nào nói thẳng. Lúc này thay vì để AI đoán mò hoặc bịa số Điều cho có, hệ thống chủ động hạ thẻ về **'Nhận định cần kiểm chứng'**, ẩn mức rủi ro và ẩn luôn gợi ý sửa — với tinh thần *thà báo thiếu nguồn còn hơn tư vấn sai*.
>
> 4. **Người dùng tải PDF chụp ảnh hoặc file font cũ (TCVN3):** Chẳng hạn ai đó chụp ảnh tờ hợp đồng rồi xuất thành PDF, hoặc dùng file Word/PDF cũ kiểu font `.VnTime` mà khi bôi đen copy ra toàn ký tự lạ. Hệ thống sẽ báo từ chối ngay ở bước đọc file (`NO_EXTRACTABLE_TEXT` / `UNSUPPORTED_TEXT_ENCODING`). Nhóm cố tình **chưa bật OCR tự động**, vì chỉ cần OCR đọc nhầm một con số thôi — ví dụ `85%` lương thử việc thành `35%`, hay `36` tháng thành `86` tháng — thì kết luận pháp lý phía sau sẽ sai hoàn toàn."

### Slide 14 · Checklist 7 Yếu tố Đánh giá của Giảng viên (17:45 – 19:00)
> "Đối chiếu lại toàn bộ 7 yêu cầu đánh giá của môn học trên bảng này:
> 1. Bài toán và phạm vi: **Đạt** (HĐLĐ tiếng Việt DOCX/PDF có chữ, cổng `OI-03`, 2 vai độc lập).
> 2. Kiến trúc và bảo mật: **Đạt** (4 tầng theo `INV-04`, PII `100% / 98,41%` trên T1, RAM-only trả `410 Gone`).
> 3. Tách điều khoản (`≥ 85%`): **Đạt trên D2** (`90,66%` với `rules_v1.5` của bản demo Gemini; `92,49%` local Qwen; `88,79%` D1 content-only).
> 4. Kho luật đóng và truy xuất: **Đạt** (`372` mặc định → `candidate380`, Top-8 đạt `84,76%`).
> 5. Phân loại rủi ro (`≥ 80%`): **Vượt chuẩn** trên Data23 Dev (`97,52% / 95,68%`) và Unseen Holdout (`98,55%`).
> 6. Đồng thuận (`≥ 80%`): **Đạt bằng AI-Judge 40/40** (`97,5%` Core, `95,0%` Complete, `0` đề xuất hại) kèm rà soát sơ bộ của người học ngành luật đồng tình.
> 7. Sản phẩm E2E và thẩm định: **Đạt toàn bộ luồng E2E** (web mượt, xuất DOCX + PDF ~156 KB, dự phòng Offline Qwen) — chỉ còn 2 giới hạn nhóm nêu thẳng ở slide kết luận."

### Slide 15 · Kết luận: Đã Làm Được Gì, Giới Hạn & Hướng Phát Triển (19:00 – 20:30)
> "Tổng kết lại: ở cột bên trái, nhóm đã xây dựng hoàn chỉnh hệ thống rà soát hợp đồng chạy thông suốt trên cả file Word và PDF có chữ, phân tích độc lập 2 vai, xuất báo cáo Word/PDF và có chế độ dự phòng chạy offline 0đ bằng Qwen 4B.
>
> Nhờ kết hợp tìm kiếm đa nguồn, đồ thị điều luật và lớp kiểm chứng thay vì hỏi AI trực tiếp, độ chính xác nhận diện trên 18 hợp đồng phát triển (`36/36` phiên) tăng từ **65,92%** (bản nền Qwen) lên **85,03%** (Gemini ban đầu) rồi **97,52%** ở bản chốt kho 380; tỷ lệ thẻ **đủ căn cứ luật hợp lệ** vọt từ **50,28% lên 95,68%**, và giữ vững **98,55%** trên 6 hợp đồng mới. Hệ thống chặn 100% trích dẫn ngoài kho hoặc hết hiệu lực, phủ **89,8%** gợi ý sửa theo mẫu chuẩn an toàn, che thông tin cá nhân cục bộ và xóa sạch dữ liệu trên RAM (`410 Gone`) khi kết thúc phiên. Toàn bộ báo cáo kiểm thử đều công khai trên GitHub.
>
> Ở cột bên phải là **4 giới hạn hiện tại** và hướng phát triển tiếp theo:
> 1. **Mở rộng dữ liệu kiểm thử thực tế & thẩm định luật sư:** các con số hiện tại mới đo trên 18 hợp đồng phát triển, 6 hợp đồng mới và chấm chéo AI-as-a-Judge (kèm rà soát sơ bộ của người học luật). Hướng tới nhóm sẽ mở rộng kiểm thử trên nhiều hợp đồng thực tế đa ngành nghề hơn và mời luật sư hành nghề ký thẩm định chính thức.
> 2. **Hỗ trợ hợp đồng ký từ các năm trước (2022–2024):** kho hiện tại chỉ khóa luật còn hiệu lực giai đoạn 2026–2027, nên cần bổ sung kho văn bản cũ theo mốc thời gian để xét đúng luật tại thời điểm ký hợp đồng.
> 3. **Hỗ trợ PDF dạng ảnh scan:** hiện nhóm chặn để tránh OCR đọc nhầm số liệu pháp lý (như `85%` thành `35%`). Hướng tới sẽ tích hợp OCR tiếng Việt kèm **bước người dùng xác nhận lại các con số quan trọng** trước khi chấm rủi ro.
> 4. **Mở rộng quy mô thương mại:** chuyển lưu phiên từ RAM một máy sang `Redis` và hàng đợi `Queue` để phục vụ nhiều người dùng đồng thời và tự động cập nhật văn bản luật mới.
>
> Sau đây Nhóm 6 xin chuyển sang phần **Demo trực tiếp** trên hệ thống thật ạ."

---

## MẠCH 4 · DEMO TRỰC TIẾP & HỎI ĐÁP (20:30 – 30:00)

### Slide 16 · Demo Trực tiếp Sản phẩm (20:30 – 25:00 · 4,5 phút · Sang N5 thao tác, Đức Anh N2 dẫn)
- **20:30–21:15 (Bước 1 — Tải hợp đồng & Chọn vai):** Mở `http://127.0.0.1:5138` → bấm **"Bắt đầu kiểm tra"** → chọn vai **Người lao động** → thả hợp đồng mẫu (hoặc hợp đồng thầy đưa) → bấm **"Phân tích hợp đồng"**.
- **21:15–21:45 (Bước 2 — Tiến trình thật):** Chỉ hoạt họa soi hợp đồng và thanh tiến trình chạy theo từng chặng thật (`Đọc văn bản → Che PII → Truy xuất → Phân tích rủi ro`), chuyển cảnh mượt sang Kết quả.
- **21:45–23:15 (Bước 3 — Đối chiếu 2 cột & Xuất DOCX/PDF):** Lọc theo mức độ rủi ro → bấm 1 thẻ đủ căn cứ: chỉ highlight khớp từng ký tự bên trái, mở popup **Căn cứ pháp lý**, bấm **Sao chép đề xuất sửa** → chỉ 1 thẻ *Nhận định cần kiểm chứng* (nếu có) minh họa cơ chế không bịa luật → bấm **Xuất báo cáo DOCX** và **Xuất PDF**, mở nhanh file cho thầy xem nội dung đồng bộ với giao diện.
- **23:15–25:00 (Bước 4 — Đổi vai & Xóa RAM):** Bấm **Đổi vai ⇄** sang **Người sử dụng lao động** để chỉ góc nhìn chuyển sang rủi ro vô hiệu/xử phạt cho doanh nghiệp → bấm **Kết thúc phiên** xóa sạch phiên khỏi RAM trả mã `410 Gone`.

---

## BỘ TRẢ LỜI NHANH KHI THẦY HỎI SÂU (25:00 – 30:00 · Q&A)

1. **Tại sao chưa chấm bản 380 trên tập Test kín T1 / T2?**
   > "Thưa thầy, trên T1/T2 nhóm đã có báo cáo baseline cục bộ (`PII 100% / 98,41%`, `citation valid 100%`, `exact quote 100%`), còn bản nâng cấp `candidate380` chưa chạy LLM runner trên T1/T2 — đặc biệt tập T1 chỉ có 3 nhãn dương trên 747 điều khoản nên mẫu dương rất hẹp. Để không vi phạm kỷ luật mở T1/T2 ra tối ưu, nhóm tự xây tập độc lập **Unseen Holdout v1** gồm 6 hợp đồng mới hoàn toàn (4 DOCX + 2 PDF nhiều trang, 12 phiên thật) và đạt **98,55% Micro-F1**."
2. **Sao lúc thì thấy 372 lúc 380; lúc thì 90,66% lúc 92,49%?**
   > "Nhóm tách bạch rõ theo từng cấu hình trong `N6_FINAL_BENCHMARK_REPORT.md` ạ: nhánh `main` mặc định chạy kho 372 mục, còn bản demo hôm nay bật `candidate380` (380 mục). Tương tự, bản demo Gemini dùng bộ tách `rules_v1.5` đạt **90,66% D2**, còn **92,49%** thuộc nhánh mở rộng local `rules_v1.12_dev` trên Qwen — nhóm tuyệt đối không trộn số liệu hai cấu hình."
3. **Vì sao D1 chỉ 63,34% trong khi D2 đạt 90,66%?**
   > "D1 và D2 là cùng 4 văn bản nguồn, nhưng Gold D1 tách riêng **93 dòng ký hiệu trần** (`-`, `a)`) và gộp phần mở đầu ngược với D2. Khi đồng bộ quy ước mở đầu, **D1 content-only đạt 88,79%** (> 85%). Nhóm giữ `rules_v1.5` (90,66% D2) để không cắt vụn câu chữ đưa vào LLM."
4. **Điểm 97,52% khác gì 95,68% và 96,7% (205/212)?**
   > "`97,52%` là Actual Macro-F1 chấm việc nhận diện đúng loại rủi ro; `95,68%` là Supported Macro-F1 siết thêm điều kiện bắt buộc phải có trích dẫn hợp lệ trong kho đóng; còn `205/212 (96,7%)` là tỷ lệ thẻ đủ căn cứ trên tổng 212 thẻ AI sinh ra ở 36 phiên."
5. **Tại sao không nạp luôn 532 điều luật cho rộng?**
   > "Nhóm đã thử nghiệm trực tiếp kho 532 điều trên Qwen: nhiều điều ngoài trọng tâm gây nhiễu bước truy xuất làm Risk Macro-F1 tụt từ `78,44%` xuống `70,34%`. Vì vậy nhóm giữ nền `376` sạch rồi bổ sung đúng 4 điều thiếu để lên `380`, giúp Top-8 tăng lên `84,76%` mà không tụt ca nào."
6. **Gặp PDF scan ảnh hoặc mất mạng lúc bảo vệ thì xử lý sao?**
   > "Hệ thống chủ động từ chối PDF scan và font cũ TCVN3 để tránh OCR đọc sai số liệu pháp lý (`85% → 35%`); còn nếu mất mạng, hệ thống bật ngay **Ollama `qwen3.5:4b`** chạy 100% offline trên máy, đạt `78,44%` Macro-F1 với chi phí 0đ."
