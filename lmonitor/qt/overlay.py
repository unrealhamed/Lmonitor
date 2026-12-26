"""The Qt overlay bar: window placement, click-through, dragging, F9 on / off with a slide,
blur. The look itself is QML (OverlayWindow.qml / OverlayBar.qml); the numbers
come from Backend.overlay_view.

Settings stay compatible with the classic Tk bar: pos/x/y/monitor/look/alpha.
1.41.0: F9 turns the overlay itself on and off (the same switch as the app's), and every overlay
slides in from the nearest screen edge and out again; "hidden until F9" and F10 are gone. A custom position is saved in physical pixels relative
to its display, exactly like the Tk bar does.
"""
import ctypes
import time
from ctypes import wintypes

from PySide6.QtCore import QObject, QPoint, QRect, Qt, QTimer, Slot
from PySide6.QtGui import QCursor, QGuiApplication

from lmonitor.qt import displays
from lmonitor.engine import Logger, OverlayPresets, Settings, WinApi
from lmonitor.engine.hotkey import Hotkey

SLIDE = 0.35            # seconds for one slide in
SLIDE_OUT = 0.2         # and out: the next look waits for it
FRAME_MS = 17           # at most 60 steps a second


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

    def _must_wait(self):
        """Another overlay still leaves the place this one goes to (the user picked another look): one after the other, never
        one on top of the other. overlayGone calls apply again."""
        if self.win.isVisible():
            return False
        mine = QRect(*self._target(), int(self.win.width()), int(self.win.height()))
        for h in [self.bridge.host] + list(self.bridge.hud_hosts):
            if h is not None and h is not self and h.win is not None and h.win.isVisible() and not h.wanted() \
                    and QRect(*h._target(), int(h.win.width()), int(h.win.height())).intersects(mine):
                return True
        return False

    def _slide_out(self):
        if self.win.isVisible() and self.state != "out":
            self.state, self.last = "out", time.time()
            self.anim.start()

    def _step(self):
        now = time.time()
        dt, self.last = min(2 * FRAME_MS / 1000, max(0.0, now - self.last)), now     # the first picture of a window takes longer: no jump
        if self.state == "in":
            self.r = min(1.0, self.r + dt / SLIDE)
            if self.r >= 1.0:
                self.state = "shown"
                self.anim.stop()
        elif self.state == "out":
            self.r = max(0.0, self.r - dt / SLIDE_OUT)
            if self.r <= 0.0:
                self.state = "hidden"
                self.anim.stop()
                self.win.hide()
                self.bridge.overlayGone()          # another one may be waiting for its place
                return
        else:
            self.anim.stop()
        try:
            self.win.setPosition(*self._now_at())
        except Exception:
            Logger.error("qt overlay slide")


class _Top:
    """Staying above a game. Changing the order of windows costs a game frames, so it is only done when something really lies
    over the overlay: looked at every 5 s, and 4 times a second whether a full-screen program that is "always on top" itself
    just came in front (1.43.0: FurMark hid the overlay for up to 5 s)."""
    TOP_EVERY, FRONT_EVERY = 5.0, 0.25
    _top_t = _front_t = 0.0

    def _stay_on_top(self):
        now = time.monotonic()
        if self.win is None or now - self._front_t < self.FRONT_EVERY or not self.win.isVisible():
            return
        self._front_t = now
        try:
            h = int(self.win.winId())
            if now - self._top_t < self.TOP_EVERY and not WinApi.front_hides(h):
                return
            self._top_t = now
            if WinApi.covered(h):
                WinApi.keep_on_top_hwnd(h)
        except Exception:
            pass


def keep_inside(rect, part, area):
    """The window rect (l, t, r, b) moved so that part of it (l, t, r, b inside the window) stays in area (l, t, r, b)."""
    dx = max(area[0] - rect[0] - part[0], min(area[2] - rect[0] - part[2], 0))
    dy = max(area[1] - rect[1] - part[1], min(area[3] - rect[1] - part[3], 0))
    return rect[0] + dx, rect[1] + dy, rect[2] + dx, rect[3] + dy


