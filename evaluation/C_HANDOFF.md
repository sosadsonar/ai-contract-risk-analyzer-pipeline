# Bàn giao Milestone C · Retrieval hợp đồng lao động

**20/12/2026 · Nội bộ · Đã hoàn tất thử nghiệm Dev**

Team chốt **B + Top đầu, kho V3, thiết bị auto, batch 4**. Đã tích hợp vào pipeline chính của FastAPI khi chọn Gemini. V3 đang ở trạng thái `DRAFT`, chỉ dùng trong Dev. Chế độ demo/eval vẫn yêu cầu kho `APPROVED`. Chưa gọi Gemini thật.

| Câu hỏi | Kết quả đã kiểm tra |
|---|---|
| GPU có làm đổi kết quả? | 2.096/2.096 danh sách trên V3 khớp CPU về ID và thứ tự, qua bốn cỡ lô và hai chế độ Graph. |
| Tốc độ trên RTX 4050 ra sao? | D2 runtime, lô 4 mất 10,42–13,52 ms/đoạn tính trung bình. p95 chờ cả lô là 74,00–82,17 ms, vượt ngân sách 20 ms. |
| Retrieval tìm được bao nhiêu đích? | V3, D2 runtime, Graph ON đạt 24/30 ở Top 5 và 25/30 ở Top 8. |
| Hợp đồng 042 đạt 4/5 chưa? | Cả hai vai đạt 3/5 nếu yêu cầu đến khoản, điểm và 4/5 nếu chỉ chấm đến Điều. Chưa đạt ngưỡng chấm chặt. |

**Phạm vi bàn giao.** Đã chạy thử upload, phân tích, xuất DOCX và kết thúc phiên trên cả hai vai với cache V3 và CUDA thật, mô phỏng phản hồi ở lớp HTTP của Gemini. Chưa có xác nhận độc lập trên họ hợp đồng mới. Mức 80% ở Top 5 đo khả năng tìm căn cứ, không đo tỷ lệ cảnh báo cuối đúng cả lỗi và luật.

## 1. Cấu hình đã chốt

1. B dùng `candidate_fast` của Milestone B, kết hợp nhãn và BM25 có tiêu đề. Nhãn đầu `OTHER` đi qua nhánh N2.
2. Model `AITeamVN/Vietnamese_Embedding` v1 chạy ONNX. Vector CLS 1.024 chiều, float32, chuẩn L2. SQLite chỉ lưu vector luật và thông tin kiểm tra. Khi nạp, kiểm phiên bản, hash và ánh xạ ID. Lọc theo ngày phân tích trước khi xếp hạng cosine bằng NumPy.
3. Mỗi nhánh lấy tối đa 8 ID. Giữ nguyên 3 vị trí đầu của B, lấy phần còn lại theo RRF với k = 60. Đưa tối đa 8 ID vào Legal Graph, bảo vệ thêm 2 vị trí dự phòng. LLM chỉ nhận căn cứ hợp lệ trong danh sách cuối.
4. Dùng lô 4 khi nhiều đoạn trong cùng hợp đồng đã sẵn sàng. Với một đoạn, xử lý ngay. Trong Exact5, runner tính trước cosine trên văn bản đã che PII rồi giải phóng model embedding trước khi nạp Qwen để phù hợp VRAM 6 GB.

| Thành phần | Phiên bản hoặc đường dẫn |
|---|---|
| Kho đối chứng A10 | V2 đã duyệt, 192 căn cứ, `runtime/legal_embeddings.sqlite3` |
| Kho Dev tiếp theo | V3 `n2_guidance_graph_20261219`, 368 căn cứ, 90 cạnh, `runtime/legal_embeddings_v3.sqlite3` |
| Embedding | Revision `dea33aa1ab339f38d66ae0a40e6c40e0a9249568`, FP32, tắt TF32 |
| Máy đo | Windows 11, Python 3.14, ONNX Runtime 1.32.0, RTX 4050 Laptop 6 GB, driver 617.71 |
| Ollama | `qwen2.5:7b-instruct`, ID `845dbda0ea48`, context 8.192, nhiệt độ 0. Phân loại lô 2, phân tích rủi ro lô 1. |

## 2. Kết quả và cách đọc

### Retrieval trên Dev

Mỗi ô là số ca có đúng ID đích ở **Top 5 / Top 8** sau Graph. Đọc hai cột V2 để đánh giá thay đổi thuật toán. Đọc hai cột B + Top đầu để đánh giá đổi kho trên cùng đích đã khóa.

