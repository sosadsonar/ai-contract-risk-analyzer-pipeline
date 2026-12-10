# N2 — ứng viên tích hợp cục bộ 08/12/2026

Bản riêng để review kỹ thuật, dựa trên PR47 `0ac4652`; đã nhận kết quả D1/corpus do Nhật đưa lên thay phần việc giao Sang. Chưa phải bản phát hành hay nghiệm thu toàn N2.

## Đã ghép và bằng chứng

| Phần | Kết quả | Giới hạn |
|---|---|---|
| Nền Nhật | Corpus/scorer PR46, eligibility/parser/scope PR47; không mở lại các việc đã xong | PR48/49 và D3/UI nằm ngoài đợt này |
| Corpus chạy kiểm | Dev191, 71 cạnh, DRAFT; loại NĐ293; snapshot192 tham chiếu còn nguyên nghĩa | Default approved16 không thay; chưa ký X25 |
| Validator | Nguồn đã che đi qua luồng thường; guard PPE hạ cảnh báo mâu thuẫn về cần rà; giữ cảnh báo độc lập | Provider giả; chưa nghiệm thu model thật |
| Patch Dev đã có | Giữ Graph opt-in/backup/GUIDES gate, sửa OTHER của Dev TF-IDF và prompt f1446409 | Không gán điểm cũ cho eligibility/pipeline mới |
| Kiểm cục bộ | 201 ca hồi quy liên quan sau sửa review; 26 ca kiểm hẹp; 3 truy xuất Dev191 | Không CI trên commit mới; không gọi model/scorer/D3 |
| BR-011/015 | Có sidecar offset đúng hash và delta citation riêng | Giữ HOLD, Gold/oracle không đổi |

`INTEGRATION_PIN.json` ghim nội dung code, corpus, prompt, scorer, guideline và biên nhận. Revision Git cuối của gói được ghi trong biên nhận ZIP bên ngoài để tránh hash tự tham chiếu.

## Cách kiểm từ bản giải nén

Dùng môi trường Python Pipeline có sẵn, không cần tải model:

```powershell
python scripts/verify_n2_review.py
python -m pytest -o addopts='' -q tests/integration/test_n2_masked_source.py tests/unit/test_n2_retained_patches.py tests/unit/test_n2_review_corpus.py tests/unit/test_clause_taxonomy_freeze.py tests/unit/test_n2_review_findings.py
```

Các test DOCX tạo nội dung tổng hợp trong RAM và dùng provider giả. `source_masked_only` được kiểm ngay tại đầu vào validator; không đưa canonical text vào guard. Gói portable chỉ gồm source, luật công khai, ID/nhãn/offset/hash và fixture phần mềm tổng hợp, không có PDF/DOCX hợp đồng gốc, raw HTTP hợp đồng, SQLite hay secret.

`review/n2_20261208/scorer_return/` giữ source/đầu vào/báo cáo trả về của Nhật làm bằng chứng, không được chạy lại ở vòng này. Đầu vào khớp SHA-256 bản RECOVERY2. Macro-F1 0,6553485441850754 là số đo cũ trên 174 Gold EXACT / 178 dự đoán, không phải điểm mới của candidate.

## Phân loại xét tích hợp

- **ĐỦ KỸ THUẬT ĐỂ REVIEW:** source transport + guard PPE hẹp, corpus191 riêng, sửa Graph/Dev và prompt kế thừa, sidecar offset. Cần đọc kết quả review độc lập kèm gói; test PASS không phải phê duyệt pháp lý/runtime.
- **HOLD:** BR-011 (chưa rõ kiểu/điều kiện điều động), BR-015 (không đủ để chọn điểm cụ thể Điều 36.1), 16 cặp HOLD_RUNTIME, hai lượt ATVSLĐ HOLD_REPRODUCIBILITY.
- **CHƯA ĐO/CHƯA KÝ:** C5 lần đầu toàn tập, model trên bản ghép mới, X25, C6 cùng revision. Xác nhận policy cũ được giữ; không ký thay Đức Anh/N1/N3.
- **NGOÀI RUNTIME ĐƯỢC PHÉP:** NĐ293 chỉ có trong corpus192 tham chiếu. Mọi kiểm Risk trong đợt này dùng corpus191; default16 không đổi.

C6 có thể được chốt riêng khi guideline và N1/N2/N3 xác nhận cùng revision; C5 không phải điều kiện tiên quyết để đóng riêng C6. Đóng OI-10 vẫn cần đủ C1–C6. Kế hoạch C5 chỉ là đề xuất tối đa 2 request trên một subset đã ghim, chưa thực hiện và không thay C5 toàn D1.

## Tác động và quay lại

Thay đổi chỉ ở nhánh review riêng. Prompt được trả về đúng bản f1446409 trong hồ sơ N2; eligibility/parser mới thay đổi tập đầu vào nên cần phép đo mới được cho phép trước khi tuyên bố cải thiện chất lượng. Corpus/Graph giữ DRAFT opt-in, không đổi cấu hình mặc định. Baseline `0ac4652` và main `bd8e293` còn nguyên; có thể bỏ các commit cục bộ hoặc chọn từng patch sau review. Gold gốc, RC02, T1/T2 và bằng chứng cũ được giữ. Chưa push, merge, đăng hay gửi ai.

## Sửa sau review độc lập

Guard chỉ hạ đúng một cáo buộc đã ghi trên nguồn PPE miễn phí không có dữ kiện PPE/chi phí khác; không xóa cảnh báo phí thay thế hay cáo buộc độc lập. Allowlist là danh sách đường dẫn review cụ thể, không tự hút JSON/CSV mới. Source/config ghim theo LF; biên nhận review giữ byte gốc bằng `-text`. Bản giải nén kiểm cả SHA256SUMS và tệp thừa trước khi chạy test. Guideline cùng pin có revision/hash nguồn Data rõ ràng, không kèm trích đoạn D1 và không ký thay người.

Kết quả xét từng patch ở `review/n2_20261208/PATCH_REVIEW.json`. Review độc lập là review kỹ thuật bằng AI; sau một lượt sửa, 9 regression mới đã RED→GREEN và tổng 201 kiểm liên quan PASS. Không có phê duyệt con người hay nghiệm thu model được tạo ra.

## Sửa CI PR50 ngày09/12

Receipt kiểm trước ở58d767a là lịch sử. CI sau khi đăng PR phát hiện lỗi câu dẫn nút cha nhiều dòng bị nhận BM25. Đã khôi phục gate theo cấu trúc có node con, giữ nguyên yêu cầu test và bổ sung ca LF/CRLF/dòng gộp. Bộ kiểm liên quan66 ca và3 truy xuất Dev191 đã qua; CI trên head sửa mới được theo dõi riêng. Xem `review/n2_20261208/CI_RETRIEVER_FIX_20261209.json`.

## Phụ lục review ngày10/12

Xem [phụ lục nguồn/ngữ cảnh/C5 và kiểm tương thích PR48/49](review/n2_20261210/README.md). Đây là kiểm kỹ thuật AI trong lúc chờ review nhóm, không phải xác nhận của Nhật/Tú. Các gate và HOLD giữ nguyên.
