"""v1.31.4 - the Card redrawn as design "B - Widget" (picked by the user from three
mockups), and the Persian title of the required-update window kept inside its box."""
import os as _os, sys, time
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

# ---- 2. required-update window: the title keeps to its box
mu = read("lmonitor", "qt", "qml", "components", "MandatoryUpdate.qml")
chk("title: limited width, wraps", "x: 80; width: parent.width - 80" in mu and "wrapMode: Text.WordWrap; maximumLineCount: 2" in mu)
chk("the header grows with a wrapped title", "height: Math.max(72, head.implicitHeight)" in mu)
fa = read("lmonitor", "qt", "qml", "Lmonitor", "fa.js")
chk("Persian title is short", '"Update Lmonitor to keep using it": "برای ادامه، Lmonitor را به‌روز کن"' in fa)

# ---- 3. version and What's new
chk("version 1.31.4 or later", tuple(int(x) for x in E.AppInfo.VERSION.split(".")) >= (1, 31, 4))

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
