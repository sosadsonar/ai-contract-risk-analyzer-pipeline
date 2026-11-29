# Báo cáo Tiến độ & Kết quả Kiểm chứng — Người 4 (Backend, Hệ thống & Tích hợp)

- **Ngày báo cáo:** 29/11/2026 (hết Tuần 7 / 8 tuần xây dựng trước mốc demo MS-3 ngày 06/12/2026)
- **Thành viên phụ trách:** Nguyễn Huy Minh (N4 — Backend, Hệ thống & Tích hợp)
- **Môi trường kiểm chứng:** Windows 11, Python `3.12.2`, `pytest 9.1.1`, `ruff 0.17.6`, `uvicorn` (1 worker)
- **Nhánh làm việc:**
  - Nhánh tích hợp Data PR #26 (Issue #29): `backend/n4-pr26-integration` (base `d930e00`, chi tiết xem `docs/reports-N4/PR26_INTEGRATION_REPORT_2026-11-29.md`)
  - Nhánh hoàn thiện kiểm thử, benchmark & runbook N4: `backend/n4-w7-hardening` (base `d930e00`)

---

## 1. Tóm tắt tiến độ mảng Người 4 (Tuần 1 → Tuần 7)

| Nhóm công việc | Mã việc (`PROGRESS.md`) | Trạng thái | Bằng chứng chính trong codebase |
|---|---|---|---|
| Khung dự án, dependency, pytest | `C-17`, `C-20` | Hoàn tất | `pyproject.toml`, CI `.github/workflows/ci.yml`, `tests/` |
| Quản lý phiên RAM, Lease=1, State machine | `C-05`, `X-20` | Hoàn tất | `backend/app/session/{store,lock,orchestrator,cleanup}.py` |
| HTTP API 6 operation, Admission Gate, Streaming cap | `C-06` | Hoàn tất | `backend/app/api/{routes/sessions,upload,errors}.py` |
| Trích xuất PDF & DOCX chuẩn hóa NFC + Quality gate | `C-08(a/b)`, `C-11` | Hoàn tất | `backend/app/document/{extractor,pdf_extractor,docx_extractor,canonicalizer,quality}.py` |
| Kiểm tra phạm vi HĐLĐ cục bộ (`scope_rules_v2`) | `C-10` | Hoàn tất code (OI-03 chờ bộ độc lập N1/N2) | `backend/app/document/scope_precheck.py`, `tests/unit/test_scope_precheck.py` |
| Ghép pipeline sản phẩm duy nhất (`analyze()`) | `X-19` | Hoàn tất | `backend/app/pipeline.py`, `tests/integration/test_pipeline_{e2e,http}.py` |
| RunLog, Quota ngày, Rate limit IP HMAC, Eval ledger | `C-16(a/b)` | Hoàn tất | `backend/app/ops/{metadata_db,runlog,quota,rate_limit,session_ledger}.py` |
| Audit bảo mật & riêng tư (INV-04/09/10) | `X-09` | Hoàn tất | `tests/integration/test_x09_privacy_audit.py`, `test_pipeline_http.py` |
| Bộ test API/state đầy đủ (TDD §19.3–19.4) | T6 — N4 | **Hoàn tất (29/11)** | `tests/integration/test_api_state_tdd193.py`, `tests/fixtures/api/state_cases.json` |
| Test fail-fast cấu hình demo (tách biến + worker + corpus) | T7 — N4 | **Hoàn tất (29/11)** | `tests/unit/test_demo_fail_fast.py`, `tests/contract/test_final_result_v1.py` |
| Runbook triển khai demo & kiểm chứng Uvicorn restart | T8 — N4 (chuẩn bị sớm) | **Hoàn tất offline (29/11)** | `docs/reports-N4/DEMO_RUNBOOK_N4.md` + kết quả Mục 3 |
| Tích hợp Data PR #26 (Issue #29) | PR #26 / Issue #29 | **Hoàn tất phần N4 (chờ push & review N1/N3)** | Nhánh `backend/n4-pr26-integration`, `PR26_INTEGRATION_REPORT_2026-11-29.md` |
| Benchmark end-to-end với **Gemini paid thật** & chốt quota | `X-05`, `OI-05`, T7 tối ưu >100s | **Chưa chạy thật (chờ API key)** | Đã có số đo offline/latency injection ở Mục 4; giá trị tạm `300/40` |
| Chốt biên bản Open Issues & Hosting (nếu dùng) | `OI-03/05/10/11/12`, `X-06`, `X-13` | **Chờ họp nhóm** | Đã có hồ sơ đề xuất trong `docs/decisions/OPEN_ISSUES_HANDLE_v4.md` |

---

## 2. Kết quả kiểm thử tự động & Lint (nhánh `backend/n4-w7-hardening`)

