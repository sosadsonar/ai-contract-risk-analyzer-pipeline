# AI Contract Risk Analyzer — Pipeline

> **NHÓM 6 · 21/12/2026** · [Xem phần đã tích hợp, việc P0/P1 của N1–N5 và các mục cần nhóm chốt](NHOM6_STATUS.md).

Hệ thống AI hỗ trợ phân tích hợp đồng lao động tiếng Việt: tách điều khoản, phân loại (12 nhãn), gán mức rủi ro và cờ cần review.

## Chạy thử nhanh

```bash
git clone --recurse-submodules https://github.com/sosadsonar/ai-contract-risk-analyzer-pipeline.git
cd ai-contract-risk-analyzer-pipeline

python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .'[dev]'

cp .env.example .env        # rồi điền GEMINI_API_KEY (hoặc dùng Qwen local qua Ollama)

python scripts/smoke_pipeline.py # toàn pipeline với provider giả, không cần API key
# test gọi LLM thật / Ollama: xem CONTRIBUTING.md §3 (pytest -m llm | llm_local)
```

Chạy kiểm thử tự động: `pytest` từ thư mục gốc (CI chạy cùng lệnh trên mỗi push/PR — `.github/workflows/ci.yml`).

Hướng dẫn đầy đủ (cài đặt, `.env`, CI, quy trình Git, submodule dữ liệu, đổi taxonomy): xem [CONTRIBUTING.md](CONTRIBUTING.md).

Chạy demo Risk bằng DOCX tổng hợp và Ollama, không cần submodule dữ liệu: xem [hướng dẫn N2 Dev](docs/N2_DEV_DEMO.md).

## Chạy Gemini với V3 và B + Top đầu

### 1. Chuẩn bị kho luật V3

Chạy từng lệnh từ gốc repo. Ví dụ dùng PowerShell 7 trên Windows. Nếu đã clone repo, lấy submodule đúng phiên bản bằng lệnh sau.

```powershell
git submodule update --init --recursive
```

Nhận riêng thư mục **`data/legal_corpus_v3_draft/`** từ người bàn giao. Đặt ngay dưới `data/` ở gốc repo, giữ nguyên nội dung. Cả lệnh tạo database và lệnh chạy Gemini đều đọc đường dẫn này, kể cả khi đã có SQLite.

```powershell
Get-ChildItem data/legal_corpus_v3_draft -Name
```

Kiểm tra có `manifest.yaml`, `provisions.jsonl`, `edges.jsonl`, `label_map.yaml` và `review/`. Nếu thiếu, lấy lại gói V3 trước khi tiếp tục.

### 2. Cài thư viện CPU

