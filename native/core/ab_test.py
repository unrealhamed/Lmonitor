"""Does the core cost a game frames, or make the graphics card work more? Asked without the core's own numbers.

ab_test.bat (administrator), then play. While a game is in front, every 45 s another state in a shuffled order: the core closed, the core as
it is, without its overlay, without its sensors. PresentMon (a program of its own) writes every frame, nvidia-smi the graphics card.
18 minutes or until the game is closed; three beeps say that it is over.      python ab_test.py report -> what came out"""
import csv, ctypes, glob, json, os, random, statistics as st, subprocess, sys, time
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
    os.makedirs(OUT, exist_ok=True)
    for f in glob.glob(os.path.join(OUT, "*")):
        os.remove(f)
    block, settle, rounds = (6, 2, 1) if dry else (BLOCK, SETTLE, ROUNDS)
    print("Start your game and play. This window may stay open; three beeps say that the test is over (about 20 minutes).", flush=True)
    game, since = "", 0.0
    while not dry and not (game and time.time() - since > 20):
        n = front()
        if n != game:
            game, since = n, time.time()
        time.sleep(1)
    pm = None if dry else subprocess.Popen([os.path.join(HERE, "..", "..", "third_party", "PresentMon.exe"), "--output_file", os.path.join(OUT, "frames.csv"), "--process_name", game, "--session_name", "LmonitorAB",
                           "--stop_existing_session", "--no_console_stats", "--qpc_time_ms"], stdout=subprocess.DEVNULL, stderr=open(os.path.join(OUT, "pm.txt"), "w"))
    gpu = open(os.path.join(OUT, "gpu.txt"), "w")
    smi = subprocess.Popen(["nvidia-smi", "--query-gpu=utilization.gpu,clocks.gr,power.draw", "--format=csv,noheader,nounits", "-lms", "500"], stdout=subprocess.PIPE, text=True)
    import threading
    threading.Thread(target=lambda: [gpu.write("%.1f,%s" % (time.perf_counter() * 1000, ln)) for ln in smi.stdout], daemon=True).start()
    blocks, c, over = [], None, False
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
            json.dump({"game": game, "blocks": blocks}, open(os.path.join(OUT, "blocks.json"), "w"))
            if over:
                break
        if over:
            break
    for p in (smi, pm):
        if p is not None:
            p.terminate()
    time.sleep(1)
    gpu.flush()
    for _ in range(3):
        winsound.Beep(880, 200)
        time.sleep(.15)
    print("Over. You can close this window.", flush=True)


def report():
    d = json.load(open(os.path.join(OUT, "blocks.json")))
    rows = list(csv.DictReader(open(os.path.join(OUT, "frames.csv"), encoding="utf-8-sig")))
    tk = next(k for k in rows[0] if "TimeInMs" in k or "StartTime" in k or k == "TimeInSeconds" or "QPC" in k.upper())
    fk = next(k for k in ("FrameTime", "MsBetweenPresents", "msBetweenPresents", "MsBetweenAppStart") if k in rows[0])
    gk = next((k for k in ("GPUBusy", "MsGPUBusy", "msGPUActive") if k in rows[0]), None)
    num = lambda x: float(x) if x not in ("", "NA", None) else None
    F = sorted((num(r[tk]), num(r[fk]), num(r[gk]) if gk else None, r.get("PresentMode", "")) for r in rows if num(r[tk]) and num(r[fk]))
    G = [[float(x) for x in ln.split(",")] for ln in open(os.path.join(OUT, "gpu.txt")) if ln.count(",") == 3]
    out = {}
    print(d["game"], len(d["blocks"]), "blocks,", len(F), "frames; columns", tk, fk, gk)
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
             "mhz": st.mean(x[2] for x in g) if g else 0, "watt": st.mean(x[3] for x in g) if g else 0, "busy": st.mean(x[2] for x in f if x[2] is not None) if gk else 0}
        modes = {}
        for x in f:
            modes[x[3]] = modes.get(x[3], 0) + 1
        out.setdefault(b["mode"], []).append(r)
        print("%-11s" % b["mode"], " ".join("%s %.1f" % kv for kv in r.items()), max(modes, key=modes.get))
    print("\n%-11s %s" % ("", "blocks  fps  low1  hitches/min  late/min  gpu%  MHz  W  gpu ms"))
    for m, rs in out.items():
        a = lambda k: st.mean(r[k] for r in rs)
        print("%-11s %d  %.1f  %.1f  %.1f  %.1f  %.0f  %.0f  %.0f  %.2f" % (m, len(rs), a("fps"), a("low1"), a("hitch"), a("late"), a("gpu"), a("mhz"), a("watt"), a("busy")))
    base = out.get("closed", [])
    for m, rs in out.items():
        if m == "closed" or not base:
            continue
        for k in ("hitch", "low1", "gpu", "busy"):      # how often does chance alone make a difference this large?
            x, y = [r[k] for r in rs], [r[k] for r in base]
            diff, both, rnd = st.mean(x) - st.mean(y), x + y, random.Random(1)
            n = sum(abs(st.mean(s[:len(x)]) - st.mean(s[len(x):])) >= abs(diff) - 1e-9 for s in (rnd.sample(both, len(both)) for _ in range(5000)))
            print("%-11s %-6s %+.2f against closed, by chance %.0f %%" % (m, k, diff, n / 50))


if __name__ == "__main__":
    report() if "report" in sys.argv else run("dry" in sys.argv)
