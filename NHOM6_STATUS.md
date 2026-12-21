# NHÓM 6 · Bàn giao sản phẩm ngày 21/12/2026

## Theo dõi hiện tại · đợt 16

Mã tích hợp ở nhánh review/n6-product-followup14, nền main f98caa6. Video và ma trận v1.0 được giữ nguyên. Các đợt cũ bên dưới là lịch sử. Xem [kế hoạch hiện hành](docs/superpowers/plans/2026-12-21-n6-followup14.md) để chọn việc tiếp theo.

### Ước lượng công việc theo [phân công](PROGRESS.md)

Mỗi mảng có năm mục ngang trọng số. 2 là đã có minh chứng trong phạm vi nêu, 1 là đã làm một phần, 0 là chưa có kết quả chốt. Đây là cách ước lượng nội bộ theo đầu việc, không quy đổi thành điểm học phần hoặc tỷ lệ đóng góp cá nhân. Chỉ thay số khi có bằng chứng mới.

| Mảng | Hạng mục đã có minh chứng (2 mỗi mục) | Hạng mục còn một phần (1 mỗi mục) | Chưa có kết quả chốt (0) | Tổng |
|---|---|---|---|---|
| N1 | Tách khoản và số lặp · phân loại đa nhãn · cấp ngữ cảnh Clause Graph | Đánh giá M1/M7 · D3/M10 trên bản chốt | — | 8/10 |
| N2 | Kiểm nguồn và phiên bản Dev · đối chiếu hạng Data Graph | Chốt phạm vi luật và địa bàn · tập gold cùng quyền sử dụng · M3a/M4/M5/M8 chính thức | — | 7/10 |
| N3 | Chặn nguồn ngoài ứng viên · đo PII tổng hợp · thử kỹ thuật sáu ca BO-3 cả hai vai | Đo M2/FN/FP và rò PII trên tập độc lập · giải thích đúng vai và chấm độc lập | — | 8/10 |
| N4 | Trích DOCX/PDF · API tạo, lấy, xóa phiên · tích hợp Ollama thật | Đo tải, khôi phục và chi phí · môi trường tái lập cùng CI | — | 8/10 |
| N5 | Chọn vai và tải tệp · duyệt thẻ và nguồn · xuất Word và kết thúc | Chốt đề xuất, sao chép Δ1 · đối chiếu máy thật, bàn phím và Word nhiều trang | — | 8/10 |

