"""The Qt overlay bar: window placement, click-through, dragging, F9 on / off with a slide,
blur. The look itself is QML (OverlayWindow.qml / OverlayBar.qml); the numbers
come from Backend.overlay_view.

Settings stay compatible with the classic Tk bar: pos/x/y/monitor/look/alpha.
1.41.0: F9 turns the overlay itself on and off (the same switch as the app's), and every overlay
slides in from the nearest screen edge and out again; "hidden until F9" and F10 are gone. A custom position is saved in physical pixels relative
to its display, exactly like the Tk bar does.
"""
import time

from PySide6.QtCore import QObject, Qt, QTimer, Slot
from PySide6.QtGui import QCursor, QGuiApplication

from lmonitor.qt import displays
from lmonitor.engine import Logger, OverlayPresets, Settings, WinApi
from lmonitor.engine.hotkey import Hotkey

SLIDE = 0.35            # seconds for one slide
FRAME_MS = 15


def ease(t):
    return 1 - (1 - t) ** 3


class _Slide:
    """Slide an overlay window in from the nearest screen edge, and out again (1.41.0).
    state: "hidden" -> "in" -> "shown" -> "out" -> "hidden"; r: 0 = past the edge, 1 = in place."""

    def _slide_setup(self):
        self.state, self.r, self.last = "hidden", 0.0, 0.0
        self.anim = QTimer(self)
        self.anim.setInterval(FRAME_MS)
        self.anim.timeout.connect(self._step)

    def _edge(self, x, y):
        """Just past the screen edge nearest to the resting place (x, y)."""
        g, w = self.screen().geometry(), self.win
        ww, wh = int(w.width()), int(w.height())
        d = {"l": x - g.x(), "r": g.x() + g.width() - (x + ww), "t": y - g.y(), "b": g.y() + g.height() - (y + wh)}
        side = min(d, key=d.get)
        if side == "l":
            return g.x() - ww - 6, y
        if side == "r":
            return g.x() + g.width() + 6, y
        if side == "t":
            return x, g.y() - wh - 6
        return x, g.y() + g.height() + 6

    def _now_at(self):
        x, y = self._target()
        if self.r >= 1.0:
            return x, y
        ex, ey = self._edge(x, y)
        e = ease(max(0.0, min(1.0, self.r)))
        return int(ex + (x - ex) * e), int(ey + (y - ey) * e)

    def _slide_in(self):
        w = self.win
        if not w.isVisible():
            self.state, self.r = "in", 0.0
            w.setPosition(*self._now_at())
            w.show()
            self._shown()
        elif self.state in ("out", "hidden"):
            self.state = "in"
        else:
            return
        self.last = time.time()
        self.anim.start()

    def _slide_out(self):
        if self.win.isVisible() and self.state != "out":
            self.state, self.last = "out", time.time()
            self.anim.start()

    def _step(self):
        now = time.time()
        dt, self.last = max(0.0, now - self.last), now
        if self.state == "in":
            self.r = min(1.0, self.r + dt / SLIDE)
            if self.r >= 1.0:
                self.state = "shown"
                self.anim.stop()
        elif self.state == "out":
            self.r = max(0.0, self.r - dt / SLIDE)
            if self.r <= 0.0:
                self.state = "hidden"
                self.anim.stop()
                self.win.hide()
                return
        else:
            self.anim.stop()
        try:
            self.win.setPosition(*self._now_at())
        except Exception:
            Logger.error("qt overlay slide")


class _Drag:
    """Moving an overlay with the mouse (1.42.0: the same for the bar, the dashboard and the graphs). Only while Lmonitor's own
    window is in front: put the mouse on the overlay and drag it. In a game, or with any other program in front, the mouse
    always goes through it - no top edge, no Ctrl (a game's crouch key moved it by accident)."""

    def _drag_setup(self):
        self.grab = False                    # the window takes the mouse right now
        self._drag = False                   # the button went down on it (dragStart, from its QML)
        self._from = (0, 0)

    def want_grab(self, inside, down, front):
        """Should the window take the mouse now? (plain rule, tested without a screen)"""
        if self._drag and down:
            return True                      # being dragged: keep it
        return front and inside and not down      # a drag that started elsewhere passes by

    def dragStart(self):
        self._drag, self._from = True, (self.win.x(), self.win.y())

    def _through(self, on):
        """Mouse clicks go through the window (on) or the window takes them (off)."""
        try:
            # Qt itself also ignores the mouse while this flag is set, so both are switched
            self.win.setFlag(Qt.WindowTransparentForInput, on)
            WinApi.click_through_hwnd(int(self.win.winId()), on)
            if not on:
                WinApi.keep_on_top_hwnd(int(self.win.winId()))
        except Exception:
            Logger.error("qt overlay click-through")

    def _grab_check(self):
        w = self.win
        if w is None:
            return
        front = self.bridge.app_front()
        if not (front or self.grab or self._drag):
            return                           # a game or another program: nothing to look at
        down = WinApi.key_down(VK_LBUTTON) or WinApi.key_down(VK_RBUTTON)      # either: the buttons may be swapped in Windows
        grab = w.isVisible() and (self.state == "shown" or self._drag) \
            and self.want_grab(w.geometry().contains(QCursor.pos()), down, front)
        # Windows moves the window itself while the button is down, and this timer may not run during that time -
        # so the new place is read afterwards, from where the window really is.
        if self._drag and not down:
            self._drag = False
            if (w.x(), w.y()) != self._from:
                self.saveMoved()
            self.apply()                     # into the screen, with its margin
        if grab != self.grab:
            self.grab = grab
            self._through(not grab)
            self._grab_changed()


