"""Starts the Qt window. Dev run:  python -m lmonitor.qt"""
import ctypes
import json
import os
import sys
import time
from ctypes import wintypes

from PySide6.QtCore import Qt, QUrl
from PySide6.QtCore import QTimer
from PySide6.QtGui import QAction, QIcon, QWindow
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon
from PySide6.QtQml import QQmlApplicationEngine

from lmonitor import core


def qml_dir():
    if getattr(sys, "frozen", False):              # PyInstaller build
        base = os.path.join(sys._MEIPASS, "lmonitor", "qt")
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, "qml")


def _fail(text):
    """Show the error where a double-clicked program can be seen."""
    try:
        d = os.path.join(os.environ.get("APPDATA", "."), "Lmonitor")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "qt_error.log"), "a", encoding="utf-8") as f:
            f.write(text + "\n")
    except Exception:
        pass
    print(text)
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, text[-1500:], "Lmonitor (Qt) error", 0x10)
    except Exception:
        pass


def pipeline_cache():
    """Qt keeps the compiled graphics pipelines (shapes, effects) in a file and loads them at the
    next start (QSG_RHI_PIPELINE_CACHE_*, Qt 6.5+), so they are not built again at every start.
    The user's own setting wins."""
    try:
        from lmonitor.engine import Paths
        base = os.environ.get("LOCALAPPDATA") or os.path.dirname(Paths.CFG_DIR)
        folder = os.path.join(base, "Lmonitor", "cache")
        os.makedirs(folder, exist_ok=True)
        f = os.path.join(folder, "qsg_pipelines.bin")
        os.environ.setdefault("QSG_RHI_PIPELINE_CACHE_SAVE", f)
        if os.path.isfile(f):
            os.environ.setdefault("QSG_RHI_PIPELINE_CACHE_LOAD", f)
    except Exception:
        pass


def main():
    if "--gpu-load" in sys.argv:       # 1.41.0: the cooling test's graphics card load (qt/gpuload.py), its own process
        from lmonitor.qt.gpuload import run
        return run(sys.argv)
    try:
        return _run()
    except SystemExit:
        raise
    except BaseException:
        import traceback
        _fail(traceback.format_exc())
        return 1


def _last_game(bridge):
    """The Sessions page with the newest finished game (not the one that is played now)."""
    ids = [int(s["id"]) for s in bridge._b.session_store.list()]
    if ids:
        bridge.tools.sessionWanted(ids[0])          # (list(): newest first)
        bridge.tools.sessionAsked.emit()
    bridge.pageRequested.emit("Sessions")


