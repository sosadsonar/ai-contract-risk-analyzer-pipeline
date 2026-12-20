# Đánh giá và cải thiện truy xuất căn cứ pháp lý — SQLite + NumPy

> [A07–A10 · Khóa Dev ngoại tuyến cho B01](../evaluation/milestone_a_v1/README.md) · 20/12/2026. Đủ 30 tệp D1/D2. TF-IDF D2 Top 5 OFF → ON 5 → 5/30, N2 OTHER 8 → 8/30. Qwen Dev50 29 → 29/50. 250 nhãn cục bộ chỉ là đề xuất. Chưa có oracle D2, Gemini hay xác nhận B08.

> **Kế hoạch chính cho A–C.** Đọc [overview](./RETRIEVAL_OVERVIEW_2026-12-18_SQLITE_NUMPY.md) trước, rồi đọc đúng milestone được giao. Với công việc dữ liệu ở A06, A07 và A10, dùng thêm [kế hoạch Retrieval Ground Truth](./RETRIEVAL_GROUND_TRUTH_2026-12-19.md). Milestone C giữ SQLite + NumPy nếu cần tìm kiếm ngữ nghĩa.

Ngày 18/12/2026 · Nhánh `feat/n2-ms3-corpus-el-wrkgcopy` · Pipeline `bcadfc1` · Data `34dea22`

**Cập nhật 19/12/2026** — Giữ nguyên mặc định của repo. Đã kiểm tra ngoại tuyến một số thử nghiệm có sẵn trong snapshot N2 trên checkout pipeline `a891551`, data `b81d03f`. Xem §5 và §6 để dùng lại kết quả và tách các thay đổi cần đo. Các mốc 18/12 bên dưới vẫn thuộc checkout gốc.

## 1. Hiểu bài toán trong một phút

Với mỗi đoạn hợp đồng, mô hình thứ nhất dự đoán nhãn chủ đề. Retriever dùng nhãn và câu chữ đã che PII để chọn tối đa 8 căn cứ còn hiệu lực trong kho luật. Data Graph có thể đổi danh sách này bằng cách tìm các điều luật liên kết. Mô hình thứ hai xem danh sách cuối và đánh giá rủi ro. Backend kiểm tra lại trích dẫn.

**M8 hỏi liệu căn cứ chuẩn có vào 5 vị trí đầu hay không.** Căn cứ ở vị trí 6–8 vẫn đến được mô hình thứ hai nhưng trượt M8. Căn cứ ở vị trí 1 cũng chưa đảm bảo mô hình phát hiện rủi ro hoặc trích dẫn đúng.

| Câu hỏi | Đo bằng gì |
|---|---|
| Có tìm đúng căn cứ không? | M8 = số lỗi chèn có đúng ID căn cứ chuẩn trong Top 5 chia tổng số lỗi chèn. Mục tiêu chẩn đoán từ 90% trên T2. |
| Có phát hiện được rủi ro chèn vào không? | M5. Chấm đầu ra rủi ro riêng. |
| Trích dẫn có tồn tại và còn hiệu lực không? | M3a. Yêu cầu 100%. |
| Trích dẫn có thực sự hỗ trợ kết luận không? | M3b. Cần người chấm hoặc judge đã hiệu chuẩn. |
| Vì sao không có giải thích đầy đủ hoặc liên kết giữa hai khoản? | Kiểm tra bước làm sạch giải thích, ngữ cảnh Clause Graph và quy tắc của prompt. Tách khỏi M8. |

Nguồn theo thứ tự ưu tiên — [BRD §8.2–8.3](../docs/BRD_AI_Labor_Contract_Risk_Analyzer_v0.6.md), [SRS §5 và EV-08](../docs/SRS_AI_Labor_Contract_Risk_Analyzer_v1.5.md), [SDD-03](../docs/SDD_AI_Labor_Contract_Risk_Analyzer_v0.2.md), [TDD §14, §18.5](../docs/TDD_AI_Labor_Contract_Risk_Analyzer_v0.3.md).

## 2. Repo đã có gì?

Các đường dẫn trong bảng tính từ thư mục gốc. Dùng lại các phần này trước khi tạo công cụ mới.

| Thành phần | Tệp cần đọc | Có thể dùng ngay và giới hạn |
|---|---|---|
| Retriever sản phẩm | [baseline_retriever.py](../backend/app/legal/baseline_retriever.py), [data_graph.py](../backend/app/legal/data_graph.py) | Lọc theo ngày, BM25, trọng số nhãn cao nhất, sắp hạng ổn định. Giữ 3 ứng viên đầu làm hạt giống, đi một cạnh đồ thị, chọn tối đa 8. Graph lỗi thì quay về danh sách gốc. |
| Dữ liệu trung gian | [pipeline.py](../backend/app/pipeline.py) | Có thể dừng sau phân loại hoặc retrieval. Trong RAM có đoạn đã che, nhãn, ID ứng viên theo đoạn và số lần Graph lỗi. DOCX không cung cấp lịch sử xếp hạng. |
| Chấm điểm | [evaluation/metrics/retrieval.py](../ai_pipeline/evaluation/metrics/retrieval.py), [bootstrap.py](../ai_pipeline/evaluation/metrics/bootstrap.py) | So sánh cùng ca khi Graph tắt/bật, kiểm tra trùng ID và ngân sách, đếm ID mới, khoảng tin cậy 95% theo cụm tài liệu. Dùng bản này. Bản [eval/metrics](../ai_pipeline/eval/metrics/retrieval.py) ít thông tin hơn. |
| Chạy so sánh | [evaluation/runner.py](../ai_pipeline/evaluation/runner.py) | Hàm gọi retriever hai lần. Chưa có CLI T2 như ví dụ TDD. Callback nhận cả đối tượng chứa đáp án. Chưa truyền ID tài liệu nguồn xuống bộ chấm, có thể gộp mọi ca vào một cụm. |
| Kiểm tra kho luật X-25 | [x25_retrieval.py](../scripts/x25_retrieval.py), [5 ca](../scripts/x25_retrieval_cases.json) | Kiểm tra biên bản, chạy lại truy vấn, xác nhận các ID bắt buộc trong Top 8 và vị trí đầu nếu có quy định. Đây là kiểm tra hồi quy với nhãn cho sẵn. |
| M8 offline MS-3 | [m8_paired_dev.py](../scripts/m8_paired_dev.py), [đáp án tạm](../scripts/m8_dev_references.json), [điều kiện PASS](../scripts/ms3_gate_policy.py) | Dùng lại đúng 5 ca X-25, mỗi ca một ID tham chiếu. Không có thêm 5 ca độc lập. Kiểm tra đủ cặp, tỉ lệ hợp lệ, không fallback. PASS không xác nhận đạt ngưỡng 90% T2. |
| Chẩn đoán Dev lớn hơn | [measure_m8_dev.py](../scripts/measure_m8_dev.py), [d2_clause_gold.py](../ai_pipeline/evaluation/d2_clause_gold.py) | 14 dòng D1 và 60 dòng D2. Mỗi lỗi trong 30 lỗi D2 được lặp hai lần. Có thứ hạng, hạt giống, trọng số nhãn, khả năng tới đích qua Graph, ca được/mất. Dùng ranh giới chuẩn và TF-IDF học trên D1, có tín hiệu từ khóa Dev. Có thể chạy nhãn chuẩn D2 với gói duyệt. |
| Đo lịch sử T2 | [evaluate_t1_t2_equivalent_gate.py](../scripts/evaluate_t1_t2_equivalent_gate.py) | Có logic ghép vị trí lỗi với đoạn dự đoán, dưới 80% độ phủ thì tính trượt. Script ghim kho V1 và ngày cũ, dùng bộ dự đoán thay thế. Chỉ tham khảo giao thức. |
| Kiểm thử | [tests/unit](../tests/unit), [CI](../.github/workflows/ci.yml) | Kiểm thử điểm, bộ lọc hiệu lực, giới hạn Graph, thứ tự, fallback, ghép cặp, nguồn D2, X-25 và MS-3. CI offline không đo khả năng dự đoán của Gemini trên T2. |

Bộ [demo N2](../docs/N2_DEV_DEMO.md) có cơ chế bổ sung căn cứ và lọc riêng, tắt cả hai Graph. Không dùng số từ demo để so với pipeline sản phẩm.

