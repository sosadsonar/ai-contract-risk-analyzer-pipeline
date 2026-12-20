# Làm sao để hệ thống tìm đúng căn cứ pháp lý?

**CRA Pipeline · Kế hoạch cải thiện retrieval · 18/12/2026**  
Bản trình bày cho nhóm dự án · Các kết quả bên dưới là số đo ban đầu. Các phương án cải tiến đang ở giai đoạn đề xuất.

> **Đề xuất trước deadline**  
> Ưu tiên xác định vì sao căn cứ đúng bị bỏ sót và cải thiện cách xếp hạng hiện tại. Nếu kết quả trên tập phát triển cho thấy cần tìm kiếm theo ngữ nghĩa, nhóm sẽ dùng **SQLite + NumPy**. Vector Database chuyên dụng nằm ngoài phạm vi đồ án.

## 1. Một cảnh báo đúng vẫn có thể thiếu căn cứ

Trong lần chạy thử hợp đồng của một chuyên viên đối soát công nợ, Gemini nhận ra **4 trong 5 tình huống rủi ro** được đưa vào hợp đồng. Chỉ **2 trong 5** có căn cứ phù hợp trong báo cáo. Hai trường hợp dưới đây cho thấy vì sao cùng một thông báo “chưa đủ căn cứ” lại cần hai hướng xử lý khác nhau.

| Điều khoản trong hợp đồng thử | Điều nhóm quan sát được | Câu hỏi cần giải quyết |
|---|---|---|
| Công ty giữ bản chính bằng tốt nghiệp | Kho V2 có khoản 1 Điều 17, nhưng báo cáo không dẫn được căn cứ | Hệ thống có đưa đúng khoản luật vào danh sách cho Gemini không? Nếu có, vì sao trích dẫn không xuất hiện trong báo cáo? |
| Nhân viên phải làm thêm dù đã từ chối | Kho V2 thiếu Điều 107, căn cứ mục tiêu của tình huống này | Kho cần bổ sung nội dung nào và ai sẽ kiểm duyệt? |

Đây là quan sát trên một hợp đồng tổng hợp. Báo cáo Word chỉ cho thấy kết quả cuối, nên chưa thể quy mọi lỗi cho thuật toán tìm kiếm.

## 2. Căn cứ đúng có thể bị loại ở đâu?

Với mỗi đoạn hợp đồng đã che thông tin cá nhân, mô hình đầu tiên dự đoán chủ đề. Hệ thống kết hợp chủ đề với mức độ trùng khớp từ khóa để xếp hạng các căn cứ còn hiệu lực. Sau đó, đồ thị liên kết giữa các điều luật có thể bổ sung căn cứ liên quan. Mô hình thứ hai nhận tối đa 8 ứng viên để đánh giá rủi ro.

**Phát hiện quan trọng nhất là nhãn chủ đề có thể quyết định gần như toàn bộ danh sách.** Công thức hiện tại dành 70% trọng số cho nhãn và 30% cho từ khóa. Với bảng ánh xạ của kho V2, sự chênh lệch thể hiện ngay cả trong ví dụ cực đoan sau.

| Căn cứ | Điểm xếp hạng trước khi mở rộng đồ thị |
|---|---:|
| Có ánh xạ với nhãn dự đoán, dù không khớp từ khóa | Ít nhất **0,455** |
| Không có ánh xạ, dù khớp từ khóa tốt nhất | Tối đa **0,300** |

Ở **7 trong 12 nhãn**, số căn cứ được ánh xạ đã đủ lấp đầy cả 8 vị trí. Khi đó, căn cứ ngoài ánh xạ chỉ có thể quay lại qua bước mở rộng đồ thị.

### Thử thay một yếu tố duy nhất

Nhóm giữ nguyên 5 câu hỏi kiểm tra kho luật X-25, ngày phân tích và đáp án. Lượt thứ hai cố ý gán cả 5 câu vào nhóm “Khác” (`OTHER`).

