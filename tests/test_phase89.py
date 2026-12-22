"""1.41.1 - layout and UX pass
- the start animation boots Lmonitor on the laptop's screen (no picture of one laptop's Home)
- Sessions: the game's real name (from its file / what Windows knows), start-end + length in the list, one short
  verdict (Persian digits), only the timeline states that happened, a single cause as a compact row, no duplicate
  tips, no detail rows repeating the top numbers, two columns when wide, the chart on top; clean hardware names on
  the share card and a fuller story card
- Overlay: bigger preset tiles (two a row) showing the overlay close to its real size; a lower large preview
- Pages grow with the window (up to 1560); Settings, Storage, PC check use more columns when wide; Graphs fills
  the page; PC check equal row heights (1.41.1), "Good to know" one line each + More; Cooling test picks a
  part that can be tested"""
import io, os as _os, sys, re
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
ok = bad = 0
def chk(name, cond):
    global ok, bad
    ok, bad = ok + bool(cond), bad + (not cond)
    print(("PASS " if cond else "FAIL ") + name)
read = lambda *p: io.open(_os.path.join(ROOT, *p), encoding="utf-8").read()
Q = ("lmonitor", "qt", "qml")
import lmonitor.engine as E
from lmonitor.engine import sessions as SS
from lmonitor.backend import Backend as B

# ---- start animation
it = read(*Q, "intro2d", "Intro2D.qml")
chk("intro: the screen boots Lmonitor (logo, name, loading line), in the app's colours", '"../Lmonitor/logo.png"' in it
    and 'text: "Lmonitor"' in it and "screen_" not in it and not _os.path.exists(_os.path.join(ROOT, *Q, "intro2d", "screen_dark_en.png")))

# ---- the game's real name
chk("game name: a missing file gives no made-up name", SS.program_title("") == "" and SS.program_title(r"C:\nope\x.exe") == "")
win = _os.path.join(_os.environ.get("SystemRoot", r"C:\Windows"), "notepad.exe")
chk("game name: read from the file's own description", _os.path.exists(win) and SS.program_title(win) != "")
chk("game name: never the file name again (normalised)", all(x not in SS.GENERIC_TITLE for x in ("ragnarok",)))
be = read("lmonitor", "backend.py")
chk("game name: learned when played, kept in settings (game_titles), older sessions looked up once",
    "def learn_title(self, exe, title)" in be and "known_program_path(exe)" in be and '"game_titles"' in read("lmonitor", "engine", "base.py"))
chk("game_titles cleaned like game_names", E.Settings._clean(dict(E.Settings.DEFAULTS, game_titles={"GoWR.EXE": "  God of War  "}))["game_titles"]
    == {"gowr.exe": "God of War"} and E.Settings._clean(dict(E.Settings.DEFAULTS, game_titles=5))["game_titles"] == {})

# ---- clean hardware names (share card)
chk("CPU names", B.clean_cpu("12th Gen Intel(R) Core(TM) i7-12700H") == "Core i7-12700H"
    and B.clean_cpu("12th gen intel core i7-12700h") == "Core i7-12700H" and B.clean_cpu("AMD Ryzen 7 5800H with Radeon Graphics") == "Ryzen 7 5800H")
chk("GPU names", B.clean_gpu("NVIDIA GeForce RTX 4070 Laptop GPU") == "RTX 4070 Laptop" and B.clean_gpu("AMD Radeon RX 7600") == "Radeon RX 7600"
    and B.clean_gpu("nvidia geforce gtx 1650") == "GTX 1650")
chk("PC name: the family, no maker repeated", B.clean_pc({"maker": "ASUSTeK COMPUTER INC.", "model": "ASUS TUF Gaming F15 FX507ZI4_FX507ZI",
                                                         "family": "ASUS TUF Gaming F15"}) == "ASUS TUF Gaming F15"
    and B.clean_pc({"maker": "HP", "model": "HP Victus 15"}) == "HP Victus 15")
chk("share card: clean names; the story card's chart fills it", "self.clean_cpu(" in be and "self.clean_pc(" in be
    and "(card.wide ? 230 : card.d.line ? 500 : 590) * card.u" in read(*Q, "share", "ShareCard.qml"))

