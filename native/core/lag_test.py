"""Which part of Lmonitor costs a game frames? No real game and nobody has to play: test_game.exe fills the screen and the graphics card, Lmonitor's
parts come and go in a shuffled order. lag_test.bat (administrator): about 5 minutes, then a beep.  The answer: data/lag/result.txt"""
import collections, ctypes, json, os, random, shutil, statistics as st, subprocess, sys, time, traceback
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, "..", "..")); OLD = r"D:\Desktop\Lmonitor"          # OLD: the source of 1.44.0
OUT = os.path.join(HERE, "data", "lag"); D = os.path.join(OUT, "app"); GAME = os.path.join(HERE, "test_game.exe"); CORE = os.path.join(OUT, "LmonitorCore.exe")
SEC, SKIP = (6.0, 2.0) if "short" in sys.argv else (13.0, 4.0)
u = ctypes.windll.user32
now = lambda: time.perf_counter() * 1000
OPEN = "import sys; sys.argv=['x','--window']; from lmonitor.qt.bridge import Bridge; from lmonitor.qt.app import main; %s sys.exit(main())"


def play(secs, load, name, threads=6):
    return subprocess.Popen([GAME, str(secs), str(load), os.path.join(OUT, name), "0", str(threads)])


def load():
    n = 60.0
    for _ in range(12):
        play(1.6, n, "c.txt").wait()
        med = st.median([float(x.split()[1]) for x in open(os.path.join(OUT, "c.txt"))][8:])
        if 11 < med < 14.5:
            break
        n *= 2 if med < 8.5 else 12.5 / med
    return n, med


def env(root):
    return dict(os.environ, APPDATA=D, LMONITOR_DEV_CTL=os.path.join(D, "ctl.txt"), PYTHONPATH=root)


def app(root, code=None, args=()):
    if not ctypes.windll.shell32.IsUserAnAdmin():
        args, code = list(args) + ["--no-admin"], None if code is None else code + "sys.argv.append('--no-admin');"     # else it asks Windows for the rights by itself
    return subprocess.Popen([sys.executable] + (["-c", OPEN % code] if code is not None else ["-m", "lmonitor.qt"]) + list(args), cwd=root, env=env(root))


def core(*flags):
    return subprocess.Popen([CORE, "--startup", "/data", D, "/window", "none --window"] + list(flags))


NOASIDE = "Bridge._aside=lambda s: False;"
WAYS = collections.OrderedDict([
    ("nothing", None), ("core", lambda: [core()]), ("core, no overlay", lambda: [core("/phase", "1")]), ("core, no sensors", lambda: [core("/phase", "2")]),
    ("core + window (before)", lambda: [core(), app(ROOT, NOASIDE)]), ("core + window (now)", lambda: [core(), app(ROOT, "")]), ("Lmonitor 1.44.0", lambda: [app(OLD, None, ["--startup"])])])


def main(rounds):
    import psutil
    u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    os.makedirs(os.path.join(D, "Lmonitor"), exist_ok=True)
    shutil.copy2(os.path.join(HERE, "LmonitorCore.exe"), CORE)
    s = json.load(open(os.path.join(os.environ["APPDATA"], "Lmonitor", "settings.json"), encoding="utf-8"))
    s.update(on=True, hud_on=False, profiles_on=False)
    json.dump(s, open(os.path.join(D, "Lmonitor", "settings.json"), "w", encoding="utf-8"))
    out = open(os.path.join(OUT, "result.txt"), "w", encoding="utf-8")
    n, med = load()
    print("administrator:", bool(ctypes.windll.shell32.IsUserAnAdmin()), "| load %d, %.1f ms alone" % (n, med), file=out, flush=True)
    res, seen = collections.OrderedDict((k, []) for k in WAYS), set()
    for _ in range(rounds):
        order = list(WAYS)
        random.shuffle(order)
        for k in order:
            g = play(SEC + 4 + (9 if "window" in k or "1.44" in k else 0), n, "f.txt")
            time.sleep(3)
            ps = WAYS[k]() if WAYS[k] else []
            if "window" in k or "1.44" in k:
                time.sleep(9)                    # (it takes a moment until all of it runs; the game stays in front)
                h = u.FindWindowW("TestGame", None)
                u.keybd_event(0x12, 0, 0, 0), u.SetForegroundWindow(h), u.keybd_event(0x12, 0, 2, 0)
            t = now()
            time.sleep(SEC - 1)
            b = now()
            kids = [q.name() for p in ps for q in ([psutil.Process(p.pid)] if p.poll() is None else []) + (psutil.Process(p.pid).children(recursive=True) if p.poll() is None else [])]
            subprocess.run([CORE, "/quit", "/data", D])
            for p in ps:
                try:
                    p.wait(6)
                except subprocess.TimeoutExpired:
                    for q in psutil.Process(p.pid).children(recursive=True):
                        q.kill()
                    p.kill()
            g.wait()
            F = [tuple(map(float, x.split())) for x in open(os.path.join(OUT, "f.txt"))]
            f = [x for x in F if t + (SKIP * 1000 if "window" not in k else 0) <= x[0] <= b]
            m = [x[1] for x in f]
            mid = st.median(m)
            res[k].append((1000 * len(m) / sum(m), sum(x > 1.5 * mid for x in m) / sum(m) * 60000, max(m), 1000 / st.mean(sorted(m)[-max(1, len(m) // 100):])))
            print("%-24s fps %.1f  late frames a minute %.0f  slowest %.0f ms  1%% low %.1f  shown %s  running %s" % ((k,) + res[k][-1] + (dict(collections.Counter(int(x[2]) for x in f)), sorted(set(kids)))), file=out, flush=True)
    print(file=out)
    for k, v in res.items():
        print("%-24s fps %.1f  late/min %.0f  slowest %.0f  1%% low %.1f" % ((k,) + tuple(st.mean(x[i] for x in v) for i in range(4))), file=out)
    print("over", file=out)
    out.close()


if __name__ == "__main__":
    try:
        main(int(sys.argv[1]) if len(sys.argv) > 1 else 2)
    except Exception:
        os.makedirs(OUT, exist_ok=True)
        open(os.path.join(OUT, "failed.txt"), "w").write(traceback.format_exc())
    import winsound
    winsound.Beep(880, 300)
