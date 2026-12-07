package com.omnienglish.app

import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.net.Uri
import android.webkit.WebResourceResponse
import org.json.JSONObject
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest
import java.util.concurrent.Executors

/**
 * ZopaUpdateManager (V25.2) — Self-Hosted Automatic OTA & Safe Rollback Engine.
 *
 * Security & Stability Guarantees:
 * - Strict trusted HTTPS origin (`https://zopalish.id.vn` only).
 * - Per-file SHA-256 verification before atomic activation.
 * - Never executes or loads arbitrary .dex/.apk/.so binaries.
 * - Resumable HTTP Range downloads into isolated staging folders.
 * - Preserves `last_known_good` bundle for automatic health-watchdog rollback.
 */
class ZopaUpdateManager(private val context: Context) {

    private val prefs = context.getSharedPreferences(PREFS_OTA, Context.MODE_PRIVATE)
    private val ioExecutor = Executors.newSingleThreadExecutor()
    private val otaRoot = File(context.filesDir, "zopa_ota").apply { mkdirs() }
    private val bundlesDir = File(otaRoot, "bundles").apply { mkdirs() }
    private val stagingDir = File(otaRoot, "staging").apply { mkdirs() }

    @Volatile
    var isBusyInLearnerFlow: Boolean = false

    @Volatile
    private var checkingOrDownloading: Boolean = false

    @Volatile
    private var currentBundleHealthyConfirmed: Boolean = true

    fun isAutoUpdateEnabled(): Boolean = prefs.getBoolean(KEY_AUTO_UPDATE, true)

    fun isWifiOnlyLargeEnabled(): Boolean = prefs.getBoolean(KEY_WIFI_ONLY_LARGE, true)

    fun setPreferences(autoUpdate: Boolean, wifiOnlyLarge: Boolean) {
        prefs.edit()
            .putBoolean(KEY_AUTO_UPDATE, autoUpdate)
            .putBoolean(KEY_WIFI_ONLY_LARGE, wifiOnlyLarge)
            .apply()
    }

    fun getActiveBundleVersion(): String =
        prefs.getString(KEY_ACTIVE_BUNDLE_VERSION, "") ?: ""

    fun getLastKnownGoodVersion(): String =
        prefs.getString(KEY_LAST_KNOWN_GOOD, "") ?: ""

    fun markBootPendingHealthCheck() {
        val active = getActiveBundleVersion()
        if (active.isNotEmpty()) {
            currentBundleHealthyConfirmed = false
        }
    }

    fun notifyBundleHealthy(version: String) {
        currentBundleHealthyConfirmed = true
        val active = getActiveBundleVersion()
        val resolved = if (active.isNotEmpty()) active else version
        if (resolved.isNotEmpty()) {
            prefs.edit()
                .putString(KEY_LAST_KNOWN_GOOD, resolved)
                .putString(KEY_STATUS, "up_to_date")
                .apply()
        }
    }

    fun rollbackToLastKnownGood(reason: String): Boolean {
        val fallback = getLastKnownGoodVersion()
        val failed = getActiveBundleVersion()
        if (fallback.isEmpty() || fallback == failed) {
            // Clear custom bundle pointer so WebView loads directly from trusted origin cleanly
            prefs.edit()
                .putString(KEY_ACTIVE_BUNDLE_VERSION, "")
                .putString(KEY_STATUS, "rollback")
                .putString(KEY_LAST_ERROR, reason)
                .apply()
            return false
        }
        val fallbackDir = File(bundlesDir, sanitizeName(fallback))
        if (fallbackDir.isDirectory) {
            prefs.edit()
                .putString(KEY_ACTIVE_BUNDLE_VERSION, fallback)
                .putString(KEY_STATUS, "rollback")
                .putString(KEY_LAST_ERROR, reason)
                .apply()
            return true
        }
        prefs.edit().putString(KEY_ACTIVE_BUNDLE_VERSION, "").apply()
        return false
    }

    fun shouldTriggerHealthRollback(): Boolean =
        !currentBundleHealthyConfirmed && getActiveBundleVersion().isNotEmpty()

