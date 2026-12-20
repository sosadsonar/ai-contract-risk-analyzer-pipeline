# Benchmark retrieval v1.0.0 · Milestone A và B

Để chạy bản Dev dùng embedding, xem [bàn giao Milestone C](C_HANDOFF.md) và [kết quả trên V3](MILESTONE_C_GPU.md).

Thư viện Dev/Eval nằm tại [retrieval_benchmark](../ai_pipeline/evaluation/retrieval_benchmark/).
Chỉ dùng offline với môi trường dev.
A00 không chạy retrieval trên bộ dữ liệu thật. Hai cặp [mẫu giả lập](fixtures/retrieval_benchmark_v1/)
dùng thời gian và mã băm minh họa. Không dùng số liệu này để đánh giá thuật toán.

## Cấu hình một lần

Từ gốc repo, nếu chưa có `.env` thì sao chép [`.env.example`](../.env.example) bằng
`Copy-Item .env.example .env`. Nếu đã có, giữ các cấu hình khác và cập nhật hai dòng sau
trong `.env` ở gốc repo.

```dotenv
PYTHONPATH=backend
CRA_M8_DEV_PACKAGE=hand-off
```

Các runner bên dưới tự đọc `.env` mỗi lần khởi động. Đường dẫn tương đối tính từ gốc repo.
`PYTHONPATH` trỏ tới thư mục chứa `app/`. Runner tự thêm gốc repo vào đường dẫn import.
`CRA_M8_DEV_PACKAGE` trỏ tới thư mục chứa trực tiếp `data/`.
Nếu di chuyển gói, đổi dòng này trong `.env`. Một giá trị `CRA_M8_DEV_PACKAGE` có sẵn
trong môi trường tiến trình được ưu tiên hơn `.env`.

## Chạy lại GT06–GT07 và A06 trên Dev50

(Tùy môi trường Python mà tùy chỉnh phù hợp. N3 dùng conda)
Từ gốc repo trong PowerShell 7 NoProfile đã khởi tạo hook Conda:

```powershell
conda activate legal_ai
python -m ai_pipeline.evaluation.retrieval_benchmark.dev50
python -m pytest tests/unit/test_dev50.py
```

[Runner Dev50](../ai_pipeline/evaluation/retrieval_benchmark/dev50.py) chỉ nhận ba file Dev trong [biên bản khóa](ground_truth_v1/dev50_v1/lock.json).<br>
Giữ nguyên thứ tự D, P, G. Với P003 và P004, ghép context, một LF và query trước masking. Kiểm NFC và số code point.<br>
Mỗi file nguồn ghi cả hash byte lúc khóa và hash sau chuẩn hóa CRLF thành LF để dùng trên Windows. Hash query trong báo cáo tính trên JSON UTF-8 gồm analysis_date, split, cases với case, source_document_id, label, query đã che. Sắp xếp khóa, giữ Unicode, không khoảng trắng giữa các phần tử. OTHER ép nhãn trong RAM sau khi xác nhận đầu vào.

Chỉ sau khi thu đủ OFF/ON ở cả hai nguồn nhãn mới đọc references.json đã ghim. Không cần hồ sơ riêng, N2, Ollama hoặc API key.
Mỗi lượt tạo thư mục riêng dưới reports/evaluation/retrieval với đuôi _ICT_Dev50. Không ghi vào lịch sử Dev40 hoặc xuất N2.
Test đối chiếu hạng với [snapshot Dev50](ground_truth_v1/dev50_v1/baseline.json) và mốc Dev40. Nếu đổi nguồn, đáp án, cách dựng query hoặc kho, tạo phiên bản khác và ghi phần thay đổi.

## Chạy lại A01–A05

Từ gốc repo trong PowerShell 7 NoProfile đã khởi tạo hook Conda:

```powershell
conda activate legal_ai
python -m ai_pipeline.evaluation.retrieval_benchmark.milestone_a
```

Thêm `--regression <Tên thư mục tải về từ repo riêng tư, đã giải nén, đã sinh baseline.json>` để đối chiếu riêng
108 danh sách và cờ fallback nếu có gói N2. Không ghi vào gói nguồn.<br>
Runner chỉ nhận X-25 và Synthetic Dev v1 đã ghim byte. Mỗi tập chạy nhãn gốc và OTHER.<br>
Không cần key hay Ollama. Xem [phiếu baseline và kiểm kê](MILESTONE_A_BASELINE.md).

