# CAP_CONTRACT · Ngân sách mở rộng & Điểm dừng `DataGraph` (`as_of = 2026-12-06`)

Tài liệu này chốt rõ phạm vi các giới hạn (`caps`), thứ tự duyệt, điểm dừng hữu hạn, dedupe, lọc hiệu lực, tie-break, fallback và khả năng tương thích ngược đối với `DataGraph` (`backend/app/legal/data_graph.py`).

---

## 1. Truy vết cấu hình & Caller hiện có trong mã nguồn V3

### 1.1 Cấu hình nền (`backend/app/core/config.py` — **GIỮ NGUYÊN**, không sửa config phát hành)
| Biến cấu hình | Giá trị mặc định | Phạm vi áp dụng thực tế trong V3 trước vá |
| --- | --- | --- |
| `RETRIEVAL_SEED_K` | `3` | Số seed tối đa lấy từ đỉnh `baseline_pool` (`BaselineRetriever`) |
| `RETRIEVAL_FINAL_K` | `8` | Tổng số ứng viên tối đa (`top-K`) trả về sau hợp nhất `seeds + graph + backups` |
| `GRAPH_MAX_NEIGHBORS_PER_SEED` (`neighbor_cap`) | `4` | Tối đa 4 hàng xóm 1-hop được chấp nhận **trên mỗi seed** ở Tầng 1 |
| `GRAPH_MAX_CHILDREN_PER_SEED` (`child_cap`) | `2` | Tối đa 2 cạnh `PARENT_OF FORWARD` trực tiếp **trên mỗi seed** ở Tầng 1 |
| `DATA_GRAPH_ENABLED` | `True` | Bật/tắt mở rộng đồ thị trong `get_candidates(...)` |

> **Vấn đề trong V3 chưa vá (`N2_REVIEW.md`)**: Nhánh `_unfold_stem_children` lại dùng `neighbor_cap = 4` làm giới hạn con của stem thay vì `child_cap = 2`, chạy lồng bên trong vòng lặp từng seed (nên nhiều seed cùng trỏ một stem sẽ mở lặp, chưa loại bỏ nút đã có ở Tầng 1 từ seed khác, chưa chặn tường minh self-loop `child == stem`, và tính lại `_idf_weights(as_of)` ở mọi truy vấn).

### 1.2 Danh sách toàn bộ Caller trong mã nguồn & harness
1. `backend/app/legal/data_graph.py`: `get_candidates(retriever, graph, masked_text, labels, analysis_date, cfg)` → gọi `graph.expand(baseline.seeds, baseline.baseline_pool, cfg, as_of=analysis_date, query_text=masked_text)`.
2. `backend/app/pipeline.py` (dòng 207–208): `get_candidates(deps.retriever, deps.data_graph, masked_by_id[c.clause_id], labels_by_id[c.clause_id], analysis_date, cfg)`.
3. `backend/app/session/pipeline_runner.py` (dòng 99–101): `get_candidates(retriever, legal_graph, all_masked[item.clause_id], item.clause_labels, analysis_date, cfg)`.
4. `run_delta17_retrieval.py`: gọi `get_candidates(ret, graph, masked, [c["label"]], as_of, cfg)` với `SimpleNamespace(RETRIEVAL_FINAL_K=8, GRAPH_MAX_NEIGHBORS_PER_SEED=4, GRAPH_MAX_CHILDREN_PER_SEED=2, DATA_GRAPH_ENABLED=True)`.
5. Caller cũ gọi trực tiếp `graph.expand(seeds, pool, cfg, as_of=as_of)` không truyền `query_text` và `cfg` chỉ có 3 khóa (`RETRIEVAL_FINAL_K`, `GRAPH_MAX_NEIGHBORS_PER_SEED`, `GRAPH_MAX_CHILDREN_PER_SEED`).

---

## 2. Hợp đồng ngân sách chuẩn sau khi chốt (`Two-Pass Bounded Expansion`)

### 2.1 Hai pha tách biệt & Điểm dừng hữu hạn (`max_depth = 2`)
- **Độ sâu tối đa (`max_depth`)**: **`2`**, không đệ quy:
  - **Tầng 1 (Depth 1 — 1-hop từ `seeds`)**: Duyệt tối đa `len(seeds) <= final_k` seed (`dedupe` theo `citation_id` giữ thứ tự ưu tiên đầu vào sau khi kiểm tra `len(raw_seeds) <= final_k`). Với mỗi seed, chỉ nhận tối đa `neighbor_cap` (`4`) hàng xóm hiệu lực khác `seed_ids`; riêng cạnh `PARENT_OF FORWARD` trên mỗi seed bị chặn bởi `child_cap` (`2`). Thu thập tập nút Tầng 1 (`pass1_ids`) và danh sách duy nhất các câu dẫn `REFERS_TO` kết thúc bằng dấu hai chấm (`content.rstrip().endswith(":")`), giữ điểm Tầng 1 cao nhất (`max(score)`) cho mỗi `stem_id`.
  - **Tầng 2 (Depth 2 — mở điểm con dưới câu dẫn `REFERS_TO`)**: Sắp xếp các `unique_stems` theo `(-stem_score, stem_id)`. Với mỗi `stem_id`, chỉ xét các cạnh `PARENT_OF FORWARD` hiệu lực thỏa đồng thời:
    - `child_id not in seed_ids`
    - `child_id != stem_id` (chặn tự tham chiếu / cycle cục bộ)
    - `child_id not in pass1_ids` (không đếm lại/giành chỗ điểm con đã có sẵn ở Tầng 1 từ bất kỳ seed nào)
    - `child_id not in unfolded_child_ids` (dedupe giữa nhiều stem hội tụ cùng điểm con)
    - **KHÔNG** tiếp tục mở đệ quy nếu điểm con lại trỏ hoặc kết thúc bằng `:`.

