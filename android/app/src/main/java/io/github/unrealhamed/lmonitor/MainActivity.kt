package io.github.unrealhamed.lmonitor

import android.annotation.SuppressLint
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.os.Build
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.FrameLayout
import android.widget.TextView
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.contract.ActivityResultContracts
import androidx.camera.view.PreviewView
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import org.json.JSONObject

/** The shell around the page of native/core/phone: it gives the page its files, a door to the PC (Lan) and what a browser may not do. It never loads anything from the network. */
class MainActivity : ComponentActivity() {
    lateinit var web: WebView; private set
    private lateinit var box: FrameLayout
    private lateinit var bridge: Bridge
    private var scanner: Scanner? = null
    private var bars = intArrayOf(0, 0)
    private val camera: androidx.activity.result.ActivityResultLauncher<String> = registerForActivityResult(ActivityResultContracts.RequestPermission()) { ok -> if (ok) scan() else say("Shell.cam", "denied") }
    private val notes: androidx.activity.result.ActivityResultLauncher<String> = registerForActivityResult(ActivityResultContracts.RequestPermission()) { ok -> say("Shell.notes", ok) }

    override fun onCreate(state: Bundle?) {
        super.onCreate(state); WindowCompat.setDecorFitsSystemWindows(window, false)
        if (Build.VERSION.SDK_INT >= 28) window.attributes = window.attributes.apply { layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES }
        if (Build.VERSION.SDK_INT >= 29) window.isNavigationBarContrastEnforced = false
        box = FrameLayout(this).apply { setBackgroundColor(BG) }; setContentView(box); Notes.channels(this)
        // the page needs a WebView of 2023 or newer; an older one is said, not shown broken
        val v = WebView.getCurrentWebViewPackage()?.versionName?.substringBefore('.')?.toIntOrNull() ?: 0
        if (v < 111) { val fa = resources.configuration.locales[0].language == "fa"; box.addView(TextView(this).apply { text = if (fa) "برای Lmonitor باید «Android System WebView» گوشی تازه‌تر باشد. آن را از فروشگاه برنامه‌ی گوشی به‌روز کن و دوباره Lmonitor را باز کن." else "Lmonitor needs a newer “Android System WebView” on this phone. Update it in the phone's app store, then open Lmonitor again."; textSize = 17f; setTextColor(Color.WHITE); gravity = Gravity.CENTER; val p = (28 * resources.displayMetrics.density).toInt(); setPadding(p, p, p, p) }); return }
        makeWeb(); onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) { override fun handleOnBackPressed() { web.evaluateJavascript("window.Shell ? Shell.back() : false") { if (it != "true") moveTaskToBack(true) } } })
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun makeWeb() {
        web = WebView(this); bridge = Bridge(this); WebView.setWebContentsDebuggingEnabled(BuildConfig.PROOF)
        web.settings.apply { javaScriptEnabled = true; domStorageEnabled = true; blockNetworkLoads = true; allowFileAccess = false; allowContentAccess = false; cacheMode = WebSettings.LOAD_NO_CACHE; textZoom = 100; setGeolocationEnabled(false); mediaPlaybackRequiresUserGesture = false }
        web.setBackgroundColor(Color.TRANSPARENT); web.overScrollMode = View.OVER_SCROLL_NEVER; web.isVerticalScrollBarEnabled = false; web.addJavascriptInterface(bridge, "LmNative")
        web.webViewClient = object : WebViewClient() {
            override fun shouldInterceptRequest(v: WebView, r: WebResourceRequest): WebResourceResponse = Page.give(this@MainActivity, r.url)
            override fun shouldOverrideUrlLoading(v: WebView, r: WebResourceRequest) = r.url.host != Page.HOST
            override fun onPageFinished(v: WebView, url: String) = insets()
            override fun onRenderProcessGone(v: WebView, d: android.webkit.RenderProcessGoneDetail): Boolean { box.removeView(web); web.destroy(); makeWeb(); return true }      // Android took its memory: start the page again
        }
        box.addView(web, FrameLayout.LayoutParams(-1, -1))
        ViewCompat.setOnApplyWindowInsetsListener(box) { _, i -> val b = i.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout()); val k = i.getInsets(WindowInsetsCompat.Type.ime()).bottom; bars = intArrayOf(b.top, if (k > 0) 0 else b.bottom); web.setPadding(0, 0, 0, 0); (web.layoutParams as FrameLayout.LayoutParams).let { it.bottomMargin = k; it.leftMargin = b.left; it.rightMargin = b.right }; web.requestLayout(); insets(); WindowInsetsCompat.CONSUMED }
        web.loadUrl("https://${Page.HOST}/")
    }
    private fun insets() { val d = resources.displayMetrics.density; web.evaluateJavascript("(e=>{if(e){e.style.setProperty('--sat','${bars[0] / d}px');e.style.setProperty('--sab','${bars[1] / d}px')}})(document.documentElement)", null) }

    /** Calls a function of the page; the values go as JSON, never as code. */
    fun say(f: String, vararg a: Any?) = runOnUiThread { if (::web.isInitialized) web.evaluateJavascript("window.Shell&&$f(${a.joinToString(",") { q(it) }})", null) }
    private fun q(v: Any?): String = when (v) { null -> "null"; is String -> JSONObject.quote(v).replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"); else -> v.toString() }

    fun saver() = getSystemService(android.os.PowerManager::class.java).isPowerSaveMode
    fun look(light: Boolean, bg: String) = runOnUiThread { WindowInsetsControllerCompat(window, box).apply { isAppearanceLightStatusBars = light; isAppearanceLightNavigationBars = light }; try { box.setBackgroundColor(Color.parseColor(bg)) } catch (_: Exception) {} }
    fun awake(on: Boolean) = runOnUiThread { if (on) window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON) else window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON); WindowInsetsControllerCompat(window, box).apply { systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE; if (on) hide(WindowInsetsCompat.Type.systemBars()) else show(WindowInsetsCompat.Type.systemBars()) } }
    fun dim(on: Boolean) = runOnUiThread { window.attributes = window.attributes.apply { screenBrightness = if (on) 0.04f else WindowManager.LayoutParams.BRIGHTNESS_OVERRIDE_NONE } }
    fun askNotes() = runOnUiThread { if (Build.VERSION.SDK_INT >= 33 && !Notes.may(this)) notes.launch(android.Manifest.permission.POST_NOTIFICATIONS) else say("Shell.notes", Notes.may(this)) }

    fun scan() = runOnUiThread {
        if (scanner != null) return@runOnUiThread
        if (checkSelfPermission(android.Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) { camera.launch(android.Manifest.permission.CAMERA); return@runOnUiThread }
        val p = PreviewView(this).apply { implementationMode = PreviewView.ImplementationMode.COMPATIBLE; scaleType = PreviewView.ScaleType.FILL_CENTER }; box.addView(p, 0, FrameLayout.LayoutParams(-1, -1))
        scanner = Scanner(this, p, { say("Shell.scanned", it) }, { say("Shell.cam", it) })
    }
    fun torch(on: Boolean) = runOnUiThread { scanner?.torch(on) }
    fun stopScan() = runOnUiThread { scanner?.let { it.end(); box.removeView(it.view) }; scanner = null }

    override fun onNewIntent(i: Intent) { super.onNewIntent(i); setIntent(i) }
    override fun onResume() { super.onResume(); Updater.shown = this; if (::web.isInitialized) { web.onResume(); say("Shell.shown", Notes.may(this), saver()); Updater.kept(this) } }
    override fun onPause() { super.onPause(); Updater.shown = null }
    // open: the page asks for itself. Closed: the service asks, and only while something is armed
    override fun onStart() { super.onStart(); WatchService.stop(this) }
    override fun onStop() { super.onStop(); if (::web.isInitialized) { web.onPause(); bridge.away() } }
    override fun onDestroy() { stopScan(); if (::web.isInitialized) web.destroy(); super.onDestroy() }
    companion object { val BG = Color.rgb(11, 13, 17) }
}

