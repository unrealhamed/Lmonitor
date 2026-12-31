package io.github.unrealhamed.lmonitor

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import org.json.JSONObject
import java.io.IOException
import java.net.DatagramSocket
import java.net.HttpURLConnection
import java.net.Inet4Address
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.InterfaceAddress
import java.net.NetworkInterface
import java.net.Proxy
import java.net.URL
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicReference
import javax.net.SocketFactory

/** The only door to the network. It opens nothing but http://<private address>:<port>/ on the Wi-Fi (or cable) this phone is on, or on the hotspot it makes itself, never over mobile data and never through a VPN. */
object Lan {
    @Volatile private var kept: Network? = null
    class Refused(val old: Boolean) : IOException("refused")
    class Away : IOException("not on this Wi-Fi")
    class Vpn : IOException("the VPN takes the home network too")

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
    /**
     * This phone's own hotspot (Wi-Fi, USB or Bluetooth): Android does not list it as a network, it is only an address of the phone itself. Left out: everything that belongs to a listed
     * network (Wi-Fi, mobile data, VPN) and every line that leads to one other side only, as mobile data and VPNs do.
     */
    @Suppress("DEPRECATION")
    private fun spots(c: Context): List<InterfaceAddress> {
        val cm = c.getSystemService(ConnectivityManager::class.java); val taken = cm.allNetworks.mapNotNull { cm.getLinkProperties(it)?.interfaceName }.toSet()
        return try { NetworkInterface.getNetworkInterfaces().toList().filter { it.name !in taken && !MOBILE.containsMatchIn(it.name) && it.isUp && !it.isLoopback && !it.isPointToPoint }.flatMap { it.interfaceAddresses }.filter { it.address is Inet4Address && it.networkPrefixLength in 8..30 && home(it.address.hostAddress!!) } } catch (_: Exception) { emptyList() }
    }
    private val MOBILE = Regex("^(rmnet|r_rmnet|ccmni|pdp|ppp|tun|tap|wg|ipsec|v4-|clat|dummy)")
    /** The address this phone would talk from to reach [ip] (nothing is sent for that). */
    private fun from(ip: String): InetAddress? = try { DatagramSocket().use { it.connect(InetSocketAddress(ip, 9)); it.localAddress } } catch (_: Exception) { null }
    /**
     * The way to [ip]: the Wi-Fi itself, or null = the usual way of this phone (always so on its own hotspot, which no app can choose). With a VPN on, Android lets no app choose the Wi-Fi ("not permitted", at once), but most VPNs leave the home
     * network alone. The phone is asked which of its addresses it would talk from (nothing is sent for that): only when that is the one it has on the Wi-Fi, the usual way is taken.
     */
    private fun way(c: Context, ip: String): Network? {
        val n = network(c, ip); if (n == null) {
            val to = number(ip) ?: throw Away(); val own = spots(c).firstOrNull { ((number(it.address.hostAddress!!)!! xor to) ushr (32 - it.networkPrefixLength)) == 0 } ?: throw Away()
            if (from(ip) == own.address) return null; throw Vpn()
        }
        try { DatagramSocket().use { n.bindSocket(it) }; return n } catch (_: IOException) {}
        val from = from(ip); if (from != null && c.getSystemService(ConnectivityManager::class.java).getLinkProperties(n)?.linkAddresses.orEmpty().any { it.address == from }) return null; throw Vpn()
    }
    fun open(c: Context, base: String, path: String): HttpURLConnection {
        val m = Regex("""http://(\d+\.\d+\.\d+\.\d+):(\d{2,5})""").matchEntire(base) ?: throw Away(); val n = way(c, m.groupValues[1]); val u = URL(base + path)
        return ((n?.openConnection(u, Proxy.NO_PROXY) ?: u.openConnection(Proxy.NO_PROXY)) as HttpURLConnection).apply { instanceFollowRedirects = false; useCaches = false; connectTimeout = 4000; readTimeout = 5000 }
    }
    fun post(c: Context, base: String, body: ByteArray, readMs: Int = 5000): ByteArray {
        val h = open(c, base, "/api").apply { requestMethod = "POST"; doOutput = true; readTimeout = readMs; setFixedLengthStreamingMode(body.size); setRequestProperty("Content-Type", "application/octet-stream") }
        h.outputStream.use { it.write(body) }
        if (h.responseCode == 403) throw Refused(h.errorStream?.use { it.readBytes().decodeToString() } == "old")
        if (h.responseCode != 200) throw IOException("HTTP ${h.responseCode}")
        return h.inputStream.use { it.readBytes() }
    }

    /** The PC has a new address (the router gave it another, or it is on another Wi-Fi or on this phone's hotspot now): it is looked for where this phone is, and only the one that knows this phone's key counts. */
    fun find(c: Context, pc: Pc): String? = (listOf(pc.ip) + mine(c)).distinctBy { it.substringBeforeLast('.') }.firstNotNullOfOrNull { try { find(c, pc, it) } catch (_: Away) { null } }
    @Suppress("DEPRECATION")
    private fun mine(c: Context): List<String> {
        val cm = c.getSystemService(ConnectivityManager::class.java)
        return cm.allNetworks.flatMap { cm.getLinkProperties(it)?.linkAddresses.orEmpty().mapNotNull { a -> a.address.hostAddress } }.filter { home(it) && network(c, it) != null } + spots(c).mapNotNull { it.address.hostAddress }
    }
    private fun find(c: Context, pc: Pc, near: String): String? {
        val ip = number(near) ?: return null; val to = way(c, near)?.socketFactory ?: SocketFactory.getDefault(); val got = AtomicReference<String?>(null); val pool = Executors.newFixedThreadPool(32)
        try {
            for (port in listOf(pc.port, 47600).distinct()) for (i in 1..254) pool.execute {
                if (got.get() != null) return@execute; val v = (ip and 0xffffff00.toInt()) or i; val a = "${v ushr 24}.${(v ushr 16) and 255}.${(v ushr 8) and 255}.$i"; val base = "http://$a:$port"
                try { to.createSocket().use { it.connect(InetSocketAddress(a, port), 500) }; Talk(c, pc, base).hello(); got.set(base) } catch (_: Exception) {}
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