## 3. Kết quả đã kiểm chứng và phần còn thiếu

### Chạy lại tại checkout này

- Kho [V2](../data/legal_corpus_v2_draft/manifest.yaml) có 192 mục, trạng thái `APPROVED` dù tên phiên bản còn chữ `draft`. [Pin EV-07](../reports/evaluation/ms3_version_pins_2026-12-08.json) cũng đã ghi `APPROVED`. ~~Cần đối chiếu biên bản duyệt và phiên bản trước khi chốt lần đo chính thức. Không ghi đè pin cũ để làm test xanh.~~ Corpus v3 do mới thêm nên không có trong version pin, mà việc này cũng không phải là trọng tâm, bỏ qua.
- X-25 ngày phân tích 08/12/2026 có biên bản hợp lệ, chạy lại đạt 5/5. M8 Dev trên cùng năm ca đạt 5/5 ở cả hai chế độ. Graph thêm tổng cộng 7 lượt ứng viên, không có fallback. Hạng đích của 4 ca là 1, ca thử việc là 3 ở cả hai chế độ. Cả 5 đích đã nằm trong nhóm 3 hạt giống được giữ nguyên. Bộ này không kiểm tra được Graph cứu một ca trượt Top 5.
- Thử thay riêng nhãn của cả 5 truy vấn bằng `OTHER` trong RAM, giữ nguyên ngày, nội dung và đáp án. Không đích nào vào Top 8 ở cả hai chế độ. Đây là phép thử độ nhạy, không phải điểm chất lượng của mô hình dự đoán nhãn.
- Hai lượt pytest tập trung cho kết quả 219 đạt, 1 lỗi tại [test_ms3_release_pins.py](../tests/unit/test_ms3_release_pins.py). Không gọi LLM và không chạy lại T1/T2.

### Vì sao nhãn có thể lấn át từ khóa?

Điểm nền bằng `0,70 × trọng số nhãn + 0,30 × BM25 chuẩn hóa`. Một căn cứ không có ánh xạ tới nhãn dự đoán đạt tối đa 0,30. Trong [bảng ánh xạ V2](../data/legal_corpus_v2_draft/label_map.yaml), trọng số nhỏ nhất là 0,65. Chỉ riêng ánh xạ đã cho ít nhất 0,455 điểm.

Với 7/12 nhãn có ít nhất 8 căn cứ được ánh xạ còn hiệu lực ở ngày thử, **căn cứ ngoài ánh xạ không có cơ hội lọt Top 8 nền**, kể cả khi khớp từ khóa tốt nhất. Riêng `OTHER` có 22 ánh xạ. Graph vẫn có thể bổ sung căn cứ ngoài ánh xạ nếu có cạnh phù hợp. Đây là lý do nên thử tách kênh từ khóa ra để đo.

### Số cũ có giá trị tham khảo

| Báo cáo | Graph tắt → bật | Giới hạn |
|---|---|---|
| [D1/D2 Dev ngày 14/11](../reports/evaluation/d1_m7_offline_pr26_2026-11-09/m8_d1_d2_dev_graph_paired_v11_2026-11-14.json) | 66/74 → 74/74 | Kho V1 16 mục, các dòng theo vai trò có tương quan. Không đại diện cho kho 192 mục. |
| [T2 tương đương ngày 06/11](../reports/evaluation/t1_t2_equivalent_gate_eval_2026-11-06/acceptance_readout.md) | 15/30 → 14/30 | Kết quả lịch sử của cấu hình thay thế. Không dùng để chọn trọng số hay sửa dữ liệu. |

**Thiếu trên máy này** — Submodule đúng commit nhưng không có `ai_pipeline/data/data/intake/restricted/`. Thư mục này bị loại khỏi Git ở repo dữ liệu. Vì vậy chưa thể chạy lại D1/D2 đầy đủ. [Ghi chú bàn giao D2](../docs/superpowers/plans/2026-11-24-owner-d2-full-oracle.md) có nhắc gói đã duyệt, cần xác minh đúng phiên bản, hash, số đoạn và chữ ký trước khi dùng. Không kéo submodule mới hoặc lấy dữ liệu T2 thay thế.

**Thiếu bằng chứng cho phiên Gemini** — Báo cáo đầu ra không cho biết nhãn và Top 8 của từng khoản. Chưa thể kết luận khoản 2.2 hay 4.1 bị mất căn cứ ở đâu. Khoản 6.2 cần kiểm tra độ phủ kho vì V2 thiếu Điều 107 BLLĐ. Khoản 7.3 có thể có căn cứ liên quan khác ID mục tiêu. Đánh giá mức liên quan riêng, giữ nguyên phép chấm M8 chính xác theo ID.

## 4. Cách giao việc

**Bắt đầu bằng A00.** Mỗi hàng dưới đây là một nhiệm vụ có thể giao riêng. Đọc từ trên xuống. Cột “Sau” cho biết kết quả phải có trước khi bắt đầu. Khi có nhiều mã, cần đủ các mã đó trừ khi ghi rõ ngoại lệ. Mục 1–3 ghi nhận lần rà soát ban đầu. Các nhiệm vụ dưới đây chưa được đánh dấu hoàn thành.

| Milestone | Câu hỏi cần trả lời | Kết quả bàn giao |
|---|---|---|
| A — Đo và chẩn đoán | Căn cứ đúng mất ở đâu? | Bộ đo chạy lại được, danh sách lỗi theo từng tầng và đường cơ sở |
| B — Tối ưu từ khóa và đồ thị | Thay đổi đơn giản nào giúp tìm đúng luật hơn? | Bảng so sánh có đối chứng và quyết định giữ hoặc thay cấu hình |
| C — Truy xuất nâng cao với SQLite + NumPy | Phần cải thiện thêm có đáng với chi phí và độ trễ? | Kết quả từng thử nghiệm được chọn hoặc lý do dừng ở B |

**Giới hạn chung**

- Chỉ dùng D1/D2 và dữ liệu tổng hợp để phát triển. Cùng tài liệu gốc và các biến thể phải ở cùng một nhóm khi chia tập. Khóa tập Dev kiểm tra độc lập trước khi thử thuật toán. Không mở T1/T2 để chọn phương án.
- Chỉ dùng kho đóng, đúng ngày hiệu lực. Tất cả nhánh phải lọc hiệu lực, loại ID trùng và giữ tối đa 8 căn cứ cuối. Khi thiếu căn cứ phù hợp, giữ `INSUFFICIENT_EVIDENCE`.
- Chỉ gửi văn bản đã che PII tới mô hình. Giữ nội dung, kể cả bản đã che, prompt và phản hồi thô trong RAM. Báo cáo chỉ chứa ID ẩn danh, nhãn, phiên bản và số liệu. Không đưa dữ liệu hạn chế vào Git.
- Mỗi agent chỉ thực hiện mã được giao. Nếu thiếu đầu vào, ghi rõ phần bị chặn, bằng chứng và đầu vào cần bổ sung. Không tự thay bằng dữ liệu khác, sửa đáp án hoặc đổi mặc định để đạt điểm.
- Lưu kết quả riêng theo mã nhiệm vụ và phiên bản chạy. Không ghi đè báo cáo đã chốt. Các tên đầu ra dưới đây mô tả nội dung cần giao, chưa yêu cầu tạo sẵn tệp.

## 5. Milestone A — Đo và chẩn đoán

### A00 — Chốt đầu ra benchmark trước A01

Đặc tả triển khai v1.0.0 cho Dev/Eval từ A01 đến F02. Chưa tạo schema hay thay đổi runtime trong lần cập nhật kế hoạch này.

| Mã | Sau | Việc cần bàn giao |
|---|---|---|
| A00.1 | Bắt đầu | Hai JSON Schema Draft 2020-12 theo đặc tả dưới đây, kèm mẫu hợp lệ có và không có đáp án. |
| A00.2 | A00.1 | Bộ tính metrics chung, dùng lại scorer M8 và bootstrap hiện có, đối chiếu bằng dữ liệu nhỏ tính tay. |
| A00.3 | A00.2 | Bộ ghi Internal, kiểm schema và tính lại số liệu từ từng ca, kiểm hash và đủ cặp. |
| A00.4 | A00.3 | Xuất N2 bằng danh sách trường cho phép từ Internal đã kiểm, không chạy lại retrieval, không tự gửi. |
| A00.5 | A00.4 | Test hợp đồng, lỗi biên, riêng tư và so khớp hai file. Qua hết mới bắt đầu A01. |

