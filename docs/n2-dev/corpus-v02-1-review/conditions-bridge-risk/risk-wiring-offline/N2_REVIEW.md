# N2 rà Bridge ↔ Risk Dev — 07/12/2026

## Quyết định

**DUYỆT kiểm nối offline trong phạm vi hai kênh đã công bố. Chưa nghiệm thu suy luận Risk hoặc tích hợp semantic đầy đủ.** Giữ 16 cặp HOLD_RUNTIME, C5 NOT_MEASURED, release PENDING.

N2 đã kiểm ZIP SHA-256 `6ea2bb8d93be09c297f2a463104339caa0ad46af896ecac9a866919d5d0e2491`; manifest 873/873, Risk Dev142 109/109 và Bridge Fix3 726/726 khớp. Chạy unittest 3/3 trên bản sao sạch; suite gọi thật wrapper/adapter/assembler, 30/30 ca tích hợp đạt, 21/21 kiểm input/oracle đạt. Có 166 dòng trace, 30 dòng bảo toàn nghĩa vụ và 28 dòng unresolved. Boundary Bridge Fix3 cũng được suite chạy cô lập. Không gọi model.

## Giới hạn cần sửa cách diễn đạt

- BRIDGE_DETERMINISTIC thực sự trích fact/span và gọi evaluator Fix2.
- RISK_WIRING_WITH_STUB thực sự gọi canonicalizer/masker/corpus loader/risk_adapter/citation validator/assembler/final_result bằng phản hồi giả được ghim. Chứng minh interface và guard, không chứng minh Risk model nhận biết nghĩa vụ.
- RiskItemIn hiện chỉ nhận clause_id, masked_text, clause_labels, candidate IDs. Fact/ScopedDeductionInstance/unresolved của bridge được lưu ở envelope ngoài, **chưa được tiêu thụ bởi Risk request**. Hai kênh cùng chạy trong wrapper không có nghĩa model đã sử dụng fact đúng. Không có model PASS mới.
- Tất cả evidence provenance giữ riêng. N2 overlay chỉ ghi scope phân xử, không thay actual evaluator theo case_id; rate CONFLICT vẫn nằm trong unresolved.
- Corpus Risk Dev142 cũ thiếu art29:cl4 là khoảng trống cấu hình riêng; delta17/nguồn đã có ở gói Dev khác. Không biến nó thành yêu cầu Tú review lại hoặc sửa corpus gốc. Khi ghép delta mới cần pin, manifest và regression riêng.

## Hiệu chỉnh MISSING_INPUTS của tác giả

| Mục | Người/đầu vào đúng | Xử lý |
|---|---|---|
| MISS_01: định mức/NĐ145 | N2 | Đang rà nguồn, transcribe và hiệu lực theo điều; source chưa đủ thì HOLD |
| MISS_02: 24/11/NQ28/Luật52 | N2 | Có hồ sơ rà nguồn trước; giữ nhánh nghỉ bù HOLD. Không chờ Nhật/Tú quyết định lại hiệu lực |
| MISS_03: art29:cl4/delta17 | N2 | Có gói Dev riêng, chuẩn bị cấu hình ghép có pin; không sửa baseline Dev142 trong lần rà |
| MISS_04: HR/bảng lương/NQLĐ | Dữ liệu của từng hợp đồng/người dùng, chưa cung cấp | UNKNOWN/HOLD khi cần; không nhờ teammate bịa đủ dữ kiện hoặc coi mock là bằng chứng thật |
| MISS_05a: C5 | Minh: lineage batch + raw output trước validator của 8 phiên D1 lịch sử | N2 tính khi nhận đủ. Không đồng nghĩa cần model mới cho bản nối |
| MISS_05b: chạy model Risk mới | N2/nhóm theo cấu hình và quyền chạy được duyệt sau | Ngoài phạm vi hiện tại; chưa được chạy, không phải phụ thuộc độc quyền Minh |
| MISS_05c: freeze chung C6 | Chủ phiên bản N1/N2 và ghi nhận N3 đã có | Đối chiếu quyết định cũ trước khi hỏi lại. C5 chưa đủ nên chưa ghi CLOSED |
| MISS_06: Codex Fix3 | N2 nhận ZIP và kiểm artifact | Ba bảng đã nhất quán nhưng chưa có ZIP để chấm code; không coi việc này là chờ Tú/Sang |

## Việc tiếp theo đủ căn cứ

Đóng vòng kiểm plumbing offline hiện tại. Không yêu cầu Antigravity sửa tiếp chỉ để tăng số test. Trước semantic integration/model evaluation phải chọn contract truyền fact/instance, đối chiếu schema/privacy/canonical mapping và corpus thống nhất. Giữ scope nhỏ, không tự mở API hay thay bộ kiểm vì bộ stub đã đạt.

Không push/merge/đăng/gửi; main/Gold/RC02/corpus/Graph nguồn giữ nguyên. T1/T2 đóng, không D3, NĐ293 ngoài runtime.

Biên nhận: N2_REVIEW_RECEIPT.json. Log: REPRODUCTION_LOG.txt. Gói nhận nguyên: unpacked/. Kết quả tái lập: reproduction/out/.
