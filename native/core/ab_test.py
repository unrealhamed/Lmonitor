"""Does the core cost a game frames, or make the graphics card work more? Asked without the core's own numbers.

ab_test.bat (administrator), then play. While a game is in front, every 45 s another state in a shuffled order: the core closed, the core as
it is, without its overlay, without its sensors. Lmonitor's own reader of Windows' present queue
(Python, a trace of its own; PresentMon gives no frames on some PCs) writes every frame, nvidia-smi the graphics card.
18 minutes or until the game is closed; three beeps say that it is over.      python ab_test.py report -> what came out"""
import ctypes, glob, json, os, random, statistics as st, subprocess, sys, time
from ctypes import wintypes
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "data", "ab"); CORE = os.path.join(HERE, "LmonitorCore.exe"); DATA = os.path.join(HERE, "data", "try")
MODES = {"closed": None, "all": [], "no overlay": ["/phase", "1"], "no sensors": ["/phase", "2"]}
BLOCK, SETTLE, ROUNDS = 45, 8, 6
NOT = {"explorer.exe", "claude.exe", "chrome.exe", "msedge.exe", "firefox.exe", "python.exe", "pythonw.exe", "windowsterminal.exe", "conhost.exe", "powershell.exe", "cmd.exe", "searchhost.exe", "lockapp.exe"}


def front():
    """The program in front when its window fills the screen (a game), else ''."""
    import psutil
    u = ctypes.windll.user32
    h, r, p = u.GetForegroundWindow(), wintypes.RECT(), wintypes.DWORD()
    if not h or not u.GetWindowRect(h, ctypes.byref(r)) or r.right - r.left < u.GetSystemMetrics(0) or r.bottom - r.top < u.GetSystemMetrics(1):
        return ""
    u.GetWindowThreadProcessId(h, ctypes.byref(p))
    try:
        n = psutil.Process(p.value).name()
    except Exception:
        return ""
    return "" if n.lower() in NOT else n


def core(args):
    return subprocess.Popen([CORE, "--startup", "/data", DATA, "/window", "none --window"] + args)


def end(c):
    if c is not None:
        subprocess.run([CORE, "/quit", "/data", DATA])
        try:
            c.wait(8)
        except subprocess.TimeoutExpired:
            c.kill()