**Đơn vị lưu.** Một run cho một thuật toán, một tập/split, một ngày, một phiên bản kho và một chế độ nhãn. Cùng ca chạy OFF và ON trên cùng đầu vào và danh sách nền. Ghép đáp án sau khi xếp hạng. Nhãn cung cấp và ép OTHER dùng hai run riêng có cùng experiment_id. Không gộp các tập, nguồn nhãn hay vai thành mẫu độc lập. Lưu tại `reports/evaluation/retrieval/<experiment_id>/<run_id>/`, không ghi đè. Báo cáo nội bộ và bản xuất chưa duyệt giữ ngoài Git.

#### A00.1 · Schema Internal

`evaluation/schemas/retrieval_benchmark_v1.schema.json` kiểm `benchmark.json`. Khối dưới là ký pháp mô tả kiểu để agent viết schema. Mọi khóa liệt kê đều bắt buộc. Dấu ? cho phép giá trị null, không cho bỏ khóa. Mảng dùng [T]. Đóng mọi object bằng additionalProperties=false hoặc unevaluatedProperties=false. ID là chuỗi mã không rỗng, không chứa văn bản tự do. Hash là SHA-256 hex 64 ký tự. Count là số nguyên ≥ 0, ms là số hữu hạn ≥ 0, rate thuộc [0,1]. Dùng ngày YYYY-MM-DD và timestamp RFC 3339 UTC.

```text
Benchmark {
  schema_version: "1.0.0", run: Run, dataset: Dataset, corpus: Corpus,
  algorithm: Algorithm, environment: Environment, metrics: Metrics,
  graph_comparison: Comparison, cases: [Case], validation: Validation
}
Run {
  run_id: UUID, timestamp_utc: timestamp, milestone: A|B|C|F,
  experiment_id: ID, git_commit: hex40, working_tree_dirty: bool,
  source_sha256: hash, analysis_date: date, baseline_run_id: UUID?,
  acceptance_eligible: bool
}
Dataset {
  name: ID, split: ID, query_sha256: hash, reference_sha256: hash?,
  reference_type: NONE|PROVISIONAL_DEV|VERIFIED_DEV|LOCKED_GOLD,
  review_status: ID, case_count: Count, source_group_count: Count?,
  label_mode: PROVIDED|AI_ASSIGNED|OTHER|TFIDF|PREDICTED|ORACLE,
  segmentation_mode: ID, model_id: ID?, prompt_sha256: hash?, role: ID?
}
Corpus {
  version: ID, graph_version: ID, release_status: APPROVED|DRAFT,
  provision_count: Count, active_provision_count: Count, edge_count: Count,
  manifest_sha256: hash, provisions_sha256: hash, label_map_sha256: hash, edges_sha256: hash
}
Algorithm {
  name: ID, version: ID, config_sha256: hash, label_weight: rate?, bm25_weight: rate?,
  seed_k: 3, final_k: 8, query_expansion: bool, expansion_policy_id: ID?,
  graph: {modes: ["OFF","ON"], hops: 1, max_neighbors_per_seed: Count,
          max_children_per_seed: Count, min_baseline_backups: Count,
          stem_unfold: false, unfold_guides: false},
  rrf: {k: number, branch_k: Count, normalization: ID}?,
  embedding: {model_id: ID, revision: ID, dimensions: Count, index_sha256: hash, weight: rate?}?,
  reranker: {model_id: ID, revision: ID, top_n: Count}?
}
Environment {
  machine_id: ID, os: ID, python_version: ID, dependencies_sha256: hash,
  device: ID, warmup_iterations: Count, measured_iterations: Count, timing_scope: RETRIEVAL
}
Case {
  case_id: ID, source_group_id: ID?, label_source: ID, labels: [ID],
  reference: {citation_id: ID, in_corpus: bool, is_effective: bool}?,
  graph_off: Result, graph_on: Result, diagnostics: Diagnostics
}
Result {
  graph_enabled: bool, ranked_citation_ids: [ID], reference_rank: integer?,
  hit_at_5: bool?, hit_at_8: bool?, fallback: bool, fallback_reason: ID?,
  error_code: ID?, latency_ms: ms?, latency_samples_ms: [ms]
}
Diagnostics {
  bm25_rank: integer?, baseline_rank: integer?, label_score: number?,
  bm25_normalized: rate?, seed_ids: [ID], baseline_ids: [ID],
  graph_before_postprocess_ids: [ID], edges: [{from_id: ID, to_id: ID, type: ID, direction: ID}],
  failure_stage: ID?, trace_status: COMPLETE|PARTIAL|UNAVAILABLE
}
Metrics {
  graph_off: Summary, graph_on: Summary,
  by_label: [{label: ID, graph_off: Summary, graph_on: Summary}],
  resources: {peak_memory_mb: number?, index_size_bytes: Count?, cold_start_ms: ms?,
              index_build_ms: ms?, embedding_latency_ms: Percentiles?,
              cosine_latency_ms: Percentiles?, reranking_latency_ms: Percentiles?,
              end_to_end_ms: Percentiles?, cost_usd: number?}
}
Percentiles {p50: ms, p95: ms}
Summary {
  total_cases: Count, scored_cases: Count, evaluation_coverage: rate,
  hits_at_1: Count?, hits_at_3: Count?, hits_at_5: Count?, hits_at_8: Count?,
  recall_at_1: rate?, recall_at_3: rate?, recall_at_5: rate?, recall_at_8: rate?,
  mrr_at_8: rate?, recall_at_5_ci95: {low: rate, high: rate, clusters: Count, iterations: Count, seed: Count}?,
  quality_unavailable_reason: ID?, ci_unavailable_reason: ID?,
  latency_mean_ms: ms?, latency_p50_ms: ms?, latency_p95_ms: ms?, latency_max_ms: ms?,
  total_runtime_ms: ms, fallback_count: Count, fallback_rate: rate, error_count: Count
}
Comparison {
  delta_recall_at_5: number?, delta_recall_at_8: number?, delta_mrr_at_8: number?,
  delta_latency_p95_ms: number?, gained_case_ids: [ID]?, lost_case_ids: [ID]?,
  improved_rank_case_ids: [ID]?, degraded_rank_case_ids: [ID]?,
  added_candidate_count: Count, removed_candidate_count: Count, comparison_valid: bool
}
Validation {
  status: PASS|PARTIAL|INVALID, paired_cases: Count, unmatched_case_ids: [ID],
  duplicate_case_ids: [ID], invalid_case_ids: [ID], reason_codes: [ID], privacy_passed: bool
}
```

- Hash mã nguồn tính trên nội dung thực tế kể cả 9 file N2 chưa commit. Ghim danh mục file và thuật toán băm ổn định theo đường dẫn tương đối đã sắp xếp. Hash cấu hình dùng cấu hình hiệu lực đã loại bí mật, gồm quy tắc phá hòa và tham số điểm cạnh. Ghi phiên bản cách tính trong tài liệu triển khai. Không dùng riêng commit để nhận dạng hai lượt có thay đổi cục bộ.
- Các nhánh không dùng ghi null. Nhánh bật phải đủ tham số, số chiều, giới hạn và số lượt đo dương. Với baseline, trọng số cộng bằng 1. Tài nguyên phải điền khi thí nghiệm yêu cầu đo, đặc biệt B09/C02e, không gán 0 thay cho chưa đo. M5, M3a và chi phí toàn pipeline báo riêng, liên kết bằng run_id.
- Mỗi case_id duy nhất, có đúng OFF=false và ON=true. Mỗi danh sách kết quả tối đa 8 ID duy nhất, hiệu lực tại ngày phân tích, thứ tự mảng chính là hạng từ 1. Dùng [] cho không có kết quả, phân biệt lỗi bằng error_code. Fallback phải ghi mã lý do và danh sách thực trả. Không lưu exception thô. Diagnostics ghi điểm của đích, hạng BM25 trước cắt, hạng nền trước Graph và seed theo thứ tự. A01 cho phép trace chưa đủ, A03 bắt buộc đủ với X-25. Không suy điểm từ thứ hạng.

