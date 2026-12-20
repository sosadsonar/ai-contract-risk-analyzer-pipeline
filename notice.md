Sơ đồ này **hợp lý** cho quy mô 192 căn cứ, nhưng cần chỉnh vài chi tiết kỹ thuật khi nối với cấu trúc JSONL thực tế.

### 1. Đánh giá sơ đồ & các điểm cần chỉnh

Với 192 dòng, ma trận `float32` trong RAM chỉ tốn dưới 1 MB:

Dùng SQLite + nạp RAM + NumPy nhanh (cấp độ microsecond) và không cần kéo thêm FAISS, ChromaDB hay `sqlite-vec`.  
Các chỗ cần chỉnh lại trên sơ đồ dựa trên mẫu JSONL (`BLLD2019:art126`):

* **Ghép ngữ cảnh trước khi embed (không chỉ đưa `content`):** Trong file mẫu có `document_name`, `article`, `clause`, `point`, `parent_path`. Nếu chỉ embed mỗi `content`, khi dữ liệu mở rộng sang các khoản/điểm rời (`clause`/`point` khác `null`) hoặc cùng số Điều ở nhiều luật khác nhau sẽ mất ngữ cảnh văn bản gốc. Nên dựng riêng chuỗi đầu vào kiểu `f"{document_name} - Điều {article}: {content}"` để embed, còn SQLite giữ nguyên các cột JSON gốc.

* **Đo độ dài token thực tế của cả 192 dòng:** `BLLD2019:art126` tương đối ngắn, nhưng các điều luật khác để `clause: null` có thể dài vượt `256` hoặc `512` tokens và bị model cắt cụt âm thầm ở phần cuối. Cần kiểm tra max token trước khi chọn model (hoặc tách xuống cấp `clause`).
* **Đổi thứ tự lọc hiệu lực lên TRƯỚC bước lấy Top K:** Sơ đồ ghi bước cuối là `Top K căn cứ còn hiệu lực`. Phải lọc bằng `effective_from <= target_date AND (effective_to IS NULL OR effective_to >= target_date)` **trước** khi lấy Top K, tránh trường hợp lấy Top K xong mới loại bản hết hiệu lực làm hụt số lượng kết quả. Lưu ý truyền `target_date` theo ngày ký/hiệu lực hợp đồng nếu xử lý hợp đồng cũ.
CHƯA KỂ TRONG CORPUS v3 (bản corpus cuối ta sẽ dùng) có thêm rất nhiều điều khoản dài, nên cân nhắc thật kỹ đấy.

* **L2-normalize sẵn:** Normalize L2 ngay lúc dựng kho và lúc encode câu hỏi thì `cosine similarity` chỉ còn phép nhân ma trận `matrix @ q`.

* **Rủi ro dense-only:** (Không phải lo vì đã có RRF) Semantic search thuần dễ bỏ sót câu điều khoản chứa từ khóa pháp lý cứng hoặc số điều cụ thể.


### 2. Embedding model cho Tiếng Việt

* **Nên dùng (cân bằng nhất về độ chính xác, dễ cài và không cắt cụt):** **`AITeamVN/Vietnamese_Embedding`** (bản v1, vì tác giả ghi chú v2 hơi giảm nhẹ trên miền pháp luật). Chỉ mất vài giây build 192 dòng và không cần cài `pyvi` hay viết prefix. Hỗ trợ lên tới 2048 token nên không sợ là có Khoản nào bị quá dài
do không còn nhiều thời gian nên **CHỐT** luôn


### 3. Chẩn đoán lại số liệu Milestone B & lỗ hổng ở C01

* **Tách riêng 4 ca rớt do runtime trước khi đặt kỳ vọng vào embedding:** `D2` đạt `23/30` (hụt 7 ca), còn `D2 runtime` đạt `19/30` (hụt 11 ca) — mất **4 ca** thuần vì điều kiện runtime. Nếu 4 ca đó hỏng do phân đoạn cắt mất chủ ngữ/điều khoản, đổi sang embedding trên cùng chunk bị cắt chưa chắc cứu được. C01 cần phân loại riêng nhóm `4 ca runtime` và `7 ca D2 gốc`.

* **Hiện tượng `Recall@5 == Recall@8` trên cả D2 và D2 runtime:** Cả hai tập đều giữ nguyên `23/30` và `19/30` từ Top 5 đến Top 8, nghĩa là hạng 6–8 đang không đóng góp hit nào. Trong C01 cần đo ngay `Recall@15`, `Recall@20`, `Recall@50` của B để phân biệt sớm lỗi *xếp hạng* (đủ cơ sở chạy C03/C04) với lỗi *không lấy lên được*.

* **Thiếu 2 nguyên nhân lỗi trong C01:** Nên bổ sung thêm:
* Lỗi phân loại nhãn / thuế suất nhãn (nhánh Label của B đẩy sai nhóm luật).
* Lỗi lọc hiệu lực hoặc sai phiên bản văn bản (`effective_from` / `effective_to`).


### 4. Cần cân nhắc thêm:
* **Cân nhắc mốc trần độ chính xác (upper-bound):** Trước khi loại bỏ embedding ở C03, nên chạy đối chứng offline với model `AITeamVN/Vietnamese_Embedding`. Như vậy mới biết lỗi là do *mô hình quá nhỏ* hay do *semantic search bản chất không giải quyết được 11 ca đó*.

