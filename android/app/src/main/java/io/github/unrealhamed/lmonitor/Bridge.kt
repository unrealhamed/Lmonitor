package io.github.unrealhamed.lmonitor

import android.app.PendingIntent
import android.content.ContentValues
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import android.provider.Settings
import android.util.Base64
import android.webkit.JavascriptInterface
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.Executors

/** What the page may ask of the app (window.LmNative; shell.js). Everything slow runs beside the page and answers by calling it. */
class Bridge(private val a: MainActivity) {
    private val pool = Executors.newFixedThreadPool(4) { r -> Thread(r).apply { isDaemon = true } }
    private val store = Store(a); private val talks = ConcurrentHashMap<String, Talk>(); private val looking = ConcurrentHashMap.newKeySet<String>()
    @Volatile private var now = ""; @Volatile private var armed = false; @Volatile private var told = -1L

    @JavascriptInterface fun info(): String = JSONObject().put("ver", BuildConfig.VERSION_NAME).put("model", Build.MODEL).put("pcs", store.pcs).put("timer", store.timer).put("notes", Notes.may(a)).put("saver", a.saver()).toString()
    @JavascriptInterface fun keep(pcs: String) { store.pcs = JSONArray(pcs) }
    @JavascriptInterface fun post(id: Int, base: String, body: String) = pool.execute {
        try { a.say("Shell.got", id, 200, Base64.encodeToString(Lan.post(a, base, Base64.decode(body, Base64.DEFAULT)), Base64.NO_WRAP)) } catch (e: Lan.Refused) { a.say("Shell.got", id, 403, if (e.old) "old" else "no") } catch (_: Lan.Away) { a.say("Shell.got", id, 0, "away") } catch (_: Lan.Vpn) { a.say("Shell.got", id, 0, "vpn") } catch (_: Exception) { a.say("Shell.got", id, 0, "net") }
    }
    /** For the list of PCs: is it there, and what does it play? */
    @JavascriptInterface fun look(k: String) { if (looking.add(k)) pool.execute { try { seen(k) } finally { looking.remove(k) } } }      // one question at a time for each PC: one that is off answers late, and the page asks again every 3 s
    private fun seen(k: String) { val pc = store.pc(k) ?: return; try { val n = talks.getOrPut(k + pc.base) { Talk(a, pc) }.ask("now", 2500).getJSONObject("now"); a.say("Shell.seen", k, JSONObject().put("game", n.opt("game")).put("fps", n.optJSONObject("fps")?.opt("now")).toString()) } catch (_: Exception) { a.say("Shell.seen", k, null) } }
    @JavascriptInterface fun find(k: String) = pool.execute { val pc = store.pc(k) ?: return@execute; a.say("Shell.found", k, try { Lan.find(a, pc) } catch (_: Exception) { null }) }

    @JavascriptInterface fun scan() = a.scan()
    @JavascriptInterface fun torch(on: Boolean) = a.torch(on)
    @JavascriptInterface fun stopScan() = a.stopScan()
    @JavascriptInterface fun look(light: Boolean, bg: String) = a.look(light, bg)
    @JavascriptInterface fun awake(on: Boolean) = a.awake(on)
    @JavascriptInterface fun dim(on: Boolean) = a.dim(on)

    // what this phone wants to hear while the app is closed; [is]: something is going on that is worth waiting for
    @JavascriptInterface fun want(mask: Int, fa: Boolean) { store.want = mask; store.fa = fa }
    @JavascriptInterface fun armed(k: String, isOn: Boolean, seen: Double) { now = k; armed = isOn; told = seen.toLong() }
    fun away() { if (armed && store.want != 0 && Notes.may(a)) WatchService.start(a, now, told) }
    @JavascriptInterface fun askNotes() = a.askNotes()
    @JavascriptInterface fun openNotes() = a.startActivity(Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, a.packageName))
    @JavascriptInterface fun openApp() = a.startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + a.packageName)))
    @JavascriptInterface fun timer(at: Double) { store.timer = at.toLong(); Rings.set(a, store) }

    @JavascriptInterface fun save(png: String) = pool.execute { a.say("Shell.saved", try { gallery(Base64.decode(png, Base64.DEFAULT)); true } catch (_: Exception) { false }) }
    private fun gallery(b: ByteArray) {
        val v = ContentValues().apply { put(MediaStore.Images.Media.DISPLAY_NAME, "Lmonitor_${System.currentTimeMillis() / 1000}.png"); put(MediaStore.Images.Media.MIME_TYPE, "image/png") }
        if (Build.VERSION.SDK_INT >= 29) v.put(MediaStore.Images.Media.RELATIVE_PATH, Environment.DIRECTORY_PICTURES + "/Lmonitor")
        else { if (a.checkSelfPermission(android.Manifest.permission.WRITE_EXTERNAL_STORAGE) != 0) { a.requestPermissions(arrayOf(android.Manifest.permission.WRITE_EXTERNAL_STORAGE), 7); throw SecurityException() }
            @Suppress("DEPRECATION") val d = File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_PICTURES), "Lmonitor").apply { mkdirs() }; @Suppress("DEPRECATION") v.put(MediaStore.Images.Media.DATA, File(d, v.getAsString(MediaStore.Images.Media.DISPLAY_NAME)).path) }
        val u = a.contentResolver.insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, v)!!; try { a.contentResolver.openOutputStream(u)!!.use { it.write(b) } } catch (e: Exception) { a.contentResolver.delete(u, null, null); throw e }      // never an empty picture
    }

    @JavascriptInterface fun update(base: String, ver: String, size: Double, sha: String) = pool.execute { Updater.get(a, base, ver, size.toLong(), sha) }
    @JavascriptInterface fun install() = pool.execute { Updater.install(a) }
    @JavascriptInterface fun allow() = Updater.allow(a)
    @JavascriptInterface fun browser(base: String) { if (Regex("""http://[\d.]+:\d+""").matches(base)) a.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("$base/app"))) }

    /** Only in the build for the tests: a picture of a QR code in place of what the camera sees. It is read by the same reader. */
    @JavascriptInterface fun proof(png: String) { if (BuildConfig.PROOF) { val b = Base64.decode(png, Base64.DEFAULT); val m = android.graphics.BitmapFactory.decodeByteArray(b, 0, b.size); val y = ByteArray(m.width * m.height) { i -> android.graphics.Color.green(m.getPixel(i % m.width, i / m.width)).toByte() }; Scanner.read(y, m.width, m.height, m.width, false)?.let { a.say("Shell.scanned", it) } } }
}