| Số ca tìm đúng căn cứ trong 5 vị trí đầu | Tắt đồ thị | Bật đồ thị |
|---|---:|---:|
| Dùng nhãn có sẵn | 5/5 | 5/5 |
| Đổi toàn bộ sang “Khác” | 0/5 | 0/5 |

Ở lượt đầu, cả 5 đáp án đều nằm trong 3 vị trí được giữ nguyên khi bật đồ thị. Ở lượt sau, cả 5 đều nằm ngoài danh sách 8 ứng viên cuối cùng. Phép thử này cho thấy hệ thống nhạy với nhãn đầu vào. Muốn biết Gemini đã gán nhãn gì trong một phiên cụ thể, nhóm cần ghi nhận kết quả trung gian ngay khi đánh giá.

## 3. Lộ trình ba milestone

| Giai đoạn | Câu hỏi chính | Kết quả để nhóm ra quyết định |
|---|---|---|
| **A · Đo và chẩn đoán** | Căn cứ biến mất ở bước nào? | Bảng nguyên nhân theo từng ca và số đo ban đầu có thể tái lập |
| **B · Tối ưu cách xếp hạng** | Có thể cải thiện bao nhiêu bằng các thành phần sẵn có? | So sánh trên cùng dữ liệu và lựa chọn cấu hình tốt nhất trước deadline |
| **C · Tìm kiếm nâng cao** | Tìm theo nghĩa có giải quyết được những lỗi còn lại với chi phí hợp lý? | Quyết định giữ B hoặc bổ sung thành phần đã chứng minh được giá trị |

### A · Nhìn thấy đường đi của từng căn cứ

Nhóm đã có công cụ đo và so sánh khi bật hoặc tắt đồ thị. Việc cần bổ sung là một bảng cho biết căn cứ đúng đứng thứ mấy khi tìm bằng từ khóa, sau khi kết hợp nhãn và sau khi mở rộng đồ thị. Nếu căn cứ đã đến được Gemini, nhóm chuyển sang kiểm tra bước chọn và xác thực trích dẫn.

**Điểm cần tháo gỡ sớm** là quyền truy cập gói dữ liệu phát triển D1/D2 đã duyệt. Bản làm việc tại thời điểm rà soát còn thiếu gói này. Nhóm vẫn có thể kiểm tra công cụ và bổ sung tình huống tổng hợp, nhưng 5 câu hỏi X-25 chưa đủ để chọn thuật toán dùng chính thức.

### B · Cho từ khóa cơ hội tìm lại căn cứ bị bỏ sót

Nhóm sẽ thử giảm trọng số nhãn, sau đó thử để từ khóa và nhãn lập hai danh sách độc lập rồi gộp theo thứ hạng (RRF). Mục tiêu là giữ được những căn cứ khớp mạnh với câu chữ kể cả khi mô hình phân loại nhầm chủ đề.

Một số lỗi cần thêm ngữ cảnh. Chẳng hạn, khoản thử việc ghi “90 ngày”, còn yêu cầu bằng đại học nằm ở khoản mô tả vị trí. Nếu kết quả ở A cho thấy thiếu thông tin này, nhóm sẽ thử đưa chức danh vào truy vấn và kiểm tra xem các trường hợp khác có bị ảnh hưởng hay không.

**Có thể dừng ở B** nếu phương án đơn giản đã đạt mục tiêu và các lỗi còn lại chủ yếu do thiếu luật hoặc do mô hình chọn trích dẫn. Khi chưa thấy khác biệt đáng tin cậy, ưu tiên giữ cấu hình hiện tại.

### C · Dùng SQLite + NumPy khi cần tìm theo nghĩa

Một hợp đồng có thể viết “ở lại hoàn tất đối soát” trong khi kho luật dùng cụm “làm thêm giờ”. Nếu dữ liệu D2 cho thấy những khác biệt như vậy vẫn khiến hệ thống bỏ sót căn cứ, nhóm sẽ thử embedding, tức cách biểu diễn ý nghĩa văn bản bằng dãy số.

