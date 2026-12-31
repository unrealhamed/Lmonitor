"""The warm air on Home's map (parts/Wind.qml): real fan speed, real temperature, a fixed set of comets on their lines (1.46.0), 30 steps a second at most."""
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
        for (var i = 0; i < p.length; ++i) { var c = p[i].it; out.push([Math.floor(i / w.each), c.x + c.width / 2, c.y + c.height / 2, c.scale, p[i].ph || 0]) }
        return JSON.stringify({busy: w.busy, visible: w.visible, items: w.children.length, wisps: out}) }
    function steps(n, dt) { var c = 0, was = w.step; for (var i = 0; i < n; ++i) { var a = w.q.late[0]; Motion.stepped(dt); if (w.q.late[0] < a) ++c } return c }
    function heat(c, g) { return String(w.tint(w.level([[c, "cpu"], [g, "gpu"]]))) }
    function ink(n) { return String({cool: Tokens.ypIn, warm: Tokens.ypHeat, hot: Tokens.ypHot}[n]) }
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
chk("fans turn: comets at every vent", a["busy"] and {w[0] for w in seen(a)} == {0, 1})
far = []
for _ in range(40):
    call("run", 6, 1 / 48)
    far += seen(state())
chk("they come out of the vent and stay within its reach", all((100 - w[2]) < 46 and 80 < w[1] < 230 if w[0] == 0 else (w[1] - 300) < 25 and 100 < w[2] < 225 for w in far))
chk("nothing new is made while it runs", state()["items"] == a["items"])
chk("30 steps a second at most", call("steps", 72, 1 / 72) <= 30 and call("steps", 48, 1 / 48) <= 30)
reach = lambda: [i["high"] for i in json.loads(call("hazes"))]
far, out = {}, {}
for k in (0.25, 0.42, 0.58, 0.75, 0.92):              # 1500, 2500, 3500, 4500, 5500 rpm of 6000
    call("set", k); call("run", 300, 1 / 48)
    far[k], out[k], was = reach()[0], 0, {}
    for _ in range(480):                               # 10 seconds: how many new ones came
        call("run", 1, 1 / 48)
        for i, x in enumerate(state()["wisps"]):
            out[k] += x[4] < was.get(i, 0) - 0.5
            was[i] = x[4]
print("      the lines reach", far, "new comets in 10 s", out)
ks = sorted(far)
chk("every step of the real fan speeds sends the air further and faster (user, 2026-12-28)", all(out[b] > out[a] and far[b] > far[a] for a, b in zip(ks, ks[1:])))
chk("... 4500 rpm clearly more than 1500", far[0.75] > 2 * far[0.25] and out[0.75] > 2.8 * out[0.25])
call("set", 0); call("run", 3, 1 / 48)
first, was, new, left = len(seen(state())), {}, 0, []
for _ in range(500):
    call("run", 1, 1 / 48); w = state()["wisps"]; left.append(len([x for x in w if x[3] > 0.01]))
    for i, x in enumerate(w):
        new += x[3] > 0.01 and x[4] < was.get(i, 0); was[i] = x[4]
chk("0 rpm: no new comet; those on their way finish it, one after the other (%d on their way)" % first, first > 5 and new == 0 and left == sorted(left, reverse=True) and len(set(left)) > 4 and left[-1] == 0)
s = state()
chk("a fan that stands still: nothing comes out, nothing runs", not seen(s) and not s["busy"] and not s["visible"])
call("set", 0.5); call("run", 30, 1 / 48)
chk("... and it comes back with the fan", len(seen(state())) > 0)
call("still", True)
s = state()
chk("animations off: one still picture", s["visible"] and len(seen(s)) > 2)
call("still", False)
call("set", 0.4); call("run", 200, 1 / 48); call("rest", True)
low = reach()[0]; call("set", 0.8); high = reach()[0]; call("set", 0.4); again = reach()[0]
print("      another program in front: the lines reach", low, high, again)
chk("another program in front (the one that sets the fans): the picture still follows the fan (user, 2026-12-28)", high > 1.5 * again)
call("rest", False)

lim = json.loads(call("limits")); warm, hot = lim[2], lim[1]
chk("the colour follows the app's own limits", call("heat", warm, 30) == call("ink", "warm") and call("heat", hot, 30) == call("ink", "hot") and call("heat", 55, 50) == call("ink", "cool") and call("heat", 40, 40) == call("ink", "cool"))
rgb = lambda c: [int(c[-6:][i:i + 2], 16) for i in (0, 2, 4)]
for t in range(40, 91):
    r_, g_, b_ = rgb(call("heat", t, 30))
    if g_ > r_ + 25 and g_ > b_ + 25: chk("no olive or lime air at %d °C (user, 2026-12-28)" % t, False)
