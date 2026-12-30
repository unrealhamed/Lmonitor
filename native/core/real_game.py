"""The real game check: 1.44 against 1.45 beside a game that is really played, measured without anybody.
Start it with a double click ("Real game check.bat", administrator), open a game, stand still in one place. It notices the game by itself, waits 25 s, then
nothing / 1.45 / 1.44 come and go in a shuffled order, three rounds, 25 s each (about 7 minutes). One beep = begins, two = over: the comparison opens by itself.
Frames and how they reach the screen: PresentMon, a part of Lmonitor. Nothing touches the game. Moving the mouse, a key or a game that is left is noted: that piece is measured again.
   real_game.py APP145_FOLDER APP144_FOLDER OUT_FOLDER"""
import ctypes, csv, html, json, os, random, shutil, statistics as st, subprocess, sys, time, traceback
import psutil
NEW, OLD, OUT = sys.argv[1:4]
u, k = ctypes.windll.user32, ctypes.windll.kernel32; HIDE = 0x08000000; WARM, SECS, ROUNDS = 9, 25, 3
STATES = ["بدون Lmonitor", "1.45", "1.44"]


def box(text):
    """Persian for the person: a Windows message (the black console window turns Persian letters around and cuts them apart, so it only gets plain English)."""
    u.MessageBoxW(None, text, "Lmonitor", 0x40 | 0x10000 | 0x80000 | 0x100000)


def tasks():
    r = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="replace", creationflags=HIDE).stdout
    return [(x[0].lower(), int(x[1])) for x in csv.reader(r.splitlines()) if len(x) > 1]


def front():
    p = ctypes.c_uint(); h = u.GetForegroundWindow(); u.GetWindowThreadProcessId(ctypes.c_void_p(h), ctypes.byref(p)); return p.value


def cpu(pid):
    """Seconds of processor time. psutil, because Windows does not open dwm.exe even for an administrator (that was counted as 0 once)."""
    try:
        t = psutil.Process(pid).cpu_times(); return t.user + t.system
    except psutil.Error:
        return None


def work(pids):
    x = [cpu(q) for q in pids]; return None if None in x else sum(x)


def touched():
    class L(ctypes.Structure):
        _fields_ = [("s", ctypes.c_uint), ("t", ctypes.c_uint)]
    x = L(8); u.GetLastInputInfo(ctypes.byref(x)); return x.t


def card():
    r = subprocess.run(["nvidia-smi", "--query-gpu=clocks.gr,utilization.gpu,temperature.gpu", "--format=csv,noheader,nounits"], capture_output=True, text=True, errors="replace", creationflags=HIDE).stdout.split(",")
    try:
        return int(r[0]), int(r[1]), int(r[2])
    except (ValueError, IndexError):
        return None


OURS = ("lmonitor.exe", "lmonitorcore.exe", "lmonitorsensors.exe")


def data(name):
    """Each version gets its own copy of the settings, with the same bar; the person's own data are only read."""
    d = os.path.join(OUT, name); os.makedirs(os.path.join(d, "Lmonitor"), exist_ok=True); p = os.path.join(os.environ["APPDATA"], "Lmonitor", "settings.json")
    try:
        s = json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        s = {}
    s.update(on=True, hud_on=False, ov_preset="custom", ov_design="bar", profiles_on=False, onboard="done", intro="off"); json.dump(s, open(os.path.join(d, "Lmonitor", "settings.json"), "w", encoding="utf-8")); return d


def start(state):
    if state == "1.45":
        return subprocess.Popen([os.path.join(NEW, "LmonitorCore.exe"), "--startup", "/data", data("d145")])
    if state == "1.44":
        return subprocess.Popen([os.path.join(OLD, "Lmonitor.exe"), "--startup"], env=dict(os.environ, APPDATA=data("d144")))


def end(p, before):
    """Only what was started here."""
    if p is None:
        return
    if os.path.basename(p.args[0]).lower() == "lmonitorcore.exe":
        subprocess.run([p.args[0], "/quit", "/data", os.path.join(OUT, "d145")], creationflags=HIDE)
    else:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, creationflags=HIDE)
    t = time.time()
    while time.time() - t < 8 and any(n in OURS for n, q in tasks() if q not in before):
        time.sleep(.3)
    for n, q in tasks():
        if n in OURS and q not in before:
            subprocess.run(["taskkill", "/F", "/PID", str(q)], capture_output=True, creationflags=HIDE)


def state_en(s):
    return "nothing" if s == STATES[0] else s