def _make_tray(app, win, bridge, backend, ico):
    """Icon next to the clock: open the window, the last game, the PC check, exit."""
    if not QSystemTrayIcon.isSystemTrayAvailable():
        return None
    from lmonitor.engine import Paths, Theme
    own = QIcon(os.path.join(Paths.ICON_DIR, "tray_light.ico" if Theme.windows_light("SystemUsesLightTheme") else "tray_dark.ico"))
    tray = QSystemTrayIcon(ico if own.isNull() else own, app)
    tray.setToolTip("Lmonitor")
    menu = QMenu()
    a_open = QAction("Open Lmonitor", menu)
    a_last = QAction("Last game's report", menu)
    a_slow = QAction("Why is my PC slow?", menu)
    a_exit = QAction("Exit", menu)
    menu.addAction(a_open)
    menu.addAction(a_last)
    menu.addAction(a_slow)
    menu.addSeparator()
    menu.addAction(a_exit)
    # the menu speaks the window's language (1.29.0; it was English only)
    TEXTS = {"fa": ("باز کردن Lmonitor", "گزارش آخرین بازی", "چرا کامپیوترم کند است؟", "خروج"),
             "en": ("Open Lmonitor", "Last game's report", "Why is my PC slow?", "Exit")}

    def menu_texts():
        t = TEXTS.get(backend.settings["language"], TEXTS["en"])
        for a, s in zip((a_open, a_last, a_slow, a_exit), t):
            a.setText(s)

    def show_window():
        if win.visibility() == QWindow.Visibility.Minimized:       # back as it was: a maximized window does not come back small
            win.setWindowStates(win.windowStates() & ~Qt.WindowState.WindowMinimized)
        else:
            win.show()
        win.raise_()
        win.requestActivate()

    a_open.triggered.connect(show_window)
    a_last.triggered.connect(lambda: (show_window(), _last_game(bridge)))
    told = []
    a_exit.triggered.connect(lambda: (told.append(1), app.quit()))      # (no "still on" message while it closes)

    def why_slow():                    # the PC check, started at once: "right now" is its first answer
        show_window()
        bridge.pageRequested.emit("PC check")
        bridge.tools.pcCheck()
    a_slow.triggered.connect(why_slow)
    menu.aboutToShow.connect(menu_texts)
    tray.activated.connect(lambda r: show_window() if r in (
        QSystemTrayIcon.ActivationReason.Trigger,
        QSystemTrayIcon.ActivationReason.DoubleClick) else None)
    tray.setContextMenu(menu)
    tray.show()
    app._tray_menu = menu              # keep references alive

    def on_visibility(_v=None):
        if not win.isVisible() and not told:
            told.append(1)
            fa = backend.settings["language"] == "fa"
            tray.showMessage("Lmonitor", "Lmonitor همین‌جا روشن است. برای باز کردن روی آیکون بزن و برای خروج راست‌کلیک کن." if fa else
                             "Lmonitor is still on, here. Click the icon to open it. Right-click to exit.", QSystemTrayIcon.MessageIcon.Information, 4000)
    win.visibleChanged.connect(on_visibility)
    return tray


SMALL_MS = 3000                    # so long the window waits after it was made small (a slip of the hand costs nothing)


class _Placement(ctypes.Structure):
    _fields_ = [("length", wintypes.UINT), ("flags", wintypes.UINT), ("show", wintypes.UINT), ("small", wintypes.POINT),
                ("big", wintypes.POINT), ("rect", wintypes.RECT)]


def _placement(hwnd):
    """[1 = it was maximized, left, top, right, bottom] of a window made small: where Windows would put it back."""
    p = _Placement(length=ctypes.sizeof(_Placement))
    if not ctypes.windll.user32.GetWindowPlacement(wintypes.HWND(hwnd), ctypes.byref(p)):
        return None
    return [1 if p.flags & 2 else 0, p.rect.left, p.rect.top, p.rect.right, p.rect.bottom]


def _place(hwnd, w):
    """That place again, still unseen. (A screen that is gone meanwhile: Windows moves the window onto one that is there.)"""
    if isinstance(w, list) and len(w) == 5 and all(type(v) is int for v in w) and w[3] - w[1] > 200 and w[4] - w[2] > 200:
        p = _Placement(length=ctypes.sizeof(_Placement), rect=wintypes.RECT(*w[1:]))
        ctypes.windll.user32.SetWindowPlacement(wintypes.HWND(hwnd), ctypes.byref(p))


def _cloak(hwnd, on):
    """The window is there but Windows does not show it yet (it is white until Qt has drawn its first picture)."""
    try:
        v = wintypes.BOOL(on)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(wintypes.HWND(hwnd), 13, ctypes.byref(v), 4)      # DWMWA_CLOAK
    except Exception:
        pass


def piecewise(app, engine):
    """1.45.0: the first page of a window that comes back is built in steps of 10 ms, and between two of them the window draws. Left to
    itself Qt takes 5 ms of every picture for it, and the page would be there late."""
    win = engine.rootObjects()[0]
    t = app._pieces = QTimer(app)
    t.setInterval(0)
    began = time.monotonic()

    def step():
        c = engine.incubationController()
        if c is None or not win.property("building") or time.monotonic() - began > 10:
            t.stop()
        elif win.isVisible():
            c.incubateFor(10)
    t.timeout.connect(step)
    t.start()