#### A00.1 · Schema N2 Export

`evaluation/schemas/retrieval_n2_export_v1.schema.json` kiểm `n2_export.json`. Dùng lại kiểu đã định nghĩa, chỉ sao chép đúng các khóa sau. Mỗi run có một file, mỗi ID một dòng chứa hai chế độ. Không tự động phát hành Test hoặc dữ liệu hạn chế.

```text
N2Export {
  schema_version: "1.0.0", run_id: UUID, experiment_id: ID, analysis_date: date,
  git_commit: hex40, source_sha256: hash, dataset_name: ID, query_sha256: hash,
  label_mode: Dataset.label_mode, corpus: Corpus, algorithm: Algorithm,
  warmup_iterations: Count, measured_iterations: Count,
  cases: [{case_id: ID, graph_off: PublicResult, graph_on: PublicResult}],
  metrics: {graph_off: PublicSummary, graph_on: PublicSummary},
  comparison_valid: bool
}
PublicResult {
  graph_enabled: bool, ranked_citation_ids: [ID], fallback: bool,
  fallback_reason: ID?, error_code: ID?, latency_ms: ms?
}
PublicSummary {
  total_cases: Count, fallback_count: Count, fallback_rate: rate, error_count: Count,
  latency_mean_ms: ms?, latency_p50_ms: ms?, latency_p95_ms: ms?, latency_max_ms: ms?,
  quality: {scored_cases: Count, hits_at_5: Count, hits_at_8: Count,
            recall_at_5: rate, recall_at_8: rate, mrr_at_8: rate}?
}
```

Chỉ điền quality khi được phép chia sẻ kết quả tổng hợp và có đáp án đủ điều kiện. Gói N2 27 ID dùng reference_type=NONE, quality=null, không mở rộng query, cố định ngày 08/12/2026, cùng kho và ngân sách. Hai file PROVIDED và OTHER có tổng 27 × 2 × 2 = 108 danh sách. Hai ca DOC giữ ID riêng, cùng nhóm nguồn. Không gộp X-25 thành năm mẫu bổ sung. N2 không nhận đáp án, hạng đích, điểm thành phần, nhãn từng ca, ID nhóm nguồn hay trace.

#### A00.2 · Công thức và điều kiện hợp lệ

1. N là số ID trong danh mục đầu vào đã khóa, N > 0. S là số ca có một ID đích được phép chấm, xác định trước khi chạy. evaluation_coverage = S/N. Không tự loại lỗi, ca thiếu đích trong kho, hết hiệu lực hoặc không ghép được khỏi mẫu số đã khóa. Ca chẩn đoán chưa có đáp án nằm ngoài S. Nếu S = 0, mọi hits, recall, MRR, CI, delta chất lượng và danh sách thay đổi hạng đều null kèm lý do. Không dùng 0 thay chưa đo.
2. Với từng chế độ, r là vị trí đầu tiên của đúng ID đích trong danh sách cuối, bắt đầu từ 1. Ngoài Top 8 ghi reference_rank=null và hit=false. Nếu không có đáp án, cả hạng và hit đều null. Với ca có đáp án bị lỗi hoặc không ghép được, tính trượt, báo lỗi và vô hiệu so sánh. hits_at_k = tổng chỉ báo r ≤ k trên S. Recall@k = hits_at_k/S với k = 1, 3, 5, 8. **M8 = Recall@5**. MRR@8 = tổng (1/r nếu trúng, 0 nếu trượt) chia S. Báo tỷ lệ [0,1], chỉ làm tròn khi hiển thị.
3. Theo nhãn, tính lại Summary trên từng nhóm dùng nhãn đầu vào trước mở rộng. Ca đa nhãn được tính một lần trong từng nhóm liên quan, một lần trong toàn tập. CI95 Recall@5 dùng lại bootstrap theo source_group_id của repo, lấy mẫu có hoàn lại theo cụm, 1.000 lượt, seed 0, phân vị 2,5% và 97,5%. Thiếu ID nhóm, dưới hai cụm hoặc chưa xác nhận tính độc lập thì CI=null và ghi lý do. Không coi hai vai hoặc các biến thể là các tài liệu độc lập.
4. Mọi delta = ON − OFF, theo cùng cặp. Gained/lost là hiệu hai tập ID trúng Top 5 theo hai chiều. Improved/degraded dùng r_ON < hoặc > r_OFF, quy ước trượt = 9 khi so thứ tự. Added = tổng số phần tử ON trừ OFF theo hiệu tập hợp từng ca, removed lấy chiều ngược lại. Không khử trùng ID xuyên ca.
5. Dùng đồng hồ đơn điệu độ phân giải cao, đo riêng từng lần từ đầu retrieval đến danh sách cuối, gồm xử lý query và Graph nếu bật, loại phân loại LLM, I/O báo cáo, chấm điểm, khởi động và warmup. Ghi cùng số lượt cho mỗi ca và chế độ. latency_ms từng ca = trung vị các mẫu đo. Summary gộp toàn bộ mẫu đo hợp lệ từng chế độ, mean = tổng/số mẫu, max = lớn nhất, p50/p95 dùng phân vị nội suy tuyến tính tại chỉ số (n−1)p trên dãy tăng từ 0. total_runtime_ms = tổng thời gian mẫu đo của chế độ đó. Không lấy trung bình các p95. Không có mẫu thì các thống kê độ trễ null, báo thiếu phép đo.
6. fallback_count và error_count đếm số ca có ít nhất một lượt gặp sự kiện tương ứng, fallback_rate = fallback_count/N. Nếu hạng thay đổi giữa các lượt lặp, đánh dấu INVALID. Thiếu cặp, sai pin, sai ngân sách, lỗi hay fallback khiến comparison_valid=false. Vẫn giữ số đo quan sát được để chẩn đoán, không kết luận hiệu quả Graph. Khi không có Gold có thể so sánh vận hành, không kết luận chất lượng. acceptance_eligible luôn false với Dev và dữ liệu tổng hợp.

#### A00.3–A00.5 · Tiêu chí xong

- Validate cả schema và kiểm ngữ nghĩa bằng cách tính lại từ từng ca. Từ chối báo cáo thiếu khóa, mode đảo, ID trùng, quá 8, sai thứ tự giữa hai file, cấu hình hoặc hash lệch, tỷ lệ không khớp. Chặn xuất nếu thiếu cặp, lỗi riêng tư hoặc INVALID. Lưu lỗi bằng mã an toàn. Không lưu query, nội dung hợp đồng kể cả bản che, PII, prompt, phản hồi thô, vector hợp đồng, khóa API hay đường dẫn máy cá nhân trong cả hai file. Kiểm giá trị ID và mã lý do bằng danh mục cho phép, không chỉ kiểm tên khóa.
- Test tay 4 ca có đích với hạng OFF [1,5,8,trượt], ON [1,6,3,trượt]. Cả hai có Recall@5 = 2/4, Recall@8 = 3/4. MRR OFF = 0,33125 và ON = 0,375. Ca thứ ba được cứu, ca thứ hai bị mất. Thêm test không đáp án, một cụm, nhiều nhãn, thiếu ca, lỗi, fallback, latency lặp, trường lạ chứa dữ liệu nhạy cảm và trường hợp đổi đáp án không đổi thứ hạng.
- Dùng mẫu giả lập để kiểm A00. Không điền latency giả vào báo cáo lịch sử. A01 chạy lại để thu số đo thực, giữ các fixture cũ bất biến.

**Dữ liệu sẵn dùng ngày 19/12.** Dùng [Retrieval Synthetic v1](../evaluation/fixtures/retrieval_synthetic_v1/README.md) cho thử nghiệm offline bên cạnh X-25, không cần chờ N2. A01–A04 giữ phép đo X-25 riêng và bổ sung 40 câu Dev theo cùng cấu hình. Mốc Dev với nhãn cung cấp là 28/40 OFF và 27/40 ON ở Top 5. Có 8 ca đối chứng ngoài mẫu số. Không đọc hoặc chạy 30 ca trong thư mục Test khi tuning. Các đáp án là AI đề xuất, không thay D2, T2 hay điều kiện duyệt chính thức.

