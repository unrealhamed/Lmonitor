"""1.43.0: Home's cooler, processor and graphics card are lifted out of the drawing itself (yourpc/lift.js, parts/Lift.qml, details/*Lift.qml)."""
import glob, json, os as _os, re, sys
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
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QJSEngine
app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])

# ================================================================ 1. the way it is looked at
js = QJSEngine(); r = js.evaluate(rd("yourpc", "lift.js").replace(".pragma library", ""))
chk("lift.js runs", not r.isError())
def call(expr):
    r = js.evaluate("JSON.stringify(%s)" % expr)
    return json.loads(r.toString()) if not r.isError() else r.toString()
R = [220, 200, 60, 60]
for f in ("laptop", "processor", "card"):
    a, b = call("%s(0, %s)" % (f, R)), call("%s(2, %s)" % (f, R))
    chk(f + ": at rest it is the map itself", a["s"] == 1 and a["f"] == 1 and a["lift"] == 0 and not any(a["dy"]))
    chk(f + ": opened, it leans back only a little and is never turned", abs(b["f"] - 0.74) < 1e-6)
    steps = [call("%s(%s, %s)" % (f, i / 50, R)) for i in range(101)]
    chk(f + ": no jump on the way", max(abs(p["dy"][0] - q["dy"][0]) for p, q in zip(steps, steps[1:])) < 40 and max(abs(p["s"] - q["s"]) for p, q in zip(steps, steps[1:])) < 0.25)

# ================================================================ 2. light: only there while it is needed, nothing moves by itself
lap, des, page, lift = rd("yourpc", "LaptopScene.qml"), rd("yourpc", "DesktopScene.qml"), rd("yourpc", "YourPcPage.qml"), rd("yourpc", "parts", "Lift.qml")
chk("the layers are only made while something is lifted", all('setSource("details/" + f + ".qml"' in s and '"%s"' % n in s and 'if (!wanted) { source = ""; return }' in s for n, s in (("LaptopLift", lap), ("DesktopLift", des))))
chk("with animations off it is there at once", "if (Motion.reduced || t === to) { t = to; arrived(to); return }" in lift)
chk("no moving dash has a program of its own", all("PathInterpolator" not in rd("yourpc", "parts", f) for f in ("HeatDash.qml", "Airflow.qml")))
chk("the warm air lies on the case and leans back with it", re.search(r"Level \{[^{}]*show: sc\.restK\s+Repeater \{[^{}]*(\{[^{}]*\}[^{}]*)*Airflow", lap) and all(re.search(r"Level \{[^{}]*show: sc\.restK\s+Wind \{", s) for s in (lap, des)))
chk("the names come back once the parts lie in their places", all("(1 - focusK) * (1 - L.cl(" in s for s in (lap, des)))
chk("a reading beside a layer is right from its first moment", "count" not in rd("yourpc", "parts", "DLabel.qml"))
chk("the old pictures are gone", not [f for f in ("LaptopChips", "GpuExploded", "CpuCores", "Iso") if glob.glob(_os.path.join(QML, "yourpc", "*", f + ".qml"))])

# ================================================================ 3. every text in both languages
fa = rd("Lmonitor", "fa.js"); miss = set()
for f in ("LaptopScene.qml", "DesktopScene.qml", "Panel.qml", "details/LaptopLift.qml", "details/DesktopLift.qml"):
    s = rd("yourpc", *f.split("/"))
    for w in re.findall(r'Tr\.t\("((?:[^"\\]|\\.)*)"\)', s) + re.findall(r'\bname: "([^"]+)"', s):
        if re.search("[A-Za-z]{3}", w) and '"%s":' % w not in fa and w not in ("CPU", "GPU", "RAM", "VRAM"): miss.add(w)
chk("Persian for every text %s" % sorted(miss), not miss)

print("%d ok, %d bad" % (ok, bad))
sys.exit(1 if bad else 0)
