# NHÓM 6 · Kiểm thử giao diện

Mốc đối chiếu `codex/n6-ui-mobile-0422d70` tại `b21e5be8be7338462d543b5c6c3cc3c75bd89add`.
Chỉ dùng fixture công khai và phản hồi mô phỏng, không gọi dịch vụ phân tích.

## 1. API và polling

- Tái hiện phản hồi không phải JSON, tải HTML dưới tên DOCX, GET treo, trạng thái sai và bỏ qua Retry-After. Trước sửa có 11 ca đỏ. Sau sửa 21/21 ca client và poller đạt.
- Giới hạn chờ 60 giây, hủy lần đọc khi rời màn hình, kiểm tra định dạng và ID, tôn trọng Retry-After khi tự động hỏi trạng thái.

## 2. Bảo toàn phiên và kết quả

- Trước sửa, mất tệp khi tạo phiên lỗi, mất phiên khi GET bị ngắt, 404 không rõ nguyên nhân được coi là xóa thành công. Sai văn bản khi đổi vai và một số trường hiển thị sai kiểu vẫn qua kiểm tra.
- Sau sửa 63/63 ca phiên, dữ liệu và thông báo đạt. 17/17 ca trang đạt. Chromium xác nhận khôi phục sau 409/429, mất phản hồi retry, xóa lại, scan, giới hạn hai lần, tải lại kết quả, hết hạn khi xuất và sao chép theo vai ở chế độ draft.

## 3. Giao diện và điều hướng

- Bản đầu mất tệp khi chọn nhầm tệp thay thế. Giữ tệp trước, yêu cầu xác nhận sử dụng lại và trả focus khi bỏ tệp.
- Tái hiện phím End không chọn thẻ cuối. Hỗ trợ Home, End, trái, phải. Đồng bộ đoạn tô sáng khi xoay màn hình. Thành phần đoạn văn ghi nhớ nội dung để tránh vẽ lại mọi đoạn khi chỉ đổi lựa chọn.
- Đã kiểm tra bố cục ở 320, 375, 390, 430, 768, 1024, 1366, 1440, 1920 px và 844×390, 640×320. Kiểm tra thêm khung CSS 640×400 với hệ số điểm ảnh 2, tương đương vùng hiển thị của 1280×800 ở 200%.
- Với 100.000 code point và 150 thẻ, thấy kết quả sau khoảng 298 ms ở lượt đầu trước sửa và 484 ms ở một lượt sau sửa. Nhảy tới thẻ cuối khoảng 15 ms. Thời gian bao gồm Playwright chờ phần tử, chưa đủ để kết luận mức tăng hoặc giảm hiệu năng.

## 4. Kiểm tra chéo trước bàn giao

- Đã kiểm tra v2 chuyển về v1 và chuyển sang thẻ thiếu căn cứ. Thẻ mới không còn câu sửa hoặc liên kết của thẻ cũ. Chế độ thường từ chối v2 ngoài luồng. Chế độ draft dùng `view=draft` cho cả kết quả và báo cáo. Giữ nguyên các điều kiện của `validDraftEvidence`.
- Chặn mã điều, khoản BLLD2019 mâu thuẫn với trường hiển thị ở biên API. Chỉ tạo liên kết cho nguồn khớp quy tắc có sẵn. Kiểm tra thuộc tính liên kết ngoại tuyến, không truy cập cổng luật.
- Sửa thông báo dữ liệu để phân biệt gửi yêu cầu và xác nhận xóa. Đã kiểm tra POST bị chậm đến sau khi phiên khác đã mở. Chỉ gửi DELETE cho ID cũ. Sau 409/429, thông báo đặt cạnh tệp và giữ nguyên vai.
- Bổ sung chuyển focus hai chiều ở màn hình hẹp. Đã thử thao tác chạm mô phỏng, bàn phím, Escape, đổi hướng, sao chép thành công và bị từ chối. Lượt đo cuối trên cùng dữ liệu dài mất khoảng 330 ms để thấy kết quả và 16 ms để chuyển tới thẻ cuối.

### Bằng chứng và cách chạy

Ở lượt đầu, Vitest đạt 130 ca riêng biệt trong 11 tệp, cộng theo các lần chạy từng nhóm liên quan. TypeScript, Vite thường và draft đều đạt. Lượt đầu đã chạy 26 kịch bản mới theo nhóm và 14 kịch bản cũ trên Chromium 143. Môi trường dùng Playwright để mở trang của bộ cũ và đọc kết quả từ `data-verdict` thay cho tham số dòng lệnh của Chrome. Giữ nguyên các điều kiện kiểm tra của bộ gốc.

Từ thư mục `frontend`, dùng Node 24, cài dependency theo lockfile. Playwright hoặc playwright-core và Chromium có thể đặt ngoài dự án. Đặt `PLAYWRIGHT_MODULE_PATH` trỏ đến tệp `index.mjs` của gói nếu chưa có Playwright trên đường dẫn import. Đặt `CHROMIUM_EXECUTABLE_PATH` trỏ đến Chromium nếu cần.

