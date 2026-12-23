# Hướng Dẫn Đưa ACRA Lên Hugging Face Spaces (Miễn Phí 2 vCPU · 16 GB RAM · Online 24/7)

Vì hệ thống chạy **mô hình ONNX Embedding tiếng Việt (~2,2 GB)** + **CSDL vector `legal.sqlite3` (42,6 MB)** + **Backend FastAPI** + **Giao diện React**, gói miễn phí **Docker Space (16 GB RAM)** của Hugging Face là lựa chọn phù hợp nhất để gửi link HTTPS cố định cho thầy kiểm tra bất cứ lúc nào.

---

## Bước 1: Tạo Space mới trên Hugging Face (1 phút)
1. Đăng nhập https://huggingface.co (đăng ký miễn phí bằng email/GitHub nếu chưa có).
2. Bấm góc trên phải **New → Space**.
3. Điền thông tin:
   - **Space name:** ví dụ `acra-nhom6-labor-review`
   - **License:** `mit`
   - **Select the Space SDK:** chọn **Docker → Blank**
   - **Space hardware:** chọn **CPU basic · 2 vCPU · 16 GB RAM · Free**
   - **Visibility:** chọn **Public** (để thầy mở link trực tiếp không cần đăng nhập) hoặc **Private** nếu muốn hạn chế.
4. Bấm **Create Space**.

---

## Bước 2: Thêm API Key bảo mật vào Space Secrets (30 giây)
1. Trong trang Space vừa tạo, vào tab **Settings**.
2. Kéo xuống mục **Variables and secrets → New secret**:
   - **Name:** `OPENROUTER_API_KEY`
   - **Value:** dán key OpenRouter của bạn (`sk-or-v1-...`)
   - Bấm **Save**.
3. *(Tuỳ chọn)* Nếu muốn đổi model AI: thêm Variable `GEMINI_MODEL_ID` = `google/gemini-3-flash-preview`.

---

## Bước 3: Đóng gói & đẩy code lên Space (2 phút)

Chạy các lệnh sau trong PowerShell trên máy bạn (nhớ thay `<USERNAME>` và `<SPACE_NAME>` theo Space vừa tạo; cần có **Git LFS** để đẩy file `legal.sqlite3` 42,6 MB):

```powershell
# 1. Cài/kích hoạt Git LFS (chỉ cần chạy 1 lần trên máy)
git lfs install

# 2. Clone repo Space trống về một thư mục tạm sạch
cd D:\ACRA17\Scratch
git clone https://huggingface.co/spaces/<USERNAME>/<SPACE_NAME> hf_deploy
cd hf_deploy

# 3. Copy đúng các thành phần cần thiết từ N6_Final_Local (KHÔNG copy file rác hay .env!)
Copy-Item ..\N6_Final_Local\deploy\hf_space\README_SPACE.md .\README.md -Force
Copy-Item ..\N6_Final_Local\Dockerfile .\Dockerfile -Force
Copy-Item ..\N6_Final_Local\.dockerignore .\.dockerignore -Force
New-Item -ItemType Directory -Force .\deploy\hf_space, .\data\legal_corpus_2018_2026 | Out-Null
Copy-Item ..\N6_Final_Local\deploy\hf_space\start_hf.py .\deploy\hf_space\start_hf.py -Force
Copy-Item ..\N6_Final_Local\backend .\backend -Recurse -Force
Copy-Item ..\N6_Final_Local\frontend .\frontend -Recurse -Force
Remove-Item .\frontend\node_modules, .\frontend\dist -Recurse -Force -ErrorAction SilentlyContinue
Copy-Item ..\N6_Final_Local\data\legal_corpus_2018_2026\manifest.yaml .\data\legal_corpus_2018_2026\
Copy-Item ..\N6_Final_Local\data\legal_corpus_2018_2026\provisions.jsonl .\data\legal_corpus_2018_2026\
Copy-Item ..\N6_Final_Local\data\legal_corpus_2018_2026\edges.jsonl .\data\legal_corpus_2018_2026\
Copy-Item ..\N6_Final_Local\data\legal_corpus_2018_2026\label_map.yaml .\data\legal_corpus_2018_2026\
Copy-Item ..\N6_Final_Local\data\legal_corpus_2018_2026\legal.sqlite3 .\data\legal_corpus_2018_2026\

# 4. Track file SQLite lớn bằng Git LFS và đẩy lên Hugging Face
git lfs track "*.sqlite3"
git add .gitattributes README.md Dockerfile .dockerignore deploy backend frontend data
git commit -m "Deploy ACRA Multi-Era 2018-2026 (53 docs / 7,576 provisions)"
git push
```

*(Khi `git push` hỏi mật khẩu Hugging Face, dùng **Access Token** có quyền `Write` lấy tại https://huggingface.co/settings/tokens chứ không dùng mật khẩu đăng nhập thường.)*

---

## Bước 4: Kiểm tra build & mở link gửi thầy
1. Quay lại trang Space trên trình duyệt → tab **Logs** sẽ hiện tiến trình build Docker (~3–5 phút lần đầu).
2. Khi container khởi động lần đầu, `start_hf.py` sẽ tự tải 3 tệp mô hình `AITeamVN/Vietnamese_Embedding` trực tiếp từ CDN nội bộ của Hugging Face (~15 giây), kiểm tra SHA-256 rồi bật server ở cổng `7860`.
3. Khi trạng thái chuyển sang **Running** màu xanh, gửi thẳng link trực tiếp cho thầy:
   - Link giao diện sạch (không khung header HF): `https://<username>-<space-name>.hf.space`
   - Kiểm tra nhanh API sống: `https://<username>-<space-name>.hf.space/health` và `/api/v1/runtime-info`

## Lưu ý nhỏ khi thầy kiểm tra
- **Cold start:** Nếu 48 giờ không ai mở, Space miễn phí sẽ tự ngủ; lần mở lại đầu tiên mất ~30–60 giây để đánh thức và tải mô hình ONNX (bạn nên mở thử trước giờ gửi link cho thầy 2 phút để Space ấm sẵn).
- **Bảo mật dữ liệu:** Hợp đồng upload chỉ nằm trong RAM phiên và tự xóa sau khi bấm **Kết thúc phiên** hoặc hết TTL 60 phút; `OPENROUTER_API_KEY` nằm trong Secret phía server, không bao giờ lộ ra trình duyệt.
- **3 hợp đồng test mẫu gửi kèm thầy:** nằm sẵn ở `data/demo_contracts_multi_era/` (`01_HDLD_2019_LichSu_BLLD2012.docx`, `02_HDLD_2024_GiaoThoi_2024_2026.docx`, `03_HDLD_2026_ChuyenBiet_NuocNgoai_TNCN.docx`).
