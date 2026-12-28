"""v1.17.7 - every chart: only "Real time" and "1 min" (real time first); Home page:
graph overlay switch and a "Right now" box instead of overlay settings."""
import re
import os as _os, sys, time
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)

def read(*p): return open(_os.path.join(ROOT, *p), encoding="utf-8").read()

from copy import deepcopy
from lmonitor.engine import Hud, Settings
from lmonitor.backend import Backend
from lmonitor.graphs import GraphHistory

cfg = deepcopy(Settings.DEFAULTS)
chk("graph overlays: real time or 1 minute only", Hud.WINDOWS == (0, 60))
chk("graph overlays start in real time", cfg["hud_window"] == 0)
chk("an old saved span (30 s, 2 min, 5 min) becomes real time", all(
    Settings._clean(dict(deepcopy(cfg), hud_window=w))["hud_window"] == 0 for w in (30, 120, 300)))
chk("1 minute is kept", Settings._clean(dict(deepcopy(cfg), hud_window=60))["hud_window"] == 60)


class FakeTel:
    interval = 1.0
    snap = {"c_use": 20.0, "r_use": 40.0, "g_use": 50.0, "net_down": 1000.0, "net_up": 10.0}


b = Backend.__new__(Backend)
b.settings = Settings.__new__(Settings)
b.settings.data = Settings._clean(deepcopy(cfg))
b.telemetry = FakeTel()
b.hud_hist = GraphHistory(keys=Backend.HUD_KEYS, keep=330)
now = time.time()
for i in range(80):                                   # 20 s of 4-a-second readings
    b.hud_hist.add({"c_use": 10.0 + i % 4, "r_use": 40.0, "g_use": 50.0, "net_down": 5.0}, {"Fan 1": 2000.0} if i % 4 == 0 else None, now - 20 + i * 0.25)
rt = b.graph_series(0)
chk("real time: 80 points of 125 ms (the last 10 s)", rt["points"] == 80 and abs(rt["slot_ms"] - 125.0) < 1e-6)
chk("real time lines come from the fast readings", rt["c_use"][-1] in (10.0, 11.0, 12.0, 13.0) and None not in rt["c_use"][-30:])
chk("real time has the network line too", rt["net_down"][-1] == 5.0)
chk("fan speeds (read once a second) are still there in real time", "Fan 1" in rt["fans"])
m1 = b.graph_series(60)
chk("1 minute: 120 points of 0.5 s from the fast readings", m1["points"] == 120 and abs(m1["slot_ms"] - 500.0) < 1e-6 and 10.0 <= m1["c_use"][-1] <= 13.0)
chk("both carry the scroll data", all(k in rt and k in m1 for k in ("end_ms", "extra", "delay_ms")))
chk("fast readings only while a real-time chart is on screen", b.hud_realtime() is False)
b.graph_fast = True
chk("...then 4 readings a second", b.hud_realtime() and b.hud_period() == 0.25)
b.graph_away = True                                    # 1.44.0: another program is in front
one = b.hud_period()
b.settings["hud_on"], b.settings["hud_window"] = True, 0
over = b.hud_period()
b.settings["hud_window"] = 60
chk("behind another program: once a second", one == 1.0 and b.hud_period() == 1.0)
chk("... but a real-time graph overlay keeps its 4 readings", over < 0.5 or not b._hud_active())
b.settings["hud_on"], b.settings["hud_window"], b.graph_away = False, 0, False
chk("in front again: 4 readings at once", b.hud_period() == 0.25)
b.graph_fast = False

br = read("lmonitor", "qt", "bridge.py")
chk("fast readings stop when the window is hidden or a game covers it",
    "b.graph_fast = self._graph_fast and self._ui_visible and not self._covered" in br)
main = read("lmonitor", "qt", "qml", "Main.qml")
chk("leaving the chart pages stops the fast readings", "backend.setGraphFast(pages[page].live === true)" in main)
gp = read("lmonitor", "qt", "qml", "pages", "GraphsPage.qml")
chk("behind another program: the 1-minute chart, the saved choice untouched", "graph_secs === 60 || Clock.away ? 60 : 0" in gp and gp.count('setSetting("graph_secs"') == 1)
chk("it rests after 1.5 s and tells the readings", "id: leave; interval: 1500" in main and "b.graph_away = self._away" in br)
chk("Graphs page: real time and 1 minute only", '[{s: 0, n: "Real time"}, {s: 60, n: "1 min"}]' in gp and "5 min" not in gp)
chk("every page with live charts gets 4 readings a second", all(re.search(r'label: "%s"[^}]*live: true' % p, main) for p in ("Your PC", "Classic", "Graphs", "Network usage")))
hp = read("lmonitor", "qt", "qml", "pages", "OverlayPage.qml")
chk("Graph overlay page: two spans", 'model: ["6 s", "1 min"]' in hp and "5 min" not in hp)
dash = read("lmonitor", "qt", "qml", "pages", "Dashboard.qml")
chk("Home: no overlay settings in the box any more", "Show the overlay in games" not in dash
    and "Show only when I press F9" not in dash)
chk("the sidebar has a switch for the graph overlay (1.42.0)", "nav_graph" in read("lmonitor", "qt", "qml", "components", "NavMenu.qml") or '"nav_" +' in read("lmonitor", "qt", "qml", "components", "NavMenu.qml"))
# 1.40.0 Classic: the game in front is the state line, the last session a row; the chart lives on Graphs
chk("Home: game in front and last session", "page.now.game" in dash and "page.now.last" in dash)


class FakeFps:
    alive = True
    def current(self): return (42, "game.exe")
    def snapshot(self, g): return (143.6, 140.2, 101.4, 7.0, None)


class FakeSess:
    def status(self): return ("Recording game.exe", True)


class FakeStore:
    def list(self):
        return [{"id": 2, "game": "live.exe", "start": now, "duration": 10, "summary": {"live": True}},
                {"id": 1, "game": "old.exe", "start": now - 3600, "duration": 600, "summary": {"avg_fps": 88.4}}]


b.fps, b.sessions, b.session_store = FakeFps(), FakeSess(), FakeStore()
import lmonitor.engine.sessions as _S; _S._RUN_PATHS = {}        # (not what this PC happens to have run: a real game.exe has a name of its own)
nb = b.now_box()
chk("right now: the game and its frame rate", nb["game"] == {"name": "game", "fps": 144, "avg": 140, "low": 101})   # 1.21.4: names without .exe (or your own name)
chk("right now: recording state", nb["recording"] is True and nb["session"] == "Recording game.exe")
chk("right now: the last finished session (not the running one)", nb["last"]["game"] == "old" and nb["last"]["avg_fps"] == 88.4)
FakeFps.alive = False
chk("no capture: no game, never a made-up number", b.now_box()["game"] is None)

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