cs = [rgb(call("heat", t, 30)) for t in (52, 62, 70, 77, 85)]
chk("... and 52, 62, 70, 77 and 85 °C are told apart", all(sum(abs(x - y) for x, y in zip(a, b)) >= 25 for a, b in zip(cs, cs[1:])))

call("set", 0.4); call("run", 400, 1 / 48); lo = [i["high"] for i in json.loads(call("hazes"))]
call("set", 0.8); call("run", 400, 1 / 48); hi = [i["high"] for i in json.loads(call("hazes"))]
print("      the lines reach", lo, "at 2400 rpm,", hi, "at 4800")
chk("the lines reach further with a faster fan", all(b > 1.5 * a > 0 for a, b in zip(lo, hi)))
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
chk("a fan that stops: the lines sink to nothing, they do not vanish half way (%.1f)" % last, last < 1.5)
call("still", True); call("set", 0.55); call("set", 0.6); one = seen(state()); call("set", 0.62); call("set", 0.6); two = seen(state())
chk("animations off: the comets do not jump about with every reading", one and one == two)
call("still", False)
call("set", 0.6)
a_, b_, c_ = call("temp", 60), call("temp", 80), call("temp", 60)
chk("a jump of the temperature is followed softly", sum(abs(x - y) for x, y in zip(rgb(a_), rgb(b_))) < sum(abs(x - y) for x, y in zip(rgb(a_), rgb(call("heat", 80, 30)))))
for _ in range(90): z_ = call("temp", 86); call("run", 8, 1 / 48)          # 1.46.0: slowly, so that a jumping processor does not change the colour all the time
chk("... and reached after some readings", sum(abs(x - y) for x, y in zip(rgb(z_), rgb(call("heat", 86, 30)))) < 40)

