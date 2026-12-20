# A06–A07 và Ground Truth v1 · Bàn giao Dev

> [A07–A10 · Khóa Dev ngoại tuyến cho B01](../evaluation/milestone_a_v1/README.md) · 20/12/2026. Đủ 30 tệp D1/D2. TF-IDF D2 Top 5 OFF → ON 5 → 5/30, N2 OTHER 8 → 8/30. Qwen Dev50 29 → 29/50. 250 nhãn cục bộ chỉ là đề xuất. Chưa có oracle D2, Gemini hay xác nhận B08.

**GT06–GT07 đã khóa ở mức Dev ngày 20/12/2026.** Chủ dự án chốt PROVISIONAL_DEV sau hai lượt duyệt mù bằng AI. Không có xác nhận Gold của con người. GT02/A07 đã nhận nguồn D1/D2. Chưa có họ nguồn độc lập cho B08.

## Dev50 v1

- [Biên bản khóa](dev50_v1/lock.json) ghim ba nguồn query, ngày, V2, cấu hình, chính sách ngữ cảnh, các ngoại lệ và hash hồ sơ duyệt. [Đáp án riêng](dev50_v1/references.json) giữ nguyên byte bản chốt. [Hướng dẫn chạy](../RETRIEVAL_BENCHMARK.md) và [kết quả](../MILESTONE_A_BASELINE.md).
- Hai lượt AI thống nhất 50 đích chính và 8 ca hoãn. 18 chênh lệch phụ giữ trong [hồ sơ nội bộ](../../reports/evaluation/retrieval/gt_v1/blind_ai_v1/README.md), không chấm. Bộ này chỉ dùng phát triển offline, không thay Gold D1/D2, không dùng cho B08. 38 nhóm tình huống cùng họ AI. P giữ nhóm D gốc, G có 6 nhóm khác.
- Không có span hoặc ID lỗi chèn trong các vignette. Kiểm tra giới hạn trong Dev được phép, không mở tập giữ lại để xác minh trùng chéo. Không suy ra đã có nguồn độc lập. Giữ nguyên bản khóa khi sửa dữ liệu, tạo phiên bản khác và đối chiếu theo ID.

## A06 · Phần bổ sung

[Đầu vào](queries.json) và [đề xuất riêng](references.json) bổ sung cho [Synthetic v1](../fixtures/retrieval_synthetic_v1/README.md). Giữ nguyên fixture cũ. P001 và P002 đổi điều kiện so với D001 và D017. P003 và P004 cần thêm ngữ cảnh so với D006 và D014. Cả bốn giữ nhóm gốc, chỉ dùng cho Dev phát triển, đã đo trong Dev50. Căn cứ liên quan có thể giống nhau dù kết luận khác nhau. Không dùng kết quả retrieval để gán kết luận vi phạm.

| Hạng mục | Kết quả |
|---|---|
| Dev cũ | 40 ca trong 32 nhóm, gồm 8 biến thể. Cả 32 đích có hiệu lực ngày 08/12/2026. 28 đích có ánh xạ bất kỳ, 32/40 ca có ánh xạ đúng nhãn cung cấp. |
| Đối chứng | 4 thiếu dữ kiện, 4 thiếu quy định trong V2. Giữ ngoài Recall, chưa có nhóm nguồn riêng. Kiểm INSUFFICIENT_EVIDENCE ở pipeline khi thích hợp, không yêu cầu Top 8 rỗng. |
| Độ phủ | Dev40 thiếu LEAVE, TRAINING và OTHER. Lô G bổ sung hai ca mỗi nhãn. Ưu tiên rà kho và nguồn độc lập cho các chủ đề thiếu trước khi soạn tiếp. OTHER còn dùng làm đối chứng độ nhạy. |
| Lô duyệt | 58 phiếu gồm 52 phiếu ban đầu và 6 phiếu bổ sung. Không suy ra 58 quan sát độc lập. |

Khi đo sau duyệt, chỉ chuyển query đã che, nhãn và ngày vào retriever. Với P003–P004, đã khóa cách ghép context trước query bằng một LF. Không tự suy span cho tình huống giả lập. So khớp duy nhất ID chính sau OFF/ON. Không đổi đích khi thiếu kho. Đích đã khóa nhưng thiếu hoặc hết hiệu lực vẫn tính trượt. Chưa xử lý xong nhiều đích thì hoãn trước khóa.

## GT01–GT07 · Hồ sơ cục bộ

