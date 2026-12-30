package io.github.unrealhamed.lmonitor

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.Inet4Address
import java.net.InetSocketAddress
import java.net.Proxy
import java.net.URL
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicReference

/** The only door to the network. It opens nothing but http://<private address>:<port>/ on the Wi-Fi (or cable) this phone is on, never over mobile data and never through a VPN. */
object Lan {
    @Volatile private var kept: Network? = null
    class Refused(val old: Boolean) : IOException("refused")
    class Away : IOException("not on this Wi-Fi")

    fun number(ip: String): Int? { val p = ip.split("."); if (p.size != 4) return null; var v = 0; for (s in p) { val n = s.toIntOrNull() ?: return null; if (n !in 0..255 || s != n.toString()) return null; v = (v shl 8) or n }; return v }
    /** 10.x, 172.16 - 172.31 and 192.168.x: the addresses of home networks. */
    fun home(ip: String): Boolean { val v = number(ip) ?: return false; return v ushr 24 == 10 || v ushr 20 == 0xac1 || v ushr 16 == 0xc0a8 }
    @Suppress("DEPRECATION")
    fun network(c: Context, ip: String): Network? {
        val to = number(ip) ?: return null; if (!home(ip)) return null; val cm = c.getSystemService(ConnectivityManager::class.java)
        val got = cm.allNetworks.firstOrNull { n ->
            val q = cm.getNetworkCapabilities(n); q != null && q.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN) && (q.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) || q.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET)) &&
                cm.getLinkProperties(n)?.linkAddresses.orEmpty().any { a -> a.address is Inet4Address && a.prefixLength in 8..30 && ((number(a.address.hostAddress!!)!! xor to) ushr (32 - a.prefixLength)) == 0 }
        }
        if (got != kept) kept = got; return kept            // the same object each time: its connections are used again, not opened anew every second
    }
    fun open(c: Context, base: String, path: String): HttpURLConnection {
        val m = Regex("""http://(\d+\.\d+\.\d+\.\d+):(\d{2,5})""").matchEntire(base) ?: throw Away(); val n = network(c, m.groupValues[1]) ?: throw Away()
        return (n.openConnection(URL(base + path), Proxy.NO_PROXY) as HttpURLConnection).apply { instanceFollowRedirects = false; useCaches = false; connectTimeout = 4000; readTimeout = 5000 }
    }
    fun post(c: Context, base: String, body: ByteArray, readMs: Int = 5000): ByteArray {
        val h = open(c, base, "/api").apply { requestMethod = "POST"; doOutput = true; readTimeout = readMs; setFixedLengthStreamingMode(body.size); setRequestProperty("Content-Type", "application/octet-stream") }
        h.outputStream.use { it.write(body) }
        if (h.responseCode == 403) throw Refused(h.errorStream?.use { it.readBytes().decodeToString() } == "old")
        if (h.responseCode != 200) throw IOException("HTTP ${h.responseCode}")
        return h.inputStream.use { it.readBytes() }
    }

    /** The PC has a new address (the router gave it another): it is looked for on this Wi-Fi, and only the one that knows this phone's key counts. */
    fun find(c: Context, pc: Pc): String? {
        val ip = number(pc.ip) ?: return null; val net = network(c, pc.ip) ?: return null; val got = AtomicReference<String?>(null); val pool = Executors.newFixedThreadPool(32)
        try {
            for (port in listOf(pc.port, 47600).distinct()) for (i in 1..254) pool.execute {
                if (got.get() != null) return@execute; val v = (ip and 0xffffff00.toInt()) or i; val a = "${v ushr 24}.${(v ushr 16) and 255}.${(v ushr 8) and 255}.$i"; val base = "http://$a:$port"
                try { net.socketFactory.createSocket().use { it.connect(InetSocketAddress(a, port), 500) }; Talk(c, pc, base).hello(); got.set(base) } catch (_: Exception) {}
            }
            pool.shutdown(); pool.awaitTermination(20, TimeUnit.SECONDS)
        } finally { pool.shutdownNow() }
        return got.get()
    }
}

/** The sealed talk of the app itself, while its page is closed (native/core/phone.h; the page has its own in app.js). */
class Talk(private val c: Context, private val pc: Pc, private val base: String = pc.base) {
    private var run = ""; private var n = 0L
    private fun send(o: JSONObject, readMs: Int): JSONObject {
        val b = SecretBox.open(Lan.post(c, base, "D".toByteArray() + pc.id + SecretBox.seal(">$o".toByteArray(), pc.key), readMs), pc.key); if (b == null || b.isEmpty() || b[0] != '<'.code.toByte()) throw IOException("seal"); return JSONObject(String(b, 1, b.size - 1))
    }
    fun hello() { val r = System.nanoTime().toString(16); val a = send(JSONObject().put("c", "hello").put("r", r), 4000); if (a.optString("r") != r) throw IOException("seal"); run = a.getString("s"); n = 0 }
    fun ask(what: String, readMs: Int = 5000, more: JSONObject.() -> Unit = {}): JSONObject {
        repeat(2) { if (run.isEmpty()) hello(); val k = ++n; val a = send(JSONObject().put("c", what).put("s", run).put("n", k).apply(more), readMs); if (a.optBoolean("again")) { run = ""; return@repeat }; if (a.optLong("n") != k || a.optString("s") != run.take(8)) throw IOException("seal"); return a }
        throw IOException("run")
    }
}
