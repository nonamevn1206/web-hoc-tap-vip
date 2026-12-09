# ZOPALISH — Báo cáo Tổng hợp: Sửa Lỗi Dịch Phụ Đề & Sản Xuất Linh Vật ZOLA Studio Kit

## 1. Tóm tắt Kết quả Thực thi
1. **Sửa lỗi thiếu bản dịch tiếng Việt trong Video/Podcast (`"nó không dịch này"`):**
   - **Nguyên nhân gốc:** Bảng `video_segments` trong `data/omni_english.db` chỉ chứa cột `['id', 'video_ref_id', 'idx', 'start_sec', 'duration_sec', 'text', 'cefr']` (không có cột `text_vi`), khiến `currentVi` trong `VideoPodcastPage.tsx` bị rỗng khi chọn video có phụ đề tiếng Anh (ví dụ `iCvmsMzlF7o` — *The Power of Vulnerability | Brené Brown | TED*, câu `#64/280`: `"this unnamed thing that absolutely unraveled connection"`), làm giao diện rơi vào fallback `"(Bấm vào bất kỳ từ tiếng Anh nào để tra nghĩa, nghe UK/US và lưu SRS.)"`.
   - **Thay đổi mã nguồn:**
     - `backend/server.py`: Bổ sung LRU cache `_SUBTITLE_VI_CACHE` (tối đa 8.000 câu), `_batch_translate_en_vi_gtx()` kèm fallback từ điển SQLite `vocab`, và endpoint `POST /api/youtube/translate-segments`.
     - `frontend_next/src/pages/VideoPodcastPage.tsx`: Bổ sung `requestMissingViWindow` tự động dịch trượt cửa sổ (`sentIdx - 2 .. sentIdx + 18`), chống gọi trùng per `${vid}:${idx}`, hiển thị trạng thái đang dịch và nút thử lại `[data-testid="retry-translate-seg-btn"]`.
   - **Kiểm chứng thực tế:** Chạy Chrome CDP mở `http://127.0.0.1:8789/#video` -> mở *The Power of Vulnerability | Brené Brown | TED* chế độ `Song ngữ` -> `POST /api/youtube/translate-segments` trả về bản dịch tiếng Việt thật hiển thị trực tiếp dưới phụ đề tiếng Anh (`video_bilingual_fixed.png`), không còn hiện chuỗi fallback mặc định.

