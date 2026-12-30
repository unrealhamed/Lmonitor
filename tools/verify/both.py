"""The two BUILT programs, 1.44 and 1.45, one after the other, measured alike beside the stand-in game (sim_game.exe). At most half an hour.
  1 window     every page is opened (Ctrl+K, its name, Enter), photographed and its processor work measured; made small; opened again
  2 looks      the four overlay looks beside the game, and the game alone
  3 recording  85 s of the game with each: the saved session against the frames the game itself counted
Needs the administrator (the installed 1.44 does). Each version works on a copy of the settings; the person's own data are only read, "Start with Windows" is not touched.
   both.py APP145 APP144 OUT [dry]      dry: the sources instead of the built programs, short pieces, no administrator (tries this script itself)"""
import ctypes, ctypes.wintypes as wt, json, os, shutil, sqlite3, statistics as st, subprocess, sys, time, traceback
import psutil
from PIL import ImageGrab
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OLDSRC = r"D:\Desktop\Lmonitor"
NEW, OLD, OUT = sys.argv[1:4]; DRY = "dry" in sys.argv; GAME = os.path.join(ROOT, "native", "core", "sim_game.exe"); MINE = os.path.join(os.environ["APPDATA"], "Lmonitor")
u, k = ctypes.windll.user32, ctypes.windll.kernel32; HIDE = 0x08000000; OURS = {"lmonitor.exe", "lmonitorcore.exe", "lmonitorsensors.exe"}
T0 = time.time(); LIMIT = 27 * 60; LOG = None
PAGES = ["Your PC", "Sessions", "Overlay settings", "Hardware", "PC cooling", "PC check", "Live graphs", "Network usage", "Optimizer", "Storage", "Settings", "About"]
LOOKS = {"simple": dict(on=True, hud_on=False, ov_preset="minimal", ov_design="bar"), "custom": dict(on=True, hud_on=False, ov_preset="custom", ov_design="bar"),
         "dashboard": dict(on=True, hud_on=False, ov_preset="card", ov_design="card"), "graph": dict(on=False, hud_on=True, ov_preset="graph")}


def say(*x):
    t = "%5.0f s  " % (time.time() - T0) + " ".join(map(str, x)); print(t.encode("ascii", "replace").decode(), flush=True); print(t, file=LOG, flush=True)


def box(t):
    if not DRY:
        u.MessageBoxW(None, t, "Lmonitor", 0x40 | 0x10000 | 0x80000 | 0x100000)


BEFORE = {(p.pid, p.info["create_time"]) for p in psutil.process_iter(["name", "create_time"]) if (p.info["name"] or "").lower() not in OURS}      # other people's programs: never counted, never ended


def all_ours():
    """Lmonitor's programs and what they started. Intel's own PresentMonService.exe is a service of Windows: not ours (it was taken for ours once, 2026-12-30)."""
    out = []
    for p in psutil.process_iter(["name", "pid", "create_time"]):
        n = (p.info["name"] or "").lower()
        if (p.pid, p.info["create_time"]) in BEFORE or n == "presentmonservice.exe": continue
        if n in OURS or n.startswith("presentmon"):
            out.append(p)
        elif DRY and n == "python.exe":
            try:
                if "lmonitor.qt" in " ".join(p.cmdline()): out.append(p)
            except psutil.Error: pass
    return out


def cpu():
    out = {}
    for p in all_ours():
        try:
            t = p.cpu_times(); out[p.pid] = t.user + t.system
        except psutil.Error: pass
    return out


def grew(a, b):
    return sum(v - a.get(q, 0) for q, v in b.items())


def mem():
    n = 0
    for p in all_ours():
        try: n += p.memory_info().private / 1048576
        except psutil.Error: pass
    return n


DWM = next(p for p in psutil.process_iter(["name"]) if p.info["name"] == "dwm.exe")
dwm = lambda: sum(DWM.cpu_times()[:2])


