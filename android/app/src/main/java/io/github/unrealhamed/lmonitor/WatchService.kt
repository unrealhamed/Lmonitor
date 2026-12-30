package io.github.unrealhamed.lmonitor

import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import android.os.PowerManager
import java.io.IOException

/** The app is closed and something is armed (a game, a download, a hot PC, a charging laptop): one question lies at the PC, which answers when something happened or after 50 seconds.
 *  In between nothing runs here, neither processor nor radio. When nothing is left to wait for, the PC says so and the service ends. */
class WatchService : Service() {
    @Volatile private var over = false; private var run: Thread? = null
    override fun onBind(i: Intent?): IBinder? = null
    override fun onStartCommand(i: Intent?, flags: Int, id: Int): Int {
        val s = Store(this); val pc = i?.getStringExtra("k")?.let { s.pc(it) }
        val note = Notes.watching(this, pc?.name ?: "PC"); if (Build.VERSION.SDK_INT >= 29) startForeground(1, note, ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE) else startForeground(1, note)
        if (pc == null) { end(); return START_NOT_STICKY }
        if (run == null) run = Thread({ try { watch(s, pc, i.getLongExtra("e", -1)) } finally { if (!over) end() } }, "watch").apply { start() }
        return START_NOT_STICKY
    }
    private fun end() { stopForeground(STOP_FOREGROUND_REMOVE); stopSelf() }
    override fun onDestroy() { over = true; run?.interrupt(); super.onDestroy() }

    private fun watch(s: Store, pc: Pc, from: Long) {
        val awake = getSystemService(PowerManager::class.java).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "lmonitor:watch").apply { setReferenceCounted(false) }
        val talk = Talk(this, pc); var e = from; var bad = 0; var lost = 0L
        try {
            while (!over) {
                try {
                    val a = talk.ask("watch", 65_000) { put("m", s.want); put("e", e) }; awake.acquire(8_000); bad = 0; e = a.optLong("e", e); val ev = a.getJSONArray("ev"); var ended = false
                    for (k in 0 until ev.length()) { val o = ev.getJSONObject(k); if (o.optString("k") == "end") ended = true else Notes.event(this, pc.name, o) }
                    if (ended) record(talk, awake)
                    if (!a.optBoolean("on")) return
                } catch (_: Lan.Refused) { return } catch (x: Exception) {
                    if (over || x is InterruptedException) return; val now = System.currentTimeMillis(); if (bad++ == 0) lost = now; if (now - lost > 5 * 60_000) return      // the PC is off, or this phone has left the house
                    awake.release(); Thread.sleep(minOf(60_000L, 2_000L shl minOf(bad, 5)))
                }
            }
        } catch (_: InterruptedException) {} finally { awake.release() }
    }
    /** A game has ended: the PC needs some seconds to write the session down. */
    private fun record(talk: Talk, awake: PowerManager.WakeLock) {
        val t0 = System.currentTimeMillis() / 1000
        for (n in 0 until 10) { awake.acquire(10_000); Thread.sleep(4_000); val f = try { talk.ask("last").optJSONObject("file") } catch (_: IOException) { null } ?: continue; if (f.optLong("end") < t0 - 90) continue; if (f.optBoolean("record")) { val g = f.optString("game"); Notes.record(this, f.optJSONObject("names")?.optString(g.lowercase())?.ifEmpty { null } ?: g.removeSuffix(".exe"), f.opt("low") ?: "") }; return }
    }
    companion object {
        fun start(c: Context, k: String, told: Long) { try { c.startForegroundService(Intent(c, WatchService::class.java).putExtra("k", k).putExtra("e", told)) } catch (_: Exception) {} }      // (Android may refuse it: then only the open app tells)
        fun stop(c: Context) { c.stopService(Intent(c, WatchService::class.java)) }
    }
}