class _MoveGuard:
    """While an overlay is dragged it cannot leave the screen (1.43.0). Windows moves the window itself and asks with WM_MOVING before
    each step; the answer is the place inside the monitor the mouse is on, so it still goes over to another monitor. All in
    physical pixels: monitors may have different scales. Qt answers this message itself before its own event filters see it, so the window is
    subclassed, only while it is dragged."""
    WM_MOVING = 0x0216
    at_work = {}                                    # window -> its guard

    def __init__(self, hwnd, part):
        self.hwnd, self.part = hwnd, part           # part(): what has to stay visible, in physical px inside the window
        self.hold = None                            # where the mouse holds the window, as a share of its size

    @staticmethod
    def monitor():
        """The mouse and the whole monitor under it: (x, y), (l, t, r, b); or None."""
        class Info(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("rc", wintypes.RECT), ("work", wintypes.RECT), ("flags", wintypes.DWORD)]
        u, p, i = ctypes.WinDLL("user32"), wintypes.POINT(), Info()
        i.cb = ctypes.sizeof(i)
        u.MonitorFromPoint.restype, u.MonitorFromPoint.argtypes = wintypes.HANDLE, [wintypes.POINT, wintypes.DWORD]
        u.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
        if not u.GetCursorPos(ctypes.byref(p)) or not u.GetMonitorInfoW(u.MonitorFromPoint(p, 2), ctypes.byref(i)):
            return None
        return (p.x, p.y), (i.rc.left, i.rc.top, i.rc.right, i.rc.bottom)

    def moving(self, rect):
        """The answer to one WM_MOVING: rect is where Windows wants the window; changed in place. True: changed."""
        at = self.monitor()
        if not at:
            return False
        (x, y), area = at
        w, h = rect.right - rect.left, rect.bottom - rect.top
        if self.hold is None:
            self.hold = (x - rect.left) / max(1, w), (y - rect.top) / max(1, h)
        # from the mouse, not from the last place: pushed against an edge and back, it stays under the mouse
        left, top = round(x - self.hold[0] * w), round(y - self.hold[1] * h)
        rect.left, rect.top, rect.right, rect.bottom = keep_inside((left, top, left + w, top + h), self.part(), area)
        return True

    def start(self):
        _MoveGuard.at_work[self.hwnd] = self
        _comctl.SetWindowSubclass(self.hwnd, _move_proc, 1, 0)

    def stop(self):
        _comctl.RemoveWindowSubclass(self.hwnd, _move_proc, 1)
        _MoveGuard.at_work.pop(self.hwnd, None)


_comctl = ctypes.WinDLL("comctl32")
_LRESULT = ctypes.c_ssize_t
_SUBCLASSPROC = ctypes.WINFUNCTYPE(_LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM, ctypes.c_size_t, ctypes.c_size_t)
_comctl.SetWindowSubclass.argtypes = [wintypes.HWND, _SUBCLASSPROC, ctypes.c_size_t, ctypes.c_size_t]
_comctl.RemoveWindowSubclass.argtypes = [wintypes.HWND, _SUBCLASSPROC, ctypes.c_size_t]
_comctl.DefSubclassProc.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
_comctl.DefSubclassProc.restype = _LRESULT


@_SUBCLASSPROC                               # one for all windows and for the whole run: Windows may still hold it when a drag is over
def _move_proc(hwnd, msg, wp, lp, _id, _data):
    if msg == _MoveGuard.WM_MOVING:
        try:
            g = _MoveGuard.at_work.get(hwnd)
            if g is not None and g.moving(wintypes.RECT.from_address(lp)):
                return 1
        except Exception:
            Logger.error("overlay move")
    return _comctl.DefSubclassProc(hwnd, msg, wp, lp)


