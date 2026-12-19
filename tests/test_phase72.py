"""v1.31.2 - the Card drawn after the user's reference picture, a clearer required-update window,
a real download bar.

- Overlay > Design > Card: one fixed vertical card (330 x 309): FPS + frame time + frame-time line,
  CPU and GPU temperature / load, RAM used - each with a ring. No options: OverlayModel reads a fixed
  set of values for it (CARD_SHOW), whatever the bar is set to show. English only.
- MandatoryUpdate.qml: plain, meaningful text (no jokes).
- UpdateProgress.qml: percent, MB done / total, speed (from real samples), time left; used by the
  required-update window and the update banner. bridge sends done / total bytes."""
import os as _os, sys, types, time
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from srcread import engine_source
sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)
def read(*p): return open(_os.path.join(ROOT, *p), encoding="utf-8").read()
import lmonitor.engine as E

# ---- 1. the card reads a fixed set of values
OM = E.OverlayModel
chk("card keys: exactly the picture's values",
    OM.CARD_KEYS == ("fps", "ft", "graph", "c_temp", "c_use", "g_temp", "g_use", "r_use", "r_amt"))
chk("card show: only those, all of them",
    all(OM.CARD_SHOW[k] == (k in OM.CARD_KEYS) for k in E.Metrics.KEYS))
class St(dict):
    show = {k: (k == "n_down") for k in E.Metrics.KEYS}
st = St(ov_design="card")
om = OM(st, None, None, None, None)
chk("card design: the bar's choice is ignored", om.show is OM.CARD_SHOW)
st["ov_design"] = "bar"
chk("bar design: the user's choice", om.show is st.show)
src = engine_source()
chk("need() and system() follow the design", "self.show" in src.split("def need")[1].split("def ")[0])

from lmonitor.backend import Backend
from lmonitor.engine import Metrics, Theme
s = St(order=Metrics.default_order(), ov_design="card")
fake = types.SimpleNamespace(settings=s, value_hex=Backend.value_hex, overlay_parts=Backend.overlay_parts,
                             group_colors=lambda: {"FPS": Theme.WHITE, "GPU": "#76b900", "CPU": "#0071c5",
                                                   "RAM": Theme.GRAY, "NET": Theme.NET_COLOR, "FAN": Theme.FAN_COLOR})
T = {"fps": ("120", None), "ft": ("8.3 ms", None), "c_use": ("88%", None), "c_temp": ("67°C", None),
     "g_use": ("69%", None), "g_temp": ("63°C", None), "r_use": ("27%", None), "r_amt": ("4.3/16GB", None),
     "__graph": [8.3, 8.1, 17.0, 8.4, 8.2]}
view = Backend.overlay_view(fake, T)
chk("overlay_view: a card dict with the picture's values",
    view.get("card") == {"fps": "120", "ft": "8.3 ms", "c_temp": "67°C", "c_use": "88%", "g_temp": "63°C",
                         "g_use": "69%", "r_use": "27%", "r_amt": "4.3/16GB"})
chk("overlay_view: missing values are '--'", Backend.overlay_view(fake, {})["card"]["g_temp"] == "--")

# ---- 2. the card renders like the picture
_os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QUrl, QTimer, QObject, Property, Signal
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

def render(model):
    v = QQuickView(); v.engine().addImportPath(Q)
    v.rootContext().setContextProperty("backend", Fake())
    v.setSource(QUrl.fromLocalFile(_os.path.join(Q, "components", "OverlayCard.qml")))
    errs = [e.toString() for e in v.errors()]
    r = v.rootObject()
    if r is None: return v, None, errs, [], []
    r.setProperty("model", model)
    v.setPosition(-9000, -9000); v.resize(400, 400); v.show()
    t0 = time.time()
    while time.time() - t0 < 0.6: app.processEvents()
    items = walk(r)
    texts = [i.property("text") for i in items if isinstance(i.property("text"), str) and i.isVisible()]
    rings = [(i.property("frac"), i.property("tone").name(), i.property("missing")) for i in items
             if i.property("frac") is not None and i.property("tone") is not None and i.isVisible()]
    return v, r, errs, texts, rings

