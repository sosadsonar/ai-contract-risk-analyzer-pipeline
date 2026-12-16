# Runbook vận hành & Demo Backend (Người 4 — Hệ thống & Tích hợp)

> Tài liệu hướng dẫn khởi chạy, kiểm tra fail-fast, smoke test và xác minh xóa dữ liệu sau restart cho buổi demo **MS-3 (06/12/2026)** trên localhost (hoặc host single-worker).

---

## 1. Điều kiện tiên quyết trước khi chạy

1. **Python 3.12** đã cài dependencies: `pip install -e ".[dev]"` từ thư mục gốc repo.
2. **Kiểm tra line-ending kho luật trên Windows** (bắt buộc để không lỗi `LEGAL_CORPUS_CONFLICT: SHA-256 mismatch`):
   ```powershell
   git ls-files --eol data/legal_corpus
   ```
   Tất cả các file `provisions.jsonl`, `edges.jsonl`, `label_map.yaml`, `manifest.yaml` phải là `w/lf`. Nếu bị `w/crlf`, khôi phục về LF (tuyệt đối không băm lại manifest).
3. **File `.env`** đặt tại thư mục gốc repo (copy từ `.env.example`, **không commit**).

---

## 2. Cấu hình môi trường theo chế độ chạy

### 2.1 Chế độ `dev` offline (ghép Frontend N5 / smoke không cần API key)
```env
APP_ENV=dev
DEV_LLM_PROVIDER=fake
OPS_DB_PATH=./runtime/ops_metadata.sqlite3
LEGAL_CORPUS_DIR=data/legal_corpus
```
- Pipeline chạy thật từ Extraction → Scope → PII Mask → Segmentation → Clause Graph → Provider giả → Retrieval → Risk → Citation → Assembly.
- **Không dùng chế độ `fake` để đánh giá chất lượng AI hoặc báo cáo KPI.**

### 2.2 Chế độ `demo` (buổi chấm MS-3 — bắt buộc fail-closed, chốt đề xuất cho localhost theo X-05 / X-06)
```env
APP_ENV=demo
DEV_LLM_PROVIDER=gemini
GEMINI_API_KEY=<key_paid_tier>
GEMINI_MODEL_ID=gemini-3.5-flash-lite
DAILY_LLM_CALL_QUOTA=300
SESSION_CALL_RESERVE=40
LLM_PRICE_INPUT_USD_PER_MTOK=0.30
LLM_PRICE_OUTPUT_USD_PER_MTOK=2.50
LLM_PRICE_SOURCE=https://ai.google.dev/gemini-api/docs/pricing (verified 2026-12-01, Paid Tier Standard)
CLAUSE_BATCH_SIZE=20
RISK_BATCH_SIZE=6
LLM_PARALLELISM=2
LLM_TIMEOUT_SECONDS=30
RATE_LIMIT_HMAC_SALT=<random_32_hex_secret>
RATE_LIMIT_UPLOADS=5
RATE_LIMIT_WINDOW_SECONDS=600
WEB_CONCURRENCY=1
CLAUSE_GRAPH_ENABLED=true
DATA_GRAPH_ENABLED=true
LEGAL_CORPUS_DIR=data/legal_corpus
OPS_DB_PATH=./runtime/ops_metadata.sqlite3
```
*(Ghi chú: Đề xuất `DAILY_LLM_CALL_QUOTA=300`, `SESSION_CALL_RESERVE=40` và giữ nguyên cấu hình TDD `20/6/2/30` dựa trên kết quả benchmark D1 ngày 01/12/2026 với `gemini-3.5-flash-lite` gói Free tại `docs/reports-N4/X05_D1_GEMINI_BENCHMARK_2026-12-01.md`: chi phí quy đổi Paid Tier ~`$0.0218/phiên`, `p90=13.83s`. Chờ N3 + nhóm ký chốt OI-05 và xác nhận lại 1 lượt với Paid key trước buổi demo MS-3.)*

---

## 3. Khởi chạy Backend & Frontend (đúng 1 worker)

### Khởi chạy Backend (từ thư mục gốc repo)
```powershell
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --workers 1
```
> **Quy tắc cứng (SRS DEC-28 / NFR-SCALE-01):** Luôn chạy **đúng 1 worker** (`--workers 1`, `WEB_CONCURRENCY=1`). Session store và ProcessingLease nằm trong RAM tiến trình; cấu hình `WEB_CONCURRENCY > 1` ở `APP_ENV=demo` sẽ fail-fast ngay khi import `app.main`.