| Nhóm | B09 trên V2 | B + Top đầu trên V2 | B + Top đầu trên V3 |
|---|---:|---:|---:|
| D2 /30 | 23 / 23 | 25 / 26 | 26 / 26 |
| D2 runtime /30 | 19 / 19 | 24 / 24 | 24 / 25 |
| D1 /14 | 7 / 8 | 7 / 8 | 6 / 7 |
| Dev50 AI /50 | 40 / 41 | 45 / 46 | 44 / 44 |
| Dev50 Qwen /50 | 36 / 38 | 43 / 45 | 44 / 45 |
| X-25 PROVIDED /5 | 5 / 5 | 5 / 5 | 5 / 5 |

V3 làm thay đổi 452/524 danh sách so với V2. D2 runtime giữ 24/30 ở Top 5 nhưng cứu một ca và mất một ca. D1 và Dev50 AI có hồi quy. Bốn cỡ lô GPU trên cùng V3 giữ nguyên kết quả CPU. Không cộng mẫu số giữa các nhóm lặp văn bản hoặc giữa hai chế độ Graph.

### Exact5 · HDLD-042-2026

Ngày phân tích 18/12/2026. Đọc DOCX qua pipeline, kiểm tra từng vai ở `final_result_v1`. Một ca đạt khi **cùng một cảnh báo** ở đúng vị trí có nhãn mong đợi, trạng thái `SUPPORTED` và ID đích. Cách chấm theo Điều chỉ kiểm đến số Điều trong đáp án gốc. Bộ chấm kỹ thuật phân biệt cả khoản và điểm.

| Vị trí | Đích kỹ thuật | Hạng trong Top 8 | Kết quả giống nhau ở hai vai |
|---|---|---:|---|
| 2.2 · Giữ bản chính | Điều 17 khoản 1 | 1 | Đúng nhãn và ID |
| 4.1 · Thử việc | Điều 25 khoản 2 | Vắng | Đúng nhãn. Có Điều 25 và Điều 26, thiếu ID khoản 2. |
| 6.2 · Làm thêm bắt buộc | Điều 107 khoản 2 điểm a | 3 | Qwen chọn nhãn thay đổi đơn phương và Điều 108. |
| 7.3 · Lương làm thêm | Điều 98 khoản 1 điểm a | 1 | Đúng nhãn, đích nằm trong 8 ID đã dẫn. |
| 10.3 · Phạt tiền | Điều 127 khoản 2 | 1 | Đúng nhãn, đích nằm trong 8 ID đã dẫn. |

| Vai | Đúng nhãn | Đúng nhãn + Điều | Đúng nhãn + ID | Cảnh báo ngoài 5 vị trí | Thời gian |
|---|---:|---:|---:|---:|---:|
| Người lao động | 4/5 | 4/5 | 3/5 | 16 | 566,47 giây |
| Người sử dụng lao động | 4/5 | 4/5 | 3/5 | 16 | 613,50 giây |

Thời gian từng vai chưa gồm bước chuẩn bị embedding dùng chung. Chưa thẩm định giải thích, các ID đi kèm và 16 cảnh báo khác mỗi vai. Chưa thể coi toàn bộ cảnh báo khác là sai.

**Điều kiện tái lập quan trọng.** Lượt đầu với schema mặc định dừng vì Qwen báo thiếu căn cứ nhưng vẫn trả ID. Hai lượt hoàn tất dùng `local_evidence_anyOf_v1` riêng trong runner để ràng buộc JSON khi sinh. Qwen vẫn được trả danh sách rỗng hoặc thiếu căn cứ. Runner giữ nguyên bộ kiểm tra của pipeline, không đưa đáp án vào model. Kết quả này chưa xác nhận hành vi của API mặc định.

## 3. Người nhận cần chuẩn bị gì?

Chạy từ gốc repo bằng PowerShell 7 với `pwsh -NoProfile`. Lấy submodule đúng commit theo [CONTRIBUTING.md](../CONTRIBUTING.md). Các gói nội bộ sau được cấp riêng. Không đưa chúng, file .env, model, SQLite hay kết quả chi tiết lên Git.

| Mục đích | Đầu vào ngoài Git |
|---|---|
| Tái lập A10, B và benchmark C | Gói 31 file trong `hand-off/`. Xem [A10_HANDOFF.md](A10_HANDOFF.md) để đặt `CRA_M8_DEV_PACKAGE` và `PYTHONPATH`. |
| Dựng kho V3 | `data/legal_corpus_v3_draft/` gồm manifest, provisions, edges, label map và hồ sơ review. Giữ nguyên byte dữ liệu. |
| Chạy riêng Exact5 | Kho V3 và `.local/n2/N2_To_Tu_Exact5_20261219/received.zip` chứa DOCX đã ghim hash. Không cần gói D1/D2 để chạy riêng bước này. |
| Chạy GPU và Ollama | Ba file model ONNX, thư viện GPU cục bộ, Ollama tại `127.0.0.1:11434` với đúng model Qwen. |

### Cài đặt dùng chung

