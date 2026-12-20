# Milestone B · Dev ngoại tuyến · C-12b, C-13

**Đã đóng B ở mức Dev ngoại tuyến với candidate_fast. Cấu hình gồm RRF + tiêu đề + N2 OTHER + giữ hai backup.** Ở Graph ON, phương án này tìm thêm 18 lỗi D2 so với B01 và 15 so với N2, không mất lỗi nào của hai đối chứng ở cả hai ngưỡng. Còn 7 lỗi ngoài Top 8. Chưa đủ bằng chứng đổi mặc định.

### Kết quả trên cùng đầu vào A10

Mỗi ô là số trúng OFF → ON. Cột được/mất so với B01 tại ON, tách riêng @5 và @8. Tất cả 14.672 danh sách từ 28 cấu hình × 262 đầu vào theo từng chế độ nhãn và phân đoạn × 2 chế độ Graph khớp giữa hai đợt về ID, thứ tự, hạng và fallback. Các đầu vào này có lặp ca giữa điều kiện, không cộng mẫu số.

| Nhóm | B01 @5 | N2 @5 | Ứng viên @5 | B01 @8 | N2 @8 | Ứng viên @8 | Được/mất @5 | Được/mất @8 |
|---|---|---|---|---|---|---|---|---|
| D2 /30 | 5→5 | 8→8 | **23→23** | 6→5 | 9→8 | **24→23** | +18/−0 | +18/−0 |
| D2 runtime /30 | 7→6 | 7→6 | 19→19 | 8→7 | 8→7 | 20→19 | +13/−0 | +12/−0 |
| D1 /14 | 4→5 | 4→5 | 7→7 | 4→8 | 4→8 | 7→8 | +3/−1 | +0/−0 |
| Dev50 AI /50 | 37→36 | 37→36 | 40→40 | 39→37 | 39→37 | 44→41 | +6/−2 | +5/−1 |
| Dev50 Qwen /50 | 29→29 | 29→29 | 36→36 | 30→30 | 31→30 | 39→38 | +9/−2 | +9/−1 |
| X-25 PROVIDED /5 | 5→5 | 5→5 | 5→5 | 5→5 | 5→5 | 5→5 | 0/0 | 0/0 |

- D2 @5 ON theo bốn nhóm nguồn tăng từ 4/1/0/0 ở B01 và 6/1/1/0 ở N2 lên 7/7/4/5. Mức tăng hiện diện ở cả bốn nhóm. Cùng nguồn huấn luyện và quy mô nhỏ giới hạn khả năng suy rộng. Mức 23/30 (76,7%) còn cách mốc tham chiếu 27/30 bốn ca. Phân đoạn runtime làm giảm thêm bốn hit ròng.
- Dev50 AI @5 ON cứu D002, D003, D005, D014, D031, D039. Mất D016 xuống 8 và D024 ra ngoài 8. Qwen cứu D009, D014, D027, D028, D030, D031, D039, G004, G005. Mất D016 xuống 8 và D015 ra ngoài 8. Một ca D1 xuống 7. Danh sách chi tiết D1/D2 giữ cục bộ.
- RRF chưa giữ chỗ mất 7 ca D2 @5 khi bật Graph và không cứu ca nào. Bảo vệ đủ hai chỗ khiến Top 5 trùng OFF nếu đủ ID. Đổi lại mất cơ hội Graph cứu một ca D1 và một ca Qwen của RRF. Chính sách này vẫn cho Graph cạnh tranh ba chỗ cuối. Đích D024 ở vị trí 6 OFF bị đẩy ra khỏi 8 ON với nhãn AI. Cần cân nhắc riêng @8 khi đánh giá bước sinh rủi ro.
- So với RRF + hai backup (22/30), N2 giúp giữ thêm một ca D2. Tiêu đề không tăng D2 trên tổ hợp này, nhưng cải thiện Dev50 AI và Qwen. Đây là lựa chọn thăm dò trên Dev, chưa phải xác nhận khả năng tổng quát hóa.

### Độ trễ và fallback

