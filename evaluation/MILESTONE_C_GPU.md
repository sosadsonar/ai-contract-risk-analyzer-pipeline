# B + Top đầu trên RTX 4050 · 20/12/2026

Giữ 3 seed của B, RRF k = 60, tối đa 8 ID trước Graph, bảo vệ 2 backup. Cấu hình và mẫu A10 theo [Milestone C](MILESTONE_C.md). Chỉ đo retrieval. Các lượt này dùng lại nhãn Qwen đã khóa. Chưa đo khi model sinh cảnh báo cùng chiếm VRAM.

## Thiết kế

- RTX 4050 Laptop 6 GB, driver 617.71, ONNX Runtime 1.32.0, FP32, tắt TF32. CPU 6 luồng. Kiểm tra CUDAExecutionProvider được chọn đầu tiên và tắt tự động chạy lại trên CPU. Cả hai đọc cùng cache trong mỗi phiên bản. Cosine chính xác và Graph vẫn trên CPU.
- V2 gồm 192 căn cứ. V3 Dev gồm 368 căn cứ, 90 cạnh, phiên bản n2_guidance_graph_20261219, trạng thái DRAFT. Dựng riêng cache V3 trên GPU mất 6,36 giây sau khi nạp model 9,14 giây. SQLite 2.068.480 byte. Chuỗi luật dài nhất 1.041 token, 19 mục dài hơn 256, 5 mục dài hơn 512. Không cắt ngắn.
- Lấy liên tiếp theo thứ tự đầu vào và không ghép qua tài liệu D1, D2. Mỗi lô làm nóng 1 lần rồi đo 3 lần. Tính từ token hóa đến khi có toàn bộ ID Graph ON của lô, gồm cả chuyển kết quả về CPU. Không tính chờ gom lô hoặc khởi động. OFF chỉ kiểm chất lượng ngoài khoảng đo. Không lấy mẫu lỗi thay cho lượt thành công.
- **ms/đoạn** bằng tổng thời gian chia tổng số đoạn thực tế, kể cả lô cuối thiếu phần tử. **p95 chờ** gán thời gian hoàn tất lô cho từng đoạn. Nên dùng chỉ số này khi so với ngưỡng 20 ms. D2 runtime chỉ có 4 tài liệu với 8/8/7/7 ca, lô 8 có 12 lần đo. Kết quả chịu ảnh hưởng của tải máy, độ dài và padding.
- Mỗi cỡ lô so 262 đầu vào theo điều kiện × 2 chế độ Graph với CPU. Kiểm thứ tự từng ID, hạng đích, hit mất và cứu tại @5 và @8. Các chế độ trùng ca không phải mẫu độc lập. Việc đổi V2 sang V3 được chấm riêng trên cùng đích V2, chưa đo lợi ích đầy đủ của căn cứ mới.

## V3 · D2 runtime

**Chọn lô 4 khi đã có nhiều đoạn trong một hợp đồng. Dùng lô 1 khi cần trả ngay một đoạn.** Cả hai lượt đều cho cùng thứ tự lựa chọn. Không chờ gom thêm đoạn từ hợp đồng khác. Pipeline Gemini mặc định dùng lô tối đa 4 và tự chọn CUDA hoặc CPU. [Hướng dẫn tích hợp](C_HANDOFF.md).

| Thiết bị và lô | Encode ms/đoạn | Tổng ms/đoạn | p50 chờ ms | p95 chờ ms | Đo ngược ms/đoạn | Đo ngược p95 chờ ms |
|---|---:|---:|---:|---:|---:|---:|
| CPU 1 | 221,54 | 225,18 | 177,67 | 418,30 | — | — |
| GPU 1 | 27,57 | 30,80 | 29,93 | 36,88 | 29,90 | 36,24 |
| GPU 2 | 15,76 | 18,96 | 33,62 | 56,42 | 18,77 | 58,99 |
| GPU 4 | 8,55 | 10,42 | 36,65 | 74,00 | 13,52 | 82,17 |
| GPU 8 | 10,83 | 13,84 | 78,26 | 184,82 | 13,77 | 181,51 |

Lượt đầy đủ chạy lần lượt 1, 2, 4, 8. Lượt kiểm tra riêng D2 runtime chạy 8, 4, 2, 1. So với một lượt CPU, lô 4 giảm 94,0–95,4% tổng thời gian tính trên mỗi đoạn, tương đương 16,7–21,6 lần thông lượng. Lô 1 giảm khoảng 91% p95 chờ so với CPU. Không cấu hình V3 nào đạt p95 chờ 20 ms. Không quy chênh lệch tốc độ giữa hai phiên bản cho kích thước kho vì thời gian encode cũng dao động đáng kể giữa các lượt. Có chạy test trong một phần đợt đo đầy đủ.

**Chất lượng trên cùng V3** giữ nguyên 524/524 danh sách ở mỗi cỡ lô, tổng cộng 2.096/2.096. Lượt ngược cũng khớp 240/240. Không có fallback, không thay đổi hạng đích hoặc Recall@5 và @8. ONNX Runtime có cảnh báo dò plugin khi khởi tạo, phiên thực tế chọn CUDAExecutionProvider đầu tiên, xác nhận TF32 tắt và có sử dụng GPU qua nvidia-smi.

