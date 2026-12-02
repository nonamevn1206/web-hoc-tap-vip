# Zopalish (OmniEnglish AI) — Android Studio Hybrid Wrapper (Production Cloud)

Project Kotlin WebView tối ưu cho **Production Cloud (`https://zopalish.id.vn`)**, **YouTube Share Intent (`ACTION_SEND`)**, **YouTube Premium Ad-Free (Cookie Persistence)**, **Background Audio Playback (`MediaPlaybackService`)**, **Camera OCR + Teacher Upload (`.docx`/`.csv`)**, **AI Shadowing & IPA Phonics Lab (Hardware Microphone)** và **SwipeRefreshLayout**.

## 1. Cấu hình SDK & Môi trường
- **Package:** `com.omnienglish.app` (`versionCode = 3`, `versionName = "2.1.0"`)
- **SDK:** `minSdk = 24`, `compileSdk = 35`, `targetSdk = 35`
- **Default Cloud URL:** `https://zopalish.id.vn` (`MainActivity.DEFAULT_SERVER_URL` & `BuildConfig.DEFAULT_SERVER_URL`)
- **APK Output:** `E:/OmniEnglish_AI/android_app/Zopalish-Android.apk` (copied từ `app/build/outputs/apk/debug/app-debug.apk`)
- **Gradle Cache trên ổ E:/:** `GRADLE_USER_HOME=E:\OmniEnglish_AI\.gradle_cache`, `TMPDIR=E:\OmniEnglish_AI\.cache` (tránh ghi tạm vào ổ C:/).

## 2. Tính năng Production đã tích hợp
- **YouTube Share Intent (`Share -> Zopalish`):** Khai báo `<intent-filter>` cho `android.intent.action.SEND` (`text/plain`) với `android:launchMode="singleTask"`. Khi chia sẻ video từ ứng dụng YouTube Android, `MainActivity` trích xuất link bằng Regex và điều hướng thẳng tới `https://zopalish.id.vn/?import_yt=<URL-encoded>`.
- **Camera OCR & File Upload (`onShowFileChooser` + `FileProvider`):** Hỗ trợ chọn tệp `.docx`, `.csv`, `.txt`, `.pdf`, ảnh hoặc chụp ảnh trực tiếp bằng Camera qua `FileProvider` (`${applicationId}.fileprovider`).
- **WebRTC Mic & Camera (`onPermissionRequest`):** Cấp quyền `RESOURCE_AUDIO_CAPTURE` & `RESOURCE_VIDEO_CAPTURE` chỉ cho origin tin cậy (`zopalish.id.vn`) sau khi xin quyền runtime `RECORD_AUDIO` / `CAMERA`.
- **Pull-to-Refresh thông minh:** `SwipeRefreshLayout` chỉ kích hoạt khi `webView.scrollY == 0` để không cướp thao tác cuộn trong trang/modal.
- **Background Audio & Cookie Persistence:** `MediaPlaybackService` (`mediaPlayback` foreground service) + `CookieManager.setAcceptCookie(true)` / `setAcceptThirdPartyCookies(webView, true)` / `flush()`.
- **Debug Server Override (tùy chọn):** Chỉ hiển thị trong build Debug hoặc khi chạm 5 lần vào tiêu đề màn hình ngoại tuyến; mặc định luôn trỏ thẳng `https://zopalish.id.vn`.
