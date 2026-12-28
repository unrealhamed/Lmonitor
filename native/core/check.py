"""check.exe's answers against Lmonitor's own engine: FPS, 1% Low, the session's lows, warnings, packing.   python check.py"""
import json, os, subprocess, sys, zlib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", ".."))
from lmonitor.engine.fps import FpsMonitor
from lmonitor.engine.sessions import Alerts
os.makedirs(os.path.join(HERE, "data"), exist_ok=True)
d = json.loads(subprocess.run([os.path.join(HERE, "check.exe")], cwd=HERE, capture_output=True, text=True, check=True).stdout)
ms, bad = d["ms"], 0


def same(name, a, b, tol):
    global bad
    ok = abs(a - b) <= tol
    bad += not ok
    print("%-22s Lmonitor %10.3f   C++ %10.3f   %s" % (name, a, b, "same" if ok else "DIFFERENT"))


new, n, tot = ms[::-1], 0, 0.0
at = 0.0
for m in new:                                      # FpsMonitor._newest: the newest 0.25 s
    if at >= 250 and n:
        break
    n, tot, at = n + 1, tot + m, at + m
same("FPS", 1000 * n / tot, d["fps"], 0.1)
same("1% Low", FpsMonitor.low_now(new), d["low"], 0.1)
hist = [0] * 4001
for m in ms:
    hist[min(4000, int(m * 4))] += 1
lw = FpsMonitor.lows(hist, len(ms))
same("frames", len(ms), d["count"], 0)
same("session 1% Low", lw["low1"], d["low1"], 0.15)
same("session 0.1% Low", lw["low01"], d["low01"], 0.15)
keys = ["cpu_hot", "gpu_hot", "gpu_throttle", "cpu_jump", "gpu_jump", "vram_full", "ram_full", "disk_full", "fps_drop"]
al, told = Alerts(), []
for i, (ct, cu, gt, gu, vr, ram, fps, heat) in enumerate(d["in"]):
    for a in al.check({"c_temp": ct, "c_use": cu, "g_temp": gt, "g_use": gu, "g_mem": (vr, 8), "r_use": ram}, fps, now=1e6 + i, thermal=bool(heat)):
        told.append([i, keys.index(a["key"])])
print("warnings: Lmonitor", [(i, keys[k]) for i, k in told])
print("          C++     ", [(i, keys[k]) for i, k in d["told"]], "same" if told == d["told"] else "DIFFERENT")
bad += told != d["told"]
plain, packed = (open(os.path.join(HERE, "data", f), "rb").read() for f in ("plain.bin", "packed.bin"))
ok = zlib.decompress(packed) == plain
bad += not ok
print("packing: %d -> %d bytes, Python's own %d: %s" % (len(plain), len(packed), len(zlib.compress(plain)), "same content" if ok else "BROKEN"))
sys.exit(bool(bad))
