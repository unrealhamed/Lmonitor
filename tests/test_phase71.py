"""v1.31.0 - the "Card" overlay design and a real-time / bug audit.

- Overlay > Design: "bar" (the classic bar, unchanged, the default) or "card" (OverlayCard.qml: a tile
  per group, rings for load / temperature, the FPS number with its frame-time line). Same data as the bar.
- CPU temperature / power / clock in the bar were read every 2 s in a game: now every 1 s while shown.
- Network speeds: the steady clock (a clock set back froze them), no old speeds after a failed reading,
  none while the reader is stale.
- Main.qml: "Later" on the update bar wrote win.laterVersion, which does not exist (the property is
  on stage): error.log 'Cannot assign to non-existent property "laterVersion"' and the bar stayed.
- SessionsPage.qml: opening a game rebuilt the list and deleted the clicked row mid-click:
  error.log "page is not defined" / "Cannot read property 'pick' of undefined"."""
import os as _os, sys, types, hashlib, json
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)
def read(*p): return open(_os.path.join(ROOT, *p), encoding="utf-8").read()
def sha(*p): return hashlib.sha256(open(_os.path.join(ROOT, *p), "rb").read().replace(b"\r\n", b"\n")).hexdigest()
import lmonitor.engine as E

# ---- 1. the design setting
S = E.Settings
chk("design: bar by default", S.DEFAULTS["ov_design"] == "bar" and S.DESIGNS == ("bar", "card"))
cfg = dict(S.DEFAULTS, ov_design="neon", show=dict(S.DEFAULTS["show"]))
chk("an unknown design becomes the bar", S._clean(cfg)["ov_design"] == "bar")
cfg = dict(S.DEFAULTS, ov_design="card", show=dict(S.DEFAULTS["show"]))
chk("card is kept", S._clean(cfg)["ov_design"] == "card")
chk("every game can keep its own design", "ov_design" in S.PROFILE_KEYS)
src = read("lmonitor", "engine.py")
chk("the design is loaded from settings.json", 'for k in ("pos", "x", "y", "layout", "ov_design"' in src)

# ---- 2. the classic bar is unchanged
chk("OverlayBar.qml unchanged (1.30.0)",
    sha("lmonitor", "qt", "qml", "components", "OverlayBar.qml") == "2176196f687a0f75822964cde175f93edf37a5b23cc38b8ba4c2c2cdcc31bb12")
chk("FitBar.qml unchanged (1.30.0)",
    sha("lmonitor", "qt", "qml", "components", "FitBar.qml") == "c7c7eb6c5e518034970451545e1478f28f6280e9b8887ada890e1519258a0551")
ow = read("lmonitor", "qt", "qml", "OverlayWindow.qml")
chk("overlay window: one design at a time (Loader: bar or card)",
    'sourceComponent: w.card ? cardDesign : barDesign' in ow and 'backend.settings.ov_design === "card"' in ow)
op = read("lmonitor", "qt", "qml", "pages", "OverlayPage.qml")
chk("settings: a Design card and the preview of the chosen design",
    'backend.setSetting("ov_design"' in op and "FitCard {" in op and "FitBar {" in op)

# ---- 3. CPU sensors in a game while the bar shows them
class Reader:
    def __init__(self): self.pokes = []
    def poke(self, fast=None): self.pokes.append(fast)
gr, nr, cr = Reader(), Reader(), Reader()
gpu = types.SimpleNamespace(available=True, _lhm=False, _reader=lambda: gr,
                            read=lambda show, nvml_only=False: (50, 60, 100, 2000, (2.0, 8.0)), hot=lambda: 70)
net = types.SimpleNamespace(_bg=nr, read=lambda: None, total=lambda: (1000.0, 500.0))
class St(dict):
    show = {k: True for k in E.Metrics.KEYS}
st = St(net_unit="bytes")
cpu = types.SimpleNamespace(available=True, _bg=cr, usage=lambda: 10.0, read=lambda a, b, c: (50, 20, 3000, False))
mem = types.SimpleNamespace(ram=lambda: types.SimpleNamespace(percent=40, used=4 * 1024 ** 3, total=16 * 1024 ** 3),
                            swap=lambda: types.SimpleNamespace(total=0, percent=0, used=0))
om = E.OverlayModel(st, cpu, gpu, mem, None)
om.network = net
om.system(fast=False)
chk("not in a game: CPU sensors at their own pace", cr.pokes == [])
om.system(fast=True)
chk("in a game with CPU temp shown: CPU sensors every 1 s", cr.pokes == [1.0] and E.OverlayModel.CPU_FAST == 1.0)
cr.pokes.clear()
for k in ("c_temp", "c_pow", "c_clk"):
    st.show[k] = False
