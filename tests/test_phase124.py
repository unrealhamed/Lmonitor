"""1.44.0: the warm air on Home's map (parts/Wind.qml): real fan speed, real temperature, a fixed set of streaks, 30 steps a second at most."""
import json, os, re, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")
from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickView
bad = 0
def chk(name, ok):
    global bad
    bad += not ok
    print(("ok   " if ok else "FAIL ") + name)
Q = os.path.join(ROOT, "lmonitor", "qt", "qml")
read = lambda *p: open(os.path.join(Q, *p), encoding="utf-8").read()
app = QGuiApplication.instance() or QGuiApplication([])

SCENE = '''import QtQuick
import Lmonitor
import "%s"
Item { id: r; width: 400; height: 300
    function vent(k) { return [{x: 100, y: 100, len: 108, dx: 0, dy: -1, reach: 46, k: k}, {x: 300, y: 120, len: 84, dx: 1, dy: 0, reach: 25, k: k}] }
    Wind { id: w; vents: r.vent(0.6) }
    function set(k) { w.vents = vent(k) }
    function lost() { w.vents = [] }
    function lostOne(n) { w.reading = {n: n}; w.vents = []; w.vents = []; w.vents = [] }
    function other(n) { w.of = n; w.vents = [] }
    function temp(t) { w.temps = [[t, "cpu"]]; return String(w.color) }
    function run(n, dt) { for (var i = 0; i < n; ++i) Motion.stepped(dt) }
    function still(on) { Motion.reduced = on }
    function rest(on) { Motion.resting = on }
    function state() { var out = [], p = w.q.p
        for (var i = 0; i < p.length; ++i) { var c = p[i].it; out.push([Math.floor(i / w.each), c.x + c.width / 2, c.y + c.height / 2, c.scale]) }
        return JSON.stringify({busy: w.busy, visible: w.visible, items: w.children.length, wisps: out}) }
    function steps(n, dt) { var c = 0, was = w.step; for (var i = 0; i < n; ++i) { var a = w.q.late[0]; Motion.stepped(dt); if (w.q.late[0] < a) ++c } return c }
    function heat(c, g) { return String(w.tint(w.level([[c, "cpu"], [g, "gpu"]]))) }
    function ink(n) { return String({cold: Tokens.ypRead, cool: Tokens.ypIn, warm: Tokens.ypHeat, hot: Tokens.tempHot}[n]) }
    function hazes() { return JSON.stringify(w.children.filter(function (c) { return c.high !== undefined }).map(function (c) { return {high: Math.round(c.high * 10) / 10} })) }
    function limits() { return JSON.stringify(Tokens.tempLimits.cpu) }
}''' % QUrl.fromLocalFile(os.path.join(Q, "yourpc", "parts")).toString()
from lmonitor.qt.airart import AirArt, W as AW, H as AH
art = AirArt()
v = QQuickView()
v.engine().addImportPath(Q)
v.engine().addImageProvider("air", art)
with tempfile.TemporaryDirectory() as d:
    f = os.path.join(d, "Air.qml")
    open(f, "w", encoding="utf-8").write(SCENE)
    v.setSource(QUrl.fromLocalFile(f))
for e in v.errors():
    print(e.toString())
root = v.rootObject()
chk("it loads", root is not None)
if root is None:
    sys.exit(1)
v.show()
app.processEvents()
from PySide6.QtCore import QMetaObject, Q_ARG, Q_RETURN_ARG, Qt
def call(name, *a):
    return QMetaObject.invokeMethod(root, name, Qt.DirectConnection, Q_RETURN_ARG("QVariant"), *[Q_ARG("QVariant", x) for x in a])
state = lambda: json.loads(call("state"))
seen = lambda s: [w for w in s["wisps"] if w[3] > 0.01]

call("run", 60, 1 / 48)
a = state()
chk("fans turn: streaks at every vent", a["busy"] and {w[0] for w in seen(a)} == {0, 1})
far = []
for _ in range(40):
    call("run", 6, 1 / 48)
    far += seen(state())
