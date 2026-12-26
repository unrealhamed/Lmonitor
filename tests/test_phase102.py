"""1.42.0 - the design round: the overlay's key can be any key, games are always recorded, the four temperatures of a session,
up to five sessions side by side, the network left the live graphs, and the new places of the buttons."""
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
ok = bad = 0
def chk(name, cond):
    global ok, bad
    ok, bad = ok + bool(cond), bad + (not cond)
    print(("PASS " if cond else "FAIL ") + name)
Q = os.path.join(ROOT, "lmonitor", "qt", "qml")
rd = lambda *p: open(os.path.join(Q, *p), encoding="utf-8").read()
from lmonitor.engine import SessionReport as R, Settings as S
from lmonitor.engine.hotkey import Hotkey as H
load = lambda raw: S.__new__(S)._from_raw(raw)

# ---- 1. settings move over silently
a = load({"sessions_on": False, "graph_lines": ["net_down", "c_temp", "g_temp", "net_up"], "graph_off": ["net_up", "c_temp"]})
chk("the recording switch is gone", "sessions_on" not in a)
chk("the network lines and a hidden line leave the chart, the others stay", a["graph_lines"] == ["g_temp"] and "graph_off" not in a)
chk("every line hidden: they stay", load({"graph_lines": ["c_temp"], "graph_off": ["c_temp"]})["graph_lines"] == ["c_temp"])
chk("only network lines: the chart gets its usual ones", load({"graph_lines": ["net_down", "net_up"]})["graph_lines"] == ["c_temp", "g_temp"])
chk("a new or old install has F9", load({})["overlay_key"] == "F9" and "overlay_key" in S.EXTRA_KEYS)
chk("a chosen key stays", load({"overlay_key": "Ctrl+F8"})["overlay_key"] == "Ctrl+F8")
for x in ("Alt+F4", "nonsense", "", 5, None, "Ctrl+", ["F9"], "x" * 90):
    chk("unusable %.12r -> F9" % (x,), load({"overlay_key": x})["overlay_key"] == "F9")

# ---- 2. the key
chk("every name reads back", all(H.parse(H.text(("Ctrl",), v)) == (("Ctrl",), v) for v in H.NAME))
chk("one spelling", H.clean("Shift+Ctrl+A") == "Ctrl+Shift+A")
held = lambda *vks: (lambda vk: vk in vks)
chk("plain key", H.down("F9", held(0x78)) and not H.down("F9", held(0x77)))
chk("with Ctrl: only together", H.down("Ctrl+F8", held(0x11, 0x77)) and not H.down("Ctrl+F8", held(0x77)))
chk("another key held beside it does not matter", H.down("F9", held(0x10, 0x78)))
free = lambda t: H.check(t)
chk("Windows' and Lmonitor's keys: refused, in both languages", all(free(t)["level"] == "no" and all(free(t)["text"]) for t in ("Alt+F4", "Alt+Tab", "Ctrl+K")))
chk("a key of the game or of Steam: asked first", all(free(t)["level"] == "warn" and all(free(t)["text"]) for t in ("W", "Space", "Shift+Tab", "F12")))

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
app = QGuiApplication.instance() or QGuiApplication([])
import lmonitor.qt.hotkey as HK
saved, now = [], set()
class Bk: settings = {}; set_setting = lambda self, k, v: saved.append((k, v))
from PySide6.QtCore import QObject
class Br(QObject):
    host = None
    def settingsTouched(self): pass
real = HK.WinApi.key_down, HK.QGuiApplication, HK.Hotkey.in_use
HK.WinApi.key_down = staticmethod(lambda vk: vk in now)
HK.QGuiApplication = type("Q", (), {"applicationState": staticmethod(lambda: Qt.ApplicationState.ApplicationActive)})
HK.Hotkey.in_use = staticmethod(lambda m, v: False)
br = Br(); k = HK.KeyPicker(br, Bk())
def press(*vks):
    now.clear(); k._poll(); now.update(vks); k._poll(); now.clear()
