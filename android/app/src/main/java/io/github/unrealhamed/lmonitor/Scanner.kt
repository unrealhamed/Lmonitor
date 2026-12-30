package io.github.unrealhamed.lmonitor

import android.util.Size
import androidx.activity.ComponentActivity
import androidx.camera.core.Camera
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.Preview
import androidx.camera.core.resolutionselector.ResolutionSelector
import androidx.camera.core.resolutionselector.ResolutionStrategy
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import com.google.zxing.BinaryBitmap
import com.google.zxing.DecodeHintType
import com.google.zxing.PlanarYUVLuminanceSource
import com.google.zxing.common.HybridBinarizer
import com.google.zxing.qrcode.QRCodeReader
import java.util.concurrent.Executors

/** The camera behind the page while "Scan" is open; nothing it sees leaves the phone or is kept. */
class Scanner(private val a: ComponentActivity, val view: PreviewView, private val got: (String) -> Unit, private val state: (String) -> Unit) {
    private val work = Executors.newSingleThreadExecutor(); private var camera: Camera? = null; private var from: ProcessCameraProvider? = null; @Volatile private var over = false; private var last = ""; private var at = 0L
    init {
        val f = ProcessCameraProvider.getInstance(a)
        f.addListener({
            if (over) return@addListener
            try {
                val p = f.get().also { from = it }; val see = Preview.Builder().build().also { it.surfaceProvider = view.surfaceProvider }; var turn = false
                val look = ImageAnalysis.Builder().setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST).setResolutionSelector(ResolutionSelector.Builder().setResolutionStrategy(ResolutionStrategy(Size(1280, 720), ResolutionStrategy.FALLBACK_RULE_CLOSEST_LOWER_THEN_HIGHER)).build()).build()
                look.setAnalyzer(work) { i -> i.use {
                    val q = it.planes[0]; val b = ByteArray(q.buffer.remaining()); q.buffer.get(b); turn = !turn
                    val t = read(b, it.width, it.height, q.rowStride, turn); val now = System.currentTimeMillis(); if (t != null && !over && (t != last || now - at > 2500)) { last = t; at = now; got(t) }
                    Thread.sleep(60)                 // about ten looks a second are enough
                } }
                val which = if (p.hasCamera(CameraSelector.DEFAULT_BACK_CAMERA)) CameraSelector.DEFAULT_BACK_CAMERA else CameraSelector.DEFAULT_FRONT_CAMERA
                camera = p.bindToLifecycle(a, which, see, look); state(if (camera!!.cameraInfo.hasFlashUnit()) "torch" else "on")
            } catch (_: Exception) { state("none") }
        }, a.mainExecutor)
    }
    fun torch(on: Boolean) { camera?.cameraControl?.enableTorch(on) }
    fun end() { over = true; from?.unbindAll(); work.shutdown() }
    companion object {
        /** The text of a QR code in a grey picture. [other]: light on dark, as some screens show it. */
        fun read(y: ByteArray, w: Int, h: Int, stride: Int, other: Boolean): String? = try { val s = PlanarYUVLuminanceSource(y, stride, h, 0, 0, w, h, false); QRCodeReader().decode(BinaryBitmap(HybridBinarizer(if (other) s.invert() else s)), mapOf(DecodeHintType.TRY_HARDER to true)).text } catch (_: Exception) { null }
    }
}
