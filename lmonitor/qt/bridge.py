"""Python <-> QML bridge. The only place that knows both Qt and the backend.

Rules: hardware is read in worker threads (dashboard sampler, overlay
sampler); the UI thread only receives finished dictionaries through Qt
signals. Settings are validated by the engine and saved (debounced) through
the same Settings class as the classic window, so both windows share
%APPDATA%\\Lmonitor\\settings.json.
"""
import http.client
import os
import ssl
import subprocess
import sys
import threading
import time
import urllib.error

from PySide6.QtCore import Property, QCoreApplication, QObject, QTimer, Signal, Slot
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices, QFontDatabase, QGuiApplication

from lmonitor.backend import HW_TABS, Backend
from lmonitor import core, updater
from lmonitor.engine import Alerts, AppInfo, Autostart, BackgroundReader, Hud, Logger, Metrics, Missing, OverlayPresets, Settings, Theme, WinApi, proposals, sys32
from lmonitor.qt import fullscreen, screenpower
from lmonitor.qt.tools import Tools


class Bridge(QObject):
    dashboardChanged = Signal()
    settingsChanged = Signal()
    overlayChanged = Signal()
    movingChanged = Signal()
    hardwareChanged = Signal()
    qmlErrorsChanged = Signal()
    coveredChanged = Signal()
    powerChanged = Signal()            # Windows' battery saver went on / off
    hudChanged = Signal()
    liveChanged = Signal()
    hudStateChanged = Signal()
    sampleBarsChanged = Signal()       # the Overlay page's fixed previews look different now (a setting changed)
    sampleHudsChanged = Signal()
    overlayHintsChanged = Signal()
    brandsChanged = Signal()
    _sampled = Signal(dict)            # worker thread -> UI thread
    _overlay_sampled = Signal(object)
    _hud_sampled = Signal(object)
    _covered_seen = Signal(bool)
    _screen_seen = Signal(bool)
    _saver_seen = Signal(bool)
    updateChanged = Signal()
    updateFound = Signal(str)          # a new version was just found (tray message)
    pageRequested = Signal(str)        # open a page of the window by its label (tray menu)
    mandatoryShown = Signal()          # a mandatory update: the window must come up (app.py shows it)
    autostartChanged = Signal()
    _update_done = Signal(dict)
    _autostart_done = Signal(bool, str)
    netUsageChanged = Signal()
    alertRaised = Signal(str, str)     # a warning (title, what to do) for the tray
    alertsChanged = Signal()
    _save_asked = Signal()
    screensChanged = Signal()          # a display was added, removed or got another resolution (app.py)
    _alerts_new = Signal(list)         # worker thread -> UI thread
    _game_switched = Signal()          # a game started / ended: its own overlay settings
    trayInfo = Signal(str, str)        # a calm message next to the clock (title, text)
    layoutChanged = Signal()           # Your PC: the detected parts

    HUD_EMPTY = {"items": [], "accent": "#35d6ff"}
    FALLBACK_FONTS = ("Consolas", "Cascadia Mono", "Courier New")

    def __init__(self, backend: Backend, parent=None):
        super().__init__(parent)
        self._b = backend
        self._d = {"ready": False}
        self._ov = {"groups": [], "graph": None}
        self._hw_tab, self._hw, self._hw_open = 0, [[], []], False
        self._ui_visible = "--startup" not in sys.argv
        self._autostart, self._autostart_err = None, ""
        self._covered = False            # a full-screen program (game) is in front
        self._qml_errors = []
        self._set_cache = self._fonts = self._ui_cache = None
        self._last_texts = {}
        self.settingsChanged.connect(self.refreshSamples)
        self._bar_game = False                   # the bar showed a game's FPS last time (fast readings)
        self.host = None                         # OverlayHost (set by app.py)
        self.hud_hosts = []                      # HudHost: the graph overlay (set by app.py)
        self._hud = [dict(self.HUD_EMPTY)]
        self._live = {}                          # the window's small live charts (live_view)
        self._graph_fast = False                 # a page shows real-time charts
        self.tools = Tools(backend, self, self)
        self.tools.pause(not self._ui_visible)        # started at sign-in: only the tray
        self._stop = threading.Event()
        # wakes the overlay thread at once when a chart / overlay starts (it may sleep 2 s):
        # before, a real-time chart opened with a hole of up to 2 s
        self._ov_wake = threading.Event()
        self._wake = threading.Event()
        self._sampled.connect(self._on_sampled)
        self._overlay_sampled.connect(self._on_overlay_sampled)
        self._update_done.connect(self._on_update)
        self._covered_seen.connect(self._on_covered)
        self._screen_seen.connect(self.screenPower)
        self._settle = QTimer(self)
        self._settle.setSingleShot(True)
        self._settle.setInterval(self.SETTLE_MS)
        self._settle.timeout.connect(self._settled)
        self._saver_seen.connect(lambda _on: self.powerChanged.emit())
        self._hud_sampled.connect(self._on_hud)
        self._alerts_new.connect(self._on_alerts)
        self._game_switched.connect(self.settingsTouched)
        self._nu = {"days": 7, "day": None, "hour": -1, "part": -1, "seen": -1}
        self._nu_view = {"state": "idle"}
        self._nu_timer = QTimer(self)
        self._nu_timer.setInterval(400)
        self._nu_timer.timeout.connect(self._nu_poll)
        self._autostart_done.connect(self._on_autostart)
        self._upd = {"state": "idle", "text": ""}
        self._info = None
        self.blocked = False                     # a mandatory update waits: overlays off (overlay.py)
        self._mandatory_from_memory()
        if os.environ.get("LMONITOR_UPDATE_SIM") and not getattr(sys, "frozen", False):
            import importlib                     # by its name: the built app does not carry it
            importlib.import_module("tools.fake_update").start(self, os.environ["LMONITOR_UPDATE_SIM"])
        try:
            self._install_outcome()
        except Exception:
            Logger.error("update install result")
        self._threads = [
            threading.Thread(target=self._loop, name="sampler", daemon=True),
            threading.Thread(target=self._overlay_loop, name="overlay", daemon=True)]
        self._save = QTimer(self)
        self._save.setSingleShot(True)
        self._save.setInterval(self.SAVE_CORE_MS if core.WINDOW else 400)
        self._save.timeout.connect(self._save_now)
        self._save_asked.connect(self._save.start)      # from a worker thread: a QTimer starts only on its own
        self._trim_once = QTimer(self)
        self._trim_once.setSingleShot(True)
        self._trim_once.setInterval(self.TRIM_AFTER_MS)
        self._trim_once.timeout.connect(self._trim)
        self._trim_timer = QTimer(self)
        self._trim_timer.setInterval(self.TRIM_EVERY_MS)
        self._trim_timer.timeout.connect(lambda: self._trim(True))
        self._sweep_timer = QTimer(self)
        self._sweep_timer.setInterval(self.SWEEP_EVERY_MS)
        self._sweep_timer.timeout.connect(self._sweep)

    SAVE_CORE_MS = 60          # beside the core the overlays follow the file: a slider moves them while it is dragged

    def _save_now(self):
        self._b.save_settings(wait=core.WINDOW)
        core.tell("Changed")

    # ---- lifecycle
    def start(self):
        for t in self._threads:
            t.start()
        self._autostart_job(None)
        if not core.WINDOW:                     # (beside the core: it counts, also while no window is open)
            self._b.net_meter.start()           # Network usage: the hours Windows has not written yet
        self._trim_timer.start()
        self._sweep_timer.start()
        self._fonts_soon()
        if not self._ui_visible:                # started at sign-in, only the tray
            QTimer.singleShot(20000, self._trim)
        self.checkUpdate()
        # ...and again every 3 hours while Lmonitor runs, so a release that comes out
        # later is noticed without pressing "Check for updates"
        self._upd_timer = QTimer(self)
        self._upd_timer.setInterval(self.UPDATE_EVERY_MS)
        self._upd_timer.timeout.connect(self._auto_check)
        self._upd_timer.timeout.connect(self._cool_reminder)      # 1.41.1: off unless switched on
        QTimer.singleShot(60000, self._cool_reminder)
        self._upd_timer.start()

    # ---- updates (GitHub Releases, see lmonitor/updater.py)
    @Property("QVariantMap", notify=updateChanged)
    def update(self):
        return self._upd

    UPDATE_EVERY_MS = 3 * 3600 * 1000
    _told = ""                               # version already announced

    def _auto_check(self):
        if self._upd["state"] in ("none", "error", "idle"):
            self.checkUpdate()

    _intro = None

    _parts = None

    @Slot(str, result="QVariant")
    def partitionsOf(self, disk):
        """The partitions of one physical drive (Windows' disk number) with their used / free space,
        or None while the first read runs. Asking reads them again on a thread when the list is
        older than 15 s (a drive's panel asks once a second while it is open)."""
        try:
            if Bridge._parts is None:
                from lmonitor.hardware.partitions import Partitions
                Bridge._parts = Partitions()
            Bridge._parts.refresh()
            return Bridge._parts.one(disk)
        except Exception:
            Logger.error("partitions")
            return None

    _saver = False
    _weak = None

    @Property(bool, notify=powerChanged)
    def lowEnd(self):
        """Draw moving things 30 times a second: a weak PC, Windows' battery saver is on, or the person
        chose Animations > Power saver (1.40.4) or Lite mode for older PCs (1.41.0)."""
        if self._weak is None:
            self._weak = self._weak_pc()
        return (self._weak or self._saver or self._b.settings.get("motion") == "saver"
                or self._b.settings.get("ui_solid") is True)

    def _weak_pc(self):
        """A weak PC: 4 logical processors or fewer, 4 GB of RAM or less, or no real graphics card
        (Windows draws with the CPU)."""
        try:
            import psutil
            from lmonitor.qt import gpu_pick
            return bool((psutil.cpu_count() or 8) <= 4 or psutil.virtual_memory().total <= 4.2 * 1024 ** 3
                        or not gpu_pick.real_gpu())
        except Exception:
            return False

    @Property("QVariantList", notify=settingsChanged)
    def proposals(self):
        """Design proposals switched on for the review pictures (engine.proposals); always empty in the app."""
        return proposals()

    @Property("QVariantMap", constant=True)
    def introPlan(self):
        """The launch intro to play now (qml/intro2d/Intro2D.qml); decided once per start."""
        if self._intro is None:
            try:
                self._intro = self._b.intro_plan("--startup" in sys.argv or core.BACK)
            except Exception:
                Logger.error("intro plan")
                self._intro = {"mode": "none"}
        return self._intro

    MAPS_GUIDE = "https://github.com/%s/blob/main/docs/CONTRIBUTING_LAPTOP_MAPS.md" % updater.REPO

    @Slot()
    def requestMap(self):
        """1.40.4: a new GitHub issue, filled in with this laptop's model (the person sees it and sends
        it themselves): the inside of a model that is not in the list can then be drawn."""
        try:
            from urllib.parse import quote
            lay = self._b.hardware_layout() or {}
            label = (lay.get("system") or {}).get("label") or "?"
            cpu, gpu = (lay.get("cpu") or {}).get("name") or "", (lay.get("gpu") or {}).get("name") or ""
            body = ("**Model:** %s\n**CPU:** %s\n**GPU:** %s\n**Lmonitor:** %s\n\n"
                    "The inside of this laptop is not in Lmonitor's list yet.\n"
                    "A photo of the inside (bottom cover off) or a link to a teardown video / article helps a lot:\n\n\n\n"
                    "Want to draw it yourself? The guide: %s\n"
                    % (label, cpu, gpu, AppInfo.VERSION, self.MAPS_GUIDE))
            url = "https://github.com/%s/issues/new?title=%s&body=%s" % (
                updater.REPO, quote("Laptop drawing: " + label), quote(body))
            QDesktopServices.openUrl(QUrl(url))
        except Exception:
            Logger.error("request map")

    @Slot(str)
    def copyText(self, text):
        """Put a text on the clipboard (1.40.4: the model name of a laptop that is not in the list)."""
        try:
            QGuiApplication.clipboard().setText(str(text or ""))
        except Exception:
            Logger.error("copy")

    @Slot(str)
    def introPlayed(self, mode):
        try:
            self._b.intro_played(mode)
        except Exception:
            Logger.error("intro played")

    @Property(bool, constant=True)
    def startHidden(self):
        """Started by Windows at sign-in: stay in the tray, no window. (1.45.0, back from the taskbar: qt/app.py shows it at its old place)"""
        return "--startup" in sys.argv or bool(self.back)

    _back = None

    @Property("QVariant", constant=True)
    def back(self):
        """1.45.0: the page (and how far it was scrolled) of the window that was made small and is opened again now, or {}."""
        if self._back is None:
            from lmonitor.engine import Paths
            self._back = core.kept_place(os.path.join(Paths.CFG_DIR, "core_back.json"))
        return self._back

    @Property(bool, notify=autostartChanged)
    def autostart(self):
        return bool(self._autostart)

    @Property(str, notify=autostartChanged)
    def autostartError(self):
        return self._autostart_err

    @Property(int, notify=autostartChanged)
    def openFree(self):
        """Open without asking for administrator rights (1.47.0): only in the window without Python (native/start); -1 = not here."""
        return -1

    _autostart_n = 0
    _autostart_lock = threading.Lock()

    def _autostart_job(self, on):
        """Ask (on = None) or switch the Windows task on a worker thread."""
        st = self._b.settings
        wanted = st["autostart_on"]

        self._autostart_n += 1
        mine = self._autostart_n

        def work():
            with self._autostart_lock:                    # one after the other: a quick on and off must end as "off"
                if mine != self._autostart_n:
                    return                                # pressed again meanwhile: the last one counts
                state, err = ask()
            if mine == self._autostart_n:
                self._autostart_done.emit(state, err)

        def ask():
            err = ""
            try:
                if on is not None:
                    err = Autostart.set(bool(on))
                    state = Autostart.is_on()
                elif wanted:                          # chosen before: make sure the task is there
                    state, err = Autostart.repair(True)
                else:
                    state = Autostart.is_on()
            except Exception as e:
                state, err = bool(self._autostart), str(e)[:200]
            return state, err
        threading.Thread(target=work, name="autostart", daemon=True).start()

    def _on_autostart(self, state, err):
        self._autostart, self._autostart_err = state, err
        st = self._b.settings
        if st["autostart_on"] is None and state:      # 1.20.1 and older: the task tells the choice
            st["autostart_on"] = True
            self._save.start()
        self.autostartChanged.emit()

    @Slot(bool)
    def setAutostart(self, on):
        self._autostart = bool(on)                    # the switch moves at once
        self._b.settings["autostart_on"] = bool(on)   # remembered: a lost task is made again
        self._save.start()
        self.autostartChanged.emit()
        self._autostart_job(bool(on))

    # ---- mandatory updates (signed manifest, see lmonitor/updater.py)
    def _mandatory_from_memory(self):
        """A mandatory update that was verified before is still mandatory at the next start, even
        offline (the signed manifest is the proof, not the network); it is forgotten once this
        version is new enough or the release is gone."""
        doc = self._b.settings.get("mandatory_manifest")
        m = updater.verify_manifest(doc) if isinstance(doc, dict) else None
        if not (m and updater.is_mandatory(m, AppInfo.VERSION)):
            if doc:
                self._b.settings["mandatory_manifest"] = None
                self._b.settings["mandatory_tries"] = None
            return
        info = updater.manifest_info(m, doc.get("tag"))
        info.update(mandatory=True, signed=True, manifest=doc)
        self._info = info
        self._upd = self._mandatory_state("available")
        self.blocked = True

    @staticmethod
    def _updates_folder():
        return updater.updates_folder(os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else None)

    def _install_outcome(self):
        """What became of the last update install (written by the install script, read once):
        installed -> the leftovers are removed; failed -> said on the update screen (with setup's
        exit code), the current version keeps working; after MAX_TRIES failed tries the screen also
        offers the release page to install it by hand - never an endless try-restart loop."""
        folder = self._updates_folder()
        res = updater.read_install_result(folder)
        old = updater.old_updates_folder()
        if res is None and old != folder:           # started by a version that downloaded to the old place
            folder, res = old, updater.read_install_result(old)
        if res is None:
            return
        rc, ver = res
        cur, want = updater.parse_version(AppInfo.VERSION), updater.parse_version(ver)
        if rc == 0 and cur and want and cur >= want:
            Logger.note("update", "installed %s" % AppInfo.VERSION)
            self._b.settings["mandatory_tries"] = None
            try:
                for f in os.listdir(folder):
                    if f.lower().endswith((".exe", ".cmd", ".part")):
                        os.remove(os.path.join(folder, f))
            except OSError:
                pass
            return
        Logger.note("update", "install of %s failed: setup exit code %s, still %s" % (ver, rc, AppInfo.VERSION))
        self._failed_version = ver
        self._install_failed = rc          # 0 = setup said fine, yet this is still the old version
        if self._upd.get("mandatory"):
            self._upd = self._mandatory_state("available")        # -> the error, with setup's code
        else:
            self._upd = {"state": "error", "known": True, "text": self._failed_text() + " (setup code %s)" % self._install_failed}
            self._keep_error = True             # the check at the start does not wipe it (checkUpdate)

    _install_failed, _failed_version = None, ""
    MAX_TRIES = 3
    _sim = None                 # a pretended download (tools/fake_update.py), only from source

    def _failed_text(self):
        if self._install_failed == 0:
            return "The installation finished, but Lmonitor is still the old version."
        return "The update could not be installed."

    def _mandatory_state(self, state, info=None, **extra):
        i = info or self._info or {}
        tries = self._b.settings.get("mandatory_tries") or {}
        n = (tries.get("count") or 0) if tries.get("version") == i.get("version") else 0
        d = {"state": state, "version": i.get("version", ""), "mandatory": True, "current": AppInfo.VERSION,
             "reason_en": i.get("reason_en", ""), "reason_fa": i.get("reason_fa", ""),
             "retried": n > 0, "manual": n >= self.MAX_TRIES, "page": i.get("page", "")}
        if self._install_failed is not None and state == "available" and i.get("version") == self._failed_version:     # the last install did not work
            d.update(state="error", text=self._failed_text(), code=self._install_failed or None)
        d.update(extra)
        return d

    def _remember_mandatory(self, info):
        if info and info.get("mandatory") and info.get("manifest"):
            self._b.settings["mandatory_manifest"] = info["manifest"]
        else:
            self._b.settings["mandatory_manifest"] = None
        self._save_asked.emit()

    @Slot()
    def openUpdatePage(self):
        """The release page, to install by hand (offered after repeated failed installs)."""
        page = (self._info or {}).get("page") or updater.PAGE
        QDesktopServices.openUrl(QUrl(page))

    @Slot()
    def openWebsite(self):
        QDesktopServices.openUrl(QUrl(AppInfo.SITE))

    @Property(bool, constant=True)
    def isAdmin(self):
        return bool(WinApi.admin)

    @Slot(str)
    def fixMissing(self, fix):
        """The fix button next to a "--" (engine.Missing): only what the user clicked, nothing else.
        admin: start Lmonitor again as administrator (Windows asks first); pawnio: the official
        PawnIO page in the browser; presentmon: start the frame counter again (off the UI thread)."""
        if fix == "admin":
            if WinApi.relaunch_as_admin("--again"):       # the new copy waits until this one has closed
                core.tell("End")                 # both start again, with the rights
                QCoreApplication.quit()
        elif fix == "pawnio":
            QDesktopServices.openUrl(QUrl(Missing.PAWNIO_URL))
        elif fix == "presentmon":
            threading.Thread(target=self._b.restart_presentmon, name="presentmon restart", daemon=True).start()

    @Slot()
    def quitApp(self):
        """Close Lmonitor completely (window, overlays, tray): a refused mandatory update."""
        core.tell("End")
        QCoreApplication.quit()

    def _on_update(self, d):
        if self._upd.get("state") in ("downloading", "ready") and (d.get("state") in ("available", "none") or d.get("download") is False):
            return                               # the answer of a check that began before the download: it must not hide it
        if "info" in d:                          # a check's answer counts from here on, never while something is downloaded by the old one
            d = dict(d)
            info, quiet = d.pop("info"), d.pop("quiet", False)
            self._info = info
            self._remember_mandatory(info)
            if quiet and (info is None or not info.get("mandatory") and info.get("version") == self._failed_version):
                return                           # nothing newer than the one that could not be installed: that stays said
        if self._upd.get("mandatory") and not d.get("mandatory"):
            if d.get("state") in ("none", "available"):      # checked: withdrawn, or a newer one that nobody has to install
                self.blocked = False
                self._remember_mandatory(None)
                for h in [getattr(self, "host", None)] + list(getattr(self, "hud_hosts", [])):
                    if h is not None:            # the overlays that waited come back
                        h.apply()
            else:                                # a failed check never lifts a known mandatory update
                return
        self._upd = d
        self.updateChanged.emit()
        if d.get("mandatory") and not self.blocked:
            self.blocked = True
        if d.get("mandatory") and d["state"] != "downloading":      # (not with every piece that arrives)
            self.mandatoryShown.emit()
            for h in [getattr(self, "host", None)] + list(getattr(self, "hud_hosts", [])):
                try:
                    if h is not None:
                        h.apply()
                except Exception:
                    pass
        if d["state"] == "available" and d.get("version") != self._told:
            self._told = d.get("version") or ""
            self.updateFound.emit(self._told)
        if d["state"] == "ready":                # installer downloaded and checked
            i = self._info or {}
            if i.get("sha256"):
                # checked once more right before it runs: never run a file that is not the signed one
                if not updater.file_matches(d["path"], i.get("size"), i.get("sha256")):
                    try:
                        os.remove(d["path"])
                    except OSError:
                        pass
                    self._upd = self._mandatory_state("error", text="The downloaded file was not the right one, so it was not installed.") \
                        if i.get("mandatory") else {"state": "error", "text": "The downloaded file was not the right one, so it was not installed."}
                    self.updateChanged.emit()
                    return
                if i.get("mandatory"):                # a later start sees that an install was tried
                    t = self._b.settings.get("mandatory_tries") or {}
                    n = (t.get("count") or 0) + 1 if t.get("version") == i.get("version") else 1
                    self._b.settings["mandatory_tries"] = {"version": i.get("version"), "count": n}
                    self._b.save_settings()
            try:
                script = updater.write_install_script(d["path"], sys.executable, os.getpid(),
                                                      i.get("version", ""), os.path.dirname(d["path"]))
                subprocess.Popen([sys32("cmd.exe"), "/d", "/c", script], close_fds=True,
                                 creationflags=updater.START_FLAGS)        # no window (see updater)
                core.tell("End")                          # the core too: setup does not run beside it
            except Exception as e:                    # nothing was started: stay, say so
                Logger.error("update install start")
                text = "The installation could not start: " + (str(e) or type(e).__name__)
                self._upd = self._mandatory_state("error", text=text) if i.get("mandatory") else {"state": "error", "text": text}
                self.updateChanged.emit()
                return
            QCoreApplication.quit()

    @staticmethod
    def _plain_error(e):
        """A network error in plain words; its own text goes to error.log."""
        Logger.note("update", "%s: %s" % (type(e).__name__, e))
        if "CERTIFICATE_VERIFY_FAILED" in str(e):
            return "Windows could not make a safe connection to GitHub."
        if isinstance(e, urllib.error.HTTPError):
            return "GitHub did not answer. Try again later."
        if getattr(e, "errno", None) == 28:
            return "There is not enough free space on the drive."
        if isinstance(e, (urllib.error.URLError, ConnectionError, TimeoutError, ssl.SSLError)) or getattr(e, "errno", None) in (10050, 10051, 10064, 10065):
            return "No internet connection right now. Lmonitor tries again later."
        if isinstance(e, (ValueError, http.client.HTTPException)):    # half an answer
            return "GitHub did not answer. Try again later."
        if isinstance(e, (PermissionError, FileNotFoundError)) or getattr(e, "winerror", None) in (225, 226):       # (a virus scanner took it)
            return "Windows did not let Lmonitor save the file."
        return str(e) or type(e).__name__

    def _update_job(self, download, quiet=False):
        """quiet: only a new version replaces what the page says (after a failed install)."""
        if self._sim and not download:              # a pretended update: GitHub is not asked, it would lift it
            return
        mand, got = bool((self._info or {}).get("mandatory")), {}
        try:
            if download:
                last = [0.0, time.monotonic()]

                def progress(done, total):          # every 2 %, and once a second on a slow line (its bytes are news too)
                    k, now = done / total if total else 0, time.monotonic()
                    got.update(progress=k, done=int(done), total=int(total or 0))
                    if k - last[0] >= 0.02 or k >= 1 or now - last[1] >= 1.0:
                        last[:] = k, now
                        # 1.31.2: the bytes too - the bar shows the real size, speed and time left
                        extra = {"progress": k, "done": int(done), "total": int(total or 0)}
                        self._update_done.emit(self._mandatory_state("downloading", **extra) if mand
                                               else dict(extra, state="downloading", version=(self._info or {}).get("version", "")))
                sim = self._sim or {}
                path = updater.download(self._info, sim.get("folder") or self._updates_folder(), progress=progress,
                                        **({"opener": sim["opener"]} if sim else {}))
                d = dict(self._mandatory_state("ready") if mand else {"version": (self._info or {}).get("version", "")},
                         state="ready", path=path)
            else:
                info = updater.latest(AppInfo.VERSION)
                if mand and info is not None and not info.get("mandatory") and not info.get("manifest"):
                    info = self._info           # its signed file could not be read this time: still the same mandatory update
                if info is None:
                    d = {"state": "none"}
                else:
                    d = (self._mandatory_state("available", info=info) if info.get("mandatory")
                         else {"state": "available", "version": info["version"], "notes": info.get("notes", "")})
                d.update(info=info, quiet=quiet)         # taken over by the window's thread (_on_update)
        except Exception as e:
            text = self._plain_error(e)
            # how far it came and what went wrong: the connection, the file, or something else (said in its own words)
            cause = "file" if isinstance(e, updater.BadFile) else "net" if text.startswith("No internet") else ""
            if download:                            # only the check runs again by itself
                text = "Download failed: " + text.replace("Lmonitor tries again later.", "Try again later.")      # "Could not check: " is added by the page
            d = self._mandatory_state("error", text=text, download=True, cause=cause, **got) if (mand and download) else {"state": "error", "text": text, "download": download}
        if not quiet or "info" in d:             # quiet: a check that failed says nothing
            self._update_done.emit(d)

    @Slot()
    def relayout(self):
        """Settings > Read my PC again: the hardware is read anew; the drawing updates when done."""
        try:
            self._b.relayout()
        except Exception:
            Logger.error("qt relayout")
        self._layout_poll()

    _keep_error = False

    @Slot()
    def checkUpdate(self):
        if self._keep_error:                      # an install that failed: said until the person looks again
            self._keep_error = False
            threading.Thread(target=self._update_job, args=(False, True), daemon=True).start()
            return
        if self._upd.get("mandatory"):            # a known mandatory update stays on screen while checking
            threading.Thread(target=self._update_job, args=(False,), daemon=True).start()
            return
        if self._upd["state"] not in ("checking", "downloading"):
            self._upd = {"state": "checking"}
            self.updateChanged.emit()
            threading.Thread(target=self._update_job, args=(False,), daemon=True).start()

    @Slot()
    def installUpdate(self):
        if not getattr(sys, "frozen", False) and not self._sim:            # from source: no installer run
            QDesktopServices.openUrl(QUrl(self._info["page"]))
        elif self._upd["state"] in ("available", "error") and self._info:
            self._install_failed = None
            self._upd = dict(self._upd, state="downloading", progress=0, done=0, total=0)
            self.updateChanged.emit()
            threading.Thread(target=self._update_job, args=(True,), daemon=True).start()

    def leave(self):
        """1.45.0, the window beside the core ends: everything that would be lost or go on without it, and nothing that waits (app.py `end`)."""
        self._stop.set()
        self._ov_wake.set()
        self._wake.set()
        self._b.save_settings()
        self._b.leave()

    def stop(self):
        try:
            self._b.cooling_test.stop("closed")     # the load ends with Lmonitor
        except Exception:
            pass
        self._stop.set()
        self._ov_wake.set()
        self._wake.set()
        for t in self._threads:
            t.join(timeout=3)
        self._b.save_settings()
        self._b.close()

    # ---- worker threads
    HIDDEN_PERIOD = 3.5        # s between samples while nobody looks (stays under the gap limit)

    _alerts_going = frozenset()
    window_id = 0              # the main window's handle (set by app.py)

    # ---- F11: back to a maximized window without a small one in between (qt/fullscreen.py)
    @Slot()
    def enteringFullScreen(self):
        fullscreen.remember(self.window_id)

    @Slot(bool)
    def leavingFullScreen(self, maximized):
        if maximized:
            fullscreen.hold(self.window_id)

    @Slot()
    def leftFullScreen(self):
        fullscreen.release()

    # ---- 1.44.0: the screen is off (qt/screenpower.py)
    SETTLE_MS = 1500           # after the screen is back: Windows and the graphics driver first, then the sensors and the overlays
    dark = False               # the screen is off
    resting = False            # ... and until SETTLE_MS after it came back
    screenBack = Signal()      # the window is drawn afresh (app.py)
    _dark_t = 0.0

    def screenPower(self, on):
        """UI thread: Windows switched the screen on or off. On a dark screen nothing is drawn, no overlay stands there, and unless a
        game or a cooling test runs, no sensor is read and PresentMon is left alone."""
        if on != self.dark:
            return
        self.dark = not on
        if self.dark:
            self._settle.stop()
            self.resting, self._dark_t = True, time.monotonic()
            Logger.note("screen", "off")
        else:
            self._settle.start()
            Logger.note("screen", "on again after %d s" % (time.monotonic() - self._dark_t))
        if self.dark != self._covered:           # as behind a full-screen game (_game_check looks again by itself)
            self._covered = self.dark
            self._on_covered(self._covered)
        self._place_overlays()

    def _place_overlays(self):
        for h in [self.host] + list(self.hud_hosts):
            if h is not None:
                h.apply()
        if not self.dark:
            self.screenBack.emit()

    def _settled(self):
        self.resting = False
        self._place_overlays()
        self._ov_wake.set()
        self._wake.set()

    def _aside(self):
        """1.45.0, beside the core: a full-screen game is in front of the window. The core reads and records; everything here stands still
        until the game is gone (it read every sensor a second time each second and kept a second PresentMon beside the game)."""
        return bool(core.WINDOW and self._covered and not self.dark and self._b.cooling_test.state != "running" and self._b.watch.want is None)

    def _at_rest(self):
        """Worker threads: nothing to read now?"""
        if self.dark:                            # should Windows' word be missed: somebody at the keyboard sees a screen
            age = screenpower.input_age()
            if age is not None and age + 2.0 < time.monotonic() - self._dark_t and age < 1.0:
                self._screen_seen.emit(True)
        rest = self.resting and self._b.cooling_test.state != "running" and not self._b.in_game() or self._aside()
        BackgroundReader.resting = rest
        return rest

    def _game_check(self):
        """Is a full-screen program (a game) in front? Then the window is not drawn at all."""
        covered = self.dark or WinApi.fullscreen_app(over=self.window_id)
        if covered != self._covered:
            self._covered = covered            # read by this thread right away
            if core.WINDOW:
                WinApi.above_normal(not covered)      # the overlays are not here: a game goes first
            self._covered_seen.emit(covered)   # the QML side on the UI thread
        saver = WinApi.power_saver()
        if saver != self._saver:
            self._saver = saver
            self._saver_seen.emit(saver)       # the QML side on the UI thread
        return covered

    def wakeSampler(self):
        """Read now (the cooling test just started: its first second must not wait for the slow idle pace)."""
        self._wake.set()

    def _loop(self):
        told = False
        while not self._stop.is_set():
            if self._at_rest():
                self._wake.wait(2.0)
                self._wake.clear()
                if core.WINDOW and not self.dark:
                    self._game_check()              # is the game still in front?
                continue
            started = time.monotonic()
            shown = self._ui_visible
            try:
                covered = self._game_check()
                shown = self._ui_visible and not covered
                self._b.sample()
                new = self._b.alerts.take()
                going = set(self._b.alerts.active)
                if new or going != self._alerts_going:     # also when one is over: the pages say "Now" / "Over"
                    self._alerts_going = going
                    self._alerts_new.emit(new)
                if shown or not told:           # nobody sees it otherwise: skip the work (the first one always: no empty pages)
                    self._sampled.emit(self._b.dashboard())
                    told = True
            except Exception:
                Logger.error("qt sampler")
                if shown:                       # the readings failed: "--" on the page, not the last numbers
                    try:
                        self._sampled.emit(self._b.dashboard())
                    except Exception:
                        Logger.error("qt sampler page")
            # behind a full-screen game the window is not drawn, but the readings go on
            # at their normal pace, so the charts have no holes when you come back
            bar = self.host is not None and self.host.wanted()
            busy = (self._ui_visible or self._hud_wanted()
                    or self._b.cooling_test.state == "running"      # 1.41.0: every second while the cooling test runs
                    or (bar and self._b.in_game()))
            # 1.44.0: only the bar over the desktop: it reads what it shows by itself, the rest goes at the pace of a closed window
            self._b.bar_alone = bar and not busy
            self._b.idle = not busy and not getattr(self._b, "graph_fast", False)
            period = self._b.telemetry.interval if busy else self.HIDDEN_PERIOD
            # the time spent reading counts, so the readings stay evenly spaced
            self._wake.wait(max(0.05, period - (time.monotonic() - started)))
            self._wake.clear()

    _nu_first, _born = False, time.monotonic()      # Windows' network records: read once by themselves
    BAR_FPS_PERIOD = 0.1         # s; the bar's FPS 10 times a second (1.40.0: was 0.2)

    def _overlay_loop(self):
        """The bar's numbers (only while the bar is on screen) and, every 2 s,
        PresentMon / game-session housekeeping."""
        housekeeping, next_bar, woken = 0.0, 0.0, True
        while not self._stop.is_set():
            if self._at_rest():
                if self._aside() and self._b.fps.alive:
                    self._b.fps.stop()
                self._ov_wake.wait(2.0)
                self._ov_wake.clear()
                continue
            wait = 2.0
            try:
                b = self._b
                shown = self.host is not None and self.host.wanted()
                hud = self._hud_wanted()
                fps_in_bar = shown and b.overlay_model.need().get("FPS")
                now = time.monotonic()
                if now - housekeeping >= 2.0:
                    housekeeping = now
                    was = b.safe_active
                    if b.safe_tick() != was:            # anti-cheat safe mode switched
                        self._wake.set()
                    b.ensure_fps()
                    if self._ui_visible and not self._nu_first and now - self._born > 12:
                        self._nu_first = b.usage_first_read()
                    if b.game_tick():                   # a game started / ended
                        self._game_switched.emit()
                    # 1.41.0: the PC check's full scan by itself (daily / after an update; the Tools poll follows
                    # scanner.version, so the page shows it without a call from this thread)
                    b.auto_scan_tick()
                    b.sessions.tick()                   # 1.42.0: always
                # (a chart beside the bar wakes this loop more often than the bar needs)
                if shown and b.overlay_model.simple:        # only the Simple bar says what is off
                    b.watch_tick()
                if shown and (woken or now >= next_bar - 0.005):
                    # 1.30.1: while a game draws, the sensors of the bar are read every 0.5 s too
                    rev = self._ov_rev
                    texts = b.overlay_read(game=bool(fps_in_bar and self._bar_game))
                    self._last_texts, self._last_texts_t = texts, time.monotonic()
                    self._overlay_sampled.emit((rev, b.overlay_view(texts)))
                    # FPS in the bar: 5 times a second while a game draws frames, so the number and
                    # its graph move steadily (the reading itself is cheap - frames are already in
                    # memory). No game (FPS "N/A"): at the normal pace (1.29.0: it was 5 times a
                    # second all day long for a bar that only said N/A)
                    game = fps_in_bar and (texts.get("fps") or ("N/A",))[0] != "N/A"
                    self._bar_game = bool(game)
                    next_bar = now + (self.BAR_FPS_PERIOD if game else max(0.5, float(b.settings["refresh"])))
                if shown:
                    wait = min(wait, max(0.01, next_bar - time.monotonic()))
                b.graph_fast = self._graph_fast and self._ui_visible and not self._covered
                b.graph_away = self._away
                if shown or hud or b.graph_fast:
                    b.fps._show_t = time.time()         # somebody sees the frames: they are asked for quickly
                if hud or b.graph_fast:
                    # the graph overlay: new data once per reading -
                    # once a second, or 4x a second in real time
                    ticked, live = b.hud_tick(), None
                    if ticked:
                        if b.graph_fast and (not self._away or now - self._live_t >= 0.95):      # away (with a real-time graph overlay on): the window gets them once a second
                            live, self._live_t = b.live_view(), now
                    if live is not None or (ticked and hud):
                        self._hud_sampled.emit({"views": b.hud_views() if hud else None, "live": live})
                    wait = min(wait, max(0.01, b._hud_t + b.hud_period() - time.time()))     # when the next one is due
            except Exception:
                Logger.error("qt overlay sampler")
            woken = self._ov_wake.wait(wait)
            self._ov_wake.clear()

    def _hud_wanted(self):
        return any(h.wanted() for h in self.hud_hosts)

    # ---- UI thread: game in front / focus
    def _on_covered(self, covered):
        self.coveredChanged.emit()
        self.tools.pause(not self._ui_visible or covered)
        if not covered:
            self._wake.set()                   # fresh numbers as soon as the game is gone

    @Property(bool, notify=coveredChanged)
    def covered(self):
        """A full-screen program is in front: no chart animation, no window updates."""
        return self._covered

    def setAppActive(self, active):
        """Called by app.py when a Lmonitor window gains / loses the focus."""
        if active:
            self._wake.set()

    # ---- UI thread: data
    HOLD_MS = 620                                # a page that comes in: it is built, then 420 ms of movement
    _held = None

    def _on_sampled(self, data):
        # new numbers for the whole window cost about 20 ms: in the middle of a movement that is a jump. They wait for its end.
        left = self.HOLD_MS - 1000 * (time.monotonic() - self._hurry_t)
        if self._d and left > 0:
            if self._held is None:
                QTimer.singleShot(int(left) + 1, self._let_in)
            self._held = data
            return
        self._held = None
        self._show_sampled(data)

    def _let_in(self):
        data, self._held = self._held, None
        if data is not None:
            self._show_sampled(data)

    def _show_sampled(self, data):
        self._d = data
        self.dashboardChanged.emit()
        self._update_hints()
        self._update_brands()
        if self._hw_tab >= 0 and self._hw_open:
            self._load_hw()

    _ov_rev, _last_texts, _last_texts_t = 0, None, 0.0

    def _on_overlay_sampled(self, got):
        rev, data = got
        if rev == self._ov_rev:         # else read for the settings of before: the next reading is on its way
            self._on_overlay(data)

    def _overlay_now(self):
        """A setting changed: the bar shows its new numbers at once, from what was read last. Until 1.43.0 it kept the ones
        of the look before until the next reading (up to a second: Simple with every number, Custom cut off)."""
        self._ov_rev += 1
        if self.host is None or not self.host.wanted():
            return
        try:
            b = self._b
            texts = dict(b.overlay_model.from_snap(b.telemetry.snap or {}))
            if self._last_texts and time.monotonic() - self._last_texts_t < 3.0:
                texts.update({k: t for k, t in self._last_texts.items() if k not in texts or not (isinstance(t, tuple) and t[0] == "--")})      # "--": not read for the look before
            self._on_overlay(b.overlay_view(texts))
        except Exception:
            Logger.error("qt overlay now")

    def overlayGone(self):
        """An overlay has left the screen: one that waited for its place comes in."""
        for h in [self.host] + list(self.hud_hosts):
            if h is not None:
                h.apply()

    def _on_overlay(self, data):
        if data == self._ov:            # 1.29.0: the same numbers - the bar is not laid out and drawn again
            return
        self._ov = data
        self.overlayChanged.emit()

    # ---- the graph overlay; n = 0
    def _on_hud(self, data):
        if isinstance(data, dict):
            if data["live"] is not None:
                self._live = data["live"]
                self.liveChanged.emit()
            data = data["views"]
        if data is not None:
            self._hud = data
            self.hudChanged.emit()

    @Property("QVariantMap", notify=liveChanged)
    def live(self):
        """The lines of the window's small live charts and the newest readings (4 times a second
        while such a page is on screen, see Backend.live_view)."""
        return self._live

    @Property("QVariantList", notify=hudChanged)
    def huds(self):
        """Charts of the graph overlay (new data once per reading while one is shown)."""
        return self._hud

    @Property("QVariantList", notify=settingsChanged)
    def hudStyles(self):
        """Settings of each graph overlay under the same names (hud_items, hud_size...)."""
        d = self._b.settings.data
        return [{"hud_" + k[len(p):]: v for k, v in d.items() if k.startswith(p)}
                for p in Settings.HUD_PREFIXES]

    @Property("QVariantList", notify=hudStateChanged)
    def hudStates(self):
        """Per overlay: grab (takes the mouse now), rel (place on its screen 0..1)."""
        out = []
        for i in range(len(Settings.HUD_PREFIXES)):
            h = self.hud_hosts[i] if i < len(self.hud_hosts) else None
            try:
                rel = h.rel_place() if h else {"x": 1.0, "y": 0.0}
            except Exception:
                rel = {"x": 1.0, "y": 0.0}
            out.append({"grab": bool(h and h.grab), "rel": rel})
        return out

    @Slot(int, str, "QVariant")
    def setHudSetting(self, n, key, value):
        """key is the plain name ("hud_size"); n picks the overlay."""
        if not (0 <= n < len(Settings.HUD_PREFIXES)) or not key.startswith("hud_"):
            return
        self.setSetting(Settings.HUD_PREFIXES[n] + key[4:], value)

    has_game_icons = False

    @Property(bool, constant=True)
    def gameIcons(self):
        """May GameArt.qml ask for image://gameicon/...? (app.py adds the provider before the window is loaded.)"""
        return self.has_game_icons

    _key_picker = None

    @Property(QObject, constant=True)
    def keyPicker(self):
        """Listens for a new overlay key (components/KeyRow.qml)."""
        if self._key_picker is None:
            from lmonitor.qt.hotkey import KeyPicker
            self._key_picker = KeyPicker(self, self._b)
        return self._key_picker

    _phone = None

    @Property(QObject, constant=True)
    def phone(self):
        """Settings > Phone (qt/phonelink.py)."""
        if self._phone is None:
            from lmonitor.qt.phonelink import PhoneLink
            self._phone = PhoneLink(self._b, self)
        return self._phone

    @Property("QVariantMap", notify=settingsChanged)
    def overlayPlace(self):
        """Where the game bar rests on its screen (0..1 across and down), for the preview."""
        try:
            if self.host is not None and getattr(self.host, "win", None) is not None:
                return self.host.rel_place()
        except Exception:
            Logger.error("overlay place")
        from lmonitor.qt.overlay import OverlayHost
        fx, fy = OverlayHost.place_of(self._b.settings["pos"])
        return {"x": fx, "y": fy}

    @Property("QVariantMap", notify=settingsChanged)
    def overlayPlaces(self):
        """The same for each look of the bar's window: it comes back to its own place when it is picked (OverlayPresets.place)."""
        from lmonitor.qt.overlay import OverlayHost
        s, now, out = self._b.settings.data, self.overlayPlace, {}
        saved, current = s.get("ov_places") or {}, OverlayPresets.window_look(s)
        for look in ("minimal", "custom", "card"):
            p = saved.get(look)
            if look == current or not p:
                out[look] = now
            elif p["pos"] == "custom":
                sc = next((x for x in QGuiApplication.screens() if x.name() == p["monitor"]), QGuiApplication.primaryScreen())
                g, d = sc.geometry(), sc.devicePixelRatio()       # (about: its width is known only when it shows)
                out[look] = {"x": max(0.0, min(1.0, p["x"] / d / max(1, g.width() * 0.85))), "y": max(0.0, min(1.0, p["y"] / d / max(1, g.height() * 0.9)))}
            else:
                fx, fy = OverlayHost.place_of(p["pos"])
                out[look] = {"x": fx, "y": fy}
        return out

    @Property("QVariantList", constant=True)
    def hudCatalog(self):
        return [{"key": k, "title": Hud.ITEMS[k][0], "unit": Hud.ITEMS[k][1]} for k in Hud.ORDER]

    @Property("QVariantList", constant=True)
    def hudThemes(self):
        return [{"key": k, "name": n, "accent": a, "colors": c} for k, n, a, c in Hud.THEMES]

    @Slot(int, str, bool)
    def setHudItem(self, n, key, on):
        if not (0 <= n < len(Settings.HUD_PREFIXES)):
            return
        name = Settings.HUD_PREFIXES[n] + "items"
        items = list(self._b.settings[name])
        if on and key not in items:
            items.append(key)
        elif not on and key in items and len(items) > 1:      # one chart always stays
            items.remove(key)
        if self._b.set_setting(name, items):
            self.settingsTouched()

    def hudShownChanged(self):
        self.hudStateChanged.emit()

    @Slot(int)
    def resetHud(self, n):
        if not (0 <= n < len(Settings.HUD_PREFIXES)):
            return
        p = Settings.HUD_PREFIXES[n]
        for k, v in Settings.DEFAULTS.items():
            if k.startswith(p) and k != p + "on":        # shown or not stays as it is
                self._b.set_setting(k, v)
        self.settingsTouched()

    # ---- Your PC (Home): which parts this PC has. Detected once on a worker thread; this
    # only looks every second until it is there (then the timer stops).
    _layout_v, _layout_timer = None, None

    @Property("QVariantMap", notify=layoutChanged)
    def hardwareLayout(self):
        if self._layout_v is None:
            self._layout_v = {"ready": False}
            # no signal from inside the getter: the binding reading it would run again at once
            # ("Binding loop detected for property hw" in the intro)
            self._layout_poll(emit=False)
        return self._layout_v

    def _layout_poll(self, emit=True):
        try:
            v = self._b.hardware_layout()
        except Exception:
            Logger.error("qt hardware layout")
            v = {"ready": True, "kind": "unknown", "failed": True}
        if v.get("ready") and not v.get("again"):       # "again": read once more, a fuller one follows
            if self._layout_timer is not None:
                self._layout_timer.stop()
            if v is not self._layout_v:
                self._layout_v = v
                if emit:
                    self.layoutChanged.emit()
            return
        if v.get("ready") and v is not self._layout_v:
            self._layout_v = v
            if emit:
                self.layoutChanged.emit()
        if self._layout_timer is None:
            self._layout_timer = QTimer(self)
            self._layout_timer.setInterval(500)
            self._layout_timer.timeout.connect(self._layout_poll)
        self._layout_timer.start()

    _yp_pages = 0

    @Slot(bool)
    def setYourPcOpen(self, on):
        """The Your PC page is on screen: its live part readings are added to the data."""
        # counted: a page that is left is destroyed after the next one has opened (Home -> Hardware),
        # so a plain switch was turned off again by the old page and the new one got no readings
        self._yp_pages = max(0, self._yp_pages + (1 if on else -1))
        self._b.yourpc_open = self._yp_pages > 0
        if on:
            self._wake.set()

    @Slot(bool)
    def setRamOpen(self, on):
        """The RAM is open on the Your PC page: who holds it is looked up only then."""
        self._b.ram_open = bool(on)
        if on:
            self._wake.set()

    # ---- What's new: shown once after an update (components/Tour.qml)
    _wn = None

    @Property("QVariantMap", constant=True)
    def whatsNew(self):
        if self._wn is None:
            try:
                self._wn = self._b.whats_new() or {}
            except Exception:
                Logger.error("whats new")
                self._wn = {}
        return self._wn

    @Property("QVariantMap", constant=True)
    def whatsNewLatest(self):
        """The newest What's new, for Settings and About."""
        from lmonitor.engine import AppInfo, WhatsNew
        return WhatsNew.latest(AppInfo.VERSION)

    @Property("QVariantList", constant=True)
    def tourSteps(self):
        from lmonitor.engine import WhatsNew
        return WhatsNew.tour()

    @Slot()
    def whatsNewDone(self):
        """The welcome, the tour or What's new was closed: neither comes by itself again (also not after Settings > Reset)."""
        self._b.whats_new_seen()
        if self._b.set_setting("onboard", "done"):
            self.settingsTouched()

    # ---- network usage (Home > Network): Windows' own records, read when the view opens
    @Property("QVariantMap", notify=netUsageChanged)
    def netUsage(self):
        return self._nu_view

    def _nu_build(self):
        n = self._nu
        try:
            self._nu_view = self._b.net_usage_view(n["days"], n["day"], n["hour"], n.get("part", -1))
        except Exception:
            Logger.error("network usage view")
            self._nu_view = {"state": "error", "error": "Details are in the file error.log."}
        n["seen"], n["t"], n["lang"] = self._b.net_usage.version, time.monotonic(), self._b.settings["language"]
        self.netUsageChanged.emit()

    def _nu_poll(self):
        if not getattr(self, "_ui_visible", True) or getattr(self, "_covered", False):
            return                              # nobody sees the page
        nu = self._b.net_usage
        # Windows adds to its records about once an hour. A read that failed waits as long: it was started again at once, for ever
        if nu.loaded and time.time() - max(nu.loaded, nu.tried) > 3600:
            nu.refresh()
        # (the page stays open: today's number goes on, at the pace of Home's, 1.41.1)
        # ... and the day names follow the language at once
        if self._b.net_usage.version != self._nu["seen"] or self._b.settings["language"] != self._nu.get("lang") or time.monotonic() - self._nu.get("t", 0) >= self._b.TODAY_EVERY:
            self._nu_build()

    @Slot(bool)
    def setNetUsageOpen(self, on):
        if on:
            self._b.net_usage.refresh()
            self._nu_build()
            self._nu_timer.start()
        else:
            self._nu_timer.stop()

    @Slot()
    def netUsageRefresh(self):
        self._b.net_usage.refresh(force=True)
        self._nu_build()
        self._nu_timer.start()

    @Slot(int)
    def netUsageRange(self, days):
        self._nu.update(days=days, day=None, hour=-1, part=-1)
        self._nu_build()

    @Slot(float)
    def netUsageDay(self, start):
        bars = self._nu_view.get("bars") or [{}]
        self._nu.update(day=None if start == bars[-1].get("start") else start, hour=-1, part=-1)       # today stays "today" after midnight
        self._nu_build()

    @Slot(int)
    def netUsagePart(self, part):
        """One part of the chosen day (0-3: Backend.DAY_PARTS); the same again = the whole day."""
        self._nu.update(part=-1 if part == self._nu.get("part", -1) else part, hour=-1)
        self._nu_build()

    @Slot(int)
    def netUsageHour(self, hour):
        self._nu["hour"] = -1 if hour == self._nu["hour"] else hour     # a second click: whole day
        self._nu_build()

    # ---- window look (Personalize)
    @Property("QVariantList", constant=True)
    def uiScales(self):
        return list(Theme.UI_SCALES)


    @Property("QVariantMap", notify=dashboardChanged)
    def dashboard(self):
        return self._d

    @Property("QVariantMap", notify=overlayChanged)
    def overlay(self):
        return self._ov

    @Property(str, constant=True)
    def version(self):
        return self._b.version()

    def addQmlError(self, text):
        """QML load / runtime errors: shown in the window and kept in error.log."""
        self._qml_errors = (self._qml_errors + [text])[-8:]
        try:
            self.qmlErrorsChanged.emit()
        except RuntimeError:                # the program is closing: the bridge is already gone
            return
        Logger.error("qml", text)

    @Property(str, notify=qmlErrorsChanged)
    def qmlErrors(self):
        return "\n\n".join(self._qml_errors)

    @Property(int, constant=True)
    def interval(self):
        """Milliseconds between samples (the charts slide over this time)."""
        return self._b.interval_ms()

    @Slot(bool)
    def setGraphFast(self, on):
        """A page shows real-time charts (4 readings a second while it is visible)."""
        self._graph_fast = bool(on)
        self._ov_wake.set()

    _away, _live_t = False, 0.0

    @Slot(bool)
    def setAway(self, on):
        """Another program is in front of the window for a while (Main.qml `away`)."""
        self._away = bool(on)
        self._ov_wake.set()

    # ---- performance charts
    @Slot(int, result="QVariantMap")
    def graphs(self, seconds):
        return self._b.graph_series(seconds)

    # ---- hardware page (cached telemetry rows)
    @Property("QStringList", constant=True)
    def hardwareTabs(self):
        return [n for n, _ in HW_TABS]

    @Property("QVariantList", notify=hardwareChanged)     # [column, column] of sections
    def hardware(self):
        return self._hw

    @Slot(int, bool)
    def openHardware(self, tab, opened):
        self._hw_open = opened
        self._hw_tab = max(0, min(tab, len(HW_TABS) - 1))
        if opened:
            self._load_hw()

    def _load_hw(self):
        try:
            cols = self._b.hardware_sections(self._hw_tab)
        except Exception:
            Logger.error("qt hardware")
            cols = [[], []]
        if cols != self._hw:
            self._hw = cols
            self.hardwareChanged.emit()

    # ---- settings
    @Property("QVariantMap", notify=settingsChanged)
    def settings(self):
        if self._set_cache is None:                  # built once per change
            d = self._b.settings_view()
            d["font_resolved"] = self.resolveFont(d["font"])
            self._set_cache = d
        return self._set_cache

    # 1.41.1: the Overlay page's previews are fixed: sample numbers in the user's choice, order, colours and charts.
    # Worked out again only when a setting changes, and told to the page only when the result is another one.
    _smp_bars = _smp_huds = None

    def _sample(self, what):
        try:
            return self._b.sample_bars() if what == "bars" else self._b.sample_huds()
        except Exception:
            Logger.error("overlay samples")
            return {} if what == "bars" else [dict(self.HUD_EMPTY)]

    @Slot()
    def refreshSamples(self):
        """A setting changed / the page opens (the parts' brand colours are known only after the first reading)."""
        if self._smp_bars is not None:
            new = self._sample("bars")
            if new != self._smp_bars:
                self._smp_bars = new
                self.sampleBarsChanged.emit()
        if self._smp_huds is not None:
            new = self._sample("huds")
            if new != self._smp_huds:
                self._smp_huds = new
                self.sampleHudsChanged.emit()

    @Property("QVariantMap", notify=sampleBarsChanged)
    def sampleBars(self):
        if self._smp_bars is None:
            self._smp_bars = self._sample("bars")
        return self._smp_bars

    @Property("QVariantList", notify=sampleHudsChanged)
    def sampleHuds(self):
        if self._smp_huds is None:
            self._smp_huds = self._sample("huds")
        return self._smp_huds

    # the only thing the Overlay page takes from the readings: which ones a game's overlay cannot get here, and safe
    # mode - told when it changes, not with every reading
    _ov_hints = {"gaps": [], "safe": {"active": False, "game": ""}}

    def _update_hints(self):
        d, gaps = self._d, []
        can = d.get("can") or {}                # Backend.readable: the tour's last card asks the same
        if d.get("ready"):
            gaps = [{"k": k, "t": t} for k, t in (("cpu", "CPU temperature"), ("gpu", "GPU temperature"), ("fps", "FPS"))
                    if can.get(k) == "missing"]
        safe = d.get("safe") or {}
        new = {"gaps": gaps, "safe": {"active": bool(safe.get("active")), "game": safe.get("game") or ""}}
        if new != self._ov_hints:
            self._ov_hints = new
            self.overlayHintsChanged.emit()

    @Property("QVariantMap", notify=overlayHintsChanged)
    def overlayHints(self):
        return self._ov_hints

    # the makers' colours of the processor and the graphics card (1.43.0), known a moment after the start
    _brands = {"cpu": ["", ""], "gpu": ["", ""]}

    def _update_brands(self):
        new = self._b.brands()
        if new != self._brands:
            self._brands = new
            self.brandsChanged.emit()
            self.refreshSamples()

    @Property("QVariantMap", notify=brandsChanged)
    def brands(self):
        return self._brands

    @Property("QVariantList", constant=True)
    def groups(self):
        return [{"name": g, "items": [{"key": k, "label": l} for k, l, _ in items]}
                for g, items in Metrics.GROUPS]

    @Property("QVariantMap", notify=settingsChanged)
    def ui(self):
        if self._ui_cache is None:                   # built once per change
            self._ui_cache = self._b.ui_style()
        return self._ui_cache

    @Property("QVariantList", notify=settingsChanged)
    def uiAccents(self):
        """The accent choices in the colors of the current mode."""
        light = bool(self._b.ui_style().get("light", True))
        return [{"key": k, "name": n, "hex": lt if light else dk} for k, n, dk, lt in Theme.UI_ACCENTS]

    @Property(str, notify=settingsChanged)
    def overlayPreset(self):
        """The Overlay page's preset: minimal / custom / card / graph (the look whose settings are shown)."""
        return self._b.overlay_preset()

    @Property(bool, notify=settingsChanged)
    def overlayOn(self):
        """The Overlay page's one switch: the bar, the card or the graph overlay is on."""
        return bool(self._b.settings.data.get("on")) or bool(self._b.settings.data.get("hud_on"))

    @Slot(str)
    def setOverlayPreset(self, key):
        if self._b.set_overlay_preset(key):
            self.settingsTouched()

    @Slot(str)
    def keepOverlayPreset(self, key):
        """The Overlay page is left with a pick on its way: the look changes once the page is gone. A change makes the page's rows anew, and
        the old ones, not yet cleared away, would ask for a page that is not there (an error for each: the error report opened)."""
        QTimer.singleShot(300, self, lambda: self.setOverlayPreset(key))

    def nextOverlayLook(self):
        """The key for the next look (OverlayHost.press_look)."""
        if self._b.next_overlay_look():
            self.settingsTouched()

    @Property("QVariantMap", notify=settingsChanged)
    def overlayParts(self):
        """{"bar", "dash", "graph"}: which overlays are on (the sidebar's switches)."""
        return self._b.overlays_on()

    @Slot(str, bool)
    def setOverlayPart(self, key, on):
        if self._b.set_overlay_part(key, on):
            self.settingsTouched()

    @Slot(bool)
    def setOverlayOn(self, on):
        if self._b.set_overlay_on(on):
            self.settingsTouched()

    # ---- the welcome and the guided tour (components/Tour.qml): a new install only
    @Property(bool, notify=settingsChanged)
    def onboardPending(self):
        return self._b.settings["onboard"] == "pending"

    # ---- 1.41.0: report a new error - the person reads the whole text first, GitHub opens only on a click
    @Slot(result=str)
    def errorReportText(self):
        return self._b.err_body

    @Slot()
    def errorReportOpen(self):
        try:
            QDesktopServices.openUrl(QUrl(self._b.error_url()))
            self._b.error_seen()
        except Exception:
            Logger.error("error report open")

    @Slot()
    def errorReportDismiss(self):
        try:
            self._b.error_seen()
        except Exception:
            Logger.error("error report dismiss")

    def resolveFont(self, want):
        if self._fonts is None:
            self._fonts = {f.lower(): f for f in QFontDatabase.families()}
        have = self._fonts
        for name in (want,) + self.FALLBACK_FONTS:
            if str(name).lower() in have:
                return have[str(name).lower()]
        return want

    @Property("QStringList", notify=screensChanged)
    def screens(self):
        return self.host.screen_names() if self.host else []

    @Property("QStringList", notify=screensChanged)
    def screenLabels(self):
        """The displays of `screens`, in the same order, with names for people."""
        return self.host.screen_labels() if self.host else []

    @Property("QVariantList", notify=screensChanged)
    def screenHz(self):
        """The refresh rates of `screens`, in the same order (QML's Screen does not tell it)."""
        return self.host.screen_hz() if self.host else []

    @Slot(float)
    def pace(self, hz):
        """The window is on a screen of hz refreshes a second, or Lite mode / Power saver changed."""
        from lmonitor.qt import pace
        self._usual, self._quick = pace.step_ms(hz, self.lowEnd), pace.quick_ms(hz, self.lowEnd)
        self._set_step(self._usual)

    def _set_step(self, ms):
        from lmonitor.qt import pace
        self._step = ms
        pace.set_step(ms)
        self._gate_step()

    QUICK_FOR = 700                              # ms: a page is built and comes in, a menu opens
    _usual = _quick = 16
    _calm_down, _hurry_t = None, -9.0

    def hurry(self):
        """A click, a key, the wheel in the window: what moves now moves in shorter steps, then the usual ones come back."""
        if self._calm_down is None:
            self._calm_down = QTimer(self)
            self._calm_down.setSingleShot(True)
            self._calm_down.timeout.connect(lambda: self._set_step(self._usual))
        if not self._calm_down.isActive():       # (from the first one: turning the wheel for long does not hold the numbers back)
            self._hurry_t = time.monotonic()
        self._calm_down.start(self.QUICK_FOR)
        if self._quick < self._usual and self._step != self._quick:
            self._set_step(self._quick)

    gate = None                                  # qt/gate.py, set by qt/app.py: one picture for each beat
    ov_gate = None                               # the same for the window of the bar / the dashboard
    _step = 16

    def _gate_step(self):
        if self.gate is not None:
            self.gate.step = self._step
        if self.ov_gate is not None:
            self.ov_gate.step = self._step

    touched = Signal()                           # from qt/gate.py

    def calm(self):
        """Nothing moves by itself: Lite mode, Animations > Power saver, or switched off in Windows (Main.qml's `calm`)."""
        s = self.settings
        return s.get("ui_solid") is True or s.get("motion") == "saver" or s.get("sys_anim") is False

    def settingsTouched(self):
        self._set_cache = self._ui_cache = None
        self._overlay_now()
        self._ov_wake.set()                      # an overlay / chart may have been switched on; after _overlay_now: a reading begun before it is thrown away
        self.settingsChanged.emit()
        if not (core.WINDOW and self._save.isActive()):      # beside the core: at most that long after the first change, not after the last
            self._save.start()
        if self.host:
            self.host.settingsChanged()
        for h in self.hud_hosts:
            h.settingsChanged()
        if self.hud_hosts:
            self.hudStateChanged.emit()
        if getattr(self._b, "idle", True):
            self._wake.set()                 # the sampler runs slowly: it may need to be faster now

    # ---- warnings (see engine.Alerts)
    def _on_alerts(self, new):
        fa = self._b.settings["language"] == "fa"
        for a in new:
            title, tip = (Alerts.FA.get(a["key"], (a["title"], a["tip"])) if fa else (a["title"], a["tip"]))
            self.alertRaised.emit(title, tip)
        self.alertsChanged.emit()

    @Property("QVariantMap", notify=alertsChanged)
    def alerts(self):
        al, seen, rec = self._b.alerts, set(), []
        now = set(al.active)
        for a in list(al.recent):               # the newest first: only that one of a kind can still be going on
            rec.append({"key": a["key"], "title": a["title"], "tip": a["tip"], "open": a["key"] in now and a["key"] not in seen,
                        "when": time.strftime("%H:%M", time.localtime(a["t"]))})
            seen.add(a["key"])
        return {"on": bool(self._b.settings["alerts_on"]), "recent": rec, "open": len(now)}

    @Slot(bool)
    def setAlertsOn(self, on):
        self._b.set_setting("alerts_on", bool(on))
        self.settingsTouched()
        self.alertsChanged.emit()

    def _cool_reminder(self):
        """Every three months, when switched on (Cooling test page): a calm message next to the clock."""
        if self._b.cooling_due():
            self._save.start()                  # when it last reminded
            fa = self._b.settings["language"] == "fa"
            self.trayInfo.emit("وقت آزمون خنک‌کننده است" if fa else "Time for a cooling test",
                               "سه ماه گذشته است. یک آزمون تازه نشان می‌دهد کامپیوترت هنوز به همان خنکی می‌ماند یا نه." if fa else
                               "Three months have passed. A new test shows whether this PC still stays as cool.")

    @Slot(result=bool)
    def clearHistory(self):
        """-> is all of it gone? (a file another program holds may stay)"""
        done = self._b.clear_history()
        self.tools._bump("sessions")
        self.tools._bump("reports")
        self.dashboardChanged.emit()
        return len(done) == 3

    @Slot()
    def openDataFolder(self):
        from lmonitor.engine import Paths
        os.makedirs(Paths.CFG_DIR, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(Paths.CFG_DIR))

    # ---- every game keeps its own overlay settings
    @Property("QVariantMap", notify=settingsChanged)
    def gameProfile(self):
        return self._b.game_profile()

    @Slot(str)
    def forgetGame(self, exe):
        """The Overlay page: this game uses the normal overlay settings again."""
        self._b.forget_game(exe)
        self.settingsTouched()

    @Slot(str, "QVariant")
    def setSetting(self, key, value):
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        if self._b.set_setting(key, value):
            self.settingsTouched()
            if key in ("motion", "ui_solid"):
                self.powerChanged.emit()         # Power saver / Lite mode: 30 steps a second

    @Slot(str, bool)
    def setShow(self, key, on):
        if self._b.set_show(key, on):
            self.settingsTouched()

    @Slot(str, int)
    def moveGroup(self, name, d):
        order = self._b.settings["order"]
        g = list(order["groups"])
        if name in g:
            i = g.index(name)
            j = max(0, min(len(g) - 1, i + d))
            if self._b.overlay_preset() == "minimal":        # its four lines only: the hidden ones do not count as a place
                four = [x for x in g if x in ("FPS", "GPU", "CPU", "RAM")]
                j = g.index(four[max(0, min(3, four.index(name) + d))]) if name in four else i
            g[i], g[j] = g[j], g[i]
            self._b.set_order(dict(order, groups=g))
            self.settingsTouched()

    @Slot()
    def resetSettings(self):
        self._b.reset_settings()
        self.settingsTouched()

    # ---- overlay host
    @Property(bool, notify=movingChanged)
    def moving(self):
        """The bar / dashboard can be dragged right now (overlay.py, _Drag)."""
        return bool(self.host and self.host.grab)

    def app_front(self):
        """Is Lmonitor's own window the one in front? Only then an overlay takes the mouse. (Two cheap looks.)"""
        return self._ui_visible and not self.blocked and WinApi.foreground_pid() == os.getpid()

    @Slot(bool)
    def setUiVisible(self, visible):
        """The main window is minimized / hidden: stop preparing data for it."""
        if visible != self._ui_visible:
            self._ui_visible = bool(visible)
            self.tools.pause(not self._ui_visible or self._covered)
            if visible:
                self._wake.set()
                self._trim_once.stop()
                self._fonts_soon()               # drawn again after a while: the fonts came back with it (750 MB, seen 2026-12-27)
            else:
                self._trim_once.start()          # closed / minimized: give the RAM back

    # ---- memory while only the tray / overlays run (see WinApi.trim_memory)
    TRIM_AFTER_MS = 4000                         # after the window was closed
    TRIM_EVERY_MS = 5 * 60 * 1000                # then now and then, if it grew again
    TRIM_ABOVE_MB = 60

    SWEEP_EVERY_MS = 30000
    collect = None                               # the QML engine's collectGarbage (set by app.py)

    def _sweep(self):
        """Every new reading leaves used-up values behind in QML. Its own collector counts only the small JavaScript part of them,
        not the Qt memory they hold, and came far too late: +15 MB a minute with the window open (measured 2026-12-27).
        So it is asked twice a minute, never in the middle of a movement, and not while nothing of Lmonitor is drawn."""
        if self.collect is None or not (self._ui_visible or self._hud_wanted() or (self.host is not None and self.host.wanted())):
            return
        left = self.HOLD_MS - 1000 * (time.monotonic() - self._hurry_t)
        if left > 0:
            QTimer.singleShot(int(left) + 200, self, self._sweep)
            return
        self.collect()

    FONTS_AT_MS = (5000, 15000, 45000)           # after the start / the window came back: by then the texts are drawn

    def _fonts_soon(self):
        for ms in self.FONTS_AT_MS:
            QTimer.singleShot(ms, self, self._drop_fonts)

    def _drop_fonts(self):
        """The fonts Qt opened and nobody reads leave the RAM (WinApi.release_fonts, ~35 ms on a thread of its own)."""
        threading.Thread(target=WinApi.release_fonts, name="fonts", daemon=True).start()

    def _trim(self, only_if_big=False):
        if self._ui_visible:
            if only_if_big:
                self._drop_fonts()               # the window is open: only the font files, nothing it needs
            return
        if only_if_big and (WinApi.memory_mb() or 0) < self.TRIM_ABOVE_MB:
            return
        WinApi.trim_memory()

    @Slot(int)
    def dragStart(self, slot):
        """The mouse button went down on an overlay: -1 = the bar / dashboard, else a graph overlay."""
        host = self.host if slot < 0 else (self.hud_hosts[slot] if slot < len(self.hud_hosts) else None)
        if host:
            host.dragStart()

