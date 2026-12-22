# N3 · Retrieval và Risk trên Dev

Ngày 22/12/2026. Mã gốc `8cc3ee3`. Các số dưới đây dùng để phát triển. Chưa mở Gold độc lập.
Cách đọc các mốc trong [báo cáo final](N3_FINAL_N2.md)

## Data23 · Gemini trước và sau

N3-lite-B → N3-lite-C ngày 22/12/2026, cùng Gemini 3.5 Flash Lite, V2 192 mục, Graph ON, nhiệt độ 0 và bộ chấm N2. Hai lượt đều đủ 36 phiên. Prompt Risk đổi từ `390cae84` sang `bfc935ab`. B dùng lại phân loại ở 15 phiên. C dùng cache nhãn điều khoản của B cho toàn bộ 36 phiên, luôn gọi Risk riêng theo vai. Đây là phép đo Dev có dùng cache. Không suy ra độ trễ toàn luồng.

| Vai · chế độ | TP/FP/FN trước → sau | Macro-F1 | Micro-F1 | FNR |
|---|---|---:|---:|---:|
| NLĐ · actual | 80/7/25 → 94/5/11 | 81,00 → 91,13% | 83,33 → 92,16% | 23,81 → 10,48% |
| NSDLĐ · actual | 36/5/69 → 82/5/23 | 38,40 → 83,43% | 49,32 → 85,42% | 65,71 → 21,90% |
| Gộp · actual | 116/12/94 → 176/10/34 | 64,92 → 87,49% | 68,64 → 88,89% | 44,76 → 16,19% |
| Gộp · supported | 69/11/141 → 91/7/119 | 36,41 → 47,67% | 47,59 → 59,09% | 67,14 → 56,67% |

Mốc C gọi 44 lần, loại 8 phiên HTTP 503, không gặp 429. Số thẻ thiếu căn cứ tăng từ 48/122 lên 87/180. Không thấy ID ngoài ứng viên hoặc ngoài hiệu lực sau lọc ở C. Vẫn cần chấm độ liên quan từng nguồn. Còn 7 FN về nghỉ và 7 FN về chấm dứt, báo trước. Kết quả đo cả nhóm thay đổi, chưa tách tác động từng câu prompt.

## N3-lite-D · Bổ sung căn cứ sau Risk

Ngày 22/12/2026, chạy mới 36/36 phiên bằng Gemini 3.5 Flash Lite, cache phân loại B, chỉ mục V2 lượt đầu và V3 DRAFT 372 mục cho bước bổ sung. Không nối 8 phiên pilot. Có 67 lượt gọi, 9 lần lỗi HTTP 503 đã thử lại thành công. Trong 36 phiên hợp lệ, 21 phiên gọi bổ sung và 15 phiên chỉ gọi Risk lần đầu.

| Chỉ số | C lịch sử | D trước bổ sung | D sau bổ sung |
|---|---:|---:|---:|
| Macro-F1 actual | 87,49% | 85,03% | 85,03% |
| TP/FP/FN actual | 176/10/34 | 170/17/40 | 170/17/40 |
| FN actual NSDLĐ | 23 | 29 | 29 |
| Macro-F1 supported | 47,67% | 43,47% | 50,28% |
| TP/FP/FN supported | 91/7/119 | 84/13/126 | 95/13/115 |
| FN supported NLĐ | 57 | 61 | 53 |
| FN supported NSDLĐ | 62 | 65 | 62 |
| Thẻ thiếu nguồn | 87/180 | 89/176 | 78/176 |

Trên cùng dự đoán D, số thẻ thiếu nguồn giảm 11/89 (12,36%). Cả 11 cặp được bổ sung khớp nhãn tham chiếu, gồm 8 NLĐ và 3 NSDLĐ. Đã đối chiếu nhật ký với phiếu. Trong 108 lượt dẫn, không có ID ngoài ứng viên hoặc hết hiệu lực. M3b chưa chấm độc lập. Cần rà 4 nguồn mới ở Điều 20, 3 ở Điều 113, 2 ở Điều 14 và 2 ở Điều 105.

Chốt [D làm mốc chính cho N2](N3_FINAL_N2.md). So với C, D bỏ sót thêm 2 nhãn NSDLĐ về phân biệt đối xử và thêm 1 ở mỗi nhóm thời hạn hợp đồng, dữ liệu cá nhân, thành phần lương và từ bỏ quyền. Chênh lệch này đã có trước khi bổ sung nguồn. C chỉ còn kết quả tổng hợp và phiếu, không thể chạy lại bước bổ sung trên dự đoán gốc của C.

## N3-lite-D → N3-lite-E · Đổi prompt Risk và cỡ lô

