# Corpus Dev 68 mục — v02.1 SOURCEFIX

## Bản kiểm lại Fix01

Bản corpus 68 mục sửa retrieval và bản vá Risk Dev đã có [gói và biên nhận riêng](fix01/README.md). Kết quả trên bộ ca tổng hợp đã ghim là **14/14 lượt hồi quy retrieval, 9/9 ca READY retrieval và 18/18 lượt Risk READY PASS**. Sáu lượt Risk thiếu dữ kiện giữ HOLD, C5 chưa đo. Bản 26 mục tiếp tục là cấu hình Dev dùng chung cho đến khi nhóm chốt tích hợp. Phần dưới đây lưu kết quả của bản SOURCEFIX trước sửa.

**Ứng viên DRAFT để review. Bản chạy chung tiếp tục dùng cấu hình Dev 26 mục đã ghim. C5 chưa đo.**

Gói bổ sung căn cứ từ Bộ luật Dân sự 2015, Luật Bảo hiểm xã hội 2024, Luật An toàn, vệ sinh lao động 2015 và Luật Bảo vệ dữ liệu cá nhân 2025. Gói có 68 mục Dev, 10 cạnh, mapping 9 nhãn và 24 cặp ca–vai tổng hợp. Tệp ZIP gốc đã kiểm giữ nguyên SHA-256 `f6d144a543c23e3861a2e030ecb8e9ee199e7b2e1db84d86ad8a205b05b9856f`. [Tải gói SOURCEFIX](N2_CORPUS_DEV_V02_1_SOURCEFIX_20261206.zip)

| Hạng mục | Kết quả |
| --- | --- |
| Nguồn và nạp corpus | Đã kiểm SHA, bản đính chính trang PDF 36–37 của khoản 2 Điều 55 Luật Bảo hiểm xã hội và loader tại chế độ DRAFT. [Biên nhận nguồn](SOURCEFIX_RECEIPT.json) · [Đối chiếu kỹ thuật](XAC_MINH_N2.json) |
| Retrieval ca mới | Graph bật đạt 34/34 căn cứ bắt buộc của 9 ca READY. Graph tắt đạt 33/34. |
| Hồi quy ca cũ | Bản 26 mục đạt 14/14, bản 68 mục đạt 10/14 ở cả hai chế độ Graph. Ca BHXH dương và đối chứng rơi căn cứ ở cả hai vai. Bốn cạnh cũ thiếu trong bộ mới. [Đối chiếu hai chế độ](KIEM_HOI_QUY_NEN_26_HAI_CHE_DO.json) · [Chênh lệch so với bộ nền](KIEM_HOI_QUY_NEN_26.json) |
| Risk | 2/18 lượt READY đạt, 16 lượt cần sửa. 6 lượt thiếu dữ kiện HOLD và được bỏ qua. Lượt chạy dùng nhãn Clause có sẵn trong fixture. [Bảng ca–vai](KET_QUA_RISK_V02_1.csv) · [Cấu hình và SHA](RUN_PIN_RISK_V02_1.json) |

N2 xử lý bốn lượt BHXH bị rơi căn cứ và đối chiếu bốn cạnh. Phần Risk cần sửa nhãn, cảnh báo sai và cách viện dẫn theo bảng ca–vai. Sau khi sửa, kiểm lại trên cùng bộ đáp án và đối chiếu với bản 26 mục trước khi đề xuất dùng chung.
