# Hướng Dẫn Chạy Zopalish 24/24 Miễn Phí (Không Ngủ Đông, Không Bot Ping Giả)

Để hệ thống chạy **24/24 hoàn toàn miễn phí và hợp lệ** (không dùng Render sleep 15 phút, không giả lập traffic):

## Cách 1 — Giao diện tải ngay 24/24 trên Cloudflare Workers Assets (`cloudflare/worker.ts`)
- Mọi trang tĩnh (`index.html`, JS/CSS, ảnh, mini-game, bộ đề offline) nằm trực tiếp trên mạng biên **Cloudflare Workers & Assets Free**, mở tức thì trong <1s ngay cả khi backend chưa phản hồi.
- Khi backend đang khởi động lại, [worker.ts](cloudflare/worker.ts) trả JSON `503` sạch (`Retry-After: 5`) và tự phục hồi mà không hiện màn hình *Render Application Loading*.

## Cách 2 — Server Backend 24/24 thật bằng **Oracle Cloud Always Free** (0đ vĩnh viễn)
Oracle Cloud gói *Always Free* cho tối đa **4 vCPU ARM + 24 GB RAM**, bật 24/24 không bao giờ tự ngủ:
1. Tạo 1 máy ảo **Ubuntu 22.04 / 24.04 Always Free** trên Oracle Cloud.
2. Trên **Cloudflare Zero Trust → Networks → Tunnels**, tạo 1 Tunnel trỏ `zopalish.id.vn` về `http://zopalish-app:8080`, lấy `CLOUDFLARE_TUNNEL_TOKEN`.
3. Clone repo lên máy ảo và chạy 1 lệnh:
   ```bash
   export CLOUDFLARE_TUNNEL_TOKEN="token_cua_ban"
   export JWT_SECRET="chuoi_bi_mat_ngau_nhien_32_ky_tu"
   bash deploy/always_on_24_7/install_ubuntu_24_7.sh
   ```
   Docker Compose ([docker-compose.24_7.yml](deploy/always_on_24_7/docker-compose.24_7.yml)) sẽ chạy song song backend + `cloudflared` với `restart: always`.

## Cách 3 — Chạy 24/24 ngay trên Windows / Mini-PC tại nhà (0đ, không cần thẻ)
Nếu bạn dùng máy tính cá nhân hoặc Mini-PC cắm mạng bật liên tục tại nhà:
1. Cài Cloudflare Tunnel (`winget install Cloudflare.cloudflared`).
2. Chạy [START_WINDOWS_24_7_TUNNEL.bat](deploy/always_on_24_7/START_WINDOWS_24_7_TUNNEL.bat) (tự bật backend cổng `8080` + mở HTTPS Cloudflare Tunnel trỏ trực tiếp về `zopalish.id.vn` nếu có `CLOUDFLARE_TUNNEL_TOKEN`, hoặc link HTTPS dùng thử ngay).