| Hạng mục kiểm chứng | Lệnh thực thi | Kết quả | Ý nghĩa |
|---|---|---|---|
| Full offline pytest | `python -m pytest -rs --tb=short` | **1,144 passed, 0 failed, 0 skipped, 4 deselected** (`57.53s`) | 100% unit/contract/integration pass; tăng +30 test mới của N4 so với `main`. 4 test `deselected` là test live gọi Gemini/Ollama (`-m llm`), không tốn quota. |
| Bộ test N4 vừa bổ sung | `pytest test_api_state_tdd193.py test_demo_fail_fast.py test_final_result_v1.py test_oi05_usage_pricing.py` | **65 passed, 0 failed** (`12.89s`) | Đóng đủ 100% danh mục TDD §19.3 (gồm `429 RATE_LIMITED`, `429 QUOTA_EXCEEDED`, 2 HTTP `POST` đồng thời qua barrier, `GET /export` gia hạn TTL, `DELETE` hủy giữa chừng pipeline không hồi sinh) và test fail-fast riêng từng biến ở `demo/eval`. |
| Lint toàn repo | `python -m ruff check .` | **All checks passed** (0 lỗi) | Sạch hoàn toàn theo cấu hình CI (`.github/workflows/ci.yml`), đồng thời vá 1 dòng trống PEP 8 ở `tests/unit/test_runtime_config.py`. |
| Smoke pipeline offline | `python scripts/smoke_pipeline.py` | **PASS** (`clauses=4 risks=2 citations=2 llm_calls=2 schema_errors=0`) | Toàn bộ chuỗi `analyze()` tạo `final_result_v1` hợp lệ JSON Schema. |

---

## 3. Kiểm chứng vận hành Uvicorn thật (1 worker) & Xóa dữ liệu sau Restart (`INV-09`)

Thực hiện chạy trực tiếp tiến trình `uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 18088` với `APP_ENV=dev`, `DEV_LLM_PROVIDER=fake`, `WEB_CONCURRENCY=1`, SQLite tách biệt:

1. **Tiến trình Uvicorn #1:**
   - `GET /health` → `200 OK`; `GET /` → xác nhận chế độ `pipeline` (không phải `dev sample`).
   - `POST /api/v1/sessions` (DOCX hợp đồng mẫu có PII `Nguyễn Văn An`, `0912345678` và điều khoản rủi ro giữ bản chính văn bằng) → `201 Created` (`session_id=f04c385f-f315-478a-8dd7-41c55378c275`).
   - `GET /status` → `COMPLETED`; `GET /result` → `200 OK` (**7 clauses, 1 risk**); `GET /export?format=docx` → `200 OK` (**37,631 bytes** file `.docx` hợp lệ bắt đầu bằng `PK`).
2. **Dừng tiến trình #1 và khởi động tiến trình Uvicorn #2 trên cùng SQLite DB:**
   - `GET /api/v1/sessions/f04c385f-f315-478a-8dd7-41c55378c275/result` → **`404 Not Found`** (không còn dữ liệu phiên trong RAM).
   - `GET /api/v1/sessions/f04c385f-f315-478a-8dd7-41c55378c275/status` → **`404 Not Found`**.
   - Quét toàn bộ **40,960 bytes** file SQLite metadata (`ops_metadata.sqlite3`): phát hiện **0 chuỗi** chứa `Nguyễn Văn An`, `0912345678`, hoặc `giữ bản chính` → đạt yêu cầu **INV-09 / NFR-DATA-04 / BR-13**.

---

## 4. Báo cáo Benchmark End-to-End Offline trên tập D1 (`X-05`, chế độ giả lập độ trễ)

> **Tuyên bố minh bạch giới hạn đo:** Do chưa cấu hình Gemini paid API key ở đợt kiểm tra này, benchmark dưới đây sử dụng `DevFakeClient` + bộ tiêm độ trễ mạng `LatencyProvider` trong `backend/app/ops/benchmark_pipeline.py` với cấu hình mặc định TDD (`CLAUSE_BATCH_SIZE=20`, `RISK_BATCH_SIZE=6`, `LLM_PARALLELISM=2`). Số liệu này **đo chính xác thời gian xử lý cục bộ của toàn bộ 11 stage, số lượng lời gọi LLM theo batch/eligibility và hành vi song song hóa**, nhưng **chưa phải** số đo độ trễ mạng Gemini thật hay chi phí USD thật (do đó `in_tokens=0`, `out_tokens=0`, `cost=0.0` = chưa biết). **Không dùng báo cáo này để kết luận cuối cùng cho NFR-PERF-01 (120s) hoặc khóa `DAILY_LLM_CALL_QUOTA`.**