    fun getStatusJson(): String {
        return JSONObject().apply {
            put("nativeVersion", BuildConfig.VERSION_NAME)
            put("nativeVersionCode", BuildConfig.VERSION_CODE)
            put("activeBundleVersion", getActiveBundleVersion())
            put("lastKnownGoodVersion", getLastKnownGoodVersion())
            put("status", prefs.getString(KEY_STATUS, "up_to_date"))
            put("lastError", prefs.getString(KEY_LAST_ERROR, ""))
            put("autoUpdate", isAutoUpdateEnabled())
            put("wifiOnlyLarge", isWifiOnlyLargeEnabled())
            put("checking", checkingOrDownloading)
            put("busy", isBusyInLearnerFlow)
        }.toString()
    }

    fun checkForUpdateAsync(baseUrl: String, manual: Boolean, onApplied: (() -> Unit)? = null) {
        if (!manual && !isAutoUpdateEnabled()) return
        if (checkingOrDownloading) return
        val normalizedBase = baseUrl.trimEnd('/')
        if (!normalizedBase.startsWith(TRUSTED_ORIGIN_PREFIX)) return

        val lastCheckMs = prefs.getLong(KEY_LAST_CHECK_MS, 0L)
        val nowMs = System.currentTimeMillis()
        if (!manual && nowMs - lastCheckMs < MIN_AUTO_CHECK_INTERVAL_MS) return

        checkingOrDownloading = true
        prefs.edit()
            .putLong(KEY_LAST_CHECK_MS, nowMs)
            .putString(KEY_STATUS, "checking")
            .apply()

        ioExecutor.execute {
            try {
                val manifestUrl =
                    "$normalizedBase/api/v25/ota/manifest?channel=production&native_version_code=${BuildConfig.VERSION_CODE}"
                val manifestJson = httpGetString(manifestUrl) ?: run {
                    prefs.edit().putString(KEY_STATUS, "offline").apply()
                    return@execute
                }
                val m = JSONObject(manifestJson)
                val origin = m.optString("trusted_origin", "").trimEnd('/')
                if (origin != TRUSTED_ORIGIN_PREFIX) {
                    prefs.edit()
                        .putString(KEY_STATUS, "error")
                        .putString(KEY_LAST_ERROR, "Untrusted manifest origin rejected")
                        .apply()
                    return@execute
                }
                if (m.optBoolean("native_update_required", false)) {
                    prefs.edit().putString(KEY_STATUS, "native_required").apply()
                    return@execute
                }

                val targetVersion = m.optString("bundle_version", "")
                val targetSeq = m.optLong("bundle_seq", 0L)
                val currentSeq = prefs.getLong(KEY_ACTIVE_SEQ, 0L)
                if (targetVersion.isEmpty() || (targetVersion == getActiveBundleVersion() && !manual)) {
                    prefs.edit().putString(KEY_STATUS, "up_to_date").apply()
                    return@execute
                }
                if (targetSeq < currentSeq) {
                    prefs.edit().putString(KEY_STATUS, "up_to_date").apply()
                    return@execute
                }

                val totalBytes = m.optLong("total_core_bytes", 0L)
                if (!manual && isWifiOnlyLargeEnabled() && totalBytes > LARGE_BUNDLE_THRESHOLD_BYTES && !isUnmeteredWifi()) {
                    prefs.edit().putString(KEY_STATUS, "waiting_wifi").apply()
                    return@execute
                }

                val files = m.optJSONArray("files") ?: return@execute
                val stageFolder = File(stagingDir, sanitizeName(targetVersion)).apply { mkdirs() }
                prefs.edit().putString(KEY_STATUS, "downloading").apply()

                for (i in 0 until files.length()) {
                    val f = files.getJSONObject(i)
                    val relPath = f.optString("path", "")
                    val expectedSha = f.optString("sha256", "").lowercase()
                    if (!relPath.startsWith("/") || relPath.contains("..") ||
                        relPath.endsWith(".dex") || relPath.endsWith(".apk") || relPath.endsWith(".so")
                    ) {
                        throw SecurityException("Disallowed OTA path: $relPath")
                    }
                    val destFile = File(stageFolder, relPath.removePrefix("/"))
                    destFile.parentFile?.mkdirs()
                    if (destFile.isFile && sha256Hex(destFile) == expectedSha) {
                        continue
                    }
                    downloadWithResumeAndVerify("$normalizedBase$relPath", destFile, expectedSha)
                }

                val finalDir = File(bundlesDir, sanitizeName(targetVersion))
                if (finalDir.exists()) finalDir.deleteRecursively()
                if (!stageFolder.renameTo(finalDir)) {
                    throw IllegalStateException("Failed atomic bundle move")
                }

                val prev = getActiveBundleVersion()
                val editor = prefs.edit()
                    .putString(KEY_ACTIVE_BUNDLE_VERSION, targetVersion)
                    .putLong(KEY_ACTIVE_SEQ, targetSeq)
                    .putString(KEY_STATUS, "staged")
                    .putString(KEY_LAST_ERROR, "")
                if (prev.isNotEmpty() && currentBundleHealthyConfirmed) {
                    editor.putString(KEY_LAST_KNOWN_GOOD, prev)
                }
                editor.apply()

                pruneOldBundles(keepA = targetVersion, keepB = prev)
                if (!isBusyInLearnerFlow) {
                    onApplied?.invoke()
                }
            } catch (ex: Exception) {
                prefs.edit()
                    .putString(KEY_STATUS, "error")
                    .putString(KEY_LAST_ERROR, ex.message ?: "OTA download failed")
                    .apply()
            } finally {
                checkingOrDownloading = false
            }
        }
    }

