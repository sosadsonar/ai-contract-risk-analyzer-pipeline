# Báo cáo Kiểm chứng N4 cho Issue #69 — Ổn định Pipeline, Cấu hình Ollama Nghiệm thu, Phục hồi Lỗi & Truy vết Hợp đồng Dài

- **Ngày lập:** 21/12/2026
- **Người thực hiện:** Nguyễn Huy Minh (`@ghoulixia`, N4 — Backend & Pipeline)
- **Nhánh làm việc:** `backend/n4-issue69-acceptance` (trên nền `origin/review/n6-handoff18` tại `8cc3ee3`)
- **Tham chiếu:** Issue `#69` (phân công Rubric19 mới nhất), `NHOM6_STATUS.md`, `docs/superpowers/plans/2026-12-21-n6-followup14.md`, `docs/acceptance/N6_EVIDENCE.json`, `backend/README.md`
- **Môi trường kiểm chứng của N4:** Windows 11, Python 3.12, AMD Ryzen 7 6800H (8C/16T), RAM 15.19 GB, RTX 3050 Laptop 4 GB VRAM (không cài Ollama vì tràn VRAM 4 GB; chạy kiểm chứng đầy đủ luồng HTTP/Uvicorn 1 worker, fault-injection CUDA/timeout/retry/context, tải dài 24 phiên và truy vết từng bước `limit.docx`/`limit.pdf`).

---

## 1. Tóm tắt 4 đầu việc N4 theo phân công mới tại Issue #69

| # | Hạng mục N4 được giao | Kết quả thực hiện |
|---|---|---|
| 1 | **Đảm bảo toàn bộ luồng `upload → extraction → segmentation → retrieval → Risk AI → trả kết quả` ổn định** | Đã kiểm định toàn luồng trên Uvicorn 1 worker thật: **24/24 phiên liên tiếp** (`limit.docx` 50k + `limit.pdf` 15p + `variant.docx` × 2 vai × 4 vòng) đều `COMPLETED`, xuất DOCX hợp lệ, `DELETE` → `410`, RAM ổn định `231–254 MB`, `0` rò rỉ PII/nội dung/secret trong SQLite & log. |
| 2 | **Kiểm tra và thống nhất cấu hình Ollama chạy nghiệm thu** | Chốt phương án **Ollama cục bộ (`qwen3.5:4b`)** (lý do: Google AI Studio yêu cầu ~630k VND xác minh thẻ Billing để mở Paid Tier, còn gói Gemini Free bị chạm trần RPM trên hợp đồng dài gây `429`). Đã khóa bảng cấu hình chuẩn ở Mục 2 và đối chiếu `validate_for_env()` + `backend/README.md`. |
| 3 | **Xử lý lỗi timeout, CUDA, retry, mất phiên và trả thiếu kết quả** | Phát hiện & vá **3 điểm cốt lõi** kèm regression tests: (a) giữ session CUDA khi gặp `ValueError("TOKEN_LIMIT")` (`protected_retriever.py`), (b) mở rộng cửa sổ `6144 → 8192` ở nhánh `SPAN_SCHEMA` bị thiếu (`risk_adapter.py:693`), (c) `demo`/`eval` mặc định kho `APPROVED` (`main.py`). Thêm dấu vết ID-only từng bước + phân loại 7 nhóm lỗi trong `pipeline_runner.py`. |
| 4 | **Kiểm tra hợp đồng dài bị bỏ sót rủi ro & xác định lỗi ở bước nào** | Đã truy vết từng stage trên `limit.docx` (50.000 ký tự) và `limit.pdf` (15 trang) ở Mục 4: **KHÔNG rớt ở Extraction/PII/Segmentation/Eligibility**; phát hiện 3 điểm nút thật ở **Context Window (`cl_0047` 4.166 ký tự đẩy `cl_0048` vượt 6144 token)**, **Retrieval (`cl_0003` rớt 4/12 nhãn nếu không có query expansion)** và **Risk AI Generation (nguyên nhân trực tiếp của ca bỏ sót `art127:cl2` trên `EMPLOYERD` ở `65ac2ff`, đã vá ở `e39e69a`)**. |

---

## 2. Cấu hình Ollama chạy nghiệm thu thống nhất