def _beside_core(app, win, bridge):
    """1.45.0: the window beside LmonitorCore. Closed, it ends completely; the core's icon opens it again."""
    from PySide6.QtCore import QObject, Signal
    from lmonitor.engine import Paths

    class Calls(QObject):
        said = Signal(str)                      # the waiting thread -> the window's thread

    def front():
        if win.visibility() == QWindow.Visibility.Minimized:
            win.setWindowStates(win.windowStates() & ~Qt.WindowState.WindowMinimized)
        else:
            win.show()
        win.raise_()
        win.requestActivate()

    def slow():
        bridge.pageRequested.emit("PC check")
        bridge.tools.pcCheck()
    pages = {"Slow": slow, "Last": lambda: _last_game(bridge), "Pair": lambda: bridge.pageRequested.emit("Phone")}      # the menu beside the clock

    def said(what):
        if what == "Key":
            bridge.setOverlayOn(not bridge.overlayOn)
        elif what == "Look":
            bridge.nextOverlayLook()
        elif what == "Place":                   # an overlay was dragged: its new place belongs to the settings (or to the game's own)
            place = core.dropped(os.path.join(Paths.CFG_DIR, "core_place.json"))
            if place and bridge._b.set_many(place):
                bridge.settingsTouched()
        elif what == "Wish":                    # a phone changed the overlay (phone.h): the settings are this window's while it is open
            from lmonitor.qt import phonelink
            wish = phonelink.wish()
            if "look" in wish:
                bridge.setOverlayPreset(wish["look"])
            if "on" in wish:
                bridge.setOverlayOn(wish["on"])
        elif what == "Quit":
            app.quit()
        else:
            front()
            if what in pages:
                pages[what]()
    app._core = Calls()
    app._core.said.connect(said)
    calls = app._core_calls = core.Calls(app._core.said.emit)
    calls.start()
    app.aboutToQuit.connect(calls.stop)
    b = bridge._b
    later = QTimer(app)
    later.setInterval(2000)

    def busy():
        """Something the person started still works."""
        return bool(b.cooling_test.state == "running" or b.watch.cur is not None or b.watch.want or b.optimizer.busy or b.storage.busy)

    def end():
        """At once: what the person has is saved, the programs and trace sessions of the window are ended. Waiting for the threads, the
        sensor library and Qt took seconds, and until then a click could not open the window again. Windows takes back the rest."""
        for step in (bridge.leave, calls.stop):
            try:
                step()
            except Exception:
                from lmonitor.engine import Logger
                Logger.error("window end")
        k = ctypes.WinDLL("kernel32")
        k.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
        k.TerminateProcess(wintypes.HANDLE(-1), 0)

    def closed(_v=None):
        """The window was closed: the end - unless something still works (it is brought to its end first)."""
        if win.isVisible():
            later.stop()
        elif busy():
            later.start()
        else:
            end()
    later.timeout.connect(closed)
    win.visibleChanged.connect(closed)

    # Made small, it ends as well, a moment later. A window that has drawn and then waits unseen keeps its hold on the graphics card
    # (Qt's simple drawing loop never lets go of it), and NVIDIA's driver then kept the next game at a third of its clock. The core
    # keeps the button in the taskbar; a click opens the window again where it was (core.keep_place, Main.qml `backPage`).
    small = QTimer(app)
    small.setSingleShot(True)

    def sized(_v=None):
        if win.visibility() == QWindow.Visibility.Minimized:
            small.start(SMALL_MS)
        else:
            small.stop()

    def rest():
        if win.visibility() != QWindow.Visibility.Minimized:
            return
        if busy() or b.reports.busy or bridge.update["state"] in ("downloading", "ready") or bridge.blocked or not core.alive():
            small.start(2000)
            return
        try:
            d = json.loads(win.leaving())
        except Exception:
            d = {}
        d["window"] = w = _placement(int(win.winId()))
        d.update(zip(("max", "left", "top", "right", "bottom"), w or ()))      # for the core: it stands in until the new window has drawn
        d["colour"] = win.color().rgb() & 0xFFFFFF
        if core.keep_place(os.path.join(Paths.CFG_DIR, "core_back.json"), d):
            core.tell("Small")
            win.hide()                          # -> closed() -> the end
    small.timeout.connect(rest)
    win.visibilityChanged.connect(sized)
    if bridge.back:
        hwnd, pictures = int(win.winId()), []
        _place(hwnd, bridge.back.get("window"))
        _cloak(hwnd, True)

        def drew():                             # the second picture: the first one is only on its way to the screen
            pictures.append(1)
            if len(pictures) == 1:
                win.update()
            else:
                win.frameSwapped.disconnect(drew)
                _cloak(hwnd, False)
        win.frameSwapped.connect(drew)
        QTimer.singleShot(3000, lambda: _cloak(hwnd, False))      # whatever happens
        front()
        if (bridge.back.get("window") or [0])[0]:
            win.showMaximized()
    asked = {"PC check": "Slow", "Sessions": "Last", "Phone": "Pair"}.get(core.start_page())
    if asked:
        QTimer.singleShot(600, pages[asked])