Nếu dùng Conda, khởi tạo hook rồi kích hoạt môi trường. Cài thư viện GPU vào thư mục riêng để bộ đo CPU vẫn chạy bằng bản CPU. Máy không có GPU có thể dừng sau phần tải model để chạy đối chứng CPU.

```powershell
(& conda shell.powershell hook) | Out-String | Invoke-Expression
conda activate legal_ai
python -m pip install -e ".[dev,retrieval-c]"
$rev = "dea33aa1ab339f38d66ae0a40e6c40e0a9249568"
$dir = "runtime/ait-$rev"
New-Item -ItemType Directory -Force $dir
foreach ($file in "model.onnx","model.onnx_data","tokenizer.json") {
    $url = "https://huggingface.co/AITeamVN/Vietnamese_Embedding/resolve/$rev/onnx/$file"
    curl.exe -fLsS --retry 2 $url -o "$dir/$file"
    if ($LASTEXITCODE -ne 0) { throw "Không tải được $file" }
}
python -m pip install --target runtime/ort-gpu --no-compile --no-deps -r scripts/requirements-cuda-win.txt
```

### Chạy pipeline chính với Gemini

V3 và model embedding phải có sẵn trên máy. Dựng cache một lần sau khi cài hoặc mỗi lần thay kho. CPU có thể dựng cache dùng chung với GPU. Muốn dựng nhanh bằng CUDA đã cài thì thêm `--cuda` vào lệnh dựng. Đặt `APP_ENV=dev` và `GEMINI_API_KEY` trong `.env` tại máy chạy. Không đưa khóa vào lệnh hoặc báo cáo.

```powershell
python -B scripts/c_build.py --v3
if ($LASTEXITCODE -ne 0) { throw "Chưa dựng được cache V3" }
$model = Read-Host "Nhập ID model Gemini (gemini-...)"
python -B scripts/start_gemini.py --model $model
```

[Trình khởi động](../scripts/start_gemini.py) chọn provider Gemini và thư mục V3 cho tiến trình này. Không cần Ollama. Dùng frontend như bình thường với API tại `127.0.0.1:8000`. Khi phân tích tài liệu, hai bước phân loại và phát hiện rủi ro gọi Gemini thật, có thể phát sinh phí. Kiểm tra `version_pins.corpus_version` trong kết quả. Khi chạy Uvicorn trực tiếp, lưu ý `LEGAL_CORPUS_DIR` đã đặt sẽ ghi đè thư mục mặc định.

- `EMBEDDING_DEVICE=auto` ưu tiên CUDA, chuyển sang CPU nếu không khởi tạo được hoặc lỗi khi encode. `cpu` và `cuda` dùng thiết bị cố định. `EMBEDDING_BATCH_SIZE=4` giới hạn mỗi lô trong một phiên. Có thể đổi `EMBEDDING_MODEL_DIR` và `EMBEDDING_CACHE_PATH` nếu máy dùng đường dẫn riêng.
- FastAPI nạp cache và model một lần. Khi cache lỗi hoặc không encode được, pipeline trả B trên cùng kho và ghi mã lý do cùng số lượt. Không ghi truy vấn, prompt hay vector hợp đồng. Chạy lại API sau khi sửa cache hoặc đổi thiết bị.
- Chế độ local/fake của API giữ retriever cũ. Bài Exact5 bên dưới dùng runner riêng. Kết quả Qwen không đại diện cho Gemini.

### Chạy nhanh Exact5 hai vai với Ollama

```powershell
nvidia-smi
python -B scripts/c_build.py --v3 --cuda
if ($LASTEXITCODE -ne 0) { throw "Chưa dựng được cache V3" }
ollama list
# Nếu thiếu model, chạy ollama pull qwen2.5:7b-instruct
python -B scripts/c_exact5.py
```

Mở thư mục `reports/evaluation/retrieval/C_exact5_*` vừa được in ra. Phải có `manifest.json`, `EMPLOYEE.json` và `EMPLOYER.json`. Đọc `exact` từng vai, sau đó kiểm `cases` để định vị lỗi. `rank` ở cấp báo cáo đếm số ca vào Top 8, còn `cases[].rank` là thứ hạng từng ca. Thư mục chỉ có manifest là lượt chưa hoàn tất.

### Đo lại retrieval từ đầu

Không cần Ollama cho nhóm lệnh dưới. Dùng nhãn Qwen đã ghim. Sau khi chạy A10 thành công, tạo đối chứng V2 mới và dùng thư mục vừa sinh cho V3. Nếu đã dựng đúng cache V3 ở bước Exact5, có thể bỏ lệnh dựng lại.