2. **Tích hợp 10 ZOLA Agent Skills & Sản xuất Bộ Tài nguyên ZOLA (`art/zola-studio/`):**
   - Đã giải nén `ZOLA_STUDIO_KIT.zip` sang `E:\ZOLA_STUDIO_KIT\` và cài đặt đầy đủ `10/10` skills `zola-*` vào `E:\Zopalish_ULTRA\.agents\skills\`.
   - Hoàn thiện Research (`R01–R03` giữ ở thư mục `scratch/`, không đóng gói runtime), 3 Concept A/B/C (chọn **Concept A: Forest Scholar** `44/45`), Locked Master, 4-View Orthographic Turnaround, Character Bible + `design-tokens.json`, và Concept C Vector SVG (`zola_minimal_icon.svg`).
   - **Số lượng tài nguyên chính xác trong `ASSET_MANIFEST.json` (`180` file studio, `51` file runtime copy):**
     - Concepts: `3` | Character Bible & Tokens: `4` | Master Alpha & Silhouette: `5`
     - Expressions: `32` (`16` biểu cảm PNG + WebP alpha + `expressions_alpha_sheet.png`)
     - Poses: `22` (`11` tư thế toàn thân PNG + WebP alpha + `poses_contact_sheet.png`)
     - Stickers: `24` (`12` sticker PNG + WebP die-cut alpha + `stickers_contact_sheet.png`)
     - Icons: `6` (`zola_minimal_icon.svg` + `32/48/64/128` PNG + `icons_light_dark_preview.png`)
     - Animations: `30` (`10` clip đa khung hình WebP + APNG + sprite strips, `animation_manifest.json`)
     - Audio: `42` (`14` hiệu ứng âm thanh tổng hợp `48 kHz` WAV + OGG + M4A, peak `<= -1.0 dBTP`, `synthetic: true`, `real_animal_recording: false`, `audio_manifest.json`)
     - 3D (`.blend`/`.glb`): `0` — **`BLOCKED`** (không có Blender trên máy chủ; xem `art/zola-studio/exports/3d/BLOCKED_3D_REPORT.md`).

3. **Tích hợp Web An toàn qua Feature Flag (`?mascot=zola`):**
   - Tạo `frontend_next/src/lib/zolaStateMachine.ts`, `frontend_next/src/lib/zolaSoundEngine.ts`, và `frontend_next/src/components/ZolaMascot.tsx` (lazy-load).
   - Cập nhật `frontend_next/src/components/ZopaCompanion.tsx` (mặc định vẫn giữ `zopa`; kích hoạt ZOLA khi mở `?mascot=zola` hoặc bật nút đổi thử trong quick menu) và mount `/assets/zola` trong `backend/server.py`.
   - Tạo trang xem thử cục bộ `art/zola-studio/gallery.html` (`66/66` ảnh tải thành công, `14/14` audio controls).

## 2. Kết quả Build, Budget & Chrome CDP QA
- `npx tsc --noEmit` & `vite build`: **PASS** (`0` lỗi; `ZolaMascot` lazy chunk `6.91 kB` raw / `2.95 kB` gzip).
- `scripts/check_frontend_budget.py`: **PASS** (`initial_js_gzip_bytes = 158,376 B` / giới hạn `256,000 B`; `required_assets_verified = 22`).
- Dung lượng asset khởi động ZOLA: `zola_master_256.webp` (`8,494 B`) + `zola_minimal_icon.svg` (`3,022 B`) = `11,516 B` (`11.2 KiB <= 300 KiB`).
- Chrome CDP 5 viewports (`1440x900` Light/Dark, `768x1024`, `390x844`, `360x800`, `320x568`): **PASS** (`naturalWidth = 256`, `overflowX = false`, `0` console error, `0` page error, `0` HTTP >= 400).
- `prefers-reduced-motion: reduce`: **PASS** (tự chuyển về `data-zola-reduced-motion="true"`, `state="reduced_motion"`, ảnh tĩnh `zola_master_256.webp`).
- Phát hiện & đã sửa trong QA hình ảnh: Lượt QA đầu phát hiện nút tắt tiếng `44x44` đè lên đầu ZOLA trên màn hình `320px/390px` -> đã chuyển gọn nút góc ra ngoài sprite trên desktop (`>= 80px`) và gỡ overlay khỏi avatar mobile `56px`, chụp lại và kiểm tra trực quan xác nhận mặt/sừng ZOLA hiển thị rõ 100%.

## 3. Trạng thái Cổng Kiểm Định (`QUALITY_GATE_REVIEW.json`)
- **Owner Gate (`owner_approval_required_for_release`):** `true` — chờ chủ sở hữu duyệt mẫu qua `gallery.html` và `?mascot=zola` trước khi bật mặc định.
- **3D Pipeline:** `BLOCKED` (thiếu Blender/`gltf-transform`).
- **Android Runtime:** `NOT_TESTED` (không có thiết bị Android thật hoặc Emulator kết nối trên máy).
- **Ràng buộc an toàn:** KHÔNG `git push`, KHÔNG deploy production, KHÔNG upload mạng xã hội/ngoài hệ thống, KHÔNG phát sinh chi phí.

## 4. Hướng dẫn Rollback nhanh
- Tắt preview ngay trên trình duyệt: mở URL `?mascot=zopa` hoặc xóa `localStorage.removeItem('zopa_mascot_variant')`.
- Khôi phục mã nguồn gốc nếu cần từ `art/zola-studio/source/backup_snapshots/ZopaCompanion.tsx` và `art/zola-studio/source/backup_snapshots/VideoPodcastPage.tsx`.

## 5. 5 Đường dẫn Xem trước Chính
1. Sửa lỗi dịch phụ đề Video: `art/zola-studio/qa/video_bilingual_fixed.png`
2. Gallery tương tác đầy đủ (Light/Dark + 14 Audio + 2D + Animations): `art/zola-studio/gallery.html`
3. Master 3/4 & Turnaround: `art/zola-studio/bible/master_reference.png` & `art/zola-studio/bible/model_sheet_turnaround.png`
4. Biểu cảm & Sticker: `art/zola-studio/exports/2d/expressions/expressions_alpha_sheet.png` & `art/zola-studio/exports/2d/stickers/stickers_contact_sheet.png`
5. Runtime Web Preview (Desktop + Mobile): `art/zola-studio/qa/zola_desktop_light_1440.png` & `art/zola-studio/qa/zola_mobile_390.png`
