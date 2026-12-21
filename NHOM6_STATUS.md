# NHÓM 6 · Bàn giao sản phẩm ngày 21/12/2026

Nhánh `n6/product-integration-20261221` để nhóm xem xét. Mốc nền `f98caa6`. Đã gom trạng thái mã tại `261c131` ở máy tích hợp thành một bản chung. Không cần áp thêm patch giao diện. Nhóm chưa chốt phát hành.

## Đợt 15 · nhánh review/n6-product-followup14

Nhánh chứa bản Admin 7f816ef. Đợt này bắt đầu ở 9387607 sau [CI 50724688373](https://github.com/sosadsonar/ai-contract-risk-analyzer-pipeline/actions/runs/50724688373) lỗi ba ca. Đã sửa thông báo xóa phiên, nhận diện tên ngân hàng và ảnh chụp phiên bản MS-3. Giữ bằng chứng cũ. Tra CI theo đúng SHA mới trước khi tích hợp.

- N1/N4 · Kiểm hai trích đoạn thời hạn và thử việc. Khi thời hạn mâu thuẫn, giữ trạng thái thận trọng. Bổ sung điều kiện về ngày nghỉ, phí chuyển tiền, lương và trách nhiệm bàn giao. Không thay đổi thuật toán xếp hạng.
- N3 · PII 0.13 xử lý định danh xuống dòng và mã số doanh nghiệp. P1 tổng hợp, seed 2026, che 394/394 trường nhạy cảm cao, 350/350 trường thông thường, 175/175 trường nhiễu và giữ 100/100 đối chứng. Chưa kết luận trên hợp đồng thật.
- N2 · Chặn việc làm mất giới hạn thời gian và cờ nghiên cứu khi ghép dữ liệu. Giữ bộ 498 mục cho Dev. Bản nghiên cứu thêm 34 mục thuộc 14 điều, tái dùng 498 vector, chưa duyệt hiệu lực hoặc đánh giá xếp hạng. Chưa đưa bản 532 mục lên máy chủ.
- N1–N5 · Dev dùng Ollama Qwen3.5 4B. Hai biến thể hợp đồng mới 21 ngày và 21 tháng qua cả hai vai, 20 lượt gọi mới. Kiểm API, báo cáo Word và xóa phiên. Không thay giao diện.
- 042/043 hai vai và một đối chứng đổi ngày trả lương dùng 247 lượt gọi mới trước sửa. Sau sửa dùng lại 246 phản hồi trùng nội dung yêu cầu và gọi mới 1 lần. Bốn phiên chính khớp 24/24 dòng về có hoặc vắng thẻ, nhãn, mức và loại căn cứ. Có 23 đề xuất, không thừa thẻ. Khớp chính xác cả mã nguồn 22/24 dòng. Hai vai ở 042 mục 7.5 dẫn khoản 1 Điều 104, đặc tả ghi cả Điều 104. Giữ nguyên tiêu chí chấm. Đối chứng còn 5 thẻ.
- Chốt tiếp theo cần duyệt sai khác nguồn, Δ1, snapshot luật và cấu hình máy. Chạy độc lập trên một bản chốt, tắt tái sử dụng phản hồi. Đo FN/FP, D1/D2 và đánh giá thủ công theo kế hoạch có phân quyền. Kết quả nhiều mốc ở trên chưa đủ duyệt phát hành.

## Đợt kiểm tiếp theo từ 7f816ef

Bản Admin đi đúng hướng của đặc tả, tách kết quả thử, nguồn dữ liệu và giới hạn. Phần nghiệm thu Ollama còn thiếu đã được kiểm tiếp. Gói 12 có 211/212 tệp khớp checksum khi đọc lại, riêng START_NHOM6.cmd khác dấu băm. Giữ gói cũ để truy vết.

- Sửa mất thẻ bất lợi ở vai người lao động khi tỷ lệ lương thử việc trên sàn nhưng dưới mức hưởng đủ. Chỉ dùng tỷ lệ được trích từ hợp đồng. Hợp đồng ngắn hạn và điều kiện thử việc khác đi theo luồng kiểm tra ngữ cảnh.
- Phân biệt hướng dẫn nhận việc với khai báo ngày tuyển dụng cũ. Ngày cũ ghép trong đoạn lương không được bỏ qua trạng thái xem xét tại bước xác minh căn cứ. Truy vấn đặt cọc đơn nghĩa trong Dev không phụ thuộc số tiền. Giữ nguyên bộ xếp hạng và phân loại.
- Giữ đề xuất thương lượng dưới tiêu đề trung tính, gồm tỷ lệ thập phân. Giao diện không đổi. PDF mới qua Chrome 390 × 844, mở căn cứ, sao chép, Word và kết thúc.
- 146 ca kiểm tra chọn lọc đạt. Chưa phải toàn bộ CI. Ollama thật kiểm hai vai trên bảng định danh với 92%/72%, hợp đồng mới 91% cùng đặt cọc và PDF lương. Có dùng phản hồi lưu theo digest ở lượt sửa. Không suy ra mức che mọi PII.
- [Snapshot 14](docs/decisions/N6_SNAPSHOT_VALIDATION_14.json) giữ 498 mục, 484 mục trong cửa sổ hiệu lực khai báo tại 21/12/2026. Câu cũ khoản 4 Điều 53 đóng ngày 30/06/2026 theo [NQ 66.18, PL I.4 C.II](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/5/66.18-3.pdf#page=15) và [Điều 7](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/5/66.18-nqcp-1.signed.pdf#page=4). Runtime từ chối snapshot còn khai báo câu cũ này hiện hành. Chưa nạp căn cứ thay thế, ca thuê lại lao động cần xem xét. Vẫn đọc được bản cũ ngoại tuyến.
- Trong dữ liệu thử, khoản 5 Điều 177 gắn lại tiêu đề điều, tạo một vector, giữ 497 vector nguyên byte. Trên 71 câu có nhãn cho trước, đích từ 70/71 lên 71/71 Top 8. Khoản 5 Điều 177 lên hạng 2, khoản 12 Điều 34 từ hạng 1 xuống hạng 2. Không dùng thay D1/D2 hoặc điểm chính thức.

Chờ hạng ghép cặp của Tú, duyệt Δ1, thẩm định nguồn và quyền dùng. Dữ liệu, chỉ mục, model và log giữ ngoài Git. Chưa đủ điều kiện phát hành.

## Việc còn lại theo phân công

| Người | Đã đưa lên nhánh | P0 cần xử lý hoặc xác nhận | P1 tiếp theo |
|---|---|---|---|
| N1 · Clause AI | Tách số khoản lặp, kiểm tiêu đề và ngữ cảnh của điều khoản liên quan | Kiểm điều khoản ghép, thời hạn ngắn và dẫn chiếu qua nhiều khoản trên cấu hình chung | Chốt phiên bản phân đoạn, số đo M1/M7 và giới hạn nhận dạng |
| N2 · Dữ liệu và truy xuất | Kiểm phiên bản nguồn, thời gian được dùng, phụ lục vùng lương và công cụ nhận hạng Dev | Đã đối chiếu hạng V2/V3. Cần kiểm các ca mất Top 5 từ bước trước Graph. Cần người duyệt dữ liệu, pháp lý và quyền dùng xác nhận bộ nguồn | Rà các địa bàn chưa chắc chắn, khoản 5 Điều 177 và dẫn chiếu thiếu trước khi mở rộng |
| N3 · Risk AI và dữ liệu cá nhân | Che tên, địa chỉ, hộ chiếu và mã nhân viên theo cột. Kiểm lại câu thử việc có tiêu đề, đặt cọc và sửa thời hạn qua phụ lục | Kiểm mới bằng mô hình thật ở hai vai với bảng định danh, tỷ lệ lương thử việc và ngoại lệ. Kiểm riêng cảnh báo sai, bỏ sót và lọt thông tin | Mở rộng biến thể diễn đạt, rà căn cứ và theo dõi M2/M6 trên bộ được phép |
| N4 · Hệ thống | Khôi phục phiên khi mất phản hồi, chặn chỉ mục lỗi lúc khởi động cấu hình local có truy xuất bảo vệ, kiểm ngày mỗi phiên | Chốt provider, model, hạn mức và cấu hình máy nghiệm thu. Kiểm lại toàn luồng trên một commit và corpus đã duyệt | Kiểm đồng thời, mất kết nối, hiệu năng và khôi phục sau khởi động lại |
| N5 · Giao diện và Word | Giao diện di động, giữ phiên khi đổi vai, giải thích, nguồn, đề xuất và xuất Word. Sửa Enter gọi nhầm thao tác xóa | Đối chiếu giao diện và Word sau đợt sửa mới, kiểm đúng phiên và vai. Nhóm cần chốt thay đổi Δ1 trong BRD/SRS | Kiểm bố cục báo cáo nhiều trang, khả năng tiếp cận và tài liệu người dùng |

Phân công tham chiếu [PROGRESS.md](PROGRESS.md). Nhóm đã quay video. Mục tiêu còn lại là hoàn thiện và nghiệm thu sản phẩm.

## Phần cần phối hợp

- Đã nhận đủ dữ liệu MS-C của Tú. [Bộ kiểm bàn giao](evaluation/nhom6/graph_delivery.py) đối chiếu bốn nhóm với báo cáo 20/12. 21 lượt tụt Graph ON đều có hạng thấp hơn khi so V3 OFF với V2 OFF, trong đó một lượt V3 ON giảm thêm hai hạng so với V3 OFF. Ba lượt rời Top 8 đã thiếu đích ở V3 OFF. Hạng ngoài 8 được coi là không quan sát được. Cần kiểm truy vấn, nhãn, các thành phần xếp hạng và tập ứng viên trước khi thay đổi Graph. Giữ danh sách ID và kết quả theo từng ca ở máy được phép. Đây là số đo V2/V3 có chung câu giữa bản chuẩn và runtime.
- Nhóm chốt [phạm vi Δ1](docs/decisions/N6_LOCAL_REVIEW_DELTA1.md). Kết quả v1 vẫn mặc định. Đề xuất và sao chép thuộc bản Dev với view=draft cho result và export. Không đưa lời khuyên vào giải thích.
- N4 dùng [hướng dẫn backend](backend/README.md). Dev hỗ trợ gửi lại cùng khóa khi mất phản hồi 201. Các hồ sơ demo/eval giữ mặc định cũ trừ khi bật UPLOAD_REPLAY_ENABLED với một worker. Biên nhận chỉ còn trong tiến trình. Sau khi khởi động lại hoặc tải lại trang, không bảo đảm khôi phục được.
- N2 và người duyệt xem [kết quả kiểm hai bộ luật nháp](docs/decisions/N6_SNAPSHOT_VALIDATION.json). Mỗi bộ có 498 mục. Bộ trước mốc có hạn cuối 28/02/2027. Bộ sau mốc 01/03/2027 chỉ dành cho nghiên cứu, theo [Luật 52/2026/QH16](https://vanban.chinhphu.vn/?docid=220665&orggroupid=1&pageid=27160). Bộ sau tái dùng 491 vector và tạo 7 vector mới. Cần kiểm địa bàn năm 2027. Bản ghi chỉ chứa số liệu và dấu băm. Kho luật, chỉ mục, tệp phụ lục, dữ liệu đánh giá và log nội bộ không nằm trong lần đẩy này.

## Bằng chứng và giới hạn

- Đợt 12 đã kiểm Ollama thật, DOCX, PDF, đổi vai và đối chiếu 10 báo cáo Word trên dữ liệu tổng hợp. Đây là bằng chứng của bản trước.
- Đợt 13 đã kiểm các ca thay đổi. Chromium với FastAPI dùng đầu ra thử nghiệm xác nhận 4 POST chỉ tạo 2 phiên sau khi làm mất 2 phản hồi 201. Kết thúc còn 0 phiên. Đã kiểm TypeScript, Vite thường và draft. Bảng DOCX mới đã qua trích xuất và che bốn trường định danh trước khi gửi mô hình.
- Có 5 kiểm thử cũ thất bại cả ở mốc nền tích hợp. Đã cập nhật riêng các kỳ vọng về nguồn, số điều suy diễn và liên kết chéo theo quy tắc hiện hành, thêm đối chứng âm và dương. Nhóm kiểm liên quan đạt 22/22.
- Tại mốc 13 còn chờ lượt Ollama thật, đã kiểm tiếp trong đợt 14. Chưa có kết luận toàn bộ CI, dữ liệu phát hành hoặc nghiệm thu cuối. Không đưa kết quả Dev vào điểm chính thức.