```powershell
python -B -m scripts.a10_lock
if ($LASTEXITCODE -ne 0) { throw "Kiểm tra lại gói A10" }
python -B scripts/c_build.py
if ($LASTEXITCODE -ne 0) { throw "Chưa dựng được cache V2" }
python -B scripts/c_dev.py
if ($LASTEXITCODE -ne 0) { throw "Chưa có đối chứng V2" }
$reports = "reports/evaluation/retrieval"
$ref = Get-ChildItem $reports -Directory -Filter 'C_20*' |
    Where-Object { Test-Path (Join-Path $_.FullName 'protected.json') } |
    Sort-Object Name -Descending | Select-Object -First 1
python -B scripts/c_build.py --v3 --cuda
if ($LASTEXITCODE -ne 0) { throw "Chưa dựng được cache V3" }
python -B scripts/c_batch.py $ref.FullName --cpu --v3
if ($LASTEXITCODE -ne 0) { throw "Chưa có đối chứng CPU V3" }
$cpu = Get-ChildItem $reports -Directory -Filter 'C_batch_v3_CPUExecutionProvider_*' |
    Sort-Object Name -Descending | Select-Object -First 1
python -B scripts/c_batch.py $cpu.FullName --v3
python -B scripts/c_batch.py $cpu.FullName --v3 --reverse-runtime
```

Trong thư mục GPU, mở `batch_4.json`. Kiểm `quality` theo từng nhóm, chỉ số 0 là OFF và 1 là ON. `changed` và `rank_changes` là các ca khác đối chứng CPU. Xem `timing.D2_runtime.ms_per_query` và `query_wait` để phân biệt chi phí trung bình với p50/p95 chờ. Mỗi lô có một lượt làm nóng và ba lượt đo.

## 4. Kiểm tra và tiếp quản

| Khi gặp | Cách xử lý |
|---|---|
| Thiếu gói nội bộ hoặc sai A10 | Đối chiếu đường dẫn và checksum theo A10. Không ghi lại khóa để che sai khác. |
| Sai phiên bản hoặc hash cache | Kiểm tra kho nguồn và revision model. Dựng lại đúng cache V2 hoặc V3, sau đó đo lại đối chứng CPU trên cùng cache. |
| CUDA không được nhận | Kiểm tra driver và thư mục `runtime/ort-gpu`. Bộ đo GPU và Exact5 dừng khi không chọn được CUDA. Không tính kết quả CPU thay thế vào phép đo GPU. |
| Lỗi nhánh embedding trong benchmark CPU | `c_dev.py` dùng B09 khi kho nguồn còn hợp lệ và ghi lý do fallback. Đọc số lượt fallback trước khi kết luận chất lượng. |
| Muốn quay về B | Chạy `python -B scripts/b_dev.py candidate_fast` trên V2. Không cần thay API hay cấu hình production. |

**Kiểm thử tích hợp** đã qua 1.678 test ngoại tuyến và Ruff. Dùng cấu hình giả cho lần kiểm tra toàn bộ, bỏ thư mục kiểm thử LLM thật. Các biến môi trường trong khối này chỉ áp dụng cho terminal kiểm thử. Mở terminal khác khi chạy Gemini thật.

```powershell
$env:DEV_LLM_PROVIDER = "fake"
$env:GEMINI_API_KEY = ""
$env:GEMINI_MODEL_ID = ""
python -m pytest --ignore=tests/llm
python -m ruff check .
```

### Việc tiếp theo theo nhóm

- **Retrieval và dữ liệu** kiểm tra vì sao khoản 2 Điều 25 vắng Top 8, so từng ca hồi quy V3 với V2 và rà trạng thái duyệt kho. Không gắn ID cố định theo đáp án.
- **AI và QA** tách lỗi chọn nhãn ở 6.2 khỏi lỗi tìm căn cứ. Rà cảnh báo dẫn đủ 8 ID và các cảnh báo ngoài đáp án. Khóa tiêu chí trước khi thử hợp đồng mới chưa dùng để chỉnh cấu hình.
- **Backend** theo dõi độ trễ toàn phiên và fallback khi thử Gemini. Giữ offset NFC và chỉ lưu embedding luật. Không chuyển V3 sang demo/eval khi chưa có phê duyệt kho.

### Tra cứu trong repo

- [Milestone B](MILESTONE_B.md) · [Kết quả C trên CPU](MILESTONE_C.md) · [Đối chiếu CPU, GPU và V3](MILESTONE_C_GPU.md)
- [Cache và cosine](../backend/app/legal/semantic.py) · [Xếp hạng](../backend/app/legal/ranking.py) · [Thiết bị và fallback](../backend/app/legal/protected_retriever.py) · [Pipeline](../backend/app/pipeline.py)
- [Dựng kho](../scripts/c_build.py) · [Benchmark CPU](../scripts/c_dev.py) · [Đo GPU](../scripts/c_batch.py) · [Chạy Exact5](../scripts/c_exact5.py)
