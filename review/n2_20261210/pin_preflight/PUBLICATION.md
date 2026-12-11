# Bộ kiểm pin phục vụ review PR #50

@sosadsonar (Nhật), @AnhTuHoangPahm (Tú): đây là công cụ đối chiếu metadata và đề xuất sidecar, **chưa cài runtime, chưa được nhóm phê duyệt**.

## Phân biệt bằng chứng và bản xuất bản

PIN_PREFLIGHT.json và RECEIPT.json là bằng chứng lịch sử trên head `c78c7a06575a23b79f0416a7d61b70865b90e0f4`, đối chiếu EV07 snapshot PR #49 `dcb27538bf0cb5da16099e28d09ed89db12e118c`. README.md giữ nguyên trạng thái cục bộ tại thời điểm đó; câu chưa push/gửi trong tài liệu và receipt là lịch sử trước lần xuất bản này. Lần này chỉ thêm hồ sơ review và cập nhật inventory/hash của INTEGRATION_PIN; không thay code sản phẩm, prompt, corpus, gitlink hoặc runtime. Hash pin gốc trong báo cáo thuộc bản c78c7a0, không phải hash pin sau khi thêm phụ lục. Không chạy lại phép đo đã xong.

Kết quả lưu sẵn: BLOCKED_CONFIGURATION_DRIFT với 3 khác biệt: Clause prompt, Data gitlink và thiếu trường n2_authorized_dev trong EV07. PROPOSED_EV07_OVERLAY.json giả định nhóm chọn cấu hình PR #50; remaining_findings rỗng chỉ nói metadata khớp theo giả định đó. Không chép đè EV07 chung hoặc dùng nó làm phê duyệt runtime/freeze.

## Dùng khi review

Đọc PIN_PREFLIGHT.json và PROPOSED_EV07_OVERLAY.json trước. Nhật xác nhận lựa chọn prompt/gitlink/Dev view; Tú đối chiếu phạm vi pháp lý và các HOLD. Sau khi nhóm chọn revision cuối, dùng verifier hiện có kiểm tính nguyên vẹn INTEGRATION_PIN, xác nhận HEAD và working tree sạch, rồi mới thu metadata nếu cần. Công cụ tin những tiền điều kiện này; không thay kiểm tính nguyên vẹn hay chữ ký con người.

Từ thư mục này, môi trường Python cần PyYAML:

```powershell
python n2_pin_preflight.py --root <checkout-da-xac-minh> --ev07 EV07_REFERENCE_PR49_20261210.json --output <thu-muc-moi-ngoai-checkout>
```

EV07_REFERENCE là snapshot lịch sử; nếu review bản EV07 khác, chỉ rõ file/revision mới. Output phải ở thư mục mới ngoài checkout. Không mở T1/T2, không gọi model/scorer/D3 và không ghi runtime. Năm unit test trong receipt chỉ phủ logic so sánh/đề xuất, không phủ toàn CLI/collector; không chạy lại trong lần xuất bản.

## Gate giữ nguyên

16 HOLD_RUNTIME; 2 ATVSLĐ HOLD_REPRODUCIBILITY; BR-011/BR-015 citation runtime HOLD; C5 toàn D1 INCOMPLETE_FIRST_ATTEMPT; C6 OPEN; X25 chờ xác nhận độc lập. Giữ main, Gold gốc, RC02; NĐ293 ngoài runtime. Chưa merge.
