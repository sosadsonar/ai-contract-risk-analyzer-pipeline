# Hướng dẫn tái lập độc lập (`N2_GRAPH_CAP_RETURN`)

Gói có thể giải nén sang bất kỳ thư mục nào và chạy độc lập bằng đường dẫn tương đối (`--root .`), không gọi model và không sửa dữ liệu gốc (`PREVIOUS_GRAPH_V3.zip`, `CASES_17_V2.jsonl`, `CASES_17_V3.jsonl`, `main`, `Gold`, `RC02`, `Risk`).

## Yêu cầu môi trường & thư viện (`requirements.txt`)
- Python >= 3.10
- Cài đặt thư viện: `pip install -r requirements.txt` (`pydantic>=2.0,<3.0`, `PyYAML>=6.0`, `rank-bm25>=0.2.2`, `pypdf>=4.0`)

## Thứ tự lệnh chạy tái lập (tại thư mục đã giải nén)

### PowerShell (Windows)
```powershell
python test_graph_caps.py --root .
python run_delta17_retrieval.py --root . --as-of 2026-12-06
```

### Bash (Linux/macOS)
```bash
python3 test_graph_caps.py --root .
python3 run_delta17_retrieval.py --root . --as-of 2026-12-06
```

## Ý nghĩa các tệp & bản vá (`PATCH_GRAPH.diff`)
1. `PATCH_GRAPH.diff`: Áp sạch vào `backend/app/legal/data_graph.py` của `PREVIOUS_GRAPH_V3.zip`. Chốt ngân sách hai pha hữu hạn (`max_depth = 2`, `child_cap = 2` mỗi seed ở Tầng 1 và mặc định mỗi stem duy nhất ở Tầng 2, `query_stem_cap = final_k - len(seeds)`, `neighbor_cap = 4` mỗi seed), dedupe stem và kết quả cuối, lọc hiệu lực `as_of`, tie-break ổn định, cache `_idf_weights(as_of)` theo ngày và giữ tương thích hoàn toàn caller cũ.
2. `CAP_CONTRACT.md`: Hợp đồng đầy đủ mọi caller, biến `config.py` (không sửa config phát hành), cấu hình Dev tùy chọn (`GRAPH_MAX_STEM_CHILDREN_PER_STEM`, `GRAPH_MAX_STEM_CHILDREN_PER_QUERY`) và bất biến ngân sách.
3. `FIXTURES_NEW_12.json` + `test_graph_caps.py`: Bộ 12 fixture Graph giả lập mới ngoài 70 ca (đã ghim trước khi vá).
4. `run_delta17_retrieval.py`: Chạy đủ 12 fixture mới + hồi quy 70 ca trên `CASES_17_V3.jsonl` tại `as_of=2026-12-06` (giữ nguyên oracle V3 và corpus 169/45), xuất `RESULTS_V3.csv`, `BEFORE_AFTER_70.csv`, `GRAPH_BUDGET_AUDIT.csv`, `TEST_LOG.txt` và `RUN_PIN.json`.
