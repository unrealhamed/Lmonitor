"""Does an overlay change WHEN the pictures of a full-screen game reach the screen? A game can hand over 60 even frames a second and still look laggy.
test_game.exe (60 a second, as God of War) reads from Windows at which refresh each of its frames was shown. States in a shuffled order: nothing, the core
with each of its ways to the screen, 1.44.0 (its source, with made-up frames so that its bar moves as often as in a game). No administrator, about 3 minutes.
   screen_test.py [rounds] -> data/screen/result.txt"""
import collections, ctypes, json, os, random, shutil, statistics as st, subprocess, sys, time, traceback
HERE = os.path.dirname(os.path.abspath(__file__)); OLD = r"D:\Desktop\Lmonitor"; OUT = os.path.join(HERE, "data", "screen"); D = os.path.join(OUT, "app"); GAME = os.path.join(HERE, "test_game.exe"); CORE = os.path.join(OUT, "LmonitorCore.exe")
u = ctypes.windll.user32
now = lambda: time.perf_counter() * 1000
FEED = r'''
import sys, threading, time, ctypes
sys.argv = ["x", "--startup", "--no-admin"]
from ctypes import wintypes
from lmonitor.engine import FpsMonitor
def start(self):
    if getattr(self, "_fed", 0): return
    self._fed = 1
    def run():
        t = time.time()
        while True:
            t += 1 / 60; time.sleep(max(0, t - time.time())); p = wintypes.DWORD(); ctypes.windll.user32.GetWindowThreadProcessId(ctypes.windll.user32.GetForegroundWindow(), ctypes.byref(p))
            self._frame(p.value, "stand_in.exe", 16.7, time.time(), t, "1", "x")
    threading.Thread(target=run, daemon=True).start()
FpsMonitor.start = start
FpsMonitor.alive = property(lambda s: bool(getattr(s, "_fed", 0)))
from lmonitor.qt.app import main
sys.exit(main())
'''


def env():
    return dict(os.environ, APPDATA=D, LMONITOR_DEV_CTL=os.path.join(D, "ctl.txt"), PYTHONPATH=OLD)


def app():
    return subprocess.Popen([sys.executable, "-c", FEED], cwd=OLD, env=env())


def core(*flags):
    return subprocess.Popen([CORE, "--startup", "/fake", "/data", D, "/window", "none --window"] + list(flags))


WAYS = collections.OrderedDict([("nothing", None), ("1.45 (software)", lambda: core()), ("1.45 card driver", lambda: core("/hard")), ("1.45 older way", lambda: core("/old")), ("1.44.0", app)])


def shown(rows):
    """[(number of the present, refresh it was shown at)] once each, in order; and the length of a refresh in ms."""
    s, last = [], None
    for r in rows:
        if r[4] and (last is None or r[4] > last):
            s.append((int(r[4]), int(r[5]), r[6])); last = r[4]
    return s


def judge(rows):
    m = [r[1] for r in rows]
    s = shown(rows)
    steps = [(b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(s, s[1:]) if b[0] > a[0] and b[1] >= a[1]]      # refreshes each frame stood
    c = collections.Counter(round(x) for x in steps)
    return {"fps": 1000 * len(m) / sum(m), "late": sum(x > 25 for x in m), "seen": len(s) / max(1, len(rows)), "mean": st.mean(steps) if steps else 0, "uneven": st.pstdev(steps) if len(steps) > 1 else 0,
            "long": sum(x >= 4 for x in steps) / max(1, len(steps)) * 100, "stood": dict(c.most_common(6)), "modes": dict(collections.Counter(int(r[2]) for r in rows))}


def main(rounds):
    u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    os.makedirs(os.path.join(D, "Lmonitor"), exist_ok=True)
    shutil.copy2(os.path.join(HERE, "LmonitorCore.exe"), CORE)
    s = json.load(open(os.path.join(os.environ["APPDATA"], "Lmonitor", "settings.json"), encoding="utf-8"))
    s.update(on=True, hud_on=False, profiles_on=False, motion="full")
    json.dump(s, open(os.path.join(D, "Lmonitor", "settings.json"), "w", encoding="utf-8"))
    out, res = open(os.path.join(OUT, "result.txt"), "w", encoding="utf-8"), collections.OrderedDict((k, []) for k in WAYS)
    for _ in range(rounds):
        order = list(WAYS)
        random.shuffle(order)
        for k in order:
            slow = k == "1.44.0"
            f = os.path.join(OUT, "f_%s_%d.txt" % (k.replace(" ", "_").replace("(", "").replace(")", ""), _))
            g = subprocess.Popen([GAME, str(17 + 9 * slow), "2600", f, "60", "4", "1", "0"])
            time.sleep(3)
            p = WAYS[k]() if WAYS[k] else None
            time.sleep(3 + 9 * slow)
            a = now(); time.sleep(9.5); b = now()
            if p is not None:
                if slow:
                    p.kill()
                else:
                    subprocess.run([CORE, "/quit", "/data", D])
                p.wait(8)
            g.wait()
            r = judge([x for x in ([float(y) for y in ln.split()] for ln in open(f)) if a <= x[0] <= b])
            res[k].append(r)
            print("%-18s" % k, " ".join("%s %s" % (q, ("%.2f" % v) if isinstance(v, float) else v) for q, v in r.items()), file=out, flush=True)
    print("over", file=out)
    out.close()


if __name__ == "__main__":
    try:
        main(int(sys.argv[1]) if len(sys.argv) > 1 else 2)
    except Exception:
        os.makedirs(OUT, exist_ok=True)
        open(os.path.join(OUT, "failed.txt"), "w").write(traceback.format_exc())
