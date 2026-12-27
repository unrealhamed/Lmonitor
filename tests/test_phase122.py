"""1.44.0: rest when nobody looks, one beat for the overlay, a place for each look, and the download screen of a required update."""
import os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from lmonitor import engine as E, updater
from lmonitor.backend import Backend
from lmonitor.qt import pace
bad = 0
def chk(name, ok):
    global bad
    bad += not ok
    print(("ok   " if ok else "FAIL ") + name)
read = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
Q = ("lmonitor", "qt", "qml")

# ---- each look of the bar's window keeps its own place
OP, S = E.OverlayPresets, E.Settings
place = lambda s: (s["pos"], s["x"], s["y"], s["monitor"])
s = dict(S.DEFAULTS, on=True, hud_on=False, ov_preset="card", ov_design="card", show=OP.simple_show())
s.update(pos="custom", x=1500, y=900, monitor="primary")
def pick(key):
    s.update(OP.values(key, s))
    clean = S._clean(dict(S.DEFAULTS, **s)); s.clear(); s.update(clean)
pick("minimal"); chk("a look never placed stays where the window is", place(s) == ("custom", 1500, 900, "primary"))
s.update(pos="center", x=None, y=None)
pick("card"); chk("the dashboard comes back to its corner", place(s) == ("custom", 1500, 900, "primary"))
pick("custom"); s.update(pos="bl")
pick("minimal"); chk("Simple has its own place too", s["pos"] == "center")
pick("graph"); pick("custom"); chk("Custom has its own, also after the graph", s["pos"] == "bl")
s.update(OP.part(s, "dash", True)); chk("the sidebar's switch brings the dashboard's place", place(s) == ("custom", 1500, 900, "primary"))
chk("an old settings file has no places and loses nothing", S.__new__(S)._from_raw({"pos": "custom", "x": 7, "y": 8})["x"] == 7)
junk = OP.clean_places({"card": {"pos": "custom", "x": "a", "y": 1}, "minimal": {"pos": "nowhere"}, "custom": {"pos": "left", "monitor": 5}, "zzz": {"pos": "left"}, "x": 3}, S.POS)
chk("damaged places are thrown away", list(junk) == ["custom"] and junk["custom"]["monitor"] == "primary")
chk("a game's own settings hold the places", "ov_places" in S.PROFILE_KEYS)

# the pictures on the Overlay page: a look that was dragged away and is not the one in use (1.44.0: a missing import, only this case met it)
from types import SimpleNamespace as NS
from PySide6.QtGui import QGuiApplication
from lmonitor.qt.bridge import Bridge
app = QGuiApplication.instance() or QGuiApplication([])
now = {"x": 0.0, "y": 0.0}
data = dict(S.DEFAULTS, ov_design="card", ov_places={"minimal": {"pos": "custom", "x": 200, "y": 100, "ov_side": "", "monitor": "primary"}, "custom": {"pos": "br", "x": None, "y": None, "ov_side": "", "monitor": "gone"}})
got = Bridge.overlayPlaces.fget(NS(_b=NS(settings=NS(data=data)), overlayPlace=now))
chk("every look has its place in the pictures, a dragged one too", got["card"] == now and 0 < got["minimal"]["x"] < 1 and 0 < got["minimal"]["y"] < 1 and got["custom"] == {"x": 1.0, "y": 1.0})
import ctypes
E.WinApi.release_fonts(); kept = len(getattr(ctypes, "_pointer_type_cache", ()))
for _ in range(3): E.WinApi.release_fonts()
chk("giving the fonts back leaves nothing behind", len(getattr(ctypes, "_pointer_type_cache", ())) == kept)

# ---- one beat for what moves on the overlay
win, card, fg = read(*Q, "OverlayWindow.qml"), read(*Q, "components", "OverlayCard.qml"), read(*Q, "components", "FrameGraph.qml")
chk("the app's own beat: never more than about 60 pictures a second, never the 30 that looked jerky", all(44 <= 1000 / pace.step_ms(h) <= 63 for h in (60, 75, 120, 144, 165, 240)))
chk("the window gives the beat to every look", win.count("paced: true") == 3 and "running: fg.sliding && !fg.paced" in fg and "card.gliding && !card.paced" in card)
chk("... and stops it when nothing moves", "FrameAnimation { running: w.sliding;" in win and "setOverlayBeat" not in win)

# ---- a pick on the Overlay page: the card at once, the heavy change when nothing moves
op = read(*Q, "pages", "OverlayPage.qml")
chk("a pick shows at once and changes the look only after the old settings are gone", "page.picked === modelData.key" in op and "function pick() { page.pickLook(modelData.key) }" in op
    and op.index("PauseAnimation { duration: 40 }") < op.index("ScriptAction { script: page.change() }"))
chk("... and is not lost when the page is left meanwhile", "onLeaving: if (wanted" in op)

# ---- Sessions > Heat and power: a cool part stays on the chart (a 38° graphics card ran below a scale that began at 40°)
import re
from PySide6.QtQml import QJSEngine
low = re.search(r"readonly property real low: \{(.*)\}\n", read(*Q, "pages", "SessionsPage.qml")).group(1)
lowest = lambda c, g: QJSEngine().evaluate("(function (c, gt) {%s})(%s, %s)" % (low, c, g)).toNumber()
chk("the temperature chart starts under its coolest reading", [lowest("[43, 57]", "[38, null]"), lowest("[60]", "[55]"), lowest("[null]", "[15]"), lowest("[]", "[]")] == [20, 40, 0, 40]
    and "lo: heatRow.low;" in read(*Q, "pages", "SessionsPage.qml"))

# ---- the window rests behind another program
main, clock = read(*Q, "Main.qml"), read(*Q, "Lmonitor", "Clock.qml")
chk("another program in front: nothing moves by itself", "onAwayChanged: backend.setAway(away)" in main and "&& !resting" in clock)

# ---- the download screen of a required update
up, mu, sc = (read(*Q, "components", f) for f in ("UpdateProgress.qml", "MandatoryUpdate.qml", "SiteCard.qml"))
chk("the website stands in one place", E.AppInfo.SITE == "https://unrealhamed.github.io/Lmonitor/" and "unrealhamed.github.io" not in up + mu + sc)
chk("slow or failed: the website's card", 'mu.st === "error" || upg.slow' in mu and "backend.openWebsite()" in sc)
chk("a damaged file is told apart from a lost line", issubclass(updater.BadFile, updater.UpdateError))
br = read("lmonitor", "qt", "bridge.py")
chk("the pretended update is for the source only", 'os.environ.get("LMONITOR_UPDATE_SIM") and not getattr(sys, "frozen", False)' in br and "fake_update" not in "".join(read(f) for f in os.listdir(ROOT) if f.endswith(".spec")))
sys.exit(1 if bad else 0)
