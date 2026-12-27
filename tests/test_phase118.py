"""1.44.0, light round: one picture for each beat (qt/gate.py). A real window: requests that come too soon are put together, none is lost."""
import os
import sys
import time

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_QUICK_BACKEND"] = "software"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from PySide6.QtCore import QEvent, QCoreApplication  # noqa: E402
from PySide6.QtGui import QGuiApplication, QWindow  # noqa: E402
from lmonitor.qt.gate import Gate, hold  # noqa: E402

bad = 0


def chk(name, ok):
    global bad
    print(("ok   " if ok else "FAIL ") + name)
    bad += not ok


chk("the beat itself passes, also a little early", hold(21, 21) == hold(17, 21) == hold(35, 35) == hold(1e9, 16) == 0)
chk("what follows a picture waits past the next beat", 7 + hold(7, 21) > 21 and 7 + hold(7, 35) > 35 and hold(7, 21) < 30)
app = QGuiApplication([])


class W(QWindow):
    n = 0

    def event(self, e):
        if e.type() == QEvent.Type.UpdateRequest:
            W.n += 1
        return super().event(e)


w = W()
g = Gate(w, 21)
hands = []
g.touched.connect(lambda: hands.append(1))
send = lambda: QCoreApplication.sendEvent(w, QEvent(QEvent.Type.UpdateRequest))
send(); send(); send()
chk("three requests in a row: one picture now", W.n == 1 and g.late.isActive())
asked = []
g.late.timeout.connect(lambda: asked.append(1))
end = time.perf_counter() + 0.3
while time.perf_counter() < end:
    app.processEvents()
chk("... and the rest is asked for once more, not lost", len(asked) == 1)
g.last = 0
send()
chk("a beat in time stops the wait", not g.late.isActive() and W.n >= 2)
g.off()
n = W.n
send(); send()
chk("switched off: Qt's own way again", W.n == n + 2)
rd = lambda *p: open(os.path.join(ROOT, "lmonitor", "qt", *p), encoding="utf-8").read()
br, ap, mq = rd("bridge.py"), rd("app.py"), rd("qml", "Main.qml")
chk("the gate follows the beat: full, saver and the slow one of Home", "g.step = slow or self._step" in br and "(self.gate, self._slow), (self.ov_gate, self._ov_slow)" in br and br.count("self._gate_step()") == 3)
chk("a key or a click brings the full beat back", "function onTouched() { win.here(); Clock.wake() }" in mq and "gate.touched.connect(bridge.touched)" in ap)
sys.exit(1 if bad else 0)
