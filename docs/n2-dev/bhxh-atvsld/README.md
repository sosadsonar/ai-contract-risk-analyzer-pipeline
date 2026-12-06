# Kiểm BHXH bắt buộc và ATVSLĐ · Dev

Bản review này gồm hai commit sửa Risk Dev trên nền Pipeline #45 và hồ sơ kiểm. Hai thay đổi chỉ chạy trên fixture tổng hợp đã ghim. Corpus thử nghiệm chỉ nạp với chế độ DRAFT.

- Sáu lượt từng HOLD đã PASS ở cả hai vai trò. Ca dương BHXH dẫn đúng Điều 13 khoản 4. Ca đối chứng BHXH và ATVSLĐ hết cảnh báo sai.
- Hai lượt ATVSLĐ dương kiểm lại cũng PASS. Dẫn điểm b khoản 3 Điều 23 và khoản 1 làm căn cứ bổ trợ khi có trong tập truy xuất.
- Tám lượt thiếu dữ kiện giữ HOLD và không gọi model. C5 chưa đo. Không mở T1/T2 hoặc chạy lại D3.
- Corpus gồm 26 mục BLLĐ, BHXH và ATVSLĐ. NĐ 293 nằm ngoài runtime. Thư mục dữ liệu runtime và Gold hiện hành giữ nguyên.

[Biên nhận 8/8 PASS](BIEN_NHAN_8_PASS.json) · [Ghim corpus](CORPUS_PIN.json) · [Ghim lượt chạy](RUN_PINS.json) · [Đối chiếu VBHN 19](DOI_CHIEU_BHXH_VBHN19.json)
