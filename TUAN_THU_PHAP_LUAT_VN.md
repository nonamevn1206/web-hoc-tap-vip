# Checklist Tuân Thủ Pháp Luật Việt Nam (Tài Liệu Rà Soát Kỹ Thuật & Vận Hành)

> Tài liệu này tổng hợp các biện pháp kỹ thuật đã khóa trong mã nguồn Zopalish và danh sách nghĩa vụ vận hành của chủ sở hữu nhằm phù hợp định hướng **Nghị định 13/2023/NĐ-CP** (bảo vệ dữ liệu cá nhân), **Luật Trẻ em 2016**, **Nghị định 147/2024/NĐ-CP**, **Luật Sở hữu trí tuệ**, và quy định thương mại điện tử. Đây không phải tư vấn pháp lý chính thức của luật sư; nếu mở rộng sang mô hình thu phí/doanh nghiệp, bạn nên tham vấn luật sư chuyên ngành.

---

## Phần A — Các Cơ Chế Tuân Thủ Đã Khóa Trong Mã Nguồn

1. **Không thu thập & lưu trữ thông tin cá nhân nhạy cảm (Zero-PII):**
   - `POST /api/auth/register` ([backend/server.py](backend/server.py)): **từ chối HTTP 400** nếu nhập số điện thoại hoặc email làm tên đăng nhập; luôn lưu `email = ""`, `display_name = "Học viên"`.
   - `_sanitize_user`: loại bỏ hoàn toàn `email`, `phone`, `google_sub`, `facebook_id`, `full_name`, `address`, `birthday`; che biệt danh cũ nếu giống SĐT/email.
   - `ALLOW_THIRD_PARTY_OAUTH` mặc định `false`: khóa đăng nhập Google/Facebook OAuth bên thứ ba để không kéo email/tên thật về hệ thống.
   - `LEARNER_ALLOWED_KEYS` ([backend/admin_console_routes.py](backend/admin_console_routes.py)): không chấp nhận lưu `display_name`, `email`, `phone` qua `/api/settings`.
   - Frontend ([api.ts](frontend_next/src/lib/api.ts), [AuthModal.tsx](frontend_next/src/components/AuthModal.tsx), [client_vault.js](web_portal/js/client_vault.js)): xóa PII khỏi `localStorage`/`sessionStorage`, mặc định không ghi nhớ phiên, tắt `autoComplete`, bỏ các ô nhập Email / Tên thật / SĐT.
   - Android WebView ([MainActivity.kt](android_app/app/src/main/java/com/omnienglish/app/MainActivity.kt)): tắt `saveFormData` và OS Autofill.

2. **Quyền tự xóa vĩnh viễn tài khoản & dữ liệu (Nghị định 13/2023/NĐ-CP):**
   - Backend cung cấp `DELETE /api/auth/me` xóa cascade toàn bộ tài khoản, bài thi, thẻ SRS, ghi chú và thu hồi phiên đăng nhập.
   - Người học thao tác trực tiếp tại **Cá nhân → Cài đặt → Xóa vĩnh viễn tài khoản & dữ liệu** ([ProfileSettingsPage.tsx](frontend_next/src/pages/ProfileSettingsPage.tsx)).

3. **Công khai Chính sách bảo mật, Điều khoản, Miễn trừ thương hiệu & An toàn trẻ em:**
   - Chân trang ([Layout.tsx](frontend_next/src/components/Layout.tsx)) & hộp thoại pháp lý ([LegalComplianceModal.tsx](frontend_next/src/components/LegalComplianceModal.tsx)) hiển thị 4 mục minh bạch: **Bảo mật & Dữ liệu**, **Điều khoản & Thương hiệu**, **An toàn trẻ em**, và **Bản quyền & Gỡ bỏ (24–72h)**.
   - Khu vực Mầm non ([PreschoolWorldPage.tsx](frontend_next/src/pages/PreschoolWorldPage.tsx)) hiển thị thanh nhắc phụ huynh đồng hành và không thu thập thông tin trẻ em.

4. **Công cụ làm sạch dữ liệu cá nhân cũ (nếu có DB từ bản trước):**
   - Dùng [scripts/anonymize_legacy_user_pii.py](scripts/anonymize_legacy_user_pii.py) chạy `--dry-run` trước, sau đó `--apply` để xóa sạch email/tên/OAuth ID cũ mà **giữ nguyên 100%** lịch sử học tập (`exam_attempts`, `srs_cards`, `notes`).
   - Nếu đang dùng Turso Cloud từ phiên bản cũ, chạy câu SQL tương đương trong Turso shell:
     ```sql
     UPDATE users SET email = '', display_name = 'Học viên', google_sub = '', facebook_id = '';
     DELETE FROM app_settings WHERE lower(key) IN ('display_name', 'email', 'phone', 'full_name', 'address', 'birthday');
     ```