class _Drag:
    """Moving an overlay with the mouse (1.42.0: the same for the bar, the dashboard and the graphs). Only while Lmonitor's own
    window is in front: put the mouse on the overlay and drag it. In a game, or with any other program in front, the mouse
    always goes through it - no top edge, no Ctrl (a game's crouch key moved it by accident)."""

    def _drag_setup(self):
        self.grab = False                    # the window takes the mouse right now
        self._drag = False                   # the button went down on it (dragStart, from its QML)
        self._from = (0, 0)
        self._guard = None

    def want_grab(self, inside, down, front):
        """Should the window take the mouse now? (plain rule, tested without a screen)"""
        if self._drag and down:
            return True                      # being dragged: keep it
        return front and inside and not down      # a drag that started elsewhere passes by

    def dragStart(self):
        self._drag, self._from = True, (self.win.x(), self.win.y())
        self._unguard()
        self._guard = _MoveGuard(int(self.win.winId()), lambda: [round(v * self.win.devicePixelRatio()) for v in self.inner()])
        self._guard.start()

    def _unguard(self):
        if self._guard is not None:
            self._guard.stop()
            self._guard = None

    def inner(self):
        """What must stay on the screen, inside the window (l, t, r, b, logical px): the glass with its shadow (the smart bar's
        window has empty room beside it)."""
        num = lambda k: float(self.win.property(k) or 0)
        gx, gw, m = num("glassX"), num("glassW"), num("glassMargin")
        return gx - m, 0, gx + gw + m, self.win.height()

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
            self._unguard()
            if (w.x(), w.y()) != self._from:
                self.saveMoved()
            self.apply()                     # into the screen, with its margin
        if grab != self.grab:
            self.grab = grab
            self._through(not grab)
            self._grab_changed()


class OverlayHost(QObject, _Slide, _Drag, _Top):
    def __init__(self, bridge, backend, parent=None):
        super().__init__(parent)
        self.bridge, self.b = bridge, backend
        self.win = None
        self._f9 = False        # is the overlay's key held
        self._look_key = None
        self._mark = False      # is the key for the player's mark held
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
        window.setPersistentGraphics(False)             # switched off, it gives its graphics memory and threads back
        window.setPersistentSceneGraph(False)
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
        x = max(g.x(), min(g.x() + g.width() - ww, x))      # stay on the display (a bar the older version kept at an edge too)
        y = max(g.y(), min(g.y() + g.height() - wh, y))
        return int(x), int(y)

    def side(self):
        """Which side of its window the bar holds on to: the smart bar's window is as wide as the open bar, so it opens away
        from the edge it stands at (OverlayBar.side)."""
        S, w = self.b.settings, self.win
        if S["pos"] != "custom" or S["x"] is None:
            return {0.0: "left", 0.5: "center", 1.0: "right"}[self.place_of(S["pos"])[0]]
        if S["ov_side"]:
            return S["ov_side"]
        sc = self.screen()                            # moved there by an older version: past the edge now -> hold on to it
        return "right" if S["x"] / sc.devicePixelRatio() + w.width() > sc.geometry().width() else "left"

    @staticmethod
    def place_of(pos):
        """A named place -> (across, down) as fractions of the free room."""
        pos = {"left": "tl", "center": "tc", "right": "tr"}.get(pos, pos)
        return ({"l": 0.0, "c": 0.5, "r": 1.0}.get(pos[1:], 0.0), {"t": 0.0, "m": 0.5, "b": 1.0}.get(pos[:1], 0.0))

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
                w.setProperty("side", self.side())
                if not w.isVisible() or self.state in ("out", "hidden"):
                    if self._must_wait():
                        return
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
        """After a drag: remember the position (physical px, relative) and which side the bar holds on to there. What the
        person sees stays where it was dropped."""
        w = self.win
        num = lambda k: float(w.property(k) or 0)
        gx, gw, m, ww = num("glassX"), num("glassW"), num("glassMargin"), w.width()
        sc = QGuiApplication.screenAt(QPoint(int(w.x() + gx + gw / 2), int(w.y() + w.height() / 2))) or self.screen()
        g, dpr = sc.geometry(), sc.devicePixelRatio()
        side, x = self.held_side(w.x() - g.x() + gx, gw, m, ww, g.width())
        self.b.set_many({"monitor": sc.name() if sc != QGuiApplication.primaryScreen() else "primary",
                         "x": int(x * dpr), "y": int((w.y() - g.y()) * dpr), "ov_side": side,
                         "pos": "custom"})
        self.bridge.settingsTouched()

    @staticmethod
    def held_side(gx, gw, margin, ww, screen_w):
        """The glass (gw wide) was dropped at gx -> (the side it holds on to, the window's x that keeps it there)."""
        mid = (gx + gw / 2) / max(1, screen_w)
        if mid < 1 / 3:
            return "left", gx - margin
        if mid > 2 / 3:
            return "right", gx + gw + margin - ww
        return "center", gx + gw / 2 - ww / 2

    # ---- the key (F9 by default): the overlay on / off (1.41.0)
    def _poll(self):
        key = self.b.settings["overlay_key"]
        d = Hotkey.down(key, WinApi.key_down)
        pick = getattr(self.bridge, "_key_picker", None)
        if d and not self._f9 and not (pick is not None and pick.listening):
            look = Hotkey.look(key)          # Ctrl + the key: the next look
            self.press_look() if look and Hotkey.down(look, WinApi.key_down) else self.press()
        self._f9 = d
        game, test = self.b.sessions.cur is not None, self.b.cooling_test.state == "running"
        if game or test:                            # 1.43.0: a game is being recorded: the player's own mark on its graph; 1.44.0: or on a cooling test
            m = Hotkey.down(self.b.settings["mark_key"], WinApi.key_down)
            if m and not self._mark and not (pick is not None and pick.listening):
                if game:
                    self.b.sessions.mark()
                if test:
                    self.b.cooling_test.mark()
            self._mark = m
        self._grab_check()
        self._stay_on_top()

    def hold_key(self):
        """A new key was just picked with this very press: count it as held until it is let go."""
        self._f9 = self._mark = True

    def press(self):
        """The key (F9 by default): every overlay of the current preset on or off - the same as the app's switch, so the
        switch, Home and the tray all show the truth."""
        if getattr(self.bridge, "blocked", False) or self._drag:
            return False
        self.bridge.setOverlayOn(not OverlayPresets.is_on(self.b.settings.data))
        return True

    def press_look(self):
        """Ctrl + the key (1.43.0): the next look, the same as picking it on the Overlay page."""
        if getattr(self.bridge, "blocked", False) or self._drag:
            return False
        self.bridge.nextOverlayLook()
        return True

    @Slot()
    def settingsChanged(self):
        """The user changed a setting: re-place and restyle (bar)."""
        self.apply()


