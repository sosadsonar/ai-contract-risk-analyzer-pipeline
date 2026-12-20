# A10 · Báo cáo kiểm tra và bàn giao Milestone B
*A10 là bước cuối trong milestone A*

## Kết quả chuyển đổi

**Chọn `candidate_fast` cho Dev ngoại tuyến.** Lần kiểm tra trên Windows với Python trong
`legal_ai` dùng gói đã đổi tên, chỉ có 32 file, và bắt đầu với thư mục báo cáo chưa tồn tại.
Cả 2.096 danh sách (4 cấu hình × 262 đầu vào × 2 chế độ Graph) khớp đợt đối chiếu trước
về ID, thứ tự, hạng và fallback. 44 dòng A07 cũng khớp bản gốc. Độ trễ phụ thuộc máy.
Chưa chạy trên Linux thực.

Kết quả xác minh ngày 20/12/2026 trên Windows

- Lệnh kiểm tra trả về `A10 OK`. SHA-256 sau chuyển đổi là
  `a507b406cbe979dd15c8eff9576f76732a794a0225edee3d33e60d9adb7290f7`.
  Khi đổi phiên bản, dùng giá trị trong file khóa đi kèm commit.
- Đã chạy A10, bốn cấu hình và B09 với cấu hình từ `.env`. Cả 32 file trong `hand-off/` khớp từng byte với gói nguồn và được Git bỏ qua.
- 73 test liên quan đã qua. Ruff không báo lỗi trên các file Python đã sửa.
- Không thấy file gói riêng, báo cáo cục bộ hoặc .env trong các đường dẫn index kiểm tra bên dưới.
  Phải kiểm tra lại sau khi stage thay đổi cuối cùng.

| Graph ON | D2 @5 | D2 @8 | D2 runtime @5 | X25 PROVIDED @5 |
|---|---|---|---|---|
| B01 | 5/30 | 5/30 | 6/30 | 5/5 |
| N2 | 8/30 | 8/30 | 6/30 | 5/5 |
| `candidate` | 23/30 | 23/30 | 19/30 | 5/5 |
| `candidate_fast` | 23/30 | 23/30 | 19/30 | 5/5 |