k.start(); press(0x77); chk("a free key is saved at once", saved == [("overlay_key", "F8")] and k.state == "")
k.start(); press(0x12, 0x73); chk("Alt+F4: refused, still listening", k.state == "wait" and len(saved) == 1 and k.text[1])
press(0x57); chk("W: asked first", k.state == "ask" and k.key == "W" and len(saved) == 1)
k.accept(); chk("used anyway", saved[-1] == ("overlay_key", "W"))
k.reset(); chk("back to F9", saved[-1] == ("overlay_key", "F9"))
k.start(); press(0x1B); chk("Esc changes nothing", k.state == "" and len(saved) == 3)
HK.WinApi.key_down, HK.QGuiApplication, HK.Hotkey.in_use = real

# ---- the cooling test: no jumping chart, no "try Turbo" for a test made in Turbo
from lmonitor.engine import CoolingSmart as CS2
pw = {"limits": [{"part": "cpu", "cause": "power", "at": 31, "secs": 138, "watts": 35}], "verdict": "good", "score": 100}
t1, t2 = (CS2.tips(dict(pw, cond={"ac": True, "plan": p}))[0] for p in ("Turbo", "Silent"))
chk("Turbo is not suggested to a PC in Turbo", "already in Turbo" in t1[0] and "توربو" in t1[1] and "performance mode" in t2[0])
ctq = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lmonitor/qt/qml/pages/CoolingTestPage.qml"), encoding="utf-8").read()
chk("the chart's axis grows smoothly", "Math.max(300, span + 5)" in ctq and "/ 60) * 60" not in ctq)
mq = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lmonitor/qt/qml/Main.qml"), encoding="utf-8").read()
chk("Back leaves the result first, then the page", "if (innerOpen) { content.item.innerBack(); return true }" in mq and "function innerBack()" in ctq)
pq = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lmonitor/qt/qml/components/PlainChart.qml"), encoding="utf-8").read()
chk("the pointer's line stays on what is drawn", "mouseX <= root.plotW * root.reveal" in pq and not __import__("re").search(r"root\.part\b", pq))

cq = open("lmonitor/qt/qml/pages/CoolingTestPage.qml", encoding="utf-8").read()
chk("a saved test opens again with a click", "page.openSaved(w)" in cq and "tools.coolingOpen(w)" in cq)
chk("the open one closes with a second click, and it has its chart", "if (page.inner && page.res.when === w) page.innerBack()" in cq and "page.src.gline || []" in cq)
from lmonitor.backend import Backend as BK
from lmonitor.engine import CoolingTest as CT2
bk, ct2 = BK.__new__(BK), CT2.__new__(CT2)
old = {"when": 5.0, "name": "CPU TEST", "kind": "cpu", "verdict": "good", "score": 100, "reason": "", "cpu_score": 100, "cond": {"ac": True, "plan": "Turbo"},
       "line": {"c": [40.0, 70.0, 50.0], "g": [], "span": 289.0, "load": 168.1}}
ct2.load_all = lambda: [old]; bk.__dict__["_cooling_test"] = ct2
op = bk.cooling_saved(5.0)
chk("an older saved test: its line and words, no invented charts", op["line"] == [40.0, 70.0, 50.0] and op["title"] and op["clk"] == [] and op["steady"] is None and op["result"]["name"] == "CPU TEST")
chk("a deleted test: nothing to open", bk.cooling_saved(6.0) == {})
chk("Home: a long value cannot cover the title of its row", "vs ? vs.short : null" in open("lmonitor/qt/qml/yourpc/LivePanel.qml", encoding="utf-8").read()
    and "texts.width * 0.6" in open("lmonitor/qt/qml/components/ListRow.qml", encoding="utf-8").read())

# ---- 3. the temperatures of a session
s = lambda i, **k: dict({"id": i, "game": "g.exe", "start": 1000.0 * i, "duration": 900, "avg_fps": 60.0, "low1": 40.0, "c_temp": [70, 80], "g_temp": [60, 70], "g_hot": [80, 90]}, **k)
h = R.heat(s(1)); chk("the highest of each, and the middle of the averages", (h["cpu"], h["gpu"], h["spot"], round(h["avg"])) == (80, 70, 90, 70))
h = R.heat(s(1, g_hot=None)); chk("an older session without a hot spot: not made up", h["spot"] is None and round(h["avg"]) == 65 and h["of"] == ["cpu", "gpu"])
h = R.heat(s(1, g_hot=None, c_temp=None, g_temp=None)); chk("nothing measured: nothing said", h["avg"] is None and h["cpu"] is None)