Milestone A gom bốn cấu hình vào một thư mục YYYY-MM-DD_HH-MM-SS_ICT_A theo giờ Việt Nam. Mở README.md trong đợt để xem bảng tổng hợp. UUID nằm trong JSON. Chỉ tạo bảng khi hoàn tất cả đợt.

Sau mỗi đợt hoàn tất, runner tự cập nhật [lịch sử benchmark](../reports/evaluation/retrieval/README.md). Mỗi dòng là một đợt, mới nhất ở trên. Các đợt thiếu README hoặc thiếu một trong bốn benchmark được bỏ qua. Dùng cùng lệnh với cờ `--reindex` để tạo lại bảng từ các kết quả hiện có mà không đo lại.

Mỗi thư mục run hợp lệ chứa cặp file A00 và audit.json nội bộ. Trace chạy lại ngoài
đồng hồ đo với cùng retriever trên toàn kho, đối chiếu Top 8 với kết quả đã đo.
full_baseline_rank ghi hạng trước cắt. baseline_rank trong Internal chỉ có giá trị
khi đích lọt Top 8 nền. edges liệt kê các cạnh được nhận trước gộp trùng, theo
hướng đi từ seed. inventory.json nằm cùng lượt X-25 PROVIDED. Chỉ n2_export.json
là bản chiếu theo danh sách trường được chia sẻ. Không gửi tự động.

## Quy trình cho runner

1. Trước khi đo, dùng `pins.lock_plan` để khóa một tập, một split, một vai,
   một ngày, một chế độ nhãn và một cấu hình. Truyền các khối `run`, `dataset`,
   `environment` theo [schema Internal](schemas/retrieval_benchmark_v1.schema.json).
   Hàm tự điền git_commit, working_tree_dirty, source_sha256, case_count và hai hash dữ liệu.
   Dùng UUID mới cho mỗi run. Chọn mã máy ẩn danh. Ghi hash danh sách phiên bản phụ thuộc
   đã loại đường dẫn, URL và thông tin xác thực trong dependencies_sha256.
2. `queries` là danh mục Query theo thứ tự cố định, chỉ có ID và nhãn trước khi mở rộng.
   `targets` ánh xạ case_id sang một ID đích cho mỗi ca được phép chấm. Truyền byte gốc
   của đầu vào và đáp án qua `query_bytes` và `reference_bytes`. Không có đáp án thì
   truyền None và chọn NONE. Khóa danh mục `allowed_ids` độc lập với đầu ra, gồm các mã
   đã duyệt của thí nghiệm, tập, split, trạng thái duyệt, vai, nguồn, ca, nhãn, phân đoạn,
   máy, OS, thiết bị, phiên bản Python, thuật toán, mô hình, phiên bản kho và graph,
   bước lỗi và ID đích ngoài kho. ID ứng viên phải thuộc tập có hiệu lực từ corpus.
   Không tự tạo danh mục từ báo cáo cần kiểm. Giữ Plan độc lập để đối chiếu khi xuất.
3. `corpus_pin` mặc định nạp v2 từ `data/legal_corpus_v2_draft` bằng loader kiểm duyệt.
   Chỉ chọn `corpus_version="v3"` cho đối chứng Dev riêng ở `data/legal_corpus_v3_draft`.
   Nếu thiếu kho hoặc sai checksum thì dừng. Không tự chuyển kho. Cấu hình mặc định
   `baseline()` bám C-12b và C-13 với seed 3, final 8, trọng số 0,7 và 0,3.
4. Tạo hai callback OFF, ON trên cùng query và cùng quy tắc tạo danh sách nền.
   Callback chỉ nhận dữ liệu truy vấn và cấu hình, trả về tuple gồm danh sách ID cuối và
   mã fallback hoặc None. Dùng `report.measure` để đo từng chế độ, kể cả xử lý query và graph.
   Đặt phân loại, khởi động, chấm, ghi file ngoài callback. Giữ cùng số lượt warmup và đo
   theo environment. Chỉ ghép đích trong `build` khi đã thu xong kết quả. Không ghi nội dung
   truy vấn, exception, prompt, phản hồi hay vector vào trace.
