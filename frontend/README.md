# Giao diện NHÓM 6

Từ thư mục `frontend` chạy `npm ci` rồi `npm run dev`. Mặc định giao diện gửi tệp đến `/api/v1` qua proxy Vite tới `http://localhost:8000`. Đặt `VITE_API_PROXY_TARGET` để đổi địa chỉ khi phát triển. Giao diện đọc chế độ và thời hạn phiên từ `GET /api/v1/runtime-info`. Nếu không xác định được, giao diện ghi rõ và giới hạn giữ dữ liệu cục bộ trong 60 phút. Từng phiên có đồng hồ riêng, tính lại sau khi tạo, thử lại, nhận kết quả hoặc xuất báo cáo thành công. Máy chủ quyết định thời hạn thực.

Chỉ bật `VITE_USE_MOCK=true` trên máy phát triển nếu chủ động thử các nhánh lỗi với dữ liệu giả. Bản build sản phẩm luôn dùng API. Cờ này không xác nhận backend có chạy mô hình. Không đưa tệp thật vào môi trường chưa được duyệt.

## Kiểm tra cục bộ

```powershell
npm test -- src/pages/pages.test.tsx src/lib/riskView.test.ts src/lib/sessionFlow.test.ts src/lib/display.test.ts src/lib/poller.test.ts src/lib/segments.test.ts src/lib/offset.test.ts
npm run build
$env:CHROMIUM_EXECUTABLE_PATH = "C:/Program Files/Google/Chrome/Application/chrome.exe"
node scripts/nhom6_browser_test.mjs
```

Bài kiểm tra Chrome mở máy chủ tạm trên loopback, cấp phản hồi giả lập từ fixture công khai của dự án, chặn tải tài liệu và ghi ảnh vào `node_modules/.nhom6-test/`. Ba khung kiểm tra là 1280×720, 1440×810 và 390×844. Các luồng khác kiểm tra đổi vai sát hạn, xuất theo mã phiên, hủy và kết thúc giữa lúc chờ, tự dọn phiên lỗi, mất kết nối và thử xóa lại khi có mạng. Bài này không kiểm tra mô hình, căn cứ pháp lý, nội dung tệp Word hay việc xóa trên máy chủ thật. Kịch bản tích hợp riêng `scripts/e2e_browser_inv12.mjs` cần API và Playwright.

## Phạm vi bản riêng

- Một phiên cho mỗi vai, xử lý lại cùng tệp trong bộ nhớ. Khi chuyển vai bị lỗi, dùng “Quay lại vai cũ” để giữ kết quả trước. Sau lỗi tạo phiên, kết quả trước được khôi phục trực tiếp. Trình duyệt báo khi chưa xác nhận được lệnh xóa. Chỉ mã phiên cần xóa lại được giữ trong bộ nhớ để thử lại khi kết thúc hoặc có mạng. Nếu kết thúc trong lúc tải lên, trình duyệt xử lý mã trả về muộn. Nếu phản hồi mất hẳn hoặc trang đã đóng trước khi nhận được mã, giao diện không thể xác nhận xóa và phải trông vào cơ chế hết hạn của máy chủ.
- Dùng `final_result_v1`, tô cả khoản dựa trên khoảng code point. API chưa cung cấp khoảng con, URL, điểm luật, tiêu đề diễn giải riêng hoặc đề xuất sửa. Giao diện chỉ dùng trường được cung cấp. Phân loại và giá trị đối chiếu do backend xác định.
- Các tệp WOFF2 của Be Vietnam Pro, Playfair Display và Lora được giữ nguyên từ tài nguyên phông chữ có giấy phép OFL trong gói NHÓM 6 v1.0. Xem thông báo bản quyền và giấy phép tại [public/fonts/OFL.txt](public/fonts/OFL.txt). Không tải phông chữ từ bên ngoài.
