"""Lighter Home and quicker pages (1.44.0): the map's slow beat, pages read ahead under the pointer, no intro facts for nothing."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests", "stubs")]
from lmonitor.qt import pace  # noqa: E402

bad = []


def chk(name, good):
    print(("ok   " if good else "FAIL ") + name)
    if not good:
        bad.append(name)


def read(*p):
    return open(os.path.join(ROOT, "lmonitor", "qt", *p), encoding="utf-8").read()


# a whole number of refreshes, near 30 a second, 25 to 38 pictures
for hz in (50, 59.94, 60, 75, 90, 100, 120, 144, 165, 240, 360):
    ms = pace.slow_ms(hz)
    n = ms * hz / 1000.0
    chk("slow beat at %s Hz: %d ms, %.1f refreshes" % (hz, ms, n), 26 <= ms <= 40 and abs(n - round(n)) < 0.2 and ms > pace.step_ms(hz))
chk("an unknown screen counts as 60 Hz", pace.slow_ms(0) == pace.slow_ms(None) == 33)

ck, mn, nav, yp = read("qml", "Lmonitor", "Clock.qml"), read("qml", "Main.qml"), read("qml", "components", "NavMenu.qml"), read("qml", "yourpc", "YourPcPage.qml")
chk("the slow beat only for the map by itself and for lines that creep", "half: slow && !awake && beating && _fast === 0 && !Motion.nearby" in ck)
chk("the full beat stands still meanwhile", "running: clk.beating && !clk.half" in ck)
chk("an open part is drawn at the full beat", 'property: "nearby"; value: page.openPart !== "" || page.busy' in yp)
chk("the timer stops with it (hidden, another page)", "backend.setSlowBeat(Clock.half ? win.screenHz : 0)" in mn)
chk("a resting pointer does not keep it awake", "p.x === was.x && p.y === was.y" in mn)
chk("a page is read ahead when pointed at", nav.count("nav.app.warm(") == 2 and "Component.Asynchronous" in mn)

import lmonitor.backend as BK  # noqa: E402
from lmonitor.hardware import intro_info  # noqa: E402
asked = []
intro_info.read = lambda *a: asked.append(1) or {"brand": "X"}


class B:
    settings = {"intro": "off"}
    gpu = type("G", (), {"display_name": staticmethod(lambda: "")})
    windows_animations = staticmethod(lambda: True)
    intro_plan = BK.Backend.intro_plan


b = B()
chk("no start animation: its facts are not read", b.intro_plan()["mode"] == "none" and not asked)
B.settings = {"intro": "on"}
chk("with it: read as before", b.intro_plan() == {"brand": "X", "mode": "full"} and asked == [1])
sys.exit(1 if bad else 0)
