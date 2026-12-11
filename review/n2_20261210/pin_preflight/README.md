# N2 — bộ kiểm hai hệ pin,10/12/2026

Công việc mới làm độc lập: chuyển cảnh báo lệch metadata trong preflight trước thành công cụ chạy được và đề xuất sidecar. Không chạy lại scorer/model/D3, không audit lại nguồn đã xong, không thay runtime/Gold/main/PR50.

## Kết quả thực tế

Trên checkout sạch PR50 c78c7a0 và EV07 snapshot từ PR49 dcb2753, báo cáo có3 finding:CLAUSE_PROMPT_MISMATCH,DATA_GITLINK_MISMATCH,AUTHORIZED_DEV_VIEW_MISSING. Prompt hiện f1446409 so với fb57629b; Data gitlink99f7e29 so với34dea22; EV07 chưa có trường Dev191 được phép chạy.

PROPOSED_EV07_OVERLAY.json chỉ là đề xuất để reviewer chọn, không phải manifest đã freeze: cập nhật các trường prompt/gitlink theo PR50 và bổ sung n2_authorized_dev cho191 mục/71 cạnhDRAFT. Defaultapproved16 và corpus192 tham chiếu được giữ. Không cài NĐ293 vào corpus được phép chạy, không bật citation Điều39.

remaining_findings rỗng trong đề xuất chỉ có nghĩa metadata khớp khi giả định nhóm chọn cấu hình PR50 hiện tại. Không chứng minh model tốt hơn, không thay chữ kýN1/N2/N3, không đóngC6/X25/C5 hoặc16HOLD_RUNTIME. Khi Data gitlink thực tế đổi theo48/49, phải thu metadata lại từ đúng revision đã chọn; không chép đè proposal này vào bản chung.

## Cách dùng và giới hạn

Python có PyYAML sẵn trong môi trường Pipeline. Chạy tests bằng `python -m unittest -v test_n2_pin_preflight.py`.

Trước khi thu metadata, dùng verifier hiện có của repo để xác minhINTEGRATION_PIN và kiểm GitHEAD/working tree sạch. Công cụ này tin các dữ kiện đó; không thay verifier tính nguyên vẹn code hay kiểm nội dung prompt thực chạy.5test chỉ phủ logic so sánh/đề xuất, không phủ toànCLI/collector. Đã dùng nó một lần trên metadata thật ởheadc78c7a0 sau khi xác minh các tiền điều kiện, không có inference.

Lệnh thu metadata chỉ đọc3thư mục luật công khai,4schema và Gitgitlink; không mở nội dung submodule hay T1/T2. Output phải ở thư mục mới ngoài checkout; không ghi đè receipt hoặc cài manifest.

`python n2_pin_preflight.py --root <checkout-da-xac-minh> --ev07 EV07_REFERENCE_PR49_20261210.json --output <thu-muc-moi-ngoai-checkout>`

## Đã kiểm

5test nhỏ đã quan sátRED rồiGREEN; RuffPASS. Một review AI độc lập không thấy blocker trong phạm vi sidecar metadata với tiền điều kiện nêu trên; không phải review/phê duyệt pháp lý. Các lỗi gọi Python ban đầu chưa chạy chương trình chỉ là lỗi thiết lập; không gửi request model.

C5toànD1 vẫnINCOMPLETE, C6OPEN, X25chờ xác nhận độc lập,16HOLD_RUNTIME và2ATVSLĐHOLD_REPRODUCIBILITY giữ nguyên. Đề xuất chỉ lưu cục bộ để dùng sau khi Nhật/Tú chọn pin cuối; chưa push/gửi thêm tin/merge.