    /** True when APK ships an embedded local-first core bundle in assets/zopa_bundle/. */
    fun hasBundledLocalShell(): Boolean {
        return try {
            context.assets.open("zopa_bundle/index.html").close()
            true
        } catch (_: Exception) {
            false
        }
    }

    /** Serve verified local OTA assets or APK-embedded local-first bundle before falling back to network. */
    fun interceptWebRequest(uri: Uri): WebResourceResponse? {
        val host = uri.host ?: ""
        if (host != "zopalish.id.vn") return null
        val path = uri.path ?: return null
        if (path.contains("..")) return null
        val allowedPrefix = path == "/" ||
            path == "/index.html" ||
            path == "/manifest.json" ||
            path == "/sw.js" ||
            path.startsWith("/app-assets/") ||
            path.startsWith("/assets/brand/") ||
            path.startsWith("/assets/zopa/") ||
            path.startsWith("/games/")
        if (!allowedPrefix) return null

        val rel = if (path == "/") "index.html" else path.removePrefix("/")
        val cleanRel = rel.lowercase(java.util.Locale.US)
        val mime = when {
            cleanRel.endsWith(".html") -> "text/html"
            cleanRel.endsWith(".js") -> "application/javascript"
            cleanRel.endsWith(".css") -> "text/css"
            cleanRel.endsWith(".json") -> "application/json"
            cleanRel.endsWith(".png") -> "image/png"
            cleanRel.endsWith(".webp") -> "image/webp"
            cleanRel.endsWith(".jpg") || cleanRel.endsWith(".jpeg") -> "image/jpeg"
            cleanRel.endsWith(".svg") -> "image/svg+xml"
            cleanRel.endsWith(".glb") -> "model/gltf-binary"
            cleanRel.endsWith(".mp3") -> "audio/mpeg"
            cleanRel.endsWith(".wav") -> "audio/wav"
            cleanRel.endsWith(".woff2") -> "font/woff2"
            else -> return null
        }

        // 1. Prefer verified atomic OTA bundle if staged on disk
        val active = getActiveBundleVersion()
        if (active.isNotEmpty()) {
            val activeDir = File(bundlesDir, sanitizeName(active))
            val target = File(activeDir, rel)
            if (activeDir.isDirectory && target.isFile) {
                try {
                    return WebResourceResponse(mime, "UTF-8", FileInputStream(target))
                } catch (_: Exception) {
                }
            }
        }

        // 2. Instant local-first fallback from APK assets/zopa_bundle/
        return try {
            val stream = context.assets.open("zopa_bundle/$rel")
            val headers = mutableMapOf(
                "Cache-Control" to "public, max-age=3600",
                "Access-Control-Allow-Origin" to "https://zopalish.id.vn"
            )
            val statusReason = "OK"
            WebResourceResponse(mime, "UTF-8", 200, statusReason, headers, stream)
        } catch (_: Exception) {
            null
        }
    }