def data(name, **sets):
    d = os.path.join(OUT, name); to = os.path.join(d, "Lmonitor"); shutil.rmtree(d, ignore_errors=True); os.makedirs(to)
    for f in ("sessions.db", "cooling_tests.json", "scans.json", "hardware_layout.json", "netmeter.db", "parts_history.json", "baseline.json", "cooling.json"):
        if os.path.exists(os.path.join(MINE, f)): shutil.copy2(os.path.join(MINE, f), to)
    s = json.load(open(os.path.join(MINE, "settings.json"), encoding="utf-8"))
    s.update(dict(autostart_on=False, language="en", intro="off", onboard="done", profiles_on=False, seen_version="9", scan_ver="9", intro_version="9", start_page="home"), **sets)
    if s.get("ov_preset") == "minimal": s["show"] = {m: m in ("fps", "g_use", "c_use", "r_use") for m in s.get("show") or {}}
    json.dump(s, open(os.path.join(to, "settings.json"), "w", encoding="utf-8")); return d


def command(ver, d, quiet):
    if ver == "1.45":
        return [os.path.join(ROOT, "native", "core", "LmonitorCore.exe") if DRY else os.path.join(NEW, "LmonitorCore.exe"), "/data", d] + (["/window", '"%s" -m lmonitor.qt --window --no-admin' % sys.executable] if DRY else []) + (["--startup"] if quiet else [])
    return ([sys.executable, "-m", "lmonitor.qt", "--no-admin"] if DRY else [os.path.join(OLD, "Lmonitor.exe")]) + (["--startup"] if quiet else [])


def start(ver, d, quiet):
    return subprocess.Popen(command(ver, d, quiet), env=dict(os.environ, APPDATA=d), cwd=(ROOT if ver == "1.45" else OLDSRC) if DRY else None)


def end(ver, d, p):
    if ver == "1.45": subprocess.run([command(ver, d, True)[0], "/quit", "/data", d], creationflags=HIDE, timeout=15)
    else: subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, creationflags=HIDE)
    t = time.time()
    while all_ours() and time.time() - t < 10: time.sleep(.3)
    for q in all_ours():                                                   # nothing of Lmonitor was open when this began (checked): what is left was started here
        try: say("  had to be ended:", q.name()); q.kill()
        except psutil.Error: pass


def window():
    """The big visible window of Lmonitor, or 0"""
    pids, found = {p.pid for p in all_ours()}, []
    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def each(h, _):
        q = wt.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(q)); r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r)); n = ctypes.create_unicode_buffer(80); u.GetWindowTextW(h, n, 80)
        if q.value in pids and u.IsWindowVisible(h) and not u.IsIconic(h) and r.right - r.left > 700 and r.bottom - r.top > 450 and n.value.startswith("Lmonitor") and not u.GetWindowLongW(h, -20) & 0x20: found.append(h)
        return True
    u.EnumWindows(each, 0); return found[0] if found else 0


class INPUT(ctypes.Structure):
    class U(ctypes.Union):
        class K(ctypes.Structure): _fields_ = [("vk", wt.WORD), ("scan", wt.WORD), ("flags", wt.DWORD), ("time", wt.DWORD), ("extra", ctypes.c_void_p)]
        class M(ctypes.Structure): _fields_ = [("a", wt.LONG * 2), ("b", wt.DWORD * 3), ("extra", ctypes.c_void_p)]
        _fields_ = [("k", K), ("m", M)]
    _fields_ = [("type", wt.DWORD), ("u", U)]


def key(vk=0, ch=0, up=False):
    i = INPUT(1); i.u.k = INPUT.U.K(vk, ch, (4 if ch else 0) | (2 if up else 0), 0, None); u.SendInput(1, ctypes.byref(i), ctypes.sizeof(i))


def front(h):
    """Our window in front, or no key is sent at all: nothing may be typed into somebody else's window."""
    for _ in range(12):
        if u.GetForegroundWindow() == h: return True
        key(0x12); u.SetForegroundWindow(h); key(0x12, up=True); time.sleep(.15)
    return False


def go(h, name):
    if not front(h): return False
    key(0x1B); key(0x1B, up=True); time.sleep(.3)
    key(0x11); key(0x4B); key(0x4B, up=True); key(0x11, up=True); time.sleep(.6)
    for c in name:
        if u.GetForegroundWindow() != h: return False
        key(ch=ord(c)); key(ch=ord(c), up=True); time.sleep(.02)
    time.sleep(.5); key(0x0D); key(0x0D, up=True); return True


