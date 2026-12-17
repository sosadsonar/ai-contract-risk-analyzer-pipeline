# Bổ sung độc lập: kiểm gate GUIDES trên PR50 7b3af3c

Ngày 10/12/2026. Chỉ bổ sung khoảng trống coverage được nêu trong review kỹ thuật và bình luận yêu cầu review lại; không chạy lại bộ 99 kiểm, audit nguồn/corpus hay phép đo cũ.

## Phần mới đã kiểm

Sáu ca chỉ dùng luật và cạnh giả trong RAM. Ba ca xác nhận cạnh GUIDES không vượt được gate hai bước khi thiếu flag, flag false, hoặc Settings false, kể cả khi GUIDES được bật và query có nội dung. Ba ca còn lại đối chiếu nhánh được opt-in: cần cả hai flag và query không rỗng mới mở con của khoản hướng dẫn không kết thúc bằng dấu hai chấm. Có kiểm số kết quả bị chặn ở top8 và không trùng ID.

6/6 ca đạt trên `7b3af3c836ddb151c5149a87eb0ca8848c85e65f`. Phép kiểm độ nhạy bỏ riêng điều kiện `unfold_stems` trên bản sao code trong RAM: cả ba ca default-off phát hiện lỗi. Không sửa file code thật, không bật hai bước trong runtime, không chạy corpus thật.

Receipt ghi hash file Graph đã kiểm và file test; HEAD cùng working tree được kiểm trước/sau, vẫn sạch và không đổi. Không suy các kết quả này thành phê duyệt của Nhật/Tú, chất lượng model, căn cứ pháp lý hay hoàn tất toàn Data Lead.

## Dùng về sau

Gói gồm file test độc lập và receipt; chưa thêm vào nhánh PR, chưa push hay gửi thông báo. Muốn dùng test tại checkout Pipeline đã chọn revision, dùng Python có dependencies Pipeline và chạy từ repo:

```powershell
python -m pytest -c pyproject.toml -o addopts='' -p no:cacheprovider -q <duong-dan-test_n2_guides_gate_20261210.py>
```

Chỉ cần chạy lại khi code/flag liên quan đổi hoặc reviewer yêu cầu; kết quả lưu sẵn đủ cho việc đọc review hiện tại. Phép bỏ gate trong RAM là kiểm độ nhạy của test, không phải sửa hay đề xuất code runtime. Mã điều phối cục bộ không nằm trong gói chuyển cho reviewer vì chứa đường dẫn máy này.

## Phần còn chờ

Nhật review lại bản sửa; Tú review Risk/citation; nhóm thống nhất gitlink/revision cuối và xác nhận X25/C6 đúng phạm vi. Trạng thái này kế thừa lần kiểm PR gần nhất trong chat, không phải tuyên bố có một review mới. C5 toàn D1 vẫn INCOMPLETE_FIRST_ATTEMPT; C6 OPEN; X25 chờ độc lập. Giữ 16 HOLD_RUNTIME, 2 ATVSLĐ HOLD_REPRODUCIBILITY và BR011/BR015 citation runtime HOLD. Main, Gold gốc, RC02 và NĐ293 ngoài runtime giữ nguyên; không mở T1/T2, không gọi model/scorer/D3, chưa merge.
