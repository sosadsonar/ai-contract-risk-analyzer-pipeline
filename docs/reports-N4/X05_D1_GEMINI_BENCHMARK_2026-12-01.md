# Báo cáo Benchmark End-to-End D1 (`X-05`) & Đánh giá Hiệu năng–Chi phí Tuần 6–7 (Người 4)

- **Ngày thực hiện:** 01/12/2026
- **Người thực hiện:** Nguyễn Huy Minh (N4 — Backend, Hệ thống & Tích hợp)
- **Model đo:** `gemini-3.5-flash-lite` — **Gói Free (Free Tier, `APP_ENV=dev`)**
- **Commit mã nguồn:** `1494b8267f6658895ddc3cdfbd8d4348f7af1612` (`main`)
- **Version pins cố định trong suốt lượt đo:**
  - `extraction_version`: `extract_docx_v2`
  - `clause_taxonomy_version`: `clause_taxonomy_v03` (`clause_prompt_version`: `clause_prompt_v1+v05+fb57629b`)
  - `risk_taxonomy_version`: `risk_taxonomy_v01` / `severity_rubric_version`: `severity_v01` (`risk_prompt_version`: `risk_prompt_v2+risk_taxonomy_v01+3dc0065b`)
  - `corpus_version`: `legal_corpus_2026-11-14_v02` / `data_graph_version`: `data_graph_2026-11-13_v02`
  - Cấu hình TDD mặc định: `CLAUSE_BATCH_SIZE=20`, `RISK_BATCH_SIZE=6`, `LLM_PARALLELISM=2`, `LLM_TIMEOUT_SECONDS=30`, `LLM_AUTO_RETRY=1`, `TEMPERATURE=0.0`, `DATA_GRAPH_ENABLED=true`, `CLAUSE_GRAPH_ENABLED=true`

> **Tuyên bố minh bạch phạm vi đo (SRS DEC-19, NFR-SEC-06):**
> 1. Lượt đo này chạy trên **Gemini Free Tier (`APP_ENV=dev`)** với bộ dữ liệu **D1 đã de-identify (`HDLD001–004`, hash khớp `v06-rc1`)** và toàn bộ nội dung đều đi qua bước `PII_MASKING` trước khi gọi LLM.
> 2. Số lượng **token vào/ra (`in_tokens`, `out_tokens`)** và **số call** chỉ phụ thuộc vào prompt, dữ liệu và model `gemini-3.5-flash-lite`, nên **dùng được trực tiếp để tính mô hình chi phí Paid Tier**.
> 3. Do gói Free giới hạn tốc độ khoảng **15 RPM (request/phút)**, lượt chạy ban đầu với khoảng nghỉ 6 giây giữa các phiên bị lỗi `429` từ phiên thứ 2. Để đo đúng thời gian xử lý thực của từng phiên mà không làm méo đồng hồ đo, các phiên còn lại được chạy với **khoảng nghỉ 62 giây đặt ngoài hàm `analyze()`**. Số đo `p50/p90` dưới đây phản ánh tốc độ thực của `gemini-3.5-flash-lite` khi không bị chạm trần RPM; khi chuyển sang **Paid Tier** cho demo MS-3 cần chạy xác nhận lại 1 lượt nhanh.

---

## 1. Giải thích thuật ngữ & công thức đọc bảng số liệu