### 2.2 Ngân sách từng cấp (`Per-Seed` vs `Per-Stem` vs `Per-Query` vs `Top-K`)
| Thành phần ngân sách | Giới hạn áp dụng | Giá trị chuẩn | Ghi chú tương thích ngược |
| --- | --- | --- | --- |
| Độ sâu (`max_depth`) | Toàn truy vấn | `2` (Tầng 1 + Tầng 2) | Cố định, không đệ quy |
| `GRAPH_MAX_NEIGHBORS_PER_SEED` | **Mỗi seed** (Tầng 1) | `cfg.GRAPH_MAX_NEIGHBORS_PER_SEED` (`4`) | Giữ nguyên từ `config.py` |
| `GRAPH_MAX_CHILDREN_PER_SEED` | **Mỗi seed** cho `PARENT_OF FORWARD` (Tầng 1) | `cfg.GRAPH_MAX_CHILDREN_PER_SEED` (`2`) | Giữ nguyên từ `config.py` |
| `stem_child_cap` (`GRAPH_MAX_STEM_CHILDREN_PER_STEM`) | **Mỗi stem duy nhất** (Tầng 2) | Mặc định **`= child_cap` (`2`)** nếu `cfg` không khai báo | Không đổi sang `4`; chỉ nhận `int >= 1` (không nhận `bool`) |
| `query_stem_cap` (`GRAPH_MAX_STEM_CHILDREN_PER_QUERY`) | **Toàn truy vấn** cho tổng nút thêm ở Tầng 2 | Mặc định **`= max(0, final_k - len(seeds))`** (`5` với `8 - 3`) | Có thể kiểm soát trần tổng hợp khi nhiều stem xuất hiện |
| `RETRIEVAL_FINAL_K` (`top-K`) | **Toàn truy vấn** (đầu ra cuối) | `cfg.RETRIEVAL_FINAL_K` (`8`) | Tổng phần tử trả về luôn `<= final_k`, dedupe tuyệt đối |

> **Lý do giữ nguyên `config.py` phát hành và dùng default fallback trong `DataGraph.expand()`**:
> - Tất cả caller cũ truyền `Settings` hiện hành hoặc `SimpleNamespace` chỉ có 3 trường cap đều chạy không lỗi `AttributeError` và tự động dùng **`stem_child_cap = child_cap = 2`**.
> - Nếu Dev muốn thử giá trị khác (ví dụ `GRAPH_MAX_STEM_CHILDREN_PER_STEM` hoặc `GRAPH_MAX_STEM_CHILDREN_PER_QUERY` trên cấu hình Dev riêng), `expand()` đọc qua `getattr(cfg, ..., default)` và kiểm tra chặt `isinstance(val, int) and not isinstance(val, bool) and val >= 1` (`>= 0` không cho phép — phải nguyên dương nếu truyền tường minh), nhưng **mặc định phát hành giữ nguyên `2` (`child_cap`)**.

### 2.3 Bất biến bắt buộc (Invariants)
1. **Lọc hiệu lực (`as_of`)**: Mọi hàng xóm Tầng 1, câu dẫn và điểm con Tầng 2 đều đi qua `self.neighbors(..., as_of=as_of)` và `_active_provision(..., as_of)` — nút hết hiệu lực (`effective_to < as_of`) hoặc luật tương lai (`effective_from > as_of`) không bao giờ được xét hoặc lọt vào kết quả; hai cạnh `BLLD2019:art102:cl1 -> art129:cl1/cl2` giữ ngoài delta.
2. **IDF cache theo ngày (`self._idf_cache[as_of]`)**: Chỉ tính một lần cho mỗi `as_of` trên mỗi thực thể `DataGraph` (khắc phục việc quét lại toàn bộ `self._versions` mỗi lần gọi `expand()`).
3. **Dedupe & bảo toàn `backups`**: Output cuối không bao giờ trùng `citation_id` kể cả khi caller truyền `pool` hoặc `seeds` có bản ghi trùng lặp hoặc nhiều stem hội tụ về một điểm con.
4. **Tie-break ổn định (`total order`)**:
   - Tầng 1 hàng xóm của seed: `(0 nếu REFERS_TO FORWARD else 1, -pool_baseline_score, citation_id)`.
   - Tầng 2 câu dẫn duy nhất: `(-stem_score, stem_id)`.
   - Tầng 2 điểm con trong câu dẫn: `(-in_pool, -idf_coverage, -pool_baseline_score, citation_id)`.
   - Hợp nhất cuối `backups + graph_candidates`: `(-score, citation_id)`.
5. **Tương thích chữ ký & Fallback**: `expand(seeds, pool, cfg, *, as_of, query_text="", audit=None)` giữ nguyên tham số vị trí và từ khóa `as_of`, hoạt động khi `query_text=""` hoặc khi không truyền `query_text`; khi `DATA_GRAPH_ENABLED=False` hoặc `graph is None` thì `get_candidates()` trả `(baseline.baseline_pool, False)`; khi `expand()` phát sinh lỗi (cap không hợp lệ, phiên bản mập mờ, seed ngoài pool) thì `get_candidates()` trả `(baseline.baseline_pool, True)`.
6. **Audit ngân sách tùy chọn (`audit: dict | None = None`)**: Ghi nhận trực tiếp `depth_reached`, `neighbors_examined`, `neighbors_accepted`, `direct_children_accepted`, `stems_discovered`, `stems_unfolded`, `stem_children_examined`, `stem_children_added`, `per_stem_added`, `dedupe_skipped`, `ops_count`, `elapsed_ms` phục vụ kiểm định mà không ảnh hưởng caller thông thường.