Ngày 22/12/2026, cả hai lượt hoàn tất cùng 36 phiên Data23 (18 DOCX × 2 vai), dùng cùng cache nhãn B, Gemini 3.5 Flash Lite, nhiệt độ 0, Graph ON, V2 lượt đầu và V3 DRAFT bổ sung căn cứ. D dùng prompt v2 `bfc935ab`, lô 15. E dùng prompt v3 `ad69b02d`, lô 8. Chưa tách được tác động của từng thay đổi.

Bảng so sánh D → E sau bổ sung căn cứ theo `metrics.json` của từng lượt. **actual** tính toàn bộ dự đoán, **supported** chỉ tính dự đoán có căn cứ. TP/FP/FN đếm theo nhãn, một thẻ có thể có nhiều nhãn.

| Vai · chế độ | TP/FP/FN D → E | Macro-F1 | Micro-F1 | FNR |
|---|---|---:|---:|---:|
| NLĐ · actual | 94/10/11 → 93/23/12 | 89,95 → 85,78% | 89,95 → 84,16% | 10,48 → 11,43% |
| NSDLĐ · actual | 76/7/29 → 91/19/14 | 78,55 → 85,15% | 80,85 → 84,65% | 27,62 → 13,33% |
| Gộp · actual | 170/17/40 → 184/42/26 | 85,03 → 85,63% | 85,64 → 84,40% | 19,05 → 12,38% |
| NLĐ · supported | 52/7/53 → 43/17/62 | 53,50 → 41,61% | 63,41 → 52,12% | 50,48 → 59,05% |
| NSDLĐ · supported | 43/6/62 → 51/14/54 | 45,83 → 50,67% | 55,84 → 60,00% | 59,05 → 51,43% |
| Gộp · supported | 95/13/115 → 94/31/116 | 50,28 → 46,89% | 59,75 → 56,12% | 54,76 → 55,24% |

E bỏ sót ít hơn 15 nhãn actual ở NSDLĐ nhưng nhiều hơn 1 ở NLĐ. Cả hai vai tăng báo sai, tổng FP tăng từ 17 lên 42. Macro-F1 supported giảm mạnh nhất ở NLĐ. Bước bổ sung giảm số thẻ thiếu căn cứ từ 98 xuống 91/191 ở E, so với 89 xuống 78/176 ở D.

Nhật ký `calls.jsonl` của E ghi nhận 76 lượt HTTP, gồm 61 phản hồi 200 và 15 lỗi 503. Hai lượt nhận phản hồi sai schema. Cả 17 lần thất bại đều được thử lại thành công. Trong 36 phiên hoàn tất, không có ID ngoài ứng viên hoặc hết hiệu lực được giữ lại sau lọc. Độ liên quan của căn cứ vẫn cần chấm riêng.

### Phân tích FP của E so với D

**Nhãn thừa trên thẻ đã đúng tăng từ 11 lên 35, chiếm 24 trong 25 FP tăng ròng.** Số thẻ tăng 176 → 191, nhưng số nhãn dự đoán tăng 187 → 226. Precision gộp actual giảm 90,91% → 81,42%. E tìm thêm 14 TP ròng và đồng thời phát sinh 25 FP ròng.

Đối chiếu `errors.json` của D và E với `gold_AI.json` theo tài liệu, vai, vị trí và nhãn, sau ghép IoU ≥ 0,5 của `score.py`. Có 16 FP chung, 26 FP mới trên 11 tài liệu và 1 FP cũ biến mất. Không có FP nào nằm ngoài các vị trí ghép được. Mỗi vị trí–vai trong Data23 có đúng một nhãn tham chiếu hoặc NONE. Vì vậy, nhãn thừa ở đây là sai theo bộ chấm, chưa đủ để kết luận mọi nhãn phụ đều sai về nghiệp vụ.

| Dạng FP actual | D | E | Chênh lệch |
|---|---:|---:|---:|
| Có nhãn đúng và thêm nhãn khác | 11 | 35 | +24 |
| Có cảnh báo nhưng bỏ mất nhãn đúng | 4 | 2 | −2 |
| Cảnh báo trên đối chứng NONE | 2 | 5 | +3 |
| Tổng | 17 | 42 | +25 |

Trong 26 FP mới, 20 là nhãn thừa, 2 thay thế nhãn đúng và 4 nằm trên NONE. Bốn FP đã có ở D chuyển từ sai nhãn sang thừa nhãn vì E tìm lại được nhãn đúng. Đây là lý do số nhãn thừa tăng 24 dù chỉ có 20 FP mới thuộc nhóm này. Thẻ hai nhãn tăng từ 6,25% lên 18,32%. Ở NLĐ số nhãn thừa tăng 7 → 19, ở NSDLĐ tăng 4 → 16.