| Thuật ngữ | Ý nghĩa dễ hiểu |
|---|---|
| **Tập D1 (`HDLD001–004`)** | 4 hợp đồng lao động tiếng Việt dùng để phát triển/tối ưu (BRD §8.2). `HDLD004` là file `.docx` gốc; `HDLD001–003` gốc là `.doc` (ngoài phạm vi upload) nên được đóng gói text snapshot đã kiểm hash vào DOCX trong RAM (`word_text_snapshot_as_docx`) để đi qua đúng đường extractor. |
| **`LLM #1` (Clause Classification)** | Lượt gọi LLM thứ nhất: chia các điều khoản đủ điều kiện theo lô 20 điều (`CLAUSE_BATCH_SIZE=20`) để gán 1–3 nhãn loại điều khoản (**không** gửi vai trò). |
| **`LLM #2` (Risk Analysis)** | Lượt gọi LLM thứ hai: chia theo lô 6 điều (`RISK_BATCH_SIZE=6`), gửi kèm vai trò (`EMPLOYEE`/`EMPLOYER`), điều khoản liên quan từ Clause Graph và danh mục điều luật ứng viên từ BM25 + Data Graph. |
| **`in_tokens` / `out_tokens`** | Số token đầu vào (prompt + văn bản đã che + điều luật ứng viên) và đầu ra (JSON kết quả + **thinking tokens** của Gemini được tính vào output theo chính sách giá Google). |
| **`p50` (trung vị) & `p90` (phân vị 90)** | Tính theo chuẩn nearest-rank: 50% (hoặc 90%) số phiên hoàn tất nhanh hơn hoặc bằng mốc này. Mục tiêu NFR-PERF-01 là **90% lượt chạy ≤ 120 giây**; ngưỡng kích hoạt tối ưu TDD §17.6 là **100 giây**. |
| **`LLM_PARALLELISM = 2`** | Chạy song song tối đa 2 lô LLM cùng lúc, giúp giảm thời gian chờ mạng gần một nửa so với chạy tuần tự. |
| **`SUPPORTED` vs `INSUFFICIENT_EVIDENCE`** | Rủi ro có điều luật dẫn chứng hợp lệ trong kho luật đóng (`SUPPORTED`, có mức độ `HIGH/MEDIUM/LOW`) so với rủi ro chưa đủ căn cứ trong kho luật hiện hành (`INSUFFICIENT_EVIDENCE`, `severity=null`, `citation_ids=[]` — chống bịa luật theo INV-06/07 & BR-15). |
| **`SESSION_CALL_RESERVE`** | Số call tối thiểu còn lại trong ngày để cho phép nhận **phiên mới** (công thức OI-05: `ceil(1.2 × max(calls_max, 33))`, trong đó `33 = ceil(150/20) + ceil(150/6)` là trần không retry của hợp đồng tối đa 150 điều khoản). |
| **`DAILY_LLM_CALL_QUOTA`** | Tổng giới hạn số call/ngày (UTC) để kiểm soát ngân sách vận hành `$5` (BRD DEC-09). Đây là giới hạn đếm call, không phải hard USD cap vì retry của phiên đã nhận vẫn chạy tiếp. |

---

## 2. Kết quả chi tiết theo từng hợp đồng & vai trò (8/8 phiên hoàn tất)

Tất cả **8/8 phiên** (`4 HĐ × 2 vai trò`) đều đạt trạng thái **`COMPLETED`** với **`schema_errors = 0`** (100% đầu ra khớp JSON Schema `final_result_v1`), **`needs_review = 0`**, và **0 lỗi `schema_invalid`**.

| Hợp đồng & Vai trò | Nguồn | Điều khoản | Tổng thời gian (s) | Calls (LLM1+LLM2) | LLM #1 Tokens (In / Out) | LLM #2 Tokens (In / Out) | Tổng Tokens (In / Out) | Risks (`SUP` / `INS`) | Lỗi / Retry | Chi phí Paid quy đổi ($) |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|
| **HDLD001** — `EMPLOYEE` | snapshot DOCX | 64 | `11.47` | `9` (`2+7`) | `3,976` / `1,699` | `41,324` / `1,421` | `45,300` / `3,120` | `9` (`0` / `9`) | `0` | `$0.02139` |
| **HDLD001** — `EMPLOYER` | snapshot DOCX | 64 | `10.89` | `9` (`2+7`) | `3,976` / `1,652` | `41,214` / `937` | `45,190` / `2,589` | `6` (`0` / `6`) | `0` | `$0.02003` |
| **HDLD002** — `EMPLOYEE` | snapshot DOCX | 60 | `12.05` | `9` (`2+7`) | `3,957` / `1,694` | `42,820` / `1,646` | `46,777` / `3,340` | `10` (`2` / `8`) | `0` | `$0.02238` |
| **HDLD002** — `EMPLOYER` | snapshot DOCX | 60 | `10.31` | `9` (`2+7`) | `3,957` / `1,680` | `42,918` / `758` | `46,875` / `2,438` | `4` (`3` / `1`) | `0` | `$0.02016` |
| **HDLD003** — `EMPLOYEE` | snapshot DOCX | 50 | `13.83` | `12` (`5+7`)* | `5,797` / `1,381` | `51,521` / `705` | `57,318` / `2,086` | `4` (`0` / `4`) | `2× 429` | `$0.02241` |
| **HDLD003** — `EMPLOYER` | snapshot DOCX | 50 | `12.20` | `10` (`3+7`) | `5,797` / `1,046` | `51,541` / `275` | `57,338` / `1,321` | `1` (`0` / `1`) | `0` | `$0.02050` |
| **HDLD004** — `EMPLOYEE` | `.docx` gốc | 68 | `13.82` | `11` (`3+8`) | `5,084` / `2,103` | `51,110` / `370` | `56,194` / `2,473` | `1` (`1` / `0`) | `0` | `$0.02304` |
| **HDLD004** — `EMPLOYER` | `.docx` gốc | 68 | `13.08` | `11` (`3+8`) | `5,084` / `2,028` | `51,110` / `1,038` | `56,194` / `3,066` | `7` (`0` / `7`) | `0` | `$0.02452` |
| **Tổng / Trung bình (8 phiên)** | — | **50–68** | **TB `12.21s`** | **`80` (TB `10.0`)** | **`37,628` / `13,283`** | **`373,558` / `7,150`** | **`411,186` / `20,433`** | **`42` (`6` / `36`)** | **`2` (`2.5%`)** | **`$0.17444` (TB `$0.02180`)** |

