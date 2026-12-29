"""The core's own log of a real game (start_test.bat): frames that came late, second by second, with the overlay on the screen and without it, and in
the seconds after it came or went.   python f9_report.py [log]"""
import re, statistics as st, sys, time
P = re.compile(r"late (\d+) of (\d+) slowest ([\d.]+) ([\d.]+) fps (\S+) low (\S+) g_use (\S+).*\| bar (\d) hud (\d) look (\d).* game (\S+) private")
R = []
for ln in open(sys.argv[1] if len(sys.argv) > 1 else "data/try/core.log", encoding="utf-8", errors="replace"):
    m = P.search(ln)
    if m and m[11] != "-" and int(m[2]) >= 5:
        R.append((float(m[4]), int(m[1]), int(m[2]), float(m[3]), float(m[7]) if m[7] != "nan" else 0, int(m[8]) > 0 or int(m[9]) > 0, m[10]))
if not R:
    sys.exit("no game in this log")
clock = lambda t: time.strftime("%H:%M:%S", time.localtime(t))
print("%s - %s, %d seconds of a game" % (clock(R[0][0]), clock(R[-1][0]), len(R)))
turn = [i for i in range(1, len(R)) if R[i][5] != R[i - 1][5]]
near = {i + k for i in turn for k in range(0, 4)}


def say(name, rows):
    if rows:
        print("%-34s %4d s  FPS %.1f  late frames a minute %.1f  seconds with a stutter %.0f %%  slowest %.0f ms  GPU %.0f %%" % (name, len(rows), sum(r[2] for r in rows) / (sum(1 for _ in rows)), sum(r[1] for r in rows) / len(rows) * 60,
              100 * sum(r[1] > 0 for r in rows) / len(rows), max(r[3] for r in rows), st.mean(r[4] for r in rows)))


say("overlay on", [r for i, r in enumerate(R) if r[5] and i not in near])
say("overlay off", [r for i, r in enumerate(R) if not r[5] and i not in near])
say("the 4 s after it came", [R[i + k] for i in turn if R[i][5] for k in range(4) if i + k < len(R)])
say("the 4 s after it went", [R[i + k] for i in turn if not R[i][5] for k in range(4) if i + k < len(R)])
for i in turn:
    print(clock(R[i][0]), "on " if R[i][5] else "off", "late frames, 3 s before | 6 s after:", [r[1] for r in R[max(0, i - 3):i]], "|", [r[1] for r in R[i:i + 6]], "slowest", round(max(r[3] for r in R[i:i + 6])))