5. Gọi các hàm dưới đây. `observations[case_id][mode]` là danh sách Attempt theo thứ tự đo.
   Hai mode là `graph_off` và `graph_on`. Các ID chưa có kết quả vẫn nằm trong Plan.
   `traces` ánh xạ ID sang Diagnostics. Khi chưa có trace thì bỏ tham số này.
   Khai báo `required_resources` trong Plan cho các phép đo tài nguyên bắt buộc.

```python
from ai_pipeline.evaluation.retrieval_benchmark import report

data = report.build(plan, observations, traces=traces, resources=resources)
folder = report.write_internal(data, plan)
report.export(folder, plan)
report.verify_pair(report.read(folder / "benchmark.json"),
                   report.read(folder / "n2_export.json"), plan)
```

Thư mục mặc định là `reports/evaluation/retrieval/<experiment_id>/<run_id>/`, ngoài Git.
Không ghi đè. Kiểm tra lại schema, pin, từng ca và tổng hợp trước khi ghi và xuất.
Thiếu trace cho phép PARTIAL. Thiếu cặp, thiếu lượt đo, thay đổi hạng, lỗi hoặc fallback
cho INVALID và chặn xuất. Khi hạng dao động, giữ danh sách lượt đầu cùng mã UNSTABLE_RANK.
Nếu thiếu chế độ thì dùng MISSING_RESULT, danh sách rỗng và không tạo mẫu thời gian.
Lỗi có đích tính trượt ở chế độ lỗi. Các ca khác vẫn giữ kết quả quan sát.
Vi phạm quyền riêng tư, sai hash hoặc sai hợp đồng bị từ chối trước khi ghi.

## Chỉ số và chia sẻ

M8 là Recall@5 trên toàn bộ ca có đích đã khóa, gồm cả đích hết hiệu lực hoặc ngoài kho.
CI dùng scorer M8 với 1.000 lượt bootstrap theo nhóm, seed 0, chỉ khi `independent=True`,
đủ ID nhóm và tối thiểu hai nhóm trong phần được chấm. Tính lại trên từng nhóm nhãn.
Mỗi ca dùng trung vị độ trễ, tổng hợp dùng tất cả mẫu của chế độ. Delta bằng ON trừ OFF.
Thống kê chưa đo để null. M5, M3a và chi phí toàn pipeline liên kết riêng qua run_id.

[File N2](schemas/retrieval_n2_export_v1.schema.json) chỉ chứa các trường cho phép.
Mặc định quality là null. Chỉ bật `share_quality` nếu được phép chia sẻ điểm tổng hợp.
Với N2 27 ID, đặt `n2_27=True` và `doc_pair` bằng hai ID DOC khác nhau cùng nhóm.
Dùng ngày 2026-12-08, NONE, không mở rộng query, chạy PROVIDED và OTHER riêng.
Dùng `verify_n2_experiment((internal_a, public_a), plan_a, (internal_b, public_b), plan_b)`
để kiểm 108 danh sách cùng đầu vào và ngân sách. Không trộn X-25, không gửi file tự động.

## Quy tắc băm v1

- SHA-256 trên byte gốc cho từng file dữ liệu và bốn file corpus.
- Source v3 bắt đầu bằng chuỗi byte ASCII `cra-source-v3` và một byte 0.
  Duyệt danh sách SOURCES trong [pins.py](../ai_pipeline/evaluation/retrieval_benchmark/pins.py)
  theo thứ tự tăng dần của đường dẫn tương đối dùng dấu /. Với mỗi file nối đường dẫn UTF-8,
  một byte 0 và 32 byte SHA-256 của nội dung thực trên đĩa. Băm SHA-256 toàn chuỗi.
  Danh mục gồm cả chín file N2, kể cả thay đổi chưa commit. Mốc Dev40 cũ dùng cra-source-v2. Bản v3 bổ sung runner Dev50 và ba mô-đun che PII.
