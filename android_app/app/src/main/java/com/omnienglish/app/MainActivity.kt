package com.omnienglish.app

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.graphics.Color
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioManager
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.MediaStore
import android.view.View
import android.webkit.CookieManager
import android.webkit.JavascriptInterface
import android.webkit.MimeTypeMap
import android.webkit.PermissionRequest
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.browser.customtabs.CustomTabsIntent
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.swiperefreshlayout.widget.SwipeRefreshLayout
import org.json.JSONObject
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import android.os.Handler
import android.os.Looper
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import android.webkit.RenderProcessGoneDetail
import android.webkit.WebResourceResponse
import java.security.KeyStore
import java.util.Locale
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

class MainActivity : AppCompatActivity() {

    private lateinit var swipeRefreshLayout: SwipeRefreshLayout
    internal lateinit var webView: WebView
    private lateinit var loadingBar: ProgressBar
    private lateinit var offlineOverlay: LinearLayout
    private lateinit var offlineTitle: TextView
    private lateinit var offlineErrorDetail: TextView
    private lateinit var debugServerPanel: LinearLayout
    private lateinit var serverUrlInput: EditText
    private lateinit var zopaBootOverlay: LinearLayout
    private lateinit var zopaBootSubtitle: TextView
    private lateinit var fullscreenContainer: FrameLayout
    private lateinit var audioManager: AudioManager
    internal lateinit var storageCareManager: StorageCareManager
    internal lateinit var zopaUpdateManager: ZopaUpdateManager
    private val otaHealthHandler = Handler(Looper.getMainLooper())
    private val bootRetryHandler = Handler(Looper.getMainLooper())
    private var bootRetryAttempts = 0
    private val otaHealthRunnable = Runnable {
        if (::zopaUpdateManager.isInitialized && zopaUpdateManager.shouldTriggerHealthRollback()) {
            val rolledBack = zopaUpdateManager.rollbackToLastKnownGood("health_watchdog_10s")
            runOnUiThread {
                webView.reload()
                if (!rolledBack) {
                    loadPortal(getServerUrl())
                }
            }
        }
    }

    private var customView: View? = null
    private var customViewCallback: WebChromeClient.CustomViewCallback? = null
    private var pendingWebPermissionRequest: PermissionRequest? = null
    private var filePathCallback: ValueCallback<Array<Uri>>? = null
    private var pendingFileChooserParams: WebChromeClient.FileChooserParams? = null
    private var pendingCameraPhotoUri: Uri? = null
    private var mainFrameFailed = false
    private var pendingTargetUrl: String? = null
    private var debugTapCount = 0

    @Volatile
    private var backgroundAudioEnabled = false
    @Volatile
    private var pendingSyncCount = 0
    private var audioFocusRequest: AudioFocusRequest? = null
    private var hasAudioFocus = false
    private var receiverRegistered = false

    private val hardwarePermissionLauncher =
        registerForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { _ ->
            resolvePendingWebPermissionRequest()
            pendingFileChooserParams?.let { params ->
                pendingFileChooserParams = null
                launchFileChooserInternal(params)
            }
        }

    private val fileChooserLauncher =
        registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
            val callback = filePathCallback
            filePathCallback = null
            if (callback == null) {
                pendingCameraPhotoUri = null
                return@registerForActivityResult
            }

