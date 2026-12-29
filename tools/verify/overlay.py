"""The overlay tells the truth: readings go in (LmonitorCore.exe /replay), what each picture says comes out (/texts), for every look; and what the recorder writes about a game.
   overlay.py numbers | records | screen     -> list of (name, passed, words, pictures).   screen: the bar really is on the display (it takes the screen for some seconds)"""
import ctypes
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); V = os.path.join(ROOT, "_verify"); CORE = os.path.join(ROOT, "native", "core", "LmonitorCore.exe")
KEYS = "c_use c_temp c_pow c_clk g_use g_temp g_hot g_pow g_clk vram vram_total ram fan1 fan2 ms".split()
A = dict(zip(KEYS, (41, 83, 58, 3570, 88, 71, 80, 112, 2310, 6.4, 8, 71, 4300, 4600, 12.5)))
B = dict(zip(KEYS, (12, 55, 17, 2400, 33, 47, 52, 31, 990, 2.2, 8, 44, 2100, 2300, 25)))
LOST = dict(B, g_use=None, g_temp=None, g_hot=None, g_pow=None, g_clk=None, vram=None)
STUCK = dict(A, ms=None)                                           # the game stands still: no new frame
PLAN = [("A", A, 7), ("B", B, 9), ("LOST", LOST, 6), ("STUCK", STUCK, 7)]
LOOKS = {"custom": dict(ov_preset="custom"), "minimal": dict(ov_preset="minimal"), "card": dict(ov_preset="card", ov_design="card"), "graph": dict(ov_preset="graph", on=False, hud_on=True)}


def rows(plan):
    return "".join((" ".join("-" if r.get(k) is None else "%.3f" % r[k] for k in KEYS) + "\n") * n for _, r, n in plan)


def start(name, sets, plan, secs, *more, quiet=True):
    d = os.path.join(V, "ov", name); shutil.rmtree(d, ignore_errors=True); os.makedirs(os.path.join(d, "Lmonitor"))
    s = json.load(open(os.path.join(V, "profile", "Lmonitor", "settings.json"), encoding="utf-8")); s.update(dict(on=True, hud_on=False, ov_design="bar", profiles_on=False, language="en"), **sets)
    json.dump(s, open(os.path.join(d, "Lmonitor", "settings.json"), "w", encoding="utf-8")); open(os.path.join(d, "rows.txt"), "w").write(rows(plan))
    return d, subprocess.Popen([CORE, "--startup", "/fake", "/data", d, "/name", "V" + name, "/window", "none --window", "/replay", os.path.join(d, "rows.txt"), "/texts", os.path.join(d, "texts.txt"), "/log", os.path.join(d, "log.txt"), "/for", str(secs)]
                               + (["/quiet"] if quiet else []) + list(more))


def expected(look, r):
    """What has to stand on the look for these readings."""
    n = lambda f, v: f % v if v is not None else None
    fps = round(1000 / r["ms"]) if r["ms"] else None
    w = {"custom": [n("%d%%", r["g_use"]), n("%d°C", r["g_temp"]), n("%dW", r["g_pow"]), n("%.1f/8GB", r["vram"]), n("%d°C", r["g_hot"]), "%d%%" % r["c_use"], "%d°C" % r["c_temp"], "%dW" % r["c_pow"], "%d%%" % r["ram"], "CPU %d · GPU %d rpm" % (r["fan1"], r["fan2"])],
         "card": [n("%d%%", r["g_use"]), n("%d°C", r["g_temp"]), "%d%%" % r["c_use"], "%d°C" % r["c_temp"], "%d%%" % r["ram"]],
         "graph": [n("%d", r["g_use"]), n("%d", r["g_temp"]), n("%d", r["g_pow"]), "%d" % r["c_use"], "%d" % r["c_temp"], "%d" % r["c_pow"], "%d" % r["fan1"], "%d" % r["fan2"]]}
    w["minimal"] = w["custom"]
    return [x for x in w[look] if x] + ([str(fps)] if fps else [])


