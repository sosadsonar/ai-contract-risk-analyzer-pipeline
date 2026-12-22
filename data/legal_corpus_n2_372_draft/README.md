# Corpus 372 · DRAFT nội dung

Bản đề xuất thêm180 đơn vị trên nền192 của PR58 c580f45, gồm75 BLLĐ,91 NĐ145 và14 NĐ293. Các mục cũ giữ nguyên. PROVENANCE.csv ghi source locator và hash cho delta, không phải phê duyệt pháp lý. PDF nguồn không nằm trong Git.

Mapping và71 cạnh giống hệt bản192. Thư mục này chỉ đề xuất mở rộng nội dung, chưa có mapping hoặc cạnh mới. Đường dẫn192 và biên nhận đã duyệt giữ nguyên, runtime mặc định không đổi. Chỉ load với allow_draft hoặc cấu hình Dev theo workflow hiện có. Không đổi APPROVED để chạy demo.

Ngày thực nghiệm18/12/2026, hợp đồng synthetic bắt đầu2027 là giới hạn cần xác minh theo ngày áp dụng thật. NĐ293 dừng hiệu lực theo metadata31/12/2026. Một số khoản NĐ145 có amendment metadata riêng, cơ quan và dẫn chiếu cần review trước dùng thật. Giữ PENDING cho180 mục mới. Không tạo hoặc kế thừa biên nhận duyệt cho chúng.

Đã kiểm bytes LF, checksum,192 bản ghi gốc bất biến và180 dòng nguồn. Mã nguồn PR58, Qwen3.5:4b local thật chạy4 lượt nội dung này, hai vai ×Graph ON/OFF, DOCX xuất được. Trên5 vị trí cài risk, ID đích trong top8 là4/5 OFF và3/5 ON, ID đích ở đầu ra2/5 ở cả hai. Đây là chẩn đoán Dev, không phải F1. Còn lỗi chọn căn cứ, thiếu context và claim sai SUPPORTED. Không đề nghị bật bản này vào demo chính thức.

Nguồn chính thức tham chiếu https://vanban.chinhphu.vn/?docid=217002&pageid=27160 https://vanban.chinhphu.vn/?docid=201967&pageid=27160 https://vanban.chinhphu.vn/?docid=215832&pageid=27160 và NĐ10/2024 https://vanban.chinhphu.vn/?docid=209657&pageid=27160. NĐ399/2026 thay293 từ2027, chưa được nạp trong bản này.

Cần review riêng phạm vi pháp lý, ngoại lệ, ngữ cảnh cha/con và lựa chọn căn cứ trước phát hành. Dữ liệu hợp đồng synthetic, đáp án, raw output và thư viện runtime không được công bố trong thư mục này.
## Cấu hình chốt Dev 372/71

Từ bản gốc n2_integration_B_content_20261219, bản validity1 chỉ đóng hiệu lực nội dung cũ BLLD2019:art53:cl4 sau 30/06/2026. Đối chiếu [Nghị quyết 66.18/2026/NQ-CP](https://vanban.chinhphu.vn/?docid=218181&orggroupid=2&pageid=27160) và [Phụ lục I.4, C.II](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/5/66.18-3.pdf#page=15). Chưa bổ sung văn bản thay thế, không dùng bản này để kết luận về điều kiện cho thuê lại lao động. Giữ trạng thái DRAFT. Mốc 28/02/2027 là giới hạn kỹ thuật cho lần đánh giá nội bộ, không xác nhận hiệu lực toàn bộ corpus.

Dùng evaluation/n2_372.env.example từ gốc repo với Ollama loopback, model qwen3.5:4b và SQLite riêng runtime/legal_embeddings_372.sqlite3. Kiểm tra Index với manifest mới trước khi chạy. SQLite bản gốc cần cập nhật metadata dù văn bản embedding giữ nguyên. Không thay đổi các mốc đối chứng cũ.
Chạy từ gốc repo sau khi đã chọn môi trường theo evaluation/C_HANDOFF.md. Dùng bản cấu hình evaluation/n2_372.env.example trong môi trường riêng, không ghi đè .env đã có. Đặt thư mục encoder theo EMBEDDING_MODEL_DIR trong .env hoặc dùng runtime/ait-dea33aa1ab339f38d66ae0a40e6c40e0a9249568. Ollama chỉ lắng nghe tại 127.0.0.1 cổng 11439.

- Kiểm tra file có sẵn bằng `python -B scripts/c_build.py --n2-372 --verify-only`.
- Chỉ khi thiếu hoặc không khớp, dựng file bằng `python -B scripts/c_build.py --n2-372`. Lệnh này ghi lại SQLite 372. Sao lưu file cũ nếu dùng làm bằng chứng.
- Kiểm tra cả khởi động backend. Kiểm tra SQLite riêng lẻ chưa kiểm được cửa sổ hiệu lực của luật.
