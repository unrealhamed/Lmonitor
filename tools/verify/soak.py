"""Hours with the overlay and the recording on (LmonitorCore.exe, readings played back, the picture made but not shown, so the PC stays free): memory, handles and threads may not grow, nothing may crash.
   soak.py [MINUTES=120]"""
import ctypes
import json
import os
import sqlite3
import statistics as st
import subprocess
import sys
import time

import psutil

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import overlay                                                                # noqa: E402
MB, HANDLES = 1.0, 8               # growth from the second quarter to the last one: more than this is a leak


def run(minutes=120, say=print):
    out = []; tr = json.load(open(os.path.join(overlay.V, "trace.json"), encoding="utf-8")); secs = int(minutes * 60); row = []
    for i in range(secs + 60):
        r = dict(tr[i % len(tr)]); r["ms"] = None if i % 900 > 880 else 16.7 if i % 60 < 50 else 22.0      # now and then a loading that stands
        row.append(("x", r, 1))
    looks = {"bar": dict(ov_preset="custom"), "dashboard + graph": dict(ov_preset="card", ov_design="card", hud_on=True)}; run_ = {}
    for i, (k, s) in enumerate(looks.items()):
        d, p = overlay.start("soak%d" % i, s, row, secs); run_[k] = (d, p, psutil.Process(p.pid), [])
    t0 = time.time(); g = ctypes.windll.user32.GetGuiResources; op = ctypes.windll.kernel32.OpenProcess
    while time.time() - t0 < secs - 5:
        time.sleep(max(1, min(20, secs / 60)))
        for k, (d, p, q, s) in run_.items():
            try:
                h = op(0x400, False, p.pid); c = q.cpu_times(); s.append((time.time() - t0, q.memory_info().private / 1048576, q.num_handles(), q.num_threads(), g(h, 0) + g(h, 1), c.user + c.system)); ctypes.windll.kernel32.CloseHandle(h)
            except psutil.Error:
                pass
    for k, (d, p, q, s) in run_.items():
        p.wait(40); n = len(s); a, b = s[n // 4:n // 2], s[3 * n // 4:]; m = lambda x, i: st.median(v[i] for v in x)
        grow = [m(b, i) - m(a, i) for i in range(1, 5)]; cpu = (s[-1][5] - s[0][5]) / (s[-1][0] - s[0][0]) * 100
        out.append(("%d min, %s: no growth" % (minutes, k), grow[0] <= MB and grow[1] <= HANDLES and grow[2] <= 1 and grow[3] <= 4, "memory %.1f MB (%+.2f), handles %d (%+d), threads %d, drawing objects %d, %.2f %% of a core" % (m(b, 1), grow[0], m(b, 2), grow[1], m(b, 3), m(b, 4), cpu), []))
        L = os.path.join(d, "Lmonitor"); bad = [f for f in ("error.log", "core_crashes.txt") if os.path.exists(os.path.join(L, f))]
        out.append(("%d min, %s: it ran to the end, logs clean" % (minutes, k), p.returncode == 0 and not bad, "code %s %s" % (p.returncode, bad), []))
        if minutes >= 2:
            c = sqlite3.connect(os.path.join(L, "sessions.db")); x = c.execute("select count(*), sum(duration) from sessions").fetchone(); c.close()
            out.append(("%d min, %s: the game was recorded whole" % (minutes, k), x[0] == 1 and x[1] > secs - 25, "%s session(s), %.0f of %d s" % (x[0], x[1] or 0, secs), []))
        json.dump(s, open(os.path.join(overlay.V, "soak_%s.json" % k.split()[0]), "w"))
    return out


if __name__ == "__main__":
    for n, ok, words, _ in run(float(sys.argv[1]) if len(sys.argv) > 1 else 120):
        print("ok  " if ok else "FAIL", n, "|", words)