```sh
npm test -- src/api/client.test.ts src/lib/sessionFlow.test.ts src/lib/poller.test.ts src/lib/riskView.test.ts src/lib/display.test.ts src/pages/pages.test.tsx
npm run build
npx --no-install vite build --mode draft --outDir node_modules/.draft
node scripts/mobile_regression.mjs
```

Thêm tên ca sau lệnh cuối để chạy riêng, ví dụ `node scripts/mobile_regression.mjs 390 touch busy late long draft`. Ảnh nằm tại `node_modules/.mobile-review`. Tệp thử chỉ mô phỏng đầu vào hoặc phản hồi nhị phân, không kiểm định nội dung DOCX do máy chủ tạo.

## 5. Rà soát bổ sung trước demo

- Đổi vai thất bại trước đây trả về bộ lọc Tất cả. Đã lưu bộ lọc và điều khoản của phiên đang xem. Khi đổi vai thành công, bộ lọc về Tất cả.
- Nếu phiên trước hết hạn khi chờ kết quả mới, trước đây không còn văn bản để so khớp. Bây giờ chỉ lưu dấu kiểm tra SHA-256 trong bộ nhớ của yêu cầu đổi vai. Nếu không có Web Crypto và phiên trước đã hết hạn, giao diện yêu cầu chọn lại tệp. Tình huống này có thể gặp khi dùng HTTP trên điện thoại trong mạng LAN.
- Khi POST retry trả 429, đã tái hiện việc hỏi lại trạng thái sau 500 ms dù máy chủ yêu cầu chờ hai giây. Đã sửa thời điểm gọi lại. Nếu phản hồi retry là trạng thái kết thúc thì dừng polling.
- Trong chế độ mẫu hoặc mô phỏng, tiêu đề kết quả có nhãn rõ ràng. Khi yêu cầu draft nhưng nhận v1, hiển thị lý do không có đề xuất.
- Trước đây có thể tải nhầm PDF hoặc ZIP bị cắt dưới tên DOCX. Đã kiểm tra chữ ký, thư mục cuối ZIP và dấu hiệu của hai tệp OOXML chính. Đây là kiểm tra sơ bộ, chưa xác nhận tính đúng đắn của nội dung báo cáo. Bộ trình duyệt cũ thay chuỗi giả bằng DOCX tổng hợp nhỏ, không bỏ kiểm tra nào. Bộ mới so tên và toàn bộ byte tải xuống theo từng vai, dùng chú thích ZIP riêng cho mỗi phiên.
- Kết quả cộng theo các nhóm đã chạy gồm 136 ca Vitest riêng biệt trong 11 tệp. Trong vòng bổ sung đã chạy 75 ca liên quan. TypeScript và cả hai bản build đạt. Chromium đã chạy 30 kịch bản trong mobile_regression và 14 kịch bản gốc. Lần đo cuối với văn bản dài mất 329 ms để thấy kết quả và 21 ms để nhảy đến thẻ cuối.
- Thử riêng bằng `node scripts/mobile_regression.mjs rollback retryLimit download sample mixed`. Dữ liệu trong scripts/fixtures/mobile-sample.docx hoàn toàn tổng hợp. Kiểm tra phần tử trong ZIP và phân tích cú pháp ba phần XML đều đạt.

### Việc tích hợp của Personal

1. Nếu mất phản hồi POST /sessions sau khi máy chủ nhận tệp, trình duyệt có thể chưa có ID để DELETE. Xác nhận cơ chế hết hạn và thu hồi phiên mồ côi. Cân nhắc khóa chống tạo trùng khi gửi lại nếu cần. Giao diện báo chưa xác nhận và không tự gửi lại tệp.
2. Tại commit gốc, backend/app/api/routes/sessions.py trả trực tiếp session.result và dựng báo cáo từ cùng đối tượng. Hai hàm không đọc view=draft. Cần xác nhận mã tích hợp của Personal hỗ trợ tham số này trước khi quay tính năng đề xuất. Kiểm tra GET /sessions/{id}/result và /export ở hai chế độ trên cùng một phiên thật. Đối chiếu tệp DOCX mở được, đúng vai, toàn bộ thẻ, câu sửa, điều khoản và nguồn. Xác nhận cùng một tệp có canonical_text ổn định khi đổi vai.
3. Đối chiếu mã lỗi và trạng thái HTTP của /status, /retry và DELETE, TTL thực, Retry-After và thời gian phục vụ từng yêu cầu so với ngưỡng chờ 60 giây. Dùng dữ liệu giả cho lần chạy tích hợp trước khi quay demo.
4. Chưa thử trên điện thoại vật lý, Safari, trình đọc màn hình hoặc điều khiển zoom gốc của trình duyệt. Chưa đánh giá mô hình, nội dung pháp lý hay khả năng truy cập trực tiếp của đường dẫn ngoài.
