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


## Review lại ngày 11/12/2026 — xử lý cục bộ

Nhật đã review [Data #36, bản d19d8b6](https://github.com/24021368-DucAnh/ai-contract-risk-analyzer/pull/36#pullrequestreview-6292692609) và [Pipeline #50, bản 5ab9527](https://github.com/sosadsonar/ai-contract-risk-analyzer-pipeline/pull/50#pullrequestreview-6292692175). Chưa thấy phản hồi của Tú lúc kiểm tra. Các nhận xét này là review kỹ thuật của N1, chưa phải nghiệm thu pháp lý hay chữ ký C6/X25.

Đã sửa phần N2 tự xử lý:

- Thêm PyYAML 6.0.4 vào yêu cầu CI; chỉ miễn lỗi dòng trống cuối file cho nhóm TXT hợp đồng giả, giữ nguyên byte và hash của cả 12 văn bản.
- Sửa dấu phân cách nhãn Clause của N2COV-010/023 thành dấu chấm phẩy; bộ kiểm xác thực từng nhãn trong danh sách 12 nhãn. Test dùng cùng bộ nhãn hợp lệ để phân biệt đúng dấu phẩy và dấu chấm phẩy.
- Đổi metadata Điều 7 của nhóm G2 từ TARGET thành S07. Target thật vẫn là S05; không đổi nội dung, span hay 9 biến thể có kiểm soát.
- Cập nhật manifest, đích của 8 yêu cầu review và đích review trong trạng thái hiện hành. Giữ mã kiểm cũ dưới mục lịch sử; thêm kiểm tra phát hiện trạng thái trỏ nhầm manifest. Các receipt 41/54 test và manifest f06c/9312 là bằng chứng của bản trước sửa, không phải kết quả của bản mới.
- Pipeline bỏ PROGRESS.md khỏi allowlist/pin; fixture portable tính hash từ file vừa copy để lỗi checksum cũ không che lỗi metadata cần kiểm. Bộ kiểm thật vẫn giữ các pin code, corpus và prompt.

CHECK_POLICY ghi lại hash cũ/mới và review yêu cầu sửa hai ô CSV; các nguồn, annotation và quyết định đánh giá khác không đổi. Không biến kết quả test thành nhãn Gold hoặc xác nhận pháp lý.

Nhật đã báo kiểm hash, offset, 9 biến thể và parser của 12 bản trên d19d8b6; N2 không chạy lại phần đó. G3 **chưa dùng đánh giá Clause/Risk** vì parser gộp Phụ lục 1 vào Điều 13; phần parser thuộc N1. Placeholder cho 0 PII span nên batch này **không chứng minh masking**. Corpus 49 node vẫn DRAFT; tách khoản/điểm và nối dòng còn chờ, chưa đưa vào retrieval, label map hoặc edges.

Nhật đã xác nhận các sửa prompt, Graph, signoff và PPE của Pipeline trong phạm vi review N1. Không chạy lại 468 so sánh hay các bộ test cũ đã xong. Gitlink vẫn giữ nguyên, chưa tự tích hợp Data 34dea22.

Giữ nguyên: 16 HOLD_RUNTIME; 2 ATVSLĐ HOLD_REPRODUCIBILITY/STOP; BR011/BR015 citation HOLD; C5 INCOMPLETE_FIRST_ATTEMPT; C6 OPEN; X25 PENDING_INDEPENDENT_SIGNOFF; NĐ 293 ngoài runtime. Dữ liệu vẫn PROVISIONAL/AI-assisted. Không mở T1/T2, sửa Gold/RC02/main, chạy model/scorer/D3, push hoặc merge. Gói Điều 29 ở eda143c vẫn chỉ cục bộ, không đưa thêm khoảng 30 MB nguồn lên PR trong lượt này. Không đăng thêm bình luận lẻ.
