package com.omnienglish.app

import android.Manifest
import android.annotation.SuppressLint
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioManager
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.Build
import android.os.Bundle
import android.view.View
import android.webkit.CookieManager
import android.webkit.JavascriptInterface
import android.webkit.PermissionRequest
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
import androidx.core.content.ContextCompat
import org.json.JSONObject

class MainActivity : AppCompatActivity() {

    private lateinit var webView: WebView
    private lateinit var loadingBar: ProgressBar
    private lateinit var offlineOverlay: LinearLayout
    private lateinit var offlineErrorDetail: TextView
    private lateinit var serverUrlInput: EditText
    private lateinit var fullscreenContainer: FrameLayout
    private lateinit var audioManager: AudioManager

    private var customView: View? = null
    private var customViewCallback: WebChromeClient.CustomViewCallback? = null
    private var pendingWebPermissionRequest: PermissionRequest? = null
    private var mainFrameFailed = false

    @Volatile
    private var backgroundAudioEnabled = false
    private var audioFocusRequest: AudioFocusRequest? = null
    private var hasAudioFocus = false
    private var receiverRegistered = false

    private val micPermissionLauncher =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
            val pending = pendingWebPermissionRequest
            pendingWebPermissionRequest = null
            if (pending != null) {
                if (granted && pending.resources.contains(PermissionRequest.RESOURCE_AUDIO_CAPTURE)) {
                    pending.grant(arrayOf(PermissionRequest.RESOURCE_AUDIO_CAPTURE))
                } else {
                    pending.deny()
                }
            }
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

        audioManager = getSystemService(Context.AUDIO_SERVICE) as AudioManager
        backgroundAudioEnabled = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .getBoolean(KEY_BACKGROUND_AUDIO, false)

        webView = findViewById(R.id.omniWebView)
        loadingBar = findViewById(R.id.loadingBar)
        offlineOverlay = findViewById(R.id.offlineOverlay)
        offlineErrorDetail = findViewById(R.id.offlineErrorDetail)
        serverUrlInput = findViewById(R.id.serverUrlInput)
        fullscreenContainer = findViewById(R.id.fullscreenContainer)

        registerServiceStateReceiver()
        setupCookiePersistence()
        setupWebView()
        setupOfflineControls()
        setupBackNavigation()
        ensureMicrophonePermission()

        if (backgroundAudioEnabled) {
            applyBackgroundAudioState(true)
        }