chk("they come out of the vent and stay within its reach", all((100 - w[2]) < 46 and 80 < w[1] < 230 if w[0] == 0 else (w[1] - 300) < 25 and 100 < w[2] < 225 for w in far))
chk("nothing new is made while it runs", state()["items"] == a["items"])
chk("30 steps a second at most", call("steps", 72, 1 / 72) <= 30 and call("steps", 48, 1 / 48) <= 30)
n, out = {}, {}
for k in (0.25, 0.42, 0.58, 0.75, 0.92):              # 1500, 2500, 3500, 4500, 5500 rpm of 6000
    call("set", k); call("run", 200, 1 / 48)
    n[k], out[k], was = 0, 0, {}
    for _ in range(240):                               # 5 seconds: how many are out, and how many new ones came
        call("run", 1, 1 / 48)
        w = state()["wisps"]
        n[k] += len([x for x in w if x[3] > 0.01]) / 240
        for i, x in enumerate(w):
            out[k] += x[3] > 0.01 >= was.get(i, 1)
            was[i] = x[3]
print("      streaks out at once", {k: round(v, 1) for k, v in n.items()}, "new in 5 s", out)
ks = sorted(n)
chk("every step of the real fan speeds sends out more air (user, 2026-12-28)", all(out[b] > out[a] and n[b] > n[a] for a, b in zip(ks, ks[1:])))
chk("... 4500 rpm clearly more than 1500", n[0.75] > 2 * n[0.25] and out[0.75] > 3 * out[0.25])
call("set", 0); call("run", 400, 1 / 48)
s = state()
chk("a fan that stands still: nothing comes out, nothing runs", not seen(s) and not s["busy"] and not s["visible"])
call("set", 0.5); call("run", 30, 1 / 48)
chk("... and it comes back with the fan", len(seen(state())) > 0)
call("still", True)
s = state()
chk("animations off: one still picture", s["visible"] and len(seen(s)) > 2)
call("still", False)
call("set", 0.4); call("run", 200, 1 / 48); call("rest", True)
low = len(seen(state())); call("set", 0.8); high = len(seen(state())); call("set", 0.4); again = len(seen(state()))
print("      another program in front: streaks", low, high, again)
chk("another program in front (the one that sets the fans): the picture still follows the fan (user, 2026-12-28)", high > 1.5 * again)
call("rest", False)

lim = json.loads(call("limits")); warm, hot = lim[2], lim[1]
chk("the colour follows the app's own limits", call("heat", warm, 30) == call("ink", "warm") and call("heat", hot, 30) == call("ink", "hot") and call("heat", 55, 50) == call("ink", "cool") and call("heat", 40, 40) == call("ink", "cold"))
rgb = lambda c: [int(c[-6:][i:i + 2], 16) for i in (0, 2, 4)]
for t in range(40, 91):
    r_, g_, b_ = rgb(call("heat", t, 30))
    if g_ > r_ + 25 and g_ > b_ + 25: chk("no olive or lime air at %d °C (user, 2026-12-28)" % t, False)
cs = [rgb(call("heat", t, 30)) for t in (42, 52, 62, 70, 77, 85)]
chk("... and 42, 52, 62, 70, 77 and 85 °C are told apart", all(sum(abs(x - y) for x, y in zip(a, b)) >= 45 for a, b in zip(cs, cs[1:])))

call("set", 0.4); call("run", 400, 1 / 48); lo = [i["high"] for i in json.loads(call("hazes"))]
call("set", 0.8); call("run", 400, 1 / 48); hi = [i["high"] for i in json.loads(call("hazes"))]
print("      the haze reaches", lo, "at 2400 rpm,", hi, "at 4800")
chk("the haze reaches further with a faster fan", all(b > 1.8 * a > 0 for a, b in zip(lo, hi)))
fo = read("yourpc", "details", "FanOpen.qml")
chk("the opened fan has the same warm air and no arrows (user, 2026-12-28)", "Wind {" in fo and "V-98M50" not in fo and "H-86M-80" not in fo)

call("set", 0.6); call("run", 60, 1 / 48)
gone = 0
for i in range(4):
    call("lost"); call("run", 20, 1 / 48); gone += not seen(state())