B09 hai vai đạt 18/30 ca đúng cả lỗi và đích với `candidate_fast`, so với 6/30 ở B01.
Xem [bảng và giới hạn đánh giá](MILESTONE_B.md) cùng [28 cấu hình gốc](RETRIEVAL_BENCHMARK.md#4-chọn-thí-nghiệm-trong-28-cấu-hình-gốc).

## A10 kiểm tra những gì?

Trước đây chỉ đổi kiểu xuống dòng của một file Python cũng làm khóa cũ từ chối chạy.
Đã bỏ cả `source_sha256` và `files` khỏi [lock.json](milestone_a_v1/lock.json).
32 file mã nguồn trong hai nhóm cũ không còn phải giữ nguyên byte để chạy B.
[Danh sách nguồn trong pins.py](../ai_pipeline/evaluation/retrieval_benchmark/pins.py)
vẫn dùng cho thông tin phiên bản từng lượt chạy. Nếu di chuyển một module trong danh sách,
cập nhật đường dẫn của nó ở đó. Sửa nội dung code hoặc tài liệu không cần khóa lại A10.

| Thành phần | Cách kiểm tra |
|---|---|
| Biên bản | [lock.sha256](milestone_a_v1/lock.sha256) chứa SHA-256 của đúng byte UTF-8, LF của `lock.json`. Git lưu hai file cùng phiên bản. |
| D1/D2 | Băm từng file trong 31 đầu vào của [input_paths](../scripts/measure_m8_dev.py), rồi băm JSON ánh xạ đường dẫn tương đối sang SHA-256, sắp khóa, không khoảng trắng. |
| A07 | Dựng lại trong RAM, băm JSON thụt 2 khoảng trắng, LF cuối file. Không phụ thuộc UUID, thư mục hoặc kiểu xuống dòng của hệ điều hành. |
| V2 và đối chứng | Giữ phiên bản kho, ngày, cấu hình baseline, thứ tự Graph, các ngưỡng và số trúng kỳ vọng. |
| Dev50, X25 | Kiểm khóa Dev50, nhãn Qwen, truy vấn, đích X25. Bốn hash đối chứng dùng mã ca, danh sách ID theo thứ tự và hạng đích OFF/ON, bỏ thời gian và ID lượt chạy. |

Module N2 từ gói ngoài được [kiểm riêng trước khi nạp](../scripts/a07_dev.py).
Đây là mã thực thi bên ngoài repo. Nếu gặp `N2_DRIFT`, lấy lại bản N2 đã được rà soát.
Các file README, script chạy và bản sao kho luật trong gói không tham gia khóa A10.

## Kiểm tra sau khi clone

1. Lấy submodule đúng commit theo [CONTRIBUTING.md](../CONTRIBUTING.md) bằng
   `git submodule update --init --recursive`. Giữ commit đã ghim.
2. Nhận thư mục `hand-off/` riêng và đặt ở gốc repo. Giữ nguyên `data/intake/restricted/`
   (30 file D1/D2), `data/processed/clauses_v06.csv` và `other_backend/app/legal/baseline_retriever.py`.
   Không cần kèm báo cáo cũ hoặc thư mục `temp/`.
3. Tại gốc repo, nếu chưa có `.env` thì chạy `Copy-Item .env.example .env`. Nếu đã có,
   giữ nguyên các giá trị khác. Cập nhật hai dòng này theo [`.env.example`](../.env.example).

```dotenv
PYTHONPATH=backend
CRA_M8_DEV_PACKAGE=hand-off
```

Cấu hình một lần. Các runner tự thêm gốc repo vào đường dẫn import và đọc `.env` khi chạy.
Nếu lưu gói ở nơi khác, đặt `CRA_M8_DEV_PACKAGE` thành đường dẫn tương đối từ gốc repo
hoặc đường dẫn tuyệt đối đến thư mục chứa `data/` và `other_backend/`. Nếu tiến trình đã có
biến cùng tên, giá trị đó được ưu tiên.

Từ gốc repo, mở PowerShell 7 bằng `pwsh -NoProfile` rồi chạy

```powershell
(& conda shell.powershell hook) | Out-String | Invoke-Expression
conda activate legal_ai
python -B -m scripts.a10_lock --list-inputs
python -B -m scripts.a10_lock
if ($LASTEXITCODE -ne 0) { throw 'A10 chưa khớp' }
python -B scripts/b_dev.py candidate candidate_fast
```

Chờ `A10 OK`, mã thoát 0 và đủ bốn dòng kết quả. Mở `README.md` và `changes.md`
trong thư mục mới mà runner in ra dưới `reports/evaluation/retrieval/`.
B09 tùy chọn cần `psutil`, chạy `python -B scripts/b09_dev.py` rồi đọc `summary.json`.
Bản clone thiếu gói nội bộ vẫn có thể kiểm tra riêng cặp file khóa bằng
`python -B -c "from ai_pipeline.evaluation.retrieval_benchmark import a10; a10.load(); print(a10.checksum())"`.

| Dấu hiệu | Việc cần làm |
|---|---|
| `A10_DRIFT` | Đối chiếu `lock.json`, `lock.sha256` và `.gitattributes` với cùng commit. Kiểm tra LF bằng `git ls-files --eol evaluation/milestone_a_v1`. |
| Thiếu file, `PACKAGE_DRIFT` | Kiểm tra CRA_M8_DEV_PACKAGE trong .env và đủ 32 đường dẫn bằng `--list-inputs`. Giữ nguyên byte dữ liệu đã bàn giao. |
| `A10_DATA_DRIFT`, `DEV50_DRIFT`, `INPUT_DRIFT`, `X25_DRIFT` | Đọc tên trường thay đổi, kiểm tra phiên bản nguồn, nhãn và đáp án tương ứng. |
| `A07_RECEIPT_DRIFT`, `POOL_DRIFT`, `A10_COUNTS` | Kiểm tra thay đổi phân đoạn, nhãn, thứ tự ID và hạng đối chứng. Không lấy kết quả mới thay kỳ vọng chỉ để test qua. |

## Khi chủ đích thay dữ liệu

[Tiện ích tạo khóa](../scripts/a10_lock.py) mặc định chỉ kiểm tra.
Khi có bản dữ liệu mới đã được rà soát, cập nhật các đầu vào và khóa nguồn tương ứng trước (Dev50, X25, V2 nếu có).
Chạy lệnh đầu để xem nhóm checksum thay đổi. Nếu có thay đổi file trong phạm vi A10, dùng
`--write` trong nhánh dành cho phiên bản mới, rồi xem diff và chạy lại đối chứng.

```powershell
python -B -m scripts.a10_lock
# Chỉ chạy các lệnh sau khi đã xem thay đổi dự kiến
python -B -m scripts.a10_lock --write
git diff -- evaluation/milestone_a_v1
python -B -m scripts.a10_lock
python -B scripts/b_dev.py candidate candidate_fast
```

Lệnh ghi chỉ cập nhật cặp file khóa A10. Các khóa đầu vào độc lập vẫn được kiểm tra.
Lệnh từ chối thay biên nhận A07 hoặc danh sách đối chứng khi dữ liệu tương ứng giữ nguyên.
Nếu đổi đáp án, ngưỡng, mô hình hay kết quả chuẩn, cần đánh giá và lập mốc mới riêng.
Giữ mốc cũ trong lịch sử Git để đối chiếu.

## Trước khi đưa lên GitHub

- Commit cùng nhau `.env.example`, [retrieval_env.py](../scripts/retrieval_env.py), file khóa, `.gitattributes`, `.gitignore`, mã runner, [a10.py](../ai_pipeline/evaluation/retrieval_benchmark/a10.py),
  [a10_lock.py](../scripts/a10_lock.py), test và tài liệu. Kiểm tra file mới chưa được Git theo dõi
  bằng `git status --short`. Khi một file có cả thay đổi đã stage và chưa stage, xem cả hai bản diff.
- Chuyển riêng thư mục `hand-off/` qua kênh nội bộ cho người có quyền. Git bỏ qua thư mục này.
  Không đưa file hợp đồng, dữ liệu restricted, báo cáo từng ca, `.env` hoặc bản nén gói lên GitHub.
  Quy tắc ignore không loại bỏ file mà Git đã theo dõi.
- Rà soát danh sách bên dưới. Lệnh cuối chỉ tìm tên file trong index. Nếu có kết quả,
  xem lại trước khi commit. Không cần push thư mục báo cáo để người khác chạy B.

```powershell
git status --short
git diff --cached --stat
git diff --cached --check
git ls-files -- 'hand-off/*' 'hand-off.*' 'temp/*/data/*' 'temp/*/other_backend/*' 'reports/evaluation/retrieval/*' '.env'
```