def photo(h, name):
    r = wt.RECT(); ctypes.windll.dwmapi.DwmGetWindowAttribute(wt.HWND(h), 9, ctypes.byref(r), 16) if h else None
    ImageGrab.grab((r.left, r.top, r.right, r.bottom) if h else None).save(os.path.join(OUT, name + ".png"))


def wait_window(secs):
    t = time.time()
    while time.time() - t < secs:
        h = window()
        if h: return h
        time.sleep(.05)
    return 0


def windows(ver):
    d = data("w" + ver, on=False, hud_on=False); t = time.time(); p = start(ver, d, False); res = {}
    try:
        h = wait_window(40); res["opens_s"] = time.time() - t
        if not h: raise RuntimeError("no window")
        time.sleep(3 if DRY else 10); res["pages"] = {}
        for n in PAGES[:3] if DRY else PAGES:
            ok = go(h, n); time.sleep(2); a, w, t = cpu(), dwm(), time.time(); time.sleep(1 if DRY else 4); b, dt = cpu(), time.time() - t
            res["pages"][n] = dict(sent=ok, own=grew(a, b) / dt * 100, dwm=(dwm() - w) / dt * 100); photo(h, "%s_%s" % (ver, n.replace(" ", "_"))); say(ver, n, {q: v if q == "sent" else round(v, 1) for q, v in res["pages"][n].items()})
        res["MB_open"] = mem(); u.ShowWindow(h, 6); time.sleep(3 if DRY else 9); a, t = cpu(), time.time(); time.sleep(2 if DRY else 20); b = cpu()
        res.update(small_own=grew(a, b) / (time.time() - t) * 100, small_MB=mem(), small_programs=[q.name() for q in all_ours()])
        if ver == "1.45": t = time.time(); subprocess.run(command(ver, d, False), env=dict(os.environ, APPDATA=d), cwd=ROOT, timeout=15); res["again_s"] = time.time() - t if wait_window(20) and not res.update(again_s=time.time() - t) else None
        else: t = time.time(); u.ShowWindow(h, 9); res["again_s"] = time.time() - t if wait_window(20) else None
        time.sleep(1.5); photo(window(), ver + "_again")
    finally:
        end(ver, d, p); f = os.path.join(d, "Lmonitor", "error.log"); res["errors"] = open(f, encoding="utf-8", errors="replace").read()[-3000:] if os.path.exists(f) else ""
    say(ver, "window", {a: b for a, b in res.items() if a != "pages"}); return res


def card():
    r = subprocess.run(["nvidia-smi", "--query-gpu=clocks.gr,utilization.gpu,temperature.gpu", "--format=csv,noheader,nounits"], capture_output=True, text=True, creationflags=HIDE).stdout.split(",")
    try: return [int(x) for x in r]
    except ValueError: return None