| Thời điểm | Hệ thống sẽ làm gì? |
|---|---|
| Khi cập nhật kho luật | Tính trước embedding của luật và lưu trong SQLite, gắn với phiên bản nguồn và mô hình. |
| Khi khởi động | Kiểm tra phiên bản rồi nạp các vector luật vào bộ nhớ. |
| Khi phân tích hợp đồng | NumPy so sánh từng đoạn đã che thông tin cá nhân với toàn bộ căn cứ còn hiệu lực. Vector hợp đồng chỉ tồn tại trong bộ nhớ. |
| Khi phần tìm theo nghĩa gặp lỗi | Quay về phương án B nếu kho luật vẫn hợp lệ và ghi nhận sự cố để đánh giá. |

**Vì sao lựa chọn này phù hợp?** Với 192 mục luật, nếu mỗi mục có một vector 768 chiều dùng số thực 32 bit, toàn bộ ma trận chỉ chiếm khoảng **576 KiB**. Trong phép thử cục bộ với vector ngẫu nhiên đã nạp vào RAM, NumPy tính và xếp hạng 52 truy vấn trong khoảng **1,21 ms ở trung vị** và **1,44 ms ở phân vị 95**. Phép đo chưa tính thời gian tạo embedding, cũng chưa cho biết chất lượng tìm kiếm.

Với quy mô này, nhóm có thể so sánh chính xác toàn bộ kho mà không phải vận hành thêm dịch vụ. Chi phí cần đo kỹ nhất khi mở C là thời gian chạy mô hình embedding, bộ nhớ và số ca tìm đúng tăng thêm. Chỉ thử mô hình chấm lại thứ hạng khi căn cứ đúng đã xuất hiện trong danh sách rộng nhưng thường bị xếp thấp.

## 4. Thế nào là cải thiện thực sự?

**Chỉ số chính của retrieval là M8, tức Recall@5.** Một ca được tính là đạt khi đúng mã căn cứ chuẩn xuất hiện trong 5 vị trí đầu. Căn cứ đứng thứ 6–8 vẫn đến được Gemini nhưng chưa đạt M8.

| Điều cần chứng minh | Cách đánh giá |
|---|---|
| Tìm đúng căn cứ thường xuyên hơn | So sánh cùng đầu vào khi bật và tắt đồ thị. Báo cả ca tìm lại được và ca từng đúng nay bị mất. |
| Báo cáo hữu ích hơn | Kiểm tra riêng khả năng phát hiện rủi ro, hiệu lực của trích dẫn và mức độ căn cứ thực sự hỗ trợ kết luận. |
| Chi phí phù hợp | So sánh thời gian toàn luồng, bộ nhớ và chi phí trên cùng máy. Tách chi phí khởi động khỏi từng lần phân tích. |

Nhóm dùng D1/D2 để phát triển. Sau khi chốt phiên bản, nhóm mới đánh giá chính thức trên T2 với nhãn do pipeline dự đoán. Mục tiêu theo BRD là **ít nhất 27 trong 30 lỗi chèn có căn cứ chuẩn trong Top 5**. Đây là mục tiêu cần kiểm chứng.

## 5. Đề nghị nhóm thống nhất trước deadline

1. **Ưu tiên A và B.** Bố trí người phụ trách gói dữ liệu D1/D2 và người duyệt các căn cứ còn thiếu trong kho.
2. **Giữ C có điều kiện.** Kiến trúc SQLite + NumPy đã chốt. Việc triển khai phụ thuộc vào kết quả D2 và thời gian còn lại.
3. **Tách các lỗi khác khỏi điểm retrieval.** Sửa lỗi cắt câu giải thích riêng. Thống nhất cách hiển thị quan hệ phụ thuộc giữa hai khoản trước khi mở rộng chức năng đang dùng để phát hiện mâu thuẫn.

---

**Tài liệu tham khảo** — [Kế hoạch triển khai chi tiết](./RETRIEVAL_AUDIT_AND_PLAN_2026-12-18_SQLITE_NUMPY.md) · [BRD §8 về đánh giá](../docs/BRD_AI_Labor_Contract_Risk_Analyzer_v0.6.md) · [TDD §14 và §18.5 về retrieval và M8](../docs/TDD_AI_Labor_Contract_Risk_Analyzer_v0.3.md)
