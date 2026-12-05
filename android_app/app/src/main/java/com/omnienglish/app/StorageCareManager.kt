package com.omnienglish.app

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.TimeZone
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean

/**
 * Safe Automatic Storage Care for Android WebView shell.
 *
 * Strictly cleans ONLY allowlisted subdirectories inside `context.cacheDir`:
 *   - zopa_temp_cache
 *   - zopa_image_cache
 *   - zopa_audio_cache
 *   - zopa_media_cache
 *   - zopa_obsolete_assets
 *
 * NEVER clears `filesDir`, `databases/`, `shared_prefs/`, or WebView storage.
 * Pauses automatically whenever `isExamOrRecordingActive` is true.
 */
class StorageCareManager(private val context: Context) {

    private val examOrRecordingActive = AtomicBoolean(false)
    private val cleanupRunning = AtomicBoolean(false)
    private val workerExecutor = Executors.newSingleThreadExecutor()

    private val prefs by lazy {
        context.getSharedPreferences(MainActivity.PREFS_NAME, Context.MODE_PRIVATE)
    }

    fun setActiveExamOrRecordingLock(active: Boolean): Boolean {
        examOrRecordingActive.set(active)
        return examOrRecordingActive.get()
    }

    fun isExamOrRecordingActive(): Boolean = examOrRecordingActive.get()

    fun runStartupIdleMaintenance() {
        workerExecutor.execute {
            try {
                Thread.sleep(3500L)
                if (!examOrRecordingActive.get()) {
                    runSafeCleanupInternal(
                        categories = setOf(CAT_TEMPORARY_FILES, CAT_OBSOLETE_BUILD_CACHE, CAT_REBUILDABLE_CACHE),
                        trigger = "startup_idle"
                    )
                }
            } catch (_: InterruptedException) {
                Thread.currentThread().interrupt()
            } catch (_: Exception) {
                // Non-fatal startup maintenance
            }
        }
    }

    fun getStorageCareStatusJson(): String {
        val capMb = getCapMb()
        val breakdown = JSONObject()
        var totalAllowlistedBytes = 0L

        for (dirName in ALLOWLISTED_CACHE_SUBDIRS) {
            val dir = File(context.cacheDir, dirName)
            val stats = measureDir(dir)
            totalAllowlistedBytes += stats.bytes
            breakdown.put(
                dirName,
                JSONObject().apply {
                    put("exists", dir.exists())
                    put("fileCount", stats.files)
                    put("sizeBytes", stats.bytes)
                }
            )
        }

        return JSONObject().apply {
            put("ok", true)
            put("platform", "android")
            put("isExamOrRecordingActive", examOrRecordingActive.get())
            put("capMb", capMb)
            put("minCapMb", MIN_CAP_MB)
            put("maxCapMb", MAX_CAP_MB)
            put("tempTtlHours", TEMP_TTL_HOURS)
            put("allowlistedBytes", totalAllowlistedBytes)
            put("allowlistedMb", String.format(Locale.US, "%.3f", totalAllowlistedBytes / (1024.0 * 1024.0)).toDouble())
            put("lastCleanupAt", prefs.getString(KEY_LAST_CLEANUP_AT, "") ?: "")
            put("lastFreedBytes", prefs.getLong(KEY_LAST_FREED_BYTES, 0L))
            put("totalFreedBytes", prefs.getLong(KEY_TOTAL_FREED_BYTES, 0L))
            put("lastTrigger", prefs.getString(KEY_LAST_TRIGGER, "") ?: "")
            put("cacheBreakdown", breakdown)
            put("allowlistedSubdirs", JSONArray(ALLOWLISTED_CACHE_SUBDIRS.toList()))
            put("protectedZones", JSONArray(PROTECTED_ZONES))
        }.toString()
    }

    fun runSafeCleanupJson(categoriesJson: String?): String {
        val requested = parseRequestedCategories(categoriesJson)
        return runSafeCleanupInternal(requested, trigger = "manual_bridge").toString()
    }

