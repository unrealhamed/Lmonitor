"""1.46.0, reported by the user on 2026-12-31: Optimizer and Storage came late, the cooling test's load of 38 % looked like a fault, gaps in the graphics
card's load were called a power limit, copies of Windows' usage file stayed in the Temp folder."""
import os, re, sys, tempfile, threading, time
from types import SimpleNamespace as NS
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QCoreApplication
from lmonitor.engine import optimizer as O
from lmonitor.engine.coolingsmart import CoolingSmart as CS
from lmonitor.engine.coolingview import CoolingView as CV
from lmonitor.engine.network import NetUsage
from lmonitor.qt.tools import Tools as Tools
bad = 0
def chk(name, ok, more=""):
    global bad
    bad += not ok
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  | %s" % (more,)), flush=True)
read = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
app = QCoreApplication.instance() or QCoreApplication([])

# ---- the Optimizer: its page opens with its data
class Opt:
    busy = refreshed = False
    version, last = 0, None
    def __init__(self, secs): self.secs = secs
    def refresh(self): pass
    def run(self, fn):
        self.busy = True
        def work():
            time.sleep(self.secs); self.refreshed = True; self.busy = False; self.version += 1
        threading.Thread(target=work, daemon=True).start()
def page(secs):
    o = Opt(secs); seen = []
    b = NS(optimizer=o, cooling_open=False)
    me = NS(_b=b, _page="", _sig={}, paused=False, WAIT_S=Tools.WAIT_S, _timer=NS(start=lambda: None, stop=lambda: None), _poll=lambda now: seen.append(o.refreshed))
    at = time.perf_counter(); Tools.setPage(me, "opt"); return seen, time.perf_counter() - at
seen, took = page(0.02); chk("the Optimizer's page opens with its data", seen == [True], seen)
seen, took = page(2); chk("a slow Windows never holds the window", seen == [False] and took < 0.3, took)
a = O.PowerManager._ask(); chk("the power modes come from Windows without a program", a and sum(p["active"] for p in a) == 1, a)
new, O.PowerManager._ask = O.PowerManager._ask, staticmethod(lambda: None)
b = O.PowerManager.plans(); O.PowerManager._ask = staticmethod(new); chk("... the same ones powercfg lists", a == b, (a, b))

# ---- Storage: each folder as soon as it is counted, the big one last; read ahead, but not beside a game
order, real = [], O.StorageCleaner.scan
s = O.Storage(None); O.StorageCleaner.scan = classmethod(lambda c, p, now=None: order.append((p, s.version)) or {"old_files": 0, "old_bytes": 0})
s.scan_caches(); O.StorageCleaner.scan = real
last = {x[0]: x[2] for x in s.cache_locations()}["user_temp"]
chk("Storage: the user's Temp folder is counted last", order and order[-1][0] == last, order[-1:])
chk("... and the page hears of every folder", [v for _, v in order] == sorted(set(v for _, v in order)) and s.scanned)
def ahead(game, test="idle"):
    ran = []; st = NS(scanned=False, busy=False, scan_caches=1, run=lambda f: ran.append(f))
    Tools.ahead(NS(_b=NS(storage=st, in_game=lambda: game, cooling_test=NS(state=test))), "storage"); return len(ran)
chk("read ahead under the pointer, not beside a game or a cooling test", (ahead(False), ahead(True), ahead(False, "running")) == (1, 0, 0))
chk("the menu asks for it", 'tools.ahead("storage")' in read("lmonitor", "qt", "qml", "Main.qml"))

# ---- the cooling test
def rows(watts, clk):       # time, c temp, clk, W, use, g temp, fan, heat, g clk, g W, g use, spot, ease
    return [[float(i), 50, 3500, 25, 9, 68, 2800, False, clk(i), watts(i), 100, 80, 1.0, 2500, 2800] for i in range(160)]
gap = lambda i: (i // 8) % 2 and i > 14
shaky = rows(lambda i: 74 if gap(i) else 93, lambda i: 2000 if gap(i) else 2385); flat = rows(lambda i: 80 if i > 40 else 97, lambda i: 2100 if i > 40 else 2385)
chk("gaps in the load are no power limit", CS.limits(shaky, "gpu") == [], CS.limits(shaky, "gpu"))
chk("a real power limit is still said", [x["cause"] for x in CS.limits(flat, "gpu")] == ["power"], CS.limits(flat, "gpu"))
f = CV.facts(shaky, "gpu", 60, True); chk("the result says that it is less exact", CV._pow(f)[0] == "warn" and "less exact" in CV._pow(f)[1][0], CV._pow(f))
one, two = {"chart": f}, {"chart": CV.facts(flat, "gpu", 60, True)}
chk("... and so does a comparison with it", len(CS.uneven([one, two])) == 1 and CS.uneven([two, two]) == [] and CS.uneven([{}, {"chart": None}]) == [])
p, fa, be = read("lmonitor", "qt", "qml", "pages", "CoolingTestPage.qml"), read("lmonitor", "qt", "qml", "Lmonitor", "fa.js"), read("lmonitor", "backend.py")
words = ("The load is lowered to keep the processor near 90°. That is normal", "It shows how well the heat gets out, not how powerful the part is.", "CPU cooling", "GPU cooling", "Cooling score")
chk("the page says why the load is not 100 %, and what the test is about", all('"%s"' % w in p and '"%s":' % w in fa for w in words) and '"eased":' in be)

# ---- copies of Windows' usage file that a closed Lmonitor left behind
d = tempfile.mkdtemp(prefix="lmonitor_tests_"); was, tempfile.tempdir = tempfile.tempdir, d
for n, old in (("lmonitor_usage_old", 1), ("lmonitor_usage_new", 0), ("other_old", 1)):
    os.makedirs(os.path.join(d, n)); open(os.path.join(d, n, "SRU.log"), "w").close()
    if old: os.utime(os.path.join(d, n), (time.time() - 5000,) * 2)
n = NetUsage.clean_left(); tempfile.tempdir = was
chk("left copies are removed, one in use and other folders stay", n == 1 and sorted(os.listdir(d)) == ["lmonitor_usage_new", "other_old"], os.listdir(d))
print("FAILED" if bad else "all ok"); sys.stdout.flush(); os._exit(1 if bad else 0)
