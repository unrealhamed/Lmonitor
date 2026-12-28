"""The fair test: Lmonitor (Python) and the C++ program beside the same game at the same time.

  python compare.py watch     waits until both run, then every second: private memory and processor time of both (Lmonitor with its helper
                              PresentMon), until one of them is closed (or 2 hours)
  python compare.py report    after the game: the cost while both recorded it, and whether the numbers of both sessions are the same

Only reads. Pass marks, set before the test: private memory at most a quarter, processor at most half, the same numbers.
Leave the first 30 s out: both are still starting then."""
import json
import os
import sqlite3
import sys
import time
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, ROOT)
OUT = os.path.join(HERE, "data", "watch.json")
MEM, CPU = 0.25, 0.5
# column: (name, the difference of the averages that still counts as the same number)
SAME = {"fps": ("FPS", 1.0), "c_use": ("CPU %", 2.0), "c_temp": ("CPU °C", 2.0), "c_pow": ("CPU W", 2.0), "c_clk": ("CPU MHz", 150.0), "g_use": ("GPU %", 2.0), "g_temp": ("GPU °C", 1.0),
        "g_hot": ("GPU hot °C", 1.0), "g_pow": ("GPU W", 3.0), "g_clk": ("GPU MHz", 30.0), "vram": ("VRAM GB", 0.1), "ram": ("RAM %", 1.0), "core": ("busiest core %", 6.0), "ft_med": ("frame time ms", 0.3)}


def group(name):
    """The processes of one of the two. Lmonitor starts PresentMon itself: its cost belongs to it."""
    import psutil
    out = []
    for p in psutil.process_iter(["name"]):
        if (p.info["name"] or "").lower() == name:
            out.append(p)
            if name == "lmonitor.exe":
                try:
                    out += [c for c in p.children(recursive=True) if (c.name() or "").lower() != name]
                except psutil.Error:
                    pass
    return out


def watch(hours=2.0):
    import psutil
    names = {"python": "lmonitor.exe", "cpp": "lmonitorbarsample.exe"}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    print("Waiting for both programs ...")
    while not all(group(n) for n in names.values()):
        time.sleep(1)
    print("Both run. Play now; this window may stay open. It ends by itself when one of them is closed.")
    rows, prev, end, ps, looked = [], {}, time.time() + hours * 3600, {}, 0
    while time.time() < end:
        row = {"t": time.time()}
        if row["t"] - looked >= 5:                  # a helper that was started in the meantime
            ps, looked = {k: group(n) for k, n in names.items()}, row["t"]
            if not all(ps.values()):
                break
        for k in names:
            mem = cpu = 0.0
            for p in ps[k]:
                try:
                    mem += p.memory_info().private / 2 ** 20
                    c = sum(p.cpu_times()[:2])
                except psutil.Error:
                    continue
                if p.pid in prev:
                    cpu += max(0.0, c - prev[p.pid][0]) / (row["t"] - prev[p.pid][1]) * 100
                prev[p.pid] = (c, row["t"])
            row[k] = [mem, cpu, len(ps[k])]
        rows.append(row)
        if len(rows) % 10 == 0:                     # kept all the time: closing this window loses nothing
            with open(OUT + ".tmp", "w") as f:
                json.dump(rows, f)
            os.replace(OUT + ".tmp", OUT)
        time.sleep(max(0.05, 1 - (time.time() - row["t"])))


def result(rows, lo, hi):
    rows = [r for r in rows if lo <= r["t"] <= hi and r["t"] - rows[0]["t"] >= 30 and r["python"][2] and r["cpp"][2]]
    if len(rows) < 60:
        return print("cost: under a minute with both running beside the game - too short")
    avg = lambda k, i: sum(r[k][i] for r in rows) / len(rows)
    top = lambda k: max(r[k][0] for r in rows)
    print("%d s beside the game with both running" % len(rows))
    for k in ("python", "cpp"):
        print("%-7s private %.0f MB (most %.0f), processor %.2f %% of one core" % (k, avg(k, 0), top(k), avg(k, 1)))
    m, c = avg("cpp", 0) / avg("python", 0), avg("cpp", 1) / max(1e-9, avg("python", 1))
    print("memory %.0f %% of Lmonitor's: %s | processor %.0f %%: %s" % (m * 100, "PASS" if m <= MEM else "FAIL", c * 100, "PASS" if c <= CPU else "FAIL"))


def last(path, samples_of=None):
    con = sqlite3.connect("file:%s?mode=ro" % path.replace("\\", "/"), uri=True)
    try:
        s, b = con.execute("SELECT summary, samples FROM sessions ORDER BY start DESC LIMIT 1").fetchone()
    finally:
        con.close()
    return json.loads(s), json.loads(zlib.decompress(b))


def analyzed(summary, c):
    """Lmonitor's own analysis over the C++ program's readings: does it understand them?"""
    from lmonitor.engine.sessions import SessionAnalyzer, SessionSmart
    meta = {k: summary.get(k) for k in ("game", "start", "end", "apps", "scans", "cpu_name", "gpu_name")}
    s = SessionAnalyzer.summarize(c, meta, {"count": summary["frames"], "total_ms": summary["total_ms"], "low1": summary["low1"], "low01": summary["low01"]})
    return s, SessionSmart.analyze(c, None, None)


def report(cpp=None, app=None):
    a = last(app or os.path.join(os.environ["APPDATA"], "Lmonitor", "sessions.db"))
    b = last(cpp or os.path.join(HERE, "data", "sessions.db"))
    print("Lmonitor: %s %d samples | C++: %s %d samples" % (a[0]["game"], len(a[1]["t"]), b[0]["game"], len(b[1]["t"])))
    lo, hi = max(a[1]["t"][0], b[1]["t"][0]), min(a[1]["t"][-1], b[1]["t"][-1])
    if hi - lo < 60:
        return print("the two sessions share less than a minute: nothing to compare")
    if os.path.exists(OUT):
        result(json.load(open(OUT)), lo, hi)
    ok = True
    for k, (name, tol) in SAME.items():
        m = []
        for s in (a, b):
            v = [x for t, x in zip(s[1]["t"], s[1].get(k) or []) if x is not None and lo <= t <= hi]
            m.append(sum(v) / len(v) if v else None)
        if None in m:
            verdict = "both without" if m == [None, None] else "MISSING"
        else:
            verdict = "same" if abs(m[0] - m[1]) <= tol else "DIFFERENT"
        ok = ok and verdict in ("same", "both without")
        print("%-16s %10s %10s   %s" % (name, *("--" if x is None else "%.1f" % x for x in m), verdict))
    for k in ("avg_fps", "low1", "low01"):
        print("%-16s %10s %10s   (whole session)" % (k, *("--" if s[0].get(k) is None else "%.1f" % s[0][k] for s in (a, b))))
    s, smart = analyzed(*b)
    print("Lmonitor's analysis of the C++ session: %d findings, %d drops, limits %s" % (len(s["findings"]), len(s["drops"]), "read" if smart else "too short"))
    print("numbers:", "PASS" if ok else "FAIL")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "watch":
        watch()
    elif cmd == "report":
        report(*sys.argv[2:4])
    else:
        print(__doc__)
