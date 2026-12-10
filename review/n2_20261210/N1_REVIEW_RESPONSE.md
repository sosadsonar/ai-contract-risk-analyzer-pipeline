# Xử lý review N1 trên head75b01a4 — ngày 10/12/2026

Reviewer: Nhật @sosadsonar, CHANGES_REQUESTED lúc 14:26:21 UTC (21:26:21 giờ Việt Nam). Phạm vi N1/code; không phải xác nhận pháp lý. Khi tiếp nhận chưa thấy phản hồi Tú @AnhTuHoangPahm. Không đóng review của Nhật thay reviewer.

| Mục | Xử lý N2 | Giới hạn |
|---|---|---|
| 1 Prompt | Trả nguyên file Clause prompt về base47, fb57629b, khớp EV07 snapshot49; cập nhật test/pin, ghi PROGRESS §9 | Không giữ f1446409 trong code hiện tại, không đo lại M7; các số cũ giữ revision gốc |
| 2 Graph | Thêm flag STEM_UNFOLD mặc định false, thiếu flag cũng false; flag này chặn toàn bộ hai bước, kể cả GUIDES. Khai báo Settings các knob với default tắt/0 | OI09 vẫn CLOSED; không xin hay suy quyền bật hai bước sản phẩm |
| 3 Sign-off | Giữ bảng §4 theo upstream; nguồn guideline Data §14; bỏ trích đoạn D1; đề xuất C6 tách docs/decisions | Không dùng phát biểu N1 kiêm nhiệm để ký thay Đức Anh; C6 ứng viên OPEN |
| 4 PPE | Ghi rõ guard chỉ xử lý ca hẹp; giữ đường masked source; tách counter retained/downgraded khỏi removed; thông báo thiếu căn cứ chung | Không tuyên bố guard hiểu mọi diễn đạt; hướng prompt risk tổng quát chờ N3 và phép đo mới được cho phép |
| 5 Code chưa nối | Bỏ guidance_corpus/guidance_applicability không caller; knobs Graph khai báo Settings default tắt/0 | Không thêm đường runtime guidance |
| 6 Draft | Ghi PR thực tế Ready for review, CHANGES_REQUESTED; chưa merge; không tự đổi trạng thái do tài khoản người dùng đã chuyển Ready trước đó | Câu Draft trong receipt/bình luận cũ là lịch sử. Đề nghị chuyển Draft của Nhật chưa thực hiện |
| 7 Author | Ghi trách nhiệm sửa N2/Đức Anh và AI hỗ trợ trong PROGRESS, commit mới dùng danh tính dự án đã công bố | Không sửa author cũ hay biến author thành chữ ký nghiệm thu |
| 8 Squash/Art25 | Giữ lịch sử để reviewer đối chiếu; Art25 là vấn đề có trước PR theo N1 | Không squash/force-push, không mở lại việc retriever đã xong; quyết định tích hợp sau |
| 9 Hồ sơ root/plan | Chuyển plan AI vào review; giữ root pin/allowlist/README làm giao diện verifier/portable đang có | Chuyển toàn bộ đường dẫn công cụ không cần để sửa blocker; ghi rõ deferred |
| 10 Gitlink | Giữ 99f7e29 và provenance guideline trong đợt sửa riêng; chênh với49/48 34dea22 còn mở | Không rebase/merge cả chồng khi nhóm chưa chốt; phải đối chiếu gitlink bản chung sau |

## Bằng chứng và trạng thái

Năm lỗi regression mới đã quan sát RED sau khi sửa thiết lập fixture; một ca opt-in đã PASS ở bản cũ. Sau bản sửa: 84 kiểm liên quan PASS (Graph/config/PPE/transport/Dev); chưa tính là acceptance. Các kiểm về portable/pin và tài liệu được ghi riêng trong receipt của vòng này sau khi đóng pin. Không chạy model, scorer, D3, không đọc T1/T2. Không chạy lại audit nguồn/corpus hay phép đo D1 đã hoàn tất.

Các báo cáo PIN_PREFLIGHT và PROPOSED_EV07_OVERLAY c78c7a0 giữ nguyên làm lịch sử. N1 đã yêu cầu giữ fb57629b nên proposal f1446409 không còn là cấu hình đề xuất hiện hành. Không cài overlay vào runtime. INTEGRATION_PIN hiện tại phải đọc cùng commit bản sửa, không đối chiếu hash hiện tại với hash pin cũ trong báo cáo rồi suy sai là mất nguyên vẹn.

Giữ 16 HOLD_RUNTIME, 2 ATVSLĐ HOLD_REPRODUCIBILITY, BR011/BR015 citation runtime HOLD, C5 INCOMPLETE_FIRST_ATTEMPT, C6 OPEN, X25 chờ xác nhận độc lập. Chưa merge; chưa có acceptance mới của Nhật/Tú.
