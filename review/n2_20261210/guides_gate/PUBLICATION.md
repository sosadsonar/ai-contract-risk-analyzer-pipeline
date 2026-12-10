# Công bố 6 test GUIDES — chỉ dữ liệu giả

Theo yêu cầu người dùng, đưa test và bằng chứng cục bộ vào PR50 để Nhật @sosadsonar và Tú @AnhTuHoangPahm review cùng bản sửa 7b3af3c. Chỉ thêm test/hồ sơ và cập nhật inventory/hash. Không thay code sản phẩm, prompt, corpus, gitlink hoặc cấu hình runtime.

Test tại `tests/unit/test_n2_guides_gate_20261210.py`, được chép nguyên byte từ file đã kiểm. Receipt 6/6 và phép bỏ gate trên bản sao trong RAM thuộc parent7b3af3c, không gán kết quả lịch sử cho head mới. Câu chưa push trong README/receipt gốc là trạng thái trước lần công bố này. Ba trường hợp gate false/thiếu đã phát hiện lỗi khi bỏ gate trong RAM; phép này không sửa file Graph thật và không bật runtime. Các test mới chỉ dựng luật/cạnh giả trong RAM, không tải corpus thật hay hợp đồng.

CI của head mới phải đọc riêng. Không chạy lại bộ99 kiểm, audit nguồn/corpus, model/scorer/D3 hoặc T1/T2 trong lần công bố. 6 test mới sẽ được CI chạy theo quy trình repo; việc kiểm phần vừa thêm không phải đo lại mô hình.

Giữ16HOLD_RUNTIME,2ATVSLĐ HOLD_REPRODUCIBILITY,BR011/BR015 citation runtime HOLD,C5INCOMPLETE_FIRST_ATTEMPT,C6OPEN,X25chờ xác nhận độc lập. Không tạo chữ ký nghiệm thu, chưa bật hai bước runtime, main/Gold gốc/RC02 giữ nguyên, NĐ293 ngoài runtime, chưa merge. Báo cáo nghiên cứu độ đủ dữ liệu luật là công việc riêng, chưa được đưa vào PR này.
