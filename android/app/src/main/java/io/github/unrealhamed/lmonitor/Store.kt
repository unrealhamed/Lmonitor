package io.github.unrealhamed.lmonitor

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject

/** One paired PC. k: the id (8 bytes) and the key (32 bytes) it gave this phone, in hex. */
class Pc(val o: JSONObject) {
    val k: String = o.getString("k"); val ip: String = o.getString("ip"); val port: Int = o.getInt("port"); val name: String get() = o.optString("name").ifEmpty { o.optString("pc", "PC") }
    val base get() = "http://$ip:$port"; val id get() = hex(k.substring(0, 16)); val key get() = hex(k.substring(16))
    private fun hex(s: String) = ByteArray(s.length / 2) { s.substring(2 * it, 2 * it + 2).toInt(16).toByte() }
}

/** What the app keeps, in its own folder, never in a backup: the PCs, what this phone wants to hear, the timer. */
class Store(c: Context) {
    private val p = c.getSharedPreferences("lmonitor", Context.MODE_PRIVATE)
    var pcs: JSONArray
        get() = try { JSONArray(p.getString("pcs", "[]")) } catch (_: Exception) { JSONArray() }
        set(v) = p.edit().putString("pcs", v.toString()).apply()
    fun pc(k: String): Pc? = (0 until pcs.length()).map { pcs.getJSONObject(it) }.firstOrNull { it.optString("k") == k }?.let { Pc(it) }
    var want: Int get() = p.getInt("want", 0); set(v) = p.edit().putInt("want", v).apply()
    var fa: Boolean get() = p.getBoolean("fa", false); set(v) = p.edit().putBoolean("fa", v).apply()
    var timer: Long get() = p.getLong("timer", 0); set(v) = p.edit().putLong("timer", v).apply()
}
