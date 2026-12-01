# OmniEnglish AI — Android Studio Hybrid Wrapper

Project Kotlin WebView tối ưu cho **YouTube Premium Ad-Free (Cookie Persistence)**, **Background Audio Playback (`MediaPlaybackService`)**, **AI Shadowing & IPA Phonics Lab (Hardware Microphone)** và **IELTS/TOEIC/Aptis CBT Studio**.

## 1. Mở Project trong Android Studio
1. Mở **Android Studio** (Ladybug / Koala hoặc mới hơn, JDK 17).
2. Chọn **Open** -> trỏ tới thư mục `E:\OmniEnglish_AI\android_app`.
3. Chờ Gradle Sync hoàn tất (`compileSdk = 35`, `minSdk = 26`, `targetSdk = 35`).

## 2. Chạy Backend FastAPI trên PC
Trước khi nhấn **Run ▶**, khởi động server tại `E:\OmniEnglish_AI` (cổng mặc định `8088` khớp với `BuildConfig.DEFAULT_SERVER_URL`):
```powershell
E:\OmniEnglish_AI\.venv\Scripts\uvicorn.exe backend.server:app --host 0.0.0.0 --port 8088
```
*(Nếu chạy backend ở cổng `8080`, đổi URL trên màn hình cấu hình thành `http://10.0.2.2:8080` hoặc IP LAN của PC.)*

## 3. Kết nối từ Emulator hoặc Điện thoại thật (`8088` / `8080` / LAN IP)
- **Android Emulator (mặc định):** `BuildConfig.DEFAULT_SERVER_URL` trỏ sẵn tới `http://10.0.2.2:8088` (loopback tới máy chủ Windows). Nếu server chạy ở cổng `8080`, dùng `http://10.0.2.2:8080`.
- **Điện thoại thật qua USB (`adb reverse`):**
  ```powershell
  adb reverse tcp:8088 tcp:8088
  # Hoặc nếu backend chạy cổng 8080:
  adb reverse tcp:8080 tcp:8080
  ```
  Sau đó nhập `http://127.0.0.1:8088` (hoặc `http://127.0.0.1:8080`) trên màn hình cấu hình trong app.
- **Điện thoại thật qua Wi-Fi (LAN IP):** Kiểm tra IPv4 của PC (`ipconfig`), mở port `8088`/`8080` trên Windows Firewall và nhập `http://<LAN-IP>:8088` (ví dụ `http://192.168.1.100:8088` hoặc `:8080`).

## 4. Tính năng Production đã tích hợp
- **Background Audio Playback (`MediaPlaybackService`):**
  - Khai báo `FOREGROUND_SERVICE_MEDIA_PLAYBACK`, `WAKE_LOCK`, `POST_NOTIFICATIONS` và `<service android:name=".MediaPlaybackService" android:foregroundServiceType="mediaPlayback" />` với notification channel `omni_media_playback`.
  - Khi bật chế độ phát nền (`window.OmniAndroidBridge.setBackgroundAudio(true)`), `MainActivity.onPause()` **không** gọi `webView.onPause()`, đồng thời giữ `AudioManager` focus (`AUDIOFOCUS_GAIN`) và `PARTIAL_WAKE_LOCK` để audio **YouTube Premium**, **`edge-tts`** và **Listening** tiếp tục phát mượt khi tắt màn hình hoặc chuyển ứng dụng.
- **YouTube Premium Persistence:** `CookieManager.setAcceptCookie(true)`, `setAcceptThirdPartyCookies(webView, true)`, `flush()` tự động trong `onPageFinished()` / `onPause()` / `onStop()` / `onDestroy()` + `CHROME_MOBILE_UA` sạch (không chứa `; wv)`), giữ phiên đăng nhập Google / YouTube Premium không quảng cáo qua các lần mở lại app.
- **IPA Phonics Lab & AI Shadowing Mic:** Quyền `RECORD_AUDIO` + `MODIFY_AUDIO_SETTINGS` ở mức Manifest/runtime và cấp `PermissionRequest.RESOURCE_AUDIO_CAPTURE` trong `WebChromeClient.onPermissionRequest`.
- **JS Bridge (`window.OmniAndroidBridge`):**
  - `getPlatformInfo()` (trả JSON gồm `platform`, `appVersion`, `sdkInt`, `deviceModel`, `hasMicPermission`, `thirdPartyCookiesEnabled`, `backgroundAudioEnabled`, `serverUrl`)
  - `setBackgroundAudio(enabled: Boolean)` / `isBackgroundAudioEnabled()`
  - `requestAudioFocus()`
  - `flushCookies()`
  - `getServerUrl()`
