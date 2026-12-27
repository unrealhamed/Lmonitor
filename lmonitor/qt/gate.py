"""One picture for each beat of the window (1.44.0).

A new reading (4 a second) changes texts, lines and layouts one after the other, and Qt asks for another picture after each of
them: on a 144 Hz screen three pictures 7 ms apart instead of one (measured: 13 of Home's 42 pictures a second, 59 instead of
48 with a part open). The gate holds back a request that comes too soon after the last picture. The next beat (qt/pace.py)
draws everything that changed meanwhile; when no beat comes, a timer draws it a moment later. Nothing is lost, only put together."""
import time

from PySide6.QtCore import QEvent, QObject, Qt, QTimer, Signal


def hold(since, step):
    """ms since the last picture, ms between two beats -> 0 = draw now, else ms to wait. A beat is let through a little early
    (timers are not exact); what waits is drawn only after the beat that should have taken it along."""
    return 0 if since >= 0.8 * step else max(1, int(1.15 * step - since) + 1)


class Gate(QObject):
    touched = Signal()                           # a key, a click, the wheel: somebody is here (Main.qml `away`)
    HANDS = (QEvent.Type.KeyPress, QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease, QEvent.Type.Wheel, QEvent.Type.TouchBegin)

    def __init__(self, win, step=16):
        super().__init__(win)
        self.win, self.step, self.last = win, step, 0.0
        self.late = QTimer(self)
        self.late.setSingleShot(True)
        self.late.setTimerType(Qt.TimerType.PreciseTimer)
        self.late.timeout.connect(win.requestUpdate)
        win.installEventFilter(self)

    def eventFilter(self, obj, ev):
        kind = ev.type()
        if kind != QEvent.Type.UpdateRequest:
            if kind in self.HANDS:
                self.touched.emit()
            return False
        now = time.perf_counter()
        ms = hold(1000 * (now - self.last), self.step)
        if ms:
            if not self.late.isActive():
                self.late.start(ms)
            return True
        self.last = now
        self.late.stop()
        return False

    def off(self):
        """Before the app closes."""
        self.win.removeEventFilter(self)
        self.late.stop()