            val uris = extractSelectedFileUris(result.resultCode, result.data)
            pendingCameraPhotoUri = null
            callback.onReceiveValue(uris)
        }

    private val notificationPermissionLauncher =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { _ ->
            // Foreground playback service works regardless; permission only controls notification visibility on API 33+
        }

    private val bgAudioStoppedReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context?, intent: Intent?) {
            if (intent?.action == MediaPlaybackService.ACTION_BG_AUDIO_STOPPED) {
                backgroundAudioEnabled = false
                abandonAudioFocus()
                pauseWebMediaElements(transient = false)
                notifyWebBackgroundAudioState(false)
            }
        }
    }

    private val audioFocusChangeListener = AudioManager.OnAudioFocusChangeListener { focusChange ->
        when (focusChange) {
            AudioManager.AUDIOFOCUS_LOSS -> {
                hasAudioFocus = false
                runOnUiThread { pauseWebMediaElements(transient = false) }
            }
            AudioManager.AUDIOFOCUS_LOSS_TRANSIENT -> {
                runOnUiThread { pauseWebMediaElements(transient = true) }
            }
            AudioManager.AUDIOFOCUS_GAIN -> {
                hasAudioFocus = true
                runOnUiThread { resumeWebMediaAfterTransientLoss() }
            }
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        val rootContainer = findViewById<View>(R.id.rootContainer)
        ViewCompat.setOnApplyWindowInsetsListener(rootContainer) { v, insets ->
            val bars = insets.getInsets(
                WindowInsetsCompat.Type.systemBars() or
                    WindowInsetsCompat.Type.displayCutout() or
                    WindowInsetsCompat.Type.ime()
            )
            v.setPadding(bars.left, bars.top, bars.right, bars.bottom)
            insets
        }
        ViewCompat.requestApplyInsets(rootContainer)

        audioManager = getSystemService(Context.AUDIO_SERVICE) as AudioManager
        storageCareManager = StorageCareManager(applicationContext)
        zopaUpdateManager = ZopaUpdateManager(applicationContext)
        zopaUpdateManager.markBootPendingHealthCheck()
        backgroundAudioEnabled = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .getBoolean(KEY_BACKGROUND_AUDIO, false)
        pendingSyncCount = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .getInt(KEY_PENDING_SYNC_COUNT, 0)

        swipeRefreshLayout = findViewById(R.id.swipeRefreshLayout)
        webView = findViewById(R.id.omniWebView)
        loadingBar = findViewById(R.id.loadingBar)
        offlineOverlay = findViewById(R.id.offlineOverlay)
        offlineTitle = findViewById(R.id.offlineTitle)
        offlineErrorDetail = findViewById(R.id.offlineErrorDetail)
        debugServerPanel = findViewById(R.id.debugServerPanel)
        serverUrlInput = findViewById(R.id.serverUrlInput)
        zopaBootOverlay = findViewById(R.id.zopaBootOverlay)
        zopaBootSubtitle = findViewById(R.id.zopaBootSubtitle)
        fullscreenContainer = findViewById(R.id.fullscreenContainer)

        registerServiceStateReceiver()
        setupCookiePersistence()
        setupSwipeRefresh()
        setupWebView()
        setupOfflineControls()
        setupBackNavigation()
        requestStartupHardwarePermissions()
        storageCareManager.runStartupIdleMaintenance()

        if (backgroundAudioEnabled) {
            applyBackgroundAudioState(true)
        }

        if (BuildConfig.DEBUG) {
            intent?.getStringExtra("debug_server_url")?.trim()
                ?.takeIf { it.startsWith("http://") || it.startsWith("https://") }
                ?.let { saveDebugServerUrl(it) }
        }

        val sharedYoutubeUrl = extractSharedYoutubeUrl(intent)
        val initialUrl = if (sharedYoutubeUrl != null) {
            buildImportYoutubeUrl(sharedYoutubeUrl)
        } else {
            getServerUrl()
        }
        loadPortal(initialUrl)
        otaHealthHandler.postDelayed(otaHealthRunnable, 10_000L)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        if (BuildConfig.DEBUG) {
            intent.getStringExtra("debug_server_url")?.trim()
                ?.takeIf { it.startsWith("http://") || it.startsWith("https://") }
                ?.let { overrideUrl ->
                    saveDebugServerUrl(overrideUrl)
                    loadPortal(overrideUrl)
                    return
                }
        }
        val sharedYoutubeUrl = extractSharedYoutubeUrl(intent) ?: return
        loadPortal(buildImportYoutubeUrl(sharedYoutubeUrl))
    }

    private fun registerServiceStateReceiver() {
        if (receiverRegistered) return
        val filter = IntentFilter(MediaPlaybackService.ACTION_BG_AUDIO_STOPPED)
        ContextCompat.registerReceiver(
            this,
            bgAudioStoppedReceiver,
            filter,
            ContextCompat.RECEIVER_NOT_EXPORTED
        )
        receiverRegistered = true
    }

    private fun setupCookiePersistence() {
        val cookieManager = CookieManager.getInstance()
        cookieManager.setAcceptCookie(true)
        cookieManager.setAcceptThirdPartyCookies(webView, true)
    }

    private fun setupSwipeRefresh() {
        swipeRefreshLayout.setColorSchemeColors(
            Color.parseColor("#6366F1"),
            Color.parseColor("#10B981")
        )
        swipeRefreshLayout.setProgressBackgroundColorSchemeColor(Color.parseColor("#161C2D"))
        swipeRefreshLayout.setOnChildScrollUpCallback { _, _ ->
            webView.scrollY > 0 || customView != null || offlineOverlay.visibility == View.VISIBLE
        }
        swipeRefreshLayout.setOnRefreshListener {
            if (mainFrameFailed || offlineOverlay.visibility == View.VISIBLE) {
                loadPortal(pendingTargetUrl ?: getServerUrl())
            } else {
                webView.reload()
            }
        }
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun setupWebView() {
        // Hardware-accelerated layer for smooth 60fps CSS blur, Canvas waveforms & YouTube video
        webView.setLayerType(View.LAYER_TYPE_HARDWARE, null)

        webView.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            databaseEnabled = true
            mediaPlaybackRequiresUserGesture = false
            allowFileAccess = true
            allowContentAccess = true
            javaScriptCanOpenWindowsAutomatically = true
            setSupportMultipleWindows(false)
            loadWithOverviewMode = true
            useWideViewPort = true
            builtInZoomControls = false
            displayZoomControls = false
            mixedContentMode = WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE
            cacheMode = WebSettings.LOAD_DEFAULT
            @Suppress("DEPRECATION")
            saveFormData = false
            // Clean mobile Chrome UA (no "; wv)" token) so Google & YouTube Premium login stay active
            userAgentString = CHROME_MOBILE_UA
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            webView.importantForAutofill = View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS
        }

        webView.addJavascriptInterface(OmniAndroidBridge(this), "OmniAndroidBridge")

        webView.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(
                view: WebView?,
                request: WebResourceRequest?
            ): Boolean {
                val uri = request?.url ?: return false
                val scheme = uri.scheme?.lowercase(Locale.ROOT) ?: return false
                val host = uri.host?.lowercase(Locale.ROOT) ?: ""
                val path = uri.path?.lowercase(Locale.ROOT) ?: ""
                // Google OAuth MUST open in Chrome Custom Tabs / system browser (disallowed in embedded WebView)
                if (host == "accounts.google.com" || path.startsWith("/api/auth/google/start")) {
                    return try {
                        CustomTabsIntent.Builder().build().launchUrl(this@MainActivity, uri)
                        true
                    } catch (_: Exception) {
                        try {
                            startActivity(Intent(Intent.ACTION_VIEW, uri))
                        } catch (_: Exception) {
                        }
                        true
                    }
                }
                // Keep app routes and YouTube embeds inside WebView
                if (scheme == "http" || scheme == "https" || scheme == "about" || scheme == "blob" || scheme == "data") {
                    return false
                }
                if (scheme == "intent") {
                    return try {
                        val intent = Intent.parseUri(uri.toString(), Intent.URI_INTENT_SCHEME)
                        val fallbackUrl = intent.getStringExtra("browser_fallback_url")
                        if (intent.resolveActivity(packageManager) != null) {
                            startActivity(intent)
                        } else if (!fallbackUrl.isNullOrBlank()) {
                            view?.loadUrl(fallbackUrl)
                        }
                        true
                    } catch (_: Exception) {
                        true
                    }
                }
                return try {
                    startActivity(Intent(Intent.ACTION_VIEW, uri))
                    true
                } catch (_: Exception) {
                    true
                }
            }

            override fun onPageStarted(
                view: WebView?,
                url: String?,
                favicon: android.graphics.Bitmap?
            ) {
                super.onPageStarted(view, url, favicon)
                mainFrameFailed = false
                loadingBar.visibility = View.VISIBLE
            }

            override fun onPageFinished(view: WebView?, url: String?) {
                super.onPageFinished(view, url)
                loadingBar.visibility = View.GONE
                swipeRefreshLayout.isRefreshing = false
                CookieManager.getInstance().flush()
                if (!mainFrameFailed) {
                    offlineOverlay.visibility = View.GONE
                    webView.visibility = View.VISIBLE
                    notifyWebBackgroundAudioState(backgroundAudioEnabled)
                    // Inspect DOM so Render's "Application loading" splash never leaks through mobile shell
                    webView.evaluateJavascript(
                        "(function(){var txt=(document.body&&document.body.innerText)||'';var isRenderBoot=/Application loading|Your service is starting|Warming up/i.test(txt)&&!document.getElementById('root')?.childElementCount;var ready=Boolean(window.__ZOPA_APP_READY__||(document.getElementById('root')&&document.getElementById('root').childElementCount>0));return isRenderBoot?'RENDER_BOOT':(ready?'READY':'WAIT');})()"
                    ) { res ->
                        val cleaned = res?.trim('"') ?: ""
                        if (cleaned == "RENDER_BOOT") {
                            if (bootRetryAttempts < 14) {
                                bootRetryAttempts += 1
                                zopaBootOverlay.visibility = View.VISIBLE
                                zopaBootSubtitle.text = "Đang đánh thức máy chủ học tập (${bootRetryAttempts}/14)..."
                                bootRetryHandler.postDelayed({
                                    if (!isFinishing && !isDestroyed) {
                                        webView.loadUrl(pendingTargetUrl ?: getServerUrl())
                                    }
                                }, 2500L)
                            } else {
                                hideBootOverlay()
                            }
                        } else if (cleaned == "READY") {
                            bootRetryAttempts = 0
                            hideBootOverlay()
                        } else {
                            // Short grace fallback if non-SPA page or delayed mount
                            bootRetryHandler.postDelayed({ hideBootOverlay() }, 1400L)
                        }
                    }
                } else {
                    hideBootOverlay()
                }
            }

            override fun shouldInterceptRequest(
                view: WebView?,
                request: WebResourceRequest?
            ): WebResourceResponse? {
                val uri = request?.url ?: return super.shouldInterceptRequest(view, request)
                if (::zopaUpdateManager.isInitialized && request.method.equals("GET", ignoreCase = true)) {
                    zopaUpdateManager.interceptWebRequest(uri)?.let { return it }
                }
                return super.shouldInterceptRequest(view, request)
            }

            override fun onRenderProcessGone(
                view: WebView?,
                detail: RenderProcessGoneDetail?
            ): Boolean {
                if (::zopaUpdateManager.isInitialized && zopaUpdateManager.shouldTriggerHealthRollback()) {
                    zopaUpdateManager.rollbackToLastKnownGood("webview_render_process_gone")
                }
                return false
            }

            override fun onReceivedError(
                view: WebView?,
                request: WebResourceRequest?,
                error: WebResourceError?
            ) {
                super.onReceivedError(view, request, error)
                val hasOfflineShell = ::zopaUpdateManager.isInitialized &&
                    (zopaUpdateManager.getActiveBundleVersion().isNotEmpty() || zopaUpdateManager.hasBundledLocalShell())
                if (request?.isForMainFrame == true && !hasOfflineShell) {
                    mainFrameFailed = true
                    swipeRefreshLayout.isRefreshing = false
                    showOfflineOverlay(
                        "Không thể kết nối tới ${getServerUrl()} (${error?.description ?: "Network error"})"
                    )
                }
            }
        }

        webView.webChromeClient = object : WebChromeClient() {
            override fun onProgressChanged(view: WebView?, newProgress: Int) {
                loadingBar.progress = newProgress
                loadingBar.visibility = if (newProgress in 1..99) View.VISIBLE else View.GONE
            }

            override fun onPermissionRequest(request: PermissionRequest?) {
                if (request == null) return
                runOnUiThread {
                    if (!isTrustedOrigin(request.origin)) {
                        request.deny()
                        return@runOnUiThread
                    }

                    val requestedResources = request.resources.toSet()
                    val wantsAudio = requestedResources.contains(PermissionRequest.RESOURCE_AUDIO_CAPTURE)
                    val wantsVideo = requestedResources.contains(PermissionRequest.RESOURCE_VIDEO_CAPTURE)
                    if (!wantsAudio && !wantsVideo) {
                        request.deny()
                        return@runOnUiThread
                    }

                    val missingPermissions = mutableListOf<String>()
                    if (wantsAudio && !hasMicrophonePermission()) {
                        missingPermissions.add(Manifest.permission.RECORD_AUDIO)
                    }
                    if (wantsVideo && !hasCameraPermission()) {
                        missingPermissions.add(Manifest.permission.CAMERA)
                    }

                    if (missingPermissions.isEmpty()) {
                        val granted = buildGrantedMediaResources(request)
                        if (granted.isNotEmpty()) {
                            request.grant(granted)
                        } else {
                            request.deny()
                        }
                    } else {
                        pendingWebPermissionRequest?.deny()
                        pendingWebPermissionRequest = request
                        hardwarePermissionLauncher.launch(missingPermissions.toTypedArray())
                    }
                }
            }

            override fun onPermissionRequestCanceled(request: PermissionRequest?) {
                if (request != null && request == pendingWebPermissionRequest) {
                    pendingWebPermissionRequest = null
                }
            }

            override fun onShowFileChooser(
                webView: WebView?,
                filePathCallback: ValueCallback<Array<Uri>>?,
                fileChooserParams: FileChooserParams?
            ): Boolean {
                if (filePathCallback == null) return false

                // Cancel any uncompleted previous chooser so <input type="file"> never deadlocks
                this@MainActivity.filePathCallback?.onReceiveValue(null)
                this@MainActivity.filePathCallback = filePathCallback

                if (fileChooserParams?.isCaptureEnabled == true &&
                    hasCameraHardware() &&
                    !hasCameraPermission()
                ) {
                    pendingFileChooserParams = fileChooserParams
                    hardwarePermissionLauncher.launch(arrayOf(Manifest.permission.CAMERA))
                    return true
                }

                return launchFileChooserInternal(fileChooserParams)
            }

            override fun onShowCustomView(view: View?, callback: CustomViewCallback?) {
                if (customView != null) {
                    callback?.onCustomViewHidden()
                    return
                }
                customView = view
                customViewCallback = callback
                fullscreenContainer.addView(view)
                fullscreenContainer.visibility = View.VISIBLE
                webView.visibility = View.GONE
            }

            override fun onHideCustomView() {
                customView?.let { fullscreenContainer.removeView(it) }
                customView = null
                customViewCallback?.onCustomViewHidden()
                customViewCallback = null
                fullscreenContainer.visibility = View.GONE
                webView.visibility = View.VISIBLE
            }
        }
    }

    private fun resolvePendingWebPermissionRequest() {
        val pending = pendingWebPermissionRequest ?: return
        pendingWebPermissionRequest = null
        val granted = buildGrantedMediaResources(pending)
        if (granted.isNotEmpty()) {
            pending.grant(granted)
        } else {
            pending.deny()
        }
    }

    private fun buildGrantedMediaResources(request: PermissionRequest): Array<String> {
        val granted = mutableListOf<String>()
        for (resource in request.resources) {
            when (resource) {
                PermissionRequest.RESOURCE_AUDIO_CAPTURE -> {
                    if (hasMicrophonePermission()) granted.add(resource)
                }
                PermissionRequest.RESOURCE_VIDEO_CAPTURE -> {
                    if (hasCameraPermission()) granted.add(resource)
                }
            }
        }
        return granted.toTypedArray()
    }

    private fun isTrustedOrigin(origin: Uri?): Boolean {
        if (origin == null) return false
        val originHost = origin.host?.lowercase(Locale.ROOT) ?: return false
        val originScheme = origin.scheme?.lowercase(Locale.ROOT) ?: return false

        if (originScheme == "https" &&
            (originHost == PRODUCTION_HOST || originHost.endsWith(".$PRODUCTION_HOST"))
        ) {
            return true
        }

        val configuredUri = Uri.parse(getServerUrl())
        val configuredHost = configuredUri.host?.lowercase(Locale.ROOT)
        val configuredScheme = configuredUri.scheme?.lowercase(Locale.ROOT)
        return configuredHost != null &&
            originHost == configuredHost &&
            originScheme == configuredScheme
    }

    private fun launchFileChooserInternal(fileChooserParams: WebChromeClient.FileChooserParams?): Boolean {
        val acceptTypes: Array<String> =
            fileChooserParams?.acceptTypes?.filterNotNull()?.toTypedArray() ?: emptyArray()
        val mimeTypes = resolveMimeTypes(acceptTypes)
        val wantsImageOrAny = acceptsImageOrAny(acceptTypes, mimeTypes)

        val cameraIntent = if ((fileChooserParams?.isCaptureEnabled == true || wantsImageOrAny) &&
            hasCameraHardware() &&
            hasCameraPermission()
        ) {
            createCameraCaptureIntent()
        } else {
            null
        }

        if (fileChooserParams?.isCaptureEnabled == true && cameraIntent != null && isImageOnly(acceptTypes)) {
            return try {
                fileChooserLauncher.launch(cameraIntent)
                true
            } catch (_: Exception) {
                pendingCameraPhotoUri = null
                filePathCallback?.onReceiveValue(null)
                filePathCallback = null
                false
            }
        }

        val contentIntent = Intent(Intent.ACTION_GET_CONTENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = if (mimeTypes.size == 1) mimeTypes[0] else "*/*"
            if (mimeTypes.size > 1) {
                putExtra(Intent.EXTRA_MIME_TYPES, mimeTypes)
            }
            if (fileChooserParams?.mode == WebChromeClient.FileChooserParams.MODE_OPEN_MULTIPLE) {
                putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)
            }
        }

        val chooserIntent = Intent.createChooser(
            contentIntent,
            getString(R.string.choose_file_or_camera)
        )
        if (cameraIntent != null) {
            chooserIntent.putExtra(Intent.EXTRA_INITIAL_INTENTS, arrayOf(cameraIntent))
        }

        return try {
            fileChooserLauncher.launch(chooserIntent)
            true
        } catch (_: Exception) {
            pendingCameraPhotoUri = null
            filePathCallback?.onReceiveValue(null)
            filePathCallback = null
            false
        }
    }

    private fun createCameraCaptureIntent(): Intent? {
        val captureIntent = Intent(MediaStore.ACTION_IMAGE_CAPTURE)
        if (captureIntent.resolveActivity(packageManager) == null) {
            return null
        }
        return try {
            val photoDir = File(cacheDir, "camera_captures").apply { mkdirs() }
            val timestamp = SimpleDateFormat("yyyyMMdd_HHmmss", Locale.US).format(Date())
            val photoFile = File(photoDir, "OCR_${timestamp}.jpg")
            val photoUri = FileProvider.getUriForFile(
                this,
                "${packageName}.fileprovider",
                photoFile
            )
            pendingCameraPhotoUri = photoUri
            captureIntent.putExtra(MediaStore.EXTRA_OUTPUT, photoUri)
            captureIntent.addFlags(
                Intent.FLAG_GRANT_WRITE_URI_PERMISSION or Intent.FLAG_GRANT_READ_URI_PERMISSION
            )
            captureIntent
        } catch (_: Exception) {
            pendingCameraPhotoUri = null
            null
        }
    }

    private fun extractSelectedFileUris(resultCode: Int, data: Intent?): Array<Uri>? {
        if (resultCode != Activity.RESULT_OK) return null

        val clipData = data?.clipData
        if (clipData != null && clipData.itemCount > 0) {
            val uris = ArrayList<Uri>(clipData.itemCount)
            for (i in 0 until clipData.itemCount) {
                clipData.getItemAt(i)?.uri?.let { uris.add(it) }
            }
            if (uris.isNotEmpty()) return uris.toTypedArray()
        }

        data?.data?.let { uri ->
            return arrayOf(uri)
        }

        pendingCameraPhotoUri?.let { photoUri ->
            val hasContent = try {
                contentResolver.openAssetFileDescriptor(photoUri, "r")?.use { afd ->
                    afd.length > 0L
                } ?: false
            } catch (_: Exception) {
                false
            }
            if (hasContent) {
                return arrayOf(photoUri)
            }
        }

        return null
    }

    private fun resolveMimeTypes(acceptTypes: Array<String>): Array<String> {
        val resolved = linkedSetOf<String>()
        val mimeMap = MimeTypeMap.getSingleton()

        for (raw in acceptTypes) {
            val parts = raw.split(",")
            for (part in parts) {
                val token = part.trim().lowercase(Locale.ROOT)
                if (token.isEmpty()) continue
                if (token.contains("/")) {
                    resolved.add(token)
                    continue
                }
                val ext = token.removePrefix(".")
                when (ext) {
                    "docx" -> resolved.add("application/vnd.openxmlformats-officedocument.wordprocessingml.document")
                    "doc" -> resolved.add("application/msword")
                    "xlsx" -> resolved.add("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                    "xls" -> resolved.add("application/vnd.ms-excel")
                    "csv" -> {
                        resolved.add("text/csv")
                        resolved.add("text/comma-separated-values")
                        resolved.add("application/csv")
                        resolved.add("text/plain")
                    }
                    "txt" -> resolved.add("text/plain")
                    "pdf" -> resolved.add("application/pdf")
                    "jpg", "jpeg" -> resolved.add("image/jpeg")
                    "png" -> resolved.add("image/png")
                    "webp" -> resolved.add("image/webp")
                    else -> mimeMap.getMimeTypeFromExtension(ext)?.let { resolved.add(it) }
                }
            }
        }

        if (resolved.isEmpty()) {
            resolved.add("*/*")
        }
        return resolved.toTypedArray()
    }

    private fun acceptsImageOrAny(acceptTypes: Array<String>, mimeTypes: Array<String>): Boolean {
        if (acceptTypes.isEmpty() || acceptTypes.all { it.isBlank() }) return true
        return mimeTypes.any { it == "*/*" || it.startsWith("image/") }
    }

    private fun isImageOnly(acceptTypes: Array<String>): Boolean {
        val nonEmpty = acceptTypes.filter { it.isNotBlank() }
        if (nonEmpty.isEmpty()) return false
        return nonEmpty.all { token ->
            val lower = token.trim().lowercase(Locale.ROOT)
            lower.startsWith("image/") || lower in setOf(".jpg", ".jpeg", ".png", ".webp", ".heic")
        }
    }

    private fun setupOfflineControls() {
        debugServerPanel.visibility = if (BuildConfig.DEBUG) View.VISIBLE else View.GONE
        serverUrlInput.setText(getServerUrl())

        offlineTitle.setOnClickListener {
            debugTapCount += 1
            if (debugTapCount >= 5) {
                debugTapCount = 0
                debugServerPanel.visibility =
                    if (debugServerPanel.visibility == View.VISIBLE) View.GONE else View.VISIBLE
            }
        }

        findViewById<Button>(R.id.retryButton).setOnClickListener {
            loadPortal(pendingTargetUrl ?: getServerUrl())
        }

        findViewById<Button>(R.id.saveUrlButton).setOnClickListener {
            val raw = normalizeServerUrlInput(serverUrlInput.text.toString())
            if (raw.startsWith("http://") || raw.startsWith("https://")) {
                saveDebugServerUrl(raw)
                loadPortal(raw)
            } else {
                offlineErrorDetail.text = "URL phải bắt đầu bằng http:// hoặc https://"
            }
        }

        findViewById<Button>(R.id.resetUrlButton).setOnClickListener {
            saveDebugServerUrl(null)
            serverUrlInput.setText(DEFAULT_SERVER_URL)
            loadPortal(DEFAULT_SERVER_URL)
        }
    }

    private fun setupBackNavigation() {
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                when {
                    customView != null -> webView.webChromeClient?.onHideCustomView()
                    webView.canGoBack() -> webView.goBack()
                    else -> {
                        isEnabled = false
                        onBackPressedDispatcher.onBackPressed()
                    }
                }
            }
        })
    }

    private fun loadPortal(targetUrl: String = getServerUrl()) {
        pendingTargetUrl = targetUrl
        val allowDebugOfflineLoopback =
            BuildConfig.DEBUG && (targetUrl.contains("10.0.2.2") || targetUrl.contains("127.0.0.1"))
        val hasOfflineShell = ::zopaUpdateManager.isInitialized &&
            (zopaUpdateManager.getActiveBundleVersion().isNotEmpty() || zopaUpdateManager.hasBundledLocalShell())
        if (!isNetworkAvailable() && !allowDebugOfflineLoopback && !hasOfflineShell) {
            swipeRefreshLayout.isRefreshing = false
            showOfflineOverlay("Thiết bị đang ngoại tuyến. Vui lòng bật Wi-Fi hoặc dữ liệu di động.")
            return
        }
        offlineOverlay.visibility = View.GONE
        webView.visibility = View.VISIBLE
        webView.loadUrl(targetUrl)
    }

    private fun showOfflineOverlay(detail: String) {
        runOnUiThread {
            zopaBootOverlay.visibility = View.GONE
            offlineErrorDetail.text = detail
            serverUrlInput.setText(getServerUrl())
            offlineOverlay.visibility = View.VISIBLE
            webView.visibility = View.GONE
        }
    }

    fun hideBootOverlay() {
        runOnUiThread {
            if (::zopaBootOverlay.isInitialized) {
                zopaBootOverlay.visibility = View.GONE
            }
        }
    }

    private fun extractSharedYoutubeUrl(intent: Intent?): String? {
        if (intent?.action != Intent.ACTION_SEND) return null
        if (intent.type?.startsWith("text/") != true) return null

        val rawText = intent.getStringExtra(Intent.EXTRA_TEXT)
            ?: intent.getStringExtra(Intent.EXTRA_SUBJECT)
            ?: return null

        val match = YOUTUBE_URL_REGEX.find(rawText) ?: return null
        return match.value.trimEnd('.', ',', ';', '!', '?', ')')
    }

    private fun buildImportYoutubeUrl(youtubeUrl: String): String {
        val base = getServerUrl().trimEnd('/')
        return "$base/?import_yt=${Uri.encode(youtubeUrl)}"
    }

    private fun requestStartupHardwarePermissions() {
        val missing = mutableListOf<String>()
        if (!hasMicrophonePermission()) {
            missing.add(Manifest.permission.RECORD_AUDIO)
        }
        if (hasCameraHardware() && !hasCameraPermission()) {
            missing.add(Manifest.permission.CAMERA)
        }
        if (missing.isNotEmpty()) {
            hardwarePermissionLauncher.launch(missing.toTypedArray())
        }
    }

    private fun ensureNotificationPermissionIfNeeded() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            val granted = ContextCompat.checkSelfPermission(
                this,
                Manifest.permission.POST_NOTIFICATIONS
            ) == PackageManager.PERMISSION_GRANTED
            if (!granted) {
                notificationPermissionLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
            }
        }
    }

    fun hasMicrophonePermission(): Boolean {
        return ContextCompat.checkSelfPermission(
            this,
            Manifest.permission.RECORD_AUDIO
        ) == PackageManager.PERMISSION_GRANTED
    }

    fun hasCameraPermission(): Boolean {
        return ContextCompat.checkSelfPermission(
            this,
            Manifest.permission.CAMERA
        ) == PackageManager.PERMISSION_GRANTED
    }

    private fun hasCameraHardware(): Boolean {
        return packageManager.hasSystemFeature(PackageManager.FEATURE_CAMERA_ANY)
    }

    fun isBackgroundAudioEnabled(): Boolean = backgroundAudioEnabled

    fun getPendingSyncCount(): Int = pendingSyncCount

    fun updatePendingSyncCount(count: Int): Int {
        val safeCount = if (count < 0) 0 else count
        pendingSyncCount = safeCount
        getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .putInt(KEY_PENDING_SYNC_COUNT, safeCount)
            .apply()
        return safeCount
    }

    fun getOfflinePackStorageStatusJson(): String {
        val offlineDir = File(filesDir, "zopa_offline_packs")
        var offlineFiles = 0
        var offlineBytes = 0L
        if (offlineDir.exists() && offlineDir.isDirectory) {
            offlineDir.walkTopDown().forEach { f ->
                if (f.isFile) {
                    offlineFiles += 1
                    offlineBytes += f.length()
                }
            }
        }
        val careJson = try {
            JSONObject(storageCareManager.getStorageCareStatusJson())
        } catch (_: Exception) {
            JSONObject()
        }
        return JSONObject().apply {
            put("ok", true)
            put("platform", "android")
            put("pendingSyncCount", pendingSyncCount)
            put("pendingSyncProtected", true)
            put("offlinePacksProtected", true)
            put("offlinePackFiles", offlineFiles)
            put("offlinePackBytes", offlineBytes)
            put("storageCareCapMb", careJson.optInt("capMb", StorageCareManager.DEFAULT_CAP_MB))
            put("isExamOrRecordingActive", careJson.optBoolean("isExamOrRecordingActive", false))
            put("protectedCategories", org.json.JSONArray(listOf("PENDING_SYNC_DATA", "USER_OFFLINE_DOWNLOADS")))
            put("protectedZones", careJson.optJSONArray("protectedZones") ?: org.json.JSONArray(StorageCareManager.PROTECTED_ZONES))
        }.toString()
    }

    fun setBackgroundAudioEnabled(enabled: Boolean) {
        runOnUiThread {
            applyBackgroundAudioState(enabled)
        }
    }

    private fun applyBackgroundAudioState(enabled: Boolean) {
        backgroundAudioEnabled = enabled
        getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .putBoolean(KEY_BACKGROUND_AUDIO, enabled)
            .apply()

        if (enabled) {
            ensureNotificationPermissionIfNeeded()
            requestMediaAudioFocus()
            startMediaPlaybackService()
        } else {
            stopMediaPlaybackService()
            abandonAudioFocus()
        }
        notifyWebBackgroundAudioState(enabled)
    }

    private fun startMediaPlaybackService() {
        val intent = Intent(this, MediaPlaybackService::class.java).apply {
            action = MediaPlaybackService.ACTION_START
        }
        ContextCompat.startForegroundService(this, intent)
    }

    private fun stopMediaPlaybackService() {
        val intent = Intent(this, MediaPlaybackService::class.java).apply {
            action = MediaPlaybackService.ACTION_STOP
        }
        startService(intent)
    }

    fun requestMediaAudioFocus(): Boolean {
        if (hasAudioFocus) return true
        val result = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val attributes = AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_MEDIA)
                .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC)
                .build()

            val focusReq = audioFocusRequest ?: AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN)
                .setAudioAttributes(attributes)
                .setAcceptsDelayedFocusGain(true)
                .setOnAudioFocusChangeListener(audioFocusChangeListener)
                .build()
                .also { audioFocusRequest = it }

            audioManager.requestAudioFocus(focusReq)
        } else {
            @Suppress("DEPRECATION")
            audioManager.requestAudioFocus(
                audioFocusChangeListener,
                AudioManager.STREAM_MUSIC,
                AudioManager.AUDIOFOCUS_GAIN
            )
        }

        hasAudioFocus = result == AudioManager.AUDIOFOCUS_REQUEST_GRANTED
        return hasAudioFocus
    }

    private fun abandonAudioFocus() {
        if (!hasAudioFocus) return
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            audioFocusRequest?.let { audioManager.abandonAudioFocusRequest(it) }
        } else {
            @Suppress("DEPRECATION")
            audioManager.abandonAudioFocus(audioFocusChangeListener)
        }
        hasAudioFocus = false
    }

    private fun pauseWebMediaElements(transient: Boolean) {
        val flag = if (transient) "true" else "false"
        val script = """
            (function(){
                document.querySelectorAll('audio,video').forEach(function(el){
                    if (!el.paused) {
                        el.pause();
                        if ($flag) { el.dataset.omniFocusPaused = '1'; }
                    }
                });
            })();
        """.trimIndent()
        webView.evaluateJavascript(script, null)
    }

    private fun resumeWebMediaAfterTransientLoss() {
        val script = """
            (function(){
                document.querySelectorAll('audio,video').forEach(function(el){
                    if (el.dataset.omniFocusPaused === '1') {
                        delete el.dataset.omniFocusPaused;
                        el.play().catch(function(){});
                    }
                });
            })();
        """.trimIndent()
        webView.evaluateJavascript(script, null)
    }

    private fun notifyWebBackgroundAudioState(enabled: Boolean) {
        val script =
            "window.dispatchEvent(new CustomEvent('omni:backgroundAudioChanged',{detail:{enabled:$enabled}}));"
        webView.evaluateJavascript(script, null)
    }

    fun getServerUrl(): String {
        if (!BuildConfig.DEBUG) return DEFAULT_SERVER_URL
        val prefs = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val overrideUrl = prefs.getString(KEY_DEBUG_SERVER_URL, null)?.let { normalizeServerUrlInput(it) }
        return if (!overrideUrl.isNullOrEmpty() &&
            (overrideUrl.startsWith("https://") || overrideUrl.startsWith("http://"))
        ) {
            overrideUrl
        } else {
            DEFAULT_SERVER_URL
        }
    }

    private fun normalizeServerUrlInput(raw: String): String {
        val trimmed = raw.trim()
        if (trimmed.isEmpty()) return ""
        return trimmed
            .replace(Regex("/next/?$"), "/")
    }

    private fun saveDebugServerUrl(url: String?) {
        val editor = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE).edit()
        if (url.isNullOrBlank()) {
            editor.remove(KEY_DEBUG_SERVER_URL)
        } else {
            editor.putString(KEY_DEBUG_SERVER_URL, normalizeServerUrlInput(url))
        }
        editor.apply()
    }

    private fun isNetworkAvailable(): Boolean {
        val cm = getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        val network = cm.activeNetwork ?: return false
        val caps = cm.getNetworkCapabilities(network) ?: return false
        return caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
    }

    override fun onResume() {
        super.onResume()
        webView.onResume()
        webView.resumeTimers()
        if (backgroundAudioEnabled) {
            requestMediaAudioFocus()
            startMediaPlaybackService()
        }
        if (::zopaUpdateManager.isInitialized) {
            zopaUpdateManager.checkForUpdateAsync(getServerUrl(), manual = false) {
                runOnUiThread {
                    webView.evaluateJavascript(
                        "window.dispatchEvent(new CustomEvent('zopa:ota-native-staged'));",
                        null
                    )
                }
            }
        }
    }

    override fun onPause() {
        super.onPause()
        CookieManager.getInstance().flush()
        if (backgroundAudioEnabled) {
            // Keep WebView active so YouTube Premium, edge-tts & Listening audio continue playing
            requestMediaAudioFocus()
            startMediaPlaybackService()
        } else {
            webView.onPause()
            abandonAudioFocus()
        }
    }

    override fun onStop() {
        super.onStop()
        CookieManager.getInstance().flush()
        if (!backgroundAudioEnabled) {
            stopMediaPlaybackService()
            abandonAudioFocus()
        }
    }

    override fun onDestroy() {
        filePathCallback?.onReceiveValue(null)
        filePathCallback = null
        pendingWebPermissionRequest?.deny()
        pendingWebPermissionRequest = null
        if (receiverRegistered) {
            unregisterReceiver(bgAudioStoppedReceiver)
            receiverRegistered = false
        }
        stopMediaPlaybackService()
        abandonAudioFocus()
        otaHealthHandler.removeCallbacksAndMessages(null)
        bootRetryHandler.removeCallbacksAndMessages(null)
        if (::zopaUpdateManager.isInitialized) {
            zopaUpdateManager.shutdown()
        }
        storageCareManager.shutdown()
        CookieManager.getInstance().flush()
        webView.destroy()
        super.onDestroy()
    }

    companion object {
        const val DEFAULT_SERVER_URL = "https://zopalish.id.vn/"
        private const val PRODUCTION_HOST = "zopalish.id.vn"

        internal const val PREFS_NAME = "omni_english_prefs"
        internal const val KEY_BACKGROUND_AUDIO = "background_audio_enabled"
        internal const val KEY_PENDING_SYNC_COUNT = "pending_sync_count"
        internal const val KEY_AUTH_SESSION_JSON = "persistent_auth_session_json"
        private const val KEY_DEBUG_SERVER_URL = "debug_custom_server_url"

        private const val CHROME_MOBILE_UA =
            "Mozilla/5.0 (Linux; Android 15; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"

        private val YOUTUBE_URL_REGEX = Regex(
            """https?://(?:(?:www|m|music)\.)?(?:youtube\.com/(?:watch\?[^\s]*v=[A-Za-z0-9_-]{6,}[^\s]*|shorts/[A-Za-z0-9_-]{6,}[^\s]*|live/[A-Za-z0-9_-]{6,}[^\s]*|embed/[A-Za-z0-9_-]{6,}[^\s]*)|youtu\.be/[A-Za-z0-9_-]{6,}[^\s]*)""",
            RegexOption.IGNORE_CASE
        )
    }
}

