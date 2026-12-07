# N2 kiểm bản vá Graph cap · 07/12/2026

Đề xuất DUYỆT kỹ thuật cho ứng viên Dev. Phạm vi là Graph/retrieval. Chưa nghiệm thu Risk hoặc phát hành.

- Đã kiểm ZIP SHA 4f603cef4bcbacb418b80736fe06c8e4bef6953a80d76ec834958ed89ed67970, manifest 124/124.
- Chạy test_graph_caps.py và run_delta17_retrieval.py từ bản giải nén riêng. 12/12 fixture đạt. Hồi quy 70 ca giữ 34 retrieval PASS, 32 đối chứng quan sát, 4 thiếu dữ kiện HOLD; 20 danh sách top-8 thay đổi nhưng không mất citation bắt buộc theo oracle.
- Kiểm patch áp vào module V3 gốc sau chuẩn hóa xuống dòng, module sau áp khớp mã bàn giao.
- RESULTS_V3.csv và CASES_17_V3.jsonl tái lập đúng byte. BEFORE_AFTER_70.csv khác riêng elapsed_ms; các cột kết quả khớp. Thời gian đo chỉ áp cho máy/lượt chạy.
- Giới hạn đã ghi rõ: tầng 1 tối đa 4 hàng xóm/seed và 2 con trực tiếp/seed; tầng 2 tối đa 2 con/stem mặc định, tổng số con mở thêm mặc định bằng số chỗ còn lại sau seed. Không đệ quy, depth tối đa 2, dedupe seed/stem/kết quả và lọc hiệu lực.
- Cap giới hạn số ứng viên thêm. Việc liệt kê/sắp xếp hàng xóm và tính IDF vẫn phụ thuộc kích thước corpus/Graph, vì vậy max_ops=17 trong fixture không phải trần chi phí cho mọi đầu vào.
- 16 HOLD_RUNTIME, 4 đối chứng nhiễu và C5 NOT_MEASURED tiếp tục giữ nguyên trạng thái.

Có thể chốt vòng sửa Graph này, dùng ứng viên làm nền kiểm tích hợp Dev tiếp theo khi được duyệt. Không cần giao thêm vòng sửa cùng vấn đề cap. Tập trung bước sau vào Risk và kiểm điều kiện áp dụng. Chưa push/merge/gửi hoặc thay main, Gold, RC02.