class OverlayHost(QObject, _Slide, _Drag):
    def __init__(self, bridge, backend, parent=None):
        super().__init__(parent)
        self.bridge, self.b = bridge, backend
        self.win = None
        self._f9 = False        # is the overlay's key held
        self._look_key = None
        self.poll = QTimer(self)
        self.poll.setInterval(50)
        self.poll.timeout.connect(self._poll)
        self._slide_setup()
        self._drag_setup()

    # ---- wiring
    def attach(self, window):
        self.win = window
        window.setFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                        | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput)
        window.widthChanged.connect(self.apply)
        window.heightChanged.connect(self.apply)
        self.apply()

    def _sync_poll(self):
        """The key (settings["overlay_key"], F9 by default) is always watched, also with every overlay off: it turns them on (1.42.0: no setting for it)."""
        self.poll.setInterval(50)
        if not self.poll.isActive():
            self.poll.start()

    # ---- monitor / geometry
    def screen(self):
        want = self.b.settings["monitor"]
        for s in QGuiApplication.screens():
            if s.name() == want:
                return s
        return QGuiApplication.primaryScreen()

    def screen_names(self):
        return [s.name() for s in QGuiApplication.screens()]

    def screen_labels(self):
        """The same displays, named for people ("Built-in display", never "B156HAN15.H")."""
        return displays.labels([(s.name(), s.geometry().x(), s.geometry().y()) for s in QGuiApplication.screens()])

    def screen_hz(self):
        return [round(s.refreshRate()) for s in QGuiApplication.screens()]

    def _target(self):
        """Resting position (logical px) of the bar."""
        S, sc, w = self.b.settings, self.screen(), self.win
        g, dpr = sc.geometry(), sc.devicePixelRatio()
        ww, wh = int(w.width()), int(w.height())
        if S["pos"] == "custom" and S["x"] is not None and S["y"] is not None:
            x, y = g.x() + S["x"] / dpr, g.y() + S["y"] / dpr
        else:                                         # one of nine places, flush with the edges
            fx, fy = self.place_of(S["pos"])
            x, y = g.x() + (g.width() - ww) * fx, g.y() + (g.height() - wh) * fy
        x = max(g.x(), min(g.x() + g.width() - ww, x))      # stay on the display
        y = max(g.y(), min(g.y() + g.height() - wh, y))
        return int(x), int(y)

    @staticmethod
    def place_of(pos):
        """A named place -> (across, down) as fractions of the free room."""
        pos = {"left": "tl", "center": "tc", "right": "tr"}.get(pos, pos)
        return ({"l": 0.0, "c": 0.5, "r": 1.0}.get(pos[1:], 0.0), {"t": 0.0, "m": 0.5, "b": 1.0}.get(pos[:1], 0.0))

    def place(self, fx, fy):
        """Put it at a place of its screen given as fractions (0..1), from the settings page's preview."""
        sc, w = self.screen(), self.win
        if w is None:
            return
        g, dpr = sc.geometry(), sc.devicePixelRatio()
        fx, fy = max(0.0, min(1.0, fx)), max(0.0, min(1.0, fy))
        self.b.set_many({"x": int(fx * max(0, g.width() - w.width()) * dpr), "y": int(fy * max(0, g.height() - w.height()) * dpr),
                         "pos": "custom"})
        self.bridge.settingsTouched()
        self.apply()

    def rel_place(self):
        """Where it rests now, as fractions of its screen's free room (the preview shows it there)."""
        if self.win is None:
            return {"x": 0.0, "y": 0.0}
        x, y = self._target()
        g = self.screen().geometry()
        fw, fh = max(1, g.width() - self.win.width()), max(1, g.height() - self.win.height())
        return {"x": max(0.0, min(1.0, (x - g.x()) / fw)), "y": max(0.0, min(1.0, (y - g.y()) / fh))}

    def wanted(self):
        """Should the bar be on screen right now?"""
        if getattr(self.bridge, "blocked", False):       # a mandatory update waits: nothing runs
            return False
        S = self.b.settings
        if not S["on"]:
            return False
        return any(self.b.overlay_model.show.values())     # 1.31.3: the card's fixed set counts

    # ---- apply everything (cheap; called on size / setting changes)
    @Slot()
    def apply(self):
        w = self.win
        if w is None:
            return
        self._sync_poll()
        try:
            w.setFlag(Qt.WindowTransparentForInput, not self.grab)
            if self.wanted():
                if not w.isVisible() or self.state in ("out", "hidden"):
                    self._slide_in()               # 1.41.0: in from the nearest edge
                elif self.state == "shown" and not self._drag:      # never pull it away from the mouse
                    w.setPosition(*self._target())
                self._look()
            elif w.isVisible():
                self._slide_out()                  # and out again, then hidden
        except Exception:
            Logger.error("qt overlay apply")

    def _shown(self):
        self._look_key = None                      # a new native window: style it again

    def _look(self):
        """Keep the bar above the game. Done only when the window is new or its size changed
        on old Windows: these window-manager calls disturb a game when repeated."""
        key = int(self.win.winId())
        if key == self._look_key:
            return
        self._look_key = key
        try:
            WinApi.keep_on_top_hwnd(key)
        except Exception:
            Logger.error("qt overlay look")

    # ---- dragging (_Drag)
    def _grab_changed(self):
        self.bridge.movingChanged.emit()

    def saveMoved(self):
        """After a drag: remember the position (physical px, relative)."""
        w = self.win
        sc = QGuiApplication.screenAt(w.position()) or self.screen()
        g, dpr = sc.geometry(), sc.devicePixelRatio()
        self.b.set_many({"monitor": sc.name() if sc != QGuiApplication.primaryScreen() else "primary",
                         "x": int((w.x() - g.x()) * dpr), "y": int((w.y() - g.y()) * dpr),
                         "pos": "custom"})
        self.bridge.settingsTouched()

    # ---- the key (F9 by default): the overlay on / off (1.41.0)
    def _poll(self):
        d = Hotkey.down(self.b.settings["overlay_key"], WinApi.key_down)
        pick = getattr(self.bridge, "_key_picker", None)
        if d and not self._f9 and not (pick is not None and pick.listening):
            self.press()
        self._f9 = d
        self._grab_check()
        now = time.monotonic()
        if now - getattr(self, "_top_t", 0.0) >= 5.0 and self.win is not None and self.win.isVisible():
            self._top_t = now
            try:                                   # every 5 s: stay above a game window
                h = int(self.win.winId())
                if WinApi.covered(h):
                    WinApi.keep_on_top_hwnd(h)
            except Exception:
                pass

    def hold_key(self):
        """A new key was just picked with this very press: count it as held until it is let go."""
        self._f9 = True

    def press(self):
        """The key (F9 by default): every overlay of the current preset on or off - the same as the app's switch, so the
        switch, Home and the tray all show the truth."""
        if getattr(self.bridge, "blocked", False) or self._drag:
            return False
        self.bridge.setOverlayOn(not OverlayPresets.is_on(self.b.settings.data))
        return True

    @Slot()
    def settingsChanged(self):
        """The user changed a setting: re-place and restyle (bar)."""
        self.apply()