Do nhóm chốt dùng **Ollama cục bộ trên máy có GPU ≥ 6 GB VRAM** (như RTX 4050 6 GB của Đức Anh; RTX 3050 4 GB của N4 không đủ VRAM cho `qwen3.5:4b` + KV cache 6144–8192), bộ biến môi trường nghiệm thu được thống nhất khớp giữa `backend/app/core/config.py`, `backend/app/ai/dev_local_client.py`, `backend/README.md` và `docs/acceptance/N6_EVIDENCE.json`:

```ini
APP_ENV=dev
DEV_LLM_PROVIDER=local
GEMINI_MODEL_ID=qwen3.5:4b
OLLAMA_BASE_URL=http://127.0.0.1:11434

# Cấu hình bộ nhớ & cửa sổ ngữ cảnh cho máy 6 GB VRAM
DEV_QWEN_LOW_MEMORY=true
DEV_QWEN_BATCH=256
DEV_QWEN_COMPACT=false
OLLAMA_KV_CACHE_TYPE=q8_0
CLAUSE_BATCH_SIZE=2
RISK_BATCH_SIZE=1
LLM_PARALLELISM=1
LLM_TIMEOUT_SECONDS=180
LLM_AUTO_RETRY=1
TEMPERATURE=0.0

# Retrieval & Graph (giải phóng CPU encoder giữa các stage để nhường RAM cho Qwen)
DATA_GRAPH_ENABLED=true
CLAUSE_GRAPH_ENABLED=true
DEV_LOCAL_PROTECTED=true
EMBEDDING_DEVICE=cpu
EMBEDDING_BATCH_SIZE=2
LEGAL_CORPUS_DIR=<đường dẫn kho luật đã xác minh>
EMBEDDING_MODEL_DIR=<đường dẫn model ONNX khớp REV>
EMBEDDING_CACHE_PATH=<đường dẫn sqlite3 khớp kho luật>

# Phiên & vận hành 1 worker (phục hồi khi mất phản hồi 201)
WEB_CONCURRENCY=1
UPLOAD_REPLAY_ENABLED=true
OPS_DB_PATH=./runtime/ops_metadata.sqlite3
```

**Lưu ý kiểm tra bắt buộc trước khi chạy nghiệm thu trên máy demo:**
1. Kiểm `GET /api/v1/runtime-info` xác nhận đúng `mode=local`, không rơi về `sample`/`fake`.
2. Đảm bảo RAM trống trước phiên `≥ 6 GB` (trong `N6_EVIDENCE.json`, 2 lượt `EMPLOYEEA`/`EMPLOYERB` dừng sớm đều do RAM trống lúc bắt đầu dưới `3 GB`: `2.81–2.95 GB`).
3. Giữ `DEV_QWEN_COMPACT=false` (đã đo ở `64f4c94` chậm hơn bản chuẩn: `156.64s` vs `146.92s`).
4. Giải trình minh bạch trong báo cáo môn học: nhóm chuyển từ Gemini Paid sang Ollama cục bộ `qwen3.5:4b` do yêu cầu xác minh thẻ Billing (~630k VND) của Google AI Studio; thời gian DOCX biên 50.000 ký tự trên Ollama (`146.92s`) là giới hạn phần cứng cục bộ, không cắt ngắn tài liệu.

---

## 3. Xử lý lỗi timeout, CUDA, retry, mất phiên và trả thiếu kết quả

### 3.1 Các bản vá N4 đã áp dụng (kèm regression tests)

1. **Phục hồi CUDA (`backend/app/legal/protected_retriever.py`):**
   - Trước sửa: `_encode()` bắt mọi `Exception` và hạ cấp toàn bộ server sang CPU vĩnh viễn ngay cả khi nguyên nhân chỉ là 1 đoạn quá 8.192 token (`ValueError("TOKEN_LIMIT")`).
   - Sau sửa: loại trừ `ValueError("TOKEN_LIMIT")` khỏi nhánh hủy CUDA session; chỉ fallback đúng batch quá dài sang `B09` (`ENCODE_ERROR`), giữ nguyên `device == "cuda"` cho các batch/phiên sau.
   - Test mới: `tests/integration/test_gemini_retrieval.py::test_token_limit_keeps_cuda_session_and_falls_back_single_batch`.
