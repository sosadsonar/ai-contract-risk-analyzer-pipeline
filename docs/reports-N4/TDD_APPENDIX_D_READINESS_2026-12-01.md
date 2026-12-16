# Bảng kiểm sẵn sàng trước khóa Demo — TDD Phụ lục D (Người 4 — Tuần 8)

- **Ngày kiểm tra:** 01/12/2026 (Tuần 8 — trước mốc demo **MS-3: 06/12/2026**)
- **Người tổng hợp:** Nguyễn Huy Minh (N4 — Backend, Hệ thống & Tích hợp)
- **Môi trường kiểm chứng:** Windows 11, Python `3.12.2`, Node.js (Vitest `2.1.8`, Vite `5.4.11`), Uvicorn 1 worker
- **Baseline kiểm chứng:** `main` `1494b8267f6658895ddc3cdfbd8d4348f7af1612` + nhánh Tuần 6–8 (`542bbf2` + `backend/n4-w8-demo-readiness`)

---

## 1. Bảng đối chiếu đủ 15/15 hạng mục của TDD Phụ lục D

| # | Hạng mục (TDD Phụ lục D) | Chủ mảng chính | Trạng thái hiện tại | Bằng chứng đã xác minh (tính đến 01/12/2026) | Việc còn lại trước khóa MS-3 |
|---:|---|---|---|---|---|
| 1 | **Schema** (`clause_output_v3`, `risk_output_v2`, `final_result_v1`, `risk_basis`, severity) | N1, N3, **N4** | **PASS** | `tests/contract/` pass 100% (kể cả `needs_review`); 8/8 phiên D1 live `gemini-3.5-flash-lite` và 4/4 phiên `smoke_demo_runtime.py` đạt **`schema_errors = 0`**. | Duyệt chính thức trường tùy chọn `needs_review` vào SRS/TDD (nếu cần). |
| 2 | **Privacy** (BRD §7.3, outbound chỉ masked text, placeholder cùng độ dài) | N3, **N4** | **PASS (hạ tầng N4)** / **PENDING (OI-12 gold N2/N3)** | `INV-01` (mask length), `INV-04` (outbound capture), `test_x09_privacy_audit.py` (0 PII trong log/temp/SQLite) đều **PASS**. | N2/N3 đo `eval_pii_gold.py` bản mới trên T1 gold để đóng OI-12; BRD OI-03 pháp lý dữ liệu cá nhân. |
| 3 | **Span** (M4=100%, partition không chồng, Unicode code-point, non-BMP) | N1, **N4**, N5 | **PASS (code & smoke)** | `INV-02/03` pass; `smoke_demo_runtime.py` (DOCX chứa `📄`) + `frontend/scripts/smoke_api.mjs` (`emoji.pdf`) + `frontend/src/lib/offset.test.ts` (`INV-12`) đều **PASS**. | Kiểm tra lại highlight trực quan bằng trình duyệt thật khi ghép UI cùng N5. |
| 4 | **Corpus** (build corpus/Data Graph, không load `edge_suggestions`, gate v2) | N2, **N4** | **PASS (kỹ thuật)** / **PENDING (duyệt nguồn v2)** | `corpus_loader` chặn `DRAFT` ở `demo/eval` (`test_demo_fail_fast.py`), giữ pin v1 (`legal_corpus_2026-11-14_v02`), không load `edge_suggestions.jsonl`; PR #41 đang chờ merge. | N2/N3 + reviewer độc lập hoàn tất `review_receipts.json` cho bản corpus v2 (nếu nâng cấp). |
| 5 | **Graph** (M8 on/off cùng `final_k`, Clause Graph build/cleanup/trace) | N1, N2, **N4** | **PASS (kỹ thuật)** | `INV-08` (Clause Graph không chứa text), `INV-11` (Data Graph on/off cùng `final_k=8`), `CLAUSE_GRAPH_ENABLED=true` bắt buộc ở `demo` đều **PASS**. | N2/N1 chốt M8/M10 trong đợt đánh giá MS-4. |
| 6 | **LLM** (explicit Gemini model, `responseSchema`, timeout 30s, retry matrix, usage/cost log) | N1, N3, **N4** | **PASS (Free tier)** | Xác nhận live với `gemini-3.5-flash-lite`: `x-goog-api-key` header, `responseSchema`, auto-retry ≤1 (đã kiểm chứng thực cả `schema_invalid` và `http:429`), OI-05 đếm đủ token lỗi/retry. | Chạy xác nhận lại 1 lượt với **Gemini Paid Tier** trước demo (`DEC-19`). |
| 7 | **State** (async REJECTED, lease race, local/processing retry target, retry limit, TTL) | **N4** | **PASS** | `tests/integration/test_api_state_tdd193.py` + `test_session_admission.py` + `test_mock_sessions.py` + `test_pipeline_http.py` + `tests/fixtures/api/state_cases.json` phủ đủ 100% TDD §19.3. | Không còn nợ kỹ thuật. |
| 8 | **Performance** (D1 p50/p90 & NFR-PERF-01/02) | **N4** | **PASS (provisional Free tier)** | `X-05` với `gemini-3.5-flash-lite` (8/8 phiên D1): **`p50 = 12.05s`, `p90 = 13.83s`** (ngoại suy 15 trang `~39.2s << 100s`); polling `GET /status` live `max = 488.89 ms << 2000 ms` (`NFR-PERF-02`). | Xác nhận nhanh trên Paid Tier (không bị giới hạn 15 RPM). |
| 9 | **Cost** (`DAILY_LLM_CALL_QUOTA` + `SESSION_CALL_RESERVE`, `EvalCostLedger`) | N3, **N4** | **PASS (đề xuất đã tính)** / **PENDING (ký chốt OI-05)** | Giá chính thức Google (`01/12/2026`): `\$0.30/\$2.50` per 1M → TB `\$0.0218/phiên` → đề xuất giữ `300 / 40` (~`\$0.75/ngày` trong ngân sách `\$5`); `EvalCostLedger` tách biệt đã có unit test. | N3 + nhóm ký chốt OI-05. |
| 10 | **Deployment** (1 worker, không autoscale, threadpool cho CPU-heavy) | **N4** | **PASS (localhost)** | `test_demo_fail_fast.py` chặn `WEB_CONCURRENCY=2` và thiếu từng biến env; `smoke_demo_runtime.py` chạy Uvicorn 1 worker thật (2 vai trò); `DEMO_RUNBOOK_N4.md` đã hoàn tất. | Chỉ bổ sung hosting/HTTPS nếu nhóm đổi ý rời khỏi localhost (`X-06`). |
| 11 | **No persistence** (restart xóa session RAM; SQLite/log không chứa nội dung) | **N4** | **PASS** | `smoke_demo_runtime.py` (`fake` và live `gemini`): dừng & khởi động lại Uvicorn thật → phiên cũ trả **`404`**, quét `40,960 bytes` SQLite có **`0` secret/PII/text** (`INV-09`). | Không còn nợ kỹ thuật. |
| 12 | **Export** (DOCX đủ quote, risk/basis, disclaimer, `data_notice`, citation; PDF cut item 4) | **N4**, N5 | **PASS (DOCX)** | `smoke_demo_runtime.py` xác nhận file `.docx` thật (`~37.6 KB`, magic `PK`) chứa đủ `disclaimer` và `data_notice`; `/export?format=pdf` trả `501 FEATURE_NOT_ENABLED`. | Chủ BRD xác nhận nếu cắt hẳn PDF export (cut item 4). |
| 13 | **Frontend** (polling ≤2s, no-risk, insufficient, error catalog, highlight) | N5, **N4** | **PASS (build + unit + API smoke)** | `frontend`: Vitest **44/44 pass** (7 file), `tsc --noEmit && vite build` **pass** (`1.25s`), `node frontend/scripts/smoke_api.mjs` chạy trên Uvicorn thật **3/3 pass** (`norisk`, `insufficient`, `emoji` non-BMP). | Diễn tập click-through trình duyệt thật trên 2 vai trò cùng N5 + quay video dự phòng. |
| 14 | **Eval** (M1–M10, privacy, kappa, BL-1) | N1, N2, N3 | **PENDING (MS-4 Tuần 9)** | Harness & các metric offline đã có test; M1–M8 chạy chính thức ở Tuần 9 (`MS-4`, `13/12`). | Thuộc lộ trình Tuần 9 sau khi khóa phiên bản MS-3. |
| 15 | **Locked test** (ghi commit hash + version pins `EV-07`; không tune trên T1/T2) | Cả nhóm | **PENDING (ngày khóa MS-3)** | `version_pins.app_commit` (`EV-07`) đã được kiểm chứng có mặt tự động trong mọi response của `smoke_demo_runtime.py`. | Cả nhóm ghi commit hash `main` cuối cùng sau khi merge hết PR trước `06/12`. |