Đợt 28 cấu hình có 0 fallback. p50/p95 D2 ON tính bằng ms lần lượt là 11,59/15,51 với B01, 13,96/16,65 với N2 và 1,85/14,77 với ứng viên. p95 ứng viên trên D1 runtime đạt 22,37→22,64 ms, vượt giới hạn 20 ms ở đợt này dù đợt đầu dưới ngưỡng. p95 dao động theo tải máy, có chạy kiểm thử trong một phần đợt đo lại. Không dùng kết quả này để cam kết hệ số tăng tốc.

**Ưu tiên candidate_fast cho lần xác nhận tiếp theo.** [Chạy lại bốn cấu hình và đối chiếu từng ca](RETRIEVAL_BENCHMARK.md#milestone-b--tái-lập-so-sánh-trên-dev-ngoại-tuyến). Tính sẵn đóng góp BM25 cho từng từ của kho luật theo ngày, cộng lại theo đúng thứ tự từ truy vấn. Không thay nhánh N2. Cả 524 danh sách của candidate_fast khớp candidate, gồm cả thứ tự, hạng và cờ fallback. Chi phí dựng bảng và bộ nhớ tăng thêm nằm ngoài đo retrieval nóng, chưa đo riêng. Không có embedding hoặc SQLite.

| Đợt đo lại, ms OFF → ON | D2 p50 | D2 p95 | D1 runtime p95 | p95 cao nhất mọi nhóm | Fallback |
|---|---|---|---|---|---|
| B01 | 13,36→13,74 | 15,81→15,80 | 33,35→30,90 | 33,35 | 0 |
| N2 | 13,57→13,63 | 15,53→16,97 | 34,63→34,41 | 34,63 | 0 |
| candidate | 1,98→2,09 | 13,68→14,34 | 23,15→23,45 | 23,45 | 0 |
| candidate_fast | 0,57→0,74 | 14,68→15,40 | 0,94→1,11 | **17,72** | 0 |

D2 p95 không giảm so với candidate vì nhánh OTHER vẫn gọi N2 nguyên bản. Lợi ích chính là D1 runtime và trung vị D2. Chạy lại bằng cách truyền hai tên candidate candidate_fast. Thư mục 28 cấu hình có trước khi thêm tùy chọn này, lệnh đầy đủ hiện chạy 29 cấu hình.

## B01

Khớp A10, không có fallback. OFF → ON, số trúng @5 và @8 lần lượt là D2 5→5 và 6→5, N2 8→8 và 9→8, AI 37→36 và 39→37, Qwen 29→29 và 30→30, X-25 PROVIDED 5→5 ở cả hai ngưỡng. Đối chiếu hash pool A07, ID theo thứ tự với báo cáo Dev50 AI, OTHER và X-25, hạng từng ca Qwen theo lock. A10 không lưu pool Qwen.

## B02

BM25 đạt D2 24→23, nhãn 3→3 ở Top 5. BM25 mất một ca X-25 và không trúng D1 Top 5. Hai nhánh vẫn tính cả hai tín hiệu để so sánh cùng chi phí, đặt trọng số còn lại bằng 0, hòa điểm kể cả 0 dùng ID tăng dần. Danh sách độc quyền trong báo cáo cục bộ.

## B03

50/50 đạt D2 6→5 còn 30/70 đạt 21→15, giữ X-25. Với 30/70, Graph làm giảm ròng 6 ca D2, cần thử giữ backup. Delta từng nhãn kể cả OTHER ở summary của mỗi tệp, ca đa nhãn góp một lần cho từng nhãn.

## B04

RRF đạt D2 22→15, D1 7→8 và X-25 5→5. Mỗi nhánh tối đa 15 ID khác nhau có điểm dương, hòa theo ID tăng. Cộng 1/(60+hạng) rồi nhân 61/2 để đưa điểm Graph về [0,1]. Nhánh trống đóng góp 0, cả hai trống trả rỗng. Cắt 8 trước Graph.

## B05

Tiêu đề lấy từ dòng đầu nút Điều cùng phiên bản và ngày còn hiệu lực, chỉ ghép vào chỉ mục. Với 30/70 tăng D2 ON từ 15 lên 16 nhưng AI và Qwen mất một hit @8 ON. N2 xử lý riêng nhãn đầu OTHER, 30/70 cho phần còn lại đạt 17, thêm tiêu đề đạt 18. RRF có và không tiêu đề đều đạt 15.

## B06

Tách hint nhãn, keywords giấy tờ và context chức danh duy nhất trong Clause Graph cùng tài liệu. Không thay offset hay đầu ra classifier. Keywords đổi truy vấn một lỗi D2 ở cả hai cách phân đoạn, không đổi số hit. Hai nhánh còn lại không kích hoạt trên tập khóa. Không suy ra hiệu quả trên thử việc từ ca kiểm thử cơ chế.

## B07

Giữ 0/1/2 backup sau ba seed cho RRF đạt D2 ON 15/20/22, D1 8/7/7. Với hai backup, Graph vẫn có thể thay hạng 6–8. RRF + N2 + hai backup đạt 23, thêm tiêu đề vẫn 23 và tăng AI, Qwen mỗi nhóm một hit. Giữ nguyên giới hạn 4 láng giềng, 2 con và một hop.

## B08 · Chốt lựa chọn Dev

**Đóng Milestone B ở mức Dev ngoại tuyến ngày 20/12/2026.** Chủ dự án cho phép bỏ qua điều kiện xác nhận độc lập để đóng Dev. Chưa có tập khác họ nguồn khóa trước tuning. Không tính đây là nghiệm thu hay bằng chứng tổng quát hóa. Giữ B01 trong production và chưa mở C.

Chốt phiên bản thử nghiệm B v1 là candidate_fast. 28 cấu hình ban đầu gồm đối chứng, biến thể trọng số, hợp nhất thứ hạng, ngữ cảnh, Graph và tổ hợp. Lượt đo đầu giữ để đối chiếu độ lặp lại và độ trễ. Biến thể thứ 29 tối ưu thời gian của candidate, có cùng hạng. Chọn vì giữ X-25 và toàn bộ hit D2 ON của cả hai đối chứng, tăng trên cả bốn nhóm nguồn và đạt giới hạn p95 retrieval trong lượt kiểm tra cuối.

## B09 · Pipeline D2 ngoại tuyến hai vai

[Runner B09](../scripts/b09_dev.py) · [Cách kiểm tra B09](A10_HANDOFF.md). Chạy bằng lệnh python -B scripts/b09_dev.py trong môi trường bên dưới, có psutil. Graph ON. Mỗi tài liệu chạy cả hai vai, chỉ chấm lỗi đúng trường role trong injection gốc, 15 + 15 = 30. Không dùng cặp dòng lịch sử để suy vai.

| Phương án | Vai | M5 | M8 @5 | @8 | M3a | Đúng lỗi và đích | p50/p95 ms mỗi tài liệu |
|---|---|---|---|---|---|---|---|
| B01 | Người lao động | 14/15 | 2/15 | 3/15 | 18/18 | 2/15 | 303,85 / 336,23 |
| B v1 | Người lao động | 14/15 | 9/15 | 9/15 | 30/30 | 8/15 | 88,71 / 99,20 |
| B01 | Người sử dụng lao động | 15/15 | 4/15 | 4/15 | 6/6 | 4/15 | 301,38 / 341,80 |
| B v1 | Người sử dụng lao động | 15/15 | 10/15 | 10/15 | 18/18 | 10/15 | 88,85 / 99,69 |

- Bắt đầu từ canonical D2 đã ghim để bảo toàn offset. Thay bước nhận dạng và trích xuất tệp bằng dữ liệu trong RAM. Chạy pipeline từ kiểm tra phạm vi, mask, phân đoạn runtime, TF-IDF A10, retrieval đến final_result_v1. Bộ phát hiện rủi ro dùng quy tắc Dev có sẵn của SourceGroundedDevProvider, chỉ chọn từ ứng viên. Không đánh giá chất lượng đọc PDF/DOCX hay LLM sản phẩm.
- M5 ghép lỗi với đoạn runtime có giao lớn nhất duy nhất, đúng vai và nhãn sau ánh xạ M5, mỗi dự đoán chỉ dùng một lần. M3a đếm từng lượt trích dẫn cuối thuộc ứng viên của đoạn và còn hiệu lực, kể cả cảnh báo ngoài lỗi chèn. B v1 đạt 48/48. Thước đo liên quan riêng đòi hỏi đúng cả lỗi và ID đích, tăng 6→18/30. Chưa có người thẩm định nội dung giải thích. Còn 11 lỗi thiếu đích Top 8 và một lỗi có đích nhưng không phát hiện đúng.
- Một lượt làm nóng và ba lượt đo trên bốn tài liệu mỗi vai, 12 mẫu mỗi hàng. Hạng và số đếm ổn định. Không fallback, không gọi LLM, chi phí API bằng 0. Đỉnh bộ nhớ cả tiến trình Windows 241,14 MiB, không tách theo cấu hình. Giới hạn 20 ms áp dụng riêng retrieval từng truy vấn.

## Phạm vi và cách chạy

- [A10](milestone_a_v1/lock.json) · V2, 192 mục, 71 cạnh. D1/D2 ngày 12/11/2026, Dev50 và X-25 ngày 08/12/2026. D1 học TF-IDF từ 183 nhãn. 30 lỗi D2 theo 8/8/7/7, mỗi injection chỉ tính một lần. Gold ở D2 chỉ ranh giới và đích, không có oracle nhãn. Không đọc bảng đề xuất. Dev50 gồm 50 ca, 38 nhóm, không tính CI độc lập. OTHER ép toàn bộ là phép thử độ nhạy.
- CPU DEV01, một lượt làm nóng rồi ba lượt đo từng ca và chế độ, p50 và p95 nội suy từ tất cả mẫu trong nhóm. Không tính nạp kho, dựng Clause Graph, phân loại hoặc truy vết. Ngân sách p95 20 ms. Không gọi LLM, không mất phí API. Dùng lại nhãn [Qwen](milestone_a_v1/qwen_dev50.json). Không đánh giá Test.
- B01 và N2 cùng dùng BaselineRetriever trong repo, dựng BM25 mỗi truy vấn. Các biến thể tự xây dựng dùng lại chỉ mục V2 theo ngày trong RAM sau warmup, trừ truy vấn chuyển cho N2. Dòng cached giữ 70/30 và đối chiếu ID với B01 để tách hiệu ứng cache. Không gán toàn bộ chênh lệch thời gian cho RRF.
- [Hướng dẫn tái lập và 28 cấu hình](RETRIEVAL_BENCHMARK.md#milestone-b--tái-lập-so-sánh-trên-dev-ngoại-tuyến) · [Kiểm tra A10 và bàn giao](A10_HANDOFF.md). Runner dựng A07 trong bộ nhớ và so hash của bốn nhóm X25, Dev50. Chỉ cần gói Dev nội bộ và checkout đúng phiên bản. Sau khi thiết lập môi trường, chạy bốn cấu hình bằng lệnh sau.

```powershell
python -B scripts/b_dev.py candidate candidate_fast
```

Mở README.md, changes.md và manifest.json trong thư mục kết quả vừa tạo. JSON từng cấu hình chứa hạng, ID, cạnh được nhận có đích trong danh sách cuối nếu Graph đổi thứ tự, fallback, mẫu ms và delta theo nhãn. Có thể có nhiều cạnh cùng đích. Không lưu câu truy vấn. Không đưa chi tiết restricted vào Git.

Tên lex70 là 30% nhãn, 70% BM25. combined dùng lex70 kèm tiêu đề và N2 cho OTHER. n2mix2 bỏ tiêu đề và giữ hai backup. reserve dùng 70/30. Hậu tố 1 hoặc 2 ở các biến thể Graph chỉ số backup được bảo vệ. candidate dùng RRF kèm tiêu đề, chuyển riêng OTHER sang N2, giữ hai backup cho cả hai nhánh. Khi tắt Graph, backup không có tác dụng.
