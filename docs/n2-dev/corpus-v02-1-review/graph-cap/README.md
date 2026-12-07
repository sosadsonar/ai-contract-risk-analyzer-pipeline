# Graph cap · Dev review · 07/12/2026

Bản vá đã được người phụ trách N2 duyệt đưa lên nhánh review. N2 chạy kiểm độc lập đạt **12/12 fixture PASS** và **hồi quy đủ 70 ca**, gồm 34 retrieval PASS, 32 đối chứng được quan sát và 4 HOLD thiếu dữ kiện. 20 danh sách top-8 đổi nhưng vẫn giữ citation bắt buộc theo oracle.

**16 cặp vẫn HOLD_RUNTIME. C5 chưa đo. Phát hành PENDING.**

N2_GRAPH_CAP_RETURN.zip là gói portable đầy đủ gồm backend đã vá, corpus Dev 169 nút/45 cạnh, oracle, harness và manifest nguồn. Giải nén ZIP sang thư mục Dev riêng và chạy theo README_RUN.md. PATCH_GRAPH.diff áp vào module Graph của ứng viên Delta17 V3, SHA chuẩn hóa LF của module gốc là 9fabf67eb7c9f0250a4bba3de295e6cd95f36fb8a821f00182c97f663d308613. Kiểm đúng base trước khi áp.

Giới hạn mặc định: tối đa depth 2, tầng 1 bốn hàng xóm/seed và hai con trực tiếp/seed; tầng 2 hai con/stem, tổng con mở thêm bằng số slot còn lại sau seed. Có dedupe và lọc hiệu lực. Cap giới hạn ứng viên thêm, chi phí liệt kê/sắp xếp còn phụ thuộc quy mô Graph.

Các CSV và RUN_PIN.json ở ngoài ZIP là biên nhận N2 chạy lại; manifest trong ZIP ghim bản bàn giao ban đầu. Kết quả deterministic khớp, thời gian elapsed_ms thay theo máy/lượt.

Đây là gói patch và bằng chứng trong docs trên nhánh review. Runtime chung chưa được cài bản Graph này. Chưa merge; main, Gold và RC02 giữ nguyên. Không có phép đo Risk mới trong gói.