def numbers():
    secs = sum(n for _, _, n in PLAN); run = {k: start(k, s, PLAN, secs) for k, s in LOOKS.items()}; out = []
    for look, (d, p) in run.items():
        try:
            p.wait(secs + 15)
        except subprocess.TimeoutExpired:
            p.kill()
        said = [(float(ln.split(" ", 1)[0]), ln.rstrip("\n").split("|")[1:]) for ln in open(os.path.join(d, "texts.txt"), encoding="utf-8")]
        at = lambda t: next((x for w, x in reversed(said) if w <= t), [])
        t0, bad = 0, []
        for name, r, n in PLAN:
            for t in [t0 + 2.4 + .5 * i for i in range(int((n - 2.6) * 2))]:          # 2.4 s after a change everything has to be new
                x = at(t); miss = [w for w in expected(look, r) if w not in x]
                if miss:
                    bad.append("%s, %.1f s: %s not in %s" % (name, t, miss, "|".join(x)))
                old = [w for w in expected(look, B) if r is LOST and w not in expected(look, LOST) and w in x]
                if old:
                    bad.append("%s, %.1f s: still says %s" % (name, t, old))
            if r is STUCK:
                i = {"card": lambda x: x[0], "graph": lambda x: x[2]}.get(look, lambda x: x[1])
                for t in (t0 + 2.4, t0 + 4, t0 + 6):
                    v = i(at(t)); v = float(v) if re.fullmatch(r"\d+", v) else 0
                    if v > 1000 / ((t - t0 - 1.6) * 1000) * 1.5 + 6:
                        bad.append("the game has stood still for %.1f s and it still says %d FPS" % (t - t0, v))
            t0 += n
        if look in ("custom", "minimal"):                                             # steady frames: no number may come and go
            b0 = PLAN[0][2] + 2.4; seen = {x[3] for w, x in said if b0 <= w <= PLAN[0][2] + PLAN[1][2]}
            if len(seen) > 1:
                bad.append("1%% Low goes to and fro at steady frames: %s" % sorted(seen))
        steps = [b[0] - a[0] for a, b in zip(said, said[1:]) if a[0] > 2]
        if look != "graph" and steps and min(steps) < .7 or steps and min(steps) < .45:
            bad.append("two pictures only %.2f s apart beside a game" % min(steps))
        out.append(("overlay says what the sensors say: " + look, not bad and len(said) > 5 and p.returncode == 0, "; ".join(bad[:4]) or "%d pictures, %d moments compared" % (len(said), sum(int((n - 2.6) * 2) for _, _, n in PLAN)), []))
    return out


def records():
    """A game of 80 s: 30 s busy, 12 s without a frame (a loading that stands), then calm. The session has to hold these readings and no FPS for the hole."""
    plan = [("A", A, 34), ("STUCK", STUCK, 12), ("B", B, 60)]; d, p = start("rec", dict(on=False), plan, 88); p.wait(110)
    sys.path.insert(0, ROOT); os.environ["APPDATA"] = d
    from lmonitor.engine import SessionStore
    st = SessionStore(os.path.join(d, "Lmonitor", "sessions.db")); ls = st.list()
    if len(ls) != 1:
        return [("a game is recorded", False, "%d sessions instead of 1" % len(ls), [])]
    x = ls[0]; c = st.samples(x["id"]); t = c["t"]; first = x["start"]; bad = []
    names = dict(c_temp="c_temp", c_pow="c_pow", c_clk="c_clk", g_use="g_use", g_temp="g_temp", g_hot="g_hot", g_pow="g_pow", g_clk="g_clk", vram="vram")
    kind = lambda i: A if c["c_temp"][i] == 83 else B
    turn = next((i for i in range(len(t)) if c["c_temp"][i] == 55), None)
    for i in range(len(t)):
        r = kind(i)
        if turn is None or abs(i - turn) <= 2:
            continue
        for k, q in names.items():
            if c[k][i] is None or abs(c[k][i] - r[q]) > .06:
                bad.append("%s row %d: %s, went in %s" % (k, i, c[k][i], r[q]))
        if c["fps"][i] is not None and i and not (turn - 9 <= i <= turn + 2) and abs(c["fps"][i] - 1000 / r["ms"]) > 1.5:
            bad.append("fps row %d: %.1f, went in %.1f" % (i, c["fps"][i], 1000 / r["ms"]))
    hole = sum(1 for i in range(max(0, turn - 7), turn) if c["fps"][i] is None) if turn else 0
    out = [("the session holds the readings that went in", not bad and turn is not None and len(t) > 30, "; ".join(bad[:4]) or "%d rows" % len(t), []),
           ("a game that stands still has no FPS in the session", hole >= 4, "%d of 6 rows empty" % hole, []),
           ("length of the session", 72 <= x["duration"] <= 84, "%.1f s of 88 (it begins after 6 s)" % x["duration"], [])]
    return out