Tổng 39/50 (78%). Tăng 1 điểm kỹ thuật sau khi kiểm 6 ca BO-3 × 2 vai. Đủ các chức năng để diễn tập. Chưa nghiệm thu chính thức. Hai lỗi cùng ca kiểm tỷ lệ trên hai phiên bản Python tại [CI 54e8941](https://github.com/sosadsonar/ai-contract-risk-analyzer-pipeline/actions/runs/50741709222) tính một lỗi. Bản sửa fe4438e đã qua kiểm cục bộ.

### Kết quả mới và thứ tự xử lý

1. **P0 · Dữ liệu và tách khoản.** Ở Dev, F1 tách đoạn theo IoU 0,80 là 0,5586 và 0,9066 trên hai cách chuẩn bị của cùng bốn họ tài liệu. Giữ nguyên mẫu số, kể cả 74 đoạn chỉ có dấu hoặc khoảng trắng bị bỏ sót. Duyệt ranh giới trước khi đổi quy tắc. Phương án tách lại theo ký tự lặp tăng ở tập đầu nhưng gây thêm 13 báo nhầm ở tập sau, đã loại.
2. **P0 · Độ đúng.** Trên bộ tổng hợp ở a9b114f, kiểm tự động 12/12 kết quả BO-3, gồm cả ca phải im lặng. Cần xác minh độc lập. Thử nghiệm nhãn có căn cứ sau sửa cho 20 đúng, 0 thừa, 0 thiếu trên 40 quyết định theo vai. Mẫu hẹp đã dùng để sửa lỗi, chỉ có 5 nhãn dương và chỉ 2 nhãn đủ 5 mẫu. Không suy ra macro-F1 M2. Hai ca trích dẫn khác cấp độ cần duyệt.
3. **P0 · Phiên và bảo mật.** Ở a1f3c3b kiểm gửi lặp, xung đột vai, máy bận, mất kết nối, thử lại, kết thúc và hết hạn bằng đồng hồ mô phỏng. Ở 8e50294, hợp đồng tổng hợp mới qua API và Chrome ở hai vai, 25 lượt Ollama mới. Mỗi vai 2 thẻ đúng, đã bỏ thẻ lặp. Kiểm 7 phiên gồm 5 phiên đối chiếu và 2 phiên web, 271 đoạn khớp DOCX trích xuất và 34 lượt dẫn khớp nội dung kho trong cửa sổ khai báo. 30 lượt có danh sách ứng viên lưu để kiểm thêm. Không suy ra độ liên quan, độ kín PII hay an toàn khi triển khai thật.
4. **P1 · Trình bày và vận hành.** Đã kiểm tô sáng, mở căn cứ, sao chép, tải Word và xóa phiên. Chrome ở chiều rộng 390 và 1366 px. Word 16 đọc 6 báo cáo, 21 trang và 27 thẻ. Cần duyệt bố cục nhiều trang, bàn phím và thiết bị thật. Đo thời gian chạy mới riêng với thời gian dùng lại. Bổ sung kiểm tải dài, phân vị độ trễ, giới hạn bộ nhớ và khôi phục trên cấu hình phát hành.
5. **Chốt.** Chọn một bản mã, kho luật, model và cấu hình. Đối chiếu bằng chứng theo BRD/SRS trước khi ký. Cổng tiếp nhận T1 tương đương chỉ cho biết tình trạng đầu vào. Báo riêng các lát 8, 9 và 10, nêu rõ đối chứng tổng hợp. Lệnh M10 mặc định chỉ in tóm tắt. Dùng `--output` với tệp mới để lưu, giữ nguyên bằng chứng gốc.

### Yêu cầu và cách chốt

- [BRD §1 và §8](docs/BRD_AI_Labor_Contract_Risk_Analyzer_v0.6.md) ghi rõ giảng viên yêu cầu Data Graph và Clause Graph. Đã có cả hai. Báo M8 cùng K, cùng đầu vào, bật và tắt Graph, M10 phải có cả liên kết đúng và đối chứng nhất quán. 21 lượt giảm của bảng V2/V3 đã có dấu hiệu từ trước Graph. Chẩn đoán Dev có câu lặp không thay thế T2.
- [BRD §3.3](docs/splitted_docs/BRD/03_3-ben-lien-quan-va-dinh-nghia-rui-ro.md) có sáu tình huống hai vai. BO-3 là tiêu chí riêng cần người phụ trách dữ liệu xác minh. 042/043 là ma trận sản phẩm. Trên 8e50294 dùng lại đúng 247 phản hồi Ollama theo dấu băm từ 5 phiên ở 7bab5b6, gồm một đối chứng. Bốn phiên chính đúng nhãn, mức, loại căn cứ và có/vắng thẻ trên 24/24 dòng, đúng mã căn cứ trên 22/24. Khác độ chi tiết ở Điều 104 cả hai vai. 11/11 cặp thẻ chung có khác biệt theo vai, cần chấm nội dung. Sau thay đổi 151a208, tính lại 6 phép so sánh lương từ đầu ra đã lưu, kết quả giữ nguyên.
- [SRS §12](docs/splitted_docs/SRS/15_12-tieu-chi-nghiem-thu-he-thong.md) và [ngưỡng BRD](docs/splitted_docs/BRD/11_8-3-cac-chi-so.md) là tiêu chí nhóm. Cần ghép minh chứng BR-01–18, FR-01–33, hiệu năng, bảo mật, đánh giá T1/T2 có quyền sử dụng và giải trình giới hạn. Tách mức đồng thuận hai AI khỏi M6 đối chiếu người chấm. Chưa xác minh rubric chấm điểm và quy cách nộp chính thức.
- Chỉ đo lại phép thử có thay đổi đầu vào, mã xử lý hoặc cấu hình liên quan. Lưu mã phiên bản, dấu băm tài liệu, kho luật và model kèm vai và trạng thái tái dùng. Dùng chung một lượt chạy cho kiểm thẻ, nguồn, PII, Word và xóa phiên. Phần đọc lại kết quả chạy ngoại tuyến. Tách đối chứng tổng hợp, Dev và tập kín.

## Đợt 15 · nhánh review/n6-product-followup14

Nhánh chứa bản Admin 7f816ef. Đợt này bắt đầu ở 9387607 sau [CI 50724688373](https://github.com/sosadsonar/ai-contract-risk-analyzer-pipeline/actions/runs/50724688373) lỗi ba ca. Đã sửa thông báo xóa phiên, nhận diện tên ngân hàng và ảnh chụp phiên bản MS-3. Giữ bằng chứng cũ. Tra CI theo đúng SHA mới trước khi tích hợp.

- N1/N4 · Kiểm hai trích đoạn thời hạn và thử việc. Khi thời hạn mâu thuẫn, giữ trạng thái thận trọng. Bổ sung điều kiện về ngày nghỉ, phí chuyển tiền, lương và trách nhiệm bàn giao. Không thay đổi thuật toán xếp hạng.
- N3 · PII 0.13 xử lý định danh xuống dòng và mã số doanh nghiệp. P1 tổng hợp, seed 2026, che 394/394 trường nhạy cảm cao, 350/350 trường thông thường, 175/175 trường nhiễu và giữ 100/100 đối chứng. Chưa kết luận trên hợp đồng thật.
- N2 · Chặn việc làm mất giới hạn thời gian và cờ nghiên cứu khi ghép dữ liệu. Giữ bộ 498 mục cho Dev. Bản nghiên cứu thêm 34 mục thuộc 14 điều, tái dùng 498 vector, chưa duyệt hiệu lực hoặc đánh giá xếp hạng. Chưa đưa bản 532 mục lên máy chủ.
- N1–N5 · Dev dùng Ollama Qwen3.5 4B. Hai biến thể hợp đồng mới 21 ngày và 21 tháng qua cả hai vai, 20 lượt gọi mới. Kiểm API, báo cáo Word và xóa phiên. Không thay giao diện.
- 042/043 hai vai và một đối chứng đổi ngày trả lương dùng 247 lượt gọi mới trước sửa. Sau sửa dùng lại 246 phản hồi trùng nội dung yêu cầu và gọi mới 1 lần. Bốn phiên chính khớp 24/24 dòng về có hoặc vắng thẻ, nhãn, mức và loại căn cứ. Có 23 đề xuất, không thừa thẻ. Khớp chính xác cả mã nguồn 22/24 dòng. Hai vai ở 042 mục 7.5 dẫn khoản 1 Điều 104, đặc tả ghi cả Điều 104. Giữ nguyên tiêu chí chấm. Đối chứng còn 5 thẻ.
- Chốt tiếp theo cần duyệt sai khác nguồn, Δ1, snapshot luật và cấu hình máy. Chạy độc lập trên một bản chốt, tắt tái sử dụng phản hồi. Đo FN/FP, D1/D2 và đánh giá thủ công theo kế hoạch có phân quyền. Kết quả nhiều mốc ở trên chưa đủ duyệt phát hành.

## Đợt kiểm tiếp theo từ 7f816ef

Bản Admin đi đúng hướng của đặc tả, tách kết quả thử, nguồn dữ liệu và giới hạn. Phần nghiệm thu Ollama còn thiếu đã được kiểm tiếp. Gói 12 có 211/212 tệp khớp checksum khi đọc lại, riêng START_NHOM6.cmd khác dấu băm. Giữ gói cũ để truy vết.

- Sửa mất thẻ bất lợi ở vai người lao động khi tỷ lệ lương thử việc trên sàn nhưng dưới mức hưởng đủ. Chỉ dùng tỷ lệ được trích từ hợp đồng. Hợp đồng ngắn hạn và điều kiện thử việc khác đi theo luồng kiểm tra ngữ cảnh.
- Phân biệt hướng dẫn nhận việc với khai báo ngày tuyển dụng cũ. Ngày cũ ghép trong đoạn lương không được bỏ qua trạng thái xem xét tại bước xác minh căn cứ. Truy vấn đặt cọc đơn nghĩa trong Dev không phụ thuộc số tiền. Giữ nguyên bộ xếp hạng và phân loại.
- Giữ đề xuất thương lượng dưới tiêu đề trung tính, gồm tỷ lệ thập phân. Giao diện không đổi. PDF mới qua Chrome 390 × 844, mở căn cứ, sao chép, Word và kết thúc.
- 146 ca kiểm tra chọn lọc đạt. Chưa phải toàn bộ CI. Ollama thật kiểm hai vai trên bảng định danh với 92%/72%, hợp đồng mới 91% cùng đặt cọc và PDF lương. Có dùng phản hồi lưu theo digest ở lượt sửa. Không suy ra mức che mọi PII.
- [Snapshot 14](docs/decisions/N6_SNAPSHOT_VALIDATION_14.json) giữ 498 mục, 484 mục trong cửa sổ hiệu lực khai báo tại 21/12/2026. Câu cũ khoản 4 Điều 53 đóng ngày 30/06/2026 theo [NQ 66.18, PL I.4 C.II](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/5/66.18-3.pdf#page=15) và [Điều 7](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/5/66.18-nqcp-1.signed.pdf#page=4). Runtime từ chối snapshot còn khai báo câu cũ này hiện hành. Chưa nạp căn cứ thay thế, ca thuê lại lao động cần xem xét. Vẫn đọc được bản cũ ngoại tuyến.
- Trong dữ liệu thử, khoản 5 Điều 177 gắn lại tiêu đề điều, tạo một vector, giữ 497 vector nguyên byte. Trên 71 câu có nhãn cho trước, đích từ 70/71 lên 71/71 Top 8. Khoản 5 Điều 177 lên hạng 2, khoản 12 Điều 34 từ hạng 1 xuống hạng 2. Không dùng thay D1/D2 hoặc điểm chính thức.

## Phần cần phối hợp

- Đã nhận đủ dữ liệu MS-C của Tú. [Bộ kiểm bàn giao](evaluation/nhom6/graph_delivery.py) đối chiếu bốn nhóm với báo cáo 20/12. 21 lượt tụt Graph ON đều có hạng thấp hơn khi so V3 OFF với V2 OFF, trong đó một lượt V3 ON giảm thêm hai hạng so với V3 OFF. Ba lượt rời Top 8 đã thiếu đích ở V3 OFF. Hạng ngoài 8 được coi là không quan sát được. Cần kiểm truy vấn, nhãn, các thành phần xếp hạng và tập ứng viên trước khi thay đổi Graph. Giữ danh sách ID và kết quả theo từng ca ở máy được phép. Đây là số đo V2/V3 có chung câu giữa bản chuẩn và runtime.
- Nhóm chốt [phạm vi Δ1](docs/decisions/N6_LOCAL_REVIEW_DELTA1.md). Kết quả v1 vẫn mặc định. Đề xuất và sao chép thuộc bản Dev với view=draft cho result và export. Không đưa lời khuyên vào giải thích.
- N4 dùng [hướng dẫn backend](backend/README.md). Dev hỗ trợ gửi lại cùng khóa khi mất phản hồi 201. Các hồ sơ demo/eval giữ mặc định cũ trừ khi bật UPLOAD_REPLAY_ENABLED với một worker. Biên nhận chỉ còn trong tiến trình. Sau khi khởi động lại hoặc tải lại trang, không bảo đảm khôi phục được.
- N2 và người duyệt xem [kết quả kiểm hai bộ luật nháp](docs/decisions/N6_SNAPSHOT_VALIDATION.json). Mỗi bộ có 498 mục. Bộ trước mốc có hạn cuối 28/02/2027. Bộ sau mốc 01/03/2027 chỉ dành cho nghiên cứu, theo [Luật 52/2026/QH16](https://vanban.chinhphu.vn/?docid=220665&orggroupid=1&pageid=27160). Bộ sau tái dùng 491 vector và tạo 7 vector mới. Cần kiểm địa bàn năm 2027. Bản ghi chỉ chứa số liệu và dấu băm. Kho luật, chỉ mục, tệp phụ lục, dữ liệu đánh giá và log nội bộ không nằm trong lần đẩy này.

## Bằng chứng và giới hạn

- Đợt 12 đã kiểm Ollama thật, DOCX, PDF, đổi vai và đối chiếu 10 báo cáo Word trên dữ liệu tổng hợp. Đây là bằng chứng của bản trước.
- Đợt 13 đã kiểm các ca thay đổi. Chromium với FastAPI dùng đầu ra thử nghiệm xác nhận 4 POST chỉ tạo 2 phiên sau khi làm mất 2 phản hồi 201. Kết thúc còn 0 phiên. Đã kiểm TypeScript, Vite thường và draft. Bảng DOCX mới đã qua trích xuất và che bốn trường định danh trước khi gửi mô hình.
- Có 5 kiểm thử cũ thất bại cả ở mốc nền tích hợp. Đã cập nhật riêng các kỳ vọng về nguồn, số điều suy diễn và liên kết chéo theo quy tắc hiện hành, thêm đối chứng âm và dương. Nhóm kiểm liên quan đạt 22/22.
- Tại mốc 13 còn chờ lượt Ollama thật, đã kiểm tiếp trong đợt 14. Chưa có kết luận toàn bộ CI, dữ liệu phát hành hoặc nghiệm thu cuối. Không đưa kết quả Dev vào điểm chính thức.