lap, des, pal = read("yourpc", "LaptopScene.qml"), read("yourpc", "DesktopScene.qml"), read("yourpc", "parts", "Wind.qml")
chk("an unknown fan speed keeps the plain specks, never a made-up wind", "!fansSure || !fansL.length ? []" in lap and "model: sc.fansSure && !sc.fansL.length && !air.count ? sc.airOut : []" in lap)
chk("it lies under the case, so over no part and no name", all(s.index("Wind {") < s.index(k) for s, k in ((lap, "---- the case (bottom view)"), (des, "what stays in the case"))))
chk("a comet never changes its opacity (Qt would sort the whole map again each time)", not re.search(r"(\br|\bit)\.opacity", pal))
chk("the old picture stays until the next colour is painted: no blink", pal.count("retainWhileLoading: true") == 3)
from PySide6.QtCore import QSize
from PySide6.QtGui import QColor
ask = lambda n: art.requestImage(n, QSize(), QSize())
comet, streak, glow, lines = ask("comet/ff7a45/100"), ask("streak/ff7a45/100"), ask("glow/ff7a45/36"), ask("lines-88-110-0-0/ff7a45/50")
line = [comet.pixelColor(x, AH // 2).alpha() for x in range(4, AW - 8)]
thick = lambda x: sum(comet.pixelColor(x, y).alpha() > 60 for y in range(AH))
chk("a comet: nothing at its end, brighter and wider to its head, paler there (in the light look one colour)", line[0] < 25 and line[-1] > 240 and all(b >= a - 3 for a, b in zip(line, line[1:]))
    and thick(AW - 12) > thick(40) and comet.pixelColor(AW - 14, AH // 2).blue() > streak.pixelColor(AW - 14, AH // 2).blue() + 20)
mid = glow.pixelColor(1, glow.height() // 2)
chk("the light at the mouth: strong at the vent, gone at its edges", 75 < mid.alpha() < 95 and abs(mid.red() - 255) < 6 and all(glow.pixelColor(x, y).alpha() < 3 for x, y in ((glow.width() - 1, glow.height() // 2), (1, 0), (1, glow.height() - 1))))
def crossed(x): return sum(lines.pixelColor(x, y).alpha() > 25 > lines.pixelColor(x, y - 1).alpha() for y in range(1, lines.height()))
edge = [lines.pixelColor(x, y).alpha() for x in range(lines.width()) for y in (0, 1, lines.height() - 2, lines.height() - 1)] + [lines.pixelColor(lines.width() - 1, y).alpha() for y in range(lines.height())]
chk("the lines: five ways out of a top vent, none cut at an edge, gone at their end", crossed(20) == 5 and max(edge) < 8)
chk("a name that makes no sense gives an empty picture", art.requestImage("x/y", QSize(), QSize()).pixelColor(50, AH // 2).alpha() == 0)
import shutil, subprocess
from lmonitor.qt import airart
NODE = shutil.which("node")
probe = [(f / 7, i, 5, side, m, r_, l_) for f in range(8) for i in (0, 3) for side in (False, True) for m in (0, 2) for r_, l_ in ((88, 112), (36, 84), (134, 204))]
js = 'const fs=require("fs"),vm=require("vm");const A=vm.runInNewContext(fs.readFileSync(process.argv[1],"utf8")+";(Air)",{Math,isNaN});console.log(JSON.stringify(JSON.parse(process.argv[2]).map(p=>A.off(...p))))'
qm = "import QtQuick\nimport \"%s\"\nItem { Wind { id: w } function go(l) { return JSON.stringify(JSON.parse(l).map(function (p) { return w.off.apply(w, p) })) } }" % QUrl.fromLocalFile(os.path.join(Q, "yourpc", "parts")).toString()
vo = QQuickView(); vo.engine().addImportPath(Q); vo.engine().addImageProvider("air", AirArt())
with tempfile.TemporaryDirectory() as d:
    f = os.path.join(d, "Off.qml"); open(f, "w", encoding="utf-8").write(qm); vo.setSource(QUrl.fromLocalFile(f))
a = json.loads(QMetaObject.invokeMethod(vo.rootObject(), "go", Qt.DirectConnection, Q_RETURN_ARG("QVariant"), Q_ARG("QVariant", json.dumps(probe))))
b = [airart.off(*p) for p in probe]
chk("the comets run exactly on the drawn lines", max(abs(x - y) for x, y in zip(a, b)) < 1e-6)
if NODE:
    c = json.loads(subprocess.run([NODE, "-e", js, os.path.join(ROOT, "native", "core", "phone", "map.js"), json.dumps(probe)], capture_output=True, text=True, creationflags=0x08000000).stdout)
    chk("... and the phone's are the same", max(abs(x - y) for x, y in zip(a, c)) < 1e-6)
    # the phone's own air: 30 steps a second also while the page moves at 60; 0 rpm; a still picture
    js2 = """const fs=require("fs"),vm=require("vm");const A=vm.runInNewContext(fs.readFileSync(process.argv[1],"utf8")+";(Air)",{Math,isNaN});const v=k=>[{x:0,y:0,len:110,dx:0,dy:-1,reach:88,k}],on=a=>a.p[0].filter(p=>p.on).length,r={};
const a=new A();a.set(v(.8),false);let n=0,was=a.p[0][0].ph;for(let i=0;i<60;++i){a.step(1/60);if(a.p[0][0].ph!==was){++n;was=a.p[0][0].ph}}r.steps=n;const b=a.p[0];r.pool=b.length;
a.set(v(0),false);let born=0,l=[],ph=b.map(p=>p.ph);for(let i=0;i<400;++i){a.step(1/30);b.forEach((p,j)=>{if(p.on&&p.ph<ph[j])++born;ph[j]=p.ph});l.push(on(a))}r.born=born;r.first=l[0];r.last=on(a);r.far=a.far[0];r.steady=l.every((x,i)=>!i||x<=l[i-1]);r.same=a.p[0]===b;
const c=new A();c.set(v(.6),true);r.still=on(c);r.stillfar=c.far[0]>40;console.log(JSON.stringify(r))"""
    r = json.loads(subprocess.run([NODE, "-e", js2, os.path.join(ROOT, "native", "core", "phone", "map.js")], capture_output=True, text=True, creationflags=0x08000000).stdout)
    chk("the phone: 30 steps a second also while the page moves at 60, a fixed set of comets", 28 <= r["steps"] <= 31 and r["pool"] == 10 and r["same"])
    chk("... 0 rpm: no new comet, those on their way finish, the lines sink", r["born"] == 0 and r["first"] > 5 and r["last"] == 0 and r["steady"] and r["far"] < 0.5)
    chk("... animations off: a still picture", r["still"] > 5 and r["stillfar"])
# rule 16: what the air may cost. A step moves at most 40 small pictures; the old one with 52 took the same (1.44.0, measured beside it)
call("still", False); call("set", 0.9); call("run", 100, 1 / 48)
import time
t0 = time.process_time(); call("run", 3000, 1 / 48); cost = (time.process_time() - t0) / 3000 * 1000
print("      one step of the air: %.3f ms" % cost)
chk("one step of the air stays under 0.25 ms, with no more pictures than before", cost < 0.25 and len(state()["wisps"]) <= 13 * 2)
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
    function beating() { return Clock.beating || Motion.moving }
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
do("on", False); chk("Home hidden or the window made small: no beat at all, so the air stands still", do("beating") is False)
do("told", 1); a = do("seen")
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
