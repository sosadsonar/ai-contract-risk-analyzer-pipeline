---
title: ACRA — Phân Tích Rủi Ro Hợp Đồng Lao Động (2018–2026)
emoji: ⚖️
colorFrom: yellow
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
---

# ACRA — Hệ Thống AI Phân Tích Rủi Ro Hợp Đồng Lao Động (Đa Thời Kỳ 2018–2026)

Ứng dụng rà soát hợp đồng lao động Việt Nam (PDF có chữ / DOCX) theo hai góc nhìn (**Người lao động** / **Người sử dụng lao động**), tự động nhận diện mốc thời gian ký/hiệu lực, đối chiếu kho pháp lý đóng **53 văn bản · 7.576 điều khoản nguyên văn (2018–2026)**, kiểm chứng trích dẫn chống bịa luật và xuất báo cáo DOCX/PDF.

## Cấu hình Secret bắt buộc trên Hugging Face Space
Vào **Settings → Variables and secrets → New secret**:
- `OPENROUTER_API_KEY`: API key OpenRouter của bạn (hoặc dùng `GEMINI_API_KEY` nếu gọi Google AI Studio trực tiếp).
- *(Tuỳ chọn)* `GEMINI_MODEL_ID`: mặc định `google/gemini-3-flash-preview`.