---

## 2. Kết quả kiểm chứng runtime Tuần 8 (chạy trực tiếp ngày 01/12/2026)

### 2.1 `scripts/smoke_demo_runtime.py` (1-worker Uvicorn thật — 2 vai trò + Restart `INV-09`)

| Chế độ provider | Vai trò | Trạng thái | Max polling latency (`≤ 2000 ms`) | Clauses / Risks / Citations | Export DOCX | Schema errors | Sau Restart Uvicorn (`/result` & `/status`) | PII/Text trong SQLite (`40,960 B`) |
|---|---|---|---:|---|---:|---:|---|---:|
| **`fake` (offline)** | `EMPLOYEE` | `COMPLETED` | `396.95 ms` | `7` / `1` / `1` | `37,643 B` | `0` | *(đã DELETE idempotent)* | — |
| **`fake` (offline)** | `EMPLOYER` | `COMPLETED` | `509.32 ms` | `7` / `1` / `1` | `37,648 B` | `0` | **`404` / `404`** | **`0`** |
| **`gemini` (`3.5-flash-lite` live)** | `EMPLOYEE` | `COMPLETED` | `457.53 ms` | `7` / `1` / `1` | `37,664 B` | `0` | *(đã DELETE idempotent)* | — |
| **`gemini` (`3.5-flash-lite` live)** | `EMPLOYER` | `COMPLETED` | `488.89 ms` | `7` / `1` / `1` | `37,678 B` | `0` | **`404` / `404`** | **`0`** |

