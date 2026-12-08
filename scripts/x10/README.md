# Bộ công cụ cục bộ X-10 (Che PII, Kiểm tra, Dò trùng, Đăng ký Manifest)

Bộ công cụ dòng lệnh chạy hoàn toàn **cục bộ** trên máy Windows (PowerShell) hỗ trợ đầu mối X-10 xử lý tập hợp đồng lao động bổ sung cho dự án **AI Contract Risk Analyzer**.

> **CẢNH BÁO BẢO MẬT (BẮT BUỘC)**
> - **TUYỆT ĐỐI KHÔNG** đưa hợp đồng thật (bản gốc hay bản nháp còn PII) vào **Git**, **nhóm chat**, hay **công cụ AI**.
> - Luôn lưu tệp hợp đồng thật và danh sách `--names` trong một thư mục cục bộ **NGOÀI repo** (ví dụ `D:\x10_local\`).
> - Công cụ **không bao giờ in chuỗi PII khớp, trích đoạn văn bản hay tên tệp**; mọi báo cáo chỉ dùng `file_id` (8 ký tự đầu của SHA-256), loại mẫu, số lượng, vị trí/trang và điểm tương đồng.

---

## 1. Cài đặt nhanh (Windows PowerShell)

Từ thư mục gốc repo, kích hoạt môi trường ảo `.venv` và cài phụ thuộc của X-10 (`python-docx`, `pymupdf`):

```powershell
.\.venv\Scripts\Activate.ps1 ; python -m pip install -r scripts/x10/requirements.txt
```

Chạy kiểm thử tự động (chỉ dùng dữ liệu giả tự sinh trong thư mục tạm):

```powershell
python -m pytest scripts/x10/tests -q
```

---

## 2. Quy trình khuyến nghị cho X-10

1. **Gom link** nguồn công khai vào `scripts/x10/_local/candidate_links.csv` (đã nằm trong `.gitignore`).
2. **Tải thủ công** các bản hợp đồng đã chọn về thư mục cục bộ **NGOÀI repo**, ví dụ:
   - `D:\x10_local\raw\` (bản gốc)
   - `D:\x10_local\redacted\` (bản đã che PII)
   - `D:\x10_local\names\` (tệp danh sách tên/tổ chức/địa chỉ cần che, không commit)
3. **`scan`** thư mục `raw\` để phát hiện PII, metadata ẩn, bình luận, thay đổi theo dõi, ảnh nhúng và PDF quét.
4. **`redact`** từng tệp từ `raw\` sang `redacted\` (**Sang / người che thực hiện**).
5. **`verify`** thư mục `redacted\` (**người thứ hai thực hiện**, khác người che; đồng thời mở kiểm tra bằng mắt nếu có ảnh nhúng hoặc PDF quét).
6. **`dedup`** thư mục `redacted\` (và so với tập hiện có bằng `--against` nếu cần) để gán `dup_group`.
7. **`register`** từng tệp vào CSV manifest (chỉ ghi SHA-256 và siêu dữ liệu, không ghi nội dung hợp đồng).
8. **`check`** CSV bàn giao để xác nhận link nguồn, SHA-256 cả hai bản, kết quả dò trùng và người kiểm độc lập.
9. **Bàn giao** tệp CSV manifest đã qua `check` (cùng bản đã che theo kênh lưu trữ an toàn của nhóm) cho **N2**.

---

## 3. Hướng dẫn từng lệnh con (PowerShell)

### 3.1. `scan` — Quét PII và metadata ẩn
Quét `.txt`, `.docx`, `.pdf`; xuất `scan_report.csv` (cột: `file_id, pattern, count, locations, metadata_flags`). Mã thoát khác `0` nếu còn phát hiện.

```powershell
python scripts/x10/x10.py scan D:\x10_local\raw --out D:\x10_local\scan_report.csv
```

Các loại mẫu được quét:
- `PHONE` (SĐT VN `0xxxxxxxxx`, `+84xxxxxxxxx`), `EMAIL`
- `ID_NUMBER` (CCCD 12 số, CMND 9 số, hộ chiếu — chỉ bắt khi gần nhãn như `CCCD`, `CMND`, `căn cước`, `số định danh`, `hộ chiếu`)
- `TAX_CODE` (gần `mã số thuế`, `MST`), `BANK_ACCOUNT` (gần `tài khoản`, `STK`), `DATE_OF_BIRTH` (gần `sinh ngày`, `ngày sinh`)
- `LABELED_PERSON`, `LABELED_ADDRESS`, `LABELED_PARTY` (phần nội dung còn chữ sau các nhãn `Ông`, `Bà`, `Họ và tên`, `Địa chỉ`, `Người lao động:`, `Người sử dụng lao động:`)
- Metadata: DOCX (`author`, `last_modified_by`, `company`, `comments`, `tracked_changes`, `images:N`, `headers_footers`, `text_boxes:N`); PDF (`pdf_metadata`, `no_text_layer`, `images:N`).

### 3.2. `redact` — Che PII và xóa metadata (DOCX / PDF)
Tạo **bản sao** đã che (không ghi đè bản gốc). Chuẩn bị trước tệp `--names` (UTF-8, đặt ngoài repo) theo định dạng `LOẠI|giá trị` mỗi dòng (`PERSON_NAME`, `ORG_NAME`, hoặc `ADDRESS`):

```text
# Ví dụ nội dung tệp D:\x10_local\names\src001_names.txt (chỉ dùng dữ liệu giả minh họa)
PERSON_NAME|Nguyễn Văn Mẫu
ORG_NAME|Công ty TNHH Mẫu Giả
ADDRESS|123 Đường Mẫu, Phường Giả Định
```

Chạy lệnh che cho DOCX (thêm `--drop-images` nếu muốn xóa ảnh nhúng như chữ ký/con dấu):

```powershell
python scripts/x10/x10.py redact D:\x10_local\raw\src001.docx D:\x10_local\redacted\src001.docx --names D:\x10_local\names\src001_names.txt --drop-images
```

Chạy lệnh che cho PDF (dùng PyMuPDF `apply_redactions` xóa thật lớp chữ bên dưới, xóa metadata và lưu với `garbage=4`, `clean=True`):

```powershell
python scripts/x10/x10.py redact D:\x10_local\raw\src002.pdf D:\x10_local\redacted\src002.pdf --names D:\x10_local\names\src002_names.txt
```

> Lưu ý: nếu PDF là bản quét không có lớp chữ, công cụ sẽ cảnh báo `no text layer` — cần chạy OCR thủ công hoặc vẽ vùng che thủ công trước khi xác nhận.

### 3.3. `verify` — Kiểm tra lại bản đã che (người thứ hai chạy)
Chạy quét lại trên bản đã che (với PDF sẽ trích xuất lớp chữ để chắc chắn không còn lấy ra được PII) và in `PASS` hoặc `FAIL` theo từng `file_id`:

```powershell
python scripts/x10/x10.py verify D:\x10_local\redacted
```

Nếu muốn buộc `FAIL` cả khi còn ảnh nhúng:

```powershell
python scripts/x10/x10.py verify D:\x10_local\redacted --fail-on-images
```

### 3.4. `dedup` — Dò trùng chính xác và gần giống
Chuẩn hóa văn bản (chữ thường, bỏ dấu câu, gộp khoảng trắng), tính SHA-256 chuẩn hóa và độ tương đồng Jaccard theo chuỗi 5 từ (`k=5`); in các cặp đạt từ `0.8` trở lên kèm `dup_group`:

```powershell
python scripts/x10/x10.py dedup D:\x10_local\redacted
```

So sánh tập mới với một thư mục tham chiếu khác (ví dụ tập đã thu thập trước đó):

```powershell
python scripts/x10/x10.py dedup D:\x10_local\redacted --against D:\x10_local\existing_redacted
```

### 3.5. `register` — Tính SHA-256 và ghi/cập nhật CSV bàn giao

Dùng CSV riêng ngoài repo cho công cụ, ví dụ `x10_receipt.csv`. N2 đối chiếu với `docs/x10/manifest.csv` qua `candidate_id`. Đối chiếu `sha256_original` với `sha256` ở hàng nguồn khi bản dùng để che là bản gốc của nguồn. Với từng đơn vị đã tách, đối chiếu mã `unit_id` và `candidate_id` trong `contract_unit_review_queue.csv` và dùng hash bản đã che để ghi `derivative_sha256` sau khi kiểm. Mỗi cặp bản gốc và bản đã che chiếm một dòng. Dùng cùng `--unit-id` ở cả hai bước cho phiếu cấp đơn vị. Phiếu cũ cấp nguồn được đọc với `unit_id` trống. Tách phiếu hoặc đối chiếu và chuyển dòng cấp nguồn sang đúng đơn vị trước khi ghi các dòng cấp đơn vị của cùng nguồn.

Bước 1 — Người che (`reporter`) đăng ký sau khi che xong:

```powershell
python scripts/x10/x10.py register D:\x10_local\x10_receipt.csv D:\x10_local\raw\src001.docx --candidate-id SRC-001 --unit-id UNIT-001 --redacted D:\x10_local\redacted\src001.docx --url "https://example.org/mau" --doc-type "mẫu công khai" --rights-status PUBLIC_NO_LICENSE --rights-evidence "Công khai không ghi hạn chế" --contains-pii yes --deid-status REDACTED_BY_EDITOR --reporter "Sang"
```

Bước 2 — Người thứ hai (`verifier`, **khác người che**) cập nhật sau khi `verify` đạt `PASS`:

```powershell
python scripts/x10/x10.py register D:\x10_local\x10_receipt.csv D:\x10_local\raw\src001.docx --candidate-id SRC-001 --unit-id UNIT-001 --redacted D:\x10_local\redacted\src001.docx --deid-status VERIFIED_BY_SECOND_REVIEWER --verifier "Minh" --dedup-status CLEAR
```

### 3.6. `check` — Kiểm tra hợp lệ manifest trước khi bàn giao N2
Chỉ ghi `CLEAR` sau khi kiểm kết quả dò trùng cục bộ và để trống `dup_group`. Nguồn trùng hoặc chưa kiểm giữ `DUPLICATE` hoặc `NOT_CHECKED`. Khi hash một bản thay đổi, công cụ xóa trạng thái kiểm của bản cũ trước khi ghi nhận kết quả mới.

Kiểm tra đủ cột, enum hợp lệ (`rights_status`, `deid_status`), định dạng SHA-256, quy tắc người che khác người kiểm (`reporter != verifier`) và phân loại trạng thái `READY` / `NOT_READY` / `ERROR`:

```powershell
python scripts/x10/x10.py check D:\x10_local\x10_receipt.csv
```

Với `GRANTED_WRITTEN` hoặc `PUBLISHED_FOR_REUSE`, điền `rights_evidence` để người duyệt tra hồ sơ quyền. Khi bàn giao, dùng lệnh sau để yêu cầu ít nhất một dòng dữ liệu và tất cả các dòng đều `READY`:

```powershell
python scripts/x10/x10.py check D:\x10_local\x10_receipt.csv --require-all-ready
```

---

## 4. Giới hạn đã biết

- **PDF bản quét (không có lớp chữ):** `redact` không thể tự che PII nằm trong ảnh quét; công cụ sẽ in cảnh báo và `verify` sẽ báo `FAIL (meta:no_text_layer)`. Cần OCR hoặc che ảnh thủ công.
- **Tên người, tên công ty, địa chỉ tự do:** Công cụ chỉ gắn cờ cảnh báo phần sau các nhãn phổ biến (`Ông`, `Bà`, `Họ và tên`, `Địa chỉ`, `Người lao động:`, `Người sử dụng lao động:`) và **không** tự suy đoán mọi tên riêng rải rác trong thân hợp đồng. Người che cần liệt kê rõ trong tệp `--names`.
- **Ảnh nhúng (chữ ký, con dấu, logo):** Mặc định `redact` chỉ xóa ảnh khi có `--drop-images`; nếu giữ ảnh, `verify` sẽ hiện cảnh báo `WARN: images:N` để người kiểm thứ hai rà mắt thủ công (hoặc dùng `--fail-on-images`).
- **Hợp đồng bảng biểu / bố cục PDF phức tạp:** Nếu chuỗi PII trong PDF bị chia nhỏ bất thường theo cột hẹp hoặc mã hóa font lỗi, cần luôn chạy `verify` và kiểm tra trực quan file sau khi che.
