"""Lmonitor beside a game, tested without anybody: sim_game.exe plays the game (scene changes too), Lmonitor's versions come and go beside it in a shuffled order.
Measured from outside, for each: Windows' own work for the picture (dwm.exe), Lmonitor's programs, the card's use and clock, the game's late frames (while a scene changes and
between), frames that stood too short or long on the screen. First it proves itself: what is known from the real God of War (2026-12-29) has to come out again
(a picture with every beat costs dwm.exe much, 1.44.0 and a bar once a second nearly nothing), else its verdict does not count.
   sim_test.py [ROUNDS] [free]    free: waits until no game and no Lmonitor is open and nobody touched the PC for 2 minutes. Touching the mouse stops it. -> data/sim/result.txt
No administrator: made-up frames, no processor temperature."""
import collections, ctypes, json, os, random, shutil, statistics as st, subprocess, sys, time, traceback
import psutil
from screen_test import FEED
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "data", "sim"); GAME = os.path.join(HERE, "sim_game.exe"); CORE = os.path.join(OUT, "LmonitorCore.exe")
OLD = os.environ.get("LMONITOR_144") or r"D:\Desktop\Lmonitor"            # the source of 1.44.0
sys.path.insert(0, ROOT)
u, k = ctypes.windll.user32, ctypes.windll.kernel32
BAR = dict(on=True, hud_on=False, profiles_on=False, motion="full", ov_preset="custom", ov_design="bar")
STATES = collections.OrderedDict([
    ("nothing", None),
    ("1.45 bar", (BAR, [])),
    ("1.45 dashboard", (dict(BAR, ov_preset="card", ov_design="card"), [])),
    ("1.45 graph", (dict(BAR, ov_preset="graph", on=False, hud_on=True), [])),
    ("1.45 bar, every beat", (BAR, ["/stream"])),                          # known to be bad: the test has to see it
    ("1.44.0 bar", (BAR, None))])
WINDOW = "+window"                                                         # among the flags: Lmonitor's window is open when the game starts, and stays open behind it
WARM, SECS = 14, 24                                                        # the load has its size, 1.44.0 is open; then two scene changes are measured


def names():
    return {(p.info["name"] or "").lower() for p in psutil.process_iter(["name"])}


def idle():
    class L(ctypes.Structure):
        _fields_ = [("s", ctypes.c_uint), ("t", ctypes.c_uint)]
    x = L(8); u.GetLastInputInfo(ctypes.byref(x))
    return (k.GetTickCount() & 0xffffffff) - x.t & 0xffffffff


def free():
    while names() & {"gowr.exe", "cod.exe", "lmonitor.exe", "lmonitorcore.exe"} or idle() < 120000:
        time.sleep(5)


def undisturbed(measure, say=print, minutes=240):
    """measure() until nobody touched the PC meanwhile: it gives None when somebody came back, that piece is then measured anew once the PC was left alone for a minute.
    None: not in so many minutes."""
    end = time.time() + minutes * 60
    while time.time() < end:
        x = measure()
        if x is not None:
            return x
        say("somebody is back at the PC: this piece again, later")
        time.sleep(3)
        while (names() & {"gowr.exe", "cod.exe", "lmonitor.exe"} or idle() < 60000) and time.time() < end:
            time.sleep(3)


def card():
    import pynvml as n
    n.nvmlInit(); d = n.nvmlDeviceGetHandleByIndex(0)
    return lambda: (n.nvmlDeviceGetUtilizationRates(d).gpu, n.nvmlDeviceGetClockInfo(d, 0), n.nvmlDeviceGetPowerUsage(d) / 1000)


