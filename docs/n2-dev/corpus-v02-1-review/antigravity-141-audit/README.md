# Thẩm định N2 · Corpus Dev 141 mục · 06/12/2026

**Đề xuất giữ 47/73 mục cho vòng review Dev, trong đó 38 mục có điều kiện. HOLD 26 mục theo mapping đang giao.** Cả 73 mục khớp văn bản nguồn sau chuẩn hóa. Dự thảo nguyên gói vẫn HOLD cho tích hợp cho đến khi sửa các mapping và chạy lại trên đúng cấu hình. C5 vẫn chưa đo.

| Nhóm | Mục mới | Giữ | Giữ có điều kiện | HOLD |
| --- | ---: | ---: | ---: | ---: |
| Thử việc | 9 | 2 | 5 | 2 |
| Tiền lương | 22 | 7 | 6 | 9 |
| Chấm dứt và trợ cấp | 42 | 0 | 27 | 15 |
| Tổng | 73 | 9 | 38 | 26 |

## Đã đối chiếu

- Hai PDF Công báo được đối chiếu độc lập từ bản lưu có SHA-256 ghim, theo số điều và phạm vi trang từng mục. So khớp chuỗi chữ và số sau NFC, bỏ khác biệt bố cục PDF, khoảng trắng, dấu câu và hoa/thường. Đối chiếu thêm trang Công báo công bố nguồn. Kết quả này xác minh văn bản và vị trí, không phải kiểm chứng mật mã chữ ký của PDF.
- Kiểm 16/16 tệp gói Antigravity, checksum corpus và đủ 141 ID. 68 dòng và 10 cạnh nền giống sau chuẩn hóa xuống dòng LF. ZIP chứa CRLF nên nhận định “byte identical” trong BASE68_DIFF.json cần sửa lại. Trọng số cũ khớp theo cặp nhãn và citation. Bảng delta khai đúng 87 cặp mới, 17 cạnh mới có đủ hai đầu mút.
- Theo hai nguồn chính thức, 73 đoạn thuộc Luật 45/2019/QH14, có hiệu lực từ 01/01/2021. So đúng 73 đoạn giữa bản gốc và văn bản hợp nhất 18/VBHN-VPQH dùng để rà tại 06/12/2026. 52/2026/QH16 bắt đầu có hiệu lực 01/03/2027. Khi áp Điều 98 cho ngày lễ thì lịch nghỉ áp dụng cần chọn theo thời điểm, gồm thay đổi Điều 112 khi có hiệu lực. [Bộ luật Lao động gốc](https://vanban.chinhphu.vn/?docid=198540&lang=vi&pageid=27160) · [Văn bản hợp nhất 18/VBHN-VPQH](https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-18-vbhn-vpqh-468971.htm) · [Luật 52/2026/QH16](https://bcy.gov.vn/?p_steering=221140&pageid=27218)
- Bảng 87 mapping ghi 9 giữ, 47 giữ có điều kiện và 31 HOLD. Quyết định cấp mục là HOLD nếu còn ít nhất một mapping HOLD. Mục có một mapping tốt vẫn có thể tách dùng sau khi xử lý mapping vướng. Giữ có điều kiện nghĩa là dùng trong giới hạn ghi ở từng dòng và báo HOLD nếu thiếu dữ kiện để áp dụng.
- 17 cạnh được đề xuất 11 giữ, 4 giữ có điều kiện và 2 HOLD. Hai cạnh HOLD từ Điều 102.1 đi thẳng tới Điều 129.1/2 là cách mở rộng từ dẫn chiếu cấp điều. Cần kiểm đúng loại thiệt hại trước khi dùng để sinh kết luận.
- 6 điểm/khoản Antigravity đã hoãn nằm ngoài mẫu số 73. Giữ trạng thái cũ cho Điều 35.1.d, 36.2.d, 46.4, 47.4, 96.3, 98.4. Đối chiếu văn bản hướng dẫn khi có ca tương ứng. [Nghị định 145/2020/NĐ-CP](https://vanban.chinhphu.vn/?classid=1&docid=201967&pageid=27160)

## Việc cần có bằng chứng trước tích hợp

1. **N2 làm được độc lập.** Siết lại mapping trực tiếp của câu dẫn, tách ánh xạ bổ trợ của Điều 27, 98, 101, 102, 46–48. Viết điều kiện bằng bên thực hiện, loại hợp đồng và sự kiện. Đối chiếu khoản/nghị định dẫn chiếu còn thiếu ở từng dòng. Xác nhận phân vai diễn giải hai phía, vì `role_scope` nằm trong CSV còn YAML runtime chỉ chứa nhãn Clause, citation và trọng số.
2. **N2 kiểm lại oracle Dev trước khi chạy Risk.** PROP-C1-POS-01 đang gộp quá hạn 60 ngày với thử lần hai, cần chấm riêng và ghim cả Điều 25.2 lẫn câu dẫn Điều 25. PROP-C2-POS-01 đang gộp chậm trả vì dòng tiền và lương làm thêm ngày nghỉ tuần, nên có cả ca đơn nghĩa và ca nhiều nghĩa vụ. PROP-C3-NEG-01 cần thêm đối chứng khi báo trước được miễn và kiểm nhãn giữ giấy tờ/BHXH nếu câu chỉ nói hoàn trả hoặc xác nhận khi nghỉ. 8 ca bàn giao là ca đề xuất. Biên nhận 14/14 retrieval, 6/6 hiệu lực và 8/8 top-8 là số liệu do Antigravity bàn giao. Intake ghi Graph tắt, 0 lượt Risk model. Lượt sau phải ghim cấu hình chung, chạy hai vai và chấm nghĩa giải thích lẫn citation, đồng thời kiểm luật lạc đề ở đối chứng.
3. **X-10 tách khỏi review pháp lý 73 mục.** Hồ sơ có đề xuất một biểu mẫu công chức trống theo TT 16/2025/TT-BNV. Đề xuất này chưa được chấm trong vòng audit corpus và không thay đổi số mẫu đã tiếp nhận.

## Gói Codex Risk Dev

Kiểm 53/53 tệp theo manifest và hai SHA fixture, đối chiếu 24 lượt trong SCORE_AB.csv với SUMMARY_AB.json. Giữ 10 HOLD theo oracle của bộ mới. Phép C là replay đầu ra B.

| Cấu hình | PASS | FAIL nội dung | Lỗi thực thi | HOLD |
| --- | ---: | ---: | ---: | ---: |
| A | 1 | 9 | 4 | 10 |
| B Fix01 | 0 | 14 | 0 | 10 |
| C replay bản vá | 1 | 13 | 0 | 10 |

Trong 10 lượt ghép cặp có đầu ra hợp lệ, A đạt 1/10 và B đạt 0/10. Hai sửa cục bộ cung cấp ca tái hiện cho câu BHXH có phủ định và câu về riêng tư có vế đối lập. Lỗi bỏ mất cảnh báo đặt cọc khi cùng đoạn có BHXH vẫn mở. API smoke trả 201/200 với provider giả, xác nhận upload và hoàn tất, 0 lần gọi guard. Có thể dùng fixture và finding cho hồi quy Dev. Bản vá guard cần sửa trước tích hợp. Đợt rà này kiểm biên nhận và tính toàn vẹn gói, chưa chạy lại model/API.

## Tệp đối chiếu

- RA_73_PROVISION.csv ghi quyết định từng mục, trang hai nguồn, thời điểm và lý do.
- RA_87_MAPPING.csv ghi quyết định theo cặp nhãn Clause–citation và điều kiện cần giữ.
- RA_17_CANH.csv ghi đánh giá từng cạnh.
- BIEN_NHAN.json ghi SHA và tổng kiểm. verify.py là script tái lập đối chiếu trên các ZIP gốc và corpus Dev 68 cục bộ.
