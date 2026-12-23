# ACRA · Automated Legal Data Engineering Pipeline (Bronze → Silver → Gold)

> **Mục tiêu:** Tự động hóa thu thập, chuẩn hóa, kiểm định chất lượng và cập nhật chỉ mục vector cho kho văn bản pháp luật Lao động Việt Nam đa thời kỳ (**2018–2026**), bảo đảm **idempotent**, **SCD Type 2 (lịch sử hiệu lực)**, **Dead-Letter Quarantine** và **Atomic Index Swap**.

---

## 1. Kiến trúc Medallion & Luồng dữ liệu

```mermaid
flowchart LR
    SRC["Nguồn chính thống<br/>vanban.chinhphu.vn / drop_docx"] --> BR["BRONZE Layer<br/>raw_sources/ + receipts.jsonl<br/>(SHA-256 Idempotency)"]
    BR -->|"PDF scan không có lớp text"| DLQ["QUARANTINE<br/>dead_letter.jsonl<br/>(Không OCR mù)"]
    BR -->|"HTML / DOCX / PDF text"| SV["SILVER Layer<br/>ingested/*.jsonl<br/>(Điều→Khoản, NFC, SCD Type 2)"]
    SV --> REL["Auto Relation Extractor<br/>silver/relation_candidates.json<br/>(REPLACES / AMENDS)"]
    SV --> GATE["Data Contract Quality Gate<br/>validate_corpus() + DataGraph()"]
    GATE -->|"PASS 100%"| GOLD["GOLD Layer<br/>provisions.jsonl + edges.jsonl<br/>label_map.yaml + manifest.yaml"]
    GOLD --> VEC["Incremental Vector Index<br/>legal.sqlite3 (Atomic Swap + .bak)"]
    GOLD --> DIFF["Diff & Telemetry<br/>DIFF_REPORT.md + runs/run_*.json"]
```

---

## 2. Các nguyên tắc kỹ thuật cốt lõi (DE Standards)