class OmniAndroidBridge(private val activity: MainActivity) {

    @JavascriptInterface
    fun getPlatformInfo(): String {
        return JSONObject().apply {
            put("platform", "android-webview")
            put("appVersion", BuildConfig.VERSION_NAME)
            put("versionCode", BuildConfig.VERSION_CODE)
            put("sdkInt", Build.VERSION.SDK_INT)
            put("deviceModel", "${Build.MANUFACTURER} ${Build.MODEL}")
            put("hasMicPermission", activity.hasMicrophonePermission())
            put("hasCameraPermission", activity.hasCameraPermission())
            put("thirdPartyCookiesEnabled", true)
            put("backgroundAudioEnabled", activity.isBackgroundAudioEnabled())
            put("supportsYoutubeShareIntent", true)
            put("supportsFileChooser", true)
            put("supportsOfflineSyncBridge", true)
            put("pendingSyncCount", activity.getPendingSyncCount())
            put("serverUrl", activity.getServerUrl())
        }.toString()
    }

    @JavascriptInterface
    fun flushCookies(): Boolean {
        CookieManager.getInstance().flush()
        return true
    }

    @JavascriptInterface
    fun getServerUrl(): String {
        return activity.getServerUrl()
    }

    @JavascriptInterface
    fun setBackgroundAudio(enabled: Boolean): Boolean {
        activity.setBackgroundAudioEnabled(enabled)
        return enabled
    }

