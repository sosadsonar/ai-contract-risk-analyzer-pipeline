# NHÓM 6 · Bàn giao sản phẩm ngày 21/12/2026

Nhánh `n6/product-integration-20261221` để nhóm xem xét. Mốc nền `f98caa6`. Đã gom trạng thái mã tại `261c131` ở máy tích hợp thành một bản chung. Không cần áp thêm patch giao diện. Nhóm chưa chốt phát hành.

## Việc còn lại theo phân công

| Người | Đã đưa lên nhánh | P0 cần xử lý hoặc xác nhận | P1 tiếp theo |
|---|---|---|---|
| N1 · Clause AI | Tách số khoản lặp, kiểm tiêu đề và ngữ cảnh của điều khoản liên quan | Kiểm điều khoản ghép, thời hạn ngắn và dẫn chiếu qua nhiều khoản trên cấu hình chung | Chốt phiên bản phân đoạn, số đo M1/M7 và giới hạn nhận dạng |
| N2 · Dữ liệu và truy xuất | Kiểm phiên bản nguồn, thời gian được dùng, phụ lục vùng lương và công cụ nhận hạng Dev | Cần Tú gửi hạng ghép cặp V2/V3. Cần người duyệt dữ liệu, pháp lý và quyền dùng xác nhận bộ nguồn | Rà các địa bàn chưa chắc chắn, khoản 5 Điều 177 và dẫn chiếu thiếu trước khi mở rộng |
| N3 · Risk AI và dữ liệu cá nhân | Che tên, địa chỉ, hộ chiếu và mã nhân viên theo cột. Kiểm lại câu thử việc có tiêu đề, đặt cọc và sửa thời hạn qua phụ lục | Kiểm mới bằng mô hình thật ở hai vai với bảng định danh, tỷ lệ lương thử việc và ngoại lệ. Kiểm riêng cảnh báo sai, bỏ sót và lọt thông tin | Mở rộng biến thể diễn đạt, rà căn cứ và theo dõi M2/M6 trên bộ được phép |
| N4 · Hệ thống | Khôi phục phiên khi mất phản hồi, chặn chỉ mục lỗi lúc khởi động cấu hình local có truy xuất bảo vệ, kiểm ngày mỗi phiên | Chốt provider, model, hạn mức và cấu hình máy nghiệm thu. Kiểm lại toàn luồng trên một commit và corpus đã duyệt | Kiểm đồng thời, mất kết nối, hiệu năng và khôi phục sau khởi động lại |
| N5 · Giao diện và Word | Giao diện di động, giữ phiên khi đổi vai, giải thích, nguồn, đề xuất và xuất Word. Sửa Enter gọi nhầm thao tác xóa | Đối chiếu giao diện và Word sau đợt sửa mới, kiểm đúng phiên và vai. Nhóm cần chốt thay đổi Δ1 trong BRD/SRS | Kiểm bố cục báo cáo nhiều trang, khả năng tiếp cận và tài liệu người dùng |

Phân công tham chiếu [PROGRESS.md](PROGRESS.md). Nhóm đã quay video. Mục tiêu còn lại là hoàn thiện và nghiệm thu sản phẩm.

## Phần cần phối hợp

- Tú giữ các báo cáo gốc ở máy được phép. Chỉ chuyển nội bộ bảng mã ca ẩn danh và hai hạng Graph ON theo thứ tự V2, V3 cho D1, D1_runtime, D2 và D2_runtime. Ngoài Top 8 dùng null. Không gửi hợp đồng, Gold hoặc khóa. [Công cụ trích](evaluation/nhom6/export_dev_pairs.py) đọc protected.json V2 và thư mục V3 CPU có manifest.json cùng batch_1.json, kèm metrics.json đã đối chiếu. Chỉ điền thêm hạng được báo thiếu từ log chủ sở hữu. Không suy ngược hạng từ bảng tổng. [Kiểm thứ hạng](evaluation/nhom6/rank_transitions.py) nhận cả bàn giao từng nhóm.
- Nhóm chốt [phạm vi Δ1](docs/decisions/N6_LOCAL_REVIEW_DELTA1.md). Kết quả v1 vẫn mặc định. Đề xuất và sao chép thuộc bản Dev với view=draft cho result và export. Không đưa lời khuyên vào giải thích.
- N4 dùng [hướng dẫn backend](backend/README.md). Dev hỗ trợ gửi lại cùng khóa khi mất phản hồi 201. Các hồ sơ demo/eval giữ mặc định cũ trừ khi bật UPLOAD_REPLAY_ENABLED với một worker. Biên nhận chỉ còn trong tiến trình. Sau khi khởi động lại hoặc tải lại trang, không bảo đảm khôi phục được.
- N2 và người duyệt xem [kết quả kiểm hai bộ luật nháp](docs/decisions/N6_SNAPSHOT_VALIDATION.json). Mỗi bộ có 498 mục. Bộ trước mốc có hạn cuối 28/02/2027. Bộ sau mốc 01/03/2027 chỉ dành cho nghiên cứu, theo [Luật 52/2026/QH16](https://vanban.chinhphu.vn/?docid=220665&orggroupid=1&pageid=27160). Bộ sau tái dùng 491 vector và tạo 7 vector mới. Cần kiểm địa bàn năm 2027. Bản ghi chỉ chứa số liệu và dấu băm. Kho luật, chỉ mục, tệp phụ lục, dữ liệu đánh giá và log nội bộ không nằm trong lần đẩy này.

## Bằng chứng và giới hạn

- Đợt 12 đã kiểm Ollama thật, DOCX, PDF, đổi vai và đối chiếu 10 báo cáo Word trên dữ liệu tổng hợp. Đây là bằng chứng của bản trước.
- Đợt 13 đã kiểm các ca thay đổi. Chromium với FastAPI dùng đầu ra thử nghiệm xác nhận 4 POST chỉ tạo 2 phiên sau khi làm mất 2 phản hồi 201. Kết thúc còn 0 phiên. Đã kiểm TypeScript, Vite thường và draft. Bảng DOCX mới đã qua trích xuất và che bốn trường định danh trước khi gửi mô hình.
- Có 5 kiểm thử cũ thất bại cả ở mốc nền tích hợp. Đã cập nhật riêng các kỳ vọng về nguồn, số điều suy diễn và liên kết chéo theo quy tắc hiện hành, thêm đối chứng âm và dương. Nhóm kiểm liên quan đạt 22/22.
- Tạm dừng trước lượt Ollama thật cho thay đổi đợt 13. Chưa có kết luận toàn bộ CI, dữ liệu phát hành hoặc nghiệm thu cuối. Không đưa kết quả Dev vào điểm chính thức.
