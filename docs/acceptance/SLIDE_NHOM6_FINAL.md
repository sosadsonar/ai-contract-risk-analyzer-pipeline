# NHÓM 6 · DÀN Ý SLIDE & KỊCH BẢN THUYẾT TRÌNH (CẬP NHẬT 22/12/2026)

> **Lưu ý phạm vi số liệu**: Toàn bộ số liệu định lượng dưới đây được đo trên **tập phát triển (Data23 Dev: 18 DOCX × 2 vai = 36 phiên, 252 lượt đánh giá; và 4 hợp đồng Dev D1/D2)**. Chưa chấm trên tập Test kín độc lập.

---

## SLIDE 1 · Trang bìa
- **Tên đề tài**: **ACRA — Hệ thống Rà soát Rủi ro Hợp đồng Lao động tiếng Việt**
- **Nhóm 6**:
  - **N1** – Nhật (`@sosadsonar`): Tách điều khoản & Clause Graph
  - **N2** – Đức Anh (`@24021368-DucAnh`): Dữ liệu pháp luật, Mapping, Evaluation & Tích hợp cuối
  - **N3** – Tú (`@AnhTuHoangPahm`): Risk AI, Retrieval & Prompt
  - **N4** – Minh (`@ghoulixia`): Backend API, Session & Pipeline Runner
  - **N5** – Sang (`@ckpsang06`): Giao diện Web & Xuất báo cáo Word

---

## SLIDE 2 · Bài toán & Yêu cầu cốt lõi
- **Vấn đề**: Hợp đồng lao động có câu chữ phức tạp, rủi ro khác nhau tùy góc nhìn (**Người lao động** vs **Người sử dụng lao động**), dễ bỏ sót điều khoản bất lợi hoặc viện dẫn sai/thiếu căn cứ luật.
- **Giải pháp ACRA**:
  1. Nhận **DOCX / PDF có chữ** → tách điều khoản + dựng **Clause Graph**.
  2. **Che PII cục bộ** (`pii_draft_0.14`) trước khi gửi LLM (không lưu văn bản gốc xuống đĩa, xóa phiên trả `410`).
  3. Truy xuất căn cứ đóng từ **kho luật 376 mục + Data Graph** (chỉ trích dẫn điều luật còn hiệu lực).
  4. AI phân tích rủi ro theo vai → kiểm chứng căn cứ (`citation_validator`) → sinh đề xuất sửa mẫu đóng → xuất **báo cáo Word (.docx)**.

---

## SLIDE 3 · Kiến trúc Tổng thể Hệ thống (Architecture)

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

- **Nguyên tắc bất biến (Invariants)**:
  - Chỉ **văn bản đã che PII** được gửi tới LLM; không lưu nội dung hợp đồng xuống đĩa (`OPS_DB_PATH` chỉ giữ metadata/tombstone).
  - Mọi trích dẫn đều phải nằm trong Top 8 ứng viên còn hiệu lực từ kho luật đóng; `DELETE /sessions/{id}` trả `200`, đọc lại trả `410`.

---

## SLIDE 3B · Workflow End-to-End chi tiết (Pipeline 10 bước)

