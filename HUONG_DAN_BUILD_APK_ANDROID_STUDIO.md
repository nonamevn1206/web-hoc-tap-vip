# Hướng Dẫn Build APK OmniEnglish AI Bằng Android Studio

Ứng dụng Android (`E:/OmniEnglish_AI/android_app`) đã được cấu hình sẵn để kết nối trực tiếp tới hệ thống Production Cloud tại:
- **URL mặc định:** `https://web-hoc-tap-vip.onrender.com`
- **Cấu hình SDK:** `minSdk = 24` (Android 7.0+), `compileSdk = 35`, `targetSdk = 35`

---

## Bước 1: Giữ Ổ C:/ Sạch — Đẩy Gradle Cache Sang Ổ E:/

Trước khi mở Android Studio hoặc chạy lệnh Gradle trong PowerShell, đặt biến môi trường `GRADLE_USER_HOME` trỏ về ổ `E:/` để toàn bộ thư viện tải về và cache build không chiếm dung lượng ổ `C:/`:

```powershell
$env:GRADLE_USER_HOME = "E:/OmniEnglish_AI/.gradle_cache"
```

Nếu muốn lưu cố định cho các phiên PowerShell / Android Studio sau (không bắt buộc nếu chỉ dùng theo phiên):

```powershell
[Environment]::SetEnvironmentVariable("GRADLE_USER_HOME", "E:/OmniEnglish_AI/.gradle_cache", "User")
```

> **Lưu ý trong Android Studio UI:**  
> Vào **File -> Settings -> Build, Execution, Deployment -> Build Tools -> Gradle**, kiểm tra mục **Gradle user home** và đặt thành `E:/OmniEnglish_AI/.gradle_cache`.

---

## Bước 2: Mở Project Trong Android Studio

1. Khởi chạy **Android Studio** (khuyên dùng phiên bản **Ladybug / Meerkat** trở lên, đi kèm JDK 17/21 JBR).
2. Tại màn hình chào mừng, chọn **Open** (hoặc **File -> Open**).
3. Chọn đúng thư mục project:
   ```text
   E:\OmniEnglish_AI\android_app
   ```
4. Đợi Android Studio thực hiện **Gradle Sync** hoàn tất:
   - Nếu xuất hiện thông báo *Trust Project*, chọn **Trust Project**.
   - Android Studio sẽ đọc `gradle/wrapper/gradle-wrapper.properties` (Gradle `8.13`) và `app/build.gradle.kts` (`androidx.swiperefreshlayout:swiperefreshlayout:1.1.0`, `androidx.webkit:webkit:1.12.1`, `androidx.appcompat:appcompat:1.7.0`, `androidx.core:core-ktx:1.15.0`).
   - Đảm bảo **Android SDK Platform 35** đã được cài đặt trong **SDK Manager**.

---

## Bước 3: Kiểm Tra Nhanh Trước Khi Build

Xác nhận các điểm sau đã đúng (không cần sửa tay):
- `MainActivity.DEFAULT_SERVER_URL` và `BuildConfig.DEFAULT_SERVER_URL` trỏ tới `https://web-hoc-tap-vip.onrender.com`.
- `AndroidManifest.xml` đã bật đầy đủ quyền: `INTERNET`, `RECORD_AUDIO`, `MODIFY_AUDIO_SETTINGS`, `CAMERA`, `FOREGROUND_SERVICE`, `FOREGROUND_SERVICE_MEDIA_PLAYBACK`, `POST_NOTIFICATIONS` và `<intent-filter>` chia sẻ từ YouTube (`ACTION_SEND`, `text/plain`).
- `network_security_config.xml` tin cậy chứng chỉ HTTPS hệ thống cho domain Cloud `web-hoc-tap-vip.onrender.com`.

---

## Bước 4: Build File APK

### Cách A: Build Debug APK (Cài trực tiếp để test nhanh trên máy thật)
1. Trên thanh menu chọn: **Build -> Build Bundle(s) / APK(s) -> Build APK(s)**.
2. Khi build xong, nhấn **locate** ở thông báo góc dưới bên phải (hoặc mở thư mục):
   ```text
   E:\OmniEnglish_AI\android_app\app\build\outputs\apk\debug\app-debug.apk
   ```
3. Copy `app-debug.apk` sang điện thoại Android hoặc cài trực tiếp qua ADB:
   ```powershell
   adb install -r E:\OmniEnglish_AI\android_app\app\build\outputs\apk\debug\app-debug.apk
   ```

### Cách B: Build Signed Release APK (Phát hành chính thức)
1. Trên thanh menu chọn: **Build -> Generate Signed Bundle / APK...**
2. Chọn **APK** -> nhấn **Next**.
3. Tạo mới (hoặc chọn sẵn) file **Key store path** (lưu file `.jks` ở thư mục an toàn trên ổ `E:/`, không commit lên Git), điền mật khẩu và alias.
4. Chọn Build Variant là **`release`** -> nhấn **Create** (hoặc **Finish**).
5. File APK hoàn chỉnh nằm tại:
   ```text
   E:\OmniEnglish_AI\android_app\app\build\outputs\apk\release\app-release.apk
   ```

---

## Bước 5: Kiểm Tra Các Tính Năng Sau Khi Cài APK

1. **Kết nối Cloud Live:** Mở app **OmniEnglish AI** -> tự động tải giao diện từ `https://web-hoc-tap-vip.onrender.com` (lưu ý Render Free có thể mất 15–30 giây nếu server vừa sleep; kéo xuống ở đầu trang để dùng **Pull-to-Refresh**).
2. **YouTube Share Intent:** Mở app **YouTube** trên điện thoại -> bấm **Share (Chia sẻ)** trên một video -> chọn **OmniEnglish AI** -> app tự mở đường dẫn `/?import_yt=...` để nhập bài học ngay lập tức.
3. **Micro & Camera OCR / Upload LMS:** Cấp quyền **Microphone** và **Camera** khi app hỏi -> kiểm tra thu âm AI Shadowing, chụp ảnh Camera OCR và tải file `.docx` / `.csv` trong Lớp học LMS.
4. **Phát nền & Đăng nhập YouTube Premium:** Đăng nhập tài khoản Google/YouTube trong WebView -> cookie được tự động `flush()` bền vững; bật phát nền để nghe audio khi tắt màn hình.