chk("a failed reading of the fans does not switch the air off (user, 2026-12-28)", gone == 0)
call("lost"); app.processEvents()
chk("... but fans that stay unknown do", not seen(state()))
call("set", 0.6); app.processEvents()
for i in range(4): call("lostOne", i)
app.processEvents()
chk("one failed reading counts once, however often it is worked out (the desktop)", len(seen(state())) > 0)
call("lostOne", 9); app.processEvents()
chk("... five of them end it", not seen(state()))
call("set", 0.6); app.processEvents(); call("other", 1); app.processEvents()
chk("a fan without a speed never shows the air of the fan before", not seen(state()))
call("set", 0.8); call("run", 300, 1 / 48); call("set", 0); last = 99
for _ in range(2000):
    if not json.loads(call("state"))["busy"]: break
    last = max(i["high"] for i in json.loads(call("hazes"))); call("run", 1, 1 / 48)
chk("a fan that stops: the haze sinks to nothing, it does not vanish half way (%.1f)" % last, last < 1.5)
call("still", True); call("set", 0.55); call("set", 0.6); one = seen(state()); call("set", 0.62); call("set", 0.6); two = seen(state())
chk("animations off: the wisps do not jump about with every reading", one and one == two)
call("still", False)
call("set", 0.6)
a_, b_, c_ = call("temp", 60), call("temp", 80), call("temp", 60)
chk("a jump of the temperature is followed softly", sum(abs(x - y) for x, y in zip(rgb(a_), rgb(b_))) < sum(abs(x - y) for x, y in zip(rgb(a_), rgb(call("heat", 80, 30)))))
for _ in range(90): z_ = call("temp", 86); call("run", 8, 1 / 48)          # 1.46.0: slowly, so that a jumping processor does not change the colour all the time
chk("... and reached after some readings", sum(abs(x - y) for x, y in zip(rgb(z_), rgb(call("heat", 86, 30)))) < 40)