### Khởi chạy Frontend (cửa sổ terminal thứ 2)
```powershell
cd frontend
$env:VITE_USE_MOCK="false"
npm run dev
```

---

## 4. Quy trình Smoke Test trước buổi Demo

1. **Smoke toàn bộ runtime 1-worker (2 vai trò + Export DOCX + Restart `INV-09`) chỉ bằng 1 lệnh:**
   ```powershell
   # Chạy offline (0 chi phí, DevFakeClient):
   python scripts/smoke_demo_runtime.py

   # Hoặc kiểm chứng nhanh với Gemini (.env):
   python scripts/smoke_demo_runtime.py --provider gemini
   ```
   Lệnh tự động khởi chạy tiến trình Uvicorn 1-worker thật → kiểm `GET /health` & chế độ `pipeline` → chạy cả 2 vai trò `EMPLOYEE` & `EMPLOYER` trên hợp đồng DOCX có ký tự non-BMP (`INV-12`) → kiểm độ trễ polling `≤ 2s` (`NFR-PERF-02`) → validate `final_result_v1` + `app_commit` (`EV-07`) → kiểm file DOCX xuất ra đủ `disclaimer` + `data_notice` → dừng & khởi động lại Uvicorn thật để xác minh phiên cũ trả `404/410` và SQLite có **0 byte** PII/nội dung (`INV-09`).

2. **Smoke nhanh pipeline thuần offline (0 lỗi schema):**
   ```powershell
   python scripts/smoke_pipeline.py
   ```
   Kỳ vọng: `clauses=4 risks=2 citations=2 llm_calls=2 schema_errors=0`.

3. **Kiểm tra health & chế độ chạy khi tự bật server:**
   ```powershell
   curl.exe -s http://127.0.0.1:8000/health
   curl.exe -s http://127.0.0.1:8000/
   ```
   Kỳ vọng: `{"status":"ok"}` và `{"message":"AI Contract Risk Analyzer API (pipeline)"}` (tuyệt đối không hiện `dev sample`).

4. **Kiểm tra fail-fast cấu hình demo:**
   ```powershell
   python -m pytest tests/unit/test_demo_fail_fast.py -v
   ```
   Xác nhận thiếu riêng từng biến (`GEMINI_API_KEY`, `GEMINI_MODEL_ID`, `DAILY_LLM_CALL_QUOTA`, `SESSION_CALL_RESERVE`, `RATE_LIMIT_HMAC_SALT`), `WEB_CONCURRENCY=2`, hoặc corpus `DRAFT` đều chặn khởi động ngay lập tức.

5. **Kiểm tra Frontend N5 (`frontend/`):**
   ```powershell
   cd frontend
   npm test
   npm run build
   ```

6. **Diễn tập 2 vai trò trên cùng hợp đồng (thủ công qua UI):**
   - Phiên 1: Upload hợp đồng với `role=EMPLOYEE` → polling `/status` đến `COMPLETED` → kiểm tra `/result` (highlight, citation, disclaimer, data notice) → `/export?format=docx` → `DELETE /sessions/{id}`.
   - Phiên 2: Upload lại cùng hợp đồng với `role=EMPLOYER` → so sánh góc nhìn rủi ro và mức độ nghiêm trọng theo vai trò → `DELETE /sessions/{id}`.

---

## 5. Quy trình xác minh không lưu bền vững sau Restart (INV-09 / NFR-DATA-04)

1. Tạo một phiên phân tích mới (`POST /api/v1/sessions`), đợi tới `COMPLETED` và xác nhận `GET /api/v1/sessions/{id}/result` trả `200`.
2. Dừng tiến trình Uvicorn (`Ctrl+C`) và khởi động lại bằng đúng lệnh ở Mục 3.
3. Gọi lại `GET /api/v1/sessions/{id}/result` và `GET /api/v1/sessions/{id}/status`:
   - `/result` phải trả `410 SESSION_EXPIRED` (nếu shutdown sạch ghi tombstone) hoặc `404 SESSION_NOT_FOUND` (nếu tắt đột ngột).
   - Phản hồi **không chứa** `canonical_text` hay bất kỳ nội dung hợp đồng nào.
4. Kiểm tra file SQLite tại `OPS_DB_PATH`: chỉ có bảng metadata (`run_log`, `daily_usage`, `rate_events`, `expired_tombstones`), **0 byte nội dung hợp đồng/PII**.