*\*Ghi chú:* Phiên `HDLD003 EMPLOYEE` có 3 lô Classify theo kế hoạch + 2 lần retry tự động do chạm `http:429` của gói Free ở lượt chạy đầu → tổng `5` call LLM #1; hệ thống tự backoff và hoàn tất hợp lệ sau `13.83s`.

**Quan sát chức năng nổi bật:**
- **Phân hóa rõ theo vai trò:** Cùng một hợp đồng nhưng góc nhìn rủi ro khác nhau rõ rệt (ví dụ `HDLD002`: `10` rủi ro cho NLĐ vs `4` cho NSDLĐ; `HDLD004`: `1` cho NLĐ vs `7` cho NSDLĐ).
- **Chống bịa điều luật hoạt động đúng (INV-06/07 & BR-15):** Trong 42 rủi ro, có 6 rủi ro gắn citation hợp lệ từ kho luật `legal_corpus_2026-11-14_v02` (`SUPPORTED`), 36 rủi ro còn lại tự hạ về `INSUFFICIENT_EVIDENCE` (`severity=null`, `citation_ids=[]`) thay vì bịa điều luật.

---

## 3. Phân rã thời gian theo từng Stage (gộp 8 phiên D1)

| Stage trong Pipeline | Loại xử lý | `min` (ms) | `p50` (ms) | `p90` (ms) | `max` (ms) | Tỷ trọng tại `p50` |
|---|---|---:|---:|---:|---:|---:|
| `EXTRACTION` | Local (DOCX/NFC) | `44.44` | `98.00` | `150.66` | `150.66` | `0.81%` |
| `SCOPE_PRECHECK` | Local (`scope_rules_v2`) | `0.66` | `1.26` | `1.84` | `1.84` | `0.01%` |
| `PII_MASKING` | Local (`pii_draft_0.5`) | `5.30` | `8.22` | `10.83` | `10.83` | `0.07%` |
| `SEGMENTATION` | Local (`rules_v1.3`) | `1.99` | `2.68` | `3.73` | `3.73` | `0.02%` |
| `CLAUSE_GRAPH` | Local (in-memory) | `1.07` | `1.53` | `2.13` | `2.13` | `0.01%` |
| **`CLAUSE_CLASSIFICATION`** | **LLM #1 (Gemini)** | **`3,152.51`** | **`3,721.38`** | **`6,360.86`** | **`6,360.86`** | **`30.90%`** |
| `LEGAL_RETRIEVAL` | Local (BM25 + Data Graph) | `37.07` | `45.07` | `70.58` | `70.58` | `0.37%` |
| **`RISK_ANALYSIS`** | **LLM #2 (Gemini)** | **`7,027.53`** | **`7,482.94`** | **`8,468.90`** | **`8,468.90`** | **`62.12%`** |
| `CITATION_VALIDATION` | Local (closed corpus) | `0.13` | `0.44` | `1.29` | `1.29` | `<0.01%` |
| `ASSEMBLY` | Local (`final_result_v1`) | `0.30` | `0.45` | `0.80` | `0.80` | `<0.01%` |
| **Tổng toàn luồng (`total`)** | **End-to-End** | **`10,306.29` (`10.31s`)** | **`12,045.01` (`12.05s`)** | **`13,826.72` (`13.83s`)** | **`13,826.72` (`13.83s`)** | **`100%`** |

- Toàn bộ 8 bước chạy cục bộ cộng lại chỉ mất **`~157 ms` (`0.16s`, chiếm `1.3%` tổng thời gian)** → xác nhận hệ thống local không tạo nút cổ chai CPU và không ảnh hưởng độ trễ polling `GET /status` (`≤ 2s`, NFR-PERF-02).
- `93%` thời gian nằm ở 2 lượt chờ mạng LLM (`LLM #1` ~31% + `LLM #2` ~62%).

