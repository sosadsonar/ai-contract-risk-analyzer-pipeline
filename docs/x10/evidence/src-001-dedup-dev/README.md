# X‑10 — SRC‑001 và so trùng sơ bộ trên bộ tham chiếu Dev công khai

SRC‑001 là mẫu trống 01/PLV, trang 115–118 của PDF nguồn, điền hoàn toàn giả để kiểm công cụ. N2 rà 21 trường trên cả hai bản. C5 chưa đo.

| Dạng dữ liệu | Che đúng | Bỏ sót | Che nhầm | Giữ nguyên |
| --- | ---: | ---: | ---: | ---: |
| Lớp chữ | 12/12 | 0 | 0 | 9/9 |
| Ảnh scan | 12/12 | 0 | 0 | 9/9 |

Chín trường giữ nguyên gồm thời hạn, ngày bắt đầu, công việc, mức lương, phụ cấp, giờ làm, ngày nghỉ hằng tuần, trang bị bảo hộ và ngày hiệu lực. [Bảng 21 trường](SRC001_DOI_CHIEU_21_TRUONG.csv) · [Biên nhận SHA-256, kỹ thuật và trạng thái](BIEN_NHAN_SRC001.json)

- **Lớp chữ:** X-10 thay giá trị và verify PASS kèm cảnh báo ảnh nền. Ảnh nền được xác minh khớp ảnh của mẫu trắng. So trước–sau ngoài vùng che không đổi pixel.
- **Ảnh scan:** lệnh che mặc định X‑10 thay 0 trường. Bản Dev che trực tiếp theo vùng và tạo lại raster. Từng vùng qua OCR và rà bằng mắt; không còn ảnh gốc có dữ liệu giả trong các trang đã che. So trước–sau ngoài vùng che không đổi pixel. X‑10 strict verify vẫn FAIL do tài liệu chứa ảnh và không có lớp chữ.

## Dò trùng sơ bộ

X‑10 dùng Jaccard 5 từ, ngưỡng 0,80. REF01 là mẫu HĐLĐ lịch sử theo Thông tư 21/2003/TT-BLĐTBXH. REF02 là mẫu hợp đồng làm việc viên chức theo Nghị định 115/2020/NĐ-CP, dùng để đối chứng khác loại.

| Mẫu | REF01 | REF02 |
| --- | ---: | ---: |
| SRC‑001 | 0,0346 | 0,0100 |
| SRC‑002, đầy đủ mẫu chuyên môn nghiệp vụ | 0,0138 | 0,0091 |
| SRC‑002‑SYN‑01, phiếu một trang đã che | 0,0013 | 0,0000 |

Sáu cặp đều dưới ngưỡng. Phép kiểm bản sao chính xác báo 1,0000. Kết quả giới hạn ở hai mẫu công khai này, ngoài D1/T1/T2. Phiếu intake #44 giữ trạng thái cũ. SRC‑001 chưa có người kiểm thứ hai, chưa nhận vào tập mẫu thật. [Kết quả từng cặp](KET_QUA_SO_TRUNG_X10.csv) · [Link nguồn và SHA-256](MANIFEST_NGUON_VA_SHA256.csv)

Gói trên Git chỉ có biên nhận và bảng đối chiếu. Bản điền giả và các PDF kiểm thử nằm trong hồ sơ Dev cục bộ.
