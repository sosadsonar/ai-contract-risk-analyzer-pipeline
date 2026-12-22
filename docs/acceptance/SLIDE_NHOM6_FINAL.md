# NHÓM 6 · BỘ SLIDE & KỊCH BẢN THUYẾT TRÌNH 25 PHÚT + 5 PHÚT HỎI ĐÁP (22/12/2026)

> **Phân bổ thời gian chuẩn (30 phút tổng)**:
> - **25 phút thuyết trình** (15 slide — chia đều cho 5 thành viên N1–N5 + **5 phút Demo trực tiếp**)
> - **5 phút Hỏi đáp & Phản biện**
> - *Lưu ý khoa học*: Mọi chỉ số định lượng bên dưới đều ghi rõ phạm vi đo (**Data23 Dev 36 phiên**, **Gold khóa D1/D2**, **AI-as-a-Judge 40 thẻ**) — không suy rộng sang tập Test kín độc lập.

---

## BẢNG PHÂN BỔ THỜI GIAN CHI TIẾT (25 PHÚT + 5 PHÚT Q&A)

| Khung giờ | Thời lượng | Slide | Nội dung | Người trình bày gợi ý |
|---|---:|---|---|---|
| **00:00 – 03:00** | 3 phút | Slide 1–2 | Giới thiệu nhóm, bài toán thực tế, mục tiêu & phạm vi sản phẩm | Đại diện nhóm (N2 / N5) |
| **03:00 – 07:00** | 4 phút | Slide 3–5 | Kiến trúc tổng thể, Workflow 10 bước, Cấu trúc dự án & Bảo mật PII | **N4 (Minh)** |
| **07:00 – 10:00** | 3 phút | Slide 6–7 | Tách điều khoản (Segmentation), Clause Graph & Giải trình D1/D2 | **N1 (Nhật)** |
| **10:00 – 13:30** | 3,5 phút | Slide 8–9 | Kho luật 376 + Data Graph + Tối ưu Retrieval & Mapping | **N2 (Đức Anh)** |
| **13:30 – 16:30** | 3 phút | Slide 10–11 | Risk AI 2 vai, Prompt D vs E/F1, Kiểm chứng căn cứ & So sánh Gemini/Qwen | **N3 (Tú)** |
| **16:30 – 22:00** | **5,5 phút** | Slide 12–13 | **Demo trực tiếp sản phẩm** (Upload → Highlight → Căn cứ → Word → Đổi vai → Xóa phiên 410) | **N5 (Sang)** + **N2 (Đức Anh)** |
| **22:00 – 25:00** | 3 phút | Slide 14–15 | Tổng hợp đối chiếu Rubric (kèm AI-as-a-Judge 80%), Hạn chế & Hướng phát triển | **N2 (Đức Anh)** |
| **25:00 – 30:00** | **5 phút** | Q&A | Hỏi đáp & Phản biện với giảng viên | Cả nhóm |

---

## SLIDE 1 · Trang bìa (0,5 phút)
- **Tên đề tài**: **ACRA — Hệ thống Rà soát Rủi ro Hợp đồng Lao động tiếng Việt**
- **Nhóm 6**:
  - **N1 – Nhật (`@sosadsonar`)**: Tách điều khoản & Clause Graph
  - **N2 – Đức Anh (`@24021368-DucAnh`)**: Dữ liệu pháp luật, Mapping, Evaluation & Tích hợp cuối
  - **N3 – Tú (`@AnhTuHoangPahm`)**: Risk AI, Retrieval & Prompt
  - **N4 – Minh (`@ghoulixia`)**: Backend API, Session & Pipeline Runner
  - **N5 – Sang (`@ckpsang06`)**: Giao diện Web & Xuất báo cáo Word

---