def _run():
    from lmonitor.engine import WinApi
    from lmonitor.backend import Backend
    from lmonitor.qt.bridge import Bridge
    from lmonitor.qt.overlay import OverlayHost
    WinApi.setup()
    WinApi.above_normal()              # see WinApi.above_normal: FurMark froze the overlays (beside the core: until a game is in front, bridge._game_check)
    if "--no-admin" in sys.argv:       # dev run: UI only, no CPU temperature
        WinApi.admin = WinApi.is_admin()
    else:
        WinApi.ensure_admin()          # sensors need admin (same as the Tk app)
    WinApi.single_instance()           # a second copy just exits (same as the Tk app)
    from lmonitor.qt import gpu_pick
    gpu_note = gpu_pick.apply()        # draw on the screen's GPU, not the game's GPU
    if getattr(sys, "frozen", False):  # MSI Afterburner / RivaTuner: do not hook Lmonitor
        from lmonitor.engine import RivaTuner, Logger
        rt = RivaTuner.exclude(os.path.basename(sys.executable))
        RivaTuner.exclude("LmonitorCore.exe")
        if rt not in ("excluded", "already", "no rtss"):
            Logger.error("rivatuner profile", rt)
    pipeline_cache()                   # graphics pipelines built once, not at every start
    # no real graphics card (only Windows' software adapter): Qt's own software renderer redraws
    # only what changed - Direct3D on the software adapter redrew the whole window every frame
    # (measured on 2 cores: both busy for a still Home page).
    try:
        if not os.environ.get("QT_QUICK_BACKEND") and not gpu_pick.real_gpu():
            os.environ["QT_QUICK_BACKEND"] = "software"
    except Exception:
        pass
    if core.WINDOW and os.environ.get("QT_QUICK_BACKEND") != "software":
        gpu_pick.ready_ahead()
    from lmonitor.qt import pace
    pace.prepare()                     # at most 60 pictures a second, also on a 144 Hz screen
    app = QApplication(sys.argv)
    app.setApplicationName("Lmonitor")
    app.setQuitOnLastWindowClosed(False)   # closing the window keeps the overlay + tray
    from lmonitor.engine import Paths
    ico = QIcon(os.path.join(Paths.ICON_DIR, Paths.ICON))
    if not ico.isNull():
        app.setWindowIcon(ico)
    backend = Backend()
    bridge = Bridge(backend)
    engine = QQmlApplicationEngine()
    engine.addImportPath(qml_dir())
    engine.warnings.connect(lambda errs: [bridge.addQmlError(e.toString()) for e in errs])
    try:
        from lmonitor.qt.gameicon import GameIcons
        engine.addImageProvider("gameicon", GameIcons())      # Sessions: the games' own icons
        bridge.has_game_icons = True
    except Exception as e:
        bridge.addQmlError("game icons: %s" % e)
    from lmonitor.qt.airart import AirArt
    engine.addImageProvider("air", AirArt())                  # Home: the warm air
    engine.rootContext().setContextProperty("backend", bridge)
    engine.rootContext().setContextProperty("tools", bridge.tools)
    engine.load(QUrl.fromLocalFile(os.path.join(qml_dir(), "Main.qml")))
    if not engine.rootObjects():
        _fail("The QML interface failed to load. Look at the lines above "
              "(QML errors are printed in this console).")
        return 1
    from lmonitor.qt.gate import Gate
    bridge.gate = Gate(engine.rootObjects()[0])
    bridge.collect = engine.collectGarbage
    bridge._gate_step()
    bridge.gate.touched.connect(bridge.touched)
    bridge.gate.touched.connect(bridge.hurry)
    app.aboutToQuit.connect(bridge.gate.off)
    host = OverlayHost(bridge, backend)
    bridge.host = host

    def overlays():
        engine.load(QUrl.fromLocalFile(os.path.join(qml_dir(), "OverlayWindow.qml")))
        if len(engine.rootObjects()) < 2:
            _fail("The overlay window failed to load (see the QML errors above). "
                  "The main window still works.")
        else:
            host.attach(engine.rootObjects()[1])
            bridge.ov_gate = Gate(engine.rootObjects()[1])
            bridge._gate_step()
            app.aboutToQuit.connect(bridge.ov_gate.off)
        from lmonitor.qt.overlay import HudHost      # the graph overlay
        for i in range(1):
            hud = HudHost(bridge, backend, i)
            before = len(engine.rootObjects())
            engine.load(QUrl.fromLocalFile(os.path.join(qml_dir(), "HudWindow.qml")))
            if len(engine.rootObjects()) > before:
                win = engine.rootObjects()[-1]
                win.setProperty("slot", i)
                bridge.hud_hosts.append(hud)
                hud.attach(win)
            else:
                _fail("The graph overlay failed to load (see the QML errors above). "
                      "The main window still works.")
                break
    if core.WINDOW:                              # 1.45.0: the core draws the overlays; here only the preview asks for their size, a moment later
        def overlays_later():                    # (only the Overlay page needs them)
            if bridge.hud_hosts or not engine.rootObjects()[0].property("onOverlay"):
                return
            overlays()
            bridge.settingsChanged.emit()
            bridge.hudStateChanged.emit()
        page = lambda: QTimer.singleShot(1000, app, overlays_later)
        engine.rootObjects()[0].onOverlayChanged.connect(page)
        page()
        piecewise(app, engine)
    else:
        overlays()
    # a display added, removed or with another resolution: the overlays go back to their places on the screen
    known, later = [], QTimer(app)
    later.setSingleShot(True)
    later.setInterval(300)

    def screens_settled():
        for h in [host] + list(bridge.hud_hosts):
            h.apply()
        bridge.screensChanged.emit()

    def screens_changed(*_):
        now = app.screens()
        for s in now:
            if s not in known:
                s.geometryChanged.connect(later.start)
        known[:] = now
        later.start()
    later.timeout.connect(screens_settled)
    for sig in (app.screenAdded, app.screenRemoved, app.primaryScreenChanged):
        sig.connect(screens_changed)
    screens_changed()
    if not ico.isNull():                         # taskbar / Alt+Tab icon of the main window
        engine.rootObjects()[0].setIcon(ico)
    from lmonitor.qt.screenpower import ScreenPower      # the screen goes off and comes back
    power = app._screen_power = ScreenPower(app)
    power.changed.connect(bridge.screenPower)
    bridge.gate.touched.connect(lambda: bridge.dark and bridge.screenPower(True))       # a key or a click here: it is on
    bridge.screenBack.connect(engine.rootObjects()[0].update)      # the whole picture once more
    power.start()
    app.aboutToQuit.connect(power.stop)
    app.aboutToQuit.connect(bridge.stop)
    app.applicationStateChanged.connect(       # focus lost: background mode (see bridge)
        lambda st: bridge.setAppActive(st == Qt.ApplicationState.ApplicationActive))
    if "failed" in gpu_note:
        from lmonitor.engine import Logger
        Logger.error("start", gpu_note)
    win = engine.rootObjects()[0]

    def show_mandatory():                        # a mandatory update: the window comes up, even from the tray
        try:
            win.show()
            win.raise_()
            win.requestActivate()
        except Exception:
            pass
    bridge.mandatoryShown.connect(show_mandatory)
    if bridge.blocked:                           # remembered from an earlier start (signed manifest)
        QTimer.singleShot(0, show_mandatory)

    def hook_tray(tray):
        def told(version):
            fa = backend.settings["language"] == "fa"
            tray.showMessage("Lmonitor",
                             ("نسخه‌ی جدید %s آماده است. برای نصب، Lmonitor را باز کن." if fa else
                              "The new version %s is ready. Open Lmonitor to install it.") % version,
                             QSystemTrayIcon.MessageIcon.Information, 8000)
        bridge.updateFound.connect(told)
        # a warning about the hardware (see engine.Alerts): shown next to the clock
        bridge.alertRaised.connect(lambda title, tip: tray.showMessage(
            title, tip, QSystemTrayIcon.MessageIcon.Warning, 10000))
        bridge.trayInfo.connect(lambda title, text: tray.showMessage(
            title, text, QSystemTrayIcon.MessageIcon.Information, 6000))

    # Started by Windows at sign-in, the taskbar is often not ready yet: then there was no
    # icon at all and Lmonitor ran invisibly ("it does not start with Windows"). Now it
    # tries again every 2 s for 3 minutes; if there is still no taskbar, the window opens.
    bridge.window_id = int(win.winId())
    tray = None if core.WINDOW else _make_tray(app, win, bridge, backend, ico)
    if core.WINDOW:                              # 1.45.0: the icon belongs to the core
        pass
    elif tray is not None:
        hook_tray(tray)
    else:
        from lmonitor.engine import Logger
        Logger.note("start", "no taskbar yet - waiting for it")
        retry = QTimer(app)
        retry.setInterval(2000)
        tries = [0]

        def again():
            tries[0] += 1
            t = _make_tray(app, win, bridge, backend, ico)
            if t is not None:
                retry.stop()
                app._tray = t
                hook_tray(t)
                Logger.note("start", "taskbar icon made after %d s" % (tries[0] * 2))
            elif tries[0] >= 90:
                retry.stop()
                Logger.note("start", "no taskbar after 3 minutes - window opened")
                win.show()
        retry.timeout.connect(again)
        retry.start()
        app._tray_retry = retry
    from lmonitor.engine import Logger, AppInfo
    Logger.note("start", "Lmonitor %s started %s%s" % (
        AppInfo.VERSION, "by Windows at sign-in" if "--startup" in sys.argv else "by hand",
        "" if WinApi.is_admin() else " (no administrator rights)"))
    ctl = os.environ.get("LMONITOR_DEV_CTL")
    if core.WINDOW:
        _beside_core(app, win, bridge)
    if ctl and "--no-admin" in sys.argv and not getattr(sys, "frozen", False):
        _dev_control(app, engine, win, ctl)     # tools/dev.py run: drive the window from a file
    bridge.start()
    return app.exec()


