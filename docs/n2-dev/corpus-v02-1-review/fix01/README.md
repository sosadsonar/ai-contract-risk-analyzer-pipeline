# Corpus Dev 68 mục và Risk — Fix01

**18/18 lượt Risk READY PASS trên 9 ca tổng hợp × hai vai trò. Sáu lượt thiếu dữ kiện giữ HOLD và không gọi model. C5 chưa đo.**

| Bằng chứng | Kết quả |
| --- | --- |
| Retrieval trên corpus 68 mục DRAFT | 14/14 lượt cũ và 9/9 ca READY mới PASS ở cả hai chế độ Graph. Bốn cạnh BLLĐ lịch sử vẫn HOLD. [Biên nhận retrieval](BIEN_NHAN_RETRIEVAL_DEV.json) |
| Risk trên cấu hình Dev | 18/18 lượt READY PASS, gồm 16 lượt FAIL ở bản trước. Qwen 3.5 4B chạy cục bộ với Graph bật, top-8 và nhãn Clause đã ghim. [Bảng PASS/HOLD](PASS_HOLD_RISK_24.csv) · [Biên nhận](KET_QUA_RISK68.json) |
| Phạm vi bản vá | Prompt và bước kiểm dữ kiện/citation dùng trong runner Dev tổng hợp. Biên nhận lưu đầu ra model, đầu ra sau bước kiểm và kết quả validator. Sáu HOLD là các ca thiếu dữ kiện. |

- [ZIP corpus 68 mục đã sửa](N2_CORPUS_DEV68_BHXH_RETRIEVAL_FIX01.zip), SHA-256 `11df4821ff791ab4519294d5d15ff5133d579a0d8424e4a0fb291906e42fba57`.
- [ZIP bản vá, runner và 24 biên nhận Risk](N2_RISK_DEV68_FIX_REVIEW.zip), SHA-256 `77ebcbb082d32e1dc8d5dae49a36dc0c9deb6380ab522db9e9d46bf09c842e87`.
- [Patch prompt](RISK68_DEV_PROMPT.patch) · [Patch kiểm dữ kiện và citation](RISK68_DEV_CHECKS.patch).

Các patch đặt trong thư mục review để kiểm trên commit Pipeline được ghim trong biên nhận. Runner đi kèm ghi lại đường dẫn của lần chạy cục bộ. Corpus giữ DRAFT. Việc tích hợp vào bản nhóm dùng chung và nghiệm thu trên dữ liệu mới vẫn có quyết định riêng.
