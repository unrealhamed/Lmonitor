"""1.43.0: a laptop's fan taken apart on Home. Its ways out come from the laptop's map; the TUF drawing only for the 507 generation."""
import json, os as _os, re, sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)
QML = _os.path.join(ROOT, "lmonitor", "qt", "qml")
rd = lambda *p: open(_os.path.join(QML, *p), encoding="utf-8").read()
_os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QUrl, QtMsgType, qInstallMessageHandler
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QJSEngine, QQmlComponent, QQmlEngine
from lmonitor.hardware import hardware_layout as H
app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])

# ================================================================ 1. the ways out of every fan of every map
js = QJSEngine()
js.evaluate(rd("yourpc", "fmt.js").replace(".pragma library", ""))
def call(expr):
    r = js.evaluate("JSON.stringify(%s)" % expr)
    return json.loads(r.toString()) if not r.isError() else r.toString()
lap = H.load_chassis()["laptop"]
maps = {k: H._template(lap, k) for k in lap if not k.startswith("_")}
exits = {k: [call("fanExits(%s, %d)" % (json.dumps(m), i)) for i in range(len(m.get("fans", [])))] for k, m in maps.items()}
kind = lambda e: ("back " if e["back"] else "") + ("side" if e["side"] else "")
chk("ASUS TUF: both fans blow out at the back and at the side", [kind(e) for e in exits["asus-tuf-f15"]] == ["back side"] * 2)
chk("... the right fan is the mirror image of the left one", [e["right"] for e in exits["asus-tuf-f15"]] == [False, True])
chk("ASUS TUF: both fans sit close to the side of the case, as on the photo", all(min(x - r - 34, 566 - x - r) < 26 for x, y, r in maps["asus-tuf-f15"]["fans"]))
ls = rd("yourpc", "LaptopScene.qml")
chk("the map's fans look like the opened one, and light up inside a box of their own", "box: sc.fansBox" in ls and all("Blades {" in rd("yourpc", *p) for p in (("parts", "Fan.qml"), ("details", "FanOpen.qml"))))
chk("Victus 15: only at the back", [kind(e) for e in exits["hp-victus-15-fb0"]] == ["back "] * 2)
chk("VivoBook X515 and Aspire E1: only at the side", kind(exits["asus-vivobook-15-x515"][0]) == kind(exits["acer-aspire-e1-572"][0]) == "side")
chk("every drawn fan has a way out, and never one its map does not have",
    all((e["back"] or e["side"]) and (not e["side"] or maps[k].get("side_fins")) and (not e["back"] or maps[k].get("fins")) for k, l in exits.items() for e in l))
chk("no map yet: no error", call("fanExits(null, 0)")["back"] is True)

# ================================================================ 2. the TUF drawing, the speed
tuf = lambda model, key="asus-tuf-f15": call("tuf507(%s)" % json.dumps({"system": {"model": model}, "chassis": {"key": key}}))
chk("the TUF bottom is only for FX507 / FA507", tuf("ASUS TUF Gaming F15 FX507ZI4_FX507ZI") and tuf("ASUS TUF Gaming A15 FA507RM")
    and not tuf("ASUS TUF Gaming F15 FX506HM") and not tuf("ROG Strix FX507", "asus-rog-strix-g15-g513"))
chk("a fan that says nothing is told apart from one that stands still", call("fanRps(undefined)") == -1 and call("fanRps(0)") == 0)

# ================================================================ 3. it loads and works without a warning
warn = []
qInstallMessageHandler(lambda t, c, m: warn.append(m) if t != QtMsgType.QtDebugMsg and "QFontDatabase" not in m and "deploy some" not in m else None)
from lmonitor.qt.airart import AirArt
eng = QQmlEngine(); eng.addImportPath(QML); eng.addImageProvider("air", AirArt())
for key, speeds in (("asus-tuf-f15", [2500, 2800]), ("hp-victus-15-fb0", [0, 0]), ("asus-vivobook-15-x515", [])):
    hw = {"chassis": {"key": key, "laptop": maps[key], "level": "family"}, "system": {"model": "FX507ZI4"}, "gpu": {"discrete": True}}
    src = """import QtQuick
import Lmonitor
Item { id: p; property var hw: (%s); property var yp: ({cpu: {temp: 60, power: 20}, gpu: {temp: 50, power: 30}, fan_full: 6000})
  property var fanSpeeds: %s; property int openFan: 0; function fanName(i) { return "Fan " + i }
  property alias d: l.item
  Loader { id: l; source: "%s"; onLoaded: { item.page = p; item.enter() } } }""" % (json.dumps(hw), json.dumps(speeds),
        QUrl.fromLocalFile(_os.path.join(QML, "yourpc", "details", "FanOpen.qml")).toString())
    c = QQmlComponent(eng); c.setData(src.encode(), QUrl.fromLocalFile(QML + "/x.qml")); o = c.create()
    d = o.property("d") if o else None
    chk("%s: the fan opens" % key, d is not None)
    if d is None: print(c.errorString(), warn); continue
    if key == "asus-tuf-f15":
        chk("its speed as a part of the usual full speed", abs(d.property("share") - 2500 / 6000) < 0.001 and d.property("tuf"))
    if not speeds:
        chk("no speed read: nothing is claimed", not d.property("known") and d.property("share") == 0)
    if speeds == [0, 0]: chk("0 rpm: it stands still, no air", d.property("stopped") and d.property("rps") == 0)
qInstallMessageHandler(None)
chk("no QML warning " + "; ".join(warn[:3]), not warn)

# ================================================================ 4. every text in both languages
fa = rd("Lmonitor", "fa.js"); s = rd("yourpc", "details", "FanOpen.qml")
words = set(re.findall(r'Tr\.t\("([^"]+)"\)', s)) | set(re.findall(r'name: "([^"]+)"', s)) | set(re.findall(r'"(\w+ ways? out: [^"]+)"', s))
miss = [w for w in words if '"%s":' % w not in fa]
chk("Persian for every text %s" % miss, len(words) > 10 and not miss)

print("%d ok, %d bad" % (ok, bad))
sys.exit(1 if bad else 0)
