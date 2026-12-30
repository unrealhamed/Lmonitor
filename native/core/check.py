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
keys = ["cpu_hot", "gpu_hot", "gpu_throttle", "cpu_jump", "gpu_jump", "vram_full", "ram_full", "disk_full", "batt_worn", "fps_drop"]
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

waited, late, stuck, unasked, silent, gap1, n1, gap2, n2 = (int(x) for x in subprocess.run([os.path.join(HERE, "check.exe"), "wait"], cwd=HERE, capture_output=True, text=True, check=True).stdout.split())
ok = 59 <= waited <= 61 and stuck < 15 and 59 <= unasked <= 61
bad += not ok
print("an old picture: this program waited %d FPS, the game is stuck %d FPS, nobody asked %d FPS: %s" % (waited, stuck, unasked, "right" if ok else "WRONG"))
ok = 59 <= late <= 61 and silent < 15
bad += not ok
print("Windows' word comes late: %d FPS, no word for seconds %d FPS: %s" % (late, silent, "right" if ok else "WRONG"))

ok = gap1 <= 20 and 236 <= n1 <= 240 and gap2 <= 250 and 222 <= n2 <= 240
bad += not ok
print("two ways to a picture: a stray call leaves %d ms uncounted (%d of 239 frames), a way that stops %d ms (%d): %s" % (gap1, n1, gap2, n2, "right" if ok else "WRONG"))

# the overlay's key and the key of the next look, on 400 made-up settings: the same file afterwards?
import copy, random, tempfile
from lmonitor.engine import Metrics, OverlayPresets as O, Settings
rnd = random.Random(5)
for how, game in (("flip", "-"), ("next", "-"), ("next", "Game.exe")):
    lines, want = [], []
    for _ in range(400):
        s = copy.deepcopy(Settings.DEFAULTS)
        pick = lambda: {k: rnd.random() < .5 for k in Metrics.KEYS}
        place = lambda: dict(pos=rnd.choice(["tl", "br", "left"]), x=None, y=None, ov_side="", monitor="primary") if rnd.random() < .5 else dict(pos="custom", x=rnd.randrange(900), y=5, ov_side="right", monitor="B1")
        s.update(on=rnd.random() < .6, hud_on=rnd.random() < .4, ov_design=rnd.choice(["bar", "card"]), ov_preset=rnd.choice(["", "minimal", "custom", "card", "graph"]), ov_last=rnd.choice([[], ["on"], ["hud_on"], ["on", "hud_on"]]),
                 show=O.simple_show() if rnd.random() < .5 else pick(), ov_custom=pick() if rnd.random() < .6 else {}, ov_places={k: place() for k in ("minimal", "custom", "card") if rnd.random() < .5}, **place())
        own = {k: s[k] for k in ("on", "hud_on", "ov_preset", "show", "ov_design")} if rnd.random() < .5 else None
        if game != "-" and own:
            s["game_profiles"] = {"game.exe": own, "x.exe": {"on": True}}
            s.update(on=not s["on"], show=pick(), ov_preset="custom")
        lines.append(json.dumps(s))
        eff = dict(s, **(own or {})) if game != "-" else s
        if how == "flip":
            out = O.switch(eff, not O.is_on(eff))
        else:
            out = O.switch(eff, True) if not O.is_on(eff) else O.values(O.after(eff), eff)
        w = copy.deepcopy(s)
        (w if game == "-" else w["game_profiles"].setdefault("game.exe", {})).update(out)
        want.append(w)
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    got = [json.loads(x) for x in subprocess.run([os.path.join(HERE, "check.exe"), how, f.name, game], capture_output=True, text=True, check=True).stdout.splitlines() if x.strip()]
    os.remove(f.name)
    wrong = [i for i in range(400) if i >= len(got) or got[i] != want[i]]
    bad += bool(wrong)
    print("key %-4s %-8s: %d of 400 the same" % (how, game, 400 - len(wrong)))
    for i in wrong[:2]:
        print("  ", {k: (want[i][k], got[i].get(k)) for k in want[i] if got[i].get(k) != want[i][k]})
sys.exit(bool(bad))
