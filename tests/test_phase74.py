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

# ---- 1. the card: its look
src = read("lmonitor", "qt", "qml", "components", "OverlayCard.qml")
chk("calm system colors", all(c in src for c in ('"#30D158"', '"#FFD60A"', '"#FF9F0A"', '"#FF453A"')))
chk("fixed-width digits (numbers do not jump)", 'font.features: {"tnum": text.indexOf("--") < 0 ? 1 : 0}' in src)
chk("Segoe UI Variable (the Windows 11 system font)", '"Segoe UI Variable"' in src)
chk("hairline light edge + dark outer edge", "0.13 * card.edgeK" in src and "0.45 * card.edgeK" in src)

_os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_os.environ.setdefault("QT_QPA_FONTDIR", _os.path.join(_os.environ.get("WINDIR", "C:/Windows"), "Fonts"))   # the real fonts, as the app
from PySide6.QtCore import QUrl, QObject, Property, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickView
app = QGuiApplication.instance() or QGuiApplication(sys.argv)
Q = _os.path.join(ROOT, "lmonitor", "qt", "qml")
class Fake(QObject):
    changed = Signal()
    @Property(int, notify=changed)
    def interval(self): return 1000
def walk(it):
    out = []
    for c in it.childItems():
        out.append(c); out += walk(c)
    return out
def settle():
    t0 = time.time()
    while time.time() - t0 < 0.3: app.processEvents()
v = QQuickView(); v.engine().addImportPath(Q); v.rootContext().setContextProperty("backend", Fake())
v.setSource(QUrl.fromLocalFile(_os.path.join(Q, "components", "OverlayCard.qml")))
r = v.rootObject()
chk("card loads", r is not None and not v.errors())
if r is not None:
    v.setPosition(-9000, -9000); v.resize(400, 300); v.show()
    def texts():
        settle()
        return {i.property("text"): i for i in walk(r) if isinstance(i.property("text"), str) and i.isVisible()}
    r.setProperty("model", {"groups": [], "graph": [8.0, 8.2, 16.0, 8.1], "card": {
        "fps": "120", "ft": "8.3 ms", "c_temp": "67°C", "c_use": "88%", "g_temp": "63°C", "g_use": "69%",
        "r_use": "27%", "r_amt": "4.3/16GB"}})
    t = texts()
    chk("176 x 104 at 100 %", (r.property("implicitWidth"), r.property("implicitHeight")) == (176, 104))
    chk("temperatures next to the names, colored: 67° orange, 63° yellow",
        "67°" in t and "63°" in t and t["67°"].property("color").name() == "#ff9f0a" and t["63°"].property("color").name() == "#ffd60a")
    chk("loads with %, RAM used in G", "88%" in t and "69%" in t and "4.3G" in t)
    fps, lab = t["120"], t["FPS"]
    chk("FPS name right after the number", 0 < lab.x() - (fps.x() + fps.implicitWidth()) < 10)
    r.setProperty("model", {"groups": [], "graph": None, "card": dict.fromkeys(
        ("fps", "ft", "c_temp", "c_use", "g_temp", "g_use", "r_use", "r_amt"), "--")})
    t = texts()
    chk("no readings: '--' everywhere, nothing made up", "--" in t and "-- ms" in t and not any(x.endswith("%") for x in t))
    r.setProperty("model", {"groups": [], "graph": None, "card": dict(fps="1440", ft="0.7 ms", c_temp="91°C", c_use="100%",
        g_temp="45°C", g_use="7%", r_use="81%", r_amt="12.9/16GB")})
    t = texts()
    chk("4-digit FPS: the name moves along, no overlap", t["FPS"].x() > t["1440"].x() + t["1440"].implicitWidth())
    chk("hot 91° red, cool 45° green", t["91°"].property("color").name() == "#ff453a" and t["45°"].property("color").name() == "#30d158")
    chk("the widest values stay inside the card",
        all(i.mapToItem(r, i.property("contentWidth"), 0).x() <= 172 for k, i in t.items() if k in ("100%", "12.9G")))

# ---- 2. required-update window: the title keeps to its box
mu = read("lmonitor", "qt", "qml", "components", "MandatoryUpdate.qml")
chk("title: limited width, wraps", "x: 80; width: parent.width - 80" in mu and "wrapMode: Text.WordWrap; maximumLineCount: 2" in mu)
chk("the header grows with a wrapped title", "height: Math.max(72, head.implicitHeight)" in mu)
fa = read("lmonitor", "qt", "qml", "Lmonitor", "fa.js")
chk("Persian title is short", '"Update Lmonitor to keep using it": "برای ادامه، Lmonitor را به‌روز کنید"' in fa)

# ---- 3. version and What's new
chk("version 1.31.4 or later", tuple(int(x) for x in E.AppInfo.VERSION.split(".")) >= (1, 31, 4))
e = [x for x in E.WhatsNew.ENTRIES if x["version"] == "1.31.4"][0]
chk("What's new 1.31.4", len(e["slides"]) == 2)
chk("What's new in Persian", all('"%s":' % sl["title"] in fa and '"%s":' % sl["text"] in fa for sl in e["slides"]))

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