* **Các chi tiết C02 còn thiếu trong bản nháp kế hoạch:**
* Ghép metadata (`document_name`, `article`, `clause`, `point`) vào chuỗi đem embed.
* Lọc hiệu lực (`effective_from` / `effective_to`) **trước** khi lấy Top K; chốt rõ `target_date`.
* Kiểm tra độ dài token thực tế trên **cả 192 dòng JSONL lẫn query của `D2 runtime`**.
* Lưu `model_name`, `dim`, `prefix`, `content_hash` vào SQLite và L2-normalize sẵn vector.
* Mask PII nhưng giữ nguyên mốc thời gian, tỷ lệ % và con số pháp lý.


### 5. Mâu thuẫn về `Retrieval p95 ≤ 20 ms` trên CPU

* **Phải tách 2 con số latency:** Phép nhân NumPy cosine trên 192 vector rất nhẹ, nhưng **bước encode câu điều khoản qua Transformer bằng PyTorch ở `batch_size=1` trên CPU** mới là phần tốn thời gian và dễ dao động mạnh (nhất là khi thiếu RAM hoặc chạy song song).
* Nên là retrieval p95 sẽ phải xem xét lại: không tính encode
(maybe `search_fusion_p95`: thời gian lọc hiệu lực + cosine + RRF + Legal Graph.)

* **Với C04 (Reranker):** Chấm chéo 15–20 cặp (điều khoản × căn cứ) trên CPU nhiều khả năng đẩy latency vượt xa `20 ms`. Cần quy định rõ C04 có được phép nới ngân sách latency hay chỉ chạy ở luồng chậm/offline.

### 5. Nguy cơ overfitting & điểm mờ kỹ thuật ở C03

* **Không cộng điểm trực tiếp giữa B và Embedding:** Điểm BM25 không bị chặn trên, còn cosine của E5 lại dồn trong khoảng `0.7`–`1.0`. Hai biến thể *bảo vệ Top đầu* và *có điều kiện* rất dễ phụ thuộc vào ngưỡng cosine ăn may trên 30 ca. **RRF (dựa trên thứ hạng)** an toàn hơn để làm baseline hybrid.
* **Quá nhiều biến thể/siêu tham số trên cỡ mẫu nhỏ:**
* `D2` (`n=30`): 1 ca = `3.3%`.
* `D1` (`n=14`): 1 ca = `7.1%`.
* `X-25` (`n=5`): 1 ca = `20.0%`.
* Chạy 5 phương án rồi chọn lại `k` của RRF, ngưỡng bảo vệ Top đầu và ngưỡng kích hoạt *có điều kiện* vẫn dễ overfit dù không hardcode ID luật. Nên **chốt cứng công thức và không gian tham số trước khi chạy** (ví dụ RRF mặc định `k=60`, chỉ giữ các biến thể đơn giản nhất có thể giải thích từ dữ liệu C01).


* **Khóa rõ kích thước tập ứng viên vào `Legal Graph`:** Sơ đồ C03 vẽ `Gộp thứ hạng → Legal Graph → Top 8 căn cứ`. Cần ghi rõ và cố định số lượng ứng viên đi vào Graph (ví dụ Top 8 vs Top 16 vs toàn bộ pool đã gộp) để không vô tình cắt mất căn cứ cần cho Graph mở rộng. Kiểm tra thêm `Graph OFF` để biết bản thân Graph đang cộng hay trừ bao nhiêu ca trên `D2` và `D2 runtime`.

### 6. Mục tiêu điểm số (Mục 4) đang quá cực đoan

* `D2` (`23/30 → ≥ 27/30`) đòi cứu **≥ 4/7** ca sót (`57.1%`), `D2 runtime` (`19/30 → ≥ 24/30`) đòi cứu **≥ 5/11** ca sót (`45.5%`), đồng thời đòi **0 ca hồi quy** trên cả `D1`, `Dev50 AI`, `Dev50 Qwen` và `X-25`.
* Với bộ xếp hạng toàn cục không dùng rule riêng, chỉ cần dịch thứ tự 1–2 ca sát ngưỡng trên `Dev50` là không đạt cổng. Nên tách thành 2 mức rõ ràng:
* **Mục tiêu phấn đấu:** giữ bảng hiện tại để theo dõi.
* **Tiêu chí giữ lại (ship gate):** quy định trước `net gain` tối thiểu trên `D2`/`D2 runtime` và số ca tụt tối đa chấp nhận được trên tập guard (ví dụ `≤ 1` ca trên `Dev50`, `0` ca trên `X-25`).



### 6. Thứ tự hành động đề xuất

1. Làm **C01** trước: tách riêng `4 ca runtime` và `7 ca D2 gốc`, đo thêm `Recall@15/20/50` và `Graph OFF` của Milestone B.
2. Dùng MiniLM chỉ để verify code pipeline C02. Chạy benchmark chính với **`multilingual-e5-small`** (đúng prefix) và kèm **1 model tiếng Việt chạy offline** làm mốc trần so sánh.
3. Sửa thiết kế C02 (ghép metadata, lọc hiệu lực trước Top K, hash SQLite, L2-normalize). Thời gian 20ms không nên là của toàn bộ quá trình.
4. Chốt trước công thức C03, kích thước pool vào `Legal Graph`, và tiêu chí ship/rollback trước khi chạy sweep.
