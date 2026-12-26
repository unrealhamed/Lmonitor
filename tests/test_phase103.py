"""1.42.0: the guided tour, "What's new" after an update (components/Tour.qml, lmonitor/data/tour.json + whatsnew.json) and the
small FPS picture of a session only in a big window. The tour runs here for real, without a screen."""
import os, sys, re, glob
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["QT_QUICK_BACKEND"] = "software"
bad = 0
def chk(name, cond):
    global bad
    bad += not cond; print("PASS" if cond else "FAIL", name)
Q = os.path.join(ROOT, "lmonitor", "qt", "qml")
def rd(*p): return open(os.path.join(*p), encoding="utf-8").read()
import lmonitor.engine as E
W = E.WhatsNew

# ---- 1. the data: a page and a part that exist, an icon, both languages, short
main, nav = rd(Q, "Main.qml"), rd(Q, "components", "NavMenu.qml")
allqml = "".join(rd(f) for f in glob.glob(os.path.join(Q, "**", "*.qml"), recursive=True))
labels = set(re.findall(r'label: "([^"]+)"', main)) | {"Home"}
spots = set(re.findall(r'Spot \{ name: "([^"]+)"', allqml)) | {"nav." + k for k in re.findall(r'key: "(\w+)"', main)}
icons = rd(Q, "Lmonitor", "icons.js")
steps, vers = W.tour(), W.versions()
for s in steps + [x for v in vers for x in v["items"]]:
    t = s["title"][0]
    miss = [x for x in s["spot"] if x not in spots]
    chk("'%s': its page, part and icon exist %s" % (t, miss or ""), s["page"] in labels and s["spot"] and not miss and re.search(r"\b%s\b" % s["icon"], icons))
    chk("'%s': English and Persian, short" % t, all(len(s[k]) == 2 and all(s[k]) and re.search("[\u0600-\u06ff]", s[k][1]) for k in ("title", "text"))
        and len(s["title"][0]) <= 34 and max(map(len, s["text"])) <= 135)
shown = [s for s in steps if s.get("home") != "classic"]
chk("5 to 7 steps, one short line each", 5 <= len(shown) <= 7 and all(max(map(len, s["text"])) <= 75 for s in steps))
chk("the last one says it is a beta", steps[-1]["spot"] == ["beta"])
chk("the versions stand newest first", [v["version"] for v in vers] == sorted((v["version"] for v in vers), key=W.parse, reverse=True))
chk("this version has its block, 3 to 6 items", W.latest(E.AppInfo.VERSION)["version"] == E.AppInfo.VERSION and all(3 <= len(v["items"]) <= 6 for v in vers))
chk("the build takes the texts along", "lmonitor\\data" in rd(ROOT, "scripts", "build_app.bat"))

# ---- 2. when it comes, and how it is remembered
may = re.search(r"tourMay: (.*?)\n(.*?)\n", main); may = may.group(1) + may.group(2)
chk("never in the tray, under the intro, or in a game", all(x in may for x in ("shown", "!introHolding", "!gaming", "!backend.covered")))
chk("a game that starts closes it, and it is not counted as seen", 'end("wait")' in main and 'if (how !== "wait")' in main)
chk("What's new goes before the welcome", 'openTour(win.tourNews.items ? "news" : "welcome"' in main)
keys = [x for x in main.split("\n") if x.strip().startswith("Shortcut {") and "goBack" not in x]
chk("no key opens the search or changes the window over it", len(keys) >= 8 and all(any(w in x for w in ("!win.blocked", "win.free(", "!win.covered")) for x in keys)
    and "function free(key) { return !blocked && " in main and "covered: blocked ||" in main)
ab, pp = rd(Q, "pages", "About.qml"), rd(Q, "pages", "PersonalizePage.qml")
chk("About: the tour and What's new again, once each (1.44.0: they were on Settings too)", ab.count("showTour()") == 1 and ab.count("showWhatsNew()") == 1
    and "showTour()" not in pp and "showWhatsNew()" not in pp)
chk("the old boxes are gone", not any(os.path.exists(os.path.join(Q, "components", n + ".qml")) for n in ("Onboarding", "WhatsNew", "WhatsNewArt")))
se = rd(Q, "pages", "SessionsPage.qml")
chk("the small FPS picture only in a big window, the arrow always", "active: page.big && row.near" in se and "Window.Maximized" in se and "page.fpsMark(row.se.tone)" in se)

# ---- 3. the walk
from PySide6.QtCore import QObject, Property, QUrl, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickView
from PySide6.QtQml import QQmlExpression, QQmlEngine
from PySide6.QtTest import QTest
app = QGuiApplication([])
class Back(QObject):
    settings = Property("QVariantMap", lambda s: {"overlay_key": "F8"}, constant=True)
    dashboard = Property("QVariantMap", lambda s: {}, constant=True)