### 4.1 Giải thích thuật ngữ & công thức trong bảng số liệu

- **Tập D1 (`HDLD001`–`HDLD004`):** 4 hợp đồng lao động tiếng Việt thuộc tập phát triển (BRD §8.2). `HDLD004` đi trực tiếp qua file `.docx` gốc (`docx`); `HDLD001`–`HDLD003` có file gốc dạng `.doc` (ngoài phạm vi upload) nên benchmark đóng gói text snapshot đã kiểm hash vào DOCX trong RAM (`word_text_snapshot_as_docx`) để chạy qua đúng extractor DOCX.
- **`p50` (trung vị) và `p90` (phân vị thứ 90, nearest-rank):** 50% (hoặc 90%) số lượt chạy hoàn thành trong thời gian nhỏ hơn hoặc bằng giá trị này. `p90` phản ánh trải nghiệm ở các lượt chậm, khớp tiêu chí NFR-PERF-01 (90% lượt ≤ 120 giây).
- **`calls` (số request LLM mỗi hợp đồng):** Tổng số lô gửi tới LLM ở bước `CLAUSE_CLASSIFICATION` (cỡ lô `20`, sau khi lọc `eligibility` bỏ tiêu đề/phần mở đầu) cộng bước `RISK_ANALYSIS` (cỡ lô `6`).
- **Số đợt gọi song song (`waves`):** Với mức song song `LLM_PARALLELISM = P = 2`, nếu một bước có `B` lô thì thời gian chờ mạng lý thuyết là `ceil(B / P) × độ_trễ_1_call` thay vì `B × độ_trễ_1_call`.
- **`reserve_suggestion` (ngưỡng nhận phiên `SESSION_CALL_RESERVE`):** Tính theo công thức OI-05: `ceil(1.2 × max(calls_max, 33))`, trong đó `33 = ceil(150/20) + ceil(150/6)` là số call không retry của hợp đồng chạm trần `MAX_CLAUSES=150`, nhân thêm 20% dự phòng retry → `ceil(1.2 × 33) = 40`.

### 4.2 Kết quả theo từng hợp đồng D1 (cả 2 vai trò `EMPLOYEE` và `EMPLOYER`)

| Hợp đồng | Nguồn đầu vào | Số điều khoản (clauses) | Số LLM calls / phiên | Profile A: 0 ms — `p50` / `p90` (ms) *(3 lặp/vai trò)* | Profile B: 800 ms/call — `p50` / `p90` (ms) *(2 lặp/vai trò)* | Phân tích đợt gọi (`P=2`) |
|---|---|---:|---:|---:|---:|---|
| **HDLD001** (NLĐ) | `word_text_snapshot_as_docx` | 64 | 9 | `98.60` / `99.31` | `4,130.79` / `4,158.85` | 2 lô classify (1 đợt) + 7 lô risk (4 đợt) = **5 đợt** (`~4.0s`) |
| **HDLD001** (NSDLĐ) | `word_text_snapshot_as_docx` | 64 | 9 | `90.78` / `91.44` | `4,128.60` / `4,139.21` | **5 đợt** (`~4.0s`) |
| **HDLD002** (NLĐ) | `word_text_snapshot_as_docx` | 60 | 9 | `92.46` / `110.21` | `4,108.65` / `4,137.38` | 2 lô classify (1 đợt) + 7 lô risk (4 đợt) = **5 đợt** (`~4.0s`) |
| **HDLD002** (NSDLĐ) | `word_text_snapshot_as_docx` | 60 | 9 | `85.45` / `85.74` | `4,137.86` / `4,174.48` | **5 đợt** (`~4.0s`) |
| **HDLD003** (NLĐ) | `word_text_snapshot_as_docx` | 50 | 10 | `103.28` / `121.10` | `4,955.12` / `4,973.34` | 3 lô classify (2 đợt) + 7 lô risk (4 đợt) = **6 đợt** (`~4.8s`) |
| **HDLD003** (NSDLĐ) | `word_text_snapshot_as_docx` | 50 | 10 | `121.97` / `136.88` | `4,939.43` / `4,950.54` | **6 đợt** (`~4.8s`) |
| **HDLD004** (NLĐ) | `docx` (file gốc) | 68 | 11 | `70.59` / `70.99` | `4,943.43` / `4,947.80` | 3 lô classify (2 đợt) + 8 lô risk (4 đợt) = **6 đợt** (`~4.8s`) |
| **HDLD004** (NSDLĐ) | `docx` (file gốc) | 68 | 11 | `76.70` / `78.28` | `4,910.44` / `4,921.98` | **6 đợt** (`~4.8s`) |

### 4.3 Phân rã thời gian theo từng Stage (gộp toàn bộ mẫu D1)

