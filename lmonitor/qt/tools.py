"""QML <-> engine glue for the tool pages (Diagnostics, Optimizer, Storage,
Reports, Sessions).

The engine classes do the work in their own worker threads and expose
.busy / .version; this object only starts them, polls those counters while a
tool page is open and hands finished plain dictionaries to QML. Nothing is
polled while no tool page is open.
"""
import os
import re
import threading
import time

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from lmonitor import core
from lmonitor.engine import Logger, WinApi

PAGES = ("diag", "opt", "storage", "reports", "sessions", "cooling")


class Tools(QObject):
    WAIT_S = 0.08                       # at most this long an opening page waits for data that takes a few ms
    EVERY_MS, SOON_MS = 600, 100        # how often an open page looks; SOON: a switch of the Optimizer was pressed
    diagChanged = Signal()
    optChanged = Signal()
    storageChanged = Signal()
    reportsChanged = Signal()
    sessionsChanged = Signal()
    sessionAsked = Signal()            # sessionWanted while the Sessions page may already be open (the menu beside the clock)

    def __init__(self, backend, bridge, parent=None):
        super().__init__(parent)
        self._b, self._bridge = backend, bridge
        self._page = ""
        self._state = {p: {} for p in PAGES}
        self._sig = {}
        self._timer = QTimer(self)
        self._timer.setInterval(self.EVERY_MS)
        self._timer.timeout.connect(self._poll)
        QTimer.singleShot(5000 if core.BACK else 2000, self, self._warm)      # after the opening: the first visit to Sessions finds its list ready

    _warm_due = False

    def _warm(self):
        if self.paused:                         # started with Windows, only the tray: worked out when the window opens
            self._warm_due = True
            return
        if core.WINDOW and getattr(self._b.sessions, "live", None):      # 1.45.0: a game runs beside the window: nothing is worked out ahead (the page itself still asks)
            QTimer.singleShot(5000, self, self._warm)
            return
        try:
            self._b.smart_warm()
        except Exception:
            Logger.error("qt tools warm")
            return
        self._fill()

    def _fill(self):
        """The list is there before the first visit: once the sessions are worked out (Main.qml builds the page itself ahead)."""
        if getattr(self._b, "_smart_busy", False):
            QTimer.singleShot(250, self, self._fill)
            return
        if self._page == "sessions" or self._sess_told is not None:
            return
        try:
            sig = self._signature("sessions")
            self._state["sessions"] = self._b.tools_sessions()
            self._sig["sessions"] = self._sess_told = sig
            self.sessionsChanged.emit()
        except Exception:
            Logger.error("qt tools fill")

    # ---- state the pages read
    def _get(self, name):
        return self._state[name]

    @Property("QVariantMap", notify=diagChanged)
    def diag(self):
        return self._get("diag")

    @Property("QVariantMap", notify=optChanged)
    def opt(self):
        return self._get("opt")

    @Property("QVariantMap", notify=storageChanged)
    def storage(self):
        return self._get("storage")

    @Property("QVariantMap", notify=reportsChanged)
    def reports(self):
        return self._get("reports")

    @Property("QVariantMap", notify=sessionsChanged)
    def sessions(self):
        return self._get("sessions")

    coolingChanged = Signal()

    @Property("QVariantMap", notify=coolingChanged)
    def cooling(self):
        return self._get("cooling")

    # Apart from the state above, which changes with every reading of a running test (1.44.0).
    coolingSavedChanged = Signal()
    coolingPreChanged = Signal()
    _cool_saved, _cool_pre, _cool_pre_v = [], {}, None

    @Property("QVariantList", notify=coolingSavedChanged)
    def coolingSaved(self):
        """The saved tests, the newest first."""
        return self._cool_saved

    @Property("QVariantMap", notify=coolingPreChanged)
    def coolingPre(self):
        """Is the PC ready for a fair test? (Precheck.state)"""
        return self._cool_pre

    def _poll_pre(self):
        p = self._b.precheck
        if p.version != self._cool_pre_v:
            self._cool_pre_v, pre = p.version, p.state()
            if pre != self._cool_pre:
                self._cool_pre = pre
                self.coolingPreChanged.emit()

    def _split_cooling(self, new):
        """What the page gets apart leaves the state; the list is told only when it changed."""
        saved = new.pop("saved", [])
        if saved != self._cool_saved:
            self._cool_saved = saved
            self.coolingSavedChanged.emit()

    # ---- the 5-minute cooling test (1.41.0)
    @Slot(str, str)
    @Slot(str, str, bool)
    @Slot(str, str, bool, "QVariantList")
    def coolingStart(self, name, kind, endless=False, tags=()):
        """kind: cpu / gpu / both (what is loaded); endless: until the person stops it (1.41.1)."""
        self._b.cooling_start(name, kind, endless, [str(t) for t in tags])
        self._bridge.wakeSampler()
        self._bump("cooling")

    @Slot()
    def coolingStop(self):
        # the loads may need two seconds to end: not on the window's thread; the page follows with its next poll
        threading.Thread(target=self._b.cooling_test.stop, args=("user",), name="cooling test stop", daemon=True).start()
        self._bump("cooling")

    @Slot("QVariantList")
    def coolingDeleteMany(self, whens):
        """Several saved tests at once (Select mode, like Sessions)."""
        try:
            self._b.cooling_test.delete([float(w) for w in whens])
        except Exception:
            Logger.error("qt cooling delete")
        self._bump("cooling")

    _cool_shown = None              # the last result that was on the page

    @Slot(result=bool)
    def coolingUnseen(self):
        """Has the test that ended last not been on the page yet? (asked once: from then on it has)"""
        res, was = self._b.cooling_test.result, self._cool_shown
        self._cool_shown = res
        return res is not None and res is not was

    @Slot("QVariantList", result="QVariantMap")
    def coolingCompare(self, whens):
        """Two to four saved tests."""
        try:
            return self._b.cooling_compare(*[float(w) for w in whens])
        except Exception:
            Logger.error("qt cooling compare")
            return {}

    @Slot(float, result="QVariantMap")
    def coolingOpen(self, when):
        """A saved test, to look at it again."""
        try:
            return self._b.cooling_saved(when)
        except Exception:
            Logger.error("qt cooling open")
            return {}

    @Slot(float, str)
    def coolingTag(self, when, tag):
        self._b.cooling_test.tag(when, tag)
        self._bump("cooling")

    @Slot(float, float, str)
    def coolingMark(self, when, at, name):
        """A mark at `at` seconds (1.44.0). when: the saved test, 0 = the running or just finished one."""
        self._b.cooling_test.mark_add(when, at, name)
        self._bump("cooling")

    @Slot(float, float, str)
    def coolingMarkName(self, when, at, name):
        """when: the saved test, 0 = the running or just finished one."""
        self._b.cooling_test.mark_edit(when, at, name)
        self._bump("cooling")

    @Slot(float, float)
    def coolingMarkRemove(self, when, at):
        self._b.cooling_test.mark_edit(when, at)
        self._bump("cooling")

    @Slot(bool)
    def coolingRemind(self, on):
        self._b.set_setting("cool_remind", bool(on))
        if on:                                  # three months from now, not at once
            self._b.set_setting("cool_reminded", int(time.time()))
        self._bridge.settingsTouched()          # (that writes it to the file)
        self._bump("cooling")

    @Slot(float, bool, result="QVariantMap")
    def coolingCard(self, when, hide_pc):
        try:
            return self._b.cooling_card(when, hide_pc)
        except Exception:
            Logger.error("qt cooling card")
            return {}

    # ---- which page is open
    @Slot(str)
    def setPage(self, name):
        self._page = name if name in PAGES else ""
        self._b.cooling_open = self._page == "cooling"          # its pre-check reads only then
        if not self._page:
            self._timer.stop()
            return
        b = self._b
        try:
            if name == "opt":                                  # 1.41.1: read again each time the page opens
                if not b.optimizer.busy:
                    b.optimizer.run(b.optimizer.refresh)
                end = time.monotonic() + self.WAIT_S           # it takes a few ms: the page opens with it, not 0.6 s before it
                while b.optimizer.busy and not b.optimizer.refreshed and time.monotonic() < end:
                    time.sleep(0.002)
            elif name == "storage" and not b.storage.scanned and not b.storage.busy:
                b.storage.run(b.storage.scan_caches)
            elif name == "reports" and b.reports.report is None and not b.reports.busy:
                b.reports.run(b.reports.build)
        except Exception:
            Logger.error("qt tools open")
        self._sig.pop(name, None)
        self._poll(True)                    # once also while nobody looks: an opened page never stands there empty
        if not self.paused:
            self._timer.start()

    @Slot(str)
    def ahead(self, name):
        """The pointer rests on the Tools group or a page's name: what takes long is read now (1.46.0). Not beside a game or a cooling test."""
        b = self._b
        try:
            if name == "storage" and not b.storage.scanned and not b.storage.busy and not b.in_game() and b.cooling_test.state != "running":
                b.storage.run(b.storage.scan_caches)
            elif name == "opt" and not b.optimizer.refreshed and not b.optimizer.busy:
                b.optimizer.run(b.optimizer.refresh)
        except Exception:
            Logger.error("qt tools ahead")

    def _signature(self, name):
        b = self._b
        if name == "diag":
            r = b.scanner
            return (r.running, r.progress, r.version)
        if name == "opt":
            return (b.optimizer.busy, b.optimizer.version, id(b.optimizer.last))
        if name == "storage":
            s = b.storage
            return (s.busy, s.progress, s.version, id(s.last))
        if name == "reports":
            return (b.reports.busy, b.reports.version, id(b.reports.last),
                    b.scanner.running, b.scanner.progress, b.scanner.version, b.slowdown.version)
        if name == "cooling":
            ct = b.cooling_test
            return (ct.state, ct.phase, len(ct.rows) + len(ct.cool), id(ct.result), self._cool_gen,
                    b.telemetry.snap.get("c_temp") is not None, b.telemetry.snap.get("g_temp") is not None)
        text, rec = b.sessions.status()
        if (self._state.get("sessions") or {}).get("items"):
            # the status text (its clock ticks every second) is shown only while the list is empty:
            # with sessions in the list, a ticking clock must not rebuild the list (and the open
            # report) every second while a game is recorded - 200 sessions = ~20 ms on the UI thread
            text = re.sub(r"\d", "", text)
        return (b.sessions.version, text, rec, b.fps_notice(), self._sess_gen, getattr(b, "smart_gen", 0), b.watch.gen)

    # ---- which session is open (until the app closes): the page is built again at every visit
    _sess_told = None               # the signature the page was told last
    _sess_open = None               # (its id, the newest id then)
    _sess_want = -1                 # asked for by another page (a column in PC check)

    @Slot(int)
    def sessionWanted(self, sid):
        self._sess_want = sid

    @Slot(int, int)
    def sessionOpened(self, sid, newest):
        self._sess_open = (sid, newest)

    @Slot("QVariantList", result=int)
    def sessionStart(self, ids):
        """The session the page starts with: the one that was open, unless a newer one came since or it was deleted."""
        ids = [int(i) for i in ids]
        if not ids:
            return -1
        want, self._sess_want = self._sess_want, -1
        if want in ids:
            return want
        sid, newest = self._sess_open or (-1, -1)
        return sid if sid in ids and newest == ids[0] else ids[0]

    _sess_gen = 0
    _cool_gen = 0

    paused = False                  # the window is hidden / minimized / behind a full-screen game

    def pause(self, paused):
        """Nobody sees the window: no polling (the page catches up when it is seen again)."""
        paused = bool(paused)
        if paused == self.paused:
            return
        self.paused = paused
        if not paused and self._warm_due:
            self._warm_due = False
            self._warm()
        if paused:
            self._timer.stop()
        elif self._page:
            self._sig.pop(self._page, None)
            self._poll()
            self._timer.start()

    def _poll(self, now=False):
        name = self._page
        if not name or (self.paused and not now):
            return
        try:
            if name == "cooling":
                self._poll_pre()
            # a change of the Optimizer takes a few ms: its switches must not stand grey until the next slow look
            soon = name == "opt" and self._b.optimizer.busy or name == "storage" and self._b.storage.job == "scan_caches"
            every = self.SOON_MS if soon and not now else 2 * self.SOON_MS if soon and name == "storage" else self.EVERY_MS      # (now: a page opens - not in the middle of its coming in)
            if self._timer.interval() != every:
                self._timer.setInterval(every)
            sig = self._signature(name)
            if self._sig.get(name) == sig:
                return
            self._sig[name] = sig
            new = getattr(self._b, "tools_" + name if name != "opt" else "tools_opt")()
            if name == "sessions" and sig == self._sess_told and new == self._state[name]:
                return                              # the page is still there and shows this already
            if name == "cooling":
                self._split_cooling(new)
            self._state[name] = new
            if name == "sessions":
                self._sess_told = sig
            getattr(self, name + "Changed").emit()
            if name == "reports":                   # the PC check page also lists the scan's findings
                self._state["diag"] = self._b.tools_diag()
                self.diagChanged.emit()
        except Exception:
            Logger.error("qt tools poll " + name)

    def _bump(self, name=None):
        if name == "cooling":
            Tools._cool_gen += 1
        self._sig.pop(name or self._page, None)
        self._poll()

    # ---- Diagnostics

    @Slot(str)
    def diagOpen(self, target):
        """Open a Windows settings page for an issue (fixed kinds of target only)."""
        WinApi.open_target(target)

    # ---- Optimizer (every action asks first in the page; here it just runs)
    @Slot()
    def optRefresh(self):
        o = self._b.optimizer
        o.run(o.refresh)
        self._bump("opt")

    @Slot(str, bool)
    def optStartup(self, key, enable):
        o = self._b.optimizer
        o.run(o.set_startup, key, enable)
        self._bump("opt")

    @Slot(str)
    def optPower(self, guid):
        o = self._b.optimizer
        o.run(o.set_power, guid)
        self._bump("opt")

    @Slot(str, bool)
    def optSettingTo(self, sid, on):
        """The switch of a Windows game setting: the feature on or off (both can be undone)."""
        from lmonitor.engine import GameSettings
        good = (not on) if GameSettings.ITEMS[sid].get("good_is_off") else bool(on)
        o = self._b.optimizer
        o.run(o.set_setting, sid, "", good)
        self._bump("opt")

    @Slot(str)
    def optPreset(self, name):
        o = self._b.optimizer
        o.run(o.apply_preset, name)
        self._bump("opt")

    @Slot(int)
    def optUndo(self, cid):
        o = self._b.optimizer
        o.run(o.revert, cid)
        self._bump("opt")

    @Slot()
    def optDismiss(self):
        self._b.optimizer.last = None
        self._bump("opt")

    # ---- Storage
    @Slot()
    def storScanCaches(self):
        s = self._b.storage
        s.run(s.scan_caches)
        self._bump("storage")

    @Slot()
    def storScanFolders(self):
        s = self._b.storage
        s.run(s.scan_folders)
        self._bump("storage")

    @Slot()
    def storScanLarge(self):
        s = self._b.storage
        s.run(s.scan_large)
        self._bump("storage")

    @Slot("QVariantList")
    def storClean(self, ids):
        s = self._b.storage
        s.run(s.clean_many, [str(i) for i in ids])
        self._bump("storage")

    @Slot(str)
    def storRecycle(self, path):
        s = self._b.storage
        s.run(s.recycle, path)
        self._bump("storage")

    @Slot(str)
    def storShow(self, path):
        self._b.storage.show(path)
        self._bump("storage")

    @Slot()
    def storDismiss(self):
        self._b.storage.last = None
        self._bump("storage")

    # ---- Reports / PC check
    @Slot()
    def pcCheck(self):
        """The one check of the PC check page (reads only): first what slows the PC down right now - before the scan, so
        the scan's own work is not in it - then the full scan, then the report from it."""
        b = self._b

        def wait(busy, most):
            t0 = time.time()
            time.sleep(0.3)
            while busy() and time.time() - t0 < most:
                time.sleep(0.3)

        def work():
            try:
                wait(lambda: b.slowdown.busy, 60)
                b.scanner.start()
                wait(lambda: b.scanner.running, 180)
                b.reports.build()
            finally:
                b.reports.checking = False
        b.reports.checking = b.reports.checking or not b.reports.busy       # (before it starts: it sets it back itself)
        if b.reports.run(work):
            b.slowdown_start()
        self._bump("reports")

    @Slot(str)
    def repSave(self, kind):
        r = self._b.reports
        r.run(r.save, kind)
        self._bump("reports")

    @Slot()
    def repOpen(self):
        self._b.reports.open_folder()

    @Slot()
    def repDismiss(self):
        self._b.reports.last = None
        self._bump("reports")

    # ---- Sessions
    @Slot(int, result="QVariantMap")
    def sessionReport(self, sid):
        try:
            return self._b.session_report(sid)
        except Exception:
            Logger.error("qt session report")
            return {}

    # ---- the share card (1.41.0): drawn by the window, saved / copied here; nothing is uploaded
    @Slot(int, bool, result="QVariantMap")
    def shareCard(self, sid, hide_pc):
        try:
            return self._b.share_card(sid, hide_pc)
        except Exception:
            Logger.error("qt share card")
            return {}

    @Slot(str, str, result=str)
    def shareImagePath(self, game, kind):
        """Pictures\\Lmonitor\\<game> <kind> <date>.png (kind: story / wide)."""
        p = self.sessionImagePath(game)
        return p[:-4] + " " + (kind or "card") + ".png"

    @Slot(str, result=bool)
    def copyImage(self, path):
        """Put a saved picture on the clipboard (to paste it into a chat or a post)."""
        try:
            from PySide6.QtGui import QGuiApplication, QImage
            img = QImage(path)
            if img.isNull():
                return False
            QGuiApplication.clipboard().setImage(img)
            return True
        except Exception:
            Logger.error("copy image")
            return False

    @Slot(int, int, result="QVariantMap")
    def sessionCompare(self, a, b):
        try:
            return self._b.session_compare(a, b)
        except Exception:
            Logger.error("qt session compare")
            return {"ok": False, "note": "", "rows": [], "changed": []}

    @Slot(int, result=int)
    def sessionSuggest(self, sid):
        try:
            return self._b.session_suggest(sid)
        except Exception:
            Logger.error("qt session suggest")
            return -1

    @Slot(int, str)
    def sessionNote(self, sid, note):
        try:
            self._b.session_store.annotate(sid, note)
        except Exception:
            Logger.error("qt session note")
        Tools._sess_gen += 1
        self._bump("sessions")

    @Slot(str, result=str)
    def sessionImagePath(self, game):
        """Where a shared picture goes: Pictures\\Lmonitor\\<game> <date>.png"""
        pics = os.path.join(os.path.expanduser("~"), "Pictures", "Lmonitor")
        try:
            os.makedirs(pics, exist_ok=True)
        except OSError:
            pics = os.path.join(os.path.expanduser("~"), "Desktop")
        safe = re.sub(r'[\\/:*?"<>|]+', "_", game or "session")[:60].strip() or "session"
        return os.path.join(pics, "%s %s.png" % (safe, time.strftime("%Y-%m-%d %H-%M-%S")))

    @Slot(int, result=str)
    def sessionAiExport(self, sid):
        """Write the "for AI analysis" file of one session -> its path ("" = failed)."""
        try:
            return self._b.session_ai_export(sid, lang=self._b.settings["language"])
        except Exception:
            Logger.error("qt ai export")
            return ""

    @Slot(str)
    def showFile(self, path):
        WinApi.show_file(path)

    @Slot("QVariantList")
    def sessionsDelete(self, ids):
        """One session, several at once, or a whole game (all of its sessions)."""
        try:
            self._b.session_store.delete([int(i) for i in ids])
        except Exception:
            Logger.error("qt sessions delete")
        Tools._sess_gen += 1
        self._bump("sessions")

    @Slot(str, str)
    def programRename(self, exe, name):
        try:
            self._b.name_program(exe, name)
            self._bridge.settingsTouched()       # saved with the settings
        except Exception:
            Logger.error("qt program rename")
        Tools._sess_gen += 1
        self._bump("sessions")

    # ---- 1.42.0: watching a program the person picks (engine/watch.py)
    @Slot()
    def watchLook(self):
        """Reads which programs are open; the page follows with its next poll."""
        if not self._b.watch.looking:
            self._b.watch.looking = True
            threading.Thread(target=self._b.watch.look, name="open programs", daemon=True).start()

    @Slot(int, result=bool)
    def watchStart(self, pid):
        ok = self._b.watch.start(pid)
        self._bump("sessions")
        return ok

    @Slot()
    def watchStop(self):
        self._b.watch.stop_watch()
        self._bump("sessions")

    @Slot(int, "QVariantList", result="QVariantMap")
    def sessionCompareMany(self, base, others):
        try:
            return self._b.session_compare_many(int(base), [int(x) for x in others])
        except Exception:
            Logger.error("qt session compare many")
            return {"ok": False, "note": "", "rows": [], "cols": []}
