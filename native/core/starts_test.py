"""Does a game choose a low graphics clock at its start because Lmonitor 1.45 is open? Opens and closes the game by itself, with and without 1.45, and notes the clock.
    starts_test.py GAME.exe PORTABLE_FOLDER [seconds] [order: a = 1.45 open, n = nothing]      administrator, as 1.45 itself; result: data/starts.txt
It closes only what it started. Closing its black window stops it."""
import ctypes, os, shutil, statistics as st, subprocess, sys, time
H = os.path.dirname(os.path.abspath(__file__)); os.makedirs(H + r"\data", exist_ok=True); OUT = open(H + r"\data\starts.txt", "w", encoding="utf-8"); u = ctypes.windll.user32
game, place = sys.argv[1], sys.argv[2]; sec = int(sys.argv[3]) if len(sys.argv) > 3 else 50; order = sys.argv[4] if len(sys.argv) > 4 else "aanaan"; more = sys.argv[5:]
name = os.path.basename(game).lower(); core = place + r"\app\LmonitorCore.exe"; D = H + r"\data\starts"
def say(*a): t = time.strftime("%H:%M:%S ") + " ".join(map(str, a)); print(t, flush=True); OUT.write(t + "\n"); OUT.flush()
def run(*a): return subprocess.run(a, capture_output=True, text=True, errors="replace", creationflags=0x08000000).stdout
def tasks(): return [l.split('","')[0].strip('"').lower() for l in run("tasklist", "/FO", "CSV", "/NH").splitlines()]
def front(): p = ctypes.c_uint(); u.GetWindowThreadProcessId(u.GetForegroundWindow(), ctypes.byref(p)); return p.value
def card():
    r = run("nvidia-smi", "--query-gpu=clocks.gr,power.draw,utilization.gpu", "--format=csv,noheader,nounits").split(",")
    try: return int(r[0]), float(r[1]), int(r[2])
    except (ValueError, IndexError): return None
def close(p):
    W = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def one(h, _):
        q = ctypes.c_uint(); u.GetWindowThreadProcessId(ctypes.c_void_p(h), ctypes.byref(q))
        if q.value == p.pid and u.IsWindowVisible(ctypes.c_void_p(h)): u.PostMessageW(ctypes.c_void_p(h), 0x10, 0, 0)
        return True
    u.EnumWindows(W(one), None)
    try: p.wait(6)
    except subprocess.TimeoutExpired: p.kill(); p.wait(10)
def main():
    T = tasks()
    if name in T or "lmonitor.exe" in T or "lmonitorcore.exe" in T: return say("close the game and Lmonitor first")
    say("administrator:", bool(ctypes.windll.shell32.IsUserAnAdmin()), "order", order)
    if not os.path.isdir(D + r"\Lmonitor"): os.makedirs(D); shutil.copytree(place + r"\data\Lmonitor", D + r"\Lmonitor")
    for k, way in enumerate(order):
        c = None
        if way == "a": c = subprocess.Popen([core, "/data", D] + (["/window", "none --window"] if more else [])); time.sleep(9)
        T = tasks(); before = [x for x in ("lmonitorcore.exe", "lmonitor.exe", "lmonitorsensors.exe", "presentmon.exe") if x in T]
        g = subprocess.Popen([game] + more, cwd=os.path.dirname(game)); t = time.time(); v = []; f = 0
        while time.time() - t < sec and g.poll() is None:
            x = card(); f += front() == g.pid
            if x: v.append(x)
            time.sleep(1)
        gone = g.poll() is not None
        if not gone: close(g)
        if c:
            subprocess.run([core, "/quit", "/data", D])
            try: c.wait(15)
            except subprocess.TimeoutExpired: c.kill()
        q = [x for x in v[len(v) // 3:] if x[2] > 25]; low = bool(q) and st.median(x[0] for x in q) < 1700
        say("start", k + 1, "1.45 open" if way == "a" else "nothing  ", "| MHz", int(st.median(x[0] for x in q)) if q else "-", "W", int(st.median(x[1] for x in q)) if q else "-", "use", int(st.median(x[2] for x in q)) if q else "-", "LOW" if low else "ok" if q else "no load", "| beside:", before, "in front %d of %d" % (f, len(v)), "closed by itself" if gone else "", "|", [(x[0], x[2]) for x in v[::3]]); time.sleep(4)
try: main()
except Exception as e: say("error", repr(e))
finally: say("finished"); ctypes.windll.kernel32.Beep(900, 250)
