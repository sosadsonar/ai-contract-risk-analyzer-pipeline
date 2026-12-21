# Δ1 · Rà soát và đề xuất sửa hợp đồng trong Dev

Dự thảo ngày 21/12/2026 cho BRD 0.6, SRS 1.5 và TDD 0.3. Chờ duyệt trước khi thay đổi yêu cầu phát hành.

## Mục tiêu sản phẩm (BRD)

Người dùng tìm được câu gây rủi ro, hiểu lý do, kiểm căn cứ và có thể sao chép một phương án thương lượng theo vai. Ứng dụng không tự sửa hợp đồng. Nội dung được đề xuất cần người dùng kiểm tra lại. Phải phân biệt vi phạm, điều khoản chưa rõ và điều khoản có thể thương lượng. Không coi việc thiếu thẻ là xác nhận hợp đồng an toàn.

## Điều kiện chấp nhận (SRS)

1. Giữ v1 cho kết quả phiên và xuất mặc định. Trong Dev, mở giao diện bằng `npm run dev:draft`. Cả kết quả và DOCX dùng `view=draft` cho cùng phiên. V2 có thể có `recommendation.action` và `recommendation.suggested_text` bên cạnh giải thích.
2. Chỉ đưa câu sửa khi có đủ bằng chứng cho đúng vấn đề. Kiểm văn bản, điều, khoản, nội dung và điều kiện thực tế. Chỉ cho phép các trường hợp liên kết và nhiều căn cứ đã định nghĩa. Không trộn dữ liệu nhận diện vào câu sửa. Thẻ cần xem xét không có đề xuất. Thiếu đề xuất không làm mất thẻ.
3. Đổi vai phải tạo kết quả đúng vai. Nếu không sao chép tự động được, chọn văn bản để người dùng sao chép thủ công. Word phải khớp giải thích, hành động và câu sửa của tất cả thẻ trong phiên. Sau khi xóa, không thể đọc lại kết quả qua API. Tệp đã tải vẫn do người dùng giữ.
4. Trước khi phát hành, cần duyệt nội dung pháp lý, dữ liệu được phép dùng và đo tách biệt trên hợp đồng chưa dùng để phát triển. So sánh cả ý nghĩa giải thích và hướng của nghĩa vụ. Không lấy kết quả ghép nhiều phiên làm bằng chứng E2E.

## Thiết kế và nghiệm thu (TDD)

- Đường thử dùng `APP_ENV=dev`, `DEV_LLM_PROVIDER=local`, `GEMINI_MODEL_ID=qwen3.5:4b`, `DEV_QWEN_LOW_MEMORY=true`, `RISK_BATCH_SIZE=1`, `LLM_PARALLELISM=1`, `CLAUSE_BATCH_SIZE=2`, `LLM_TIMEOUT_SECONDS=180`. Đặt `OLLAMA_BASE_URL` tới Ollama cục bộ. Cấu hình tiết kiệm bộ nhớ dùng ngữ cảnh 6144, batch 128 và không bật suy nghĩ. Kiểm tra giới hạn bộ nhớ và độ dài đầu vào trên máy đích.
- `DEV_LOCAL_PROTECTED=true` chọn bộ truy xuất hiện có. Cấu hình đường dẫn corpus, mô hình và chỉ mục phù hợp, CPU, Graph và số bản dự phòng baseline theo gói bàn giao. Xác minh cả provider thực tế và trạng thái bộ truy xuất. Chỉ kiểm mode không đủ để loại trừ fallback.
- Risk dùng câu đã che thông tin. Một số tình huống hẹp dùng xác nhận hoặc trích cụm từ qua mô hình rồi đối chiếu với điều khoản và ứng viên. Kiểm tra giới hạn số, nhóm nghề, ngoại lệ và mâu thuẫn. Không thêm nguồn ngoài danh sách để chứng minh vi phạm. Mọi điều chỉnh chỉ ở luồng được bật. Không dùng tên tệp, số hợp đồng hay danh sách mốc để ra quyết định.
- Đối chiếu cả tiêu đề điều khi đọc khoản tách rời. Ví dụ, xem [Điều 17 trong văn bản hợp nhất](https://datafiles.chinhphu.vn/cpp/files/vbpq/2025/9/125-vbhn-vpqh.pdf#page=7). Liên kết toàn văn chỉ để tra cứu, cần duyệt đúng phiên bản áp dụng.
- Theo dõi riêng số thẻ sai, bỏ sót, nhãn, mức, nguồn, liên kết, ý nghĩa, nội dung Word và chi phí gọi mô hình. Kiểm soát nguy cơ bỏ sót câu ghép bằng các biến thể có nghĩa vụ độc lập. Các quy tắc ngôn ngữ hẹp có thể bỏ sót cách diễn đạt khác.