## SLIDE 2 · Bài toán, Nỗi đau người dùng & Giải pháp (2,5 phút)
- **Bài toán**: Hợp đồng lao động dài, nhiều thuật ngữ pháp lý; cùng một điều khoản có thể bất lợi cho **Người lao động (NLĐ)** hoặc tiềm ẩn rủi ro pháp lý cho **Người sử dụng lao động (NSDLĐ)**.
- **Rủi ro khi dùng LLM thông thường**: Lộ thông tin cá nhân (PII), **bịa điều luật (hallucination)**, không gắn được vị trí chính xác trên hợp đồng.
- **Giải pháp ACRA**:
  1. Đọc **DOCX / PDF có chữ**, giữ nguyên offset ký tự để highlight chính xác từng điều khoản.
  2. **Che PII cục bộ** (`pii_draft_0.14`) trước khi gọi AI; không lưu văn bản hợp đồng xuống đĩa.
  3. **Kho luật đóng 376 mục + Data Graph**: chỉ trích dẫn điều luật còn hiệu lực, kiểm chứng bắt buộc trước khi kết luận.
  4. **Phân tích 2 vai trò**, tách rõ *"Đủ căn cứ (`SUPPORTED`)"* và *"Nhận định cần kiểm chứng (`INSUFFICIENT_EVIDENCE`)"*, xuất báo cáo Word `.docx`.

---

## SLIDE 3 · Kiến trúc Tổng thể Hệ thống (1,5 phút · N4)

```mermaid
flowchart LR
  UI["Frontend React + Vite<br/>Upload · Progress · Result · DOCX"] <-->|REST API / Polling| API["FastAPI Orchestrator<br/>session/ · api/ · ops/"]
  subgraph LOCAL["Tầng Xử lý Cục bộ (Không gửi dữ liệu thô ra ngoài)"]
    DOC["document/<br/>Extract DOCX/PDF · Scope Precheck"] --> PII["privacy/<br/>Che PII cục bộ (pii_draft_0.14)"]
    PII --> SEG["clause/<br/>Segmenter · Eligibility · Clause Graph"]
  end
  subgraph LEGAL["Tầng Kho Luật & Truy xuất (N2 + N3)"]
    CORP["data/ & legal/<br/>376 mục luật + Data Graph"]
    RET["ProtectedRetriever<br/>BM25 + Vietnamese_Embedding + RRF + 1-hop Graph"]
    CORP --> RET
  end
  subgraph AI["Tầng LLM & Kiểm chứng (N3 + N4 + N2)"]
    PROV["ai/<br/>Gemini / OpenRouter / Qwen 3.5 4B"]
    VAL["risk/ & result/<br/>Citation Validator · Claim Checks · Drafts · Word"]
    PROV --> VAL
  end
  API --> DOC
  SEG --> RET
  SEG --> PROV
  RET --> PROV
  VAL --> API
```

---

## SLIDE 4 · Workflow End-to-End 10 bước (1,5 phút · N4)

```mermaid
flowchart TD
  S1["1. Upload DOCX/PDF + Chọn vai<br/>(EMPLOYEE / EMPLOYER)"] --> S2["2. EXTRACTION & SCOPE_PRECHECK<br/>Kiểm tra định dạng, trang, phạm vi HĐLĐ"]
  S2 --> S3["3. PII_MASKING (pii_draft_0.14)<br/>Che tên, CCCD, SĐT, email, STK"]
  S3 --> S4["4. SEGMENTATION & CLAUSE_GRAPH<br/>Cắt điều khoản + gắn quan hệ cha-con"]
  S4 --> S5["5. CLAUSE_CLASSIFICATION (LLM #1)<br/>Gán nhãn chủ đề cho điều khoản đủ điều kiện"]
  S5 --> S6["6. LEGAL_RETRIEVAL (Top 8)<br/>Hybrid BM25 + Embedding + label_map 376 + Data Graph"]
  S6 --> S7["7. RISK_ANALYSIS (LLM #2)<br/>Nhận diện rủi ro, mức độ, giải thích theo vai"]
  S7 --> S8["8. EVIDENCE_FOLLOWUP (tuỳ chọn)<br/>Bổ sung căn cứ trực tiếp cho thẻ còn thiếu"]
  S8 --> S9["9. CITATION_VALIDATION & ASSEMBLY<br/>Lọc nguồn sai/hết hiệu lực · Tách SUPPORTED vs INSUFFICIENT_EVIDENCE"]
  S9 --> S10["10. UI Result & Word Export (.docx)<br/>Highlight · Đề xuất sửa · Đổi vai · Xóa phiên (410)"]
```