v1, r, errs, texts, rings = render(view)
chk("card loads with no QML errors", r is not None and not errs)
if r is not None:
    chk("card size: fixed (1.31.4: 176 x 104 at 100%)", (r.property("implicitWidth"), r.property("implicitHeight")) == (176, 104))
    for want in ("FPS", "120", "8.3 ms", "CPU", "GPU", "RAM", "67°", "88%", "63°", "69%", "4.3G"):
        chk("card shows " + want, want in texts)
    chk("only the picture's rows (no NET / FAN / clocks)", not any(t in texts for t in ("NET", "FAN", "VRAM", "MHz")))
    chk("three rings (1.31.4: loads and RAM)", len(rings) == 3)
    fr = sorted(round(f, 2) for f, _, _ in rings)
    chk("ring fills: loads, RAM as % of all memory", fr == [0.27, 0.69, 0.88])
    tones = {round(f, 2): c for f, c, _ in rings}
    chk("colors: high load red, load green",
        tones[0.88] == "#ff453a" and tones[0.69] == "#30d158" and tones[0.27] == "#30d158")
    chk("English only", not any(any("؀" <= ch <= "ۿ" for ch in t) for t in texts))
v2, r2, errs2, texts2, rings2 = render(Backend.overlay_view(fake, {}))
chk("no readings: '--' and empty rings, no errors",
    r2 is not None and not errs2 and "--" in texts2 and "-- ms" in texts2 and all(m for _, _, m in rings2))

# ---- 3. settings page: nothing to customize for the card
op = read("lmonitor", "qt", "qml", "pages", "OverlayPage.qml")
chk("Overlay page: card mode hides density, opacity, contents, orientation, text size",
    op.count("visible: !page.isCard") >= 3 and 'visible: page.preset === "custom"' in op and 'readonly property bool isCard: s.ov_design === "card"' in op)

# ---- 4. required-update window and the download bar
mu = read("lmonitor", "qt", "qml", "components", "MandatoryUpdate.qml")
chk("required update: plain text", "Update Lmonitor to keep using it" in mu and "time travel" not in mu.lower()
    and "Your settings and game history are kept" in mu)
chk("required update uses the new download bar", "UpdateProgress {" in mu)
chk("the update banner uses it too", "UpdateProgress {" in read("lmonitor", "qt", "qml", "Main.qml"))
br = read("lmonitor", "qt", "bridge.py")
chk("bridge sends done / total bytes", '"done": int(done), "total": int(total or 0)' in br)
fa = read("lmonitor", "qt", "qml", "Lmonitor", "fa.js")
for k in ("Update Lmonitor to keep using it", "Downloading version ", "Installing - Lmonitor will restart by itself",
          "Your settings and game history stay as they are.", " s left", " min left"):
    chk("Persian text: " + k.strip(), '"%s":' % k in fa)

v = QQuickView(); v.engine().addImportPath(Q)
v.setSource(QUrl.fromLocalFile(_os.path.join(Q, "components", "UpdateProgress.qml")))
up = v.rootObject()
chk("UpdateProgress loads", up is not None and not v.errors())
if up is not None:
    up.setProperty("width", 500)
    v.setPosition(-9000, -9000); v.resize(520, 120); v.show()
    def texts_now():
        t0 = time.time()
        while time.time() - t0 < 0.3: app.processEvents()
        return [i.property("text") for i in walk(up) if isinstance(i.property("text"), str) and i.isVisible()]
    up.setProperty("u", {"state": "downloading", "version": "1.31.2", "progress": 0.25, "done": 10485760, "total": 41943040})
    t = texts_now()
    chk("download: percent and MB", "25%" in t and any("10.0 / 40.0 MB" in x for x in t))
    chk("download: the version", any("1.31.2" in x for x in t))
    time.sleep(0.5)
    up.setProperty("u", {"state": "downloading", "version": "1.31.2", "progress": 0.5, "done": 20971520, "total": 41943040})
    t = texts_now()
    chk("download: speed and time left from real samples", "50%" in t and any("MB/s" in x and "left" in x for x in t))
    up.setProperty("u", {"state": "verifying", "version": "1.31.2"})
    chk("verifying: says so", any("signature" in x for x in texts_now()))
    up.setProperty("u", {"state": "ready", "version": "1.31.2"})
    t = texts_now()
    chk("installing: restart and a check mark", "✓" in t and any("restart" in x for x in t))

# ---- 5. version and What's new
chk("version 1.31.2 or later", tuple(int(x) for x in E.AppInfo.VERSION.split(".")) >= (1, 31, 2))
e = [x for x in E.WhatsNew.ENTRIES if x["version"] == "1.31.2"][0]
chk("What's new 1.31.2", len(e["slides"]) == 2)
chk("What's new text in Persian", all('"%s":' % sl["title"] in fa and '"%s":' % sl["text"] in fa for sl in e["slides"]))
art = read("lmonitor", "qt", "qml", "components", "WhatsNewArt.qml")
chk("What's new art exists", all('"%s"' % sl["art"] in art for sl in e["slides"]))

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