lap, des, pal = read("yourpc", "LaptopScene.qml"), read("yourpc", "DesktopScene.qml"), read("yourpc", "parts", "Wind.qml")
chk("an unknown fan speed keeps the plain specks, never a made-up wind", "!fansSure || !fansL.length ? []" in lap and "model: sc.fansSure && !sc.fansL.length && !air.count ? sc.airOut : []" in lap)
chk("it lies under the case, so over no part and no name", all(s.index("Wind {") < s.index(k) for s, k in ((lap, "---- the case (bottom view)"), (des, "what stays in the case"))))
chk("a wisp never changes its opacity (Qt would sort the whole map again each time)", not re.search(r"(\br|\bit)\.opacity", pal))
chk("the old picture stays until the next colour is painted: no blink", pal.count("retainWhileLoading: true") == 2)
from PySide6.QtCore import QSize
from PySide6.QtGui import QColor
pics = [art.requestImage("%d/ff7a45/%d" % (n, 100 if n < 3 else 36), QSize(), QSize()) for n in range(4)]
mid = pics[3].pixelColor(2, AH // 2)
chk("the pictures: three wisps and a haze that is strong at the vent and gone at its end", all(any(p.pixelColor(x, y).alpha() > 200 for x in range(AW) for y in range(AH)) for p in pics[:3])
    and 75 < mid.alpha() < 95 and abs(mid.red() - 255) < 6 and abs(mid.green() - 122) < 6 and pics[3].pixelColor(AW - 1, AH // 2).alpha() < 3 and pics[3].pixelColor(2, 0).alpha() < 10)
chk("a name that makes no sense gives an empty picture", art.requestImage("x/y", QSize(), QSize()).pixelColor(50, 32).alpha() == 0)
chk("no Canvas: painting it for every colour made the fans stutter (user, 2026-12-28)", "Canvas" not in pal.replace("a Canvas held", ""))
fmt = read("yourpc", "fmt.js")
chk("a blade moves less than a quarter of the way to the next one in a picture (48 a second, 13 blades)", "0.9 * Math.min(1, rpm / (full || 6000))" in fmt and 0.9 * 360 / 48 < 360 / 13 / 4)
chk("... on a desktop too", "return F.fanRps(v, lv.fan_full || 3000)" in des and "return fanRps(r)" in des and "r / 1500" not in des)
chk("... a graphics card's fan at 0 stands still, a pump turns with its own speed (2026-12-28)", "if (F.known(r)) return fanRps(r)" in des and "sc.pump ? sc.pump.rpm : null" in des)

# the numbers of the whole window come in turns (Lmonitor/Clock.qml)
CK = """import QtQuick
import Lmonitor
Item {
    function told(n) { Clock.told = {ready: true, n: n, yp: {n: n}} }
    function on(b) { Motion.active = b; Motion.reduced = false; Motion.resting = false }
    function beat() { Clock.beat(0.02) }
    function seen() { return [Clock.dash.n || 0, Clock.map ? Clock.map.n : 0].join() }
    property real sum: 0
    Connections { target: Motion; function onStepped(dt) { sum += dt; last = dt } }
    property real last: 0
    function go(dts) { sum = 0; var out = []; for (var i = 0; i < dts.length; ++i) { Clock.beat(dts[i]); out.push(last) } return out.join() }
}"""
v2 = QQuickView(); v2.engine().addImportPath(Q)
with tempfile.TemporaryDirectory() as d:
    f = os.path.join(d, "Turns.qml"); open(f, "w", encoding="utf-8").write(CK); v2.setSource(QUrl.fromLocalFile(f))
root = v2.rootObject()
def do(name, *a):
    return QMetaObject.invokeMethod(root, name, Qt.DirectConnection, Q_RETURN_ARG("QVariant"), *[Q_ARG("QVariant", x) for x in a])
do("on", False); do("told", 1); a = do("seen")
chk("nothing moves: new numbers are there at once", a == "1,1")
do("on", True); do("told", 2); a = do("seen"); do("beat"); b = do("seen"); do("beat"); c = do("seen")
chk("Home moves: first the pages, one beat later the drawing (user, 2026-12-28: the fans stuttered)", (a, b, c) == ("1,1", "2,1", "2,2"))
do("told", 3); do("told", 4)
chk("... and without a beat the numbers never stay behind", do("seen") == "4,4")
do("told", 5); do("on", False)
chk("... nor when the movement stops", do("seen") == "5,5")
do("on", True); do("go", [0.021] * 40)
st = [float(x) for x in do("go", [0.018, 0.024, 0.019, 0.023, 0.021, 0.017, 0.025]).split(",")]
chk("the steps are even though the measured time jitters", max(st) - min(st) < 0.0015 and abs(sum(st) - 0.147) < 0.004)
chk("no jump after a hiccup", float(do("go", [0.4]).split(",")[-1]) < 0.035)
# a fan's speed (parts/Spin.qml)
SP = """import QtQuick
import Lmonitor
import "%s"
Item {
    Spin { id: sp }
    function go(rps, sec) { Motion.active = true; Motion.reduced = false; sp.rps = rps; for (var t = 0; t < sec; t += 0.02) sp.onStepped(0.02); return sp.cur }
}""" % QUrl.fromLocalFile(os.path.abspath(os.path.join(Q, "yourpc", "parts"))).toString()
v3 = QQuickView(); v3.engine().addImportPath(Q)
with tempfile.TemporaryDirectory() as d:
    f = os.path.join(d, "Turn.qml"); open(f, "w", encoding="utf-8").write(SP); v3.setSource(QUrl.fromLocalFile(f))
spin = lambda rps, sec: round(QMetaObject.invokeMethod(v3.rootObject(), "go", Qt.DirectConnection, Q_RETURN_ARG("QVariant"), Q_ARG("QVariant", rps), Q_ARG("QVariant", sec)), 2)
chk("a fan that never says its speed turns slowly", spin(-1, 6) == 0.4)
chk("one reading that fails is no other speed: a slow fan stays slow, one that stands still does not start (2026-12-28)", (spin(0.18, 8), spin(-1, 3)) == (0.18, 0.18) and (spin(0, 8), spin(-1, 3)) == (0, 0))
chk("... silent for longer: the slow even turn again", spin(-1, 8) == 0.4)

do("on", False)
chk("no timer or animation of its own", not re.search(r"\b(Timer|FrameAnimation|NumberAnimation|Behavior)\b", pal))
print("FAILED" if bad else "all ok")
sys.exit(1 if bad else 0)