- Config v1 dùng SHA-256 của JSON UTF-8 do `config_hash` sinh với sort_keys=True,
  ensure_ascii=True, dấu phân cách phẩy và hai chấm, không khoảng trắng. Dữ liệu gồm
  Algorithm trừ config_sha256, version, quy tắc phá hòa, thứ tự ưu tiên hàng xóm,
  hệ số seed, điểm hướng và điểm theo loại cạnh. Chỉ dùng tham số công khai của schema.
  Không truyền toàn bộ Settings hay biến môi trường.

## Kiểm tra

```powershell
python -m ai_pipeline.evaluation.retrieval_benchmark.schemas
python -m pytest tests/contract/test_retrieval_benchmark.py tests/unit/test_retrieval_metric.py tests/unit/test_x25_retrieval.py
python -m ruff check ai_pipeline/evaluation/retrieval_benchmark tests/contract/test_retrieval_benchmark.py
```

Lệnh đầu tạo lại hai JSON Schema Draft 2020-12. Test kiểm tra cả hai file khớp nguồn sinh
và cả bốn file mẫu khớp phép tính tay. Mẫu có đích dùng hạng OFF 1, 5, 8, trượt
và ON 1, 6, 3, trượt. Mỗi bên trúng 2/4 ở Top 5 và 3/4 ở Top 8.

## Milestone B · Tái lập so sánh trên Dev ngoại tuyến

**Cấu hình đang chọn là `candidate_fast`.** Xem ngay bảng kết quả, độ trễ và B09 trong
[Milestone B](MILESTONE_B.md). Các thư mục dưới `reports/evaluation/retrieval/` bị Git bỏ qua.
Bạn có thể đọc bảng trong repo mà không cần tải báo cáo cũ. Để tự sinh bảng so sánh,
chạy **bốn cấu hình** dưới đây. Chỉ cần chạy thêm biến thể khi muốn kiểm tra một giả thuyết cụ thể.
Lựa chọn này áp dụng cho Dev, chưa đổi mặc định của pipeline hoặc xác nhận trên Test.

### 1. Chuẩn bị đầu vào A10