/** The files of the page, out of the app itself. */
object Page {
    const val HOST = "app.lmonitor.local"
    private val TYPES = mapOf("html" to "text/html", "js" to "text/javascript", "css" to "text/css", "png" to "image/png")
    fun give(a: Activity, u: android.net.Uri): WebResourceResponse {
        val name = u.path.orEmpty().trimStart('/').ifEmpty { "index.html" }; val type = TYPES[name.substringAfterLast('.')]
        if (u.scheme != "https" || u.host != HOST || type == null || '/' in name) return WebResourceResponse("text/plain", "utf-8", 404, "Not Found", null, ByteArray(0).inputStream())
        var b = try { a.assets.open(name).use { it.readBytes() } } catch (_: Exception) { return WebResourceResponse("text/plain", "utf-8", 404, "Not Found", null, ByteArray(0).inputStream()) }
        if (name == "index.html") b = b.decodeToString().replace("</head>", "<link rel=\"stylesheet\" href=\"/shell.css\">\n</head>").replace("<script src=\"/more.js\">", "<script src=\"/shell.js\"></script>\n<script src=\"/more.js\">").replace(Regex("<link rel=\"(manifest|apple-touch-icon)\"[^>]*>"), "").encodeToByteArray()
        if (name.endsWith(".css")) b = b.decodeToString().replace("env(safe-area-inset-top)", "var(--sat,0px)").replace("env(safe-area-inset-bottom)", "var(--sab,0px)").encodeToByteArray()      // Android tells the app, not the page, where the bars are
        return WebResourceResponse(type, if (type == "image/png") null else "utf-8", 200, "OK", mapOf("Content-Security-Policy" to "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; connect-src 'none'; frame-src 'none'; object-src 'none'"), b.inputStream())
    }
}
