# AI Contract Risk Analyzer — Pipeline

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

Từ gốc repo, sau khi cài phụ thuộc và dựng cache theo [bàn giao C](evaluation/C_HANDOFF.md), đặt `GEMINI_API_KEY` trong `.env` cục bộ. V3 hiện là `DRAFT`, dùng `APP_ENV=dev`. Nếu máy vẫn cấu hình Ollama, lệnh sau chọn Gemini và V3 riêng cho tiến trình API, giữ nguyên `.env`.

```powershell
conda activate legal_ai
$model = Read-Host "Nhập ID model Gemini của bạn (gemini-...)"
python -B scripts/start_gemini.py --model $model
```

Khởi động API chưa gọi Gemini. Upload để phân tích sẽ gửi văn bản đã che PII tới Gemini và có thể phát sinh phí. Chạy frontend như bình thường. Không cần Ollama. Nếu chạy bằng Uvicorn trực tiếp, đặt `DEV_LLM_PROVIDER=gemini`, `GEMINI_MODEL_ID` và `LEGAL_CORPUS_DIR=data/legal_corpus_v3_draft` trong môi trường. Đường dẫn kho khai báo tường minh có ưu tiên cao hơn mặc định.

## API phiên tuần 2 (chỉ môi trường dev)

Từ thư mục gốc: `python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000`. API tạo UUIDv4, giữ phiên trong RAM, lease xử lý một phiên, giới hạn upload streaming 10 MiB, rate theo HMAC IP, tombstone SQLite 24 giờ. SQLite tại `OPS_DB_PATH` chỉ chứa metadata; không phục hồi nội dung phiên sau restart. `RATE_LIMIT_HMAC_SALT` vắng trong dev được tạo ngẫu nhiên mỗi process; cấu hình salt cố định nếu cần rate ổn định qua restart. Dev chỉ áp dụng quota khi có cả `DAILY_LLM_CALL_QUOTA` và `SESSION_CALL_RESERVE`; runner sample không gọi provider, không trừ counter.

Từ tuần 5 (X-19) API chạy **pipeline thật** (`backend/app/pipeline.py`: extraction → scope → che PII → segmentation → Clause Graph → LLM #1 → retrieval → LLM #2 → citation validation → assembly) khi có provider: `DEV_LLM_PROVIDER=fake` (offline, tất định, chỉ để smoke/ghép frontend), `local` (Ollama) hoặc `gemini` có `GEMINI_API_KEY` + `GEMINI_MODEL_ID`. Dev không có provider vẫn trả fixture mẫu. `APP_ENV=demo/eval` luôn chạy pipeline thật và fail-fast khi thiếu key/model/quota/reserve/salt hoặc corpus chưa `APPROVED`.

## Tài liệu

- [Bàn giao Milestone C](evaluation/C_HANDOFF.md) — cấu hình retrieval Dev, benchmark CPU/GPU và cách chạy Exact5 với Ollama cho hai vai.
- [docs/CLAUSE_TAXONOMY.md](docs/CLAUSE_TAXONOMY.md) — 12 nhãn clause (con trỏ tới taxonomy nguồn; không còn tier)
- [docs/CLAUSE_TAXONOMY_FREEZE.md](docs/CLAUSE_TAXONOMY_FREEZE.md) — đóng băng MS-1 + chính sách đa nhãn (OI-10)
- [docs/DATA_PLAN.md](docs/DATA_PLAN.md) — hiện trạng dataset và con trỏ tới BRD §8.2
- `ai_pipeline/data/` — submodule dữ liệu (repo `data` của Người 2)
