"""1.42.0: watching a program the person picked (engine/watch.py), a script is not a game called "Python", and the store that
keeps the watched programs out of everything that learns from games."""
import os, sys, time, tempfile, subprocess, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
bad = 0
def chk(name, cond):
    global bad
    bad += not cond; print("PASS" if cond else "FAIL", name)
import psutil
import lmonitor.engine as E
from lmonitor.engine import watch as W, sessions as S

class Fps:
    fps = None; alive = False
    def current(self): return self.fps
    def counters(self, pid): return None
    def frame_window(self, pid, t): return None
    def recent(self, pid, s): return False
class Cpu:
    name = "CPU"
    def read(self, *a): return 60.0, 20.0, 3000.0, False
class Gpu:
    power_limit = thermal = None
    def read(self, k): return 5.0, 45.0, 12.0, 300.0, (1.0, 8.0)
    def hot(self): return None
    def display_name(self): return "GPU"
store = E.SessionStore(os.path.join(tempfile.mkdtemp(), "s.db"))
main = E.SessionRecorder(Fps(), Cpu(), Gpu(), store)
w = E.ProgramWatch(main.fps, main.cpu, main.gpu, store, main)

# ---- a real program: 200 MB, about half a core busy
CODE = "import time\nb=bytearray(200*2**20)\nfor i in range(0,len(b),4096): b[i]=1\nwhile 1:\n t=time.perf_counter()\n while time.perf_counter()-t<.05: pass\n time.sleep(.05)"
ch = subprocess.Popen([sys.executable, "-c", CODE], creationflags=0x08000000)
try:
    time.sleep(1.5)
    exe = psutil.Process(ch.pid).name()
    real = W.process_usage
    W.process_usage = lambda private=False: {p: r for p, r in real(private).items() if p == ch.pid}      # (other Pythons run beside this test)
    w.programs = [{"pid": ch.pid, "exe": exe, "name": "Child"}]
    chk("only a program from the list can be picked", not w.start(1) and w.start(ch.pid) and not w.start(ch.pid))
    chk("the game recorder leaves it alone", main.taken(ch.pid) and not main.taken(ch.pid + 1))
    t0 = time.time()
    for i in range(8):
        w.step(t0 + 2 * i); time.sleep(0.6)
    c = w.cur["c"]
    use = [x for x in c["p_use"] if x is not None]
    want = 50.0 / psutil.cpu_count()
    chk("the processor share is the program's own (%s, about %.1f)" % (use, want), len(use) >= 5 and 0.4 * want < sum(use) / len(use) < 1.7 * want)
    chk("its RAM is what is only its own", 0.19 < c["p_ram"][-1] < 0.35)
    w.stop_watch(); w.step(t0 + 16)
    sid = w.view()["done"]
    chk("stopped: saved, and the watch is over", sid > 0 and not w.view()["on"] and w.cur is None)
finally:
    ch.kill()
sm = store.every()[0]["summary"]
chk("saved as a watched program with its use, no FPS made up", sm["watch"] and sm["prog"]["cpu"][0] and sm["avg_fps"] is None and not sm["live"])
chk("games do not learn from it", store.list() == [] and len(store.every()) == 1)
chk("its readings are kept for the chart", len([x for x in store.samples(sid)["p_use"] if x is not None]) >= 5)

# ---- closing, too short, anti-cheat
w.programs = [{"pid": 999999, "exe": "gone.exe", "name": "Gone"}]
w.start(999999); w.step(1000.0); w.step(1002.0)
chk("a program that closed ends the watch; under 10 s nothing is saved", not w.view()["on"] and w.view()["done"] == 0 and len(store.every()) == 1)
w.safe = True; w.programs = [{"pid": 1, "exe": "a.exe", "name": "A"}]
chk("not beside a game with anti-cheat", not w.start(1)); w.look(); chk("... and no list is read", w.programs == [])

# ---- FPS only when it draws all the time
def shown(series):
    x = E.ProgramWatch(main.fps, main.cpu, main.gpu, store, main); got = {}
    n = len(series); cols = {k: [None] * n for k in x.KEYS}
    cols.update(t=[2.0 * i for i in range(n)], fps=list(series), c_use=[5.0] * n, ram=[30.0] * n, avail=[8.0] * n)
    x.store = type("St", (), {"save": lambda self, s, c: got.update(s) or 7, "update": None})()
    cur = {"name": "a.exe", "start": 0.0, "base": (0, 0.0, [0] * 4001, {}), "last": (6000, 100000.0), "hist": [0] * 4001, "c": cols, "apps": {}, "scans": 0,
           "approx": False, "sid": None, "n": n, "acc": [0, 0.0, [0] * 4001, {}], "gaps": [], "shift": 0.0, "phist": [0] * 4001}
    x._save(cur, 2.0 * n, False)
    return got["avg_fps"], cur["sid"]
chk("a program that draws all the time has an FPS", shown([60.0] * 30)[0] == 60.0)
chk("one that draws now and then has none", shown([60.0] * 5 + [3.0] * 25) == (None, 7))

# ---- the words
R = E.ProgramReport
chk("light / some / busy, and nothing when unknown", [R.level({"cpu": [a, a], "ram": [b, b], "total": 16}) for a, b in ((1, 0.5), (12, 1), (2, 5), (40, 1), (None, None))]
    == ["light", "some", "busy", "busy", ""])
r = R.build({"cpu": [3.14, 9], "ram": [0.4, 1.25], "total": 16})
chk("numbers ready to read, both languages", r["cpu"] == "3.1%" and r["ram"] == "410 MB" and r["ram_max"] == "1.2 GB" and "3.1%" in r["more"][0] and "3.1%" in r["more"][1])
chk("no list of Windows' own parts or Lmonitor", all(p["exe"].lower() not in E.FpsMonitor.SHELL and p["name"] for p in W.open_programs()))

# ---- a script under another file name is not a game
real_title, S.program_title = S.program_title, lambda p: "Python"
S._NEVER.clear()
chk("Python under another file name is not a game", E.never_game(os.getpid(), "fpsprobe.exe"))
S.program_title = lambda p: "Dying Light"; S._NEVER.clear()
chk("... a game is", not E.never_game(os.getpid(), "dyinglightgame.exe") and E.never_game(os.getpid(), "chrome.exe"))
S.program_title = real_title
raw = {"game_titles": {"fpsprobe.exe": "Python", "gowr.exe": "God of War", "f.exe": "FurMark(GUI)\x00\x004\x12\x01FileVersi"},
       "game_profiles": {"fpsprobe.exe": {"on": False}, "gowr.exe": {"on": True}}}
os.makedirs(E.Paths.CFG_DIR, exist_ok=True)
open(os.path.join(E.Paths.CFG_DIR, "settings.json"), "w", encoding="utf-8").write(json.dumps(raw))
st = E.Settings()
chk("the entry it left is gone, the games' stay", list(st["game_profiles"]) == ["gowr.exe"] and st["game_titles"] == {"gowr.exe": "God of War", "f.exe": "FurMark(GUI)"})
print("RESULT:", "ALL OK" if not bad else "%d FAILED" % bad)
sys.exit(1 if bad else 0)