| Nhãn dự đoán sai | FP actual D → E | Δ | NLĐ D → E | NSDLĐ D → E | FP supported D → E |
|---|---:|---:|---:|---:|---:|
| WAGE_AMOUNT_COMPONENTS | 2 → 15 | +13 | 2 → 9 | 0 → 6 | 2 → 10 |
| PENALTY_DEDUCTION_DAMAGES | 0 → 3 | +3 | 0 → 2 | 0 → 1 | 0 → 2 |
| WORKING_HOURS_OVERTIME | 2 → 5 | +3 | 1 → 2 | 1 → 3 | 2 → 5 |
| DISCIPLINE_OBLIGATION | 8 → 10 | +2 | 3 → 5 | 5 → 5 | 8 → 10 |
| TERMINATION_SETTLEMENT | 0 → 2 | +2 | 0 → 1 | 0 → 1 | 0 → 2 |
| TRAINING_COMMITMENT | 2 → 3 | +1 | 2 → 1 | 0 → 2 | 0 → 0 |
| CONTRACT_TERM_TYPE | 0 → 1 | +1 | 0 → 1 | 0 → 0 | 0 → 1 |
| PAYMENT_TIMING_METHOD | 2 → 2 | 0 | 1 → 1 | 1 → 1 | 0 → 0 |
| PROBATION | 1 → 1 | 0 | 1 → 1 | 0 → 0 | 1 → 1 |
| Tổng | 17 → 42 | +25 | 10 → 23 | 7 → 19 | 13 → 31 |

**Các cặp cần rà trước**

- **Lương chiếm 52% mức tăng ròng.** Trong 15 FP lương của E, nhãn đúng là kỳ hạn/phương thức trả lương (8), bảo hiểm (2), đơn phương thay đổi (2), thử việc (2) và thưởng (1). Có 14 thẻ vẫn giữ nhãn đúng. Ở X10 vị trí 4, cả hai vai cùng thêm nhãn lương vào kỳ trả lương. Ở X08 vị trí 5 phía NLĐ, E thay hẳn nhãn kỳ trả lương bằng nhãn lương. Chỉ gỡ nhãn phụ sẽ không sửa được trường hợp thứ hai.
- **Phạt và kỷ luật là lỗi tồn tại từ D.** Cả 10 FP kỷ luật ở E đều nằm trên vị trí có nhãn đúng là phạt/khấu trừ. D đã có 8 trong số đó. E cũng thêm nhãn phạt vào một vị trí kỷ luật. Cần phân biệt hành vi phạt với quy trình kỷ luật độc lập theo cả hai chiều.
- **Giờ làm và mức trả.** Bốn trong 5 FP giờ làm của E có nhãn đúng là lương, tăng từ 2 ở D. FP còn lại nằm trên NONE. Hai FP quyết toán khi nghỉ việc cùng xuất hiện ở X14 vị trí 6 trên cả hai vai, thực chất chỉ là một vị trí đối chứng cần rà.
- **Có căn cứ chưa chứng minh từng nhãn.** Trong 31 FP supported của E có 25 nhãn thừa. Bộ chấm đưa toàn bộ nhãn của thẻ vào supported nếu thẻ có trạng thái SUPPORTED và có citation. Bước bổ sung giữ nguyên nhãn. Cần kiểm tra nguồn có chứng minh cả hành vi thứ hai hay chỉ hành vi chính.

**Đối chiếu prompt và giới hạn suy luận**

So sánh [risk_v1.py](../../backend/app/ai/prompts/risk_v1.py) ở `bc80bc8` và `967d500`. Hai prompt khớp mã băm đã ghi trong phiên D và E. Mã băm toàn bộ backend của D không trùng bản `bc80bc8`, nên chưa thể coi đây là phép thử chỉ đổi prompt.

1. D viết “thường chỉ một nhãn” và nhắc lại điều kiện có hành vi độc lập trước khi xuất. E vẫn yêu cầu vấn đề độc lập nhưng bỏ mặc định một nhãn và lần kiểm tra cuối. Đây là giả thuyết phù hợp nhất với việc nhãn thừa tăng đều ở hai vai.
2. D yêu cầu xác định số tiền, đơn vị, giai đoạn và loại trừ riêng lương làm mốc tính. E giữ quy tắc mốc so sánh ở mức chung và đổi “tiền làm thêm giờ thấp hơn luật” thành “mức trả làm thêm giờ và làm đêm”. Cách diễn đạt theo chủ đề có thể làm ranh giới nhãn rộng hơn. Tuy nhiên, phần tăng lớn nhất đến từ kỳ trả lương, nên chỉ sửa câu về làm đêm sẽ bỏ qua phần lớn lỗi.
3. D tách trực tiếp mức trả khỏi nghĩa vụ làm thêm. E liệt kê các mục cần kiểm riêng. Định nghĩa kỷ luật vẫn loại trừ phạt tiền riêng lẻ ở cả hai bản. Cần thử quy tắc chọn giữa hai nhãn khi chúng cùng mô tả một hành vi.
4. Cả 36 phiên dùng cùng cache B, mỗi phiên có 7 điều khoản. Giới hạn 15 và 8 đều cho một lô Risk ban đầu. Data23 không đo được tác động của việc chia nhỏ lô ở hai mức này. Không có phản hồi thô để xác định lý do model chọn từng nhãn. Mỗi cấu hình mới chạy một lượt.