> **Cập nhật 20/12/2026.** [GT06–GT07 đã khóa Dev50 v1](../evaluation/ground_truth_v1/README.md) theo quyết định dùng PROVISIONAL_DEV. [Baseline A06](../evaluation/MILESTONE_A_BASELINE.md) đạt 37/50 → 36/50 ở Top 5 và 39/50 → 37/50 ở Top 8 với nhãn AI. Hai lượt AI đồng thuận, chưa có Gold mới do người xác minh. A07 đã đo TF-IDF. Chưa đủ điều kiện B08. Giữ retrieval mặc định.

**Giao việc dữ liệu.** Có thể bắt đầu GT01–GT02 trong [kế hoạch Ground Truth](./RETRIEVAL_GROUND_TRUTH_2026-12-19.md) song song với A01–A05. Dùng GT03–GT05 cho phần bổ sung và duyệt ca của A06, GT02 cho đầu vào A07, GT06–GT07 để kiểm và khóa dữ liệu trước khi đo A08–A09. A10 khóa cấu hình so sánh sau khi chẩn đoán. Giữ nguyên điều kiện chạy benchmark ở bảng dưới. Gói 27 ID chỉ dùng hồi quy, 88 tình huống và 96 văn bản chỉ dùng trong phạm vi N2 đã cho phép.

### Bằng chứng N2 dùng lại cho A01–A09

- **A01–A04.** Gói cục bộ `C:/Temp/input_data_for_retrieval_benchmarking` có 27 ID, 26 câu khác nhau, gồm 5 ca X-25. Dùng `queries.json`, `config.json` và `baseline.json` làm đối chứng hồi quy. Ngày 08/12/2026, V2 192 mục, nhãn cung cấp hoặc `OTHER`, Graph OFF/ON, 3 seed, Top 8, tối đa 4 láng giềng và 2 con mỗi seed. Gọi thẳng `get_candidates` như `scripts/x25_retrieval.py::replay`, bỏ qua mở rộng truy vấn. Cả repo và snapshot đều khớp 108/108 danh sách ID theo thứ tự và cờ fallback, không có fallback. Đây là kiểm tra tái lập. Không suy Gold từ thứ hạng hoặc tính cặp DOC thành hai câu độc lập. Giữ file gốc, không chạy đè `baseline.json`.
- **A03.** Tham khảo `DataGraph.expand(audit=...)` của N2 để đếm láng giềng đã xét/nhận, ID trùng, độ sâu, số chỗ giữ lại và thời gian. `get_candidates` của N2 chưa truyền `audit`. Cần bổ sung ở đường đo Dev các hạng trước khi cắt Top 8, điểm từng nhánh, seed, cạnh và hướng khiến ứng viên đổi hạng, thứ tự sau Graph và sau xử lý cuối. Ghép ID chuẩn sau khi xếp hạng. Chỉ lưu số đo, ID và cờ biến thể.
- **A06.** Dùng Exact5 làm hồi quy đã biết đáp án. Rà soát 22 ID ngoài X-25, 88 tình huống trong `ai_pipeline/data/research/n2_coverage_20261210` và chỉ mục 96 văn bản trong `n2_review21_20261213` để tìm khoảng trống trước khi soạn thêm. Tôn trọng phạm vi sử dụng từng gói, 96 văn bản cùng một họ. Chỉ chấm bộ được phép và đã duyệt độc lập. Các ca đã xem hạng không thuộc tập xác nhận độc lập B08. A07 vẫn cần gói D1/D2 hạn chế.

#### A08–A09 · Đối chứng Exact5, ngày phân tích 18/12/2026

**Bố trí cục bộ sau khi nhập N2.** [V2](../data/legal_corpus_v2_draft/manifest.yaml) vẫn là mốc 192 mục của X-25 và Synthetic v1. [Kho 368](../data/legal_corpus_v3_draft/manifest.yaml) có tên thư mục quy ước V3, giữ phiên bản gốc `n2_guidance_graph_20261219`, trạng thái DRAFT. Xem [hồ sơ review](../data/legal_corpus_v3_draft/review/guidance_README.md). Khi so sánh hai kho, cố định mã, ngày, câu, nhãn và chế độ Graph. Báo riêng ảnh hưởng của độ phủ, mapping và cạnh.

[Tài liệu bàn giao](../docs/reports-N2/retrieval_2026-12-19/README.md) giữ nguyên đường dẫn lịch sử bên trong [ZIP phục hồi](../.local/n2/Exact5_original_20261219.zip). [Fixture](../evaluation/fixtures/n2_exact5/expected-risk.md), [pin](../reports/evaluation/n2_exact5_2026-12-19/pins.json) và [kết quả replay](../reports/evaluation/n2_exact5_2026-12-19/retrieval_delta.csv) nằm riêng. Thư mục `.local/n2/N2_To_Tu_Exact5_20261219/` giữ các script gốc và `actual/`. Các đường dẫn N2 này chỉ có trên máy đã nhận bàn giao, nằm ngoài Git.

Đã đối chiếu hash của pipeline, baseline và Data Graph với pin N2. Trên DRAFT 368, giữ từng bộ nhãn Qwen đã lưu, chạy OFF/ON cho 5 ca × 4 lượt. Đường Dev của snapshot khớp cả 40 danh sách ID của bản 368, không fallback. Bảng ghi hạng OFF / ON, dấu – nghĩa là ngoài Top 8. Cả bốn lượt cho cùng hạng đích. Chỉ có một hợp đồng.

| Đường chạy trên cùng kho 368 | R1 giữ bằng | R2 thử việc | R3 ép làm thêm | R4 lương làm thêm | R5 phạt tiền |
|---|---|---|---|---|---|
| Repo hoặc snapshot gọi trực tiếp `get_candidates` với nhãn gốc, cấu hình Dev gemini | – / – | 8 / – | – / – | – / – | 1 / 1 |
| N2 chỉ thêm nhãn tìm kiếm | 1 / 1 | 8 / – | – / – | – / – | 1 / 1 |
| N2 chỉ thêm từ khóa | – / – | 8 / – | – / – | – / – | 1 / 1 |
| N2 thêm nhãn và từ khóa trước Graph | 1 / 1 | 8 / – | – / – | – / – | 1 / 1 |
| N2 `_retrieve_clause` gồm xử lý sau Graph | 1 / 1 | 8 / – | – / – | 1 / 1 | 1 / 1 |

Để tách hai yếu tố, lấy cặp văn bản và nhãn từ `_dev_retrieval_query`, thay từng thành phần vào đầu vào gốc rồi gọi `get_candidates`. Chỉ so với `_retrieve_clause` ở dòng cuối. Script `retrieval_delta.py` dùng `original_text` của ca tổng hợp và cấu hình `gemini` để replay cục bộ, không gọi Gemini. Đường chạy thật dùng đoạn đã che và `run_exact.py` chọn `local`. Không áp dụng cách đọc văn bản gốc cho hợp đồng thật. Với dữ liệu mới chỉ dùng đoạn đã che trong RAM. Không sao chép log, prompt, văn bản hoặc output model vào repo. Bản 263 thiếu kho để tái lập, script gốc còn đường dẫn máy N2 và ghi đè CSV. Dùng CSV làm đối chứng chỉ đọc.

### A01–A05. Làm ngay bằng dữ liệu có sẵn

Chỉ làm trong phạm vi đánh giá offline và test. Dùng các tệp ở mục 2. Giữ nguyên thuật toán sản phẩm, API, prompt, kho luật và pin.

