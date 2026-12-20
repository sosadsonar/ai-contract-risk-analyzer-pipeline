# Retrieval Synthetic v1

**Dùng ngay cho thử nghiệm offline.** 78 câu giả lập do AI soạn mới theo kho V2. Đây là bài tìm căn cứ liên quan đến từng đoạn. Câu phù hợp quy định cũng có thể có căn cứ liên quan. Không dùng điểm này để kết luận một hợp đồng có vi phạm, đánh giá Gemini hoặc nghiệm thu T2.

| Tập | Đầu vào | Đích | Phạm vi |
|---|---|---|---|
| Dev | [40 câu](dev/queries.json) | [40 đáp án đề xuất](dev/references.json) | 32 nhóm, 8 nhóm có thêm một cách diễn đạt với cùng nhãn và đích. Dùng để chẩn đoán và chọn cấu hình thử. |
| Test tổng hợp | `test/queries.json` | `test/references.json` | 30 ca, 30 ID đích khác Dev. Đã kiểm tra cấu trúc và tham chiếu, chưa chạy retrieval. Chỉ mở để đánh giá khi đã khóa cấu hình. |
| Đối chứng | [8 câu](control/queries.json) | [Lý do chưa chốt đích](control/references.json) | 4 thiếu dữ kiện và 4 thiếu quy định trực tiếp trong V2. Không đưa vào Recall. Không yêu cầu retriever trả danh sách rỗng. |

## Phạm vi của đáp án

- Ngày phân tích 08/12/2026, theo mốc V2 của nhóm. [Manifest](manifest.json) ghim hash dữ liệu và kho luật. Dùng bản có 192 mục và 71 cạnh. Không dùng corpus 368 hoặc đầu ra xếp hạng làm đáp án.
- Mỗi ca chấm có một ID ưu tiên do AI chọn từ kho trước khi chạy xếp hạng. Ưu tiên đơn vị trực tiếp quy định vấn đề, gồm phần dẫn nếu chính phần đó chứa quy tắc. Lý do, phiên bản và hash nội dung ở file đáp án. Các ID khác có thể liên quan nhưng không được bộ chấm exact-ID tính trúng. Không suy kết luận pháp lý từ câu giả lập.
- `source_document_id` là mã nhóm tình huống, không đại diện hợp đồng thật. Các biến thể cùng nhóm chỉ đổi câu chữ hoặc tình tiết cùng vấn đề. Cả hai tập cùng tác giả AI và dùng chung kho luật, có thể trùng chủ đề hoặc Điều. Test đo khả năng chuyển sang ID khác. Không coi Test là mẫu độc lập từ thị trường hoặc là tập được giữ kín với tác giả. Hai tập dùng chung loại tham chiếu `PROVISIONAL_DEV` để tương thích bộ chấm.
- Không dùng nguồn hạn chế N2, hợp đồng thật, D1/D2 hay T1/T2 làm văn bản đầu vào. Đây là fixture tổng hợp không PII. Không có hồ sơ duyệt của con người. Không đổi trạng thái thành Gold dựa vào kết quả kiểm tra kỹ thuật.
- Khi cần nâng cấp, người duyệt chỉ nhận mã mù, ngày và câu hỏi, tự tra toàn kho trước khi xem đáp án. Người đã xem hạng không gán mù các ca đó. Kiểm lại ID, ngoại lệ và ngày, lưu quyết định riêng theo [kế hoạch GT05](../../../plan/RETRIEVAL_GROUND_TRUTH_2026-12-19.md). Không thay đáp án để tăng điểm. Giữ v1 bất biến, tạo phiên bản mới nếu sửa.

## Mốc Dev ban đầu

[Chi tiết theo ID](dev/baseline.json) ghi hạng OFF và ON. Giá trị null là ngoài Top 8. Đếm theo câu, mỗi câu một phiếu. Nhãn do AI soạn cùng câu, chưa qua classifier của pipeline.

| Nhãn | Graph | Recall@5 | Recall@8 | Fallback |
|---|---|---|---|---|
| Cung cấp | OFF | 28/40 (70%) | 30/40 (75%) | 0 |
| Cung cấp | ON | 27/40 (67,5%) | 28/40 (70%) | 0 |
| Ép OTHER | OFF | 1/40 (2,5%) | 1/40 (2,5%) | 0 |
| Ép OTHER | ON | 1/40 (2,5%) | 1/40 (2,5%) | 0 |

Graph làm D039 từ hạng 4 xuống 8, D015 từ 8 và D025 từ 7 ra ngoài Top 8. Không có ca được cứu vào Top 5. Kiểm tra điểm từ khóa, mapping và các cạnh ở A03–A04 trước khi chọn thuật toán. Với nhãn OTHER, số liệu cho thấy độ nhạy khi cố tình thay nhãn, không phải tần suất lỗi thực tế.

## Chạy lại Dev

PowerShell 7 với NoProfile, đã khởi tạo hook Conda, đứng ở thư mục gốc. Lệnh chỉ đo Dev, không gửi dữ liệu ra ngoài.

```powershell
conda activate legal_ai
$env:PYTHONPATH = 'backend'
@'
from pathlib import Path
from app.legal.corpus_loader import load_corpus
from scripts.m8_paired_dev import evaluate_dev, score_paired
from scripts.x25_retrieval import load_cases, replay
import json
p = Path("evaluation/fixtures/retrieval_synthetic_v1/dev")
corpus = load_corpus(Path("data/legal_corpus_v2_draft"))
q, r = p / "queries.json", p / "references.json"
print(evaluate_dev(corpus, q, r))
at, cases = load_cases(q)
for row in cases.values():
    row["label"] = "OTHER"
off, on = [replay(corpus, cases, at, enabled=g) for g in (False, True)]
print(score_paired(cases, off, on, json.loads(r.read_bytes())["annotations"]))
'@ | python -B -
```

Để so sánh cấu hình mới, chỉ truyền query và label cho retriever. Đọc đáp án sau khi đã có hai danh sách OFF/ON. Chạy trên cùng ngày, cùng ngân sách. Báo thêm hạng 8, ca được/mất và fallback. Không dùng Test để điều chỉnh. Không để agent tối ưu đọc nội dung thư mục Test.