**Đề xuất thử nghiệm F**

1. Giữ E làm đối chứng, cùng model, vai, cache, retrieval, lô 8 và bước bổ sung. F1 chỉ đổi quy tắc chọn nhãn thành “Mặc định chọn một nhãn cho đối tượng trực tiếp. Trước khi thêm nhãn, giả sử vấn đề chính đã được khắc phục. Chỉ giữ nhãn tiếp theo nếu còn một hành vi hoặc điều kiện riêng gây rủi ro và chỉ ra được dữ kiện đó trong điều khoản.”
2. F2 thêm vào F1 ranh giới lương. Kỳ hạn, điều kiện chi trả, quyền thay đổi hoặc mốc tính thuộc vấn đề tương ứng. Chỉ thêm nhãn lương khi chính mức tiền, tỷ lệ trả hoặc cấu phần có vấn đề độc lập. Tách tỷ lệ trả thêm khỏi yêu cầu làm thêm. F3 thử riêng ranh giới phạt và kỷ luật trên nền F1 để đo hiệu quả từng thay đổi.
3. So sánh theo cùng vị trí–vai, theo dõi nhãn thừa, FP trên NONE, FN từng vai, precision và Macro-F1 supported. Kiểm tra có giữ được mức 14 FN actual NSDLĐ của E và giảm FP về gần D hay không. Chạy lặp cấu hình tốt nhất và đối chứng để đo dao động. Trước khi chốt, kiểm tra trên dữ liệu độc lập có cả điều khoản thực sự chứa hai rủi ro. Không ép một nhãn trong adapter hoặc viết quy tắc theo mã tài liệu.

## N3-lite-F1 · Kiểm tra quy tắc mặc định một nhãn

**F1 đạt cả hai mục tiêu trên actual.** So với E, số FP do gắn thừa nhãn giảm 35 → 23 (−34,29%) và FN của NSDLĐ giảm 14 → 12. Tuy nhiên, FN của NLĐ tăng 12 → 21. Khi chỉ tính supported, FN của NSDLĐ cũng tăng 54 → 58.

Cả ba lượt hoàn tất cùng 36 phiên Data23, dùng cùng cache phân loại B. F1 dùng prompt `2e8ad4e0`, yêu cầu kiểm tra xem vấn đề thứ hai còn tồn tại nếu vấn đề chính đã được khắc phục. Cấu hình lưu của E và F1 chỉ khác mã băm nguồn. F1 ghi nhận 57 phản hồi HTTP 200 và 12 lỗi 503. Các chỉ số dưới đây tính sau bước bổ sung căn cứ, theo thứ tự **D → E → F1**.

| Vai · chế độ | TP/FP/FN | Macro-F1 | Micro-F1 | FNR |
|---|---|---:|---:|---:|
| NLĐ · actual | 94/10/11 → 93/23/12 → 84/17/21 | 89,95 → 85,78 → 81,76% | 89,95 → 84,16 → 81,55% | 10,48 → 11,43 → 20,00% |
| NSDLĐ · actual | 76/7/29 → 91/19/14 → 93/13/12 | 78,55 → 85,15 → 88,76% | 80,85 → 84,65 → 88,15% | 27,62 → 13,33 → 11,43% |
| Gộp · actual | 170/17/40 → 184/42/26 → 177/30/33 | 85,03 → 85,63 → 85,39% | 85,64 → 84,40 → 84,89% | 19,05 → 12,38 → 15,71% |
| NLĐ · supported | 52/7/53 → 43/17/62 → 46/14/59 | 53,50 → 41,61 → 47,45% | 63,41 → 52,12 → 55,76% | 50,48 → 59,05 → 56,19% |
| NSDLĐ · supported | 43/6/62 → 51/14/54 → 47/10/58 | 45,83 → 50,67 → 48,49% | 55,84 → 60,00 → 58,02% | 59,05 → 51,43 → 55,24% |
| Gộp · supported | 95/13/115 → 94/31/116 → 93/24/117 | 50,28 → 46,89 → 48,31% | 59,75 → 56,12 → 56,88% | 54,76 → 55,24 → 55,71% |