def start(what, n):
    """Lmonitor in this state, on its own copy of the settings: (process, how to end it, log)"""
    if what is None:
        return None, None, None
    sets, flags = what
    d = os.path.join(OUT, "app%d" % n); os.makedirs(os.path.join(d, "Lmonitor"), exist_ok=True)
    s = json.load(open(os.path.join(os.environ["APPDATA"], "Lmonitor", "settings.json"), encoding="utf-8")); s.update(dict(intro="off", seen_version="9", scan_ver="9", intro_version="9"), **sets)
    json.dump(s, open(os.path.join(d, "Lmonitor", "settings.json"), "w", encoding="utf-8"))
    if flags is None:
        p = subprocess.Popen([sys.executable, "-c", FEED], cwd=OLD, env=dict(os.environ, APPDATA=d, LMONITOR_DEV_CTL=os.path.join(d, "ctl.txt"), PYTHONPATH=OLD))
        return p, p.kill, None
    log = os.path.join(d, "core.log"); seen = WINDOW in flags; flags = [x for x in flags if x != WINDOW]
    cmd = [CORE, "/fake", "/steady", "/data", d, "/log", log, "/window", subprocess.list2cmdline(__import__("flows").smoke.window("--window")) if seen else "none --window"] + ([] if seen else ["--startup"]) + flags
    p = subprocess.Popen(cmd, cwd=ROOT, env=dict(os.environ, APPDATA=d, LMONITOR_DEV_CTL=os.path.join(d, "ctl.txt")))

    def end():
        subprocess.run([CORE, "/quit", "/data", d], timeout=10)
        if seen:
            import flows
            p.wait(15)
            for q in flows.windows():
                q.kill()
    if seen:
        import flows
        flows.Win(d).ready(); time.sleep(3)
    return p, end, log


def family(p):
    """The program and what it started: {pid: seconds of processor time}, all their private MB."""
    cpu, mem = {}, 0
    try:
        every = [psutil.Process(p.pid)] + psutil.Process(p.pid).children(recursive=True)
    except psutil.Error:
        return cpu, mem
    for q in every:
        try:
            t = q.cpu_times(); cpu[q.pid] = t.user + t.system; mem += q.memory_info().private / 1048576
        except psutil.Error:
            pass
    return cpu, mem


def refresh_ms():
    d = (ctypes.c_ubyte * 220)(); ctypes.c_ushort.from_buffer(d, 68).value = 220
    hz = ctypes.c_uint.from_buffer(d, 184).value if u.EnumDisplaySettingsW(None, -1, d) else 0
    return 1000 / hz if hz > 1 else 1000 / 60


def shown(f):
    """{frame: when it came to the screen, None = nobody can say}, from what the stand-in game wrote down beside its frames (FILE.shown, FILE.done; sim_game.cpp).
    Windows' own moment is sometimes that of a refresh BEFORE the card had finished the frame: there it showed the picture before it once more (2026-12-30: every one of
    the "uneven" frames without any overlay; 8 - 11 ms too early, the others lie within 4). Such a frame came when it was finished, but not sooner than one whole refresh
    after that one: the later of the two counts."""
    done = {int(a): float(b) for a, b in (ln.split() for ln in open(f + ".done"))}; first = {}
    for ln in open(f + ".shown"):
        n, _, _, at = ln.split(); n = int(n)
        if n in done and n not in first:
            first[n] = float(at)
    if not first:
        return {}
    usual = st.median(at - done[n] for n, at in first.items()); one = refresh_ms(); out = {}; last = 0
    for n in sorted(first):
        at = first[n]; out[n] = at if at > done[n] + usual - 4 else max(done[n] + usual, at + one) if at > last else None; last = at
    return out


def steps(rows, f):
    """[(when a frame was handed over, True: it stood more than 4 ms too short or too long, or was never seen on the screen)]"""
    at = shown(f); n = [(int(r[4]), r[0]) for r in rows]
    return [(t, at.get(a) is None or at.get(b) is None or abs(at[b] - at[a] - 1000 / 60) > 4) for (a, _), (b, t) in zip(n, n[1:]) if b == a + 1]


def on_screen(rows, f):
    """Percent of the frames (of these rows) that stood uneven on the screen."""
    s = steps(rows, f); return 100 * sum(bad for _, bad in s) / len(s) if s else 100.0