        loadPortal()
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
            // Clean mobile Chrome UA (no "; wv)" token) so Google & YouTube Premium login stay active
            userAgentString = CHROME_MOBILE_UA
        }

        webView.addJavascriptInterface(OmniAndroidBridge(this), "OmniAndroidBridge")

        webView.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(
                view: WebView?,
                request: WebResourceRequest?
            ): Boolean {
                // Keep app routes, Google OAuth, and YouTube embeds inside WebView
                return false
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
                CookieManager.getInstance().flush()
                if (!mainFrameFailed) {
                    offlineOverlay.visibility = View.GONE
                    webView.visibility = View.VISIBLE
                    notifyWebBackgroundAudioState(backgroundAudioEnabled)
                }
            }

            override fun onReceivedError(
                view: WebView?,
                request: WebResourceRequest?,
                error: WebResourceError?
            ) {
                super.onReceivedError(view, request, error)
                if (request?.isForMainFrame == true) {
                    mainFrameFailed = true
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
                    val wantsAudio = request.resources.contains(PermissionRequest.RESOURCE_AUDIO_CAPTURE)
                    if (!wantsAudio) {
                        request.deny()
                        return@runOnUiThread
                    }
                    if (hasMicrophonePermission()) {
                        request.grant(arrayOf(PermissionRequest.RESOURCE_AUDIO_CAPTURE))
                    } else {
                        pendingWebPermissionRequest?.deny()
                        pendingWebPermissionRequest = request
                        micPermissionLauncher.launch(Manifest.permission.RECORD_AUDIO)
                    }
                }
            }

            override fun onPermissionRequestCanceled(request: PermissionRequest?) {
                if (request != null && request == pendingWebPermissionRequest) {
                    pendingWebPermissionRequest = null
                }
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

    private fun setupOfflineControls() {
        serverUrlInput.setText(getServerUrl())

        findViewById<Button>(R.id.retryButton).setOnClickListener {
            loadPortal()
        }

        findViewById<Button>(R.id.saveUrlButton).setOnClickListener {
            val raw = serverUrlInput.text.toString().trim().trimEnd('/')
            if (raw.startsWith("http://") || raw.startsWith("https://")) {
                saveServerUrl(raw)
                loadPortal()
            } else {
                offlineErrorDetail.text = "URL phải bắt đầu bằng http:// hoặc https://"
            }
        }

        findViewById<Button>(R.id.resetUrlButton).setOnClickListener {
            saveServerUrl(BuildConfig.DEFAULT_SERVER_URL)
            serverUrlInput.setText(BuildConfig.DEFAULT_SERVER_URL)
            loadPortal()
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

    private fun loadPortal() {
        val targetUrl = getServerUrl()
        if (!isNetworkAvailable() && !targetUrl.contains("10.0.2.2") && !targetUrl.contains("127.0.0.1")) {
            showOfflineOverlay("Thiết bị đang ngoại tuyến. Vui lòng bật Wi-Fi hoặc dữ liệu di động.")
            return
        }
        offlineOverlay.visibility = View.GONE
        webView.visibility = View.VISIBLE
        webView.loadUrl(targetUrl)
    }

    private fun showOfflineOverlay(detail: String) {
        runOnUiThread {
            offlineErrorDetail.text = detail
            serverUrlInput.setText(getServerUrl())
            offlineOverlay.visibility = View.VISIBLE
            webView.visibility = View.GONE
        }
    }

    private fun ensureMicrophonePermission() {
        if (!hasMicrophonePermission()) {
            micPermissionLauncher.launch(Manifest.permission.RECORD_AUDIO)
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

    fun isBackgroundAudioEnabled(): Boolean = backgroundAudioEnabled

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

        val result = audioManager.requestAudioFocus(focusReq)
        hasAudioFocus = result == AudioManager.AUDIOFOCUS_REQUEST_GRANTED
        return hasAudioFocus
    }

    private fun abandonAudioFocus() {
        if (!hasAudioFocus) return
        audioFocusRequest?.let { audioManager.abandonAudioFocusRequest(it) }
        hasAudioFocus = false
    }

    private fun pauseWebMediaElements(transient: Boolean) {
        val flag = if (transient) "true" else "false"
        val script = """
            (function(){
                var paused = [];
                document.querySelectorAll('audio,video').forEach(function(el){
                    if (!el.paused) {
                        el.pause();
                        if ($flag) { el.dataset.omniFocusPaused = '1'; }
                        paused.push(el);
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
        val prefs = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        return prefs.getString(KEY_SERVER_URL, BuildConfig.DEFAULT_SERVER_URL)
            ?: BuildConfig.DEFAULT_SERVER_URL
    }

    private fun saveServerUrl(url: String) {
        getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .putString(KEY_SERVER_URL, url)
            .apply()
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
        if (receiverRegistered) {
            unregisterReceiver(bgAudioStoppedReceiver)
            receiverRegistered = false
        }
        stopMediaPlaybackService()
        abandonAudioFocus()
        CookieManager.getInstance().flush()
        webView.destroy()
        super.onDestroy()
    }

    companion object {
        internal const val PREFS_NAME = "omni_english_prefs"
        internal const val KEY_SERVER_URL = "server_url"
        internal const val KEY_BACKGROUND_AUDIO = "background_audio_enabled"
        private const val CHROME_MOBILE_UA =
            "Mozilla/5.0 (Linux; Android 15; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
    }
}

class OmniAndroidBridge(private val activity: MainActivity) {

    @JavascriptInterface
    fun getPlatformInfo(): String {
        return JSONObject().apply {
            put("platform", "android-webview")
            put("appVersion", BuildConfig.VERSION_NAME)
            put("sdkInt", Build.VERSION.SDK_INT)
            put("deviceModel", "${Build.MANUFACTURER} ${Build.MODEL}")
            put("hasMicPermission", activity.hasMicrophonePermission())
            put("thirdPartyCookiesEnabled", true)
            put("backgroundAudioEnabled", activity.isBackgroundAudioEnabled())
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
}