def beside(ver, look, warm, secs, tag, **more):
    """A piece beside the game. None: somebody touched the PC, the game ended by itself."""
    f = os.path.join(OUT, "f_%s.txt" % tag); p = d = None; g = subprocess.Popen([GAME, str(warm + secs + 2), f])
    try:
        time.sleep(1.5)
        if ver: d = data("g" + tag, **dict(LOOKS[look], **more)); p = start(ver, d, True)
        time.sleep(warm - 4.5); 
        if ver: photo(0, "look_" + tag)
        time.sleep(3); a0, a, w, t, c = time.perf_counter() * 1000, cpu(), dwm(), time.time(), []; most = dict(a)
        while time.time() - t < secs:
            if g.poll() is not None: return None
            c.append(card()); most.update(cpu()); time.sleep(.5)
        b0, dt = time.perf_counter() * 1000, time.time() - t; most.update(cpu()); r = dict(own=grew(a, most) / dt * 100, dwm=(dwm() - w) / dt * 100, MB=mem())
        if ver and not all_ours(): raise RuntimeError(ver + " was not running")
        g.wait(20)
        if "record" in tag: time.sleep(4 if DRY else 14)
    finally:
        if p: end(ver, d, p)
        if g.poll() is None: g.kill()
        g.wait()
    rows = [x for x in ([float(q) for q in ln.split()] for ln in open(f)) if len(x) == 9]; part = [x for x in rows if a0 <= x[0] <= b0]; ms = [x[1] for x in part]; c = [x for x in c if x]
    r.update(fps=1000 * len(ms) / sum(ms), low=1000 / st.mean(sorted(ms)[-max(1, len(ms) // 100):]), late=sum(x > 25 for x in ms), clock=st.median(x[0] for x in c), gpu=st.median(x[1] for x in c), temp=st.median(x[2] for x in c))
    if "record" in tag:
        every = [x[1] for x in rows]; r["game"] = dict(frames=len(every), secs=sum(every) / 1000, fps=1000 * len(every) / sum(every), low=1000 / st.mean(sorted(every)[-max(1, len(every) // 100):]))
        db = sqlite3.connect(os.path.join(d, "Lmonitor", "sessions.db")); was = sqlite3.connect("file:" + os.path.join(MINE, "sessions.db").replace("\\", "/") + "?mode=ro", uri=True).execute("select max(id) from sessions").fetchone()[0] or 0
        r["saved"] = [dict(game=x[0], secs=x[1], summary=json.loads(x[2])) for x in db.execute("select game, duration, summary from sessions where id > ?", (was,))]; db.close()
        q = os.path.join(d, "Lmonitor", "session_last.json"); r["last"] = os.path.exists(q) and os.path.getmtime(q) > T0
    return r


def quiet_again(minutes=4):
    class L(ctypes.Structure): _fields_ = [("s", ctypes.c_uint), ("t", ctypes.c_uint)]
    x, t = L(8), time.time()
    while time.time() - t < minutes * 60:
        u.GetLastInputInfo(ctypes.byref(x))
        if (k.GetTickCount() - x.t) & 0xffffffff > 4000: return
        time.sleep(1)


def kept(res, name, f, need):
    """One piece; its failure is written down and the rest goes on. Nothing is begun that would not be over within the half hour."""
    for n in range(3):
        if time.time() - T0 + need > LIMIT: say("no time left:", name); res.setdefault("left_out", []).append(name); return
        try:
            quiet_again(); x = f()
        except Exception:
            say(name, "FAILED", traceback.format_exc()); res.setdefault("failed", []).append(name); return
        if x is not None:
            res.setdefault(name, []).append(x); return
        say(name, ": somebody touched the PC, again")
    res.setdefault("failed", []).append(name + " (touched)")


def main():
    global LOG, T0
    os.makedirs(OUT, exist_ok=True); LOG = open(os.path.join(OUT, "log.txt"), "w", encoding="utf-8")
    while [p for p in all_ours() if not p.name().lower().startswith("presentmon")]: box("Lmonitor باز است. از آیکون کنار ساعت «خروج» را بزن، بعد OK."); time.sleep(1)
    box("آزمون دو نسخه آماده است: حدود 25 دقیقه.\n\nبعد از OK، ماوس و کیبورد را رها کن. صفحه خودش عوض می‌شود و یک بازی ساختگی باز و بسته می‌شود.\n\nدو بوق یعنی تمام شد."); T0 = time.time(); res = {}
    warm, secs = (6, 4) if DRY else (13, 24)
    for ver in ("1.44", "1.45"): kept(res, "window " + ver, lambda: windows(ver), 150)
    for ver in ("1.44", "1.45"): kept(res, "record " + ver, lambda: beside(ver, "custom", 12, 8 if DRY else 85, "record" + ver), 130)
    for r in range(1 if DRY else 2):
        pieces = [("nothing", None, None)] + [("%s %s" % (v, q), v, q) for q in (("custom",) if DRY else LOOKS) for v in (("1.44", "1.45") if r == 0 else ("1.45", "1.44"))]
        for n, v, q in pieces: kept(res, n, lambda: beside(v, q, warm, secs, "%s_%d" % (n.replace(" ", "_"), r)), warm + secs + 12); say(n, {a: round(b, 1) for a, b in res[n][-1].items()} if n in res else "-")
    json.dump(res, open(os.path.join(OUT, "result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1); say("over"); k.Beep(880, 200); k.Beep(1100, 300)


if __name__ == "__main__":
    try:
        u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)); k.SetThreadExecutionState(0x80000003); main()
    except Exception:
        open(os.path.join(OUT, "failed.txt"), "w", encoding="utf-8").write(traceback.format_exc()); box("آزمون ناتمام ماند. لازم نیست کاری بکنی؛ Claude متن خطا را دارد.")