VK_LBUTTON, VK_RBUTTON = 0x01, 0x02
HUD_MARGIN = 16          # px from the screen edge (logical)


def hud_place(x, y, w, h, area):
    """Where the graph overlay of w x h asked for at (x, y) stands (1.41.1): always HUD_MARGIN away from the edges of its
    screen (area: x, y, w, h)."""
    l, t = area[0] + HUD_MARGIN, area[1] + HUD_MARGIN
    r, b = area[0] + area[2] - HUD_MARGIN, area[1] + area[3] - HUD_MARGIN
    return int(max(l, min(r - w, x))), int(max(t, min(b - h, y)))


class HudHost(QObject, _Slide, _Drag):
    """The graph overlay's window: placement, click-through, a slide in and out
    (1.41.0; F9 is read by OverlayHost), and dragging (_Drag).

    Its size depends on the settings only, so it never resizes over a game."""

    def __init__(self, bridge, backend, index=0, parent=None):
        super().__init__(parent)
        self.bridge, self.b = bridge, backend
        self.index = index
        self.p = Settings.HUD_PREFIXES[index]    # "hud_"
        self.win = None
        self._drag_setup()
        self._ticks = 0
        self.poll = QTimer(self)
        self.poll.setInterval(40)
        self.poll.timeout.connect(self._poll)
        self._slide_setup()

    def S(self, key):
        return self.b.settings[self.p + key]

    def attach(self, window):
        self.win = window
        window.setFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                        | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput)
        window.widthChanged.connect(self.apply)
        window.heightChanged.connect(self.apply)
        self.apply()

    def _sync_poll(self):
        """Dragging and "stay on top" are only watched while this overlay is on."""
        need = bool(self.S("on")) or self.grab or self._drag
        if need and not self.poll.isActive():
            self.poll.start()
        elif not need and self.poll.isActive():
            self.poll.stop()

    def screen(self):
        want = self.S("monitor")
        for s in QGuiApplication.screens():
            if s.name() == want:
                return s
        return QGuiApplication.primaryScreen()

    def wanted(self):
        if getattr(self.bridge, "blocked", False):       # a mandatory update waits: nothing runs
            return False
        return bool(self.S("on") and self.S("items"))

    def _target(self):
        sc, w = self.screen(), self.win
        g, dpr = sc.geometry(), sc.devicePixelRatio()
        ww, wh = int(w.width()), int(w.height())
        pos = self.S("pos")
        if pos == "custom" and self.S("x") is not None and self.S("y") is not None:
            x, y = g.x() + self.S("x") / dpr, g.y() + self.S("y") / dpr
        else:
            fx, fy = OverlayHost.place_of(pos)
            x = g.x() + HUD_MARGIN + (g.width() - ww - 2 * HUD_MARGIN) * fx
            y = g.y() + HUD_MARGIN + (g.height() - wh - 2 * HUD_MARGIN) * fy
        return hud_place(x, y, ww, wh, (g.x(), g.y(), g.width(), g.height()))

    @Slot()
    def apply(self):
        w = self.win
        if w is None:
            return
        self._sync_poll()
        try:
            if self.wanted():
                if not w.isVisible() or self.state in ("out", "hidden"):
                    self._slide_in()               # 1.41.0: in from the nearest edge
                elif self.state == "shown" and not self._drag:   # never pull it away from the mouse
                    w.setPosition(*self._target())
            elif w.isVisible():
                self._slide_out()
        except Exception:
            Logger.error("qt hud apply")

    def _shown(self):
        WinApi.keep_on_top_hwnd(int(self.win.winId()))
        self._through(not self.grab)

    def _poll(self):
        self._grab_check()
        self._ticks += 1
        if self._ticks % 125 == 0 and self.win is not None and self.win.isVisible():
            try:                                   # every 5 s: stay above a game window
                h = int(self.win.winId())
                if WinApi.covered(h):
                    WinApi.keep_on_top_hwnd(h)
            except Exception:
                pass

    def _grab_changed(self):
        self.bridge.hudShownChanged()

    def relative(self):
        """The resting place as fractions of the free room on its screen (0..1)."""
        w = self.win
        if w is None:
            return {"x": 1.0, "y": 0.0}
        x, y = self._target()
        g = self.screen().geometry()
        fw, fh = max(1, g.width() - w.width()), max(1, g.height() - w.height())
        return {"x": max(0.0, min(1.0, (x - g.x()) / fw)), "y": max(0.0, min(1.0, (y - g.y()) / fh))}

    def _save_place(self, sc, x, y):
        dpr = sc.devicePixelRatio()
        b, p = self.b, self.p
        b.set_many({p + "monitor": sc.name() if sc != QGuiApplication.primaryScreen() else "primary",
                    p + "x": int(x * dpr), p + "y": int(y * dpr), p + "pos": "custom"})
        self.bridge.settingsTouched()

    def place(self, fx, fy):
        """Put it at a place of its screen given as fractions (0..1), e.g. from the preview."""
        w, sc = self.win, self.screen()
        if w is None:
            return
        g = sc.geometry()
        fx, fy = max(0.0, min(1.0, fx)), max(0.0, min(1.0, fy))
        self._save_place(sc, fx * max(0, g.width() - w.width()), fy * max(0, g.height() - w.height()))

    def saveMoved(self):
        """After a drag on the screen: remember where it is now."""
        w = self.win
        sc = QGuiApplication.screenAt(w.position()) or self.screen()
        g = sc.geometry()
        self._save_place(sc, w.x() - g.x(), w.y() - g.y())

    @Slot()
    def settingsChanged(self):
        self.apply()