om.system(fast=True)
chk("only usage shown: the sensor library is not asked more often", cr.pokes == [])
st.show.update(c_temp=True)
cpu.available = False
om.system(fast=True)
chk("no CPU sensors at all: nothing started", cr.pokes == [])

# ---- 4. network speeds
nw = E.NetworkReader()
seq = []
T = types.SimpleNamespace(recv=0, sent=0, up=True, speed=1000, hardware=True, kind="ethernet")
def table():
    if seq and seq[0] == "fail":
        seq.pop(0); raise OSError("busy")
    T.recv += 1000000; T.sent += 500000
    return {"eth": T}
real_table, real_time = E.interface_table, E.time
E.interface_table = table
clock = {"mono": 100.0, "wall": 5000.0}
fake = types.SimpleNamespace(**{k: getattr(real_time, k) for k in dir(real_time) if not k.startswith("_")})
fake.monotonic = lambda: clock["mono"]
fake.time = lambda: clock["wall"]
E.time = fake
try:
    nw._read()
    clock["mono"] += 1.0; clock["wall"] += 1.0; nw._read()
    d1 = nw.total()[0]
    chk("speed measured (%s B/s)" % d1, d1 is not None and abs(d1 - 1000000) < 1)
    clock["mono"] += 1.0; clock["wall"] -= 3600.0          # Windows sets the clock back an hour
    nw._read()
    d2 = nw.total()[0]
    chk("clock set back: speeds keep coming (%s)" % d2, d2 is not None and abs(d2 - 1000000) < 1)
    seq.append("fail")
    clock["mono"] += 1.0; nw._read()
    chk("a failed reading: no old speeds shown as live", nw.total() == (None, None))
    clock["mono"] += 1.0; nw._read()
    clock["mono"] += 1.0; nw._read()
    chk("and speeds come back after it", nw.total()[0] is not None)
finally:
    E.interface_table, E.time = real_table, real_time
nw2 = E.NetworkReader()
nw2.speeds = {"eth": (5.0, 5.0)}; nw2.info = {"eth": (True, 1000)}
nw2._bg.stale = lambda now=None: True
chk("a stuck reader: speeds shown as -- (not its last ones)", nw2.total() == (None, None))

# ---- 5. the two QML errors from error.log
mq = read("lmonitor", "qt", "qml", "Main.qml")
chk('"Later": writes the property where it is (stage), not win', "win.laterVersion" not in mq
    and "onClicked: stage.laterVersion = backend.update.version" in mq)
sp = read("lmonitor", "qt", "qml", "pages", "SessionsPage.qml")
chk("Sessions: the row keeps what it needs before the list is rebuilt",
    "var pg = page, g = row.gr" in sp and "pg.pick(newest)" in sp)

# ---- 6. the card drawn (off-screen), with real overlay data
_os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_os.environ.setdefault("QT_QPA_FONTDIR", "C:/Windows/Fonts")
from PySide6.QtCore import QUrl, QObject, Property, Signal, QCoreApplication
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlComponent, QQmlEngine
from PySide6.QtQuick import QQuickItem, QQuickWindow
app = QGuiApplication.instance() or QGuiApplication([])
from lmonitor.backend import Backend


class Fake(QObject):
    changed = Signal()

    @Property(int, notify=changed)
    def interval(self):
        return 1000


def view(t, show=None):
    sh = {k: True for k in E.Metrics.KEYS}
    sh.update(show or {})
    s = St(order=E.Metrics.default_order()); s.show = sh
    fk = types.SimpleNamespace(settings=s, value_hex=Backend.value_hex, overlay_parts=Backend.overlay_parts,
                               group_colors=lambda: {"FPS": "#ffffff", "GPU": "#76b900", "CPU": "#0071c5",
                                                     "RAM": "#9e9e9e", "NET": "#62c8ff", "FAN": "#a0e0a0"})
    return Backend.overlay_view(fk, t)


W = None
live = {"fps": ("120", W), "avg": ("Avg 118", W), "low": ("1%Low 92", W), "ft": ("8.3 ms", W),
        "c_use": ("88%", "#ff5252"), "c_temp": ("67°C", "#ffd54f"), "c_pow": ("--", W), "c_clk": ("4200MHz", W),
        "g_use": ("69%", W), "g_temp": ("63°C", W), "g_hot": ("--", W), "g_pow": ("98W", W), "g_clk": ("2310MHz", W),
        "g_mem": ("5.2/8GB", W), "r_use": ("54%", W), "r_amt": ("8.6/16GB", W), "r_swap": ("Swap 4% 0.7GB", W),
        "n_down": ("↓ 1.2MB/s", W), "n_up": ("↑ 85KB/s", W), "fans": ("CPU 3900 · GPU 4100 rpm", W),
        "__graph": [8.3, 8.4, 17.0, 8.2, 8.3]}
