"""Lighter Home and quicker pages (1.44.0): one beat for what moves, pages read ahead under the pointer, no intro facts for nothing."""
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


ck, mn, nav, yp = read("qml", "Lmonitor", "Clock.qml"), read("qml", "Main.qml"), read("qml", "components", "NavMenu.qml"), read("qml", "yourpc", "YourPcPage.qml")
chk("one beat for everything that moves: no slower one for Home or slow lines", "running: clk.beating\n" in ck.replace("\r", "") and "lowBeat" not in mn + ck)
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