    private fun downloadWithResumeAndVerify(urlStr: String, destFile: File, expectedSha: String) {
        val partFile = File(destFile.parentFile, "${destFile.name}.part")
        val existingBytes = if (partFile.isFile) partFile.length() else 0L
        val conn = (URL(urlStr).openConnection() as HttpURLConnection).apply {
            connectTimeout = 15_000
            readTimeout = 20_000
            if (existingBytes > 0L) {
                setRequestProperty("Range", "bytes=$existingBytes-")
            }
        }
        try {
            val code = conn.responseCode
            val appendMode = code == HttpURLConnection.HTTP_PARTIAL
            if (code !in 200..299 && !appendMode) {
                throw IllegalStateException("HTTP $code downloading $urlStr")
            }
            FileOutputStream(partFile, appendMode).use { fos ->
                conn.inputStream.use { input ->
                    val buf = ByteArray(8192)
                    while (true) {
                        val read = input.read(buf)
                        if (read <= 0) break
                        fos.write(buf, 0, read)
                    }
                }
            }
            val actualSha = sha256Hex(partFile)
            if (actualSha != expectedSha) {
                partFile.delete()
                throw SecurityException("SHA-256 mismatch for $urlStr")
            }
            if (destFile.exists()) destFile.delete()
            if (!partFile.renameTo(destFile)) {
                throw IllegalStateException("Could not finalize ${destFile.name}")
            }
        } finally {
            conn.disconnect()
        }
    }

    private fun pruneOldBundles(keepA: String, keepB: String) {
        val aName = sanitizeName(keepA)
        val bName = sanitizeName(keepB)
        bundlesDir.listFiles()?.forEach { child ->
            if (child.isDirectory && child.name != aName && child.name != bName) {
                child.deleteRecursively()
            }
        }
    }

    private fun httpGetString(urlStr: String): String? {
        val conn = (URL(urlStr).openConnection() as HttpURLConnection).apply {
            connectTimeout = 12_000
            readTimeout = 12_000
        }
        return try {
            if (conn.responseCode !in 200..299) null
            else conn.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
        } finally {
            conn.disconnect()
        }
    }

    private fun sha256Hex(file: File): String {
        val md = MessageDigest.getInstance("SHA-256")
        FileInputStream(file).use { fis ->
            val buf = ByteArray(8192)
            while (true) {
                val read = fis.read(buf)
                if (read <= 0) break
                md.update(buf, 0, read)
            }
        }
        return md.digest().joinToString("") { "%02x".format(it) }
    }

    private fun isUnmeteredWifi(): Boolean {
        val cm = context.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        val net = cm.activeNetwork ?: return false
        val caps = cm.getNetworkCapabilities(net) ?: return false
        return caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_METERED)
    }

    private fun sanitizeName(raw: String): String =
        raw.replace(Regex("[^A-Za-z0-9._-]"), "_")

    fun shutdown() {
        ioExecutor.shutdown()
    }

    companion object {
        private const val TRUSTED_ORIGIN_PREFIX = "https://zopalish.id.vn"
        private const val PREFS_OTA = "zopa_ota_native_prefs"
        private const val KEY_AUTO_UPDATE = "ota_auto_update"
        private const val KEY_WIFI_ONLY_LARGE = "ota_wifi_only_large"
        private const val KEY_ACTIVE_BUNDLE_VERSION = "ota_active_bundle_version"
        private const val KEY_LAST_KNOWN_GOOD = "ota_last_known_good"
        private const val KEY_ACTIVE_SEQ = "ota_active_seq"
        private const val KEY_STATUS = "ota_status"
        private const val KEY_LAST_ERROR = "ota_last_error"
        private const val KEY_LAST_CHECK_MS = "ota_last_check_ms"
        private const val MIN_AUTO_CHECK_INTERVAL_MS = 10 * 60 * 1000L
        private const val LARGE_BUNDLE_THRESHOLD_BYTES = 5L * 1024L * 1024L
    }
}