Từ gốc repo, cài môi trường theo [CONTRIBUTING.md](../CONTRIBUTING.md), lấy submodule đúng commit
bằng `git submodule update --init --recursive` và [cập nhật `.env` một lần](#cấu-hình-một-lần).
Nhận thư mục `hand-off/` qua kênh nội bộ và đặt cạnh `.env`. Cấu trúc tối thiểu gồm

```text
hand-off/
└── data/
    ├── intake/restricted/        (30 file D1 và D2)
    └── processed/clauses_v06.csv
```

Trong PowerShell 7 (`pwsh -NoProfile`), kích hoạt môi trường rồi xem danh sách đầy đủ
31 file cần bàn giao. Lệnh liệt kê chạy được cả khi chưa nhận gói.

```powershell
(& conda shell.powershell hook) | Out-String | Invoke-Expression
conda activate legal_ai
python -B -m scripts.a10_lock --list-inputs
```

Không cần sao chép báo cáo cũ. Runner dựng lại A07 trong bộ nhớ, dùng
[nhãn Qwen đã lưu](milestone_a_v1/qwen_dev50.json) và đối chiếu các danh sách
X25, Dev50 với [khóa A10](milestone_a_v1/lock.json). Không gọi LLM.

### 2. Kiểm tra và sinh bảng bốn cấu hình

```powershell
python -B -m scripts.a10_lock
if ($LASTEXITCODE -ne 0) { throw 'Kiểm tra A10 thất bại' }
python -B scripts/b_dev.py candidate candidate_fast
```

Lệnh đầu tính lại checksum và in `A10 OK` khi khớp. Chạy khi nhận bàn giao hoặc
kiểm tra dữ liệu. Khi chỉ sửa code hoặc tài liệu, chạy thẳng lệnh thứ hai.
[Runner](../scripts/b_dev.py) tự kiểm tra `baseline` (B01) và `n2` trước.
Truyền hai tên đối chứng trên dòng lệnh sẽ gặp `UNKNOWN_VARIANT`.
Để so nhanh cấu hình đã chọn với hai đối chứng, dùng `python -B scripts/b_dev.py candidate_fast`.

Xem [báo cáo kiểm tra và bàn giao GitHub](A10_HANDOFF.md) để tra lỗi checksum,
cách cập nhật khóa khi thay dữ liệu và danh sách file cần giữ ngoài Git.

### 3. Xem và đối chiếu kết quả

Runner in tên thư mục `B_so_sanh_4_cau_hinh_<thời gian>` khi bắt đầu. Chờ lệnh kết thúc thành công.
Trong `reports/evaluation/retrieval/<tên vừa in>/`, [b_report.py](../scripts/b_report.py) tự tạo hai bảng.

- **`README.md`** tổng hợp 10 nhóm. Mỗi cặp đọc từ trái sang phải theo Graph OFF → ON.
  Xem `D2` trước, rồi `D2_runtime` để đo ảnh hưởng của phân đoạn thực tế và `X25_PROVIDED` để kiểm tra hồi quy.
  Terminal chỉ in số trúng D2 @5. Bảng có cả Recall@8, p50/p95 (ms) và fallback.
- **`changes.md`** liệt kê ca cứu/mất ở từng K. Lọc dòng từ `baseline ON` hoặc `n2 ON`
  đến `candidate_fast ON` để so cùng chế độ. So OFF với ON của cùng cấu hình để kiểm tra Graph.
- `manifest.json` ghi môi trường, cấu hình và hash. Các file `<tên cấu hình>.json` chứa
  `summary` và `rows`. Khi kiểm tra tối ưu tốc độ, đối chiếu `ids` theo thứ tự, `rank` và
  `fallback` giữa hai ứng viên. Đợt gốc khớp cả 524 danh sách (262 đầu vào × 2 chế độ).
  Giữ dữ liệu chi tiết và báo cáo nội bộ ngoài Git.

Các cột Recall dưới đây dùng **Graph ON**. Cột p95 lấy giá trị lớn nhất của cả hai chế độ trong đợt gốc.

| Cấu hình | D2 @5 | D2 @8 | D2_runtime @5 | X25_PROVIDED @5 | p95 lớn nhất cả OFF và ON |
|---|---|---|---|---|---|
| `baseline` | 5/30 | 5/30 | 6/30 | 5/5 | 33,35 ms |
| `n2` | 8/30 | 8/30 | 6/30 | 5/5 | 34,63 ms |
| `candidate` | 23/30 | 23/30 | 19/30 | 5/5 | 23,45 ms |
| **`candidate_fast`** | **23/30** | **23/30** | **19/30** | **5/5** | **17,72 ms** |

Ở D2 ON, `candidate_fast` giữ mọi hit của cả hai đối chứng và thêm 18 ca so với B01,
15 ca so với N2 ở cả hai K. Còn 7 ca ngoài Top 8. Đợt gốc không có fallback.
Ngân sách p95 là 20 ms mỗi nhóm và chế độ, đo retrieval sau một lượt làm nóng với ba lượt đo.
Độ trễ phụ thuộc máy và tải, chưa tính chi phí dựng bảng BM25.

### 4. Chọn thí nghiệm trong 28 cấu hình gốc

Bảng dưới gồm hai đối chứng tự chạy và 26 tên có thể truyền cho runner.
Tỷ lệ luôn theo thứ tự **nhãn/BM25**. Các biến thể trong [GRID](../ai_pipeline/evaluation/retrieval_benchmark/variants.py)
dùng lại chỉ mục theo ngày, trừ nhánh chuyển sang N2. Nếu không ghi khác, dùng 70/30,
không thêm tiêu đề, không chuyển nhánh và không giữ chỗ. “N2 OTHER” nghĩa là chuyển sang
N2 khi nhãn đầu tiên là `OTHER`. Khi Graph ON, giữ một hoặc hai ứng viên dự phòng sau ba seed
để bảo vệ Top 4 hoặc Top 5 nếu đủ ID. Khi OFF, số chỗ giữ không ảnh hưởng kết quả.

| # | Tên | Thay đổi cần kiểm tra |
|---|---|---|
| 1 | `baseline` | B01, 70/30, dựng BM25 mỗi truy vấn |
| 2 | `n2` | Module N2 bật `other_parent_bm25`, đối chứng cho xử lý OTHER |
| 3 | `bm25` | 0/100, chỉ dùng từ khóa |
| 4 | `labels` | 100/0, chỉ dùng ánh xạ nhãn |
| 5 | `half` | 50/50 |
| 6 | `lex70` | 30/70 |
| 7 | `rrf` | Hợp nhất thứ hạng nhãn và BM25 bằng RRF, tối đa 15 ID điểm dương mỗi nhánh, hằng số 60 |
| 8 | `title` | Bổ sung tiêu đề điều luật vào văn bản lập chỉ mục khi thiếu |
| 9 | `lex_title` | 30/70 + tiêu đề |
| 10 | `lex_n2` | 30/70 + N2 OTHER |
| 11 | `combined` | 30/70 + tiêu đề + N2 OTHER |
| 12 | `rrf_title` | RRF + tiêu đề |
| 13 | `context` | Bổ sung chức danh duy nhất từ ngữ cảnh đã che cho truy vấn thử việc thiếu thông tin |
| 14 | `hint` | Thêm nhãn `WORKING_CONDITIONS` khi khớp quy tắc giữ bản chính giấy tờ |
| 15 | `keywords` | Cùng điều kiện như `hint`, thêm từ khóa vào truy vấn thay vì thêm nhãn |
| 16 | `reserve1` | 70/30, giữ 1 |
| 17 | `reserve2` | 70/30, giữ 2 |
| 18 | `rrf1` | RRF, giữ 1 |
| 19 | `rrf2` | RRF, giữ 2 |
| 20 | `combined1` | `combined`, giữ 1 |
| 21 | `combined2` | `combined`, giữ 2 |
| 22 | `lex2` | 30/70, giữ 2 |
| 23 | `n2mix2` | 30/70 + N2 OTHER, giữ 2 |
| 24 | `rrf_n2` | RRF + N2 OTHER |
| 25 | `rrf_n2_2` | RRF + N2 OTHER, giữ 2 |
| 26 | `rrf_title2` | RRF + tiêu đề, giữ 2 |
| 27 | `cached` | 70/30, tái sử dụng chỉ mục và kiểm tra ID khớp B01 |
| 28 | `candidate` | RRF + tiêu đề + N2 OTHER, giữ 2 cho cả hai nhánh |

**`candidate_fast` là cấu hình thứ 29**, bổ sung sau đợt 28 cấu hình. Nó tính sẵn đóng góp BM25
của từng từ theo ngày và cộng theo thứ tự từ trong truy vấn. Nhánh N2 giữ nguyên.
Vì vậy chạy `python -B scripts/b_dev.py` không kèm tên hiện tạo **29** dòng mỗi nhóm.

Để tách tác động từng bước, chạy một lượt sau rồi đọc các dòng liên tiếp trong `README.md`.

```powershell
python -B scripts/b_dev.py cached rrf rrf2 rrf_n2_2 candidate candidate_fast
```

So B01 với `cached` để kiểm tra chỉ mục, rồi lần lượt kiểm tra RRF, giữ hai chỗ,
N2 OTHER, tiêu đề và tính sẵn điểm BM25. Nếu cần đúng 28 cấu hình lịch sử, dùng PowerShell
trong môi trường ở bước 1 để lấy toàn bộ tên gốc trừ bản tối ưu.

```powershell
$names = python -B -c "from ai_pipeline.evaluation.retrieval_benchmark.variants import GRID; print(*[n for n in GRID if n != 'candidate_fast'], sep=chr(10))"
if ($LASTEXITCODE -ne 0 -or $names.Count -ne 26) { throw 'Check GRID' }
python -B scripts/b_dev.py @names
```

### 5. Tùy chọn · B09 hai vai

Để kiểm tra thêm bước sinh rủi ro trên D2, dùng cùng môi trường có `psutil` và chạy
`python -B scripts/b09_dev.py`. Mở `summary.json` trong thư mục B09 vừa in
và so với bảng B09 trong [Milestone B](MILESTONE_B.md). B09 dùng Graph ON và bộ quy tắc Dev.
Số ca đúng cả lỗi và đích tăng từ 6/30 lên 18/30. Đây là chỉ số khác với Recall@5 của retrieval.