| Mã | Sau | Việc giao cho agent | Đầu ra và tiêu chí hoàn thành |
|---|---|---|---|
| A01 | A00.5 | Chạy lệnh ở mục 9. Đối chiếu phiên bản, biên bản X-25 và EV-07. | Hai file JSON theo A00 và phiếu đường cơ sở ghi commit, hash, ngày, cấu hình và kết quả. Đối chiếu mốc 5/5 cả hai chế độ, 7 lượt thêm, 0 fallback. Nếu lệch, giải thích trước khi dùng mốc mới. |
| A02 | A01 | Tách đầu vào tìm kiếm khỏi đáp án trong đường chạy đánh giá. Truyền ID cụm nguồn cho bộ chấm. | Test xác nhận callback không đọc được ID chuẩn, đổi đáp án không đổi thứ hạng. Thiếu cụm nguồn phải báo rõ và bỏ kết luận về khoảng tin cậy. |
| A03 | A02 | Ghi lại quá trình xếp hạng trong Dev/Eval. Chạy 5 ca X-25 với nhãn gốc rồi thay bằng `OTHER`. | Bảng 10 dòng, mỗi dòng có hai chế độ Graph. Có ID ca, nguồn nhãn, nhãn, thứ hạng BM25, điểm nhãn và từ khóa, 3 hạt giống, ID nền và ID cuối theo thứ tự, fallback. Ghép đáp án sau khi xếp hạng. |
| A04 | A03 | Tổng hợp bằng bộ chấm M8 hiện có. Kiểm tra giới hạn đầu vào. | Báo riêng hai nhóm 5 ca, số trúng/tổng, Recall@5, Recall@8, ca được cứu, ca bị mất và ID mới. Tái hiện mục 3. Test thiếu cặp, trùng ID, sai ngày, vượt 8, fallback và rò rỉ nội dung. Có fallback thì không kết luận hiệu quả Graph. |
| A05 | A01 | Kiểm kê toàn bộ kho V2 và bảng ánh xạ, kể cả mục không gắn nhãn. | Bảng theo nhãn và chủ đề ghi số ID hiệu lực, ID thiếu ánh xạ, nhãn lấp đầy Top 8, khoảng trống của kho và đề xuất cần người duyệt. Đối chiếu 192 mục, 12 nhãn, 7 nhãn ở mục 3. Không tự sửa kho. |

### A06–A10. Mở rộng bộ đo và xác định nguyên nhân

| Mã | Sau | Việc giao cho agent | Đầu ra và tiêu chí hoàn thành |
|---|---|---|---|
| A06 | A05 | Theo GT03–GT07, rà độ phủ trước khi soạn Dev bổ sung. Dùng Exact5 và X-25 làm hồi quy. Bổ sung cách diễn đạt khác, ca gần nghĩa nhưng kết luận khác và ca thiếu căn cứ. Khóa riêng họ nguồn độc lập cho B08 nếu có. | Tách đầu vào và đáp án. Chốt căn cứ trước khi xem hạng. Chỉ chọn ca theo hạng 4–5 hoặc ngoài Top 5 có/không có cạnh trong bộ kiểm tra cơ chế Graph, tách khỏi tập xác nhận độc lập. |
| A07 | A04 | Kiểm tra dữ liệu hạn chế, hash, phiên bản và gói duyệt D2 theo `measure_m8_dev.py`. Nếu đủ, chạy lại V2 bằng TF-IDF. | Báo D1 và D2 riêng, 74 dòng lịch sử và 30 lỗi D2 duy nhất. Hai vai trò của cùng lỗi không được tính là hai lỗi độc lập. Thiếu gói nhãn chuẩn D2 thì chỉ hoãn phần cần gói đó. |
| A08 | A04, A06 | Chạy cùng bộ Dev với nhãn dự đoán. Khi dùng Gemini, dừng ở `Stage.CLAUSE_CLASSIFICATION`, giữ một kết quả phân loại trong RAM cho mọi biến thể. | Có bảng phân đoạn thực + nhãn dự đoán. Khi có dữ liệu chuẩn, so thêm ranh giới chuẩn + nhãn dự đoán và ranh giới chuẩn + nhãn chuẩn. Tách kết quả từng nguồn nhãn, không lấy TF-IDF thay Gemini. |
| A09 | A05, A08, phần A07 có sẵn | Tách lỗi theo phiên bản kho. Kiểm tra nhãn ở 2.2, hạng nền và cạnh ở 4.1, độ phủ V2 và hạng trên 368 ở 6.2. Dùng 7.3 để phát hiện ưu tiên ID sau Graph, 10.3 làm đối chứng ổn định. | Mỗi ca có tầng mất căn cứ đầu tiên, bằng chứng hoặc trạng thái chưa rõ. Nếu đích đã vào Top 8, kiểm tra riêng lượt Dev chạy tới LLM thứ hai. Không suy ngược lịch sử phiên cũ từ lượt mới. |
| A10 | A09 | Khóa dữ liệu và cấu hình so sánh cho B. | Biên bản ghi hash tập đo, cụm nguồn, ngày, phiên bản kho, phân đoạn, model, prompt, nhãn, ngân sách, số ca chưa ghép được và danh sách lỗi ưu tiên. Chốt trước mức trễ và chi phí chấp nhận được. |

**Bảng phân loại dùng cho A09**

| Dấu hiệu | Hành động tiếp theo |
|---|---|
| Không tìm thấy đoạn chứa lỗi hoặc đoạn bị loại trước phân loại | Kiểm tra phân đoạn, điều kiện đưa đoạn vào phân tích và masking. |
| ID chuẩn chưa có hoặc hết hiệu lực | Kiểm tra phiên bản, hiệu lực, quy trình duyệt bổ sung luật. Chưa có căn cứ phù hợp thì giữ `INSUFFICIENT_EVIDENCE`. |
| Nhãn chuẩn giúp tìm thấy còn nhãn dự đoán làm mất | Kiểm tra M7 và độ nhạy với nhãn. Không đưa nhãn chuẩn vào sản phẩm. |
| BM25 xếp cao nhưng danh sách nền loại đích | Ưu tiên thử kết hợp thứ hạng và xem lại ánh xạ nhãn. |
| Đích có trong Top 5 nền nhưng mất sau Graph | Kiểm tra cạnh, hướng, giới hạn láng giềng và điểm thay thế. Đếm cả ca được và mất. |
| Đích trong Top 8 cuối nhưng không có trích dẫn | So sánh ứng viên đưa vào LLM thứ hai, ID được chọn và số ID bị loại ở validation. Kiểm tra prompt, ngữ cảnh và bước làm sạch giải thích. |

**Điều kiện chuyển sang B.** Có bảng A04, kiểm kê A05, bộ Dev đã duyệt và đường cơ sở chạy lại được trên cùng đầu vào. Nếu thiếu dữ liệu hạn chế hoặc Gemini, ghi A07/A08 hoàn thành một phần và chỉ thử B ngoại tuyến trên phần có sẵn. Không công bố điểm nghiệm thu, không thay mặc định chỉ dựa trên 5 ca X-25. Nếu chỉ có X-25, tiếp tục A06 trước khi chọn thuật toán.

## 6. Milestone B — Tối ưu từ khóa và đồ thị

### Phần dùng lại từ snapshot N2

Các đường dẫn dưới đây tính từ `backend/app/` trong dự án sau khi nhập 9 file N2. Để đối chiếu bản gốc, xem `source_snapshot/backend/app/` trong `.local/n2/Exact5_original_20261219.zip`. Dùng từng phần trong thử nghiệm offline. Giữ riêng thay đổi corpus, mapping, thuật toán và provider. Không phụ thuộc thư mục bàn giao khi chạy sản phẩm.

| Hạng mục | Quyết định và cách kiểm chứng |
|---|---|
| B01–B05 · `legal/baseline_retriever.py` | Dùng bản repo. N2 thêm `has_active` để kiểm tra hiệu lực, giữ nguyên BM25, trọng số 70/30 và cách phá hòa. Nhánh Graph một bước có cùng công thức điểm cạnh. Các phép đo trọng số, RRF và tiêu đề vẫn cần thực hiện. |
| B06 · `pipeline.py` | Tách thử nghiệm nhãn, từ khóa và ngữ cảnh liên điều khoản. Tái dùng điều kiện giới hạn nhãn trong `can_extend_query_labels`, giữ nguyên nhãn classifier. R1 được cứu bởi `WORKING_CONDITIONS`. Kiểm tra phủ định, bản sao, giao để đối chiếu, nhãn đã đầy và `OTHER`. R2 và R3 vẫn trượt Top 5. Quy tắc thử việc chỉ đọc đoạn hiện tại, chưa lấy chức danh từ khoản khác. |
| B06 · Giới hạn | Loại bước đưa đích `BLLD2019:art98:cl1:pta` lên đầu và lọc ID ban đêm khỏi cấu hình chấm chung. Đây là nguyên nhân R4 lên hạng 1. Bước này có thể đổi seed, rút ngắn danh sách và làm trường `rank` lệch vị trí. Nếu thử truy vấn phụ, gộp theo quy tắc chung trước Graph và kiểm tra ca hỗn hợp ngày/đêm. Tách nhánh nợ lương/nghỉ việc chỉ chạy local trong `legal/data_graph.py` và phần ghép nội dung cha `_pay_point_text` khỏi so sánh ranking. |
| B07 · `legal/data_graph.py` và `core/config.py` | Dùng lại khử trùng ID và thử riêng `GRAPH_MIN_BASELINE_BACKUPS` bằng 0, 1, 2 sau ba seed. Đây là giữ các vị trí nền kế tiếp theo thứ tự. Với 2 chỗ, Top 5 bị cố định khi có đủ 5 ID khác nhau. Đo cả số ca Graph mất cơ hội cứu. Replay Exact5 với 1 và 2 chỗ không cứu R2 hạng 8. Chỉ thử tiếp nếu A09 có ca phù hợp. |
| Ngoài B07 | `GRAPH_STEM_UNFOLD_ENABLED` và `GRAPH_UNFOLD_GUIDED_CLAUSES` mặc định tắt, số chỗ giữ mặc định 0. IDF chỉ xếp con trong bước thứ hai sau `REFERS_TO` hoặc `GUIDES` rồi `PARENT_OF`. Không gộp vào Graph một bước của kế hoạch. Chưa có bằng chứng lợi ích của nhánh này từ Exact5. |

