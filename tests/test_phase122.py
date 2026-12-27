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

# ---- one beat for what moves on the overlay
win, card, fg = read(*Q, "OverlayWindow.qml"), read(*Q, "components", "OverlayCard.qml"), read(*Q, "components", "FrameGraph.qml")
chk("the app's own beat: never more than about 60 pictures a second, never the 30 that looked jerky", all(44 <= 1000 / pace.step_ms(h) <= 63 for h in (60, 75, 120, 144, 165, 240)))
chk("the window gives the beat to every look", win.count("paced: true") == 3 and "running: fg.sliding && !fg.paced" in fg and "card.gliding && !card.paced" in card)
chk("... and stops it when nothing moves", "FrameAnimation { running: w.sliding;" in win and "setOverlayBeat" not in win)

# ---- a pick on the Overlay page: the card at once, the heavy change when nothing moves
op = read(*Q, "pages", "OverlayPage.qml")
chk("a pick shows at once and changes the look only after the old settings are gone", "page.picked === modelData.key" in op and "function pick() { page.pickLook(modelData.key) }" in op
    and op.index("PauseAnimation { duration: 40 }") < op.index("ScriptAction { script: page.change() }"))
chk("... and is not lost when the page is left meanwhile", "Component.onDestruction: if (wanted" in op)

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