Kích hoạt môi trường Python của bạn (Conda hoặc venv, xem [hướng dẫn cài đặt](CONTRIBUTING.md#12-cài-môi-trường-python)). Nếu đã kích hoạt thì chạy thẳng hai lệnh dưới đây. Nên dùng Python 3.12 cho môi trường mới.

```powershell
python --version
python -m pip install -e ".[dev,retrieval-c]"
```

Không cần CUDA, thư mục `runtime/ort-gpu/`, MiniLM hoặc Ollama.

### 3. Tải model embedding một lần

SQLite lưu vector luật. Máy chạy API vẫn cần model để tạo vector cho điều khoản mới. Nếu đã có đủ ba tệp đúng phiên bản, bỏ qua bước này. Nếu thiếu, chạy các lệnh sau trong cùng cửa sổ PowerShell và chỉ tải các tệp còn thiếu. Tệp cuối khoảng 2,27 GB.

```powershell
$rev = "dea33aa1ab339f38d66ae0a40e6c40e0a9249568"
$dir = "runtime/ait-$rev"
$url = "https://huggingface.co/AITeamVN/Vietnamese_Embedding/resolve/$rev/onnx"
New-Item -ItemType Directory -Force $dir
curl.exe -fL --retry 2 "$url/tokenizer.json" -o "$dir/tokenizer.json"
curl.exe -fL --retry 2 "$url/model.onnx" -o "$dir/model.onnx"
curl.exe -fL --retry 2 "$url/model.onnx_data" -o "$dir/model.onnx_data"
Get-ChildItem $dir -File
```

Nếu tải bị ngắt, chạy lại lệnh của tệp đó. Trên macOS/Linux dùng `curl` thay cho `curl.exe` trong PowerShell.

### 4. Kiểm tra hoặc tạo database bằng CPU

Nếu nhận được `legal_embeddings_v3.sqlite3`, đặt tệp vào `runtime/`. Kiểm tra đường dẫn bằng lệnh sau.

```powershell
Test-Path runtime/legal_embeddings_v3.sqlite3
```

- **True** và database đi cùng phiên bản kho V3 đang dùng → chuyển sang bước 5.
- **False**, kho luật đã đổi hoặc cache không khớp → dừng API nếu đang chạy, rồi chạy lệnh dưới đây. Lệnh dùng CPU mặc định và thay thế cache V3 sau khi kiểm tra thành công.

```powershell
python -B scripts/c_build.py --v3
```

Với bản V3 hiện tại, kết quả có 368 căn cứ và dòng `build_s` kèm số byte. Giữ `--v3` vì bỏ cờ này sẽ tạo database V2. Không cần chạy lại mỗi lần mở API.

### 5. Chạy E2E và kiểm tra embedding

Nếu chưa có `.env`, sao chép từ `.env.example`. Đặt `APP_ENV=dev` và điền `GEMINI_API_KEY` trong `.env` cục bộ. V3 đang là `DRAFT`. Trong terminal đã kích hoạt môi trường Python, chọn CPU và khởi động API.

```powershell
$env:EMBEDDING_DEVICE = "cpu"
$model = Read-Host "Nhập ID model Gemini của bạn (gemini-...)"
python -B scripts/start_gemini.py --model $model
```

Mở terminal thứ hai từ gốc repo. Chạy `npm ci` lần đầu hoặc khi lockfile thay đổi.

```powershell
Set-Location frontend
npm ci
npm run dev
```

Khởi động API chưa gọi Gemini. Khi phân tích, ứng dụng gửi văn bản đã che PII tới Gemini và có thể phát sinh phí. Mở URL Vite in ra và phân tích một hợp đồng mẫu.

Kiểm tra log backend khi nạp bộ truy xuất. `retrieval=protected device=cpu` xác nhận đã nạp model và cache trên CPU. Nếu thấy `retrieval=B09`, API có thể vẫn trả kết quả nhưng đã dùng chế độ dự phòng.

- Với `CACHE_ERROR`, tạo lại database ở bước 4 rồi khởi động lại API.
- Với `MODEL_ERROR`, kiểm tra thư viện và ba tệp ở bước 2–3 rồi khởi động lại API.

Nếu chạy bằng Uvicorn trực tiếp, đặt `DEV_LLM_PROVIDER=gemini`, `GEMINI_MODEL_ID` và `LEGAL_CORPUS_DIR=data/legal_corpus_v3_draft` trong môi trường. Đường dẫn kho khai báo tường minh có ưu tiên cao hơn mặc định.

## API phiên tuần 2 (chỉ môi trường dev)

Từ thư mục gốc: `python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000`. API tạo UUIDv4, giữ phiên trong RAM, lease xử lý một phiên, giới hạn upload streaming 10 MiB, rate theo HMAC IP, tombstone SQLite 24 giờ. SQLite tại `OPS_DB_PATH` chỉ chứa metadata; không phục hồi nội dung phiên sau restart. `RATE_LIMIT_HMAC_SALT` vắng trong dev được tạo ngẫu nhiên mỗi process; cấu hình salt cố định nếu cần rate ổn định qua restart. Dev chỉ áp dụng quota khi có cả `DAILY_LLM_CALL_QUOTA` và `SESSION_CALL_RESERVE`; runner sample không gọi provider, không trừ counter.

Từ tuần 5 (X-19) API chạy **pipeline thật** (`backend/app/pipeline.py`: extraction → scope → che PII → segmentation → Clause Graph → LLM #1 → retrieval → LLM #2 → citation validation → assembly) khi có provider: `DEV_LLM_PROVIDER=fake` (offline, tất định, chỉ để smoke/ghép frontend), `local` (Ollama) hoặc `gemini` có `GEMINI_API_KEY` + `GEMINI_MODEL_ID`. Dev không có provider vẫn trả fixture mẫu. `APP_ENV=demo/eval` luôn chạy pipeline thật và fail-fast khi thiếu key/model/quota/reserve/salt hoặc corpus chưa `APPROVED`.

## Tài liệu

- [Bàn giao Milestone C](evaluation/C_HANDOFF.md) — cấu hình retrieval Dev, benchmark CPU/GPU và cách chạy Exact5 với Ollama cho hai vai.
- [docs/CLAUSE_TAXONOMY.md](docs/CLAUSE_TAXONOMY.md) — 12 nhãn clause (con trỏ tới taxonomy nguồn; không còn tier)
- [docs/CLAUSE_TAXONOMY_FREEZE.md](docs/CLAUSE_TAXONOMY_FREEZE.md) — đóng băng MS-1 + chính sách đa nhãn (OI-10)
- [docs/DATA_PLAN.md](docs/DATA_PLAN.md) — hiện trạng dataset và con trỏ tới BRD §8.2
- `ai_pipeline/data/` — submodule dữ liệu (repo `data` của Người 2)
