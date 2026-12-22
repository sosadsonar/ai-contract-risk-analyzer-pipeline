# NHÓM 6 · Rà soát hợp đồng lao động
## Phần N2 · Lời thoại khoảng 45 giây

“Để kiểm tra hệ thống, nhóm em dùng 18 hợp đồng tổng hợp và phân tích mỗi hợp đồng từ hai phía. Trong 252 lượt đánh giá, 210 lượt có rủi ro và 42 lượt là đối chứng. Nhóm em giữ nguyên mô hình Gemini và kết quả phân loại điều khoản, sau đó thay cấu hình truy xuất căn cứ. Số lượt tìm được mã tham chiếu trong tám kết quả đầu tăng từ 98 lên 166 trên 210. Điểm Macro-F1 nhận diện rủi ro của cấu hình mới đạt 90,16%. Khi yêu cầu cảnh báo phải kèm trích dẫn và được hệ thống đánh dấu đủ căn cứ, điểm đạt 72,43%. Đây là kết quả trên bộ phát triển. Nhóm em vẫn cần kiểm tra xem từng căn cứ có thực sự giải thích được cảnh báo hay không.”

## Bảng cho slide

| Chỉ số | D của Tú | 376 mới | Chênh lệch điểm % |
|---|---:|---:|---:|
| Tìm đúng mã trong Top 8 | 46,67% | 79,05% | +32,38 |
| Macro-F1 nhận diện | 85,03% | 90,16% | +5,13 |
| Macro-F1 có căn cứ | 50,28% | 72,43% | +22,15 |

Thẻ không có nguồn chiếm 78/176 ở D và 43/187 ở 376. Số thẻ khác số nhãn do một thẻ có thể mang nhiều nhãn.

## Câu hỏi dễ gặp

**Vì sao phải đo hai điểm?** Một cảnh báo có thể nhận diện đúng loại rủi ro nhưng dẫn sai nguồn. Điểm thứ hai yêu cầu đúng nhãn, có trích dẫn và trạng thái SUPPORTED. Nó vẫn chưa đo được độ đúng pháp lý của từng lời giải.

**So sánh công bằng thế nào?** Hai cấu hình cùng Gemini 3.5 Flash-Lite, nhiệt độ 0, cùng 18 DOCX, 36 phiên, cache B, bộ chấm, prompt và mã nguồn. D dùng 192 mục ở lượt đầu và 372 ở lượt bổ sung. Bản mới dùng 376 ở cả hai bước. Kết quả phản ánh cả cấu hình truy xuất. Riêng thay đổi trọng số trên cùng 376 nâng Top 8 từ 158 lên 166. Chưa cô lập tác động riêng của trọng số lên Risk F1.

**Có đánh đổi gì?** Với nhận diện, bản mới khắc phục 21 lượt bỏ sót cũ và có 9 lượt bỏ sót mới. Số báo nhầm cũ được khắc phục là 13, phát sinh 3 báo nhầm mới.

**Có dùng được cho mọi hợp đồng chưa?** Đây là dữ liệu tổng hợp đã dùng để phát triển, hai vai dùng chung văn bản. Cần đánh giá trên hợp đồng chưa thấy và rà soát chuyên môn trước khi kết luận rộng hơn. Hệ thống hỗ trợ người đọc quyết định nội dung cần hỏi hoặc sửa.

## Điểm cần nói rõ khi bảo vệ

| Vai | Nhận diện D → 376 | Có căn cứ D → 376 |
|---|---:|---:|
| Người lao động | 89,95% → 92,27% | 53,50% → 72,86% |
| Người sử dụng lao động | 78,55% → 87,51% | 45,83% → 71,93% |

- Đúng nhãn và có ít nhất một mã trích khớp tham chiếu tăng từ 80 lên 131 thẻ. Còn 10 thẻ đúng nhãn có nguồn khác mã, cần đọc từng căn cứ trước khi kết luận.
- F1 nhận diện nhóm căn cứ và báo trước khi đơn phương chấm dứt hợp đồng giảm từ 66,67% xuống 46,15%. Không nói mọi nhãn đều tăng. F1 có căn cứ giảm ở BHXH và thanh toán khi chấm dứt.
- Trên cấu hình mới, 12 phiên hoàn tất có gọi bổ sung, không thêm thẻ có nguồn. Không quy mức tăng cho riêng bước này. Mười lượt HTTP 503 đã được thử lại. Thời gian benchmark có dùng cache và có chờ thử lại nên không đại diện độ trễ người dùng.