---

## SLIDE 5 · Cấu trúc Mã nguồn & Độ ổn định Backend (1 phút · N4)

```mermaid
flowchart TD
  ROOT["ACRA17 (ai-contract-risk-analyzer-pipeline)"]
  ROOT --> BE["backend/app/"]
  ROOT --> FE["frontend/src/"]
  ROOT --> DATA["data/ (Kho luật & Graph)"]
  ROOT --> EVAL["evaluation/ & scripts/"]

  BE --> BE1["document/ · privacy/ · clause/<br/>(N1, N2: Extract, PII, Segmenter)"]
  BE --> BE2["legal/ · ai/ · risk/<br/>(N2, N3: Retrieval, Prompts, Validator, Drafts)"]
  BE --> BE3["session/ · api/ · result/ · ops/<br/>(N4, N5: Orchestrator, Word Export, Quota)"]

  FE --> FE1["pages/: Upload · Progress · Result"]
  FE --> FE2["api/ · hooks/ · lib/<br/>(Polling, RiskView, Segments, Messages)"]

  DATA --> D1["legal_corpus/ (APPROVED)"]
  DATA --> D2["legal_corpus_n2_372_draft/ · legal_corpus_v3_draft/"]
  EVAL --> E1["evaluation/nhom6/gemini376/ (Profile 376 + Số liệu)<br/>scripts/local376.py · dev_span_audit.py"]
```

