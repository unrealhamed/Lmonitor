"""v1.31.3 - a smaller, minimal Card with two options: its size and its background.

- OverlayCard.qml: 200 x 158 px at 100% (was 330 x 309), scaled by card_size (80..160 %),
  background opacity card_alpha (0..100 %); a see-through card outlines its text.
- Overlay page (card mode): a "Card look" card with the two sliders; the preview follows the size.
- The overlay is wanted when the card has something to show even if every bar item is off."""
import os as _os, sys, time, types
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
S = E.Settings

# ---- 1. settings
chk("defaults: size 100 %, background 70 %", S.DEFAULTS["card_size"] == 100 and S.DEFAULTS["card_alpha"] == 70)
def clean(**kw):
    cfg = dict(S.DEFAULTS, show=dict(S.DEFAULTS["show"])); cfg.update(kw); return S._clean(cfg)
chk("size kept within 80..160, step 5", clean(card_size=10)["card_size"] == 80 and clean(card_size=999)["card_size"] == 160
    and clean(card_size=123)["card_size"] == 125 and clean(card_size="x")["card_size"] == 100)
chk("background within 0..100", clean(card_alpha=-5)["card_alpha"] == 0 and clean(card_alpha=150)["card_alpha"] == 100
    and clean(card_alpha=0)["card_alpha"] == 0)
chk("every game can keep its own card look", "card_size" in S.PROFILE_KEYS and "card_alpha" in S.PROFILE_KEYS)
chk("saved and loaded", '"ov_design", "card_size", "card_alpha"' in engine_source())

# ---- 2. the overlay shows for the card even with every bar item off
ov = read("lmonitor", "qt", "overlay.py")
chk("wanted() follows the design's set", "self.b.overlay_model.show.values()" in ov)

# ---- 3. the card at sizes / backgrounds
_os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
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
model = {"groups": [], "graph": [8.0, 8.2, 16.0, 8.1],
         "card": {"fps": "120", "ft": "8.3 ms", "c_temp": "67°C", "c_use": "88%", "g_temp": "63°C",
                  "g_use": "69%", "r_use": "27%", "r_amt": "4.3/16GB"}}
v = QQuickView(); v.engine().addImportPath(Q); v.rootContext().setContextProperty("backend", Fake())
v.setSource(QUrl.fromLocalFile(_os.path.join(Q, "components", "OverlayCard.qml")))
r = v.rootObject()
chk("card loads", r is not None and not v.errors())
if r is not None:
    r.setProperty("model", model)
    v.setPosition(-9000, -9000); v.resize(400, 300); v.show()
    def settle():
        t0 = time.time()
        while time.time() - t0 < 0.3: app.processEvents()
    def size(): return (r.property("implicitWidth"), r.property("implicitHeight"))
    r.setProperty("style", {"card_size": 100, "card_alpha": 70}); settle()
    chk("100 %: 176 x 104 (1.31.4)", size() == (176, 104))
    r.setProperty("style", {"card_size": 160, "card_alpha": 70}); settle()
    chk("160 %: 282 x 166", size() == (282, 166))
    r.setProperty("style", {"card_size": 80, "card_alpha": 70}); settle()
    chk("80 %: 141 x 83", size() == (141, 83))
    r.setProperty("style", {"card_size": 5, "card_alpha": 70}); settle()
    chk("a size below 80 % is not drawn smaller", size() == (141, 83))
    r.setProperty("style", {}); settle()
    chk("no settings: the default size", size() == (176, 104))
    bg = [i for i in walk(r) if i.objectName() == "cardBg"][0]
    r.setProperty("style", {"card_size": 100, "card_alpha": 0}); settle()
    texts = [i for i in walk(r) if isinstance(i.property("text"), str) and i.property("text")]
    chk("no background: the card is clear", bg.property("color").alphaF() == 0)
    chk("no background: the text gets an outline", r.property("tStyle") == 1 and "style: card.tStyle" in read("lmonitor", "qt", "qml", "components", "OverlayCard.qml"))
    r.setProperty("style", {"card_size": 100, "card_alpha": 100}); settle()
    chk("full background: dark, text without outline",
        abs(bg.property("color").alphaF() - 1.0) < 0.01 and r.property("tStyle") == 0)
    shown = [t.property("text") for t in texts if t.isVisible()]
    chk("the same readings at any size", all(x in shown for x in ("120", "8.3 ms", "67°", "88%", "63°", "69%", "4.3G")))

# ---- 4. settings page
op = read("lmonitor", "qt", "qml", "pages", "OverlayPage.qml")
chk("card look: size and background sliders, only for the card",
    'backend.setSetting("card_size", v)' in op and 'backend.setSetting("card_alpha", v)' in op
    and "from: 80; to: 160" in op and "from: 0; to: 100" in op and "visible: page.isCard" in op)
# 1.40.0: the preview shows the card at its own size (OverlayCard sizes itself from card_size)
chk("the preview follows the card size", "style: backend.settings" in op
    and "card_size" in read("lmonitor", "qt", "qml", "components", "OverlayCard.qml"))
chk("the preview uses the card's own data", "model: backend.sampleBars.card" in op and "backend.overlay.card" not in op)
fa = read("lmonitor", "qt", "qml", "Lmonitor", "fa.js")
for k in ("Card look", "CARD SIZE", "BACKGROUND",
          "Card: FPS, CPU, GPU and RAM in one small vertical card. Its size and background are below."):
    chk("Persian: " + k[:30], '"%s":' % k in fa)

# ---- 5. version and What's new
chk("version 1.31.3 or later", tuple(int(x) for x in E.AppInfo.VERSION.split(".")) >= (1, 31, 3))
e = [x for x in E.WhatsNew.ENTRIES if x["version"] == "1.31.3"][0]
chk("What's new 1.31.3", len(e["slides"]) == 1)
chk("What's new in Persian", all('"%s":' % sl["title"] in fa and '"%s":' % sl["text"] in fa for sl in e["slides"]))

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