| Stage trong Pipeline | Profile A: 0 ms (`n=24`) — `p50` / `p90` (ms) | Profile B: 800 ms/call (`n=16`) — `p50` / `p90` (ms) | Nhận xét kỹ thuật |
|---|---:|---:|---|
| `EXTRACTION` | `51.35` / `62.86` | `48.58` / `63.85` | Tốn thời gian nhất trong nhóm xử lý cục bộ (parse XML/numbering DOCX), nhưng vẫn rất nhỏ (~0.06s). |
| `SCOPE_PRECHECK` | `0.72` / `0.87` | `0.73` / `0.99` | Kiểm tra luật cục bộ `scope_rules_v2` < 1 ms. |
| `PII_MASKING` | `4.41` / `6.71` | `4.86` / `6.11` | Che PII toàn văn bằng regex/heuristic < 7 ms. |
| `SEGMENTATION` | `1.50` / `2.00` | `1.65` / `1.93` | Cắt điều khoản `rules_v1.3` ~2 ms. |
| `CLAUSE_GRAPH` | `0.88` / `1.10` | `0.88` / `1.04` | Dựng đồ thị điều khoản in-memory ~1 ms. |
| `CLAUSE_CLASSIFICATION` (LLM #1) | `0.89` / `1.09` | `816.89` / `1,625.37` | Đúng lý thuyết 1–2 đợt × 800 ms (song song 2 lô). |
| `LEGAL_RETRIEVAL` (BM25 + Data Graph) | `28.13` / `33.86` | `27.15` / `39.23` | Truy xuất BM25 + mở rộng Data Graph 1-hop cho ~50–68 điều khoản chỉ mất ~34 ms. |
| `RISK_ANALYSIS` (LLM #2) | `3.59` / `11.55` | `3,240.30` / `3,256.09` | Đúng lý thuyết 4 đợt × 800 ms (7–8 lô chạy song song `P=2`). |
| `CITATION_VALIDATION` | `0.01` / `0.05` | `0.02` / `0.08` | Đối chiếu closed corpus & hiệu lực tức thì (< 0.1 ms). |
| `ASSEMBLY` | `0.14` / `0.19` | `0.25` / `0.30` | Ghép `final_result_v1` và tra bảng severity < 0.3 ms. |
| **Tổng toàn luồng (`total`)** | **`88.93` / `121.10`** | **`4,174.48` / `4,955.12`** | **Chi phí xử lý cục bộ chỉ ~0.12s (< 0.15% ngưỡng 120s).** |

### 4.4 Nhận định từ số liệu benchmark
1. **Hiệu quả xử lý cục bộ:** Toàn bộ 9 bước chạy local (kể cả Extraction DOCX, PII masking, Segmentation, Clause Graph và Retrieval + Data Graph) chỉ tốn **p90 = 121.1 ms (~0.12 giây)** — không tạo nút cổ chai CPU và không chặn polling `GET /status` (≤ 2 giây, NFR-PERF-02).
2. **Xác nhận cơ chế song song hóa (`LLM_PARALLELISM=2`):** Với 9–11 call và độ trễ tiêm 800 ms/call, chạy tuần tự sẽ tốn `7.2–8.8s`, nhưng thực tế chỉ tốn **4.11–4.97s** (đúng 5–6 đợt song song). Điều này cho thấy công thức ước lượng thời gian thực tế chủ yếu là `T_total ≈ 0.12s + waves × T_gemini_call`.
3. **Ngưỡng dự phòng `SESSION_CALL_RESERVE`:** `calls_max = 11`, `calls_p95 = 11` trên D1; công thức bảo thủ theo trần `MAX_CLAUSES=150` cho `reserve_suggestion = 40` (khớp giá trị tạm `40` trong `.env.example`).

---

## 5. Các việc còn mở của N4 trước Demo MS-3 (06/12/2026)

1. **Chạy lại X-05 với Gemini paid thật** (khi có `GEMINI_API_KEY` + `GEMINI_MODEL_ID` + bảng giá chính thức `LLM_PRICE_*`) để thay giá trị tạm `DAILY_LLM_CALL_QUOTA=300` / `SESSION_CALL_RESERVE=40` và kiểm tra xem có cần bước tối ưu p90 > 100s theo TDD §17.6 không.
2. **Họp nhóm ký xác nhận** bảng §8 trong `docs/decisions/OPEN_ISSUES_HANDLE_v4.md` (OI-03 bộ 10 âm/6 dương, OI-05, OI-11 fixture DOCX thực từ N2 + highlight N5) và khóa `X-13`.
3. **Diễn tập E2E cùng Frontend (N5)** theo `docs/reports-N4/DEMO_RUNBOOK_N4.md` và hoàn tất **Checklist TDD Phụ lục D** cùng cả nhóm.
