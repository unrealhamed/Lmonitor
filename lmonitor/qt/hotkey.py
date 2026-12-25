"""Picking the overlay's key (1.42.0; components/KeyRow.qml): the next key pressed is read the same way the overlay reads it while a
game is open (engine/hotkey.py), so whatever is picked here also works there. Nothing is saved before it was checked."""
from PySide6.QtCore import Property, QObject, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QGuiApplication

from lmonitor.engine import Logger, WinApi
from lmonitor.engine.hotkey import MODS, Hotkey


class KeyPicker(QObject):
    """state: "" (nothing), "wait" (listening), "ask" (a key others use too: the user decides)."""
    changed = Signal()
    MAX_WAIT = 600              # polls (25 ms): nobody pressed anything for 15 s -> stop listening

    def __init__(self, bridge, backend):
        super().__init__(bridge)
        self.bridge, self.b = bridge, backend
        self._state, self._key, self._text, self._free, self._n = "", "", ["", ""], False, 0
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
            r = Hotkey.check(Hotkey.text(mods, vk))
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
        self.b.set_setting("overlay_key", key)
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

    @Property(str, constant=True)
    def normal(self):
        return Hotkey.DEFAULT

    @Slot(str, result=str)
    def lookOf(self, key):
        """The key for the next look that belongs to this overlay key."""
        return Hotkey.look(key)

    @Slot()
    def start(self):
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
    def reset(self):
        self._save(Hotkey.DEFAULT)
