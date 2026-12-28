"""1.41.1, the Overlay page's previews are fixed pictures with sample numbers: nothing is read, timed or moved for them;
they follow the user's settings; the overlay in a game is as before."""
import os as _os, sys, time
sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
import lmonitor.engine as E
from lmonitor.backend import Backend
from lmonitor.qt.bridge import Bridge
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
Q = _os.path.join(ROOT, "lmonitor", "qt", "qml")
ok = bad = 0
def chk(name, cond):
    global ok, bad
    ok, bad = ok + bool(cond), bad + (not cond)
    print(("PASS " if cond else "FAIL ") + name)
def read(*p):
    with open(_os.path.join(*p), encoding="utf-8") as f: return f.read()
O = E.OverlaySample

# ---- 1. the samples
b = Backend.__new__(Backend)
b.settings = E.Settings()
b.overlay_model = E.OverlayModel.__new__(E.OverlayModel); b.overlay_model.settings = b.settings
b.settings["show"] = dict.fromkeys(E.Metrics.KEYS, True); b.settings["ov_preset"] = "custom"
b.group_colors = lambda: {"FPS": "#ffffff"}
b.fps, b.off_now = type("F", (), {"alive": True})(), set()
bars = b.sample_bars()
txt = lambda v: {i["key"]: i["text"] for g in v["groups"] for i in g["items"]}
full = txt(bars["custom"])
chk("the sample moment: %s" % full, (full["fps"], full["low"], full["g_use"], full["g_temp"], full["c_use"], full["c_temp"]) ==
    ("144", "1%Low 118", "62%", "68°C", "35%", "71°C") and full["r_amt"].startswith("9.8/"))
chk("no missing number", not any("—" in t or "--" in t or "N/A" in t for k, v in bars.items() if k != "idle" for t in txt(v).values()))
chk("minimal shows less; no frame graph where it is not chosen", len(txt(bars["minimal"])) < len(full) and bars["minimal"]["graph"] is None and bars["custom"]["graph"])
chk("the card has its line and values", bars["card"]["graph"] and bars["card"]["card"]["g_temp"] == "68°C")
chk("always the same", b.sample_bars() == bars and b.sample_huds() == b.sample_huds())
b.settings["show"] = dict.fromkeys(E.Metrics.KEYS, False); b.settings["show"].update(fps=True, c_pow=True)
own = b.sample_bars()
chk("the numbers the user picks", txt(own["custom"]) == {k: v for k, v in full.items() if k in ("fps", "c_pow")})
b.settings["hud_items"] = list(E.Hud.ORDER)
for w in (0, 60):
    b.settings["hud_window"] = w
    h = b.sample_huds()[0]
    good = len(h["items"]) == len(E.Hud.ORDER)
    for it in h["items"]:
        ls = it.get("lines") or [it]
        nums = [float(x) for x in it["text"].split(" / ")]
        good = good and all(len(l["series"]) == h["points"] and 0 < min(l["series"]) and max(l["series"]) <= it["max"] for l in ls) \
            and abs(max(l["series"][-1] for l in ls) - nums[0]) < 0.06
    chk("graph overlay, span %d: every line ends at its number and fits its scale" % w, good)

# ---- 2. the page is told only when its picture changes
class Sig:
    def __init__(self): self.n = 0
    def emit(self): self.n += 1