---

## 4. Tỷ trọng Token giữa LLM #1 và LLM #2 (dữ liệu đo thật lần đầu)

Trước lượt đo này, `OPEN_ISSUES_HANDLE_v4.md §2.3` mới chỉ có số token của LLM #1 từ N1 và phải giả định LLM #2 tốn gấp `3×–10×` LLM #1. Số liệu đo thật trên 8 phiên cho thấy:

| Bước LLM | Tổng calls | Tổng Input tokens | Tỷ trọng Input | Tổng Output tokens | Tỷ trọng Output | Tổng Tokens | Chi phí Paid quy đổi ($) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **LLM #1 (Classify)** | `22` | `37,628` | `9.15%` | `13,283` | `65.01%` | `50,911` (`11.79%`) | `$0.04450` (`25.5%`) |
| **LLM #2 (Risk)** | `58` | `373,558` | `90.85%` | `7,150` | `34.99%` | `380,708` (`88.21%`) | `$0.12994` (`74.5%`) |
| **Tỷ số `LLM #2 / LLM #1`** | **`2.64×`** | **`9.93×`** | — | **`0.54×`** | — | **`7.48×`** | **`2.92×`** |

- **Giải thích:** Input của LLM #2 lớn gần gấp 10 lần LLM #1 vì mỗi lô 6 điều khoản phải đính kèm danh mục điều luật ứng viên (`candidate catalog` dedupe), định nghĩa 21 nhãn risk taxonomy và ngữ cảnh liên quan từ Clause Graph. Ngược lại, output của LLM #2 lại nhỏ hơn vì D1 là hợp đồng mẫu tương đối sạch nên chỉ trả phần tử cho các điều khoản có rủi ro.
- **Kết quả khớp sát mô hình lý thuyết:** Tổng token LLM #2 gấp **`7.48×`** LLM #1 — rơi chính giữa khoảng dự phóng `3×–10×` trước đây.

---

## 5. Mô hình Chi phí Paid Tier & Đề xuất chốt OI-05 (`DAILY_LLM_CALL_QUOTA`, `SESSION_CALL_RESERVE`)

- **Bảng giá tham chiếu chính thức của Google (`ai.google.dev/gemini-api/docs/pricing`, xác minh ngày 01/12/2026) cho `gemini-3.5-flash-lite` Paid Tier Standard:**
  - Input: **`$0.30 / 1M tokens`**
  - Output (bao gồm thinking tokens): **`$2.50 / 1M tokens`**
  - *(Ghi chú: Chi phí thực tế của lượt đo này trên gói Free là `$0.00`; các giá trị dưới đây là quy đổi tương đương nếu chạy trên gói Paid.)*

| Chỉ số chi phí quy đổi | Kịch bản chuẩn (giá Google `$0.30 / $2.50`, đo thực D1) | Kịch bản bảo thủ (hợp đồng nhiều rủi ro: output gấp 2×) |
|---|---:|---:|
| Chi phí trung bình / 1 phiên D1 | **`$0.0218`** (~2.18 xu) | `$0.0282` |
| Chi phí phiên đắt nhất (`p90/max` D1) | **`$0.0245`** (`HDLD004 EMPLOYER`) | `$0.0322` |
| Chi phí tối đa / 1 LLM call | **`$0.00249`** (`$0.02238 / 9 calls`) | `$0.00320` |
| Số phiên D1 tối đa trong ngân sách vận hành **`$5.00`** | **~204 – 229 phiên** | ~155 – 177 phiên |
| Chi phí nếu chạm trần **`DAILY_LLM_CALL_QUOTA = 300` calls/ngày** | **`$0.65 – $0.75 / ngày`** (~30 phiên/ngày) | **`$0.96 / ngày`** |
| Số call/ngày cho phép nếu chia `$5.00` cho **5 ngày** diễn tập + demo (`$1.00/ngày`) | `floor($1.00 / $0.00249) = 401 calls/ngày` | `floor($1.00 / $0.00320) = 312 calls/ngày` |

