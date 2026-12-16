# X-25 Independent Reviewer Sign-Off Checklist (`legal_corpus_2026-12-08_n2_v2_rc1_draft`)

- **Author (Người 1 / N2):** Đã chuẩn hóa cấu trúc Dev186 (`192 provisions`, `71 edges`, `12 labels`), đối chiếu nguyên văn nguồn chính thống `phapluat.gov.vn` và chạy pass kiểm thử truy xuất + validator ở chế độ `DRAFT`.
- **Reviewer độc lập (Người 2 — N1 hoặc N3):** Thực hiện kiểm tra đối chiếu từng mục dưới đây trước khi ký `review_receipts.json` và chuyển `release_status: DRAFT -> APPROVED` (mở khóa `allow_draft=False`).

## 1. Đối chiếu nguồn pháp lý chính thống

| Văn bản | Mã tài liệu | URL chính thức (`phapluat.gov.vn`) | HTML SHA-256 | Hiệu lực & chuỗi sửa đổi | Kiểm |
| --- | --- | --- | --- | --- | :---: |
| Nghị định 293/2025/NĐ-CP | `ND293_2025` | `https://phapluat.gov.vn/legal-documents/183939?tabName=noidung` | `5243e0e27881686bdc478a8af6182e11c41a94ec9d1f9a0da4405a497fff2016` | Hiệu lực `2026-01-01` (Điều 5 khoản 1). Vùng IV: `3.700.000` đ/tháng, `17.800` đ/giờ (Điều 3 khoản 1). | [x] |
| Bộ luật Lao động 45/2019/QH14 | `BLLD2019` | `https://phapluat.gov.vn/legal-documents/139264?tabName=noidung` | `efa68ae8c16997748c2dc4d4178e1be02e357faa7c8f525c8564548e7f0a2dd0` | Hiệu lực `2021-01-01`. Đã đối chiếu chuỗi sửa đổi (`71/2025/QH15` bổ sung Điều 154.8a, `113/2025/QH15` sửa Điều 139.1, `124/2025/QH15` sửa Điều 59.2.a & 61.3): **Điều 29, 36, 124, 125, 126, 130 không bị sửa đổi**. | [x] |

## 2. Kiểm tra thay đổi cấu trúc & dữ liệu

- [x] **X-24 `BLLD2019:art130`:** Nút cha chỉ còn tiêu đề (`Điều 130. Xử lý bồi thường thiệt hại`), đã gỡ khỏi `label_map.yaml`; giữ nguyên nội dung tại `art130:cl1` và `art130:cl2`.
- [x] **X-24 `BLLD2019:art124`:** Nút cha chỉ còn tiêu đề (`Điều 124. Hình thức xử lý kỷ luật lao động`), tách thành `cl1`–`cl4` nguyên văn (`Khiển trách`, `Kéo dài thời hạn nâng lương không quá 06 tháng`, `Cách chức`, `Sa thải`), trọng số `0.98` dưới `EMPLOYEE_OBLIGATIONS_DISCIPLINE`.
- [x] **`BLLD2019:art126` & cạnh `REFERS_TO`:** Nguyên văn Điều 126 khớp `phapluat.gov.vn`; cạnh `BLLD2019:art125:cl3 -> BLLD2019:art126` (`REFERS_TO`, `MANUAL`) tồn tại và kéo được `art126` vào top-8 ở case `DISCIPLINE`.
- [x] **`ND293_2025:art3:cl1` (`X-29`):** Nguyên văn Điều 3 khoản 1 (Vùng I–IV, Vùng IV `3.700.000` / `17.800`), `effective_from: 2026-01-01`, trọng số `COMPENSATION_BENEFITS: 0.85`, đứng rank #1 ở case `MIN_WAGE_REGION_IV`.
- [x] **Đồng nhất metadata:** Mỗi `document_id` có duy nhất 1 cặp `(document_name, version)` trong toàn bộ 192 mục.
- [x] **Giữ nguyên các cổng an toàn:**
  - `label_map.yaml` giữ nguyên trọng số cũ (chờ chốt `OI-10` chéo với N1/N3).
  - `BR-011` (`BLLD2019:art29:cl1..cl2`) và `BR-015` (`BLLD2019:art36:cl1`) giữ trạng thái `HOLD`.
  - `data/legal_corpus/` (`legal_corpus_2026-11-14_v02`) giữ nguyên để rollback.
  - `load_corpus(Path("data/legal_corpus_v2_draft"), allow_draft=False)` từ chối fail-closed.

ACK
## 3. Checksum ghim hiện tại (`manifest.yaml`)

- `provisions.jsonl`: `69bcdf7e0584c99ff58379101032715de544e294f085daa7ace1b2271fffc4ef`
- `edges.jsonl`: `cd79f449945c7e270d1b51ff56523b5162bbe83455364746660f3407ed08634e`
- `label_map.yaml`: `4ceb003c27f498f9450ae0470dba3f50ab31422a3ab849ab4aec01bc3a9d8457`

N3 here, đã sửa lại hash trong manifest, do các file đều bị chuyển từ LF -> CRLF hết cả

## 4. Bước mở khóa `allow_draft=False` (sau khi Reviewer ký)

1. Điền đủ `review_receipts.json` theo schema tại `backend/app/legal/corpus_review.py` với `reviewer_n2` (Author) và `reviewer_independent` (N1 hoặc N3, khác tên `reviewer_n2`), `decision: "APPROVED"`, `reviewed_on: YYYY-MM-DD`.
2. Thêm SHA-256 của `review_receipts.json` vào `manifest.yaml` và đổi `release_status: APPROVED`.
3. Chạy kiểm chứng fail-closed pass: `load_corpus(Path("data/legal_corpus_v2_draft"), allow_draft=False)`.
