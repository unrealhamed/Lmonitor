package io.github.unrealhamed.lmonitor

import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageInstaller
import android.net.Uri
import android.os.Build
import android.provider.Settings
import org.json.JSONObject
import java.io.File
import java.security.MessageDigest

/** The new version of the app, from the PC, never from the internet. What it must add up to came sealed (command "app"); Android itself checks that it has the same signature. */
object Updater {
    @Volatile var shown: MainActivity? = null
    private fun file(c: Context) = File(c.cacheDir, "update.apk")
    private fun tell(a: MainActivity, state: String, got: Long = 0, all: Long = 0, why: String = "") = a.say("Shell.upd", JSONObject().put("state", state).put("got", got).put("all", all).put("why", why).toString())
    fun get(a: MainActivity, base: String, ver: String, size: Long, sha: String) {
        val f = file(a)
        try {
            val sum = MessageDigest.getInstance("SHA-256"); var n = 0L; var at = 0L; if (size !in 1..80_000_000L) throw IllegalStateException("size"); val h = Lan.open(a, base, "/lmonitor.apk").apply { readTimeout = 15_000 }; if (h.responseCode != 200) throw IllegalStateException("file")
            h.inputStream.use { i -> f.outputStream().use { o -> val b = ByteArray(65536); while (true) { val k = i.read(b); if (k < 0) break; n += k; if (n > size) throw IllegalStateException("sum"); sum.update(b, 0, k); o.write(b, 0, k); val t = System.currentTimeMillis(); if (t - at > 200) { at = t; tell(a, "get", n, size) } } } }
            if (n != size || sum.digest().joinToString("") { "%02x".format(it) } != sha) throw IllegalStateException("sum")
            val p = a.packageManager.getPackageArchiveInfo(f.path, 0); if (p == null || p.packageName != a.packageName || p.versionName != ver) throw IllegalStateException("file")
            tell(a, "get", size, size); install(a)
        } catch (e: Exception) { f.delete(); tell(a, "failed", why = if (e is IllegalStateException) e.message ?: "" else if (e is Lan.Away) "away" else if (e is Lan.Vpn) "vpn" else "net") }
    }
    fun install(a: MainActivity) {
        val f = file(a); if (!f.exists()) { tell(a, "failed", why = "net"); return }
        if (!a.packageManager.canRequestPackageInstalls()) { tell(a, "allow"); return }
        try {
            val m = a.packageManager.packageInstaller; for (s in m.mySessions) m.abandonSession(s.sessionId); val id = m.createSession(PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL).apply { setAppPackageName(a.packageName); setSize(f.length()) })
            m.openSession(id).use { s -> s.openWrite("app", 0, f.length()).use { o -> f.inputStream().use { it.copyTo(o) }; s.fsync(o) }; s.commit(PendingIntent.getBroadcast(a, 2, Intent(a, Rings::class.java).setAction(Rings.INSTALL), PendingIntent.FLAG_UPDATE_CURRENT or (if (Build.VERSION.SDK_INT >= 31) PendingIntent.FLAG_MUTABLE else 0)).intentSender) }
            tell(a, "ask")
        } catch (_: Exception) { tell(a, "failed", why = "install") }
    }
    fun allow(a: MainActivity) = a.startActivity(Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + a.packageName)))
    /** Android's installer: it wants its one tap, or it says how it went. */
    fun answer(c: Context, i: Intent) {
        val a = shown; when (i.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE)) {
            PackageInstaller.STATUS_PENDING_USER_ACTION -> { @Suppress("DEPRECATION") val go = i.getParcelableExtra<Intent>(Intent.EXTRA_INTENT) ?: return; (a ?: return).startActivity(go) }
            PackageInstaller.STATUS_SUCCESS -> {}
            PackageInstaller.STATUS_FAILURE_ABORTED -> last(a, "ready", "")
            else -> last(a, "failed", "install")
        }
    }
    private var kept: Pair<String, String>? = null
    private fun last(a: MainActivity?, state: String, why: String) { if (a == null) kept = state to why else tell(a, state, why = why) }
    fun kept(a: MainActivity) { kept?.let { kept = null; tell(a, it.first, why = it.second) } }      // the answer came while Android's own window was still in front
}
