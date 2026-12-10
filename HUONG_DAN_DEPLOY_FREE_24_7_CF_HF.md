# Hướng Dẫn Deploy Zopalish Miễn Phí (Không Cần Thẻ Ngân Hàng)

Mô hình kiến trúc **Phương án 2**:
- **Frontend (`frontend_next/dist`) + Edge Proxy ([cloudflare/worker.ts](cloudflare/worker.ts)):** Chạy trên **Cloudflare Workers & Static Assets Free** → **online 24/24 tuyệt đối**, giao diện mở ngay lập tức, không bao giờ hiện màn hình *Application Loading* của Render.
- **Backend FastAPI ([deploy/huggingface/Dockerfile](deploy/huggingface/Dockerfile)):** Chạy trên **Hugging Face Spaces Free (`Docker` · `CPU basic - Free`: 2 vCPU, 16 GB RAM)** → không cần thẻ ngân hàng, tự ngủ chỉ khi **48 giờ liên tiếp** không có bất kỳ request nào (và tự thức lại trong vài giây khi có truy cập; trong lúc thức lại, Worker trả JSON `503` sạch kèm `Retry-After: 5`).
- **Database người học (Users / Attempts / Classroom):** Lưu bền vững trên **Turso Free** để dữ liệu không mất khi container HF Space khởi động lại.

---

## Bước 1 — Chuẩn Bị Database Turso Free

Thực hiện theo hướng dẫn sẵn có tại [HUONG_DAN_DB_CLOUD_MIEN_PHI_TURSO.md](HUONG_DAN_DB_CLOUD_MIEN_PHI_TURSO.md) để lấy 2 giá trị:
- `TURSO_DATABASE_URL` (dạng `libsql://...turso.io`)
- `TURSO_AUTH_TOKEN`

---

## Bước 2 — Tạo Hugging Face Space Cho Backend

1. Đăng ký / đăng nhập tài khoản miễn phí tại [huggingface.co/new-space](https://huggingface.co/new-space).
2. Điền cấu hình:
   - **Space name:** ví dụ `zopalish-api`
   - **License:** `mit`
   - **Select the Space SDK:** chọn **Docker** (chọn Blank)
   - **Space hardware:** `CPU basic · 2 vCPU · 16 GB · FREE`
   - **Visibility:** chọn **Public** *(bắt buộc Public để người dùng gửi JWT đăng nhập Zopalish qua header `Authorization` không bị proxy Hugging Face chặn trước khi tới FastAPI)*.
3. Vào tab **Settings → Variables and secrets** trên Space vừa tạo, thêm **Secrets**:
   - `JWT_SECRET`: chuỗi ngẫu nhiên dài >= 32 ký tự
   - `TURSO_DATABASE_URL`: URL Turso của bạn
   - `TURSO_AUTH_TOKEN`: token Turso của bạn
   - `MONETIZATION_ENABLED`: `false`
   - *(Tùy chọn nếu dùng AI/OCR server)* `GEMINI_API_KEY`, `NVIDIA_API_KEY`
   - *(Tùy chọn nếu gắn thêm domain phụ)* `EXTRA_CORS_ORIGINS`: ví dụ `https://zopalish.id.vn`

---

## Bước 3 — Đóng Gói & Đẩy Mã Nguồn Lên Hugging Face Space

Chạy script đóng gói cục bộ (chỉ lấy các thư mục/CSDL sạch cần cho backend, tự động loại `.env`, `.key`, `backups/`, `node_modules/`):

```powershell
cd E:\Zopalish_ULTRA
.\.venv\Scripts\python.exe scripts\prepare_hf_space_bundle.py
```

Sau khi script báo `HF_SPACE_STAGED_OK` (tạo thư mục `E:\Zopalish_ULTRA\.cache\hf_space_stage`), đẩy lên Space bằng `huggingface-cli` (tự động xử lý file `.db` / `.sqlite` lớn bằng LFS):

```powershell
pip install -U huggingface_hub
huggingface-cli login
huggingface-cli upload <TEN_USER_HF>/zopalish-api .cache/hf_space_stage . --repo-type=space
```

Đợi Space build Docker xong và chuyển trạng thái **Running**. Kiểm tra thử URL trực tiếp của Space:
`https://<ten-user-hf>-zopalish-api.hf.space/health`

---

## Bước 4 — Build Frontend & Deploy Lên Cloudflare Workers (24/24)

1. Mở [cloudflare/wrangler.jsonc](cloudflare/wrangler.jsonc), đổi giá trị `"BACKEND_ORIGIN_URL"` thành URL Hugging Face Space của bạn (ví dụ `"https://<ten-user-hf>-zopalish-api.hf.space"`).
2. Build lại giao diện và deploy Cloudflare Worker + Static Assets:

```powershell
cd E:\Zopalish_ULTRA\frontend_next
npm run build

cd E:\Zopalish_ULTRA
npx wrangler login
npx wrangler deploy -c cloudflare/wrangler.jsonc
```

3. Trên Cloudflare Dashboard → **Workers & Pages → zopalish-edge → Settings → Domains & Routes**:
   - Gắn Custom Domain `zopalish.id.vn` và `www.zopalish.id.vn`.
   - Vào **DNS → Records** của `zopalish.id.vn`, xóa/tắt bản ghi CNAME cũ trỏ sang Render để domain trỏ thẳng vào Worker mới.

---

## Bước 5 — Kiểm Tra Sau Khi Lên Sóng

```powershell
curl.exe -i https://zopalish.id.vn/health
curl.exe -i "https://zopalish.id.vn/api/exams?page=1&page_size=5"
```

Kỳ vọng:
- Mở `https://zopalish.id.vn/` tải ngay shell tĩnh từ Cloudflare Edge (`X-Zopa-Edge: CF-STATIC-SHELL`) kể cả khi backend vừa khởi động.
- `/api/exams` lần đầu trả `X-Zopa-Edge: CF-CACHE-MISS`, các lần sau trả `CF-CACHE-HIT`.

---

## Lưu Ý Trung Thực Về Giới Hạn Miễn Phí

- **Frontend / Ảnh / App shell:** Online **24/24 thật sự** trên Cloudflare (không giới hạn băng thông tĩnh theo chính sách CF Workers Assets miễn phí).
- **Backend API (HF Space Free):** Tự tạm ngủ chỉ khi **trọn 48 giờ liên tiếp không có ai truy cập** (không dùng bot ping giả). Khi có người dùng mở lại sau 48h, HF Space tự khởi động lại trong vài giây và dữ liệu học viên vẫn còn nguyên trên Turso.
- **File ghi mới cục bộ:** Các thay đổi trong container (cache âm thanh tạm) sẽ làm mới khi container rebuild/restart; mọi dữ liệu người học, bài thi và lớp học cần chạy qua **Turso** đã cấu hình ở Bước 1.
