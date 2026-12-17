## PR47 review (crude) report
Sau khi work với AI, t tìm được 2 lỗi và một câu hỏi ngỏ.  

Về chi tiết 2 lỗi, đọc mã nguồn và chạy thử script `pr47_bug.py`, xem output.  
bộ test đều là **expected input format** 

Về câu hỏi:  
```text
1. Đối chiếu ba chỗ.
   - PR message có dẫn chứng ca âm #5 làm căn cứ thêm tiền tố thư mời. 
   - Fixture và báo cáo đưa neg_05_job_offer_letter vào kết quả 10/10. 
   - §4.4 yêu cầu bộ nghiệm thu độc lập với bộ dùng để chỉnh quy tắc. 
-> Điểm cần xác minh là nhóm có mẫu thư mời độc lập nào đã được review 
 để nghiệm thu hay chưa. Kết quả pytest xanh chỉ xác nhận fixture hiện tại chạy qua.
```
Câu hỏi trên có căn cứ. Chạy 2 lệnh sau ở project root và xem output:  
LINUX:
```bash
rg -n -C 2 'neg_05_job_offer_letter|negative_rejected|meets_oi03_technical_gate' tests/fixtures/extraction/oi03_independent_review_cases.json reports/evaluation/oi03_scope_precheck_2026-12-08.json

rg -n -C 2 'không tune|Nguồn ca âm thật' docs/decisions/OPEN_ISSUES_HANDLE_v4.md
```

WINDOWS:
```sh
Select-String -Path 'tests/fixtures/extraction/oi03_independent_review_cases.json', 'reports/evaluation/oi03_scope_precheck_2026-12-08.json' -Pattern 'neg_05_job_offer_letter|negative_rejected|meets_oi03_technical_gate' -Context 2,2

Select-String -Path 'docs/decisions/OPEN_ISSUES_HANDLE_v4.md' -Pattern 'không tune|Nguồn ca âm thật' -Context 2,2
```

LƯU ý: Bảo AI sửa code này thì nên ẩn 1-2 hợp đồng, sau đó test code đã sửa trên hợp đồng ẩn để tránh bị overfit và hardcode 

### Sau fix

A. Kế hoạch đã thực hiện
1. Nhận diện chữ ký. 
   - Phân biệt câu đề cập đến người làm chứng với nhãn trên biểu mẫu ký tên. 
   - Khi biểu mẫu ký tên nằm chung span với điều khoản cuối, span đó vẫn được phân tích để giữ nội dung điều khoản, còn các span riêng của biểu mẫu phía sau được lọc.  
2. Tách kí tự La Mã. 
   - Khi bật rules_v1.4, parser giữ đủ I, II, I, II cùng cha và kiểm tra tính liên tiếp của từng lượt. 
   - Test hồi quy bao gồm lượt thiếu mục, mục lẻ ở cuối, danh sách con, chuỗi chữ cái h) i) và marker nằm trong vùng che PII. Runtime mặc định vẫn dùng rules_v1.3.
3. Blind test. 
   - Mình giữ HDLD001 và HDLD002 ngoài quá trình sửa code, rồi chạy test sau khi chốt bản vá và chỉ xem số liệu. 
   - Cả hai giữ nguyên ranh giới, offset và mỗi hợp đồng có thêm một span đủ điều kiện phân tích. Blind test synthetic còn bắt được lỗi lượt La Mã thiếu IV nhưng vẫn giữ nhầm đoạn đầu.
   - Có thể sửa/thêm seed (phục vụ sinh ngẫu nhiên) và chạy script `pr47_blind_test`; nó sẽ sinh ra một đống test case trong cùng folder `temp` để tiện theo dõi.

B. Kết quả kiểm thử
- 131 test liên quan pass. Ruff trên bốn tệp sửa và git diff --check đều pass.
- Suite Python offline có 1.318 test pass và 4 test deselected, 0 test lỗi.
- 33/33 test demo trong `tests/unit/test_n2_risk_dev_regressions.py` PASSED
- OI-03 vẫn reject 10/10 ca âm và accept 6/6 ca dương trên fixture hiện tại. Việc xác nhận mẫu thư mời nghiệm thu độc lập với mẫu dùng để chỉnh quy tắc vẫn cần bằng chứng về nguồn mẫu. [Tiêu chí OI-03 §4.4 (line 150)](/docs/decisions/OPEN_ISSUES_HANDLE_v4.md)