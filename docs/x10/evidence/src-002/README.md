# SRC-002: kết quả thử che dữ liệu giả

Dùng các trường từ Phụ lục II của Thông tư 05/2023/TT-BNV để dựng một PDF có lớp chữ. Bản ký số gốc là bản scan. Kết quả dưới đây dùng để đánh giá công cụ trên bản thử tổng hợp. [Nguồn mẫu chính thức](https://vanban.chinhphu.vn/?docid=207916&pageid=27160)

- Công cụ X‑10 chạy ở commit `5d365bb`. Luồng `scan → redact → verify` hoàn tất.
- Che đúng **11/11** trường cần che, sót **0**, che nhầm **0**. `verify --fail-on-images` đạt và lần quét lại không phát hiện trường còn sót.
- Giữ nguyên **7/7** trường: chức danh, thời hạn, ngày bắt đầu, ngày kết thúc, lương, phụ cấp và giờ làm.
- Phiếu X‑10 vẫn **NOT_READY**. Trạng thái che là `REDACTED_BY_EDITOR`, chưa có người kiểm thứ hai, dò trùng là `NOT_CHECKED`.

[Bản PDF đã che](SRC002_DA_CHE.pdf) · [Phiếu SHA‑256](PHIEU_SHA256.csv) · [Đối chiếu từng trường](DOI_CHIEU_TUNG_TRUONG.csv) · [Phiếu X‑10](PHIEU_X10.csv)

Sang có thể kiểm SHA‑256 của PDF đã che, chạy lại `verify`, rồi đối chiếu 7 trường giữ nguyên với bảng. Hai dòng `work/...` trong phiếu SHA‑256 là mốc của tệp nguồn và bản điền giả lưu cục bộ. Để kiểm độc lập đầy đủ cả 11 trường đã che, cần dùng đúng bản điền giả theo SHA đó để so trước và sau.

C5 chưa đo.
