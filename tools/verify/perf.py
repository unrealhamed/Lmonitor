"""What Lmonitor costs beside a game and what its window costs. Takes the screen (sim_game.exe plays the game): only while nobody is at the PC.
   clock(): the window was open, is made small, then a game starts: the card may not stay at a low clock (780 instead of 2355 MHz, 2026-12-29)
   window(): what the open window costs, against 1.44.0's"""
import json
import os
import statistics as st
import subprocess
import sys
import threading
import time

import psutil

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); V = os.path.join(ROOT, "_verify"); sys.path[:0] = [os.path.join(ROOT, "native", "core"), HERE]
import sim_test as S                                                          # noqa: E402
import flows                                                                  # noqa: E402


def game_clock():
    f = os.path.join(V, "clock.txt"); g = subprocess.Popen([S.GAME, "18", f]); card = S.card(); time.sleep(8); v = []
    while g.poll() is None and len(v) < 16:
        v.append(card()[1]); time.sleep(.5)
    code = g.wait(); return st.median(v) if v and code == 0 else None


def quiet_clock():
    return S.undisturbed(game_clock)


def clock():
    base = quiet_clock(); d = flows.data("clock"); env = dict(os.environ, APPDATA=d, PYTHONIOENCODING="utf-8", LMONITOR_DEV_CTL=os.path.join(d, "ctl.txt"))
    core = subprocess.Popen([flows.CORE, "/data", d, "/window", '"%s" -m lmonitor.qt --window --no-admin' % sys.executable], cwd=ROOT, env=env); w = flows.Win(d)
    try:
        w.ready(); time.sleep(3); w.send("window min"); time.sleep(5); left = len(flows.windows()); x = quiet_clock()
    finally:
        subprocess.run([flows.CORE, "/quit", "/data", d], timeout=10); core.wait(15)
        for p in flows.windows():
            p.kill()
    if base is None or x is None:
        return [("the card's clock after the window was open", None, "stopped: somebody is back at the PC", [])]
    return [("the card's clock after the window was open", x >= .97 * base, "%d MHz, without Lmonitor %d; window programs left: %d" % (x, base, left), [])]


def cost(root, new, d):
    """The window opened on Home, as the person has it (1.45.0: the core runs already): seconds until the numbers are there, processor seconds for that, the same for the
    first 14 s with every helper it starts (so nothing is only put off), then % of a core (with the core) and MB."""
    env = dict(os.environ, APPDATA=d, PYTHONIOENCODING="utf-8", LMONITOR_DEV_CTL=os.path.join(d, "ctl.txt")); core = None
    if new:
        f = os.path.join(d, "rows.txt"); open(f, "w").write("12 55 17 2400 5 47 52 14 990 1.2 8 44 2100 2300 -\n")      # (its readings as with administrator rights)
        core = psutil.Popen([flows.CORE, "--startup", "/data", d, "/window", "none --window", "/replay", f], cwd=root, env=env); time.sleep(4)
    t0 = time.perf_counter(); p = subprocess.Popen([sys.executable, "-m", "lmonitor.qt", "--no-admin"] + (["--window"] if new else []), cwd=root, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    q = psutil.Process(p.pid); w = flows.Win(d); w.proc = p; seen = {}; stop = []

    def watch():                                                              # helpers that end count with what they were last seen with
        while not stop:
            try:
                for x in [q] + q.children(recursive=True):
                    seen[x.pid] = sum(x.cpu_times()[:2])
            except psutil.Error:
                pass
            time.sleep(.03)
    th = threading.Thread(target=watch, daemon=True); th.start()
    try:
        w.ready(); opened = time.perf_counter() - t0; made = sum(q.cpu_times()[:2]); time.sleep(max(0, 14 - (time.perf_counter() - t0))); whole = sum(seen.values())
        both = lambda: sum(seen.values()) + (sum(core.cpu_times()[:2]) if core else 0); a, t = both(), time.time(); time.sleep(24)
        return opened, made, whole, (both() - a) / (time.time() - t) * 100, sum(x.memory_info().private for x in [q] + q.children(recursive=True) + ([core] if core else [])) / 1048576
    finally:
        stop.append(1); w.stop()
        if core:
            subprocess.run([flows.CORE, "/quit", "/data", d], timeout=10); core.wait(10)


def window():
    a, b = [], []; d44, d45 = flows.data("cost44", on=False), flows.data("cost45", on=False); mid = lambda v, i: st.median(x[i] for x in v)
    what = (("time until its numbers stand", "s", 1.05), ("processor time to open it", "s", 1.05), ("processor time of the first 14 s, with its helpers", "s", 1.05), ("Home open", "% of a core", 1.1), ("memory", "MB", 1.05))
    fine = lambda i: mid(b, i) <= mid(a, i) * what[i][2] + (.3 if i == 3 else 0)
    cost(flows.OLD, False, d44); cost(ROOT, True, d45)                        # the first of each only fills what Lmonitor keeps (the parts of the PC)
    for _ in range(2):                                                        # one run differs from the next by more than these limits: over a limit = as many again, and all of them decide
        for k in range(3):
            for new in ((False, True), (True, False))[k % 2]:
                (b if new else a).append(cost(ROOT, True, d45) if new else cost(flows.OLD, False, d44))
        if all(fine(i) for i in range(5)):
            break
    each = lambda v, i: " ".join("%.2f" % x[i] for x in v)
    return [("the window, %s: not more than 1.44.0" % n, fine(i), "%.2f, 1.44.0 %.2f %s (%s | %s)" % (mid(b, i), mid(a, i), unit, each(b, i), each(a, i)), []) for i, (n, unit, _) in enumerate(what)]


if __name__ == "__main__":
    r = {"clock": clock, "window": window}[sys.argv[1]]()
    for n, ok, w, _ in r:
        print("ok  " if ok else "FAIL", n, "|", w)