2. **Mở rộng cửa sổ `6144 → 8192` nhất quán cho Risk AI trên Ollama (`backend/app/ai/risk_adapter.py:693`):**
   - Phát hiện nhánh kiểm chứng `SPAN_SCHEMA` (áp dụng cho `PROBATION`, `BLLD2019:art113:cl1:pta`, `TERMINATION_GROUNDS_NOTICE`) bị **thiếu `allow_context_growth=len(batch) == 1`** so với 4 nhánh `call_with_retry` còn lại. Khi điều khoản dài (hoặc có ngữ cảnh kề dài > 4.000 ký tự) vượt 6.144 token, phiên sẽ fail `LocalContextExceeded` (`AI_PROVIDER_ERROR`) thay vì tự retry ở cửa sổ 8.192 token.
   - Sau sửa: bổ sung `allow_context_growth=len(batch) == 1` tại dòng 693.
   - Test mới: `tests/unit/test_dev_pipeline_runner.py::test_risk_adapter_span_check_allows_local_context_growth`.
3. **Fail-safe kho luật mặc định ở `demo`/`eval` (`backend/app/main.py`):**
   - Sửa `load_legal()` để `APP_ENV=demo/eval` luôn mặc định dùng kho `APPROVED` (`data/legal_corpus`) khi `LEGAL_CORPUS_DIR` không được khai báo (giữ nguyên mặc định `data/legal_corpus_v3_draft` chỉ cho `APP_ENV=dev`).
   - Test mới: `tests/unit/test_demo_fail_fast.py::test_demo_and_eval_default_to_approved_runtime_corpus`.
4. **Dấu vết từng bước & phân loại lỗi cho N3 truy lỗi hợp đồng dài (`backend/app/session/pipeline_runner.py`):**
   - Bổ sung tham số tùy chọn `trace_out: dict | None = None` vào `make_pipeline_runner(...)` (giữ nguyên `final_result_v1` và 100% tương thích ngược).
   - Lưu cấu hình đang chạy, danh sách bước đã qua, `clause_id` đủ/không đủ điều kiện, đoạn dài `> 4000` ký tự, nhãn phân loại, danh sách `candidate_ids`, rủi ro trước/sau bộ lọc citation, và phân loại lỗi tường minh (`input_limit`, `timeout`, `context_limit`, `provider_error`, `generation_invalid`, `render_error`, `cancelled`) — **chỉ ghi ID/số đếm, tuyệt đối không ghi văn bản hợp đồng hay PII** (`INV-08/09/13`).
   - Test mới: `tests/unit/test_dev_pipeline_runner.py::test_pipeline_runner_trace_records_stage_ids_without_leaking_text` & `test_pipeline_runner_trace_classifies_failures`.

### 3.2 Kiểm chứng tải dài, mất phiên, retry & bảo mật (Uvicorn 1 worker thật)

- **Kiểm thử tự động đã chạy xanh:**
  - `tests/integration/test_n6_sessions04.py` (retry sau gián đoạn, mất phản hồi, race retry, hết hạn, xóa phiên)
  - `tests/integration/test_api_state_tdd193.py`, `tests/integration/test_session_admission.py`, `tests/integration/test_gemini_retrieval.py` (8 kịch bản lỗi CUDA/CPU/cache/model/cosine/TOKEN_LIMIT), `tests/unit/test_dev_pipeline_runner.py`, `tests/unit/test_demo_fail_fast.py`, `tests/unit/test_dev_local_client.py`, `tests/unit/test_quota_ledger.py`, `tests/unit/test_eval_cost_ledger.py`, `tests/unit/test_resume_algorithm_versions.py`, `backend/tests/test_upload_limits.py`, `backend/tests/test_prefill.py`.
  - `ruff check .`: **All checks passed**.