5. **Khóa tính năng Mạng xã hội / Voice / Diễn đàn công khai (`ALLOW_PUBLIC_SOCIAL_FEATURES=false`, Nghị định 147/2024/NĐ-CP & Luật Trẻ em 2016):**
   - [backend/server.py](backend/server.py): Khóa `/ws/voice/{room_id}` (đóng kết nối mã `4403`), ẩn danh hóa tên hiển thị trên `/ws/presence`, trả rỗng/vô hiệu hóa `GET/POST /api/social/rooms` và `GET/POST /api/community/posts*` (`HTTP 403` cho thao tác đăng/tạo phòng).
   - Giữ `/ws/arena/{code}` và `/ws/battle/{room_id}` ở chế độ chỉ chọn đáp án trắc nghiệm (không có chat tự do).

6. **Kênh tiếp nhận & xử lý Gỡ bỏ bản quyền / Quyền riêng tư trực tuyến (Notice & Takedown 24–72h):**
   - [backend/cloud_user_db.py](backend/cloud_user_db.py) & [backend/server.py](backend/server.py): Bảng `legal_reports` + `GET /api/legal/contact`, `POST /api/legal/reports` (cấp mã hồ sơ `ZOPA-LR-...`, giới hạn tần suất chống spam), `GET /api/admin/legal/reports` (chỉ Admin xem).
   - [LegalComplianceModal.tsx](frontend_next/src/components/LegalComplianceModal.tsx): Công khai email đầu mối (`LEGAL_CONTACT_EMAIL`, mặc định `legal@zopalish.id.vn`), tích hợp biểu mẫu Notice & Takedown trực tiếp, minh bạch việc gửi dữ liệu AI/OCR ra API đám mây nước ngoài và ghi nguồn `CC-BY-SA 4.0`.

7. **Khóa `yt-dlp` scraping, khóa thư mục `web_portal/` cũ, tắt `ZopaCrawl` mặc định & lọc độ tuổi/nhãn hiệu Trò chơi:**
   - [backend/server.py](backend/server.py): Khóa trích xuất playlist/kênh YouTube bằng `yt-dlp` mặc định (`ALLOW_YTDLP_SCRAPING=false`, trả `HTTP 403`), chặn truy cập `web_portal/index.html`, `/js/*`, `/css/*`, `/vendor/*` (`302` / `410`) khi bản Next build đã sẵn sàng.
   - [backend/zopacrawl_integration.py](backend/zopacrawl_integration.py): Đặt `ZOPACRAWL_ENABLED=0` mặc định để không tự động thu thập tài nguyên ngoài khi chưa có cấu hình chủ sở hữu.
   - [NEW_GAME_MANIFEST.json](frontend_next/public/games/NEW_GAME_MANIFEST.json) & [GameWorldPage.tsx](frontend_next/src/pages/GameWorldPage.tsx): Gỡ nhãn hiệu bên thứ ba (*Wordle* → *5-Letter Word Puzzle*, *Tetris* → *Neon Block Stack*), mặc định lọc mục an toàn `6+` (`KID_SAFE`) và bật hộp thoại xác nhận `12+` trước khi mở các bài tương tác dành cho tuổi teen/người lớn.
   - [OcrScannerWorkspace.tsx](frontend_next/src/components/OcrScannerWorkspace.tsx) & [WritingAiTutorPage.tsx](frontend_next/src/pages/WritingAiTutorPage.tsx): Hiển thị nhắc nhở không tải/nhập CCCD, SĐT, email hay thông tin cá nhân vào công cụ AI/OCR.

---

## Phần B — Nghĩa Vụ Vận Hành Ngoài Mã Nguồn (Chủ Sở Hữu Tự Giữ)

1. **Giữ trạng thái phi thương mại (`MONETIZATION_ENABLED=false`):** Nếu sau này thu phí/bán gói học, bắt buộc đăng ký hộ kinh doanh/doanh nghiệp, thực hiện thuế và thông báo/đăng ký website TMĐT tại Bộ Công Thương (`online.gov.vn`).
2. **Không tự động sao chép nội dung thương mại/báo chí (Luật Sở hữu trí tuệ):** Không tự động sao chép lại báo chí Việt Nam, sách giáo khoa hoặc ngân hàng đề thương mại có bản quyền.
3. **Trò chơi giáo dục:** Chỉ giữ mini-game luyện tiếng Anh miễn phí, không nạp tiền, không đổi thưởng.
4. **Cấu hình hộp thư tiếp nhận thực tế cho `LEGAL_CONTACT_EMAIL`:** Bật Cloudflare Email Routing cho `legal@zopalish.id.vn` về hộp thư bạn thường xuyên theo dõi (hoặc đặt biến môi trường `LEGAL_CONTACT_EMAIL` trên Render) và kiểm tra `GET /api/admin/legal/reports` để xử lý mọi khiếu nại hợp lệ trong **24–72 giờ**.