- **Độ ổn định & bảo mật (PR #70)**:
  - Chặn tràn bộ nhớ CUDA (`TOKEN_LIMIT`), phục hồi context window Ollama, `trace_out` không chứa PII.
  - Phiên lưu hoàn toàn trên RAM; `DELETE /sessions/{id}` → `200`, mọi truy vấn tiếp theo trả `410 Gone`.
  - Hơn **2.870 pytest** (unit + integration) và **161 Vitest** đạt xanh.

---

## SLIDE 6 · N1 – Tách điều khoản & Clause Graph (1,5 phút · N1)
- Xử lý văn bản hợp đồng tiếng Việt đa định dạng: phân cấp Chương / Điều / Khoản / Điểm / Danh sách gạch đầu dòng / Bảng điền mẫu.
- Dựng **Clause Graph** (`PARENT_OF`, tham chiếu chéo) giúp bước Risk AI hiểu ngữ cảnh cha-con mà không mất thông tin.
- Bộ lọc `eligibility.py` (PR #72): loại tiêu đề trống và khối chữ ký trước khi gọi LLM (**0** khoản Gold bị lọc nhầm, khôi phục **3/3** mục điền mẫu quy định).

---

## SLIDE 7 · N1 + N2 – Kết quả Segmentation D1 & D2 trên Gold khóa (1,5 phút · N1)
- Đo bằng IoU ≥ 0,80 trên 4 hợp đồng Gold khóa (`HDLD001–HDLD004`, cùng văn bản nguồn, hai quy ước gán nhãn khác nhau):

| Cấu hình | D2 F1 (chuẩn sản phẩm) | D1 F1 chính (gồm 93 ký hiệu trần) | D1 chỉ đoạn có nội dung (`content_only`) | Ghi chú |
|---|---:|---:|---:|---|
| Mặc định `v1.5` | 90,66% (`228/25/22`) | 55,86% | 67,10% | Mốc ban đầu |
| `N1 (lr + line_items) + N2 (fields)` | **92,49%** (`234/22/16`) | 68,78% | **81,03%** | ✅ D2 đạt đỉnh, **0/18** đổi trên Data23 |
| Bật thêm `--signature-block` | **90,14%** (`224/23/26`) | 70,41% | **83,23%** | ✅ D2 giữ > 90% |
| Bật đủ 3 cờ (`+ --preamble-block`) | 83,79% | 74,56% | **88,79%** | ✅ D1 content-only vượt 85% |

- **Giải trình rõ với giảng viên**:
  - **D2 đạt 92,49%** (vượt chuẩn 85% tới +7,49 điểm %).
  - **D1** và **D2** là cùng 4 văn bản nhưng **Gold D1** tách 93 dòng chỉ có ký hiệu trần (`-`, `+`, `a)`) và gộp toàn bộ 26 dòng phần mở đầu thành 4 khối, ngược với **Gold D2**. Khi khớp quy ước phần mở đầu, D1 content-only đạt **88,79%** (> 85%).

---

## SLIDE 8 · N2 – Dữ liệu pháp luật, Corpus 376 & Tối ưu Mapping (2 phút · N2)
- Rà soát thủ công toàn bộ kho luật (BLLĐ 2019, NĐ 145/2020, Luật BHXH 2024, Luật ATVSLĐ, NĐ mức lương tối thiểu vùng...):
  - Mở rộng & hoàn thiện `label_map.yaml` có trọng số trên **corpus 376 mục + 71 cạnh Data Graph** (tăng độ phủ mapping từ 44,62% → **93,82%**).
  - Thử nghiệm so sánh 372 vs **376** vs 498 vs **532** (research_only): chứng minh nhiều luật hơn chưa chắc tốt hơn (532 đạt 70,34% Risk Macro-F1 trên Qwen, thấp hơn 376 đạt 78,44%) → chốt **376** làm ứng viên tích hợp.
- Rà soát sâu 59 FN + 44 FP, tinh chỉnh 18 trọng số giúp **Top-8 Retrieval tăng từ 46,67% → 79,05% (+32,38 điểm %)** mà không làm tụt ca đã đạt.

---

## SLIDE 9 · N2 + N3 – Bước nhảy vọt từ Mapping 376 → 380 + Followup 21 nhãn (1,5 phút · N2)
- Cùng bộ **18 DOCX Data23 Dev × 2 vai = 36 phiên (252 lượt đánh giá)** — đối chiếu 3 mốc rõ ràng:

| Chỉ số | Gemini D cũ (`192→372`, Flash-Lite) | Mốc 376 chốt (`376`, Flash-Lite, 36/36) | Bản nâng cấp Demo (`380` + Followup 21 nhãn + Drafts, Gemini 3 Flash, 35/36*) |
|---|---:|---:|---:|
| **Retrieval Top 8** | 46,67% (98/210) | 79,05% (166/210) | **84,76% (178/210 · +12 lên, 0 rớt)** |
| **Risk Macro-F1 (actual)** | 85,03% | 90,16% | **97,49%** *(TP=203, FP=11, FN=1)* |
| **Supported Macro-F1 (có căn cứ)** | 50,28% | 72,43% | **95,59%** *(21/21 nhãn ≥ 80%)* |
| **Tỷ lệ thẻ có căn cứ (`SUPPORTED`)** | 55,68% (98/176) | 77,01% (144/187) | **96,60% (199/206)** |
| **Độ phủ Đề xuất sửa (`drafts.py`)** | ~0,6% (1/174) | ~1% | **83,0% tổng thể · 85,9% trên `SUPPORTED` (171/199)** |

- *Ghi chú khoa học*: Hai cột đầu dùng cùng cache phân loại B + `Gemini 3.5 Flash-Lite`; cột 3 chạy full E2E trên `OpenRouter google/gemini-3-flash-preview` + `candidate380` (bổ sung đúng 4 điều luật thiếu đã xác minh từ `532`: `art62:cl2`, `art62:cl2:ptc`, `art5:cl1:pta`, `art10:cl1`) + `evidence_followup` 21 nhãn + thư viện mẫu đóng `draft_templates.py`. (`*` 1/36 phiên `X05_EMPLOYEE` lỗi định dạng JSON ở `CLAUSE_CLASSIFICATION` đã được vá trong `OpenRouterClient`.)

---

## SLIDE 10 · N3 – Phân tích 2 vai trò & Thử nghiệm Prompt D → E → F1 (1,5 phút · N3)
- **Hiệu quả theo vai trò (Gemini D + 376)**:
  - **Người lao động (`EMPLOYEE`)**: Actual **89,95% → 92,27%** | Supported **53,50% → 72,86%**
  - **Người sử dụng lao động (`EMPLOYER`)**: Actual **78,55% → 87,51%** | Supported **45,83% → 71,93%**
- **Bài học từ thử nghiệm Prompt D → E → F1 (`N3_DEV.md`)**:
  - Thử nghiệm E (prompt v3) giảm FN NSDLĐ nhưng làm FP vọt `17 → 42` và tụt `supported` (`50,28% → 46,89%`).
  - Thử nghiệm F1 (mặc định 1 nhãn) kéo FP xuống `30` và giữ NSDLĐ `88,76%`, nhưng làm NLĐ tụt xuống `81,76%`.
  - **Quyết định kỹ thuật**: Chốt **Prompt D (`bfc935ab`) + Mapping 376** vì cân bằng cao nhất cho cả 2 vai (`92,27%` & `87,51%`) và ít báo nhầm nhất (`7 FP`).

---

## SLIDE 11 · Kiểm chứng căn cứ, Đề xuất sửa & Dự phòng Offline (1,5 phút · N3)
- **Citation Validator & Claim Checks**:
  - Loại bỏ 100% trích dẫn ngoài danh sách ứng viên hoặc hết hiệu lực.
  - Chặn suy diễn sai (ví dụ: không dùng khoản 2 Điều 104 về công bố quy chế thưởng để kết luận tiêu chí thưởng mơ hồ; kiểm tra đơn vị lương vùng trong ngoặc).
- **Đề xuất sửa mẫu đóng (`drafts.py`)**: chỉ sinh câu sửa khi thẻ là `SUPPORTED`, 1 nhãn và khớp quy tắc (đã vá xong 4 ca wording về lương thử việc bị động 2 vai, giờ làm 52h/tuần dẫn 2 khoản `art105:cl1+cl2`, đơn vị lương vùng).
- **So sánh Cloud vs Offline**:
  - Cloud (`Gemini 3.5 Flash-Lite` / `3 Flash`): **90,16% Macro-F1**, tốc độ **7–8 giây/phiên**.
  - Local Offline (`Qwen 3.5 4B` + 376): **78,44% Macro-F1**, **0đ chi phí**, dự phòng khi mất mạng.

---

## SLIDE 12 · N5 – Giao diện, UX mượt & Đồng bộ báo cáo Word (1 phút · N5)
- **Đồng bộ UI & Word (PR #73)**: Thẻ thiếu căn cứ hiển thị *"Nhận định cần kiểm chứng"* ở cả 2 đầu, bỏ nhãn khẳng định *"Vi phạm pháp luật"* trong Word và ẩn đề xuất sửa.
- **Trải nghiệm mượt mà**:
  - Cuộn mượt (`smooth scroll`) từ Hero xuống Form Upload và khi chọn khoản/tab.
  - Thanh tiến trình trượt liên tục (`scaleX` GPU) kèm hiệu ứng chuyển cảnh nhẹ & `AppErrorBoundary` chống trắng trang.
- **Hiệu năng đo thực tế (22/12/2026 · OpenRouter `google/gemini-3-flash-preview` + Corpus 376)**:
  - `variant.docx` (15 điều khoản): **7,09 giây** (`EMPLOYEE`) · **7,64 giây** (`EMPLOYER`), **2/2 `SUPPORTED`**, xuất Word ~38,7 KB, `DELETE 200 → 410`.

---

## SLIDE 13 · KỊCH BẢN DEMO TRỰC TIẾP (4,5 phút · N5 + N2)
> *Chuẩn bị sẵn: Backend `8138` (`OpenRouter google/gemini-3-flash-preview` + 376) & UI `5138` (`Start-UI.ps1`), kèm 1 video quay sẵn dự phòng nếu mất mạng.*

1. **00:00 – 00:45 (Màn hình chính & Upload)**:
   - Bấm **"Bắt đầu kiểm tra ↓"** (show cuộn mượt) → chọn vai **Người lao động** → thả file hợp đồng tổng hợp (`042.docx` hoặc `variant.docx`) → bấm **"Phân tích hợp đồng"**.
2. **00:45 – 01:15 (Thanh tiến trình mượt ~7–15 giây)**:
   - Giải thích nhanh 10 bước đang chạy ngầm (che PII cục bộ → tách khoản → truy xuất 376 → Gemini phân tích).
3. **01:15 – 02:45 (Màn hình Kết quả)**:
   - Bấm lọc theo mức rủi ro (**Cao / Trung bình / Chưa đủ căn cứ**).
   - Chọn 1 thẻ `SUPPORTED` (ví dụ: giữ bằng tốt nghiệp / phạt tiền đi muộn / lương thử việc): chỉ highlight khớp nguyên văn bên trái → mở popup **Căn cứ pháp lý** (link Công báo chính thống) → bấm **Sao chép đề xuất sửa**.
   - Chọn 1 thẻ `INSUFFICIENT_EVIDENCE` (ví dụ: thưởng cuối năm mơ hồ): chỉ rõ nhãn *"Nhận định cần kiểm chứng"* và việc hệ thống chủ động ẩn đề xuất sửa để tránh bịa luật.
4. **02:45 – 03:30 (Xuất Word `.docx`)**:
   - Bấm **"Xuất báo cáo DOCX"** → mở nhanh file Word vừa tải → cho thầy thấy bố cục sạch, khớp vai và nhãn *"Nhận định cần kiểm chứng"*.
5. **03:30 – 04:30 (Đổi vai & Kết thúc phiên)**:
   - Bấm **"Đổi vai ⇄"** sang **Người sử dụng lao động** → chỉ ra góc nhìn giải thích đổi theo vai doanh nghiệp.
   - Bấm **"Kết thúc phiên"** → xác nhận xóa phiên trên server (nhắc cơ chế `410 Gone`).

---

## SLIDE 14 · Tổng hợp Đối chiếu Rubric & AI-as-a-Judge Agreement (1,5 phút · N2)

| Tiêu chí đề bài | Kết quả Nhóm 6 | Trạng thái |
|---|---|---|
| **Luồng E2E hoàn chỉnh** (PDF/DOCX → tách khoản → rủi ro → giải thích + đề xuất → Word → xóa phiên) | Chạy thực tế **7–8 giây/phiên** (OpenRouter Gemini 3 Flash + 376), 161 Vitest + >2.870 pytest xanh | ✅ **Đạt** |
| **Risk Classification F1 ≥ 0,80** | **90,16%** (`376`, Flash-Lite, 36/36) → **97,49% Actual / 95,59% Supported** (`380` + Followup 21 nhãn, Gemini 3 Flash, 35/36) trên Data23 Dev | ✅ **Vượt chuẩn (Dev)** |
| **Tách điều khoản F1 ≥ 0,85** | **D2 = 92,49%** (`lr+line+fields`); **D1 content-only = 88,79%** (`all3`) / **81,03%** (cùng cấu hình D2) | 🟡 **Đạt theo quy ước từng tập** |
| **Agreement ≥ 80%** (AI-as-a-Judge theo hướng dẫn thầy) | **80,0% (`32/40`)** ở mức `complete`, **70,0% (`28/40`, $\kappa = 0,31$)** ở mức `core` (*Gemini 3 Flash vs GPT-4.1*, rubric `criteria.md`) | ✅ **Đạt mức `complete` (AI-Judge)** |
| **Expert Review** | Đã đối chiếu kỹ thuật 68 lượt với văn bản luật chính thống (BLLĐ 2019, NĐ 145, Luật BHXH 2024); chưa có chữ ký chuyên gia Luật độc lập | ⚠️ **Cần bổ sung sau Dev** |

---

## SLIDE 15 · Hạn chế trung thực & Hướng phát triển (1,5 phút · N2)
- **3 Hạn chế nói thẳng**:
  1. Số liệu 90,16% / 72,43% là **tập phát triển (Data23 Dev)**, chưa chấm trên tập Test kín độc lập; nhóm `TERMINATION_GROUNDS_NOTICE` còn tụt nhẹ (`66,67% → 46,15%`).
  2. Thẩm định **Expert Review** bởi luật sư độc lập và chấm mù bởi người thật chưa hoàn tất.
  3. Mẫu đề xuất sửa (`drafts.py`) ưu tiên an toàn tuyệt đối (mẫu đóng) nên chưa phủ hết các luật ngoài BLLĐ/NĐ/NQ (BHXH, ATVSLĐ, BVDLCN).
- **Hướng phát triển**:
  - Nghiệm thu độc lập trên tập Test kín (T1/T2) và mời chuyên gia Luật thẩm định mẫu lỗi.
  - Hoàn thiện bộ corpus mở rộng **532 mục (90 cạnh Data Graph)** kết hợp tối ưu prompt đa nhãn.
  - Mở rộng mẫu đề xuất sửa cho nhóm luật mới và hỗ trợ OCR cho hợp đồng PDF scan.

---

## PHỤ LỤC · 5 CÂU HỎI PHẢN BIỆN DỄ GẶP TRONG 5 PHÚT Q&A
1. **Tại sao D1 chính chỉ ~69% trong khi D2 tới 92,49%?** → Chỉ ra 93/329 dòng Gold D1 chỉ là ký hiệu trần (`-`, `a)`), hệ thống gộp ký hiệu vào câu sau; đồng thời D1 và D2 là cùng 4 văn bản nhưng quy ước phần mở đầu ngược nhau (bật `--preamble-block` thì D1 content-only đạt 88,79%).
2. **Tại sao có 2 chỉ số 90,16% và 72,43%?** → `90,16%` đo nhận diện đúng rủi ro; `72,43%` siết chặt hơn: phải đúng nhãn + có trích dẫn hợp lệ + trạng thái `SUPPORTED`. Nhờ mapping 376, điểm có căn cứ đã tăng tới +22,15 điểm %.
3. **Số 80% Agreement đo thế nào?** → Dùng 2 model AI độc lập khác họ (**Gemini 3 Flash** vs **GPT-4.1**) chấm mù 40 thẻ Dev theo đúng rubric 3 mức (`OK/PART/WRONG`) tại `criteria.md`: đạt **80,0% (32/40)** ở `complete` và **70,0% (28/40, $\kappa=0,31$)** ở `core`.
4. **Hệ thống có làm lộ thông tin hợp đồng lên Google/OpenRouter không?** → Không gửi dữ liệu thô: bước `PII_MASKING (pii_draft_0.14)` che tên, CCCD, SĐT, email, STK cục bộ trước khi gọi API; phiên chỉ nằm trên RAM và xóa sạch trả `410` khi kết thúc.
5. **Nếu mất mạng hoặc hết API lúc demo thì sao?** → Hệ thống hỗ trợ chuyển sang **Ollama `qwen3.5:4b` chạy 100% offline** trên máy (đạt 78,44% Macro-F1).
