package io.github.unrealhamed.lmonitor

import android.app.AlarmManager
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageInstaller
import android.os.Build
import org.json.JSONObject
import kotlin.math.roundToInt

/** The notifications. Their language is that of Lmonitor on the PC, like the page. */
object Notes {
    private const val ALERT = "alerts"; private const val QUIET = "watch"
    private fun iso(v: Any) = "\u2066$v\u2069"
    fun channels(c: Context) { val m = c.getSystemService(NotificationManager::class.java); val fa = Store(c).fa
        m.createNotificationChannel(NotificationChannel(ALERT, if (fa) "هشدارها" else "Alerts", NotificationManager.IMPORTANCE_HIGH).apply { enableVibration(true); vibrationPattern = longArrayOf(0, 180, 90, 180) })
        m.createNotificationChannel(NotificationChannel(QUIET, if (fa) "وصل بودن به کامپیوتر" else "Connected to the PC", NotificationManager.IMPORTANCE_LOW).apply { setShowBadge(false) }) }
    fun may(c: Context) = c.getSystemService(NotificationManager::class.java).areNotificationsEnabled()
    private fun make(c: Context, ch: String, title: String, text: String) = Notification.Builder(c, ch).setSmallIcon(R.drawable.ic_note).setColor(0xff2DD4A0.toInt()).setContentTitle(title).setContentText(text).setStyle(Notification.BigTextStyle().bigText(text))
        .setContentIntent(PendingIntent.getActivity(c, 0, Intent(c, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT))
    fun watching(c: Context, pc: String): Notification { val fa = Store(c).fa; return make(c, QUIET, if (fa) "به ${iso(pc)} وصل است" else "Connected to ${iso(pc)}", if (fa) "تا اگر چیزی شد خبرت کند. خودش قطع می‌شود." else "To tell you if something happens. It ends by itself.").setOngoing(true).setCategory(Notification.CATEGORY_SERVICE).setVisibility(Notification.VISIBILITY_PUBLIC).build() }
    fun tell(c: Context, id: Int, title: String, text: String) { if (may(c)) c.getSystemService(NotificationManager::class.java).notify(id, make(c, ALERT, title, text).setAutoCancel(true).setShowWhen(true).setCategory(Notification.CATEGORY_REMINDER).build()) }

    /** One event of the PC (native/core/guard.h). The page says the same in words.js. */
    fun event(c: Context, pc: String, e: JSONObject) {
        val fa = Store(c).fa; val a = e.optDouble("a"); val b = e.optDouble("b"); val at = iso(pc); fun n(v: Double) = iso(v.roundToInt())
        val (id, t, s) = when (e.optString("k")) {
            "heat" -> Triple(10 + a.toInt(), if (fa) "${if (a > 0) "کارت گرافیک" else "پردازنده"} به ${n(b)} درجه رسید" else "The ${if (a > 0) "graphics card" else "processor"} is at ${n(b)} °C", if (fa) "ببین جلوی دریچه‌های هوای $at باز باشد." else "Check that the air vents of $at are free.")
            "drop" -> Triple(12, if (fa) "${iso("FPS")} تا ${n(a)} پایین آمد" else "FPS is down to ${n(a)}", if (fa) "چند ثانیه است که روی $at همین‌طور مانده." else "It has stayed there for some seconds on $at.")
            "unplug" -> Triple(13, if (fa) "شارژر $at جدا شد" else "The charger of $at is unplugged", if (fa) "باتری: ${iso("${a.roundToInt()}%")}" else "Battery: ${iso("${a.roundToInt()}%")}")
            "down" -> { val g = iso(if (a >= 10) "${a.roundToInt()} GB" else "%.1f GB".format(java.util.Locale.ROOT, a)); Triple(14, if (fa) "دانلود تمام شد" else "Download finished", if (fa) "دانلود بزرگ روی $at تمام یا متوقف شد (حدود $g)." else "The large download on $at finished or stopped (about $g).") }
            "cool" -> Triple(15, if (fa) "کامپیوتر خنک شد" else "The PC has cooled down", if (fa) "$at از ${n(b)} به ${n(a)} درجه رسید." else "$at went from ${n(b)} to ${n(a)} °C.")
            "batt" -> Triple(16, if (fa) "باتری لپ‌تاپ به ${iso("${a.roundToInt()}%")} رسید" else "The laptop's battery is at ${iso("${a.roundToInt()}%")}", if (fa) "برای عمر بیشتر باتری، می‌توانی $at را از شارژ جدا کنی." else "For a longer battery life you can unplug $at now.")
            "brk" -> Triple(17, if (fa) "${n(a)} ساعت است که بازی می‌کنی" else "You have played for ${n(a)} hours", if (fa) "یک استراحت کوتاه چطور است؟" else "How about a short break?")
            else -> return
        }
        tell(c, id, t, s)
    }
    fun record(c: Context, game: String, low: Any) { val fa = Store(c).fa; tell(c, 18, if (fa) "رکورد تازه در ${iso(game)}!" else "New record in ${iso(game)}!", if (fa) "روان‌ترین جلسه‌ات: ${iso("1% Low $low")}" else "Your smoothest session: ${iso("1% Low $low")}") }
}

/** What Android wakes the app for: the game timer, the answer of its installer, and the first moment of a new version. */
class Rings : BroadcastReceiver() {
    override fun onReceive(c: Context, i: Intent) {
        val s = Store(c); val fa = s.fa; Notes.channels(c)
        when (i.action) {
            TIMER -> { if (s.timer == 0L) return; s.timer = 0; Notes.tell(c, 20, if (fa) "زمان بازی تمام شد" else "Game time is over", if (fa) "تایمری که گذاشته بودی به آخر رسید." else "The timer you set has ended."); Updater.shown?.say("Shell.rang") }
            INSTALL -> Updater.answer(c, i)
            Intent.ACTION_MY_PACKAGE_REPLACED -> { set(c, s); Notes.tell(c, 21, if (fa) "Lmonitor به‌روز شد" else "Lmonitor is up to date", if (fa) "بزن تا دوباره باز شود." else "Tap to open it again.") }
        }
    }
    companion object {
        const val TIMER = "lm.timer"; const val INSTALL = "lm.install"
        /** The timer is an alarm of this phone; it needs no PC and no connection. */
        fun set(c: Context, s: Store) {
            val m = c.getSystemService(AlarmManager::class.java); val p = PendingIntent.getBroadcast(c, 1, Intent(c, Rings::class.java).setAction(TIMER), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT); m.cancel(p); if (s.timer <= 0) return
            if (Build.VERSION.SDK_INT < 31 || m.canScheduleExactAlarms()) m.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, s.timer, p) else m.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, s.timer, p)
        }
    }
}