# ---- 4. many sessions
m = R.compare_many(s(3), [s(1, avg_fps=90.0), s(2), s(4, avg_fps=30.0), s(5), s(6), s(7)])
chk("at most five, the oldest first", m["ok"] and len(m["order"]) == 5 and m["order"] == [1, 2, 0, 3, 4])
row = next(r for r in m["rows"] if r["label"] == "Average FPS")["cells"]
chk("difference to the opened one", [c["diff"] for c in row] == [50, 0, None, -50, 0] and row[0]["better"] is True and row[3]["better"] is False)
chk("best is marked once", [c["best"] for c in row] == [True, False, False, False, False])
chk("the same numbers: no best", not any(c["best"] for r in m["rows"] if r["label"] == "GPU hottest" for c in r["cells"]))
chk("another game cannot be beside it", not R.compare_many(s(1), [s(2), s(3, game="x.exe")])["ok"])

from lmonitor.qt.tools import Tools as TL
ns = type("N", (), {"_sess_open": None, "_sess_want": -1})()
start = lambda ids: TL.sessionStart(ns, ids)
chk("Sessions starts with the newest one", start([9, 8, 7]) == 9 and start([]) == -1)
TL.sessionOpened(ns, 7, 9)
chk("coming back: the session that was open", start([9, 8, 7]) == 7)
chk("a new game was played, or the open one was deleted: the newest", start([10, 9, 8, 7]) == 10 and start([9, 8]) == 9)

bs = open("lmonitor/backend.py", encoding="utf-8").read(); gr_ = bs[bs.index("def session_groups"):bs.index("def session_groups") + 2600]
chk("the list never reads samples on the window's thread", "self.session_spark(" not in gr_ and "self._sparks.get(" in gr_)

mq2 = open("lmonitor/qt/qml/Main.qml", encoding="utf-8").read(); sq2 = open("lmonitor/qt/qml/pages/SessionsPage.qml", encoding="utf-8").read()
chk("Sessions is built ahead and stays; its data comes before the page", "asynchronous: true; active: false" in mq2 and "function enter()" in sq2
    and mq2.index('tools.setPage(pages[page].tool || "")') < mq2.index("content.open()  "))

# ---- 5. the pages
se, gr, pc, st, nu, co, hm = (rd("pages", x) for x in ("SessionsPage.qml", "GraphsPage.qml", "ReportsPage.qml", "StoragePage.qml", "NetUsagePage.qml", "CoolingTestPage.qml", "PersonalizePage.qml"))
chk("graphs: no network line or set", '"net_down", title' not in gr and '"Network", ' not in gr and "graphNet" not in gr)
sets = re.findall(r'\{name: "([^"]+)", icon', gr)
chk("graphs: every set once, the game first", sets[0] == "Gaming" and len(sets) == len(set(sets)) == 7)
chk("PC check: both questions before everything else", pc.index('"pcVerdict"') < pc.index('"slowCard"') < pc.index('"slowAnswer"') < pc.index('"pcParts"'))
chk("PC check: the tray and RAM card land where the answer opens", "tools.pcCheck(); flick.contentY = 0" in pc)
chk("network: the days stand in the Days card", nu.index('Tr.t("Days")') < nu.index('"netRange"') < nu.index("id: dayList"))
chk("storage: Check again beside the temporary files", st.index('Tr.t("Temporary files")') < st.index('"storRescan"') < st.index("id: cc"))
chk("the key is changed in Settings only", "KeyRow {" not in rd("pages", "OverlayPage.qml") and "KeyRow" in hm)

# ---- 6. every new text has Persian
fa = rd("Lmonitor", "fa.js")
new = set()
for t in (se, gr, pc, st, nu, co, rd("components", "KeyRow.qml")):
    new |= set(re.findall(r'(?:Tr\.t|label: |title: |note: )\(?"((?:[^"\\\\]|\\\\.){3,})"', t))
pats = [re.compile(p) for p in re.findall(r"^    \[/(.+?)/, ", fa, re.M) if "(?<" not in p]
new -= {"Compared with your last "}      # a number follows: a pattern
miss = sorted(x for x in new if re.search("[a-z]{3}", x) and '"%s":' % x not in fa and not any(p.search(x) for p in pats))
chk("Persian texts %s" % (miss or ""), not miss)
print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
