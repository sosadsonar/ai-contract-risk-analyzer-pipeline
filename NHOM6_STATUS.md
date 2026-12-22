# NHÓM 6 · Tiến độ theo Rubric19 · 21/12/2026

**N3 cập nhật 22/12/2026.** [Data23 Dev, N3-lite-B → N3-lite-C](docs/acceptance/N3_DEV.md) đạt macro-F1 actual 64,92% → 87,49%, FN NSDLĐ 69 → 23. Chốt [D làm mốc chính cho N2](docs/acceptance/N3_FINAL_N2.md). D chạy đủ 36 phiên, macro-F1 actual 85,03%, FN NSDLĐ 29. Trên cùng dự đoán D, bổ sung nguồn tăng macro-F1 supported từ 43,47% lên 50,28%, giảm thẻ thiếu nguồn từ 89 xuống 78/176. Đã hoàn thành cải thiện trên Dev kết quả không như mong đợi. Chưa chấm M3b và nghiệm thu T1/T2 độc lập.

**Chưa đủ bằng chứng đạt tiêu chí môn học.** Mốc mã nguồn là `d47f505` trên `review/n6-handoff18`. [Kế hoạch và phân công](docs/superpowers/plans/2026-12-21-n6-followup14.md) cập nhật thứ tự ưu tiên của [#69](https://github.com/sosadsonar/ai-contract-risk-analyzer-pipeline/issues/69). Chưa có phản hồi nhận việc trên issue. Không dùng CI của 89e68f9 cho đợt này.

Căn cứ là bản tổng hợp đề bài trên Personal, `N6_Rubric19/00_CHOT.md` trùng `N6_SCOPE_TODAY.md` (SHA-256 `3be4e8057b96dc867b79a614f62bf75af791f51aaa4966e145fbca5a3fb9be4`). Các quy ước đo của nhóm cần được ghi riêng khi nộp.

| Tiêu chí | Bằng chứng hiện có | Việc còn thiếu và đầu mối |
|---|---|---|
| Đọc tài liệu → tách điều khoản → phân loại rủi ro → LLM giải thích kèm đề xuất | Tại 38ab215, một DOCX giả lập mới, 26 lượt gọi Ollama thật cho hai vai, mỗi vai 2 thẻ. [Tệp và báo cáo](docs/acceptance/synthetic/) | N4 và N5 gắn bằng chứng với bản nộp. N3 kiểm đúng nội dung. Luồng DOCX dài còn lỗi cần xác minh. |
| F1 tách điều khoản ≥ 0,85 | Dev với tùy chọn thử nghiệm, D1 0,5866 dưới ngưỡng, D2 0,9066 trên ngưỡng | N1 xử lý lỗi ranh giới, N2 đo độc lập. Không gộp D1 và D2. |
| F1 phân loại rủi ro ≥ 0,80 | Chưa có kết quả độc lập đủ điều kiện | N3 chốt dự đoán theo vai. N2 báo macro, micro, từng nhãn và số mẫu. |
| Tỷ lệ bỏ sót từng tác vụ, đề không đặt trần | Tách khoản Dev thử nghiệm D1 163/329 = 49,54%, D2 22/250 = 8,80% | N2 và N3 bổ sung FN của phân loại, mẫu số và ca đại diện. Không suy FNR từ số nguồn trích đúng. |
| Human agreement ≥ 80% | Chưa đo. Hai bộ chấm AI đã khớp băm, mỗi bộ 7 khoản × 2 vai, chưa có phiếu trả lời | N2 tổ chức chấm mù. AI agreement là chỉ số riêng. Cần người chấm để xác nhận tiêu chí gốc hoặc xác nhận của giảng viên về phương án thay thế. |
| Expert review | Chưa có xác nhận của chuyên gia | N3 tổng hợp bất đồng, lỗi bỏ sót, lý do và hướng sửa. N2 ghi rõ người hoặc mô hình đánh giá, phạm vi và giới hạn. |

**Theo dõi riêng.** [127 dòng đối chiếu nội bộ](docs/acceptance/N6_TRACEABILITY.csv), mốc 120 giây cho 50.000 ký tự, tải, mở rộng corpus và tinh chỉnh UI thuộc kế hoạch sản phẩm. Lỗi bỏ sót trên hợp đồng dài vẫn ưu tiên cao. Duy trì hai vai, Graph, bảo vệ PII và kiểm chứng nguồn. #32 đã đóng trên GitHub, phép đo PII Gold D1 vẫn chưa được xác nhận.

Các mục dưới đây giữ nguyên theo thời điểm ghi nhận, gồm cả các yêu cầu chờ quyết định cũ.

## Lịch sử · NHÓM 6 · Bàn giao sản phẩm ngày 21/12/2026

## Đợt 18 · Admin · đánh giá nội bộ ngày 21/12/2026

**Chưa đủ điều kiện phát hành.** Nền 89e68f9, CI trên GitHub 5 job đạt, job mô hình thủ công bỏ qua. Các thay đổi dưới đây ở local. [Kế hoạch](docs/superpowers/plans/2026-12-21-n6-followup14.md) và bảng này là hai nơi cập nhật. Các đợt bên dưới là lịch sử.

| Phần | Đã xác minh | Còn mở |
|---|---|---|
| N1 · Tách khoản | Tùy chọn `scripts/dev_span_audit.py --letter-restarts` thử trên 4 họ Dev với IoU 0,8. D1 TP/FP/FN từ 155/71/174 thành 166/71/163, F1 0,5866. D2 giữ 228/25/22, F1 0,9066. | 43 FN điều khoản, 46 ngữ cảnh có nội dung và 74 ký hiệu vẫn nằm trong mẫu số. Chỉ 1/8 bản thay đổi. Chờ phân xử ranh giới, M1/M7 và M10 trên tập độc lập trước khi bật mặc định. |
| N2 · Căn cứ | Kho Dev 498 và nghiên cứu 532 trùng cả 498 bản ghi chung. Cả hai có 12 nhóm ánh xạ, 90 cạnh, không thiếu đầu mút. 484 và 518 mục trong cửa sổ 21/12. Tại 01/01 và 28/02/2027 là 482 và 516. | Kiểm cấu trúc chưa xác nhận độ bao phủ 21 nhãn hoặc hiệu lực pháp lý. Giữ 532 ngoài runtime. Không ngoại suy 21 lượt giảm hạng đã nhận từ Tú sang hai kho này. |
| N2 · Địa bàn | 34 tỉnh/thành mỗi bảng. 246 và 247 tên trùng giữa các tỉnh. 1.479 tình huống thiếu hoặc sai thông tin tỉnh đều không tự gán vùng. Trong các cặp có tỉnh, 567 khớp mã và vùng, 584 cần xác minh đơn vị, 3 cần xem thủ công. | Không suy địa bàn từ nơi cư trú. Xác minh ngoại lệ với người có thẩm quyền. |
| N3 · Risk | Chặn suy diễn về bản hợp đồng khi chỉ nêu giao kết điện tử. Yêu cầu mô hình trích đúng hành động và số tiền với câu phạt đi muộn có điều kiện. Phân biệt lương công việc với lương thử việc. Bốn thẻ giữ bằng cũ giữ nguyên đề xuất khi kiểm riêng bước dựng câu. | Đo FN/FP, giải thích và độ liên quan trên tập độc lập. Giữ 22/24 mã nguồn ở mốc video đến khi duyệt hai trường hợp Điều 104. |
| N2/N3 · #32 | [Ghi chú phép đo](docs/PII_MEASUREMENT_2026-12-21.md). 14 ca tổng hợp mới hoặc chịu ảnh hưởng đạt. Kiểm loại định danh, phạm vi ký tự, dữ liệu trùng và cách ly đối chứng. | Chưa có Gold D1 được xác nhận. Cần đo trước và sau X-17, đối chiếu payload phát đi theo quyền. |
| N4 · Phiên | 8 đợt × 16 yêu cầu lặp và xung đột trên API với runner kiểm thử. Một lần nhận việc, không trả mã phiên cho bên sai vai, sau xóa trả 410. Kiểm thêm 10 ca ảnh hưởng truy xuất và hủy. | Tải dài, an ninh triển khai, chi phí điện và cấu hình nghiệm thu chưa xác nhận. Không gọi dịch vụ tính phí. |
| N5 · Giao diện | 16 tệp trùng, đã so 7 delta, giữ xử lý mới. Khôi phục tiêu điểm, giữ khóa gửi lại theo vai và thời hạn gốc. Chromium giả lập 390/1366 px, 6 Vitest chọn lọc, TypeScript và build draft đạt. 35 kiểm thử Word đạt sau khi giữ tiêu đề cùng trích dẫn. | Kiểm máy thật và bản in. Δ1 chỉ ở draft, chờ chốt BRD/SRS. |

### Lượt chạy thật và giới hạn đo

Dev Qwen3.5:4b, CPU protected retrieval, kho 498 DRAFT, một phiên. Tùy chọn `DEV_QWEN_BATCH=256` cùng `DEV_QWEN_LOW_MEMORY=true`, `EMBEDDING_DEVICE=cpu` giữ runner 180 giây và giải phóng encoder sau truy xuất. Mặc định 128 và 45 giây vẫn giữ như cũ. Không đổi thuật toán xếp hạng. Máy dùng chung GPU, không so tốc độ trực tiếp với máy rảnh.

- Hai lượt đầu tại 79c5d8b và 83652b0 dừng ở ngưỡng RAM của bộ đo, sau 25 và 12 lần gọi. Tính là lỗi. Lỗi khởi động trước upload ghi riêng.
- Tại 65ac2ff, vai doanh nghiệp, PDF 15 trang 113,48 giây, đạt 2/2 nguồn. DOCX 50.000 ký tự 276,17 giây, đúng 1/2 nguồn, thừa 1 thẻ và thiếu 1 thẻ. Trong 276,17 giây có 125,90 giây xử lý prompt, 82,31 giây sinh token và 17,08 giây nạp. Tính từ POST đến trạng thái cuối, chưa gồm xuất và xóa. 1/2 lượt trong 120 giây, chưa đạt NFR-PERF-01.
- Sau sửa tại e39e69a, DOCX doanh nghiệp đúng 2/2 nguồn và hai đề xuất trong Word. Phát lại 72 phản hồi có cùng digest, 2 yêu cầu mới gồm 1 lần từ chối độ dài và 1 lần xác nhận thành công. Không dùng thời gian phát lại để xét hiệu năng.


- Biến thể DOCX mới đặt lương thử việc 80%. Tại e39e69a, lần gọi đầu của Chromium gặp HTTP 500 khi runner CUDA khởi động. Cơ chế thử lại phục hồi. Thu được 25 phản hồi thành công, màn hình tiến trình xuất hiện 837/831 ms sau phản hồi tạo phiên, trên 2 kích thước cửa sổ. Có thêm một thẻ cần xem xét ở vai doanh nghiệp vì mô hình lặp lại so sánh trên câu chỉ nêu lương công việc. Không tính đây là một lượt E2E đạt.
- Tại 38ab215 chỉ gộp nhận định lặp sau khi thẻ chính đã xác minh và các số liệu liên kết trùng khớp. 42 kiểm thử số tiền và phạm vi liên quan đạt. Dùng lại 25 phản hồi trùng digest, không gọi mới. Chromium kiểm 390/1366 px, bôi sáng, căn cứ, sao chép, đổi vai, tạo mã phiên mới, xóa phiên cũ, xuất Word và kết thúc. Mỗi vai 2 thẻ, cùng phát hiện lương thử việc và phạt tiền. Đọc lại hai tệp Word, kiểm câu gốc, vai, nguồn, đề xuất và hai thông báo. Chưa đo E2E mới hoàn toàn trên bản chốt.

### Hồ sơ nghiệm thu

- Ma trận nội bộ 127 dòng khóa tại mốc 89e68f9 gồm 33 FR, 20 dòng BR kể cả nhánh, 13 chỉ số kể cả đối chứng, 2 mục môn học, 25 NFR, 11 EV, 5 BO và 17 mục SRS §12. Đọc cùng các bổ sung đợt 18. Không biến số dòng thành tỷ lệ hoàn thành.
- Chốt với nhóm cấu hình Gemini trong SRS hay thay đổi sang Ollama, phạm vi đề xuất sửa, rubric gốc và điều kiện chấm. Ngưỡng đồng thuận 32/40 là yêu cầu số học của giao thức AI. M6 còn cần đối chiếu người chấm và κ. Không gộp kết quả ở các SHA, hai vai hoặc bản chuẩn bị khác nhau thành mẫu độc lập.

- Tại 38ab215, DOCX người lao động có đúng hai thẻ và hai căn cứ trong 146,92 giây với 73 lượt thật. Vẫn chậm hơn mục tiêu 26,92 giây. Bản mới 74% qua Chromium và API với 26 lượt gọi mới, không phát lại, không lỗi HTTP, không fallback đồ thị hay embedding. Cả hai vai có 2 thẻ. Đổi vai tạo phiên mới, phiên cũ trả 410. Hiện trạng thái sau phản hồi tạo phiên 812/817 ms. Đã kiểm lại hai báo cáo Word và xóa phiên.
- Sau 38ab215, thêm 7 kiểm thử chấm PII và giới hạn xuất dữ liệu. Thử nghiệm DEV_QWEN_COMPACT tắt mặc định. Tại 64f4c94, thử lô 4, prefill 512, KV f16 và JSON gọn, DOCX người lao động đạt 2/2 nguồn trong 156,64 giây. Giữ thử nghiệm tắt vì chưa cải thiện độ trễ.

### Cách tiếp tục

[Phân công và phản hồi #69](https://github.com/sosadsonar/ai-contract-risk-analyzer-pipeline/issues/69) · [Tệp giả lập](docs/acceptance/synthetic). Dùng variant.docx cho ca 74%, đối chiếu EMPLOYEE.docx và EMPLOYER.docx với audit.json. Dùng limit.docx cho biên 50.000 ký tự. Tạo PDF bằng script để dùng font tại máy. Không đưa mẫu hay đáp án vào runtime.

1. Đọc [ma trận yêu cầu](docs/acceptance/N6_TRACEABILITY.csv), [số đo](docs/acceptance/N6_EVIDENCE.json) và [slide nội bộ](docs/acceptance/N6_DEFENSE.html). Mở slide trong trình duyệt và in sang PDF khi cần. Chưa chốt rubric cuối của thầy.
2. Cài môi trường theo README. Đặt PYTHONPATH trỏ đến backend và gốc checkout. Chạy `python scripts/n6_boundary_inputs.py ../n6-inputs --font <font.ttf>` với font hỗ trợ tiếng Việt và thư mục mới. Dùng lock.json để kiểm sau phân tích, không đưa đáp án vào pipeline. Mã băm tệp có thể khác do metadata. So văn bản chuẩn hóa.
3. Cấu hình Dev đã đo nằm trong N6_EVIDENCE.json. Cần model, embedding khớp phiên bản, kho luật và chỉ mục do người có quyền cung cấp riêng. Kiểm /api/v1/runtime-info trước khi thử, không dùng fake để nghiệm thu. Đo từ POST đến trạng thái cuối, giữ cả lỗi. Không bật draft cho người dùng thật. Khi lỗi, lưu mã lỗi đã che, kiểm RAM và dịch vụ, thử lại đúng phiên theo FR-21, kết thúc và kiểm 410.


### Đầu mối tiếp nhận

@sosadsonar (Nhật, N1) Ô kiểm giúp tôi ranh giới danh sách a), b) lặp, các đoạn chỉ có ký hiệu và chốt mẫu độc lập cho M1/M7, Clause Graph và M10.

@AnhTuHoangPahm (Tú, N3) Tôi đã nhận đủ 21 lượt tụt hạng. Ô kiểm giúp hai mã Điều 104, đối chiếu giải thích và FN/FP theo vai, cùng tôi xác nhận Gold D1 cho #32. Không đăng dữ liệu riêng vào issue.

@ghoulixia (Minh, N4) Ô chốt giúp cấu hình nghiệm thu Ollama hay Gemini theo SRS, kiểm độ trễ DOCX, phục hồi lỗi CUDA, tải dài và chi phí.

@ckpsang06 (Sang, N5) Ô kiểm giúp đổi vai, hết hạn, bố cục in Word và máy thật. Nhóm cần chốt phạm vi đề xuất sửa Δ1 và rubric cuối của thầy.

@24021368-DucAnh (Đức Anh, N2) Tôi phụ trách kho luật, đối chiếu nguồn, quyền dùng dữ liệu và các phép đo Gold. Nhóm cần người duyệt hiệu lực và người chấm độc lập trước khi chốt.

## Lịch sử · đợt 16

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