view = QQuickView(); view.engine().addImportPath(Q); back = Back(); view.engine().rootContext().setContextProperty("backend", back)
src = """import QtQuick
import Lmonitor
import "%s"
Item { id: w; width: 1280; height: 800
    property string page: ""; property bool tourReady: true; property Item pageScroller: fl; property string how: ""; 
    function tourPage(p) { page = p } function inside(i, o) { for (var p = i; p; p = p.parent) if (p === o) return true; return false }
    function fa(on) { Tr.lang = on ? "fa" : "en" } function still(on) { Motion.still = on }
    Rectangle { id: a; x: 100; y: 100; width: 300; height: 60; Spot { name: "a" } }
    Rectangle { id: b; x: 500; y: 100; width: 300; height: 60; Spot { name: "b" } }
    Flickable { id: fl; x: 400; y: 300; width: 400; height: 300; contentHeight: 2000; contentWidth: 400; Item { width: 400; height: 2000; Rectangle { y: 1500; width: 200; height: 50; Spot { name: "c" } } } }
    Tour { id: tour; anchors.fill: parent; app: w; kind: "welcome"; onClosed: function (h) { w.how = h }
           steps: [{page: "P1", spot: ["a"], title: ["One", "یک"], text: ["Key {key}", "کلید {key}"]}, {page: "P2", spot: ["nope", "b"], title: ["Two", "دو"], text: ["x", "x"]},
                   {page: "P3", spot: ["nope"], title: ["Lost", "گم"], text: ["x", "x"]}, {page: "P4", spot: ["c"], title: ["Three", "سه"], text: ["x", "x"]}] }
}""" % QUrl.fromLocalFile(os.path.join(Q, "components")).toString()
import tempfile
f = os.path.join(tempfile.mkdtemp(), "T.qml"); open(f, "w", encoding="utf-8").write(src)
warn = []; view.engine().warnings.connect(lambda l: warn.extend(x.toString() for x in l))
def start():
    view.setSource(QUrl()); view.engine().clearComponentCache(); view.setSource(QUrl.fromLocalFile(f)); view.show(); view.requestActivate(); QTest.qWait(150)
    r = view.rootObject()
    def js(e):
        x = QQmlExpression(QQmlEngine.contextForObject(r), r, e); v = x.evaluate(); v = v[0] if isinstance(v, tuple) else v
        if x.hasError(): print("JS", e, x.error().toString())
        return v
    return r, js
def part(name):
    def walk(i):
        return i if i.objectName() == name else next((x for x in map(walk, i.childItems()) if x), None)
    return walk(r)
def until(c, ms=5000):
    for _ in range(ms // 25):
        if c(): return True
        QTest.qWait(25)
    return False
def key(k): QTest.keyClick(view, k)
r, t = start()
chk("the test window loads %s" % [e.toString() for e in view.errors()], r is not None)
at = lambda: (t("tour.kind"), int(t("tour.at")), t("tour.settled"))
chk("starts with the welcome", at()[0] == "welcome")
key(Qt.Key_Return); chk("Enter starts the walk", until(lambda: at() == ("walk", 0, True)) and r.property("page") == "P1")
ring = part("tourRing"); QTest.qWait(700)
chk("the ring stands around the part", abs(ring.property("hx") - 93) < 2 and abs(ring.property("hw") - 314) < 2)
chk("the person's own key stands in the text", part("tourText").property("text") == "Key F8")
key(Qt.Key_Right); chk("arrow: next; the second name is used when the first is not there", until(lambda: at() == ("walk", 1, True)))
key(Qt.Key_Left); chk("arrow: back", until(lambda: at() == ("walk", 0, True)))
key(Qt.Key_Right); until(lambda: at() == ("walk", 1, True)); key(Qt.Key_Right)
chk("a missing part is left out quietly", until(lambda: at() == ("walk", 2, True)) and r.property("page") == "P4" and t("tour.cur.title[0]") == "Three")
QTest.qWait(500); chk("its page scrolls to the part", t("fl.contentY") > 1200)
key(Qt.Key_Return); chk("the last card", until(lambda: at()[0] == "done"))
key(Qt.Key_Return); chk("done", until(lambda: r.property("how") == "done"))
r, t = start(); key(Qt.Key_Escape); chk("Esc on the welcome: later", until(lambda: r.property("how") == "later"))
r, t = start(); t("still(true)"); t("fa(true)"); key(Qt.Key_Return); until(lambda: at() == ("walk", 0, True))
chk("no animations: the ring is there at once", abs(ring.property("hx") - 93) < 2 if (ring := part("tourRing")) else False)
key(Qt.Key_Left); chk("Persian: the left arrow goes on", until(lambda: at() == ("walk", 1, True)))
key(Qt.Key_Escape); chk("Esc in the walk: skip", until(lambda: r.property("how") == "skip"))
warn = [x for x in warn if "Tour.qml" in x or "Spot" in x]
chk("no QML warnings %s" % warn[:3], not warn)
print("RESULT:", "ALL OK" if not bad else "%d FAILED" % bad)
sys.stdout.flush(); os._exit(1 if bad else 0)