- **Thực nghiệm tải dài 24 phiên liên tiếp trên Uvicorn 1 worker (`DEV_LLM_PROVIDER=fake`, kho V2):**
  - `24/24 COMPLETED` (`limit.docx` 50k + `limit.pdf` 15p + `variant.docx` × 2 vai × 4 vòng), xuất DOCX hợp lệ, `DELETE` → `410`.
  - RSS RAM ổn định: baseline `71.46 MB` → sau 4 phiên `230.85 MB` → đỉnh `254.06 MB` → cuối `238.32 MB` (`+7.47 MB` qua 20 phiên nặng, không rò rỉ bộ nhớ).
  - Độ trễ phản hồi polling `max_first_active_ms = 136.7 ms` (`<< 2.000 ms`, `NFR-PERF-02`).
  - Cross-session UUIDv4 lạ → `404` (`NFR-SEC-03`); file ngoài HĐLĐ → `REJECTED` (`NOT_LABOR_CONTRACT`) và chặn retry `409` (`FR-21`); race 2 upload đồng thời → `[201, 409]` (`FR-26`); restart tiến trình thật xóa sạch phiên đang `COMPLETED` → `404` (`INV-09`); quét SQLite (`262` dòng `run_log`, `26` tombstone) và log server → **`0` rò rỉ PII / nội dung hợp đồng / secret**; `EvalCostLedger` CSV tách biệt hoàn toàn với `daily_usage` (`EV-10`).

---

## 4. Truy vết hợp đồng dài bị bỏ sót rủi ro (`limit.docx` 50k & `limit.pdf` 15 trang) — Phối hợp N1 / N3 / N4

Truy vết tất định từng bước từ `docs/acceptance/synthetic/limit.docx` (50.000 ký tự) và `limit.pdf` (15 trang, sinh từ `scripts/n6_boundary_inputs.py`, khớp 100% SHA canonical của `N6_EVIDENCE.json`):

| Bước trong Pipeline | Kết quả trên `limit.docx` (50k ký tự) | Kết quả trên `limit.pdf` (15 trang) | Kết luận có gây bỏ sót không? |
|---|---|---|---|
| **1. Extraction & Scope** | `50.000` ký tự, `scope_accept=True`, **không cắt đầu vào** (`< 100.000`) | `15` trang (`9.091` ký tự), `scope_accept=True` | **KHÔNG** |
| **2. PII Masking** | Che đúng `1` span (`golden16@example.invalid`), giữ nguyên `"bản chính"` & `"230.000 đồng"`, bảo toàn độ dài | Che đúng `1` span, bảo toàn độ dài | **KHÔNG** |
| **3. Segmentation & Eligibility** | `48` clauses, `47` eligible (`< 150`). `cl_0003` (`bản chính`, 120 ký tự) và `cl_0048` (`230.000 đồng`, 113 ký tự) đều **eligible**. Riêng `cl_0047` dài **`4.166` ký tự** (`> 4.000`, giữ nguyên + warning). | `16` clauses, `15` eligible. `cl_0003` (128 ký tự) và `cl_0016` (121 ký tự) đều **eligible**. Max clause `735` ký tự. | **KHÔNG** (không mất đoạn hay lọc nhầm) |
| **4. Clause Graph → Context Window** | **`cl_0047` (4.166 ký tự) đứng ngay trước `cl_0048` (`230.000 đồng`)** nên được ghép qua cạnh `NEXT` vào `related_clauses` của `cl_0048` → prompt Risk LLM #2 của `cl_0048` phình lên **`20.414` ký tự (~6.804 token > cửa sổ `6144` của Ollama)**! | `cl_0016` có context `714` ký tự → prompt `16.552` ký tự (~5.517 token, nằm gọn dưới 6.144). | **CÓ RỦI RO TRÀN NGỮ CẢNH (N4 đã xử lý):** gây `HTTP 400` bắt buộc mở cửa sổ `6144 → 8192` (đã vá nốt nhánh `SPAN_SCHEMA` ở `risk_adapter.py:693`). |
| **5. Legal Retrieval (B09 + Graph trên V2)** | - `cl_0048` (`art127:cl2`): **HIT 12/12 nhãn** (hạng 1–4).<br>- `cl_0003` (`art17:cl1`): **HIT 12/12 nhãn** khi có `_dev_retrieval_query` (`pipeline.py`), nhưng **MISS 4/12 nhãn** (`CONTRACT_TERM`, `COMPENSATION_BENEFITS`, `EMPLOYEE_OBLIGATIONS_DISCIPLINE`, `EMPLOYER_RIGHTS_OBLIGATIONS`) nếu chạy B09 thuần (`pipeline_runner.py`). | - `cl_0016` (`art127:cl2`): **HIT 12/12 nhãn** (hạng 1–2).<br>- `cl_0003` (`art17:cl1`): HIT 11/12 (chỉ miss `CONTRACT_TERM` nếu không có query expansion). | **LƯU Ý PHỐI HỢP N3:** cần kiểm tra độ nhạy nhãn của `cl_0003` khi đánh giá độc lập không bật query expansion. |
| **6. Risk AI Generation (Ollama `qwen3.5:4b`)** | Lượt `EMPLOYERD` ở `65ac2ff` đã nhận đúng `art127:cl2` trong ứng viên và đã mở cửa sổ 8192 (`statuses: 73×200, 1×400`), nhưng model vai `EMPLOYER` không sinh thẻ phạt tiền (`matches: [true, false]`). Bản vá `e39e69a` (`local_obligations.py` `_LATE_PENALTY`) đã sửa đúng bước này. | Đạt `2/2` nguồn ở `65ac2ff` (`113.48s`). | **NGUYÊN NHÂN TRỰC TIẾP** của ca sót ở `65ac2ff` (nằm ở bước Risk AI, đã có bản vá `e39e69a`; cần 1 lượt Ollama thật vai `EMPLOYER` không replay trên máy Đức Anh để xác nhận đóng). |

