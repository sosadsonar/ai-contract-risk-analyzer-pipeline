# NHÓM 6 · Giao diện và kiểm thử trên điện thoại

Đọc từ nhánh codex/n6-ui-mobile-0422d70. Nhánh này dựa trên main tại f98caa6. Chỉ giao diện được đồng bộ từ bản tích hợp của nhóm. Backend ở nhánh này chưa có đầy đủ thay đổi Dev. Không cần submodule dữ liệu, Ollama, khóa, dịch vụ trả phí hoặc hợp đồng thật để làm phần này.

## Ranh giới

- Codex điện thoại sở hữu frontend/src, frontend/scripts và bài kiểm thử giao diện mới. Đọc frontend/README.md, src/api/types.ts, src/lib/riskView.ts, src/lib/sessionFlow.ts và hai fixture công khai mà frontend đã nhập. Chỉ dùng API giả trong kiểm thử. Giữ nhãn, mức, giải thích và gợi ý lấy từ API.
- Personal sở hữu backend, schema, đánh giá, dữ liệu, tích hợp và đo model. Ghi các lỗi cần đổi API vào kết quả bàn giao. Không sửa backend, retrieval, corpus, quy trình CI, phiên bản gói hoặc hợp đồng API. Giữ phong cách hiện tại, tiếng Việt và phân biệt hai vai.
- Dùng nhánh riêng từ mốc được giao. Giữ nhánh gốc làm điểm đối chiếu. Không gửi dữ liệu, tạo PR, push hay merge. Chỉ sử dụng dữ liệu tổng hợp. Không dùng tệp thật làm fixture hay chụp màn hình.

## Công việc theo thứ tự

1. P0 · Bảo toàn phiên. Bổ sung kiểm thử cho hai lần bấm nhanh, kết thúc trong lúc tạo phiên hoặc đổi vai, phản hồi cũ về muộn, retry lỗi, mất mạng khi xóa, hết hạn giữa lúc xuất. Xác minh không lẫn hợp đồng, không xuất nhầm phiên, không thông báo đã xóa khi chưa xác nhận. Chỉ sửa lỗi tái hiện được.
2. P0 · Tính nhất quán kết quả. Thử xen kẽ v1, v2 và thiếu căn cứ, đổi vai khi đang lọc, nguồn trùng, mất liên kết, đoạn Unicode có dấu tổ hợp và emoji. Câu sửa, trích dẫn, sao chép và xuất phải gắn đúng phiên. V1 không có đề xuất. Với v2, cả result và export cần view=draft. Thử bằng bản sao fixture tổng hợp, đổi schema_version thành final_result_v2, thêm recommendation gồm action và suggested_text cho thẻ có căn cứ hợp lệ. Đối chiếu điều kiện ở validDraftEvidence, không nới kiểm chứng để qua test.
3. P1 · Kiểm luồng chọn vai → chọn DOCX/PDF → tải → kết quả → lọc → mở nguồn → sao chép → xuất → kết thúc trên 320, 390, 768 và 1366 px. Thử tên tệp dài, hợp đồng dài, nhiều thẻ, phóng to 200%, xoay màn hình và bàn phím. Sửa lỗi tràn ngang, che nút, lệch đoạn đang chọn, mất focus sau dialog hoặc trạng thái đọc màn hình. Kiểm nguồn mở tab mới an toàn, clipboard bị từ chối có cách chọn tay.
4. P1 · Nếu còn thời gian, thêm kiểm thử trình duyệt ngoại tuyến cho luồng chưa được phủ, gồm 409 bận, 410 hết phiên, 429, PDF scan bị từ chối, thử lại tối đa hai lần và mạng chậm. Kiểm hiệu năng hiển thị dữ liệu tổng hợp gần giới hạn 100.000 ký tự và 150 điều khoản, đo trước khi tối ưu.

## Cách chạy và trả kết quả

Từ frontend chạy npm ci nếu chưa cài, npm test -- src/lib/sessionFlow.test.ts -t "tên ca mới" hoặc tệp liên quan, npm run build và npx --no-install vite build --mode draft khi có thay đổi. Dùng CHROMIUM_EXECUTABLE_PATH với scripts/nhom6_browser_test.mjs nếu có Chromium. Đọc mã trước khi chọn biến thể. Nếu thiếu trình duyệt, tiếp tục kiểm thử logic và ghi rõ giới hạn. Không chạy lại ca đã đạt khi đầu vào không đổi.

Ưu tiên ca tái hiện lỗi trước rồi sửa nhỏ và kiểm lại phần chịu tác động. Ghi checkpoint theo từng nhóm. Khi hết việc hoặc sắp chạm hạn mức, trả SHA gốc, danh sách tệp, lỗi và bằng chứng trước/sau, lệnh đã chạy, phần chưa kiểm, ảnh tổng hợp nếu có và một patch duy nhất. Kiểm git diff --check. Dùng git diff --binary <SHA_GỐC> -- frontend sau khi thêm tệp mới vào index. Đặt patch ngoài checkout và gửi lại dưới dạng tệp cho người dùng. Nếu môi trường chỉ cho xem diff, giữ diff trong task và báo cách lấy. Không đưa node_modules, dist, thông tin máy hoặc dữ liệu nhận dạng vào patch.
