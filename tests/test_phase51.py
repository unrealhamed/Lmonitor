"""v1.22.2 - "Save as picture" works in the installed program; the overlay no longer crashes.

- error.log of the user: 'QWindow' object has no attribute 'grabWindow' - the installed program
  got a plain window object that cannot draw itself. Now Qt draws the window content itself
  (grabToImage) and the report part is cut out (only what is in the window: no black band).
- error.log: "unsupported format string passed to NoneType" in the bar's FPS texts - the graph
  overlay stored a missing frame time in the same "last good number" the bar used. Now each
  keeps its own, and a missing frame time shows "-- ms"."""
import os as _os, sys, tempfile, time
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from srcread import engine_source
sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)
def read(*p): return open(_os.path.join(ROOT, *p), encoding="utf-8").read()

sess = read("lmonitor", "qt", "qml", "pages", "SessionsPage.qml")
chk("picture drawn by Qt itself, then cut out", "root.grabToImage(function (res)" in sess and "tools.cropImage(" in sess)
_os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtGui import QGuiApplication, QImage, QColor
app = QGuiApplication.instance() or QGuiApplication([])
from lmonitor.qt.tools import Tools
d = tempfile.mkdtemp()
src, dst = _os.path.join(d, "w.png"), _os.path.join(d, "r.png")
img = QImage(400, 300, QImage.Format_RGB32); img.fill(QColor("#123456")); img.save(src)
t = Tools.__new__(Tools)
chk("cut out the report area", Tools.cropImage(t, src, 100, 50, 300, 250, 400, dst) and QImage(dst).size().width() == 200)
img.save(src)
chk("a report longer than the window: only the part inside (no black band)",
    Tools.cropImage(t, src, 0, 100, 400, 900, 400, dst) and QImage(dst).height() == 200)
img.save(src)
chk("mirrored (Persian) corners work too", Tools.cropImage(t, src, 300, 50, 100, 250, 400, dst) and QImage(dst).width() == 200)

import lmonitor.engine as E
E.WinApi.foreground_pid = staticmethod(lambda: 10)
m = E.FpsMonitor()
p = m.ProcData(); p.name = "g.exe"; now = time.time()
p.recent.append((now - 3, 7.0)); p.last = now - 3; m.procs[10] = p
p.held_hud = (now, 140.0, None)                  # the graph overlay had no frame time
p.held = None
snap = m.snapshot(False)
chk("bar does not take the graph overlay's reading (no crash; 1.28.2: a 3 s old frame = a stall, a low number)",
    # 1.30.0: the frame time is the average of the same frames as the FPS (the stall included)
    snap is None or (snap[0] < 140 and abs(snap[3] - 1000.0 / snap[0]) < 0.5))
ov = engine_source()
chk("a missing frame time shows '-- ms'", '"ft": (f"{ft:.1f}ms" if ft else "-- ms", None)' in ov)
chk("version 1.22.2 or newer", tuple(map(int, E.AppInfo.VERSION.split("."))) >= (1, 22, 2))
print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
