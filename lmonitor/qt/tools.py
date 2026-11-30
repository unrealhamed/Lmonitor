"""QML <-> engine glue for the tool pages (Diagnostics, Optimizer, Storage,
Reports, Sessions).

The engine classes do the work in their own worker threads and expose
.busy / .version; this object only starts them, polls those counters while a
tool page is open and hands finished plain dictionaries to QML. Nothing is
polled while no tool page is open.
"""
import os
import time

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from lmonitor.engine import Logger, WinApi

PAGES = ("diag", "opt", "storage", "reports", "sessions")


class Tools(QObject):
    diagChanged = Signal()
    optChanged = Signal()
    storageChanged = Signal()
    reportsChanged = Signal()
    sessionsChanged = Signal()

    def __init__(self, backend, bridge, parent=None):
        super().__init__(parent)
        self._b, self._bridge = backend, bridge
        self._page = ""
        self._state = {p: {} for p in PAGES}
        self._sig = {}
        self._timer = QTimer(self)
        self._timer.setInterval(600)
        self._timer.timeout.connect(self._poll)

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

    # ---- which page is open
    @Slot(str)
    def setPage(self, name):
        self._page = name if name in PAGES else ""
        if not self._page:
            self._timer.stop()
            return
        b = self._b
        try:
            if name == "opt" and not b.optimizer.refreshed and not b.optimizer.busy:
                b.optimizer.run(b.optimizer.refresh)
            elif name == "storage" and not b.storage.scanned and not b.storage.busy:
                b.storage.run(b.storage.scan_caches)
            elif name == "reports" and b.reports.report is None and not b.reports.busy:
                b.reports.run(b.reports.build)
        except Exception:
            Logger.error("qt tools open")
        self._sig.pop(name, None)
        self._poll()
        self._timer.start()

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
                    b.scanner.running, b.scanner.progress, b.scanner.version)
        return (b.sessions.version, b.sessions.status()[0], b.settings["sessions_on"], self._sess_gen)

    _sess_gen = 0

    def _poll(self):
        name = self._page
        if not name:
            return
        try:
            sig = self._signature(name)
            if self._sig.get(name) == sig:
                return
            self._sig[name] = sig
            self._state[name] = getattr(self._b, "tools_" + name if name != "opt" else "tools_opt")()
            getattr(self, name + "Changed").emit()
            if name == "reports":                   # the PC check page also lists the scan's findings
                self._state["diag"] = self._b.tools_diag()
                self.diagChanged.emit()
        except Exception:
            Logger.error("qt tools poll " + name)

    def _bump(self, name=None):
        self._sig.pop(name or self._page, None)
        self._poll()

    # ---- Diagnostics
    @Slot()
    def diagScan(self):
        self._b.scanner.start()
        self._bump("diag")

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

    @Slot(str)
    def optSetting(self, sid):
        o = self._b.optimizer
        o.run(o.set_setting, sid)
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
    def repScan(self):
        """Scan the PC (reads only), then build the report from it."""
        b = self._b

        def work():
            b.scanner.start()
            t0 = time.time()
            time.sleep(0.3)
            while b.scanner.running and time.time() - t0 < 180:
                time.sleep(0.3)
            b.reports.build()
        b.reports.run(work)
        self._bump("reports")

    @Slot()
    def repBuild(self):
        r = self._b.reports
        r.run(r.build)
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

    @Slot(int, int, result="QVariantMap")
    def sessionCompare(self, a, b):
        try:
            return self._b.session_compare(a, b)
        except Exception:
            Logger.error("qt session compare")
            return {"ok": False, "note": "", "rows": [], "changed": []}

    @Slot(str, result=str)
    def sessionImagePath(self, game):
        """Where a saved report picture goes: Pictures\\Lmonitor\\<game> <date>.png"""
        import re
        import time as _t
        pics = os.path.join(os.path.expanduser("~"), "Pictures", "Lmonitor")
        try:
            os.makedirs(pics, exist_ok=True)
        except OSError:
            pics = os.path.join(os.path.expanduser("~"), "Desktop")
        safe = re.sub(r'[\\/:*?"<>|]+', "_", game or "session")[:60].strip() or "session"
        return os.path.join(pics, "%s %s.png" % (safe, _t.strftime("%Y-%m-%d %H-%M-%S")))

    main_window = None          # the QML main window (set by app.py)

    @Slot(result=str)
    def tempImagePath(self):
        import tempfile
        return os.path.join(tempfile.gettempdir(), "lmonitor_window.png")

    @Slot(str, float, float, float, float, float, str, result=bool)
    def cropImage(self, src, x1, y1, x2, y2, full_w, dst):
        """Cut the area (window coordinates) out of a picture of the whole window and save it."""
        try:
            from PySide6.QtGui import QImage
            img = QImage(src)
            if img.isNull():
                return False
            k = img.width() / max(1.0, full_w)          # picture pixels per window unit
            left, top = min(x1, x2), min(y1, y2)
            w, h = abs(x2 - x1), abs(y2 - y1)
            from PySide6.QtCore import QRect
            # only what is really in the window (a long report goes on below it: no black band)
            r = QRect(int(left * k), int(top * k), int(w * k), int(h * k)).intersected(img.rect())
            part = img.copy(r)
            ok = not part.isNull() and part.width() > 1 and bool(part.save(dst, "PNG"))
            try:
                os.remove(src)
            except OSError:
                pass
            return ok
        except Exception:
            Logger.error("save report picture")
            return False

    @Slot(float, float, float, float, str, result=bool)
    def saveWindowArea(self, x1, y1, x2, y2, path):
        """Save a part of the main window as a picture (exactly what is on screen, so a
        Persian report looks the same as in the window)."""
        try:
            from PySide6.QtGui import QGuiApplication
            left, top = min(x1, x2), min(y1, y2)
            w, h = abs(x2 - x1), abs(y2 - y1)
            win = self.main_window
            if win is None:
                win = next((x for x in QGuiApplication.topLevelWindows() if x.title() == "Lmonitor"), None)
            if win is None:
                return False
            if hasattr(win, "grabWindow"):            # the QML window itself: draws exactly what is shown
                img = win.grabWindow()
                k = img.width() / max(1, win.width())
                part = img.copy(int(left * k), int(top * k), int(w * k), int(h * k))
            else:
                # a plain QWindow object (seen in the installed program: "no attribute grabWindow"):
                # take that area of the screen instead
                g = win.geometry()
                part = win.screen().grabWindow(0, int(g.x() + left), int(g.y() + top), int(w), int(h))
            if part.isNull() or part.width() < 2:
                return False
            return bool(part.save(path, "PNG"))
        except Exception:
            Logger.error("save report picture")
            return False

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
        """Open Explorer with the file selected."""
        import subprocess
        try:
            if os.path.exists(path):
                subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
        except Exception:
            Logger.error("show file")

    @Slot(int, result="QVariantList")
    def sessionDetail(self, sid):
        try:
            return self._b.session_detail(sid)
        except Exception:
            Logger.error("qt session detail")
            return []

    @Slot("QVariantList")
    def sessionsDelete(self, ids):
        """Several sessions at once (a whole game = all of its sessions)."""
        try:
            self._b.session_store.delete([int(i) for i in ids])
        except Exception:
            Logger.error("qt sessions delete")
        Tools._sess_gen += 1
        self._bump("sessions")

    @Slot(int)
    def sessionDelete(self, sid):
        try:
            self._b.session_store.delete([sid])
        except Exception:
            Logger.error("qt session delete")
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

    @Slot(int, str)
    def sessionRename(self, sid, title):
        try:
            self._b.session_store.rename(sid, title)
        except Exception:
            Logger.error("qt session rename")
        Tools._sess_gen += 1
        self._bump("sessions")

    @Slot()
    def benchStart(self):
        self._b.sessions.start_bench()
        self._b.ensure_fps(False)                # PresentMon must run for the frame rate
        self._bump("sessions")

    @Slot()
    def benchStop(self):
        self._b.sessions.stop_bench()
        self._bump("sessions")

    @Slot(bool)
    def sessionsOn(self, on):
        self._b.set_setting("sessions_on", bool(on))
        self._bridge.settingsTouched()
        self._bump("sessions")