def screen():
    """The bar's own picture (/shot) looked for on the display: LmonitorCore draws above a black full-screen window, the display is photographed."""
    from PIL import Image, ImageGrab
    u = ctypes.windll.user32; out = []; ctypes.windll.shcore.SetProcessDpiAwareness(2)
    import tkinter
    w = tkinter.Tk(); w.overrideredirect(True); w.configure(bg="#203040"); w.geometry("%dx%d+0+0" % (u.GetSystemMetrics(0), u.GetSystemMetrics(1))); w.attributes("-topmost", True); w.update()
    try:
        for look in LOOKS:
            shot = os.path.join(V, "ov", "shot_" + look); d, p = start("scr" + look, dict(LOOKS[look], ov_places={}, pos="tl", hud_pos="tl", motion="full"), [("A", A, 30)], 9, "/shot", shot, quiet=False); t = time.time()
            while time.time() - t < 6.5:
                w.update(); time.sleep(.05)
            im = ImageGrab.grab(); p.wait(15); png = os.path.join(V, "ov", "screen_%s.png" % look); f = shot + (".1" if look == "graph" else ".0")
            if not os.path.exists(f):
                out.append(("on the display: " + look, False, "no picture was sent", [])); continue
            raw = open(f, "rb").read(); W, H = struct.unpack("ii", raw[:8]); own = Image.frombuffer("RGBA", (W, H), raw[8:], "raw", "BGRA", 0, 1)
            back = Image.new("RGB", (W, H), (0x20, 0x30, 0x40)); r, g, b, a = own.split(); k = [255 - v for v in range(256)]
            from PIL import ImageChops
            rest = a.point(k); want = Image.merge("RGB", [ImageChops.add(ImageChops.multiply(bb, rest), c) for bb, c in zip(back.split(), (r, g, b))])
            box = ImageChops.difference(im.convert("RGB"), Image.new("RGB", im.size, (0x20, 0x30, 0x40))).convert("L").point(lambda v: 255 if v > 3 else 0).getbbox()
            best, where = 1.0, None
            if box:
                for y in range(max(0, box[1] - 14), box[1] + 15):
                    for x in range(max(0, box[0] - 14), box[0] + 15):
                        dif = ImageChops.difference(im.crop((x, y, x + W, y + H)).convert("RGB"), want).convert("L"); h = dif.histogram(); s = sum(h[24:]) / (W * H)
                        if s < best:
                            best, where = s, (x, y)
            if box: im.crop((max(0, box[0] - 20), max(0, box[1] - 20), box[2] + 20, box[3] + 20)).save(png)
            out.append(("on the display: " + look, best < .01, "%.2f %% of its pixels differ from what the core drew, at %s" % (100 * best, where), [png] if box else []))
    finally:
        w.destroy()
    return out


if __name__ == "__main__":
    for n, ok, words, pics in {"numbers": numbers, "records": records, "screen": screen}[sys.argv[1]]():
        print("ok  " if ok else "FAIL", n, "|", words)