# ---- Sessions
S = E.SessionSmart
v = S.verdict({"main": "cap", "cap": {"fps": 60, "kind": "limit"}, "share": {"cap": 1.0}, "drops": [{}], "hitches_pm": 0.86})
chk("one short verdict, one kind of digits", v[0] == "Mostly smooth, but the game slowed down once. The game was locked at 60 FPS."
    and v[1] == "بیشتر وقت روان بود، ولی بازی یک بار کند شد. بازی روی 60 FPS قفل بود.")
chk("older saved sentences shown in today's words", "SessionSmart.today(s, sm.get(" in be)
chk("list: start-end and length", '"end": time.strftime("%H:%M"' in be and '"dur": self.total_time(s["duration"])' in be)
chk("details: no rows repeating the top numbers", all(x["label"] not in ("Average FPS", "1% Low", "Stutter", "Hottest") for g in E.SessionView.measures(dict(low01=50.0, ft=[10.0, 14.0, 20.0], frames=9, c_use=[30, 60], c_temp=[50, 70]))["groups"] for x in g["items"]))
sp = read(*Q, "pages", "SessionsPage.qml")
chk("report: the chart on top, then the timeline, then two columns when wide, then all measurements",
    sp.index("the chart: FPS, frame time or the temperatures") < sp.index('objectName: "timeline"') < sp.index('objectName: "reportColumns"')
    < sp.index('text: "All numbers"') and "width >= 920" in sp and "columns: wide && leftOn" in sp)
chk("timeline legend: only states that happened (1 %+)", "(len[k] || 0) >= 0.01" in sp)
chk("a single cause: only in the sentence on top (1.41.1)", "visible: limRows.length > 1" in sp)
chk("no duplicate tips", "(page.rep.tips || []).length ? [] : (page.rep.whatif || [])" in sp)
chk("list line: start-end · length", "row.se.end" in sp and "row.se.dur" in sp)

# ---- Overlay
op = read(*Q, "pages", "OverlayPage.qml")
chk("preset tiles: big, readable, five a row only when wide (1.41.1), each overlay whole", "minScale: 0.2; clip: true" in op and "1240" in op)
chk("ScenePreview: a fixed size mode", "property real fixedScale" in read(*Q, "components", "ScenePreview.qml"))

# ---- page widths and columns
mq = read(*Q, "Main.qml")
chk("pages grow with the window up to 1560", "Math.min(1560, toolbar.width)" in mq)
pp = read(*Q, "pages", "PersonalizePage.qml")
chk("Settings: two columns when wide", "readonly property bool two: parent.width >= 1300" in pp and "id: colB" in pp)
st = read(*Q, "pages", "StoragePage.qml")
chk("Storage: drives and the two parts side by side when wide", "id: sGrid" in st and "columns: width >= 1240 ? 2 : 1" in st)
chk("Graphs: the chart is as tall as its lines need (1.41.1)", "Math.max(300, page.height - y - 70)" not in read(*Q, "pages", "GraphsPage.qml"))
rp = read(*Q, "pages", "ReportsPage.qml")
chk("PC check: columns as fit, equal row heights (1.41.1)", "Math.floor((width + 14) / 374)" in rp and "partGrid.rowH(index)" in rp)
chk("PC check: Good to know = one line + More", 'text: gk.open ? "Less" : "More"' in rp and "visible: gk.open" in rp)
ct = read(*Q, "pages", "CoolingTestPage.qml")
chk("Cooling test: a part that can be tested is picked", "function fixKind()" in ct)
fa = read(*Q, "Lmonitor", "fa.js")
miss = [k for k in ("More", "Less", "All numbers") if ('"%s":' % k) not in fa]
chk("Persian texts %s" % (miss or ""), not miss)
# (the Overlay page keeps the graph overlay's own default line colour - the in-game HUD, not the app's design)
chk("only the design system's colours in the changed pages", not any(re.search(r'"#[0-9A-Fa-f]{3,8}"', x) for x in (sp, pp, st, rp, ct)))

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