## V2 · đối chứng D2 runtime

| Thiết bị và lô | Encode ms/đoạn | Tổng ms/đoạn | p50 chờ ms | p95 chờ ms |
|---|---:|---:|---:|---:|
| CPU 1 | 88,72 | 89,78 | 75,13 | 171,84 |
| GPU 1 | 11,52 | 12,32 | 11,47 | 15,66 |
| GPU 2 | 8,49 | 9,20 | 13,88 | 50,04 |
| GPU 4 | 9,45 | 10,23 | 36,23 | 79,26 |
| GPU 8 | 11,38 | 12,01 | 57,70 | 176,00 |

CPU chạy lại khớp 524/524 danh sách ban đầu. Bốn cỡ lô GPU đều khớp 524/524 danh sách CPU. D2 runtime giữ 24/30 ở cả @5 và @8. Tính theo trung bình mỗi đoạn, lô 2 nhanh gấp 9,76 lần CPU. Lô 1 có p95 chờ thấp nhất. Không ngoại suy sang mọi nhóm vì ngay cả lô 1, D1 runtime có p95 58,97 ms.

## Ảnh hưởng của việc đổi kho

So CPU V3 với CPU V2, Graph ON. Mỗi ô ghi số hit và số ca cứu/mất khi chuyển sang V3. So trên cùng ID đích. Đây là so sánh cả gói kho, gồm nội dung, ánh xạ nhãn, cạnh và cache tương ứng.

| Nhóm | @5 V2 → V3 | Cứu/mất | @8 V2 → V3 | Cứu/mất |
|---|---|---|---|---|
| D2 /30 | 25 → 26 | +1/−0 | 26 → 26 | +1/−1 |
| D2 runtime /30 | 24 → 24 | +1/−1 | 24 → 25 | +1/−0 |
| D1 /14 | 7 → 6 | +0/−1 | 8 → 7 | +0/−1 |
| D1 runtime /14 | 7 → 6 | +0/−1 | 8 → 7 | +0/−1 |
| Dev50 AI /50 | 45 → 44 | +0/−1 | 46 → 44 | +0/−2 |
| Dev50 Qwen /50 | 43 → 44 | +2/−1 | 45 → 45 | +1/−1 |
| Dev50 OTHER /50 | 45 → 43 | +1/−3 | 48 → 45 | +0/−3 |
| X-25 PROVIDED /5 | 5 → 5 | 0/0 | 5 → 5 | 0/0 |

452/524 danh sách đổi ID hoặc thứ tự khi đổi kho. Ở D2 runtime, 24/30 = 80% là độ phủ Top 5. Để đạt mục tiêu trên hợp đồng 5 lỗi cần ít nhất 4 lỗi được nhận diện đúng và trích đúng căn cứ trong cùng cảnh báo cuối. Cần kiểm tra thêm các cảnh báo ngoài đáp án. Không dùng X-25 hoặc M8 thay cho phép đo này.

## Tái lập trên Windows

Chạy xong [hướng dẫn CPU](MILESTONE_C.md#tái-lập) để có đối chứng V2 trên máy hiện tại. Xem [bàn giao Milestone C](C_HANDOFF.md) nếu chỉ cần chạy Exact5. Chỉ cài GPU một lần vào thư mục riêng, không thay ONNX Runtime CPU của legal_ai.
Tùy phần mềm quản lý môi trường python mà gõ lệnh cho phù hợp. N3 dùng `conda`
```powershell
conda activate legal_ai
python -m pip install --target runtime/ort-gpu --no-compile --no-deps -r scripts/requirements-cuda-win.txt
$run = Get-ChildItem reports/evaluation/retrieval -Directory -Filter 'C_20*' |
    Where-Object { Test-Path (Join-Path $_.FullName 'protected.json') } |
    Sort-Object Name -Descending | Select-Object -First 1
if (-not $run) { throw "Chạy scripts/c_dev.py để tạo đối chứng V2" }
$ref = $run.FullName
python -B scripts/c_batch.py $ref --cpu
python -B scripts/c_batch.py $ref
python -B scripts/c_build.py --v3 --cuda
python -B scripts/c_batch.py $ref --cpu --v3
if ($LASTEXITCODE -ne 0) { throw "Chưa có đối chứng CPU V3" }
$cpu = Get-ChildItem reports/evaluation/retrieval -Directory -Filter 'C_batch_v3_CPUExecutionProvider_*' | Sort-Object Name -Descending | Select-Object -First 1
python -B scripts/c_batch.py $cpu.FullName --v3
python -B scripts/c_batch.py $cpu.FullName --v3 --reverse-runtime
```

Mở batch_1.json, batch_2.json, batch_4.json và batch_8.json trong thư mục GPU. timing giữ mẫu ms, quality giữ chênh lệch OFF rồi ON, rows giữ ID theo hạng. Tất cả chỉ trong reports nội bộ. Khi đo GPU trên V3 phải dùng đúng đối chứng CPU V3 cùng hash cache và metadata kho. Khi chạy lại nếu dựng mới cache cần đo lại CPU trước.
