# N2 chốt Bridge Fix3 offline — 07/12/2026

## Quyết định

**DUYỆT Bridge Fix3 trong phạm vi offline đã kiểm.** Chấp nhận hai đính chính oracle bằng bảng phân xử riêng; không sửa NEW_ORACLE.json đã ghim, không đổi Fix2. Giữ 16 cặp HOLD_RUNTIME, C5 chưa đo, release PENDING.

## Kiểm trực tiếp

- ZIP SHA-256 5b39230d20547ec657b17b35c269556c837fff9c70a8ce16d22b1237f331a66d.
- Manifest gói 726/726, baseline bridge 346/346, Fix2 317/317 khớp.
- Hash fixture/oracle/rationale mới khớp PRE_RUN_PIN và bản immutable; hash code trước/sau đúng RUN_PIN. Oracle kiểm trước–sau chạy 18/18 đạt. Đây là bằng chứng toàn vẹn artifact, không phải chứng nhận độc lập thời điểm tác giả lập oracle.
- Patch áp sạch trên bản sao baseline. Nội dung code sau áp giống candidate; bốn file sửa khác byte do LF/CRLF, không khác nội dung sau chuẩn hóa xuống dòng.
- Chạy runner và 10 unit test trong reproduction riêng, không sửa gói nhận: đạt. 30/30 lượt fact/span/subject/instance đạt; ba probe N2 đã sửa.
- Hồi quy bộ cũ 60/60 và 168/168 fact assertions đạt; 32/32 missing-fact guards, 6/6 tamper, 312/312 span đúng nguồn. Các guard không được tính là đã kiểm extraction đủ mọi nhánh của 16 cặp.
- Verdict theo oracle bất biến: vẫn **28/30 PASS, 2 DIFF**. Không đổi tên hai DIFF thành PASS trong kết quả gốc.

## Phân xử hai dòng FIX3_B3_V2

Hai vai EMPLOYEE/EMPLOYER của TWO_RATES_SAME_PURPOSE_CONFLICT cùng được chấp nhận đính chính expected_eval.COND_03 từ UNKNOWN/UNDETERMINED/HOLD thành MATCH/VIOLATION/hold=False **trong contract Dev đang ghim**.

Lý do: rule Fix2 nguyên trạng có hai nhánh OR: mục đích non_property_damage_other, hoặc tỷ lệ >30. Trong fixture này mục đích đã có bằng chứng và không mâu thuẫn; tỷ lệ 50%/20% vẫn CONFLICT. Nhánh mục đích TRUE đủ để giữ kết quả VIOLATION của cặp; không cần giả vờ đã phân xử tỷ lệ. N2 kiểm riêng TRUE OR CONFLICT -> TRUE và FALSE OR CONFLICT -> CONFLICT bằng evaluator gốc.

Phạm vi căn cứ được dùng chỉ là nhánh mục đích; **không kết luận tỷ lệ nào đúng, không ghi fact tỷ lệ thành PROVIDED, không dùng ca này chứng minh đã tính đúng trần khấu trừ**. Nếu mục đích không đủ căn cứ và tỷ lệ còn CONFLICT thì vẫn chưa được phát kết luận tương tự. Đây là phân xử tính nhất quán của oracle với contract Dev, không thay thế thẩm định pháp lý.

Quyết định hai dòng ở N2_ORACLE_ADJUDICATION.csv. Sau khi áp lớp phân xử N2, 30/30 lượt nhất quán với kỳ vọng đã phân xử; phải luôn báo kèm số gốc 28/30 và hai đính chính, không gọi đó là điểm trên oracle nguyên bản.

## Giới hạn và bước sau

- Đóng vòng sửa B1/B2/B3 trong supported scope; không cần giao Antigravity sửa tiếp ba lỗi đã được kiểm.
- Bridge vẫn là bộ trích fact ngữ pháp hẹp, không phải hệ thống phân tích HĐLĐ hoàn chỉnh. Nhiều giá trị khác phạm vi còn chủ động HOLD; derived/external facts chưa đủ nguồn vẫn MISSING/HOLD.
- Sẵn sàng làm đầu vào cho bước ghép Dev có kiểm soát sau; chưa nối vào Risk/model hoặc bản chạy chung trong lần này. Các kết quả Codex thuộc gói riêng, không được coi là đã tích hợp chỉ vì bridge đạt.
- Không gọi model, không D3, không mở T1/T2; main/Gold/RC02/corpus/Graph/Fix2 giữ nguyên, NĐ293 ngoài runtime. Chưa push/merge/đăng/gửi ai.

Biên nhận N2_REVIEW_RECEIPT.json; log REPRODUCTION_LOG.json; kết quả tái lập ở reproduction/out. Oracle gốc và gói nhận ở unpacked giữ nguyên.
