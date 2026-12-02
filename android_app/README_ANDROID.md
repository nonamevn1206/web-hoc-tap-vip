# OmniEnglish AI — Android Studio Hybrid Wrapper (Production Cloud)

Project Kotlin WebView tối ưu cho **Production Cloud (`https://web-hoc-tap-vip.onrender.com`)**, **YouTube Share Intent (`ACTION_SEND`)**, **YouTube Premium Ad-Free (Cookie Persistence)**, **Background Audio Playback (`MediaPlaybackService`)**, **Camera OCR + Teacher Upload (`.docx`/`.csv`)**, **AI Shadowing & IPA Phonics Lab (Hardware Microphone)** và **SwipeRefreshLayout**.

## 1. Cấu hình SDK & Môi trường
- **Package:** `com.omnienglish.app`
- **SDK:** `minSdk = 24`, `compileSdk = 35`, `targetSdk = 35`
- **Default Cloud URL:** `https://web-hoc-tap-vip.onrender.com` (`MainActivity.DEFAULT_SERVER_URL` & `BuildConfig.DEFAULT_SERVER_URL`)
- **Gradle Cache trên ổ E:/:** Xem chi tiết tại `E:/OmniEnglish_AI/HUONG_DAN_BUILD_APK_ANDROID_STUDIO.md`.

## 2. Tính năng Production đã tích hợp
- **YouTube Share Intent (`Share -> OmniEnglish AI`):** Khai báo `<intent-filter>` cho `android.intent.action.SEND` (`text/plain`) với `android:launchMode="singleTask"`. Khi chia sẻ video từ ứng dụng YouTube Android, `MainActivity` trích xuất link bằng Regex và điều hướng thẳng tới `https://web-hoc-tap-vip.onrender.com/?import_yt=<URL-encoded>`.
- **Camera OCR & File Upload (`onShowFileChooser` + `FileProvider`):** Hỗ trợ chọn tệp `.docx`, `.csv`, `.txt`, `.pdf`, ảnh hoặc chụp ảnh trực tiếp bằng Camera qua `FileProvider` (`${applicationId}.fileprovider`).
- **WebRTC Mic & Camera (`onPermissionRequest`):** Cấp quyền `RESOURCE_AUDIO_CAPTURE` & `RESOURCE_VIDEO_CAPTURE` chỉ cho origin tin cậy sau khi xin quyền runtime `RECORD_AUDIO` / `CAMERA`.
- **Pull-to-Refresh thông minh:** `SwipeRefreshLayout` chỉ kích hoạt khi `webView.scrollY == 0` để không cướp thao tác cuộn trong trang/modal.
- **Background Audio & Cookie Persistence:** `MediaPlaybackService` (`mediaPlayback` foreground service) + `CookieManager.setAcceptCookie(true)` / `setAcceptThirdPartyCookies(webView, true)` / `flush()`.
- **Debug Server Override (tùy chọn):** Chỉ hiển thị trong build Debug hoặc khi chạm 5 lần vào tiêu đề màn hình ngoại tuyến; mặc định luôn trỏ thẳng `https://web-hoc-tap-vip.onrender.com`.