### FP giảm ở đâu?

| Chỉ số actual | D | E | F1 |
|---|---:|---:|---:|
| Nhãn thừa khi đã có nhãn đúng | 11 | 35 | 23 |
| Trong đó, NLĐ | 7 | 19 | 11 |
| Trong đó, NSDLĐ | 4 | 16 | 12 |
| Sai nhãn và bỏ mất nhãn đúng | 4 | 2 | 7 |
| Báo sai trên NONE | 2 | 5 | 0 |
| Tổng FP | 17 | 42 | 30 |
| Precision gộp | 90,91% | 81,42% | 85,51% |

Nhãn lương thừa giảm 14 → 5, đóng góp 9/12 mức giảm ròng. Nhãn kỷ luật thừa chỉ giảm 10 → 9, nhãn giờ làm thừa giữ nguyên 3. F1 vẫn còn hơn gấp đôi số nhãn thừa của D. Trên supported, FP do nhãn thừa lần lượt là 10, 25 và 18.

Ghép theo tài liệu, vai, vị trí và nhãn cho thấy trong 35 nhãn thừa của E, F1 giữ lại 16, loại đúng 14 mà vẫn giữ nhãn chính, còn 5 trường hợp mất nhãn chính. Trong 5 trường hợp đó, 4 vẫn giữ nhãn sai và 1 mất cả cảnh báo. F1 cũng phát sinh 7 nhãn thừa mới. Vì vậy, mức giảm ròng 12 không đồng nghĩa với 12 thẻ được sửa đúng.

### FN có được giữ ở từng vai?

- **NSDLĐ.** Trong 14 FN actual của E, F1 tìm lại 7 và vẫn bỏ sót 7. F1 phát sinh 5 FN mới, mỗi nhóm một trường hợp về kỷ luật, phạt/khấu trừ, lương, giờ làm và phân biệt đối xử. Tổng còn 12 FN, thấp nhất trong ba lượt. Số TP supported lại giảm từ 51 xuống 47, nên cần rà riêng căn cứ.
- **NLĐ.** F1 tìm lại 2 trường hợp nhưng bỏ sót thêm 11, trong đó có 2 về căn cứ chấm dứt/báo trước và 2 về hạn chế sau nghỉ việc. Sáu trong 7 FP sai nhãn của F1 thuộc NLĐ. Gộp hai vai, số FN actual tăng 26 → 33 dù NSDLĐ cải thiện.

**Đề xuất tiếp theo.** Giữ F1 làm mốc cho NSDLĐ trên actual. Trước khi áp dụng cho cả hai vai, rà 11 FN mới của NLĐ và thử tách bước phát hiện rủi ro chính khỏi bước kiểm tra nhãn phụ. Chỉ áp dụng câu hỏi giả định đã khắc phục cho nhãn phụ. Chạy lặp đối chứng E và F1 để kiểm tra độ ổn định, đồng thời kiểm tra điều khoản có hai rủi ro thực sự trên bộ độc lập vì Data23 chỉ có một nhãn tham chiếu mỗi vị trí–vai.

## N3-Q · Data23

Đã chạy lại `python -B score.py` của N2. Kết quả trùng toàn bộ `baseline_metrics.json`. Qwen3.5:4b, 18 DOCX, hai vai, 36 phiên, 252 cặp khoản–vai. Mỗi vai có 105 nhãn dương và 21 NONE. Tham chiếu do AI phân xử. Macro-F1 lấy trung bình 21 nhãn sau khi gộp các bộ đếm trong từng nhóm.

| Vai | Chế độ | TP/FP/FN | Precision | Recall | Micro-F1 | Macro-F1 | FNR |
|---|---|---:|---:|---:|---:|---:|---:|
| EMPLOYEE | actual | 76/37/29 | 67,26% | 72,38% | 69,72% | 67,93% | 27,62% |
| EMPLOYEE | supported | 68/29/37 | 70,10% | 64,76% | 67,33% | 64,60% | 35,24% |
| EMPLOYER | actual | 64/27/41 | 70,33% | 60,95% | 65,31% | 61,88% | 39,05% |
| EMPLOYER | supported | 57/22/48 | 72,15% | 54,29% | 61,96% | 57,75% | 45,71% |
| all | actual | 140/64/70 | 68,63% | 66,67% | 67,63% | 65,75% | 33,33% |
| all | supported | 125/51/85 | 71,02% | 59,52% | 64,77% | 62,15% | 40,48% |

