"""v1.22.1 - Home cleaned up after the user's photos (Persian, small and maximized window).

- Right now's overlay preview slid out of its box in Persian (the bar turns itself back in the
  mirrored window around the middle of its FULL width, but the bar itself was scaled): now a box is
  scaled, never below 60 %, and the start of the bar (FPS) stays visible.
- Smart insights that do not fit in the card are not drawn half over its edge.
- Narrow cards hide the status badge (the name was cut off); small windows give the cards more room.
- Chart legend no longer under the Real time / 1 min switch.
- "Waiting for PresentMon: PresentMon: stopped" -> plain words.
- "Heated up very fast without more work" only when it ends really hot (laptop CPUs jump 20 °C
  from a short burst on one core - that was a false warning)."""
import os as _os, sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))

ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)

def read(*p): return open(_os.path.join(ROOT, *p), encoding="utf-8").read()

import lmonitor.engine as E
q = lambda *p: read("lmonitor", "qt", "qml", *p)
fit = q("components", "FitBar.qml")
chk("preview: a box is scaled, not the bar", "OverlayBar { id: bar; model: root.model; style: root.style }" in fit
    and "scale: k" in fit and "transformOrigin: Item.TopLeft" in fit)
chk("preview: readable (60 % or more), starts at the visible left in Persian", "Math.max(0.6," in fit
    and "x: Tr.rtl ? root.width - 10 - width * k : 10" in fit)
dash = q("pages", "Dashboard.qml")
chk("insights: only the ones that fit are shown", "visible: 16 + y + height <= insCard.height - 8" in dash)
chk("small windows: more room for the cards", "readonly property bool narrow: width < 980" in dash)
chk("chart legend below the range switch", "x: 20; y: 50; spacing: 16" in dash and "width: 170; height: 32" in dash)
chk("narrow cards: no status badge", "visible: root.width >= 200" in q("components", "MetricTile.qml"))
chk("plain words when the frame counter is not running",
    "The frame counter (PresentMon) is not running" in read("lmonitor", "engine.py") and "Waiting for PresentMon: " not in read("lmonitor", "engine.py"))
A = E.Alerts
def run(seq):
    al, out, t = A(), [], 1000.0
    for s in seq:
        out += al.check(s, None, t)
        t += 1
    return out
base = {"c_temp": 45, "g_temp": 50, "c_use": 5, "g_use": 5, "r_use": 40}
burst = [dict(base, c_temp=45 + i * 1.3, c_use=12) for i in range(20)]       # 45 -> 70 °C, load +7 points
chk("laptop CPU 45 -> 70 °C in a short burst: no warning (was a false 'fan stopped?')",
    "cpu_jump" not in [a["key"] for a in run(burst)])
real = [dict(base, c_temp=66 + i * 1.4, c_use=10) for i in range(20)]       # 66 -> 92 °C, same load
chk("66 -> 92 °C with the same load: still warned", "cpu_jump" in [a["key"] for a in run(real)])
chk("version 1.22.1 or newer", tuple(map(int, E.AppInfo.VERSION.split("."))) >= (1, 22, 1))
print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