eng = QQmlEngine()
eng.addImportPath(_os.path.join(ROOT, "lmonitor", "qt", "qml"))
eng.rootContext().setContextProperty("backend", Fake())
comp = QQmlComponent(eng, QUrl.fromLocalFile(_os.path.join(ROOT, "lmonitor", "qt", "qml", "components", "OverlayCard.qml")))
card = comp.create()
chk("OverlayCard loads without QML errors (%s)" % [e.toString() for e in comp.errors()], card is not None and not comp.errors())
def walk(it):
    """every item below `it` in the visual tree (delegates are not QObject children)"""
    out = []
    for c in it.childItems():
        out.append(c); out += walk(c)
    return out


if card is not None:
    # positioners lay out only inside a window (off-screen platform; far off any screen anyway)
    qw = QQuickWindow()
    qw.setPosition(-9000, -9000); qw.resize(900, 700)
    card.setParentItem(qw.contentItem())
    qw.show()
    card.setProperty("style", {"text": 11, "alpha": 80, "layout": "v", "value_hex": "#ffffff", "font_resolved": "Consolas"})
    card.setProperty("model", view(live))
    for _ in range(10):
        app.processEvents()
    tiles = [c for c in walk(card) if c.property("kind") in ("fps", "ring", "text")]
    chk("one tile per group (%d)" % len(tiles), len(tiles) == 6)
    w1, h1 = card.property("implicitWidth"), card.property("implicitHeight")
    chk("vertical: a tall card (%dx%d)" % (w1, h1), h1 > w1 > 100)
    rings = [c for c in walk(card) if c.property("caption") not in (None, "")
             and c.property("frac") is not None]
    fr = sorted(round(r.property("frac"), 2) for r in rings)
    chk("rings: GPU load/temp, CPU load/temp, RAM - no ring for the missing hot spot (%s)" % fr,
        fr == [0.54, 0.63, 0.67, 0.69, 0.88])
    first = [r for r in rings if abs(r.property("frac") - 0.88) < 0.01][0]
    chk("a warning color comes from the bar's colors (CPU load red)", first.property("tone").name() == "#ff5252")
    chk("a missing reading names its unit (CPU power '-- W')",
        card.line([{"key": "c_pow", "value": "--", "unit": ""}]) == "-- W")
    gen = len(tiles)
    for i, t in enumerate(tiles):
        t.setProperty("lmMark", i + 1)                 # a mark on the very objects
    t2 = dict(live, fps=("121", W), c_use=("40%", W))
    card.setProperty("model", view(t2))
    for _ in range(3):
        app.processEvents()
    tiles2 = [c for c in walk(card) if c.property("kind") in ("fps", "ring", "text")]
    chk("a new reading reuses the tiles (no rebuild)", [t.property("lmMark") for t in tiles2] == list(range(1, gen + 1)))
    rings2 = [c for c in walk(card) if c.property("caption") not in (None, "") and c.property("frac") is not None]
    chk("and moves the ring to the new reading (40%)", any(abs(r.property("frac") - 0.40) < 0.01 for r in rings2))
    t3 = dict(live, c_temp=("--", W))
    card.setProperty("model", view(t3))
    for _ in range(3):
        app.processEvents()
    rings3 = [c for c in walk(card) if c.property("caption") not in (None, "") and c.property("frac") is not None]
    chk("a sensor without a reading: an empty ring and '--' (never an old value)",
        any(r.property("frac") < 0 and r.property("value") == "--" for r in rings3))
    card.setProperty("style", {"text": 11, "alpha": 80, "layout": "h", "value_hex": "#ffffff", "font_resolved": "Consolas"})
    for _ in range(3):
        app.processEvents()
    chk("horizontal: a wide card (%dx%d)" % (card.property("implicitWidth"), card.property("implicitHeight")),
        card.property("implicitWidth") > 3 * card.property("implicitHeight"))

# ---- 7. version and What's new
fa = read("lmonitor", "qt", "qml", "Lmonitor", "fa.js")
wn = [e for e in E.WhatsNew.ENTRIES if e["version"] == "1.31.0"][0]
chk("version 1.31.0 with What's new in Persian too", tuple(map(int, E.AppInfo.VERSION.split("."))) >= (1, 31, 0)
    and all(json.dumps(x["title"])[1:-1] in fa and json.dumps(x["text"], ensure_ascii=False)[1:-1] in fa for x in wn["slides"]))
art = read("lmonitor", "qt", "qml", "components", "WhatsNewArt.qml")
chk("its own animation (card)", wn["slides"][0]["art"] == "card" and 'visible: art.kind === "card"' in art)
for k in ("Bar", "Card", "LOAD", "TEMP", "HOT SPOT", "USED", "AVG", "1% LOW", "Design"):
    if '"%s":' % k not in fa:
        chk("Persian for %s" % k, False)

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
