# Phép đo PII cho #32 · 21/12/2026

**Chưa nghiệm thu Gold.** Đợt này chỉ kiểm công cụ bằng dữ liệu tổng hợp. Không có số A0 trước X-17 hoặc số sau X-17 trên Gold đã khóa trong đợt này. Khoản 7.3 BRD yêu cầu đối chiếu cả nội dung thực gửi LLM. Trường `measurement_scope=OFFLINE_MASKER` chỉ phản ánh chuỗi sau khi che cục bộ.

## Điều kiện để N2 đo và N3 đối chiếu

1. Xác nhận phạm vi sử dụng và phiên bản Gold đã phân xử. Đối chiếu danh mục tài liệu với nguồn đã khóa. Công cụ mặc định dùng bốn mã D1 từ HDLD001 đến HDLD004, chín mã T1 từ HDLD005 đến HDLD013. Đường dẫn Gold D1 còn cần xác nhận qua `--d1-gold-dir`. Đối chiếu SHA-256 trên UTF-8 sau canonicalize cho D1, sau đọc văn bản với chuẩn hóa xuống dòng và kiểm NFC cho T1. Offset tính theo Unicode code point, đầu bao gồm và cuối loại trừ.
2. Dùng cùng danh mục và cùng Gold cho hai phiên bản trước và sau X-17. Ghi commit, phiên bản masker, hash Gold, số tài liệu và tên tệp đầu ra mới riêng cho từng lượt. Không thay dữ liệu hoặc ghi đè kết quả cũ. Chạy HDLD014 riêng bằng `--sets t1 --t1-docs HDLD014`. Đây là đối chứng tổng hợp. P1 và T2 cũng chỉ phục vụ chẩn đoán.
3. Đọc `evidence` riêng từng tập. Thiếu trạng thái phân xử hoặc hash nguồn chỉ cho `DIAGNOSTIC`. Nhãn `ADJUDICATED_HASHED` ghi nhận trạng thái và hash khớp trên tài liệu đã chọn. N2 vẫn cần xác nhận đủ tập, quyền và nguồn. Mã thoát 0 chỉ cho biết chạy xong.
4. Ghi số che đủ trên tổng span từng nhóm và tỷ lệ giữ nguyên theo từng tập. Ngưỡng lần lượt là 99% nhóm cao, 90% nhóm chuẩn và 95% trường cần giữ. Mẫu số 0 cho `NOT_ESTIMABLE`. Mã nhân viên và BHXH được nhận ở đầu ra detector, không tự bổ sung loại Gold ngoài BRD. Kiểm lại các ca địa chỉ theo vai, nơi cấp thiếu dấu phân cách và chức danh. Giữ nguyên yêu cầu dừng nếu phần chèn T2 phát sinh PII.
5. Chỉ xuất số tổng hợp đã rà soát. Giữ văn bản, nội dung gửi, offset sót và tài liệu hạn chế trong vùng được phép. Đối chiếu phần văn bản thực gửi với bản đã che trước khi kết luận theo BRD. Nếu chưa có đối chiếu này, ghi rõ giới hạn ngoại tuyến.