def piece(state, game, say):
    before = {q for _, q in tasks()}; p = start(state); f = os.path.join(OUT, "frames_%s_%s.csv" % (time.strftime("%H%M%S"), {STATES[0]: "none"}.get(state, state))); pm = next((os.path.join(r, n) for d in (os.path.join(NEW, "_internal"), NEW, OLD) for r, _, fs in os.walk(d) for n in fs if n.lower().startswith("presentmon")), None)
    try:
        time.sleep(WARM); touch = touched(); dwm = next(q for n, q in tasks() if n == "dwm.exe"); mine = [q for n, q in tasks() if q not in before and n in OURS + ("presentmon.exe",)]
        if state != STATES[0] and not mine:
            raise RuntimeError(state + " did not start")
        rec = subprocess.Popen([pm, "--v1_metrics", "--process_id", str(game), "--output_file", f, "--timed", str(SECS), "--terminate_after_timed", "--session_name", "LmonitorRealGame%d" % (time.time() % 1e6), "--stop_existing_session", "--no_console_stats"], creationflags=HIDE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        t0, d0, o0, cards, stayed = time.time(), cpu(dwm), work(mine), [], True
        while time.time() - t0 < SECS:
            cards.append(card()); stayed = stayed and front() == game; time.sleep(1)
        dt, d1, o1 = time.time() - t0, cpu(dwm), work(mine); told = rec.communicate(timeout=20)[0].decode(errors="replace").strip()
    finally:
        end(p, before)
    if touched() != touch or not stayed:
        say("%s: ماوس، کلید یا پنجره عوض شد؛ این تکه دوباره گرفته می‌شود" % state, state_en(state) + ": something was touched, this piece is measured again"); return None
    if not os.path.exists(f) or os.path.getsize(f) < 5000:
        say("%s: ابزار ضبط فریم‌ها چیزی ننوشت؛ این تکه دوباره گرفته می‌شود. %s" % (state, told[-300:]), state_en(state) + ": nothing was recorded, this piece is measured again"); return None
    rows = list(csv.DictReader(open(f, encoding="utf-8", errors="replace"))); col = lambda *names: next((c for c in rows[0] if c.lower() in names), None)
    ft, shown = col("msbetweenpresents", "frametime", "msbetweenappstart"), col("msbetweendisplaychange", "displayedtime"); num = lambda c: [float(r[c]) for r in rows if c and r[c] not in ("", "NA")]
    m, s = num(ft)[5:], [x for x in num(shown)[5:] if x > 0]; mid = st.median(m); ds = st.median(s) if s else 0; cards = [c for c in cards if c]
    return {"FPS": 1000 / st.mean(m), "1% Low": 1000 / st.mean(sorted(m)[-max(1, len(m) // 100):]), "فریم دیر در دقیقه": sum(x > 1.5 * mid for x in m) / sum(m) * 60000, "ناهمواری روی صفحه (٪)": 100 * sum(abs(x - ds) > 4 for x in s) / len(s) if s else None,
            "کار ویندوز dwm (٪ هسته)": None if None in (d0, d1) else (d1 - d0) / dt * 100, "کار خود Lmonitor (٪ هسته)": None if None in (o0, o1) else (o1 - o0) / dt * 100, "GPU MHz": st.median(c[0] for c in cards) if cards else 0, "GPU ٪": st.median(c[1] for c in cards) if cards else 0, "GPU °C": st.median(c[2] for c in cards) if cards else 0}


UP = ("FPS", "1% Low", "GPU MHz")       # more is better


def page(m, name, notes):
    base, keys, rows = m[STATES[0]], list(m[STATES[0]]), []
    room = {"FPS": .5, "1% Low": 1.5, "فریم دیر در دقیقه": 3, "ناهمواری روی صفحه (٪)": 2, "کار ویندوز dwm (٪ هسته)": 1, "کار خود Lmonitor (٪ هسته)": .5, "GPU MHz": 60}; worse, lost = [], []
    for q in keys:
        a, b = m["1.45"][q], m["1.44"][q]; judged = q in room and None not in (a, b); lost += [q] if q in room and not judged else []; bad = judged and (b - a if q in UP else a - b) > room[q]; good = judged and (a - b if q in UP else b - a) > room[q]
        worse += [q] if bad else []; rows.append("<tr><td>%s</td>%s<td>%s</td></tr>" % (html.escape(q), "".join("<td dir=ltr>%s</td>" % ("—" if m[s][q] is None else "%.1f" % m[s][q]) for s in STATES), "1.45 بدتر ❌️" if bad else "1.45 بهتر ✅️" if good else "برابر" if judged else "اندازه گرفته نشد" if q in room else ""))
    head = "1.45 در هیچ عددی از 1.44 بدتر نیست ✅️" if not worse else "1.45 در این‌ها بدتر است ❌️: " + "، ".join(worse)
    head += " · اندازه گرفته نشد: " + "، ".join(lost) if lost else ""; f = os.path.join(OUT, "result.html"); open(f, "w", encoding="utf-8").write('<!doctype html><html lang=fa dir=rtl><meta charset=utf-8><title>Lmonitor</title><style>body{font:16px/1.8 "Segoe UI",Tahoma;background:#0f1116;color:#e8eaf0;max-width:900px;margin:30px auto;padding:0 20px}table{border-collapse:collapse;width:100%%}td,th{border-bottom:1px solid #2a2f3b;padding:8px;text-align:right}p{color:#a5abba}</style><h2>%s</h2><p>%s · وسط %d دور · هر تکه %d ثانیه · %s</p><table><tr><th></th>%s<th></th></tr>%s</table><p>%s</p>' % (
        head, html.escape(name), ROUNDS, SECS, time.strftime("%Y-%m-%d %H:%M"), "".join("<th>%s</th>" % s for s in STATES), "".join(rows), "<br>".join(map(html.escape, notes))))
    return f


def still():
    """A click in this console window must not hold the script (Windows' QuickEdit: the title says "Select" and every print waits)."""
    k.GetStdHandle.restype = ctypes.c_void_p; h, m = ctypes.c_void_p(k.GetStdHandle(-10)), ctypes.c_uint()
    if k.GetConsoleMode(h, ctypes.byref(m)):
        k.SetConsoleMode(h, (m.value & ~0x40) | 0x80)


def main():
    os.makedirs(OUT, exist_ok=True); log, notes = open(os.path.join(OUT, "log.txt"), "w", encoding="utf-8"), []

    def say(x, en):
        notes.append(x); print(time.strftime("%H:%M:%S"), en, flush=True); print(time.strftime("%H:%M:%S"), x, file=log, flush=True)
    if any(n in OURS for n, _ in tasks()):
        say("اول Lmonitor را از آیکون کنار ساعت ببند (خروج)، بعد دوباره اجرا کن.", "Lmonitor is open: close it first"); box(notes[-1]); return
    box("بعد از زدن OK به بازی برو، یک جا بایست و ماوس و کیبورد را رها کن.\n\nیک بوق: شروع شد.\nدو بوق، حدود 7 دقیقه بعد: تمام شد. نتیجه خودش باز می‌شود."); print("Waiting for a game in full screen that nobody touches ...", flush=True)
    game, since = 0, 0
    while True:                                                            # a program in front, over the whole screen, that keeps the card busy for 25 s, and nobody touches anything
        p, h = front(), u.GetForegroundWindow(); r = (ctypes.c_long * 4)(); u.GetWindowRect(ctypes.c_void_p(h), r); c = card(); big = r[2] - r[0] >= u.GetSystemMetrics(0) and r[3] - r[1] >= u.GetSystemMetrics(1)
        ok = big and (c is None or c[1] > 25) and (k.GetTickCount() - touched()) & 0xffffffff > 4000 and dict((q, n) for n, q in tasks()).get(p, "") not in ("explorer.exe", "")
        if not ok or p != game:
            game, since = p, time.time()
        if ok and time.time() - since > 25:
            break
        time.sleep(2)
    name = next(n for n, q in tasks() if q == game); say("بازی: " + name, "game: " + name); k.Beep(880, 250); res = {s: [] for s in STATES}
    for _ in range(ROUNDS):
        order = STATES[:]; random.shuffle(order)
        for s in order:
            for _again in range(4):
                if game not in {q for _, q in tasks()}:
                    say("بازی بسته شد؛ ناتمام ماند.", "the game was closed: not finished"); box(notes[-1]); return
                x = piece(s, game, say)
                if x:
                    res[s].append(x); print(time.strftime("%H:%M:%S"), "piece %d of %d done" % (sum(map(len, res.values())), ROUNDS * len(STATES)), flush=True); print(s, {a: None if b is None else round(b, 1) for a, b in x.items()}, file=log, flush=True); break
                while (k.GetTickCount() - touched()) & 0xffffffff < 5000 or front() != game:
                    time.sleep(1)
                    if game not in {q for _, q in tasks()}:
                        break
            else:
                say("چهار بار پشت سر هم یک تکه درست گرفته نشد؛ ناتمام ماند.", "a piece failed four times: not finished"); box(notes[-1]); return
    m = {s: {q: None if any(x[q] is None for x in v) else st.median(x[q] for x in v) for q in v[0]} for s, v in res.items()}; json.dump(dict(game=name, middle=m, every=res), open(os.path.join(OUT, "result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    f = page(m, name, notes[1:]); k.Beep(880, 200); k.Beep(1100, 300); os.startfile(f)


if __name__ == "__main__":
    try:
        u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)); k.SetThreadExecutionState(0x80000003); still(); main()
    except Exception:
        t = traceback.format_exc(); print(t); os.makedirs(OUT, exist_ok=True); open(os.path.join(OUT, "failed.txt"), "w", encoding="utf-8").write(t); box("آزمون ناتمام ماند: خطایی در خود آزمون پیش آمد. لازم نیست کاری بکنی، Claude متن خطا را در پوشه‌ی نتیجه دارد.")
    input("Enter = close this window")
