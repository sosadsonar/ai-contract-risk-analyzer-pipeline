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