Mỗi ô dưới ghi TP/FP/FN và F1. Một dự đoán nhiều nhãn có thể tạo FP phụ vì mỗi vị trí chỉ có tối đa một nhãn tham chiếu.

### actual

| Nhãn | NLĐ | NSDLĐ | Gộp |
|---|---:|---:|---:|
| BONUS_BENEFITS | 5/2/0 · 83,33% | 0/2/5 · 0,00% | 5/4/5 · 52,63% |
| CONTRACT_FORM_RULES | 2/0/3 · 57,14% | 2/0/3 · 57,14% | 4/0/6 · 57,14% |
| CONTRACT_TERM_TYPE | 5/2/0 · 83,33% | 5/1/0 · 90,91% | 10/3/0 · 86,96% |
| DEPOSIT_DOCUMENT_HELD | 5/3/0 · 76,92% | 5/4/0 · 71,43% | 10/7/0 · 74,07% |
| DISCIPLINE_OBLIGATION | 4/4/1 · 61,54% | 3/2/2 · 60,00% | 7/6/3 · 60,87% |
| DISCRIMINATION_PROTECTED_GROUPS | 3/3/2 · 54,55% | 3/3/2 · 54,55% | 6/6/4 · 54,55% |
| OSH_OBLIGATION | 5/1/0 · 90,91% | 5/1/0 · 90,91% | 10/2/0 · 90,91% |
| PAYMENT_TIMING_METHOD | 5/3/0 · 76,92% | 1/1/4 · 28,57% | 6/4/4 · 60,00% |
| PENALTY_DEDUCTION_DAMAGES | 5/4/0 · 71,43% | 5/4/0 · 71,43% | 10/8/0 · 71,43% |
| PERSONAL_DATA_PRIVACY | 4/0/1 · 88,89% | 3/0/2 · 75,00% | 7/0/3 · 82,35% |
| POST_EMPLOYMENT_RESTRICTION | 2/0/3 · 57,14% | 2/0/3 · 57,14% | 4/0/6 · 57,14% |
| PROBATION | 4/2/1 · 72,73% | 4/0/1 · 88,89% | 8/2/2 · 80,00% |
| REST_AND_LEAVE | 1/0/4 · 33,33% | 1/0/4 · 33,33% | 2/0/8 · 33,33% |
| SOCIAL_INSURANCE | 5/1/0 · 90,91% | 5/1/0 · 90,91% | 10/2/0 · 90,91% |
| TERMINATION_GROUNDS_NOTICE | 3/1/2 · 66,67% | 3/1/2 · 66,67% | 6/2/4 · 66,67% |
| TERMINATION_SETTLEMENT | 4/0/1 · 88,89% | 4/0/1 · 88,89% | 8/0/2 · 88,89% |
| TRAINING_COMMITMENT | 5/2/0 · 83,33% | 5/2/0 · 83,33% | 10/4/0 · 83,33% |
| UNILATERAL_CHANGE | 2/0/3 · 57,14% | 2/0/3 · 57,14% | 4/0/6 · 57,14% |
| WAGE_AMOUNT_COMPONENTS | 3/6/2 · 42,86% | 2/3/3 · 40,00% | 5/9/5 · 41,67% |
| WAIVER_RIGHTS_DISPUTE | 1/1/4 · 28,57% | 1/0/4 · 33,33% | 2/1/8 · 30,77% |
| WORKING_HOURS_OVERTIME | 3/2/2 · 60,00% | 3/2/2 · 60,00% | 6/4/4 · 60,00% |

### supported

