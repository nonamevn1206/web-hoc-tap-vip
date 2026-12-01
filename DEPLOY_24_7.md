# Hướng Dẫn Chạy OmniEnglish AI Trên Mọi Thiết Bị (Không Cần Localhost)

## Cách 1: Dùng Ngay Hôm Nay Trên Điện Thoại / iPad (1-Click Public HTTPS)
1. Bấm đúp file `START_PUBLIC_SERVER.bat` trong `E:/OmniEnglish_AI/`.
2. Màn hình terminal sẽ hiện một link **`https://<ten-ngau-nhien>.trycloudflare.com`** (dùng được qua 4G/5G từ bất kỳ đâu, hỗ trợ **Micro Speaking / Shadowing** nhờ HTTPS chuẩn) và link Wi-Fi nội bộ **`http://<LAN-IP>:8088`**.
3. Trên iPhone (Safari) hoặc Android (Chrome): mở link HTTPS → chọn **"Thêm vào màn hình chính" (Add to Home Screen)** để cài thành app độc lập (PWA).

---

## Cách 2: Deploy Lên Cloud 24/7 (Chạy Cả Khi Tắt Máy Tính)

### Tùy chọn A — Fly.io (Khuyên dùng cho SQLite WAL + Persistent Volume)
```bash
# 1. Cài flyctl và đăng nhập
fly auth login

# 2. Khởi tạo app & ổ đĩa lưu data/omni_english.db tại Singapore (sin)
fly launch --copy-config --no-deploy
fly volumes create omni_data --region sin --size 1
fly deploy

# 3. Upload file database thật (261K từ + 2.950 video) lên volume /app/data
fly sftp shell
put E:/OmniEnglish_AI/data/omni_english.db /app/data/omni_english.db
```
Sau khi xong, bạn có ngay tên miền cố định `https://omnienglish-ai.fly.dev` chạy 24/7.

### Tùy chọn B — VPS Ubuntu (DigitalOcean / Hetzner / Viettel Cloud) + Docker
```bash
git clone <repo-cua-ban> OmniEnglish_AI
cd OmniEnglish_AI
# Copy file data/omni_english.db vào ./data/omni_english.db
docker compose up -d --build
```
Gắn tên miền riêng vĩnh viễn qua Cloudflare Tunnel:
```bash
cloudflared tunnel login
cloudflared tunnel create omnienglish
cloudflared tunnel route dns omnienglish english.tenmiencuaban.com
cloudflared tunnel run --url http://127.0.0.1:8080 omnienglish
```

### Tùy chọn C — Render.com
Push thư mục `E:/OmniEnglish_AI/` (kèm `render.yaml` & `Dockerfile`) lên GitHub, chọn **New Blueprint** trên Render, sau đó copy `omni_english.db` vào `/app/data` hoặc chạy `python -m backend.harvester` trong Render Shell.

---

## Cách 3: Cập Nhật Link Cho App Android Studio (`android_app/`)
- Mở app Android hoặc sửa `DEFAULT_SERVER_URL` trong `android_app/app/build.gradle.kts` thành link HTTPS Cloud của bạn (ví dụ `https://omnienglish-ai.fly.dev`) để dùng trên điện thoại ở mọi nơi.