    @JavascriptInterface
    fun isBackgroundAudioEnabled(): Boolean {
        return activity.isBackgroundAudioEnabled()
    }

    @JavascriptInterface
    fun requestAudioFocus(): Boolean {
        return activity.requestMediaAudioFocus()
    }

    @JavascriptInterface
    fun getStorageCareStatus(): String {
        return activity.storageCareManager.getStorageCareStatusJson()
    }

    @JavascriptInterface
    fun runSafeCleanup(categoriesJson: String?): String {
        return activity.storageCareManager.runSafeCleanupJson(categoriesJson)
    }

    @JavascriptInterface
    fun setActiveExamOrRecordingLock(active: Boolean): Boolean {
        return activity.storageCareManager.setActiveExamOrRecordingLock(active)
    }

    @JavascriptInterface
    fun notifyPendingSyncCount(count: Int): Int {
        return activity.updatePendingSyncCount(count)
    }

    @JavascriptInterface
    fun getOfflinePackStorageStatus(): String {
        return activity.getOfflinePackStorageStatusJson()
    }

    @JavascriptInterface
    fun getOtaStatus(): String {
        return activity.zopaUpdateManager.getStatusJson()
    }

    @JavascriptInterface
    fun checkForOtaUpdate() {
        activity.zopaUpdateManager.checkForUpdateAsync(activity.getServerUrl(), manual = true) {
            activity.runOnUiThread {
                activity.webView.evaluateJavascript(
                    "window.dispatchEvent(new CustomEvent('zopa:ota-native-staged'));",
                    null
                )
            }
        }
    }