class St: pass
s = St(); s._b = b; s._sample = lambda w: Bridge._sample(s, w)
s.sampleBarsChanged, s.sampleHudsChanged, s.overlayHintsChanged = Sig(), Sig(), Sig()
s._smp_bars, s._smp_huds, s._ov_hints, s._d = b.sample_bars(), b.sample_huds(), Bridge._ov_hints, {}
Bridge.refreshSamples(s); b.settings["graph_secs"] = 60; Bridge.refreshSamples(s)
chk("another setting: no redraw", (s.sampleBarsChanged.n, s.sampleHudsChanged.n) == (0, 0))
b.settings["hud_theme"] = "gold"; Bridge.refreshSamples(s)
chk("the graph overlay's colours: only it", (s.sampleBarsChanged.n, s.sampleHudsChanged.n) == (0, 1))
b.settings["show"]["g_use"] = True; Bridge.refreshSamples(s)
chk("a number more on the bar: only the bar", (s.sampleBarsChanged.n, s.sampleHudsChanged.n) == (1, 1))
s._d = {"ready": True, "can": {"cpu": "missing", "gpu": "ok", "fps": "ok"}, "safe": {"active": False, "game": ""}}
for i in range(3): s._d["cpu"] = i; Bridge._update_hints(s)
chk("hints: told once, not with every reading: %s" % s._ov_hints["gaps"], s.overlayHintsChanged.n == 1 and [g["k"] for g in s._ov_hints["gaps"]] == ["cpu"])
s._d["safe"] = {"active": True, "game": "X"}; Bridge._update_hints(s)
chk("... safe mode too", s.overlayHintsChanged.n == 2 and s._ov_hints["safe"] == {"active": True, "game": "X"})
op, hs = read(Q, "pages", "OverlayPage.qml"), ""
chk("the page takes nothing live", not any(x in op + hs for x in ("backend.preview", "backend.huds", "backend.live", "backend.dashboard", "Clock.dash", "PageOpen(")))
chk("... and says so", op.count('Tr.t("Preview with sample numbers")') == 1 and '"Preview with sample numbers": "پیش‌نمایش با عددهای نمونه"' in read(Q, "Lmonitor", "fa.js"))

# ---- 3. drawn once: no timer runs, nothing moves (and in a game all of it still does)
_os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")      # drawn also while the display sleeps
_os.environ.setdefault("QT_QPA_FONTDIR", _os.path.join(_os.environ.get("WINDIR", "C:/Windows"), "Fonts"))
from PySide6.QtCore import QObject, QUrl
from PySide6.QtQuick import QQuickView
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
def spin(t):
    t0 = time.time()
    while time.time() - t0 < t: app.processEvents()
def load(name, props):
    v = QQuickView(); v.engine().addImportPath(Q); v.setSource(QUrl.fromLocalFile(_os.path.join(Q, "components", name)))
    r = v.rootObject()
    for k, x in props.items(): r.setProperty(k, x)
    v.setPosition(-9000, -9000); v.resize(900, 400); v.show()
    return v, r
def timers(r):
    return [t for t in r.findChildren(QObject) if t.metaObject().className().startswith(("QQmlTimer", "QQuickFrameAnimation"))]
def frames(v, secs):
    n = [0]; f = lambda: n.__setitem__(0, n[0] + 1)
    v.frameSwapped.connect(f); spin(secs); v.frameSwapped.disconnect(f); return n[0]
st = dict(b.settings.data)
for name, props in (("OverlayBar.qml", {"still": True, "style": st, "model": bars["custom"]}), ("OverlayCard.qml", {"still": True, "style": st, "model": bars["card"]}),
                    ("GraphHud.qml", {"animate": False, "style": st, "info": b.sample_huds()[0]})):
    v, r = load(name, props); spin(0.8)
    run = [t for t in timers(r) if t.property("running")]
    n = frames(v, 0.6)
    chk("%s: %d timers, none runs, %d frames drawn while it stands" % (name, len(timers(r)), n), timers(r) and not run and n == 0
        and all(x.property("drawnAt") > 0 for x in r.findChildren(QObject) if x.property("drawnAt") is not None and x.property("visible")))
    v.close()
live = dict(bars["card"], graph_ms=time.time() * 1000)
v, r = load("OverlayCard.qml", {"style": st, "model": live})
spin(0.6); r.setProperty("model", dict(live, graph=list(reversed(live["graph"])), graph_ms=time.time() * 1000))
ran = False
for _ in range(30):
    spin(0.02); ran = ran or any(t.property("running") for t in timers(r))
chk("in a game (still is off) the line still glides", ran)
r.setProperty("model", dict(live, graph_ms=time.time() * 1000)); n = frames(v, 0.2)
chk("... %d frames in 0.2 s (so the count above can see motion)" % n, n > 3)
chk("every tile shows its whole overlay; a long bar line by line", "minScale: 0.15;" in op and "TileBar" not in op
    and 'model: backend.sampleBars.custom; style: page.column' in op and 'r.layout = "v"; return r' in op)       # Custom always stands under each other (user, 2026-12-23)
v.close()
ow, hw = read(Q, "OverlayWindow.qml"), read(Q, "HudWindow.qml")
chk("the real windows: live numbers, moving", "model: w.view;" in ow and "property var view: backend.overlay" in ow and "still" not in ow and "sample" not in ow + hw and "animate: w.visible" in hw)
print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