def disturbed(rows, f, sent):
    """(pictures of the overlay, how many of them had an uneven frame within .11 s, the same half a second later: what happens anyway). Not beside a scene change."""
    s = [t for t, bad in steps(rows, f) if bad]; turn = [r[0] for r in rows if r[2]]
    sent = [q for q in sent if rows[0][0] + 100 < q < rows[-1][0] - 700 and not any(q - 1000 < t < q + 700 for t in turn)]
    near = lambda q: any(q - 20 < t < q + 90 for t in s)
    return len(sent), sum(map(near, sent)), sum(near(q + 500) for q in sent)


def one(name, n, gpu, dwm, what=None, load=(), keep=None):
    f = os.path.join(OUT, "frames_%d.txt" % n)
    p = end = g = None; what = what or STATES[name]; first = bool(what and what[1] and WINDOW in what[1])      # first: the window stands there already, the game opens over it
    if first:
        p, end, log = start(what, n)
    try:
        g = subprocess.Popen([GAME, str(WARM + SECS + 3), f, *load]); time.sleep(2)
        if not first:
            p, end, log = start(what, n)
        time.sleep(WARM - 2)
        t = lambda: sum(dwm.cpu_times()[:2])
        a, d0, own0, w0, cards = time.perf_counter() * 1000, t(), dict(family(p)[0]) if p else {}, time.time(), []
        most = dict(own0)                                                  # a helper that starts or ends meanwhile counts with what it was last seen with
        while time.time() - w0 < SECS:
            if g.poll() is not None:
                return None                                                # somebody is back
            cards.append(gpu()); time.sleep(.5)
            if p:
                most.update(family(p)[0])
        b, d1, (own1, mem), dt = time.perf_counter() * 1000, t(), family(p) if p else ({}, 0), time.time() - w0
        most.update(own1); own = sum(v - own0.get(q, 0) for q, v in most.items())
        if p and p.poll() is not None:
            raise RuntimeError(name + " ended by itself")
    finally:
        if p:
            try:
                end(); p.wait(8)
            except Exception:
                p.kill()
        if g:
            g.wait()
    rows = [r for r in ([float(x) for x in ln.split()] for ln in open(f)) if len(r) == 9 and a <= r[0] <= b]
    if keep is not None:
        keep[:] = rows
    calm, change = [r[1] for r in rows if not r[2]], [r[1] for r in rows if r[2]]
    pics = rec = None; hits = 0, 0, 0
    if log:                                                                # was it really on the screen?
        lines = [ln for ln in open(log, errors="replace") if " pics " in ln][-8:]
        rec = int(lines[-1].split(" rec ")[1].split()[0]) if lines else None
        pics = st.mean(int(ln.rsplit("pics ", 1)[1]) for ln in lines) if lines else 0
        if lines:
            hits = disturbed(rows, f, sorted({float(ln.split(" sent ")[1].split()[0]) for ln in open(log, errors="replace") if " sent " in ln}))
        sets = what[0]
        if (sets["on"] or sets["hud_on"]) and not any("bar 2" in ln or "hud 2" in ln for ln in lines):
            raise RuntimeError(name + ": the overlay was not on the screen")
    return {"dwm": (d1 - d0) / dt * 100, "own": own / dt * 100, "MB": mem, "use": st.mean(c[0] for c in cards), "clock": st.mean(c[1] for c in cards), "watt": st.mean(c[2] for c in cards),
            "fps": 1000 * len(rows) / sum(r[1] for r in rows), "low": 1000 / st.mean(sorted(r[1] for r in rows)[-max(1, len(rows) // 100):]), "late_calm": sum(x > 25 for x in calm), "late_change": sum(x > 25 for x in change), "lost_change": sum(max(0, x - 16.7) for x in change),
            "uneven": on_screen([r for r in rows if not r[2]], f), "pics": pics, "rec": rec, "hits": hits, "direct": 100 * sum(r[3] == 1 for r in rows) / len(rows)}


DWM = 2.0                    # % of a core Windows may work more for the picture than without an overlay (1.44.0 beside God of War: 1.0)


def wrong(x, base, old):
    """What is worse than it may be, in words. old: 1.44.0's bar, the best Lmonitor there was beside a game."""
    bad = []
    if x["dwm"] > base["dwm"] + DWM: bad.append("Windows works %.1f %% more for the picture (at most %.0f)" % (x["dwm"] - base["dwm"], DWM))
    if x["own"] > old["own"]: bad.append("more processor than 1.44.0 (%.1f, %.1f %%)" % (x["own"], old["own"]))
    if x["MB"] > old["MB"] / 4: bad.append("more than a quarter of 1.44.0's memory")
    if x["clock"] < base["clock"] * .97: bad.append("lower clock of the card")
    if x["late_change"] > max(base["late_change"], old["late_change"]) + 2: bad.append("more late frames while the scene changes")
    if x["late_calm"] > max(base["late_calm"], old["late_calm"]) + 2: bad.append("more late frames")
    if x["low"] < min(base["low"], old["low"]) * .95: bad.append("lower 1% low (%.1f)" % x["low"])
    if x["uneven"] > max(base["uneven"], old["uneven"]) + 2: bad.append("less even on the screen")
    return bad


def verdict(m, say):
    """-> [(what, passed, words)]. The test itself first: the way that is known to be bad from the real game has to fail on Windows' work, 1.44.0 has to pass there."""
    base, old, out = m["nothing"], m["1.44.0 bar"], []
    knows = any("Windows works" in b for b in wrong(m["1.45 bar, every beat"], base, old)) and old["dwm"] <= base["dwm"] + DWM
    out.append(("the test sees the known bad way", knows, "every beat %.1f %%, 1.44.0 %.1f %%, nothing %.1f %% (dwm.exe)" % (m["1.45 bar, every beat"]["dwm"], old["dwm"], base["dwm"])))
    for name in STATES:
        if name.startswith("1.45") and "beat" not in name:
            bad = wrong(m[name], base, old); out.append((name, not bad, ", ".join(bad) or "dwm %.1f, own %.1f %%, %.0f MB, 1%% low %.1f" % tuple(m[name][q] for q in ("dwm", "own", "MB", "low"))))
    for name, ok, words in out:
        say("%-32s %s  %s" % (name, "PASSED" if ok else "FAILED", words))
    return out


def main(rounds):
    os.makedirs(OUT, exist_ok=True); log = open(os.path.join(OUT, "result.txt"), "w", encoding="utf-8")
    def say(x):
        print(x, flush=True); print(x, file=log, flush=True)
    if "free" in sys.argv:
        free()
    if names() & {"lmonitor.exe", "lmonitorcore.exe"}:
        return say("Lmonitor is open: not tested")
    shutil.copy2(os.path.join(HERE, "LmonitorCore.exe"), CORE)
    u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)); k.SetThreadExecutionState(0x80000003)      # the screen stays on meanwhile
    gpu, dwm, res, n = card(), next(p for p in psutil.process_iter(["name"]) if p.info["name"] == "dwm.exe"), collections.OrderedDict((s, []) for s in STATES), 0
    for r in range(rounds):
        order = list(STATES); random.shuffle(order)
        for name in order:
            n += 1; x = undisturbed(lambda: one(name, n, gpu, dwm), say)
            if x is None:
                return say("stopped: somebody is back at the PC")
            res[name].append(x); say("%-22s" % name + " ".join("%s %s" % (a, "-" if b is None else b if isinstance(b, tuple) else "%.1f" % b) for a, b in x.items()))
    m = {s: {a: st.median(q[a] for q in v) for a in v[0] if a not in ("pics", "hits")} for s, v in res.items()}
    say("--- the middle of %d rounds" % rounds)
    for s, x in m.items():
        say("%-22s" % s + " ".join("%s %.1f" % z for z in x.items()))
    v = verdict(m, say); json.dump({"middle": m, "verdict": v}, open(os.path.join(OUT, "result.json"), "w"), indent=1); say("over")


if __name__ == "__main__":
    try:
        main(int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 3)
    except Exception:
        os.makedirs(OUT, exist_ok=True); open(os.path.join(OUT, "failed.txt"), "w").write(traceback.format_exc()); raise