**Quy tắc so sánh.** Mỗi lượt thay một yếu tố, dùng lại đầu vào A10. Bật và tắt Graph trên cùng danh sách nền, cùng ngày, cùng ngân sách 3 hạt giống và 8 ứng viên cuối. Dùng cùng máy, số lượt khởi động và số lượt đo. Báo p50 và p95, tức thời gian trung vị và thời gian mà 95% lượt chạy không vượt quá. Không cộng dồn các thay đổi chưa đo riêng.

| Mã | Sau | Việc giao cho agent | Đầu ra và tiêu chí hoàn thành |
|---|---|---|---|
| B01 | A10 | Dựng bảng so sánh, chạy lại 70% nhãn và 30% BM25. | ID và hạng khớp A10 trên cùng tập. Mọi chênh lệch đã được giải thích. |
| B02 | B01 | Chạy riêng BM25 và riêng nhãn. | Hai dòng kết quả kèm danh sách ca chỉ một nhánh tìm đúng. Ghi rõ cách phá hòa khi điểm bằng nhau. |
| B03 | B02 | Thử lần lượt 50/50 và 30/70 theo thứ tự nhãn/BM25. | Có chênh lệch số trúng so với B01 theo từng nhóm nhãn, kể cả `OTHER`. |
| B04 | B03 | Thử gộp theo thứ hạng RRF. Mỗi nhánh lấy tối đa 15 ID có điểm dương, ưu tiên ID xếp cao ở cả hai, cắt còn 8 trước Graph. | Ghi tham số RRF, cách xử lý nhánh rỗng, đồng hạng và quy đổi điểm cho Graph. Test ID trùng và trường hợp một nhánh không trả gì. |
| B05 | B04 | Nếu đích thiếu từ khóa, thử thêm tiêu đề điều luật vào văn bản lập chỉ mục. | So sánh với cùng cấu hình khi bỏ tiêu đề. Nguyên văn căn cứ, ID và checksum nguồn không đổi. |
| B06 | B04 | Nếu thiếu ngữ cảnh, thử thêm chức danh hoặc loại hợp đồng từ Clause Graph vào truy vấn đã che. | Có ca thử việc cần chức danh và ca đối chứng không cần ngữ cảnh. Đo ca được và mất, kiểm tra không lẫn tài liệu hoặc thay offset. |
| B07 | B04 | Nếu Graph đẩy mất đích, thử riêng từng thay đổi về giới hạn láng giềng, hướng ưu tiên hoặc điểm cạnh. | Liệt kê hạng trước và sau, cạnh gây thay đổi và fallback. Giữ một bước mở rộng, hiệu lực, 3 hạt giống và khả năng quay về nền. |
| B08 | B04–B07 | Chọn cấu hình trên Dev, sau đó xác nhận trên bộ Dev độc lập đã khóa. | Bảng đủ các phương án, lý do bỏ qua từng thử nghiệm có điều kiện và quyết định chọn hoặc giữ B01 theo quy tắc dưới đây. |
| B09 | B08 | Chạy toàn luồng Dev cho hai vai trò, đối chiếu với B01 và chốt phiên bản thử nghiệm B. | Có bảng M5, M8, M3a, đánh giá mức liên quan riêng, p50/p95, chi phí và lỗi còn lại. Ghi rõ giữ B hay mở C. |

**Quy tắc chọn đề xuất.** Ưu tiên tăng số lỗi D2 duy nhất có đích trong Top 5 khi bật Graph. Nếu đã đạt trần, giữ điểm D2 và chứng minh tiến bộ trên Dev độc lập. Liệt kê từng ca mới trượt, giữ X-25, M3a 100%, hiệu lực và giới hạn A10. Không tự loại ca thiếu căn cứ khỏi mẫu số M8. Khi hai cách tương đương, chọn cách đơn giản hơn. Nếu bằng chứng còn thiếu, giữ mặc định.

**Đóng B** khi đã có quyết định có bằng chứng, kể cả quyết định giữ nguyên. Nếu chưa có phép đo D2 đủ tin cậy, hoãn nhánh embedding. Nếu B đạt mục tiêu và không còn lỗi cần C, chuyển thẳng đến mục 8.

## 7. Milestone C — Truy xuất nâng cao với SQLite + NumPy

**Quyết định kiến trúc đã chốt.** SQLite lưu trước embedding của văn bản pháp luật. NumPy tính độ tương đồng cosine chính xác trên toàn bộ tập căn cứ còn hiệu lực trong RAM. Vector Database chuyên dụng nằm ngoài phạm vi đồ án. Không triển khai dịch vụ riêng, extension tìm kiếm vector cho SQLite hoặc chỉ mục tìm kiếm gần đúng (ANN).

C01 quyết định có cần thêm tìm kiếm theo ngữ nghĩa dựa trên D2. Nếu cần, thực hiện C02a đến C02e theo thứ tự. Không mở lại việc lựa chọn hạ tầng. Nếu chưa cần, ghi lý do bỏ qua và giữ phương án B. Mô hình embedding cụ thể vẫn cần được đánh giá trên Dev.

### Dữ liệu và luồng xử lý

- **Khi dựng kho** — Kho luật đã duyệt là nguồn chuẩn. Dùng mô hình cục bộ để tạo embedding cho văn bản luật. Lưu bản sao có thể dựng lại tại `runtime/legal_embeddings.sqlite3`, tách khỏi `ops_metadata.sqlite3`. Không sửa nguyên văn căn cứ để tối ưu tìm kiếm.
- **Khi khởi động hoặc đổi phiên bản** — Kiểm tra phiên bản và tính toàn vẹn trước khi nạp ma trận NumPy cùng bảng ánh xạ từng hàng sang ID và phiên bản căn cứ. Không đọc lại SQLite cho từng đoạn hợp đồng.
- **Khi phân tích** — Tạo embedding theo lô từ các đoạn đã che PII. Lọc phiên bản luật theo ngày phân tích trước khi chọn Top K. Chuẩn hóa vector và nhân ma trận để tính cosine. Giữ kết quả trung gian và vector hợp đồng trong RAM theo vòng đời phiên, không ghi xuống đĩa hoặc log.
- **Khi nhánh embedding lỗi** — Nếu kho nguồn vẫn hợp lệ, quay về B09 và ghi mã lý do cùng số lượt fallback. Không tính lượt đó là lượt tìm kiếm ngữ nghĩa thành công. Nếu chính kho luật lỗi, giữ nguyên quy tắc xử lý lỗi kho của pipeline.

### Thứ tự giao việc