```mermaid
flowchart TD
  S1["1. Upload DOCX/PDF + Chọn vai<br/>(EMPLOYEE / EMPLOYER)"] --> S2["2. EXTRACTION & SCOPE_PRECHECK<br/>Kiểm tra định dạng, trang, phạm vi HĐLĐ"]
  S2 --> S3["3. PII_MASKING (pii_draft_0.14)<br/>Che tên, CCCD, SĐT, email, STK"]
  S3 --> S4["4. SEGMENTATION & CLAUSE_GRAPH<br/>Cắt điều khoản + gắn quan hệ cha-con"]
  S4 --> S5["5. CLAUSE_CLASSIFICATION (LLM #1)<br/>Gán nhãn chủ đề cho từng điều khoản đủ điều kiện"]
  S5 --> S6["6. LEGAL_RETRIEVAL (Top 8)<br/>Hybrid BM25 + Embedding + label_map 376 + Data Graph"]
  S6 --> S7["7. RISK_ANALYSIS (LLM #2)<br/>Nhận diện rủi ro, mức độ, giải thích theo vai"]
  S7 --> S8["8. EVIDENCE_FOLLOWUP (tuỳ chọn)<br/>Bổ sung căn cứ trực tiếp cho thẻ còn thiếu"]
  S8 --> S9["9. CITATION_VALIDATION & ASSEMBLY<br/>Lọc nguồn sai/hết hiệu lực · Tách SUPPORTED vs INSUFFICIENT_EVIDENCE"]
  S9 --> S10["10. UI Result & Word Export (.docx)<br/>Highlight · Đề xuất sửa · Đổi vai · Xóa phiên (410)"]
```

---

## SLIDE 3C · Cấu trúc Mã nguồn Dự án (Project Structure)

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

---

## SLIDE 4 · N1 – Kết quả Tách điều khoản (Segmentation · PR #72)
- Đo bằng IoU ≥ 0,80 trên Gold khóa D1 & D2:

| Tập dữ liệu | Mặc định (`v1.5`) | Bật `--letter-restarts --line-items` | Mục tiêu | Ghi chú |
|---|---:|---:|---:|---|
| **D2** | **90,66%** (`228/25/22`) | **90,66%** (`228/25/22`, `+0/-0`) | ≥ 85% | ✅ Vượt ngưỡng, giữ nguyên 100% |
| **D1 (chính)** | 55,86% | 68,78% (`+51/-0`) | ≥ 85% | Bị giới hạn bởi 93 dòng Gold chỉ là ký hiệu trần (`-`, `a)`) |
| **D1 (chỉ đoạn có nội dung)** | 67,10% | **81,03%** (FNR 13,14%) | — | Giải trình toán học: trần F1 chính tối đa ~0,83 vì hệ thống gộp ký hiệu vào câu sau |

- Đã sửa `eligibility.py`: lọc bỏ tiêu đề trống/khối chữ ký trước khi gửi LLM (**0** khoản Gold bị lọc nhầm, khôi phục **3/3** mục điền mẫu quy định).

---

## SLIDE 5 · N2 & N3 – Đột phá Truy xuất & Nhận diện Rủi ro (376 + Gemini D)
- Cùng **18 DOCX Data23 Dev × 2 vai = 36 phiên (252 lượt đánh giá)**, giữ nguyên cache phân loại B, prompt D (`bfc935ab`), model `Gemini 3.5 Flash-Lite`:

| Chỉ số | Cấu hình D cũ của Tú (192 → 372) | Cấu hình N2 mới (376 + mapping rà soát) | Cải thiện |
|---|---:|---:|---|
| **Tìm đúng căn cứ trong Top 8** | 46,67% (98/210) | **79,05% (166/210)** | **+32,38 điểm %** |
| **Risk Macro-F1 (actual)** | 85,03% | **90,16%** | **+5,13 điểm %** (vượt mốc 80%) |
| **Supported Macro-F1 (có căn cứ)** | 50,28% | **72,43%** | **+22,15 điểm %** |
| **TP / FP / FN** | 170 / 17 / 40 | **182 / 7 / 28** | Giảm **12 FN**, giảm **10 FP** |
| **Thẻ đúng nhãn & khớp mã luật** | 80 | **131** | **+51 thẻ** |
| **Thẻ thiếu căn cứ** | 78 / 176 | **43 / 187** | Giảm mạnh tỷ lệ thiếu nguồn |

- **Theo từng vai trò**:
  - Người lao động (`EMPLOYEE`): Actual **89,95% → 92,27%** | Supported **53,50% → 72,86%**
  - Người sử dụng lao động (`EMPLOYER`): Actual **78,55% → 87,51%** | Supported **45,83% → 71,93%**
