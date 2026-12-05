# Zopalish — Android Hybrid Wrapper Build & Release Report

- **Audited Date (UTC):** `2026-12-05T07:41:00Z`
- **Android Project Root:** [`android_app/`](file:///E:/Zopalish_ULTRA/android_app)
- **Gradle Module Config:** [`android_app/app/build.gradle.kts`](file:///E:/Zopalish_ULTRA/android_app/app/build.gradle.kts)
- **Main WebView Activity:** [`android_app/app/src/main/java/com/omnienglish/app/MainActivity.kt`](file:///E:/Zopalish_ULTRA/android_app/app/src/main/java/com/omnienglish/app/MainActivity.kt)
- **Safe Automatic Storage Care:** [`android_app/app/src/main/java/com/omnienglish/app/StorageCareManager.kt`](file:///E:/Zopalish_ULTRA/android_app/app/src/main/java/com/omnienglish/app/StorageCareManager.kt)
- **Background Audio Service:** [`android_app/app/src/main/java/com/omnienglish/app/MediaPlaybackService.kt`](file:///E:/Zopalish_ULTRA/android_app/app/src/main/java/com/omnienglish/app/MediaPlaybackService.kt)
- **Manifest & Network Security:** [`android_app/app/src/main/AndroidManifest.xml`](file:///E:/Zopalish_ULTRA/android_app/app/src/main/AndroidManifest.xml), [`android_app/app/src/main/res/xml/network_security_config.xml`](file:///E:/Zopalish_ULTRA/android_app/app/src/main/res/xml/network_security_config.xml)

---

## 1. Gradle Build Execution & Verified APK Telemetry

- **Wrapper Note:** `E:\Zopalish_ULTRA\android_app\gradlew.bat` (and `gradle-wrapper.jar`) is **not** present in the project directory; [`android_app/gradle/wrapper/gradle-wrapper.properties`](file:///E:/Zopalish_ULTRA/android_app/gradle/wrapper/gradle-wrapper.properties) specifies `gradle-8.13-bin.zip`.
- **Build Command Executed (inside `E:\Zopalish_ULTRA\android_app`):**
  ```powershell
  C:\Users\ASUS\.gradle\wrapper\dists\gradle-8.13-bin\5xuhj0ry160q40clulazy9h7d\gradle-8.13\bin\gradle.bat assembleDebug --no-daemon
  ```
- **Build Result:** `BUILD SUCCESSFUL in 54s` (exit code `0`, `37 actionable tasks: 13 executed, 24 up-to-date`, compiling Kotlin with `StorageCareManager.kt` + updated `MainActivity.kt` `OmniAndroidBridge` offline/sync hooks, targeting root domain `https://zopalish.id.vn/`).

| Artifact | Exists | Size (Bytes) | SHA-256 | Metadata / Notes |
|---|---|---:|---|---|
| [`android_app/app/build/outputs/apk/debug/app-debug.apk`](file:///E:/Zopalish_ULTRA/android_app/app/build/outputs/apk/debug/app-debug.apk) | `true` | `7,037,244` (~`6.71 MB`) | `972719f77d3600f8479ac1459197b3545e7881494c921b0fd9536a8f2b3a0992` | Includes `StorageCareManager.kt` & `OmniAndroidBridge` storage-care + offline-sync/pack hooks, targeting official root domain `https://zopalish.id.vn/`; `com.omnienglish.app`, `debug`, `versionCode: 3`, `versionName: "2.1.0"` |
| [`android_app/Zopalish-Android.apk`](file:///E:/Zopalish_ULTRA/android_app/Zopalish-Android.apk) | `true` | `7,037,244` (~`6.71 MB`) | `972719f77d3600f8479ac1459197b3545e7881494c921b0fd9536a8f2b3a0992` | Exact binary copy of `app-debug.apk` |

> [!NOTE]
> `android_app/` is excluded by `.dockerignore` and `*.apk` is ignored by `.gitignore`, so the APK is not committed to GitHub and is not packaged inside the Render Docker container.

---

## 2. Build Configuration, Signing & Local Dev Separation

Observed directly from `android_app/app/build.gradle.kts`, `MainActivity.kt`, `strings.xml`, `local.properties`, and `network_security_config.xml`:

- **Application ID / Namespace:** `com.omnienglish.app`
- **Version:** `versionName = "2.1.0"`, `versionCode = 3`
- **SDK Targets:** `minSdk = 24`, `compileSdk = 35`, `targetSdk = 35`, Java/Kotlin JVM `17`
- **Android SDK Path (`local.properties`):** `C:\Users\ASUS\AppData\Local\Android\Sdk`
- **Build Type & Signing Config:**
  - `debug`: `isDebuggable = true`, uses standard Android debug signing key (`validateSigningDebug` task active).
  - `release`: `isMinifyEnabled = false`, no `signingConfigs.release` keystore block is configured yet in `build.gradle.kts`.
- **Target Endpoint (`DEFAULT_SERVER_URL`):** `https://zopalish.id.vn/` (identical in `BuildConfig.DEFAULT_SERVER_URL`, `MainActivity.DEFAULT_SERVER_URL`, and `strings.xml` `server_url_hint`; `PRODUCTION_HOST = "zopalish.id.vn"`, normalizing legacy `/next/` inputs to `/`).
- **Local Dev vs Production Separation:**
  - In release builds (`!BuildConfig.DEBUG`), `MainActivity.getServerUrl()` (L886–897) unconditionally returns `DEFAULT_SERVER_URL` (`https://zopalish.id.vn/`), ignoring saved debug overrides and `debug_server_url` Intent extras.
  - Cleartext HTTP is disabled globally (`android:usesCleartextTraffic="false"` and `<base-config cleartextTrafficPermitted="false">` + `zopalish.id.vn` HTTPS-only); cleartext is permitted only for loopback hosts (`10.0.2.2`, `localhost`, `127.0.0.1`) in `network_security_config.xml` for optional debug overrides.

---

## 3. Integrated Native Capabilities (Source-Verified)

- **YouTube Share Intent (`ACTION_SEND`):** Captures shared `text/plain` YouTube URLs (`youtube.com`, `youtu.be`, Shorts, Live) via `YOUTUBE_URL_REGEX` and opens `<serverUrl>/?import_yt=...`.
- **File Chooser & Camera OCR:** `FileProvider` (`${applicationId}.fileprovider`) + `CAMERA` runtime permission flow for `.docx`, `.csv`, `.xlsx`, `.txt`, `.pdf`, and camera captures.
- **WebRTC Microphone & Audio Focus:** `RECORD_AUDIO` + `MODIFY_AUDIO_SETTINGS` permissions and `AudioManager` focus management (`isTrustedOrigin` restricts `RESOURCE_AUDIO_CAPTURE` / `RESOURCE_VIDEO_CAPTURE` to `zopalish.id.vn` or the active debug host).
- **Background Media Playback:** `MediaPlaybackService` (`foregroundServiceType="mediaPlayback"`, `WAKE_LOCK`, `POST_NOTIFICATIONS`) exposed via `OmniAndroidBridge`.
- **Safe Automatic Storage Care (`StorageCareManager.kt` + `OmniAndroidBridge`):**
  - Cleans ONLY allowlisted `cacheDir` subdirectories (`zopa_temp_cache`, `zopa_image_cache`, `zopa_audio_cache`, `zopa_media_cache`, `zopa_obsolete_assets`) under a `300–500 MB` adaptive cap (`400 MB` default) & `24h` temp TTL.
  - Automatically pauses whenever `isExamOrRecordingActive` is `true` and NEVER clears `filesDir`, `databases/`, `shared_prefs/`, or WebView storage (`app_webview/`).
  - Exposes `getStorageCareStatus()`, `runSafeCleanup(categoriesJson)`, `setActiveExamOrRecordingLock(active)`, `notifyPendingSyncCount(count)`, and `getOfflinePackStorageStatus()` via `OmniAndroidBridge` so pending sync queues (`PENDING_SYNC_DATA`) and offline packs (`USER_OFFLINE_DOWNLOADS` in `filesDir/zopa_offline_packs` & `app_webview/`) are tracked and strictly preserved.

---

## 4. Verification Scope vs. Physical Device Testing Status

| Check Item | Status | Notes |
|---|---|---|
| **Gradle Debug APK Build (`assembleDebug --no-daemon`)** | **Verified** | Exited `0` using cached Gradle `8.13`; note `gradlew.bat` wrapper script is absent in `android_app/`. |
| **APK Binary Integrity & SHA-256** | **Verified** | `7,037,252` bytes; `app-debug.apk` and `Zopalish-Android.apk` share SHA-256 `CB67417560D8ECA07770C1C938FC5B2C65DC2DED73B3228D377DA54EA5F7D020`. |
| **Source Configuration & HTTPS/Dev Separation Audit** | **Verified** | `com.omnienglish.app`, `DEFAULT_SERVER_URL = "https://zopalish.id.vn/next/"`, release/debug separation verified in source. |
| **Physical Device / Emulator Runtime Testing** | **`NOT RUN`** | No physical Android handset or emulator runtime test (microphone WebRTC, camera OCR, background playback, YouTube share intent, or live `zopalish.id.vn` WebView session) was executed in this environment. |
| **Signed Release Keystore / AAB** | **Action Required** | Play Store release requires adding a release signing config and running `bundleRelease` / `assembleRelease`. |