| Mã | Sau | Việc giao cho agent | Đầu ra và tiêu chí hoàn thành |
|---|---|---|---|
| C01 | B09 | Phân nhóm lỗi còn lại. Tách thiếu luật, lệch cách diễn đạt, sai thứ hạng và quan hệ giữa các khoản. | Mỗi nhóm có số ca, ví dụ theo ID và quyết định tiếp tục hay dừng. Thiếu luật chuyển sang quy trình kho. Chỉ mở C02 khi kết quả D2 cho thấy phương án B chưa đủ theo SDD-03. |
| C02a | C01 xác nhận cần embedding | Chọn mô hình cục bộ để thử và mô tả định dạng SQLite. | Có khóa phân biệt ID, phiên bản căn cứ, phiên bản kho và cấu hình mô hình. Ghi hash nguồn, hash văn bản lập chỉ mục, revision mô hình, số chiều, kiểu float32, thứ tự byte và quy tắc chuẩn hóa. |
| C02b | C02a | Dựng cache SQLite offline chỉ từ nội dung luật được phép. Lưu vector dưới dạng BLOB. | Đối chiếu đủ ID và phiên bản với kho. Test đọc lại đúng vector, phát hiện trùng, thiếu, sai số chiều, giá trị không hữu hạn và vector có chuẩn bằng 0. Lỗi dựng cache không làm mất bản đang dùng. |
| C02c | C02b | Nạp ma trận vào RAM và tìm kiếm chính xác bằng NumPy. | Top K khớp phép tính cosine tham chiếu trên bộ nhỏ. Test sai phiên bản, luật hết hiệu lực, ngày biên, ít hơn K kết quả và điểm bằng nhau. Phá hòa ổn định theo ID. |
| C02d | C02c | Tích hợp nhánh thử nghiệm vào công cụ Dev. Kiểm tra riêng tư và đường quay về B09. | Không có nội dung hoặc embedding hợp đồng trong SQLite, báo cáo và log. Mô phỏng thiếu cache, hỏng BLOB, hash lệch và lỗi mô hình. Với kho nguồn hợp lệ, từng ca phải trả đúng danh sách B09 và báo fallback. |
| C02e | C02d | So sánh tìm kiếm ngữ nghĩa với B09 trên cùng tập và ngân sách. | Báo Recall@5, Recall@8, ca cứu được và mất, bộ nhớ, dung lượng SQLite, thời gian dựng và nạp cache. Đo p50/p95 riêng cho tạo embedding, tính cosine và toàn luồng. Tách chi phí khởi động khỏi truy vấn khi đã nạp. |
| C03 | C02e | Nếu C02e cứu được ca B bỏ sót, gộp thứ hạng tìm kiếm theo nghĩa với phương án B. | So sánh B09, C02e và phương án gộp trên cùng tập. Báo số ca được cứu và mất sau Graph, kiểm tra quay lại B khi nhánh mới lỗi. |
| C04 | C01 và cấu hình đã chọn từ B hoặc C03 | Nếu đích có trong danh sách rộng nhưng tụt hạng, thử mô hình chấm lại từng cặp đoạn hợp đồng và căn cứ. | So sánh trước và sau trên cùng danh sách rộng, ghi kích thước danh sách và chi phí. Đưa tối đa 8 ID hợp lệ cho LLM. Bỏ qua nếu đích thường vắng khỏi danh sách rộng. |
| C05 | C01 | Tách yêu cầu hiển thị quan hệ phụ thuộc khỏi quan hệ mâu thuẫn. Kiểm tra đặc tả, prompt, schema, API và UI trước khi đề xuất thay đổi. | Biên bản nêu rõ cách xử lý cặp 6.2 và 7.3, một cặp mâu thuẫn và một cặp không liên quan. Chỉ triển khai theo yêu cầu nghiệp vụ đã chốt. |
| C06 | C05 và quyết định mở rộng | Thử quan hệ đã được chốt trên bộ ca riêng, kiểm tra hai vai trò và đầu ra. | Test hợp đồng schema, liên kết đúng ID, không tự liên kết, không gán nhầm phụ thuộc thành mâu thuẫn. Báo riêng chất lượng quan hệ, giữ phép đo M8 và M10 hiện hành. |
| C07 | Các nhánh C đã chọn | So sánh từng thay đổi với B09, đo cả phương án kết hợp nếu có. | Giao bảng chất lượng, p50/p95, chi phí, bộ nhớ, rủi ro riêng tư, phương án quay lui. Chỉ giữ phần cải thiện có bằng chứng và đáp ứng giới hạn A10. |

**Đóng C** khi mỗi nhánh có kết quả hoặc lý do bỏ qua, và có quyết định giữ B hoặc chọn cấu hình mới. Nếu chỉ điều tra quan hệ giữa các khoản, có thể đi từ C01 đến C05 mà bỏ qua C02a–C04.

## 8. Xác nhận cuối và việc độc lập

Thực hiện một lần sau B09 nếu dừng ở B, hoặc sau C07. Không dùng T2 để so sánh các thử nghiệm đang chọn.

- **F01 — Chốt phiên bản.** Đối chiếu EV-07, phiên bản kho, bộ dữ liệu, model, prompt và cấu hình. Nếu đổi công thức, cập nhật TDD và test. Nếu đổi kho hoặc ánh xạ, theo [quy trình duyệt kho](../docs/CORPUS_V2_RELEASE_GATE_2026-11-15.md). Hoàn thành khi có bộ phiên bản tái lập được, kiểm thử đạt và phương án quay lui.
- **F02 — Đo chính thức sau F01.** Dùng phân đoạn và nhãn dự đoán của pipeline trên T2 theo EV-08. Báo Graph tắt/bật, số trúng/tổng, khoảng tin cậy theo tài liệu, số ứng viên thêm, số lần fallback và ca không ghép được. Với 30 lỗi, 27/30 đạt 90%. Bàn giao cả kết quả dưới ngưỡng nếu có. Không điều chỉnh theo T1/T2. Thiếu điều kiện chạy thì ghi “chưa đo”.
- **X01 — Sửa giải thích bị cắt, giao riêng từ sau A01.** Kiểm tra [lint.py](../backend/app/risk/lint.py) và nơi gọi trong pipeline. Tái hiện trường hợp số khoản `2.2` bị tách ở dấu chấm. Hoàn thành khi có test cho số khoản nhiều cấp, câu hợp lệ, dẫn chiếu sai và trường hợp đã loại hết nội dung. Không để lại câu cụt, không nới kiểm tra citation. Không tính việc này là cải thiện M8.

## 9. Mẫu giao việc và kiểm tra

> Thực hiện A00.1–A00.5 theo §5. Đọc AGENTS.md và overview trước. Chỉ triển khai schema, công cụ Dev/Eval và test offline. Không sửa runtime, không chạy Test giữ lại hoặc T1/T2. Giao hai schema, ví dụ, kết quả test và xác nhận điều kiện bắt đầu A01.

> Sau A00.5, thực hiện duy nhất **A01** theo mục 5. Đọc mục 1–4 và AGENTS.md. Không sửa sản phẩm, không mở T1/T2, không gọi Gemini. Giao bảng kết quả, lệnh đã chạy, phiên bản, chênh lệch so với mục 3 và kết luận A02/A05 có thể bắt đầu hay chưa.

Với nhiệm vụ sau, thay mã, phạm vi và đầu ra theo đúng hàng tương ứng. Khi bàn giao, ghi trạng thái **đạt / chưa đạt / bị chặn / bỏ qua có lý do**, tệp đã thay đổi, lệnh kiểm tra, bằng chứng cho từng tiêu chí, việc còn thiếu và mã có thể làm tiếp.

Từ thư mục gốc, dùng PowerShell 7 với `-NoProfile`. Các lệnh dưới đây chạy bộ kiểm tra hiện có. Báo cáo ghi vào tệp tạm riêng để tránh ghi đè bản đã commit.

```powershell
(& conda shell.powershell hook) | Out-String | Invoke-Expression
conda activate legal_ai
$env:PYTHONUTF8 = "1"
python -m pytest -q tests/unit/test_baseline_retriever.py tests/unit/test_data_graph.py tests/unit/test_retrieval_metric.py tests/unit/test_evaluation_runner.py tests/unit/test_m8_paired_dev.py tests/unit/test_x25_retrieval.py
$out = Join-Path $env:TEMP "ms3-audit-$(New-Guid).json"
python -m scripts.run_ms3_offline_harness --output $out
(Get-Content -Raw $out | ConvertFrom-Json).metrics.M8
```

Lệnh cuối cho kết quả tổng hợp của 5 ca chuẩn. So sánh theo từng ca và biến thể nhãn là đầu ra cần bổ sung ở A03–A04. Khi có thay đổi Python, chạy thêm pytest và Ruff trên phạm vi thay đổi theo [CONTRIBUTING.md](../CONTRIBUTING.md).
