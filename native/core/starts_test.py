"""Does a game choose a low graphics clock at its start because Lmonitor 1.45 is open? Opens and closes the game by itself, with and without 1.45, and notes the clock.
    starts_test.py GAME.exe PORTABLE_FOLDER [seconds] [order]      administrator, as 1.45 itself; result: data/starts.txt
    order, one letter a start: n = nothing, h = as by hand (5 s before the game, window made small, overlay off), v = the window stays in view,
    w = the core without its window, o = the window's program alone (the core is ended before the game), g = as h, but 20 s before the game
It closes only what it started. Closing its black window stops it."""
import ctypes, os, shutil, statistics as st, subprocess, sys, time
H = os.path.dirname(os.path.abspath(__file__)); os.makedirs(H + r"\data", exist_ok=True); OUT = open(H + r"\data\starts.txt", "w", encoding="utf-8"); u = ctypes.windll.user32
game, place = sys.argv[1], sys.argv[2]; sec = int(sys.argv[3]) if len(sys.argv) > 3 else 60; order = sys.argv[4] if len(sys.argv) > 4 else "hhwvghwvg"; more = sys.argv[5:]
name = os.path.basename(game).lower(); core = place + r"\app\LmonitorCore.exe"; D = H + r"\data\starts"
def say(*a): t = time.strftime("%H:%M:%S ") + " ".join(map(str, a)); print(t, flush=True); OUT.write(t + "\n"); OUT.flush()
def run(*a): return subprocess.run(a, capture_output=True, text=True, errors="replace", creationflags=0x08000000).stdout
def tasks(): return [l.split('","')[0].strip('"').lower() for l in run("tasklist", "/FO", "CSV", "/NH").splitlines()]
def front(): p = ctypes.c_uint(); u.GetWindowThreadProcessId(u.GetForegroundWindow(), ctypes.byref(p)); return p.value
def card():
    r = run("nvidia-smi", "--query-gpu=clocks.gr,power.draw,utilization.gpu", "--format=csv,noheader,nounits").split(",")
    try: return int(r[0]), float(r[1]), int(r[2])
    except (ValueError, IndexError): return None
def pids(n): return [int(l.split('","')[1]) for l in run("tasklist", "/FO", "CSV", "/NH").splitlines() if l.lower().startswith('"' + n)]
def windows(pid, do):
    W = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def one(h, _):
        q = ctypes.c_uint(); u.GetWindowThreadProcessId(ctypes.c_void_p(h), ctypes.byref(q))
        if q.value == pid and u.IsWindowVisible(ctypes.c_void_p(h)): do(ctypes.c_void_p(h))
        return True
    u.EnumWindows(W(one), None)
def close(pid):
    windows(pid, lambda h: u.PostMessageW(h, 0x10, 0, 0)); t = time.time()
    while pid in pids(name) and time.time() - t < 6: time.sleep(.5)
    if pid in pids(name): run("taskkill", "/F", "/PID", str(pid)); time.sleep(2)
def main():
    T = tasks()
    if name in T or "lmonitor.exe" in T or "lmonitorcore.exe" in T: return say("close the game and Lmonitor first")
    say("administrator:", bool(ctypes.windll.shell32.IsUserAnAdmin()), "order", order)
    if not os.path.isdir(D + r"\Lmonitor"): os.makedirs(D); shutil.copytree(place + r"\data\Lmonitor", D + r"\Lmonitor")
    import json; f = D + r"\Lmonitor\settings.json"; d = json.load(open(f, encoding="utf-8")); d["on"] = False; json.dump(d, open(f, "w", encoding="utf-8"), ensure_ascii=False)
    for k, way in enumerate(order):
        c = None
        if way != "n":
            c = subprocess.Popen([core, "/data", D, "/log", H + r"\data\starts_core.log"] + (["/window", "none --window"] if way == "w" else [])); time.sleep(3.5)
            if way in "hgo": [windows(p, lambda h: u.ShowWindow(h, 6)) for p in pids("lmonitor.exe")]
            time.sleep(1.5 if way != "g" else 16.5)
            if way == "o": c.kill(); c.wait(5); time.sleep(.5)
        T = tasks(); before = [x for x in ("lmonitorcore.exe", "lmonitor.exe", "lmonitorsensors.exe", "presentmon.exe") if x in T]
        ctypes.windll.shell32.ShellExecuteW(None, "open", game, subprocess.list2cmdline(more) or None, os.path.dirname(game), 1); t = time.time(); v = []; q = []; pid = 0      # through the shell, as a double click does
        while time.time() - t < sec and len(q) < 14:
            pid = pid or (pids(name) or [0])[0]; x = card()
            if x: v.append(x); q += [x] if x[2] > 35 else []
            time.sleep(1)
        if pid: close(pid)
        if c and way != "o":
            subprocess.run([core, "/quit", "/data", D])
            try: c.wait(15)
            except subprocess.TimeoutExpired: c.kill()
        t = time.time()
        while pids("lmonitor.exe") and time.time() - t < 6: time.sleep(.5)
        [run("taskkill", "/F", "/PID", str(p)) for p in pids("lmonitor.exe")]      # its window, started here: none was open when this test began
        z = q[-8:]; m = [int(st.median(x[i] for x in z)) for i in range(3)] if len(z) >= 5 else None
        say("start", k + 1, way, "| MHz %d W %d use %d" % tuple(m) if m else "| no load", ("LOW" if m[0] < 1700 else "ok") if m else "", "| beside:", before, "|", [(x[0], x[2]) for x in v[::3]]); time.sleep(3)
try: main()
except Exception as e: say("error", repr(e))
finally: say("finished"); ctypes.windll.kernel32.Beep(900, 250)
