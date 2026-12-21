# NHÓM 6 · Bộ đối chiếu ngoại tuyến

Thư mục này chỉ dùng lúc đánh giá. Không đưa vào frontend, backend, prompt, chỉ mục hay báo cáo phát hành. Dùng Python có sẵn trong môi trường dự án, thêm backend và thư mục gốc checkout vào PYTHONPATH. Đứng ở gốc checkout cần đo. Gọi script bằng đường dẫn đầy đủ nếu bộ đo và mã sản phẩm ở hai checkout. Không dùng tập kín.

## Các phép kiểm

- `python evaluation/nhom6/graph_delivery.py DELIVERY.json METRICS.json` đọc trực tiếp bảng hạng và danh sách Graph OFF/ON của MS-C. Dùng tệp tổng hợp số đo đã khóa theo báo cáo 20/12. Chỉ xuất số đếm theo từng nhóm. Bộ kiểm từ chối thiếu ca, lặp khóa, sai thứ tự chi tiết, danh sách không đủ 8 ID phân biệt hoặc hạng không khớp đích. Không ghi dữ liệu nhận được vào repo. `already_lower_off` đếm trong các lượt tụt ON có hạng V3 OFF thấp hơn V2 OFF. `worse_after_graph_v3` đếm trong cùng các lượt đó khi V3 ON thấp hơn V3 OFF. Hai số có thể giao nhau. Không dùng hai số này để kết luận tác động Graph trên toàn tập.

- `probe.py SPEC CORPUS PREFIX` nhận thư mục tham chiếu đã giải nén, thư mục luật và tiền tố tệp mới. Chạy pipeline trong tiến trình với phân loại giả bằng từ khóa, Risk trả rỗng có chủ đích. Dùng thuật toán B09 độc lập, hai vị trí dự phòng, Graph bật, K=8. Không bật encoder, không mô phỏng được thứ hạng của ProtectedRetriever có embedding. Ngày cố định 20/12/2026. Chấp nhận khoảng hở chỉ gồm khoảng trắng cho chẩn đoán và báo số ký tự. Không dùng để công nhận nghiệm thu.
- `controls.py SPEC CORPUS FONT OUT.json` dùng font có tiếng Việt để tạo PDF chữ. Yêu cầu PyMuPDF. Kiểm tách, ngữ cảnh và xuất Word không thẻ. Thử riêng bộ kiểm chứng bằng nhận định cũ cùng hai ngày giống nhau và khác nhau. Phải dùng nhánh đã có bản sửa.
- `challenge.py SPEC CORPUS CONTROLS.json OUT.json` lấy thẻ ở 7.5, 4.3, 4.4 từ ma trận cho **provider giả**. Đầu vào Risk được cố ý biết trước. Kết quả chỉ kiểm biến đổi, lọc nguồn, mức, vai và Word.
- `privacy.py SPEC OUT.json` kiểm địa chỉ trên 043 và trong thân biến thể ở cả hai bước gửi dữ liệu cho provider giả. Không xuất payload.
- `delta1.py` tạo đề xuất schema v2 trong bộ nhớ. Không duyệt thay đổi BRD/SRS, không tạo nội dung, không nối API.
- Chạy pytest từ checkout cần đo với `-c pyproject.toml` để tránh import backend từ checkout khác. Chỉ đặt N6_SPEC khi kiểm bộ tích hợp có bản vá. test_private và test_batch đòi v1 phủ liên tục. Trên main gốc test_private đã bắt khoảng hở.

## Khi có kết quả thật được phép

Chạy `batch.py SPEC CORPUS RUNS`. Không có đường gọi model. RUNS/protocol.json chứa mode (SYNTHETIC, REPLAY, LIVE_DEV hoặc LIVE_DEMO), analysis_date, manifest_sha256 và version_pins đủ 11 trường được chốt độc lập trước khi chạy. Bốn thư mục 042_EMPLOYEE, 042_EMPLOYER, 043_EMPLOYEE, 043_EMPLOYER mỗi thư mục chứa result.json và receipt.json với case (chuỗi 042 hoặc 043), mode, analysis_date, role, session_id, source_sha256, result_sha256 và contexts. contexts là đối tượng có khóa ID khoản, mỗi giá trị là ánh xạ ID liên quan sang loại liên kết thật đã gửi. Không chép dữ liệu trả về để suy ra kỳ vọng. Tên tệp không quyết định nội dung.

Lưu riêng bằng chứng provider, quyền dữ liệu, chi phí, kiểm PII, báo cáo, lịch sử xóa và phiên bản. Mode do bên chạy khai báo, công cụ không chứng thực loại provider. Kết quả in ra chỉ có sai khác cấu trúc và ID, không phê duyệt giải thích, quyền nguồn, căn cứ pháp lý hay chất lượng. So ngữ nghĩa từng hàng dù diff rỗng. Đối chiếu Điều 104 chấp nhận một trong hai khoản cho kiểm tra hiện diện vì bản quay chỉ nêu cấp điều. Kiểm nội dung cụ thể độc lập. Với khoản 6.2 cần cả nhóm điều kiện và nhóm ngoại lệ. NO_CARD là không có thẻ, khác thẻ thiếu căn cứ. Cột source_groups dùng OR trong nhóm và AND giữa các nhóm. Đừng cộng kết quả mô phỏng vào M1–M10.