def run(dry=False):
    import psutil, winsound
    ctypes.windll.user32.SetProcessDPIAware()
    for p in psutil.process_iter(["pid", "name"]):           # an earlier start of this test that still runs
        try:
            if p.pid != os.getpid() and (p.info["name"] or "").lower() == "python.exe" and any("ab_test.py" in x for x in p.cmdline()):
                for q in p.children(recursive=True) + [p]:
                    q.kill()
        except psutil.Error:
            pass
    for p in psutil.process_iter(["name"]):
        try:
            if (p.info["name"] or "").lower() == "presentmon.exe" and "LmonitorAB" in p.cmdline():
                p.kill()
        except psutil.Error:
            pass
    subprocess.run([CORE, "/quit", "/data", DATA])
    time.sleep(3)
    os.makedirs(OUT, exist_ok=True)
    for f in glob.glob(os.path.join(OUT, "*")):
        try:
            os.remove(f)
        except OSError:                          # a program of an earlier start still holds it: that file is not used
            print("left:", os.path.basename(f))
    block, settle, rounds = (6, 2, 1) if dry else (BLOCK, SETTLE, ROUNDS)
    print("Start your game and play. This window may stay open; three beeps say that the test is over (about 20 minutes).", flush=True)
    game, since = "", 0.0
    while not dry and not (game and time.time() - since > 20):
        n = front()
        if n != game:
            game, since = n, time.time()
        time.sleep(1)
    frames, reader, pid = [], None, 0
    if not dry:
        sys.path.insert(0, os.path.join(HERE, "..", ".."))
        from lmonitor.engine import PresentQueue
        PresentQueue.NAME = "LmonitorAB"
        pid = next(p.pid for p in psutil.process_iter(["pid", "name"]) if p.info["name"] == game)
        reader = PresentQueue(lambda p, chain, t: frames.append((t * 1000, chain)) if p == pid else None)
        subprocess.run(["logman", "stop", "LmonitorAB", "-ets"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)      # one that an earlier start left behind
        if not reader.start():
            print("Windows does not give the frames.", ctypes.get_last_error(), flush=True)
    gpu = open(os.path.join(OUT, "gpu.txt"), "w", buffering=1)
    smi = subprocess.Popen(["nvidia-smi", "--query-gpu=utilization.gpu,clocks.gr,power.draw", "--format=csv,noheader,nounits", "-lms", "500"], stdout=subprocess.PIPE, text=True)
    import threading
    threading.Thread(target=lambda: [gpu.write("%.1f,%s" % (time.perf_counter() * 1000, ln)) for ln in smi.stdout], daemon=True).start()
    blocks, c, over = [], None, False
    time.sleep(0 if dry else 6)
    if not dry and len(frames) < 100:       # nobody plays 18 minutes for nothing
        winsound.Beep(300, 1200)
        print("The frames cannot be read. The test stops here.", flush=True)
        open(os.path.join(OUT, "failed.txt"), "w").write("no frames: %d" % len(frames))
        smi.terminate(), reader.stop()
        time.sleep(30)
        return
    for _ in range(rounds):
        order = list(MODES)
        random.shuffle(order)
        for m in order:
            c = core(MODES[m]) if MODES[m] is not None else None
            t0, away = time.perf_counter() * 1000, 0
            for _i in range(block):
                time.sleep(1)
                away += not dry and front() != game
                if not dry and _i % 5 == 0 and not any((p.info["name"] or "") == game for p in psutil.process_iter(["name"])):
                    over = True
                    break
            blocks.append({"mode": m, "from": t0 + settle * 1000, "to": time.perf_counter() * 1000 - 500, "away": away})
            end(c)
            with open(os.path.join(OUT, "frames.txt"), "w") as f:
                f.writelines("%.3f %d\n" % x for x in list(frames))
            json.dump({"game": game, "blocks": blocks}, open(os.path.join(OUT, "blocks.json"), "w"))
            if over:
                break
        if over:
            break
    smi.terminate()
    if reader is not None:
        reader.stop()
    time.sleep(1)
    gpu.flush()
    for _ in range(0 if dry else 3):
        winsound.Beep(880, 200)
        time.sleep(.15)
    print("Over. You can close this window.", flush=True)


def report():
    d = json.load(open(os.path.join(OUT, "blocks.json")))
    chains = {}
    for ln in open(os.path.join(OUT, "frames.txt")):
        t, c = ln.split()
        chains.setdefault(c, []).append(float(t))
    ts = sorted(max(chains.values(), key=len))                  # the game's main picture
    F = [(b, b - a) for a, b in zip(ts, ts[1:]) if b - a < 5000]
    G = [[float(x) for x in ln.split(",")] for ln in open(os.path.join(OUT, "gpu.txt")) if ln.count(",") == 3]
    out = {}
    print(d["game"], len(d["blocks"]), "blocks,", len(F), "frames")
    for b in d["blocks"]:
        f = [x for x in F if b["from"] <= x[0] <= b["to"]]
        g = [x for x in G if b["from"] <= x[0] <= b["to"]]
        if len(f) < 300 or b["away"] > 3:
            print("%-11s left out (%d frames, away %d s)" % (b["mode"], len(f), b["away"]))
            continue
        ms = [x[1] for x in f]
        med, mins = st.median(ms), sum(ms) / 60000
        top = sorted(ms)[-max(1, len(ms) // 100):]
        r = {"fps": 1000 * len(ms) / sum(ms), "low1": 1000 * len(top) / sum(top), "hitch": sum(x > 2 * med for x in ms) / mins, "late": sum(x > 1.5 * med for x in ms) / mins, "gpu": st.mean(x[1] for x in g) if g else 0,
             "mhz": st.mean(x[2] for x in g) if g else 0, "watt": st.mean(x[3] for x in g) if g else 0}
        out.setdefault(b["mode"], []).append(r)
        print("%-11s" % b["mode"], " ".join("%s %.1f" % kv for kv in r.items()))
    print("\n%-11s %s" % ("", "blocks  fps  low1  hitches/min  late/min  gpu%  MHz  W"))
    for m, rs in out.items():
        a = lambda k: st.mean(r[k] for r in rs)
        print("%-11s %d  %.1f  %.1f  %.1f  %.1f  %.0f  %.0f  %.0f" % (m, len(rs), a("fps"), a("low1"), a("hitch"), a("late"), a("gpu"), a("mhz"), a("watt")))
    base = out.get("closed", [])
    for m, rs in out.items():
        if m == "closed" or not base:
            continue
        for k in ("hitch", "late", "low1", "gpu", "watt"):      # how often does chance alone make a difference this large?
            x, y = [r[k] for r in rs], [r[k] for r in base]
            diff, both, rnd = st.mean(x) - st.mean(y), x + y, random.Random(1)
            n = sum(abs(st.mean(s[:len(x)]) - st.mean(s[len(x):])) >= abs(diff) - 1e-9 for s in (rnd.sample(both, len(both)) for _ in range(5000)))
            print("%-11s %-6s %+.2f against closed, by chance %.0f %%" % (m, k, diff, n / 50))


if __name__ == "__main__":
    if "report" in sys.argv:
        report()
    else:
        try:
            run("dry" in sys.argv)
        except Exception:                        # said, not just a window that is gone
            import traceback
            traceback.print_exc()
            open(os.path.join(OUT, "failed.txt"), "w").write(traceback.format_exc())
            input("Something went wrong. Press Enter.") if sys.stdin and sys.stdin.isatty() else None