    private fun runSafeCleanupInternal(
        categories: Set<String>,
        trigger: String
    ): JSONObject {
        if (examOrRecordingActive.get()) {
            return JSONObject().apply {
                put("ok", true)
                put("paused", true)
                put("reason", "exam_or_recording_active")
                put("deletedCount", 0)
                put("freedBytes", 0L)
            }
        }
        if (!cleanupRunning.compareAndSet(false, true)) {
            return JSONObject().apply {
                put("ok", true)
                put("paused", true)
                put("reason", "cleanup_already_running")
                put("deletedCount", 0)
                put("freedBytes", 0L)
            }
        }

        var deletedCount = 0
        var freedBytes = 0L
        val deletedSubdirs = JSONArray()

        try {
            val nowMs = System.currentTimeMillis()
            val tempCutoffMs = nowMs - TEMP_TTL_HOURS * 3600L * 1000L
            val capBytes = getCapMb().toLong() * 1024L * 1024L

            val targetSubdirs = resolveSubdirsForCategories(categories)
            for (subdirName in targetSubdirs) {
                if (examOrRecordingActive.get()) break
                // Double-check strict allowlist containment inside cacheDir
                if (!ALLOWLISTED_CACHE_SUBDIRS.contains(subdirName)) continue
                val subDir = File(context.cacheDir, subdirName)
                if (!subDir.exists() || !subDir.isDirectory) continue
                if (!isSafelyInsideCacheDir(subDir)) continue

                if (subdirName == "zopa_temp_cache" || subdirName == "zopa_obsolete_assets") {
                    val res = pruneExpiredFiles(subDir, tempCutoffMs)
                    deletedCount += res.files
                    freedBytes += res.bytes
                    if (res.files > 0) deletedSubdirs.put(subdirName)
                }
            }

            // Enforce 300-500 MB LRU cap across rebuildable media caches
            if (!examOrRecordingActive.get() && categories.contains(CAT_REBUILDABLE_CACHE)) {
                val mediaSubdirs = listOf("zopa_image_cache", "zopa_audio_cache", "zopa_media_cache")
                    .filter { targetSubdirs.contains(it) }
                val lruRes = enforceCapLru(mediaSubdirs, capBytes)
                deletedCount += lruRes.files
                freedBytes += lruRes.bytes
                if (lruRes.files > 0) deletedSubdirs.put("lru_media_cap")
            }

            val nowIso = isoUtcNow()
            val prevTotal = prefs.getLong(KEY_TOTAL_FREED_BYTES, 0L)
            prefs.edit()
                .putString(KEY_LAST_CLEANUP_AT, nowIso)
                .putLong(KEY_LAST_FREED_BYTES, freedBytes)
                .putLong(KEY_TOTAL_FREED_BYTES, prevTotal + freedBytes)
                .putString(KEY_LAST_TRIGGER, trigger)
                .apply()

            return JSONObject().apply {
                put("ok", true)
                put("paused", false)
                put("trigger", trigger)
                put("executedAt", nowIso)
                put("deletedCount", deletedCount)
                put("freedBytes", freedBytes)
                put("freedMb", String.format(Locale.US, "%.3f", freedBytes / (1024.0 * 1024.0)).toDouble())
                put("cleanedScopes", deletedSubdirs)
            }
        } finally {
            cleanupRunning.set(false)
        }
    }

    private fun parseRequestedCategories(raw: String?): Set<String> {
        if (raw.isNullOrBlank()) {
            return setOf(CAT_TEMPORARY_FILES, CAT_OBSOLETE_BUILD_CACHE, CAT_REBUILDABLE_CACHE)
        }
        val out = mutableSetOf<String>()
        val trimmed = raw.trim()
        if (trimmed.startsWith("[")) {
            try {
                val arr = JSONArray(trimmed)
                for (i in 0 until arr.length()) {
                    val item = arr.optString(i).trim()
                    if (item.isNotEmpty()) out.add(item)
                }
            } catch (_: Exception) {
                // fall through
            }
        } else {
            trimmed.split(",").map { it.trim() }.filter { it.isNotEmpty() }.forEach { out.add(it) }
        }
        return if (out.isEmpty()) {
            setOf(CAT_TEMPORARY_FILES, CAT_OBSOLETE_BUILD_CACHE, CAT_REBUILDABLE_CACHE)
        } else {
            out
        }
    }

    private fun resolveSubdirsForCategories(categories: Set<String>): Set<String> {
        val subdirs = mutableSetOf<String>()
        if (categories.contains(CAT_TEMPORARY_FILES) || categories.contains("zopa_temp_cache")) {
            subdirs.add("zopa_temp_cache")
        }
        if (categories.contains(CAT_OBSOLETE_BUILD_CACHE) || categories.contains("zopa_obsolete_assets")) {
            subdirs.add("zopa_obsolete_assets")
        }
        if (categories.contains(CAT_REBUILDABLE_CACHE)) {
            subdirs.add("zopa_image_cache")
            subdirs.add("zopa_audio_cache")
            subdirs.add("zopa_media_cache")
        }
        for (direct in listOf("zopa_image_cache", "zopa_audio_cache", "zopa_media_cache")) {
            if (categories.contains(direct)) subdirs.add(direct)
        }
        return subdirs
    }