[Thư mục bàn giao](../../reports/evaluation/retrieval/gt_v1/) nằm ngoài Git. Xem [gaps.md](../../reports/evaluation/retrieval/gt_v1/gaps.md) để lấy danh mục còn thiếu và đối chiếu hồi quy. Chỉ giao bản sao thư mục review cho từng người duyệt. Không gửi kèm trang này, mã nối, đáp án hoặc kết quả. Người đã xem đáp án không tham gia lượt mù tương ứng.

- GT01–02 dùng inventory.csv, required.csv và history.csv. Đã nhận 30 tệp sau mốc kiểm kê. Hai tham số duyệt nhãn D2 tách riêng.
- GT03 dùng coverage.csv. Các nhóm có thể giao nhau. Không cộng tổng các nguồn.
- GT04–05 dùng review/cases.json, review/decisions.csv và hướng dẫn đi kèm. Tú chỉ định người xác minh, người phân xử và người giữ tập độc lập nếu có.
- GT06–07 giữ private/key.csv và private/draft.json làm lịch sử trước khi khóa Dev50. Chưa thể kiểm tra span, mask, lỗi trùng và quan hệ cha con D1/D2. Không đưa ca chưa duyệt vào phép đo Gold.

Đã kiểm tra NFC, liên kết mã, hash nội dung đích và phiên bản V2, không mở Test, T1 hoặc T2. Kiểm tra đổi đáp án không đổi hạng dùng test X-25 và Dev50. Không đổi mặc định, corpus hoặc submodule. Xem [baseline](../MILESTONE_A_BASELINE.md) và [quy trình GT](../../plan/RETRIEVAL_GROUND_TRUTH_2026-12-19.md).

## Bổ sung sau kiểm kê N2

### Dữ liệu nội bộ dùng offline

Các bản sao nằm trong evaluation/fixtures/n2_exact5/ và được Git bỏ qua. Máy khác cần nhận gói nội bộ riêng. Không có bước đọc archive hoặc thay đổi runtime.

- [guidance](../fixtures/n2_exact5/guidance/) chứa workbook 23 câu cùng các chỉ mục, mapping và cạnh đề xuất. Sheet probe chứa cả đầu vào, đích và hạng đã xem. Không đưa nguyên bảng vào retriever hoặc phiếu mù.
- [diagnostics](../fixtures/n2_exact5/diagnostics/README.md) gồm [đối chiếu V2](../fixtures/n2_exact5/diagnostics/probe_v2.csv), [truy vết Exact5](../fixtures/n2_exact5/diagnostics/exact5_trace.csv) và [danh sách chờ rà](../fixtures/n2_exact5/diagnostics/alert_queue.csv). Đây là kết quả hồi quy đã lưu. Không cộng thêm vào số mẫu Dev độc lập hoặc nạp đề xuất vào V2.

### Lô coverage_dev_v1

[6 đầu vào](coverage_dev_v1/queries.json) và [đáp án đề xuất riêng](coverage_dev_v1/references.json) bổ sung hai ca mỗi nhãn LEAVE, TRAINING, OTHER. Các đích khác Dev cũ và X-25. Một agent soạn đề xuất không xem hạng, sau đó đối chiếu với kho V2. Cùng họ AI, chưa xác minh độc lập. Nhãn phản ánh chủ đề tình huống, không yêu cầu trùng label_map. Đã đo Dev50. Không dùng để kết luận pháp lý hoặc thay D1/D2.

1. Đã nhận gói tại vùng hạn chế theo [required.csv](../../reports/evaluation/retrieval/gt_v1/required.csv). Lấy hai tham số oracle D2 riêng nếu có. Không đưa hợp đồng vào Git.
2. Khi cần xác minh Gold, giao riêng [6 phiếu mù](../../reports/evaluation/retrieval/gt_v1/coverage_dev_v1/review/) và [52 phiếu cũ](../../reports/evaluation/retrieval/gt_v1/review/) cho người xác minh. Không gửi kèm tài liệu này. Giữ biên bản hai lô tách biệt.
3. Khóa từng bản duyệt, đối chiếu bất đồng, kiểm quyền, nguồn, nhóm và căn cứ trước khi khóa Gold riêng. Lấy họ nguồn độc lập khác cho B08 nếu có. Không ký thay người duyệt.
4. Chạy A07 khi đủ nguồn, A08 sau khi chốt đầu vào và nguồn nhãn, dùng bảng Exact5 đối chiếu A09 trước A10. Báo Qwen riêng nếu dùng, không quy đổi thành kết quả Gemini.
