# HƯỚNG DẪN CÀI ĐẶT DATABASE CLOUD MIỄN PHÍ TRỌN ĐỜI VỚI TURSO (RENDER + ANDROID APK)

Kiến trúc **OmniEnglish AI V9.0** tách biệt hoàn toàn **2 tầng dữ liệu**:
1. **Database A (`data/omni_english.db`)**: Kho học liệu Read-Only (261k+ từ vựng, 44 âm IPA, 3.500+ câu hỏi, Truyện, Podcast, Video) đóng gói sẵn trong Docker — không bao giờ bị ghi đè khi Render restart.
2. **Database B (`CloudUserDB`)**: Dữ liệu người dùng (Tài khoản, Streak/XP, SRS Flashcards, Tiến độ lộ trình, Điểm thi, Ghi chú, Lớp học LMS) lưu trên **Turso Free Cloud SQLite** (miễn phí 9 GB, không cần thẻ tín dụng, đồng bộ tức thì giữa Web & APK Android).

> Nếu chưa cấu hình Turso (chạy local dev), hệ thống tự động dùng **Zero-Config Fallback** (`/tmp/cloud_users.db` hoặc thư mục Temp trên Windows) mà không báo lỗi.

---

## Bước 1: Tạo tài khoản Turso miễn phí (30 giây)
1. Truy cập **https://turso.tech** và bấm **Get Started / Sign Up**.
2. Chọn **Continue with GitHub** để đăng nhập miễn phí (không yêu cầu thẻ Visa).

## Bước 2: Tạo Database & Lấy `libsql://` URL
1. Tại Turso Dashboard, bấm **Create Database**.
2. Đặt tên DB (ví dụ: `omnienglish-users`).
3. Chọn **Location/Group** gần Việt Nam nhất (khuyên dùng **Singapore `sin`** hoặc **Tokyo `nrt`** để khớp với Render Singapore).
4. Bấm **Create**.
5. Sau khi tạo xong, copy đường dẫn URL có dạng:
   ```text
   libsql://omnienglish-users-<ten-cua-ban>.turso.io
   ```
   *(Lưu ý: Backend `cloud_user_db.py` tự động chuẩn hóa `libsql://` thành `https://.../v2/pipeline` nên bạn cứ dán nguyên `libsql://...` vào Render).*

## Bước 3: Tạo `TURSO_AUTH_TOKEN`
1. Trong trang quản trị của database `omnienglish-users`, bấm vào menu **Create Token** (hoặc nút `...` -> **Create Token**).
2. Chọn quyền **Read & Write** và thời hạn **Never** (Không hết hạn).
3. Copy chuỗi JWT Token dài vừa hiện ra và lưu lại cẩn thận.

## Bước 4: Gắn biến môi trường lên Render (`web-hoc-tap-vip`)
1. Đăng nhập **https://dashboard.render.com** -> mở Web Service **`web-hoc-tap-vip`** (hoặc `omnienglish-ai`).
2. Vào mục **Environment** -> bấm **Add Environment Variable** và thêm 3 biến sau:

| Key | Value (Ví dụ) |
| :--- | :--- |
| `TURSO_DATABASE_URL` | `libsql://omnienglish-users-yourname.turso.io` |
| `TURSO_AUTH_TOKEN` | `eyJhbGciOiJFZERTQSIsInR5cCI6...` |
| `JWT_SECRET` | Chuỗi bí mật ngẫu nhiên (hoặc bấm **Generate** trong Render) |

3. Bấm **Save, rebuild, and deploy** (hoặc **Save Changes**). Render sẽ tự khởi động lại container trong ~1 phút.

## Bước 5: Kiểm tra kết nối thành công
Sau khi Render deploy xong, mở trình duyệt hoặc gọi API:
- `https://web-hoc-tap-vip.onrender.com/api/cloud/status`
  - Nếu thấy `"backend": "turso"` và `"connected": true` nghĩa là **Turso Cloud SQLite đã hoạt động!**
- `https://web-hoc-tap-vip.onrender.com/api/db/proof`
  - Xác nhận kho học liệu `data/omni_english.db` đang chạy chế độ `read_only: true` với `zero_user_tables_verified: true`.

---

### Tự động đồng bộ giữa Trình duyệt / APK & Cloud
- Mọi thao tác học từ vựng SRS, hoàn thành bài ngữ pháp/lộ trình, ghi chú cá nhân đều được lưu tức thì vào **IndexedDB** trên máy và tự đồng bộ lên **Turso Cloud** qua `POST /api/auth/cloud-sync` khi đăng nhập.
- Bạn có thể học trên máy tính ở nhà, mở app APK trên điện thoại đi ngoài đường — toàn bộ Streak, XP và bộ thẻ SRS luôn khớp 100%.