| Nhãn | NLĐ | NSDLĐ | Gộp |
|---|---:|---:|---:|
| BONUS_BENEFITS | 5/1/0 · 90,91% | 0/1/5 · 0,00% | 5/2/5 · 58,82% |
| CONTRACT_FORM_RULES | 2/0/3 · 57,14% | 2/0/3 · 57,14% | 4/0/6 · 57,14% |
| CONTRACT_TERM_TYPE | 5/2/0 · 83,33% | 5/1/0 · 90,91% | 10/3/0 · 86,96% |
| DEPOSIT_DOCUMENT_HELD | 0/3/5 · 0,00% | 0/3/5 · 0,00% | 0/6/10 · 0,00% |
| DISCIPLINE_OBLIGATION | 3/4/2 · 50,00% | 3/2/2 · 60,00% | 6/6/4 · 54,55% |
| DISCRIMINATION_PROTECTED_GROUPS | 3/3/2 · 54,55% | 3/3/2 · 54,55% | 6/6/4 · 54,55% |
| OSH_OBLIGATION | 5/1/0 · 90,91% | 5/1/0 · 90,91% | 10/2/0 · 90,91% |
| PAYMENT_TIMING_METHOD | 5/3/0 · 76,92% | 1/1/4 · 28,57% | 6/4/4 · 60,00% |
| PENALTY_DEDUCTION_DAMAGES | 5/1/0 · 90,91% | 5/2/0 · 83,33% | 10/3/0 · 86,96% |
| PERSONAL_DATA_PRIVACY | 4/0/1 · 88,89% | 3/0/2 · 75,00% | 7/0/3 · 82,35% |
| POST_EMPLOYMENT_RESTRICTION | 2/0/3 · 57,14% | 2/0/3 · 57,14% | 4/0/6 · 57,14% |
| PROBATION | 2/0/3 · 57,14% | 2/0/3 · 57,14% | 4/0/6 · 57,14% |
| REST_AND_LEAVE | 1/0/4 · 33,33% | 1/0/4 · 33,33% | 2/0/8 · 33,33% |
| SOCIAL_INSURANCE | 5/1/0 · 90,91% | 5/1/0 · 90,91% | 10/2/0 · 90,91% |
| TERMINATION_GROUNDS_NOTICE | 3/1/2 · 66,67% | 3/1/2 · 66,67% | 6/2/4 · 66,67% |
| TERMINATION_SETTLEMENT | 4/0/1 · 88,89% | 4/0/1 · 88,89% | 8/0/2 · 88,89% |
| TRAINING_COMMITMENT | 5/2/0 · 83,33% | 5/2/0 · 83,33% | 10/4/0 · 83,33% |
| UNILATERAL_CHANGE | 2/0/3 · 57,14% | 2/0/3 · 57,14% | 4/0/6 · 57,14% |
| WAGE_AMOUNT_COMPONENTS | 3/4/2 · 50,00% | 2/2/3 · 44,44% | 5/6/5 · 47,62% |
| WAIVER_RIGHTS_DISPUTE | 1/1/4 · 28,57% | 1/0/4 · 33,33% | 2/1/8 · 30,77% |
| WORKING_HOURS_OVERTIME | 3/2/2 · 60,00% | 3/2/2 · 60,00% | 6/4/4 · 60,00% |

Trong dự đoán Qwen, 6 trường hợp hạn chế quyền bị gán sang phân biệt đối xử, 6 trường hợp hình thức hợp đồng bị gán sang giữ giấy tờ, 6 trường hợp thử việc có thêm nhãn mức lương. Phân tích vị trí cho thấy nhầm lẫn ở đầu ra. Chưa thể quy những lỗi này cho retrieval hoặc bộ lọc. Nhánh thử làm rõ ranh giới nhãn và yêu cầu giải thích hệ quả riêng của từng vai.

## N3-B1 · Độ nhạy DOCX 50.000 ký tự

Ngày mô phỏng 21/12/2026. B09 với 3 seed, 8 ứng viên, 2 dự phòng, Dev local, không encoder. Mỗi ô ghi số lần trúng Top 5 / Top 8 trên 12 nhãn đơn. 192 lượt truy xuất, không fallback. Đây là các tùy chọn đã có trước sửa.

| Kho và đích | Gốc OFF | Gốc ON | Mở rộng OFF | Mở rộng ON |
|---|---:|---:|---:|---:|
| V2 · 17.1 | 2/11 | 2/8 | 11/12 | 11/12 |
| V2 · 127.2 | 12/12 | 12/12 | 12/12 | 12/12 |
| 372 · 17.1 | 1/2 | 1/2 | 11/12 | 11/12 |
| 372 · 127.2 | 11/12 | 11/12 | 11/12 | 11/12 |

Kho 372 chỉ kiểm ngoại tuyến. Không dùng phiên bản chứa điều khoản bị bộ kiểm hiệu lực từ chối cho API. Chưa đo DOCX toàn luồng sau tích hợp N4.

## N3-B2 · Điều 104

Đề nghị N2 duyệt riêng hai dòng 042 §7.5. Kho 372 có hai khoản, không có ID cấp điều. V2 thiếu cả hai. Chưa có biên nhận phiên gốc để tái xác minh ứng viên và lựa chọn trước lọc. Giữ kết quả lịch sử 22/24.

| Vai | Quyết định kỹ thuật đề xuất | Giải thích và đề xuất Dev |
|---|---|---|
| NLĐ | Giữ khoản 1 nếu đang xét tiêu chí kết quả công việc mơ hồ và có căn cứ trong ứng viên | Khó biết kết quả nào đủ để được xét thưởng. Đề nghị thống nhất tiêu chí và cách đo. |
| NSDLĐ | Giữ khoản 1 cho cùng nhận định. Không suy diễn vi phạm công bố quy chế từ câu về kỳ vọng | Khó giải thích đánh giá khác nhau cho kết quả tương tự. Ghi rõ cách đánh giá và kỳ xét. |