### Đề xuất chốt thông số OI-05 (để N3 + nhóm ký xác nhận)
1. **`SESSION_CALL_RESERVE = 40`:** Theo công thức OI-05 §2.5 `ceil(1.2 × max(calls_max_observed, 33)) = ceil(1.2 × max(12, 33)) = 40` → **khớp tuyệt đối giá trị tạm `40`**.
2. **`DAILY_LLM_CALL_QUOTA = 300`:** Ở mức chi phí thực tế `$0.00218–$0.00249/call`, trần `300 calls/ngày` chỉ tốn khoảng **`$0.65–$0.75/ngày`** (ngay cả khi hợp đồng thực có nhiều rủi ro hơn gấp đôi cũng chỉ `~$0.96/ngày`) → an toàn tuyệt đối trong ngân sách `$5.00` cho 5 ngày diễn tập + demo, tương đương ~27–33 phiên D1 mỗi ngày → **đề xuất giữ nguyên `300`**.
3. **Điều kiện đóng hẳn OI-05:** N3 và nhóm xác nhận đề xuất trên + chạy 1 lượt kiểm chứng nhanh bằng Paid Tier khi bật tài khoản trả phí cho demo MS-3 (theo `DEC-19`).

---

## 6. Đánh giá Tuần 7 — Tối ưu hiệu năng (TDD §17.6) & Cấu hình Demo (`X-06` Localhost)

### 6.1 Đánh giá thang tối ưu hiệu năng TDD §17.6 (ngưỡng 100s)
- Trên tập D1 (50–68 điều khoản, 5–6 đợt gọi song song ở `LLM_PARALLELISM=2`), **`p90 = 13.83s`** — **nhanh gấp 8.7 lần** ngưỡng NFR-PERF-01 (`120s`) và thấp hơn rất xa mốc kích hoạt tối ưu `100s`.
- **Ngoại suy bảo thủ cho hợp đồng dài 15 trang chạm trần `MAX_CLAUSES = 150`:**
  - Số lô tối đa không retry: `ceil(150/20) = 8` lô Classify (`4` đợt song song) + `ceil(150/6) = 25` lô Risk (`13` đợt song song) = **`17` đợt song song** (gấp `17 / 6 = 2.83×` số đợt của `HDLD004` tại `13.82s`).
  - Thời gian dự phóng: `13.82s × (17 / 6) ≈ 39.2 giây` (kể cả cộng thêm 20% dự phòng retry vẫn `~47 giây << 100 giây`).
- **Kết luận Tuần 7:** **GIỮ NGUYÊN cấu hình mặc định TDD** (`CLAUSE_BATCH_SIZE=20`, `RISK_BATCH_SIZE=6`, `LLM_PARALLELISM=2`, `LLM_TIMEOUT_SECONDS=30`). **Không cần** thực hiện các bước đánh đổi chất lượng F1 (tăng `LLM_PARALLELISM` lên 4, giảm ngữ cảnh Clause Graph hay tăng batch Risk 6→8) ở TDD §17.6.

### 6.2 Chốt cấu hình Demo cho phương án Localhost (`X-06`)
- Nhóm đang chạy **localhost** (không chọn cloud hosting), đã có kiểm thử tự động chặn `WEB_CONCURRENCY > 1`, thiếu từng biến env và corpus `DRAFT` trong `tests/unit/test_demo_fail_fast.py` (PR #42), cùng thực nghiệm restart Uvicorn 1-worker (`INV-09`).
- Bộ biến môi trường demo đề xuất (`gemini-3.5-flash-lite`, `300/40`, bảng giá Google chính thức `0.30/2.50`) đã được cập nhật vào `docs/reports-N4/DEMO_RUNBOOK_N4.md`.

---

## 7. Giới hạn cần nêu rõ khi báo cáo

1. **Gói Free vs Gói Paid (`DEC-19`):** Kết quả trên đo bằng **Gemini Free Tier** (`15 RPM`, nên cần khoảng nghỉ 62s giữa các phiên để tránh lỗi `429`). Demo chính thức MS-3 và đánh giá T1/T2 (MS-4) bắt buộc dùng **Gemini Paid Tier** (RPM cao hơn nhiều và không bị điều khoản huấn luyện của gói Free).
2. **Định dạng đầu vào D1:** `HDLD001–003` được chuyển từ text snapshot sang DOCX trong RAM; chỉ `HDLD004` là file `.docx` gốc. Chưa có hợp đồng PDF 15 trang thật trong lượt đo này (số `39.2s` cho 15 trang là ngoại suy tuyến tính theo số đợt gọi).
3. **Chưa đánh giá độ chính xác AI (M1–M8):** Báo cáo này thuộc phạm vi **X-05 (hiệu năng, số call, token, chi phí và tuân thủ schema)** của N4; chất lượng phân loại và độ chính xác pháp lý (M1–M10) do harness đánh giá của N1/N2/N3 phụ trách.
