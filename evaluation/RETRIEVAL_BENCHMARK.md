**HƯỚNG DẪN CHẠY LẠI RETRIEVAL (SAU MILESTONE A, CHƯA CÓ B)**

# Benchmark retrieval v1.0.0 · Milestone A

Thư viện Dev/Eval nằm tại [retrieval_benchmark](../ai_pipeline/evaluation/retrieval_benchmark/).
Chỉ dùng offline với môi trường dev và thêm `backend` vào PYTHONPATH như cấu hình pytest.
A00 không chạy retrieval trên bộ dữ liệu thật. Hai cặp [mẫu giả lập](fixtures/retrieval_benchmark_v1/)
dùng thời gian và mã băm minh họa. Không dùng số liệu này để đánh giá thuật toán.

## Chạy lại GT06–GT07 và A06 trên Dev50

(Tùy môi trường Python mà tùy chỉnh phù hợp. N3 dùng conda)  
Từ gốc repo trong PowerShell 7 NoProfile đã khởi tạo hook Conda:

```powershell
conda activate legal_ai
$env:PYTHONPATH = 'backend'
python -m ai_pipeline.evaluation.retrieval_benchmark.dev50
python -m pytest tests/unit/test_dev50.py
```

[Runner Dev50](../ai_pipeline/evaluation/retrieval_benchmark/dev50.py) chỉ nhận ba file Dev trong [biên bản khóa](ground_truth_v1/dev50_v1/lock.json).  
Giữ nguyên thứ tự D, P, G. Với P003 và P004, ghép context, một LF và query trước masking. Kiểm NFC và số code point.  
Mỗi file nguồn ghi cả hash byte lúc khóa và hash sau chuẩn hóa CRLF thành LF để dùng trên Windows. Hash query trong báo cáo tính trên JSON UTF-8 gồm analysis_date, split, cases với case, source_document_id, label, query đã che. Sắp xếp khóa, giữ Unicode, không khoảng trắng giữa các phần tử. OTHER ép nhãn trong RAM sau khi xác nhận đầu vào.

Chỉ sau khi thu đủ OFF/ON ở cả hai nguồn nhãn mới đọc references.json đã ghim. Không cần hồ sơ riêng, N2, Ollama hoặc API key.
Mỗi lượt tạo thư mục riêng dưới reports/evaluation/retrieval với đuôi _ICT_Dev50. Không ghi vào lịch sử Dev40 hoặc xuất N2.
Test đối chiếu hạng với [snapshot Dev50](ground_truth_v1/dev50_v1/baseline.json) và mốc Dev40. Nếu đổi nguồn, đáp án, cách dựng query hoặc kho, tạo phiên bản khác và ghi phần thay đổi.

## Chạy lại A01–A05

Từ gốc repo trong PowerShell 7 NoProfile đã khởi tạo hook Conda:  

```powershell
conda activate legal_ai
$env:PYTHONPATH = 'backend'
python -m ai_pipeline.evaluation.retrieval_benchmark.milestone_a
```

Thêm `--regression C:/Temp/input_data_for_retrieval_benchmarking` để đối chiếu riêng
108 danh sách và cờ fallback nếu có gói N2. Không ghi vào gói nguồn.  
Runner chỉ nhận X-25 và Synthetic Dev v1 đã ghim byte. Mỗi tập chạy nhãn gốc và OTHER.  
Không cần key hay Ollama. Xem [phiếu đường cơ sở và kiểm kê](MILESTONE_A_BASELINE.md).  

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