    @JavascriptInterface
    fun setOtaPreferences(autoUpdate: Boolean, wifiOnlyLarge: Boolean) {
        activity.zopaUpdateManager.setPreferences(autoUpdate, wifiOnlyLarge)
    }

    @JavascriptInterface
    fun notifyOtaHealthy(version: String) {
        activity.zopaUpdateManager.notifyBundleHealthy(version)
    }

    @JavascriptInterface
    fun setOtaBusyState(busy: Boolean) {
        activity.zopaUpdateManager.isBusyInLearnerFlow = busy
    }

    @JavascriptInterface
    fun onAppReady() {
        activity.hideBootOverlay()
    }

    private fun getOrCreateKeystoreKey(): SecretKey? {
        return try {
            val ks = KeyStore.getInstance("AndroidKeyStore")
            ks.load(null)
            val alias = "zopa_auth_aes_key"
            (ks.getKey(alias, null) as? SecretKey) ?: run {
                val gen = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
                gen.init(
                    KeyGenParameterSpec.Builder(
                        alias,
                        KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT
                    )
                        .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                        .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                        .setKeySize(256)
                        .build()
                )
                gen.generateKey()
            }
        } catch (_: Exception) {
            null
        }
    }

    private fun encryptSessionPayload(plain: String): String {
        val key = getOrCreateKeystoreKey() ?: return ""
        return try {
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.ENCRYPT_MODE, key)
            val iv = cipher.iv
            val cipherBytes = cipher.doFinal(plain.toByteArray(Charsets.UTF_8))
            val combined = ByteArray(1 + iv.size + cipherBytes.size)
            combined[0] = iv.size.toByte()
            System.arraycopy(iv, 0, combined, 1, iv.size)
            System.arraycopy(cipherBytes, 0, combined, 1 + iv.size, cipherBytes.size)
            Base64.encodeToString(combined, Base64.NO_WRAP)
        } catch (_: Exception) {
            ""
        }
    }

    private fun decryptSessionPayload(encoded: String): String {
        if (encoded.isEmpty()) return ""
        val key = getOrCreateKeystoreKey() ?: return ""
        return try {
            val combined = Base64.decode(encoded, Base64.NO_WRAP)
            if (combined.size < 14) return ""
            val ivLen = combined[0].toInt() and 0xFF
            if (combined.size <= 1 + ivLen) return ""
            val iv = combined.copyOfRange(1, 1 + ivLen)
            val cipherBytes = combined.copyOfRange(1 + ivLen, combined.size)
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.DECRYPT_MODE, key, GCMParameterSpec(128, iv))
            String(cipher.doFinal(cipherBytes), Charsets.UTF_8)
        } catch (_: Exception) {
            ""
        }
    }

    @JavascriptInterface
    fun saveAuthSession(sessionJson: String?) {
        val clean = sessionJson?.trim() ?: ""
        val prefs = activity.getSharedPreferences(MainActivity.PREFS_NAME, Context.MODE_PRIVATE)
        if (clean.isEmpty()) {
            prefs.edit()
                .remove("zopa_auth_session_enc_v2")
                .remove(MainActivity.KEY_AUTH_SESSION_JSON)
                .apply()
            CookieManager.getInstance().flush()
            return
        }
        val encrypted = encryptSessionPayload(clean)
        if (encrypted.isNotEmpty()) {
            prefs.edit()
                .putString("zopa_auth_session_enc_v2", encrypted)
                .remove(MainActivity.KEY_AUTH_SESSION_JSON)
                .apply()
        }
        CookieManager.getInstance().flush()
    }

    @JavascriptInterface
    fun loadAuthSession(): String {
        val prefs = activity.getSharedPreferences(MainActivity.PREFS_NAME, Context.MODE_PRIVATE)
        val enc = prefs.getString("zopa_auth_session_enc_v2", "") ?: ""
        var raw = if (enc.isNotEmpty()) decryptSessionPayload(enc) else ""
        if (raw.isEmpty()) {
            // Migrate any legacy plaintext session and erase plaintext entry immediately
            val legacy = prefs.getString(MainActivity.KEY_AUTH_SESSION_JSON, "") ?: ""
            if (legacy.isNotEmpty()) {
                raw = legacy
                saveAuthSession(legacy)
            }
        }
        if (raw.isEmpty()) return ""
        return try {
            val obj = org.json.JSONObject(raw)
            val now = System.currentTimeMillis()
            val lastActive = obj.optLong("lastActiveAt", 0L)
            val fifteenDaysMs = 15L * 24L * 60L * 60L * 1000L
            if (lastActive > 0L && now - lastActive > fifteenDaysMs) {
                clearAuthSession()
                ""
            } else {
                obj.put("lastActiveAt", now)
                val updated = obj.toString()
                saveAuthSession(updated)
                updated
            }
        } catch (_: Exception) {
            ""
        }
    }

    @JavascriptInterface
    fun clearAuthSession() {
        activity.getSharedPreferences(MainActivity.PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .remove("zopa_auth_session_enc_v2")
            .remove(MainActivity.KEY_AUTH_SESSION_JSON)
            .apply()
        CookieManager.getInstance().flush()
    }
}