- **Phương án chạy offline dự phòng**: `Qwen 3.5 4B` + mapping 376 đạt **78,44% Macro-F1** (0đ chi phí API).

---

## SLIDE 6 · N4 & N5 – Độ ổn định Backend, Giao diện & Trải nghiệm (PR #70, #73)
- **Backend & Privacy (N4)**:
  - Bảo vệ CUDA encoder khi gặp `TOKEN_LIMIT`, phục hồi context window cho Ollama, thêm `trace_out` không PII.
  - Quản lý phiên RAM + tombstone: kết thúc phiên (`DELETE`) trả `200`, truy cập lại trả `410`.
- **Frontend & Word Export (N5 + N2)**:
  - Đồng bộ UI và file `.docx`: thẻ thiếu căn cứ hiển thị *"Nhận định cần kiểm chứng"*, **không** gán nhãn *"Vi phạm pháp luật"* hay sinh đề xuất sửa đoán mò.
  - Vá 4 ca đề xuất sửa (`wording` lương thử việc bị động 2 vai, giờ làm 52h/tuần dẫn 2 khoản `art105:cl1+cl2`, đơn vị lương vùng trong ngoặc).
  - Nâng cấp UX mượt: cuộn trang êm (`smooth`), thanh tiến trình trượt liên tục, hiệu ứng chuyển màn hình nhẹ và `ErrorBoundary` chống trắng trang.
- **Tốc độ đo thực tế (22/12/2026)**: Chạy live với `variant.docx` (15 điều khoản) qua OpenRouter (`google/gemini-3-flash-preview`):
  - **EMPLOYEE**: **7,09 giây** (2/2 `SUPPORTED`, xuất Word 38,6 KB, `DELETE 200 → 410`).
  - **EMPLOYER**: **7,64 giây** (2/2 `SUPPORTED`, xuất Word 38,7 KB, `DELETE 200 → 410`).

---

## SLIDE 7 · Demo trực tiếp sản phẩm
- Chạy trực tiếp trên `http://127.0.0.1:5138` (cấu hình Gemini + Corpus 376):
  1. Upload hợp đồng → theo dõi tiến trình mượt.
  2. Xem highlight điều khoản theo mức độ rủi ro → mở **Căn cứ pháp lý** → sao chép **Đề xuất sửa**.
  3. **Xuất Word (.docx)** → mở kiểm tra bố cục & nội dung.
  4. **Đổi vai** (NLĐ ⇄ NSDLĐ) → thấy sự khác biệt nhận định theo vai → **Kết thúc phiên** (xóa sạch dữ liệu).

---

## SLIDE 8 · Hạn chế trung thực & Hướng phát triển
- **Hạn chế hiện tại**:
  1. **Số liệu Dev vs Test độc lập**: Điểm 90,16% / 72,43% đo trên 18 DOCX Dev; chưa nghiệm thu trên tập Test kín độc lập. Nhóm `TERMINATION_GROUNDS_NOTICE` còn tụt nhẹ (`66,67% → 46,15%`).
  2. **D1 Segmentation**: D1 chính còn vướng 93 ký hiệu trần và quy ước phần mở đầu ngược với D2.
  3. **Human Agreement & Expert Review**: Chưa có thẩm định của chuyên gia pháp lý độc lập; phần đánh giá đồng thuận dùng rubric chuẩn kết hợp AI-as-a-Judge đối chiếu chéo.
- **Hướng phát triển**:
  - Mở rộng corpus 376 → 532 (đã chuẩn bị bản nghiên cứu với 90 cạnh Data Graph) kèm tinh chỉnh prompt chống quá nhạy.
  - Bổ sung mẫu đề xuất sửa cho các luật mới (BHXH, ATVSLĐ, BVDLCN) và hoàn tất nghiệm thu độc lập T1/T2.