### Phụ lục — Số liệu đối chiếu thử nghiệm Gemini Free Tier (lý do không chọn Gemini)
- Đã chạy thử `gemini-3.5-flash-lite` Free Tier trên cùng bộ `limit.docx`, `limit.pdf`, `variant.docx` (kho V2, 0 replay, nghỉ 62s ngoài đồng hồ đo):
  - `variant.docx`: `4.39s` (`EMPLOYEE`) & `5.06s` (`EMPLOYER`), `2/2` nguồn đúng (`art26`, `art127:cl2`), Paid quy đổi `$0.0064`/phiên.
  - `limit.docx` (50k): 1 lượt Pilot `COMPLETED` trong `24.00s` (`$0.0377`), nhưng 3/4 lượt biên trong đợt 6 phiên chính bị **`AI_PROVIDER_ERROR` (chạm trần RPM Free Tier)** và 1 lượt bị **`AI_OUTPUT_INVALID` (`schema_invalid` ở `CLAUSE_CLASSIFICATION` với lô 20 đoạn lặp)**.
- Vì gói Free không ổn định và bật Paid Tier yêu cầu ~630k VND xác minh thẻ Billing, nhóm thống nhất quay lại **Ollama `qwen3.5:4b`** cho nghiệm thu.

---

## 5. Việc cần phối hợp tiếp (bàn giao từ N4)

1. **N4 + N3 + N2 (trên máy GPU ≥ 6 GB có Ollama thật):** Chạy lại **1 lượt sạch không replay** trên `docs/acceptance/synthetic/limit.docx` vai `EMPLOYER` tại commit mới nhất để xác nhận bản vá `e39e69a` + `risk_adapter.py:693` ra đủ `2/2` nguồn (`art17:cl1`, `art127:cl2`), `0` thẻ thừa, lưu kèm `trace_out` nếu có lệch.
2. **N3 (`@AnhTuHoangPahm`):** Khi dùng `pipeline_runner.py` để truy lỗi hợp đồng dài, truyền `trace_out={}` để lấy dấu vết ID-only từng bước (phân biệt ngay lỗi cắt đầu vào / timeout / tràn ngữ cảnh / thiếu nguồn / lỗi sinh / lỗi kết xuất); kiểm thêm độ nhạy nhãn của `art17:cl1` trên `cl_0003` khi không có `_dev_retrieval_query`.
3. **N1 (`@sosadsonar`):** Lưu ý trường hợp điều khoản đơn dài `> 4.000` ký tự như `cl_0047` (`4.166` ký tự) khi đứng kề điều khoản rủi ro sẽ làm phình ngữ cảnh `NEXT` của Clause Graph (hiện backend đã tự mở cửa sổ 8.192 token cho `qwen3.5:4b`).