Các ca kiểm thử tự tạo cho cả hai vai đã tái hiện ba lỗi về xét thưởng và căn cứ Điều 104.

| Ví dụ | Lỗi trước khi sửa | Cách xử lý sau khi sửa |
|---|---|---|
| “Thưởng khi đạt kỳ vọng của công ty là bán đủ 50 sản phẩm mỗi tháng.” | Hệ thống vẫn coi tiêu chí thưởng là mơ hồ. | Tiêu chí đã có số lượng và thời hạn cụ thể. Bước kiểm tra không xác nhận cảnh báo mơ hồ và không đề xuất làm rõ tiêu chí này. |
| “Thưởng khi kết quả đáp ứng kỳ vọng của công ty.” AI chỉ dẫn khoản 2. | Hệ thống dùng căn cứ về công bố quy chế thưởng để giải thích vì sao tiêu chí đánh giá kết quả thiếu rõ ràng. | Loại khoản 2. Câu này không cho biết công ty đã công bố quy chế hay chưa. |
| Với cùng câu trên, AI dẫn cả khoản 1 và khoản 2. | Hệ thống giữ cả hai căn cứ dù cảnh báo chỉ nói về cách đánh giá kết quả công việc. | Chỉ giữ khoản 1 nếu nguồn này thuộc danh sách ứng viên và còn hiệu lực. |

Nếu vẫn có dấu hiệu rủi ro nhưng sau khi lọc không còn căn cứ phù hợp, hệ thống giữ thẻ để xem xét, ghi `INSUFFICIENT_EVIDENCE`, để trống danh sách trích dẫn (`citation_ids=[]`), không gán mức độ nghiêm trọng (`severity=null`) và không đề xuất sửa hợp đồng.

Kết quả lịch sử vẫn là **22/24**. Hai trường hợp ở hợp đồng 042 §7.5 chờ N2 xác nhận liệu trích khoản 1 có được tính là khớp khi đặc tả chỉ ghi Điều 104.

## N3-C · MS-C ngày 20/12

Dùng mã tách khoản và che PII tại `db54886` để khớp biên nhận A07. Đã kiểm 88 dòng Graph ON và 21 chi tiết tụt hạng với kết quả truy xuất thực tế. Tái hiện đúng thứ tự toàn bộ 352 danh sách ứng viên lưu trước đó trên CPU. V2 có 192 mục và V3 có 368 mục. Dùng văn bản đã che, nhãn dự đoán, ngày 12/11/2026 và K=8 cố định. Mỗi hàng là một lát đo, không cộng các lượt lặp thành mẫu độc lập.

| Lát | n | V2 OFF @5/@8 | V2 ON | V3 OFF | V3 ON | Tụt ON | Đã tụt OFF | Mất @8 OFF | Tụt thêm khi bật V3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| D1 | 14 | 7/7 | 7/8 | 6/6 | 6/7 | 3 | 3 | 1 | 0 |
| D1_runtime | 14 | 7/7 | 7/8 | 6/6 | 6/7 | 3 | 3 | 1 | 0 |
| D2 | 30 | 25/28 | 25/26 | 26/27 | 26/26 | 9 | 9 | 1 | 0 |
| D2_runtime | 30 | 24/25 | 24/24 | 24/25 | 24/25 | 6 | 6 | 0 | 1 |

Mọi lượt tụt ON đã tụt từ OFF. Các nhóm mất @8 và tụt thêm có thể giao nhau. Ngoài Top 8 không quan sát được hạng chính xác. D2 Dev @5 ON tăng từ 83,33% lên 86,67% khi đổi kho. D2_runtime giữ 80%. Đây là chênh lệch giữa kho, không phải hiệu quả sửa mã N3.

| Thay đổi đơn lẻ | Đối chứng và quyết định |
|---|---|
| Tắt tiêu đề cha ở RankedRetriever | Không đổi số ca trúng @5 hay @8 ở cả hai kho. Giữ mặc định. |
| Mở rộng truy vấn Dev Gemini | Không đổi số ca trúng @5 hay @8. Không thêm luật mở rộng. |
| Tăng dự phòng từ 2 lên 3 | @5 không đổi. @8 ON V2 tăng 2 ca D2 và 1 ca D2_runtime nhưng mất 1 ca ở mỗi lát D1. V3 tăng 1 ca D2. Giữ 2. |

## Giới hạn nghiệm thu

Chưa có T1/T2 đủ điều kiện và hai người chấm độc lập. Chưa báo M2, M2b, M3a/b, M5, M6, M8 hay M9 chính thức. Không sử dụng kết quả Dev làm điểm nghiệm thu.