| Nguyên tắc | Cách triển khai trong ACRA | File mã nguồn |
|---|---|---|
| **Medallion Architecture** | Tách biệt hoàn toàn `bronze/` (bất biến + SHA-256), `silver/` (chuẩn hóa + trích quan hệ), `gold/` (serving + diff), `quarantine/` (dead-letter) | [pipeline_de.py](file:///D:/ACRA17/Scratch/N6_Final_Local/backend/app/legal/pipeline_de.py) |
| **SCD Type 2 (Temporal Versioning)** | Lưu nhiều phiên bản lịch sử theo `[effective_from, effective_to]`; mở rộng `DataGraph` với cạnh `REPLACES` & `AMENDS`, lọc cách ly tuyệt đối theo ngày ký hợp đồng | [corpus_validator.py](file:///D:/ACRA17/Scratch/N6_Final_Local/backend/app/legal/corpus_validator.py), [temporal.py](file:///D:/ACRA17/Scratch/N6_Final_Local/backend/app/legal/temporal.py) |
| **Idempotency & Provenance** | Đối chiếu `SHA-256` trên `bronze/receipts.jsonl` trước khi nạp; chỉ xử lý văn bản mới hoặc có thay đổi nội dung | [pipeline_de.py](file:///D:/ACRA17/Scratch/N6_Final_Local/backend/app/legal/pipeline_de.py) |
| **Dead-Letter Quarantine** | Tài liệu scan ảnh/thiếu lớp chữ tự động đẩy vào `quarantine/dead_letter.jsonl` kèm mã lý do thay vì chạy OCR mù làm bẩn dữ liệu Gold | [run_legal_de_pipeline.py](file:///D:/ACRA17/Scratch/N6_Final_Local/scripts/run_legal_de_pipeline.py) |
| **Data Contracts & Fail-Fast Gate** | Bắt buộc vượt qua `validate_corpus()` (NFC, `citation_id` tất định, không chồng ngày, không chu trình `PARENT_OF`, khớp SHA-256) trước khi xuất bản | [corpus_validator.py](file:///D:/ACRA17/Scratch/N6_Final_Local/backend/app/legal/corpus_validator.py) |
| **Incremental Embedding & Atomic Swap** | So `(citation_id, content_sha256)` tái sử dụng vector cũ, chỉ encode điều khoản mới/đổi; ghi `.tmp` → xác minh → backup `.bak` → `os.replace()` | [pipeline_de.py](file:///D:/ACRA17/Scratch/N6_Final_Local/backend/app/legal/pipeline_de.py) |
| **Scheduled CI/CD Orchestration** | Chạy định kỳ hàng tuần qua GitHub Actions (`cron`), tự chạy `pytest` data-contract và xuất `DIFF_REPORT.md` + `dead_letter.jsonl` artifact | [legal_data_pipeline.yml](file:///D:/ACRA17/Scratch/N6_Final_Local/.github/workflows/legal_data_pipeline.yml) |

---

## 3. Lệnh vận hành nhanh

```powershell
# 1. Chạy toàn bộ pipeline cục bộ (nạp drop_docx + validate + diff + kiểm tra index tăng dần)
& $Py17 scripts\run_legal_de_pipeline.py --skip-web

# 2. Chạy kèm kiểm tra cập nhật mới từ vanban.chinhphu.vn
& $Py17 scripts\run_legal_de_pipeline.py --with-web

# 3. Chạy bộ kiểm thử Data Contract & Temporal Graph
& $Py17 -m pytest tests/unit/test_legal_de_pipeline.py tests/unit/test_temporal_corpus_2018_2026.py tests/unit/test_legal_corpus.py tests/unit/test_data_graph.py -q
```

---

## 4. Gợi ý viết vào CV Data Engineer (copy dùng thẳng)

### Bản tiếng Việt (CV Data Engineer)
> **ACRA — Hệ thống Rà soát Rủi ro Hợp đồng Lao động (Data Engineer / Data Lead)**
> - Thiết kế và xây dựng **Medallion Legal Data Pipeline (Bronze → Silver → Gold)** thu thập và chuẩn hóa tự động **53 văn bản pháp luật trung ương (7.250 điều khoản nguyên văn, giai đoạn 2018–2026)** kèm cơ chế **idempotent theo SHA-256** và **Dead-Letter Quarantine** cách ly tài liệu scan không đạt chuẩn.
> - Triển khai **SCD Type 2 (Temporal Versioning)** với khoảng hiệu lực `[effective_from, effective_to]`, **Multi-Dimensional Venn Scope Routing** (lọc tự động theo mốc thời gian ∩ đối tượng/điều kiện lao động giúp giảm >70% nhiễu truy xuất) và mở rộng **Legal Knowledge Graph** (`REPLACES`, `AMENDS`, `GUIDES`, `REFERS_TO`), kết hợp **Data Contract Quality Gates** (`validate_corpus`, `107+ pytest` & `161 Vitest` xanh).
> - Xây dựng cơ chế **Incremental Vector Indexing (`Vietnamese_Embedding` ONNX → SQLite)** tái sử dụng vector không đổi theo hash và **Atomic Swap** (kèm rollback snapshot & `DIFF_REPORT.md`), tự động hóa kiểm định định kỳ bằng **GitHub Actions**; nâng độ phủ truy xuất căn cứ đúng Top-8 từ **46,67% → 84,76%** và **Supported Macro-F1 từ 50,28% → 95,68%**.

### English Version (Data Engineer Resume)
> **ACRA — Vietnamese Labor Contract Risk Analyzer (Data Engineer / Data Lead)**
> - Architected an end-to-end **Medallion Legal Data Pipeline (Bronze → Silver → Gold)** ingesting and normalizing **53 central statutory documents (7,250 verbatim provisions, 2018–2026)** with **SHA-256 idempotent change detection** and a **Dead-Letter Quarantine** isolating scanned/unparseable PDFs from Gold tables.
> - Implemented **SCD Type 2 temporal versioning** (`effective_from`/`effective_to`), **multi-dimensional Venn scope routing** (cutting >70% retrieval noise across eras and specialized worker regimes), and a **Legal Knowledge Graph** (`REPLACES`, `AMENDS`, `GUIDES`, `REFERS_TO`) guarded by automated **Data Contract Quality Gates** (`107+` pytest & `161` Vitest checks).
> - Engineered **incremental ONNX vector indexing (SQLite)** with content-hash vector reuse, **zero-downtime atomic index swaps** with rollback snapshots, automated diff reporting, and scheduled **GitHub Actions** validation—lifting Top-8 legal retrieval from **46.67% → 84.76%** and Supported Macro-F1 from **50.28% → 95.68%**.