def _dev_control(app, engine, win, path):
    """Source runs only (tools/dev.py ui): the window follows commands written to a file, one per
    line, and answers in <file>.out - so a change can be looked at in the real window without a
    mouse. Never in the installed program (frozen) or an elevated run.
      page Hardware        go to a page (its label in Main.qml)
      shot C:/x/home.png   save a picture of the window
      click 120 300        a left click at window coordinates
      wheel 600 400 -3     scroll there (notches; negative = down)
      key Escape           a key (Qt.Key name without "Key_")
      size 1280 800        resize the window
      js <expression>      evaluate in the window (e.g. Tr.lang = "fa")
      tray 1               a clock-menu item by its place (Exit is refused)
      window min           normal / min / hide / show
      quit                 close Lmonitor"""
    from PySide6.QtCore import QPointF, QEvent, Qt as _Qt, QTimer
    from PySide6.QtGui import QMouseEvent, QWheelEvent, QKeyEvent
    from PySide6.QtQml import QQmlExpression, QQmlEngine
    from PySide6.QtCore import QPoint
    ctx = QQmlEngine.contextForObject(win) or engine.rootContext()     # Main.qml's ids (content, palette...)

    def run(line):
        cmd, _, arg = line.strip().partition(" ")
        if cmd == "page":
            from PySide6.QtCore import QMetaObject, Q_ARG
            QMetaObject.invokeMethod(win, "goTo", Q_ARG("QVariant", arg.strip()))
            return "ok"
        if cmd == "shot":                           # drawn by the window itself (saved a moment later)
            win.show()
            target = arg.strip().replace("\\", "/")
            ex = QQmlExpression(ctx, win,
                                "contentItem.grabToImage(function (r) { r.saveToFile(%s) })" % repr(target).replace("'", '"'))
            ex.evaluate()
            return ("error " + ex.error().toString()) if ex.hasError() else "ok"
        if cmd == "move":                           # the pointer over a chart
            pos = QPointF(*(float(v) for v in arg.split()[:2]))
            app.sendEvent(win, QMouseEvent(QEvent.Type.MouseMove, pos, pos, _Qt.MouseButton.NoButton, _Qt.MouseButton.NoButton, _Qt.KeyboardModifier.NoModifier))
            return "ok"
        if cmd == "click":
            x, y = (float(v) for v in arg.split()[:2])
            for t in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease):
                ev = QMouseEvent(t, QPointF(x, y), QPointF(x, y), _Qt.MouseButton.LeftButton,
                                 _Qt.MouseButton.LeftButton if t == QEvent.Type.MouseButtonPress else _Qt.MouseButton.NoButton,
                                 _Qt.KeyboardModifier.NoModifier)
                app.sendEvent(win, ev)
            return "ok"
        if cmd == "wheel":
            x, y, n = arg.split()[:3]
            pos = QPointF(float(x), float(y))
            ev = QWheelEvent(pos, pos, QPoint(0, 0), QPoint(0, int(float(n) * 120)), _Qt.MouseButton.NoButton,
                             _Qt.KeyboardModifier.NoModifier, _Qt.ScrollPhase.NoScrollPhase, False)
            app.sendEvent(win, ev)
            return "ok"
        if cmd == "key":
            k = getattr(_Qt.Key, "Key_" + arg.strip())
            for t in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
                app.sendEvent(win, QKeyEvent(t, k, _Qt.KeyboardModifier.NoModifier))
            return "ok"
        if cmd == "size":
            w, h = (int(v) for v in arg.split()[:2])
            win.resize(w, h)
            return "ok"
        if cmd == "js":
            ex = QQmlExpression(ctx, win, arg)
            val = ex.evaluate()
            return ("error " + ex.error().toString()) if ex.hasError() else "ok %r" % (val,)
        if cmd == "upd":                            # an update state to look at (JSON), nothing is downloaded
            import json
            b = ctx.contextProperty("backend"); b._upd = json.loads(arg)
            b.updateChanged.emit()
            return "ok"
        if cmd == "tray":                           # a clock-menu item by its place (0 = Open ...)
            menu = getattr(app, "_tray_menu", None)
            acts = [a for a in (menu.actions() if menu else []) if not a.isSeparator()]
            i = int(arg.strip() or -1)
            if not 0 <= i < len(acts) or acts[i].text() in ("Exit", "خروج"):
                return "error no such item"
            menu.aboutToShow.emit()
            acts[i].trigger()
            return "ok " + acts[i].text()
        if cmd == "window":                         # normal / min / hide / show
            a = arg.strip()
            {"normal": win.showNormal, "min": win.showMinimized, "hide": win.hide,
             "show": lambda: (win.showNormal(), win.raise_())}[a]()
            return "ok"
        if cmd == "quit":
            QTimer.singleShot(200, app.quit)
            return "ok"
        return "unknown command"

    def poll():
        if not os.path.exists(path):
            return
        try:
            with open(path, encoding="utf-8") as f:
                lines = [l for l in f.read().splitlines() if l.strip()]
            os.remove(path)
        except OSError:
            return
        out = []
        for l in lines:
            try:
                out.append("%s -> %s" % (l, run(l)))
            except Exception as e:
                out.append("%s -> error %s" % (l, e))
        with open(path + ".out", "a", encoding="utf-8") as f:
            f.write("\n".join(out) + "\n")
    t = QTimer(app)
    t.setInterval(250)
    t.timeout.connect(poll)
    t.start()
    app._dev_ctl = t
