# N2 rà Antigravity Conditions16 Fix2 — 07/12/2026

## Quyết định

**DUYỆT trong phạm vi bản vá đặc tả/harness offline Fix2.** Hai finding N2 đã giao có bằng chứng sửa và hồi quy. Đủ ghi nhận `SPEC_READY_OFFLINE_FIX2` trong phạm vi đã kiểm; giữ 16 cặp `HOLD_RUNTIME`, chưa tích hợp Risk hoặc phát hành.

## N2 đã kiểm trực tiếp

- ZIP SHA-256 `e4de33a7f21fde14db1d70d7263464c66e7b156e04addb5df3ea275db4529561`.
- Manifest gói 317/317 khớp. original/v2 148/148 khớp manifest và nội dung V2 N2 đã nhận trước đó.
- Ba tệp code/spec thay đổi: harness/evaluator.py, proposal/PREDICATES_V2.json, proposal/CHANGELOG.csv. Các tệp out thay đổi là kết quả được tạo lại, không phải sửa thêm oracle đầu vào.
- git apply --check và áp patch trong bản sao V2 đạt. Nội dung ba tệp sau áp giống candidate sau chuẩn hóa LF/CRLF; hash byte khác do xuống dòng. Không tuyên bố byte-identical giữa bản áp diff và candidate.
- Hai probe N2: nền V2 không an toàn, Fix2 giữ HOLD/UNDETERMINED đúng kỳ vọng.
- 38/38 lượt mới đạt; 3/3 safety unit test đạt.
- Bộ cũ: 162/162 assertions, 96/96 ô, 3/3 mutation được bắt; 7/7 unit test đạt.
- Đã chạy trong bản sao reproduction, giữ nguyên gói nhận. Xem N2_REVIEW_RECEIPT.json và REPRODUCTION_LOG.json.

## Hai finding được đóng trong phạm vi offline

**A — citation sai nhánh:** ca weekday không còn chấp nhận điểm con khác nhánh để kết luận COMPLIANT. Citation đúng cộng điểm dư vẫn được giữ; thông tin căn cứ dùng/thiếu/dư tách riêng. Ánh xạ có thêm cho hai cặp báo trước có fact chọn nhánh. Ba câu dẫn nhiều điểm khác vẫn giữ any có giải thích phạm vi trong spec; không coi đó là đã kiểm mọi nhánh pháp lý.

**B — dữ kiện không hợp lệ:** enum/null/type/availability mâu thuẫn trong các ca được giao bị giữ UNKNOWN/HOLD trước finding_rules; active required predicate không đạt không còn rơi tiếp sang COMPLIANT. Giá trị false hợp lệ của fact tuân thủ vẫn có thể tạo VIOLATION, không bị đổi thành thiếu dữ kiện một cách máy móc. Nhánh phụ INACTIVE và các kết quả cũ được giữ trên bộ hồi quy.

## Giới hạn vẫn giữ

- Các test dùng fact tổng hợp đã gán. Không chứng minh trích fact đúng từ hợp đồng hoặc model suy luận đúng; không chấm lại 70 ca Risk hay D3.
- Quyết định này đóng hai lỗi được giao, không xác nhận đặc tả bao phủ mọi dạng hợp đồng/dữ kiện hoặc mọi hiệu lực luật.
- Cần nguồn đã đối chiếu cho nhánh NĐ145 còn khóa; nhánh nghỉ bù 24/11 và dữ kiện ngoài hợp đồng thiếu/mâu thuẫn tiếp tục HOLD như hồ sơ. Không có phê duyệt pháp lý mới.
- Giai đoạn đưa spec vào luồng Dev rồi kiểm nối từ text/span tới fact là việc riêng, chưa được chạy trong lần rà này. Chỉ nhận kết quả Fix2 làm ứng viên offline đã kiểm.
- Risk runtime, main, Gold, RC02, corpus và Graph hiện hành giữ nguyên. T1/T2 đóng, không chạy D3, NĐ293 ngoài runtime. C5=NOT_MEASURED, release_status=PENDING.
- Chưa push, merge, đăng comment hay gửi ai; không gọi model.
