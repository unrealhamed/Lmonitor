"""Does the bar say a wrong FPS in the first seconds beside a game (20 instead of 60, 2026-12-30)? The stand-in game with an even 60 FPS, the real frames of Windows (administrator), six starts of
each core: the one before the change and the one after it, in turn. Counts the readings below 45 FPS while the game itself had no frame above 25 ms.   fps_start.py OLD_CORE NEW_CORE OUT"""
import os, re, subprocess, sys, time, traceback
HERE = os.path.dirname(os.path.abspath(__file__)); GAME = os.path.join(HERE, "..", "..", "native", "core", "sim_game.exe"); OLD, NEW, OUT = sys.argv[1:4]


def one(exe, n):
    d = os.path.join(OUT, "d%d" % n); os.makedirs(os.path.join(d, "Lmonitor"), exist_ok=True); log, f = os.path.join(d, "core.log"), os.path.join(d, "game.txt")
    open(os.path.join(d, "Lmonitor", "settings.json"), "w").write('{"on": true, "hud_on": false, "ov_preset": "custom", "ov_design": "bar", "profiles_on": false}')
    wall = time.time() - time.perf_counter(); g = subprocess.Popen([GAME, "17", f]); time.sleep(1.5); p = subprocess.Popen([exe, "--startup", "/data", d, "/log", log, "/name", "FpsStart"])
    g.wait(40); subprocess.run([exe, "/quit", "/data", d, "/name", "FpsStart"], timeout=15); p.wait(15)
    late = [float(a[0]) / 1000 + wall for a in (ln.split() for ln in open(f)) if len(a) == 9 and float(a[1]) > 25]; fps = []
    for ln in open(log, errors="replace"):
        m = re.search(r" (\d{10}\.\d+) fps ([\d.]+)", ln)
        if m: fps.append((float(m[1]), float(m[2])))
    return g.returncode, len(fps), [round(v, 1) for t, v in fps[:-3] if v < 45 and not any(t - 2 < x < t + 1 for x in late)]


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True); r = open(os.path.join(OUT, "result.txt"), "w")
    try:
        for i in range(12):
            print("old" if i % 2 == 0 else "new", *one(OLD if i % 2 == 0 else NEW, i), file=r, flush=True)
        print("over", file=r, flush=True)
    except Exception:
        print(traceback.format_exc(), "over", file=r, flush=True)