    private fun isSafelyInsideCacheDir(target: File): Boolean {
        return try {
            val cacheCanonical = context.cacheDir.canonicalPath
            val targetCanonical = target.canonicalPath
            targetCanonical.startsWith(cacheCanonical + File.separator)
        } catch (_: Exception) {
            false
        }
    }

    private data class PruneStats(val files: Int, val bytes: Long)

    private fun measureDir(dir: File): PruneStats {
        if (!dir.exists() || !dir.isDirectory) return PruneStats(0, 0L)
        var count = 0
        var total = 0L
        dir.walkTopDown().forEach { f ->
            if (f.isFile) {
                count += 1
                total += f.length()
            }
        }
        return PruneStats(count, total)
    }

    private fun pruneExpiredFiles(dir: File, cutoffMs: Long): PruneStats {
        var count = 0
        var bytes = 0L
        val all = dir.walkBottomUp().toList()
        for (f in all) {
            if (examOrRecordingActive.get()) break
            if (f == dir) continue
            if (f.isFile && f.lastModified() <= cutoffMs) {
                val len = f.length()
                if (f.delete()) {
                    count += 1
                    bytes += len
                }
            } else if (f.isDirectory && (f.listFiles()?.isEmpty() == true)) {
                f.delete()
            }
        }
        return PruneStats(count, bytes)
    }

    private fun enforceCapLru(mediaSubdirs: List<String>, capBytes: Long): PruneStats {
        val allFiles = mutableListOf<File>()
        var totalBytes = 0L
        for (name in mediaSubdirs) {
            val dir = File(context.cacheDir, name)
            if (!dir.exists() || !dir.isDirectory || !isSafelyInsideCacheDir(dir)) continue
            dir.walkTopDown().forEach { f ->
                if (f.isFile) {
                    allFiles.add(f)
                    totalBytes += f.length()
                }
            }
        }

        val lruCutoffMs = System.currentTimeMillis() - DEFAULT_MEDIA_LRU_DAYS * 86400L * 1000L
        allFiles.sortBy { it.lastModified() }

        var count = 0
        var freed = 0L
        for (f in allFiles) {
            if (examOrRecordingActive.get()) break
            val expiredLru = f.lastModified() <= lruCutoffMs
            val overCap = totalBytes > capBytes
            if (!expiredLru && !overCap) break
            val len = f.length()
            if (f.delete()) {
                totalBytes -= len
                count += 1
                freed += len
            }
        }
        return PruneStats(count, freed)
    }

    private fun getCapMb(): Int {
        val raw = prefs.getInt(KEY_CACHE_CAP_MB, DEFAULT_CAP_MB)
        return raw.coerceIn(MIN_CAP_MB, MAX_CAP_MB)
    }

    private fun isoUtcNow(): String {
        val sdf = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss'Z'", Locale.US)
        sdf.timeZone = TimeZone.getTimeZone("UTC")
        return sdf.format(Date())
    }

    fun shutdown() {
        workerExecutor.shutdownNow()
    }

    companion object {
        const val MIN_CAP_MB = 300
        const val DEFAULT_CAP_MB = 400
        const val MAX_CAP_MB = 500
        const val TEMP_TTL_HOURS = 24L
        const val DEFAULT_MEDIA_LRU_DAYS = 14L

        const val CAT_TEMPORARY_FILES = "TEMPORARY_FILES"
        const val CAT_OBSOLETE_BUILD_CACHE = "OBSOLETE_BUILD_CACHE"
        const val CAT_REBUILDABLE_CACHE = "REBUILDABLE_CACHE"

        val ALLOWLISTED_CACHE_SUBDIRS: Set<String> = setOf(
            "zopa_temp_cache",
            "zopa_image_cache",
            "zopa_audio_cache",
            "zopa_media_cache",
            "zopa_obsolete_assets"
        )

        val PROTECTED_ZONES: List<String> = listOf(
            "filesDir",
            "databases/",
            "shared_prefs/",
            "app_webview/ (WebView cookies, localStorage, IndexedDB)"
        )

        private const val KEY_CACHE_CAP_MB = "storage_care_cap_mb"
        private const val KEY_LAST_CLEANUP_AT = "storage_care_last_cleanup_at"
        private const val KEY_LAST_FREED_BYTES = "storage_care_last_freed_bytes"
        private const val KEY_TOTAL_FREED_BYTES = "storage_care_total_freed_bytes"
        private const val KEY_LAST_TRIGGER = "storage_care_last_trigger"
    }
}