### 2.2 Kiểm chứng Frontend N5 & Ghép API (`frontend/`)
- `npm --prefix frontend test`: **7/7 test files, 44/44 tests PASS** (`stages`, `messages`, `offset` `INV-12`, `labels`, `segments`, `display`, `poller`).
- `npm --prefix frontend run build`: **PASS** (`tsc --noEmit && vite build`, `1.25s`, `dist/assets/index-*.js 166.60 kB`).
- `node frontend/scripts/smoke_api.mjs` nối Uvicorn thật: **`norisk.pdf PASS`, `insufficient.pdf PASS`, `emoji.pdf PASS`** (`149` code points, có ký tự non-BMP).

---

## 3. Tóm tắt phần việc còn lại trước giờ Demo MS-3 (06/12/2026)
- **Phần kỹ thuật N4:** **ĐÃ SẴN SÀNG 100% cho Demo localhost** (chỉ còn 1 bước chạy lại `python scripts/smoke_demo_runtime.py --provider gemini` khi cắm Paid API key chính thức ngày demo).
- **Phần cần cả nhóm họp chốt:** merge các PR còn mở (như PR #41), ký bảng xác nhận `OPEN_ISSUES_HANDLE_v4.md §8` (`OI-03`, `OI-05`, `OI-11`, `X-13`), diễn tập 2 vai trò trên trình duyệt + quay video dự phòng, và ghi commit hash khóa bản (`EV-07`).
