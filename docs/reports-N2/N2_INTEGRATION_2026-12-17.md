# Phạm vi đối chiếu gói N2 ngày 17/12/2026

## Tái lập đúng phiên bản

`INTEGRATION_PIN.json` và biên nhận kèm theo thuộc gói kiểm tra nội bộ ở commit `90792da1cd273ea2b71eb01d1857476a0ec32d81` của [PR #54](https://github.com/sosadsonar/ai-contract-risk-analyzer-pipeline/pull/54). Khi kiểm tra từ Git, dùng một worktree riêng tại commit này và môi trường Python của Pipeline.

```powershell
git -c submodule.recurse=false worktree add --detach ../n2-review-90792da 90792da1cd273ea2b71eb01d1857476a0ec32d81
python ../n2-review-90792da/scripts/verify_n2_review.py
```

Đối với gói đã giải nén, chạy lệnh trong [hướng dẫn của gói](../../README_N2_REVIEW.md). Giữ nguyên các giá trị băm và tệp biên nhận gốc. Nếu lệnh báo lệch checksum, kiểm tra lại commit, bộ tệp và định dạng xuống dòng trước khi tiếp tục.

## Phân biệt với bản tích hợp

Khi ghép với `main` ở `f40fc5d`, năm tệp trong danh sách kiểm tra đã thay đổi so với gói gốc.

- `backend/app/clause/eligibility.py`
- `backend/app/clause/structure_parser.py`
- `backend/app/legal/corpus_review.py`
- `backend/app/legal/baseline_retriever.py`
- `backend/app/result/report_model.py`

Bộ xác minh phải báo sai khác nếu dùng pin cũ để kiểm cây mã đã ghép. Chỉ dùng kết quả của gói cũ cho đúng phiên bản đã kiểm. Một lần nghiệm thu trên mã tích hợp cần pin riêng, kiểm tra lại và biên nhận mới.

#54 kế thừa các commit của #50. Phạm vi dữ liệu và các mục đang chờ xác nhận được ghi trong [báo cáo offline](N2_OFFLINE_2026-12-17.md). Vẫn giữ Dev191 ở trạng thái DRAFT, 16 HOLD_RUNTIME và các giới hạn của C5, C6, M6. Việc ghép mã không thay đổi corpus mặc định.
