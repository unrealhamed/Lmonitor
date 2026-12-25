"""Picking a key that works in games: the overlay's, or the one for the player's mark (1.42.0; components/KeyRow.qml): the next key pressed is read the same way the overlay reads it while a
game is open (engine/hotkey.py), so whatever is picked here also works there. Nothing is saved before it was checked."""
from PySide6.QtCore import Property, QObject, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QGuiApplication

from lmonitor.engine import Logger, WinApi
from lmonitor.engine.hotkey import MODS, Hotkey


class KeyPicker(QObject):
    """state: "" (nothing), "wait" (listening), "ask" (a key others use too: the user decides)."""
    changed = Signal()
    KEYS = {"overlay_key": Hotkey.DEFAULT, "mark_key": Hotkey.MARK[0]}       # setting: its first key
    MAX_WAIT = 600              # polls (25 ms): nobody pressed anything for 15 s -> stop listening

    def __init__(self, bridge, backend):
        super().__init__(bridge)
        self.bridge, self.b = bridge, backend
        self._state, self._key, self._text, self._free, self._n = "", "", ["", ""], False, 0
        self._what = "overlay_key"              # which setting the next press is for
        self._timer = QTimer(self)
        self._timer.setInterval(25)
        self._timer.timeout.connect(self._poll)

    def _set(self, state, key="", text=("", "")):
        self._state, self._key, self._text = state, key, list(text)
        if state == "wait":
            self._free, self._n = False, 0          # everything has to be let go once before the next press counts
            self._timer.start()
        else:
            self._timer.stop()
        self.changed.emit()

    def _down(self):
        """(modifiers, key) held right now; key 0 = none."""
        vk = next((v for v in Hotkey.NAME if WinApi.key_down(v)), 0)
        return tuple(m for m, v in MODS if WinApi.key_down(v)), vk

    def _poll(self):
        try:
            if QGuiApplication.applicationState() != Qt.ApplicationState.ApplicationActive or WinApi.key_down(Hotkey.ESC):
                return self._set("")
            mods, vk = self._down()
            if not self._free:
                self._free = not vk
                return
            if not vk:
                self._n += 1
                return self._set("") if self._n > self.MAX_WAIT else None
            other = "mark_key" if self._what == "overlay_key" else "overlay_key"
            r = Hotkey.check(Hotkey.text(mods, vk), other=self.b.settings.get(other), mark=self._what == "mark_key")
            if r["level"] == "ok":
                self._save(r["key"])
            elif r["level"] == "warn":
                self._set("ask", r["key"], r["text"])
            else:
                self._set("wait", r["key"], r["text"])      # say why, and keep listening
        except Exception:
            Logger.error("qt key picker")
            self._set("")

    def _save(self, key):
        host = getattr(self.bridge, "host", None)
        if host is not None:
            host.hold_key()                 # the press that picked it does not switch the overlay too
        self.b.set_setting(self._what, key)
        self._set("")
        self.bridge.settingsTouched()

    @property
    def listening(self):
        return self._state != ""

    @Property(str, notify=changed)
    def state(self):
        return self._state

    @Property(str, notify=changed)
    def key(self):
        return self._key

    @Property("QVariantList", notify=changed)
    def text(self):
        return self._text

    @Property(str, notify=changed)
    def what(self):
        return self._what

    @Slot(str, result=str)
    def normalOf(self, what):
        """The key a setting starts with (the mark's first one may be the overlay's: then its second)."""
        return Hotkey.clean_mark("", self.b.settings.get("overlay_key")) if what == "mark_key" else self.KEYS[what]

    @Slot(str, result=str)
    def lookOf(self, key):
        """The key for the next look that belongs to this overlay key."""
        return Hotkey.look(key)

    @Slot()
    @Slot(str)
    def start(self, what="overlay_key"):
        if what in self.KEYS:
            self._what = what
            self._set("wait")

    @Slot()
    def cancel(self):
        if self._state:
            self._set("")

    @Slot()
    def accept(self):
        """ "Use it anyway"."""
        if self._state == "ask":
            self._save(self._key)

    @Slot()
    @Slot(str)
    def reset(self, what="overlay_key"):
        if what in self.KEYS:
            self._what = what
            self._save(self.normalOf(what))