VK_LBUTTON, VK_RBUTTON = 0x01, 0x02
HUD_MARGIN = 4           # px from the screen edge (logical); the capsules stand 12 px inside their window (GraphHud.margin)


def hud_place(x, y, w, h, area):
    """Where the graph overlay of w x h asked for at (x, y) stands (1.41.1): always HUD_MARGIN away from the edges of its
    screen (area: x, y, w, h)."""
    l, t = area[0] + HUD_MARGIN, area[1] + HUD_MARGIN
    r, b = area[0] + area[2] - HUD_MARGIN, area[1] + area[3] - HUD_MARGIN
    return int(max(l, min(r - w, x))), int(max(t, min(b - h, y)))


class HudHost(QObject, _Slide, _Drag, _Top):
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
        window.setPersistentGraphics(False)             # switched off, it gives its graphics memory and threads back
        window.setPersistentSceneGraph(False)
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
                    if self._must_wait():
                        return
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
        self._stay_on_top()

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

    def inner(self):
        return -HUD_MARGIN, -HUD_MARGIN, self.win.width() + HUD_MARGIN, self.win.height() + HUD_MARGIN

    def saveMoved(self):
        """After a drag on the screen: remember where it is now."""
        w = self.win
        sc = QGuiApplication.screenAt(w.geometry().center()) or self.screen()
        g = sc.geometry()
        self._save_place(sc, w.x() - g.x(), w.y() - g.y())

    @Slot()
    def settingsChanged(self):
        self.apply()
