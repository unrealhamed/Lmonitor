"""Every page and look in Persian and English, light and dark, 1920 and 1280, compared pixel by pixel with the approved pictures.
   pictures.py freeze           a frozen copy of this PC's own Lmonitor data for the pictures (once; stays on this PC: _verify/ is not in git)
   pictures.py base ROOT        the approved pictures, made from ROOT's source (1.44.0's)
   pictures.py [quick]          the pictures of this source against them -> list of (name, passed, words, pictures)"""
import concurrent.futures as cf
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); V = os.path.join(ROOT, "_verify")
GOLD, BASE, NOW = (os.path.join(V, x) for x in ("profile", "base", "now"))
PASSES = ["%s-%s-%s" % (l, m, w) for l in ("fa", "en") for m in ("dark", "light") for w in ("1920", "1280")]
STEP, MOST = 30, 20               # a pixel counts when a colour differs by more than STEP of 255 from everything within a pixel of its place in the other picture (Qt draws a
#                                   text now and then half a pixel further: the same letter); a picture fails with more than MOST such pixels. What a text says, its place (1.5 px),
#                                   size and colour are compared apart and exactly: words(). sensitive() proves that both together see a changed digit.


def freeze(src):
    d = os.path.join(GOLD, "Lmonitor"); os.makedirs(d, exist_ok=True)
    for f in os.listdir(src):
        if os.path.isfile(os.path.join(src, f)) and not f.endswith((".log", ".tmp", ".bin")) and f not in ("hardware_layout.json", "core_back.json", "settings.bak.json"):
            shutil.copy2(os.path.join(src, f), d)
    p = os.path.join(d, "settings.json"); s = json.load(open(p, encoding="utf-8"))
    s.update(on=False, hud_on=False, motion="saver", intro="off", err_offer=False, language="fa", ui_mode="dark", ui_accent="blue", ui_scale=100, ov_preset="custom", onboard="done", game_profiles={})
    json.dump(s, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump({"t": float(int(time.time()))}, open(os.path.join(GOLD, "when.json"), "w")); windows_now()


def windows_now():
    """What Windows says about the power mode, the game settings and the startup programs, kept for the pictures: a power mode that is switched meanwhile is no change of a page."""
    sys.path.insert(0, ROOT); import lmonitor.engine as E
    from lmonitor.engine import coolingsmart
    P = E.PowerManager; plans = P.plans() or []
    json.dump({"plans": plans, "saver": {x["guid"]: P.saver_at(x["guid"]) for x in plans}, "settings": {k: E.GameSettings.read(k) for k in E.GameSettings.ITEMS}, "startup": E.StartupManager.list(), "mode": coolingsmart.power_mode()},
              open(os.path.join(GOLD, "windows.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def still_copy(root, to):
    """A copy of ROOT's source whose pages read a clock that stands still (QML's own clock cannot be replaced from outside)."""
    held = "%d" % (1000 * (json.load(open(os.path.join(GOLD, "when.json")))["t"] + 60))
    shutil.rmtree(to, ignore_errors=True)
    for d in ("lmonitor", "assets"):
        shutil.copytree(os.path.join(root, d), os.path.join(to, d), ignore=shutil.ignore_patterns("__pycache__"))
    for f in glob.glob(os.path.join(to, "lmonitor", "qt", "qml", "**", "*.qml"), recursive=True):
        s = open(f, encoding="utf-8", newline="").read(); n = s.replace("Date.now()", held).replace("new Date()", "new Date(%s)" % held)
        if n != s:
            open(f, "w", encoding="utf-8", newline="").write(n)
    f = os.path.join(to, "lmonitor", "engine", "appinfo.py"); s = open(f, encoding="utf-8", newline="").read(); open(f, "w", encoding="utf-8", newline="").write(re.sub(r'VERSION = "[^"]+"', 'VERSION = "1.44.0"', s, count=1))      # (the version number is no change of the look)
    return to


def shoot(root, out, window, only="", passes=PASSES, pcname="laptop_game"):
    """Four windows at a time, each two sizes. -> the logs"""
    shutil.rmtree(out, ignore_errors=True); os.makedirs(out); procs = []
    groups = {}
    for p in passes:
        groups.setdefault(p.rsplit("-", 1)[0], []).append(p)
    root = still_copy(root, os.path.join(V, "run", "src_" + os.path.basename(out)))
    ver = [ln for ln in open(os.path.join(root, "lmonitor", "engine", "appinfo.py"), encoding="utf-8") if ln.strip().startswith("VERSION")][0].split('"')[1]
    for name, ps in groups.items():
        prof = os.path.join(V, "run", os.path.basename(out) + "_" + name); shutil.rmtree(prof, ignore_errors=True); shutil.copytree(GOLD, prof)
        q = os.path.join(prof, "Lmonitor", "settings.json"); s = json.load(open(q, encoding="utf-8")); s.update(seen_version=ver, scan_ver=ver, intro_version=ver); json.dump(s, open(q, "w", encoding="utf-8"), ensure_ascii=False)
        procs.append(subprocess.Popen([sys.executable, os.path.join(HERE, "stage.py"), root, prof, out, pcname, "passes=" + ",".join(ps)] + (["only=" + only] if only else []) + (["window"] if window else []),
                                      creationflags=0x4000, env=dict(os.environ, PYTHONIOENCODING="utf-8")))
        time.sleep(1.5)
    for p in procs:
        try:
            if p.wait(420):
                open(os.path.join(out, "log_end_%d.txt" % p.pid), "w").write("FAILED: a window ended with %s" % hex(p.returncode & 0xffffffff))
        except subprocess.TimeoutExpired:
            p.kill()
    return {f: open(f, encoding="utf-8", errors="replace").read() for f in glob.glob(os.path.join(out, "log_*.txt"))}


def differs(a, b, to=None):
    """-> how many pixels differ (all of them: another size); to: a picture with the differences in red."""
    from PIL import Image, ImageChops, ImageFilter
    x, y = Image.open(a).convert("RGB"), Image.open(b).convert("RGB")
    if x.size != y.size:
        return x.width * x.height
    x, y0, y, m = x.filter(ImageFilter.BoxBlur(1)), y, y.filter(ImageFilter.BoxBlur(1)), None
    for one, two in ((x, y), (y, x)):                                         # outside of what the 3 x 3 neighbours of the other picture have, either way round
        for q in (ImageChops.subtract(one, two.filter(ImageFilter.MaxFilter(3))), ImageChops.subtract(two.filter(ImageFilter.MinFilter(3)), one)):
            r, g, bl = q.split(); q = ImageChops.lighter(ImageChops.lighter(r, g), bl); m = q if m is None else ImageChops.lighter(m, q)
    m = m.point(lambda v: 255 if v > STEP else 0)
    n = m.histogram()[255]
    if to and n:
        z = Image.blend(y0, Image.new("RGB", y.size, (20, 20, 20)), .6); z.paste((255, 40, 40), mask=m); z.save(to)
    return n


def check(quick=False, only=""):
    """Everything, compared; what differs is photographed a second time: a real change is there again, a letter drawn a part of a pixel further is not."""
    ps = ["fa-dark-1920", "en-light-1280"] if quick else PASSES
    logs = shoot(ROOT, NOW, True, only, ps); out = compare(); bad = [x[0] for x in out if not x[1]]
    if bad:
        again = NOW + "2"; more = shoot(ROOT, again, True, ",".join(sorted({b.split("_")[1] for b in bad})), sorted({b.split("_")[0] for b in bad}))
        for b in bad:
            if os.path.exists(os.path.join(again, b + ".png")):
                [shutil.copy2(os.path.join(again, b + e), os.path.join(NOW, b + e)) for e in (".png", ".json")]
        second = {x[0]: x for x in compare()}; out = [second.get(x[0], x) for x in out]; logs.update(more)
    want = [f for f in glob.glob(os.path.join(BASE, "*.png")) if os.path.basename(f).split("_")[0] in ps and not only]
    lost = [os.path.basename(f)[:-4] for f in want if not os.path.exists(os.path.join(NOW, os.path.basename(f)))]
    out.append(("every picture was taken", not lost, ", ".join(lost[:8]) or "%d pictures" % len(out), []))
    words = [ln for t in logs.values() for ln in t.splitlines()]
    wrong = [ln[:300] for ln in words if ln.startswith(("JS ERROR", "FAILED", "Traceback", "ERRORS")) or "ReferenceError" in ln or "TypeError" in ln or ln.startswith("page ") and not ln.endswith("status 1")]
    out.append(sensitive()); out.append(codes())
    out.append(("no page has an error", not wrong, "; ".join(wrong[:5]), []))
    cut = sorted({ln[4:200] for ln in words if ln.startswith("CUT") and "Microsoft.Windows." not in ln}); out.append(("no text is cut off", not cut, "; ".join(cut[:4]), []))
    return out


def approve(root):
    """The approved pictures; taken twice: what differs from run to run by itself would make the comparison worthless."""
    tmp = BASE + "_again"; new = BASE + "_new"
    for to in (new, tmp):
        for t in shoot(root, to, False).values():
            if "FAILED" in t or "JS ERROR" in t:
                print(t[-600:])
    shutil.rmtree(BASE, ignore_errors=True); os.rename(new, BASE)
    for n, ok, w, _ in compare(tmp, BASE):
        if not ok:
            print("NOT STEADY", n, w)
    shutil.rmtree(tmp, ignore_errors=True); print(len(glob.glob(os.path.join(BASE, "*.png"))), "pictures")


def sensitive():
    """The comparison itself, on a real picture: a digit, a small spot, a text that is gone, a thin line are seen; one text half a pixel further is not."""
    from PIL import Image
    src = os.path.join(BASE, "fa-dark-1920_classic.png"); im = Image.open(src).convert("RGB"); a = os.path.join(V, "s1.png"); t = json.load(open(src[:-4] + ".json", encoding="utf-8")); px = []
    json.dump(t, open(a[:-4] + ".json", "w", encoding="utf-8")); x = next(x for x in t if len(x[0]) > 5 and x[5] >= 13 and 200 < x[1] < 1800 and 200 < x[2] < 900); box = (int(x[1]) - 2, int(x[2]) - 2, int(x[1] + x[3]) + 3, int(x[2]) + x[5] * 2)
    spot, gone, line, half = (im.copy() for _ in range(4)); spot.paste((255, 190, 0), (1300, 300, 1308, 306)); gone.paste(im.getpixel(box[:2]), box); line.paste((90, 140, 255), (400, 600, 560, 602))
    piece = im.crop(box); half.paste(piece.transform(piece.size, Image.AFFINE, (1, 0, .5, 0, 1, 0), Image.BILINEAR), box)
    for z in (spot, gone, line, half):
        z.save(a); px.append(differs(src, a))
    k = next(x for x in t if any(c.isdigit() for c in x[0])); k[0] = re.sub(r"\d", lambda m: str((int(m[0]) + 1) % 10), k[0], count=1); json.dump(t, open(a[:-4] + ".json", "w", encoding="utf-8")); digit = len(words(src, a))
    return ("the comparison sees a digit, a small spot, a text that is gone, a thin line; not half a pixel", min(px[:3]) > MOST and digit == 2 and px[3] <= MOST, "pixels %s, digit %d, half a pixel %d, limit %d" % (px[:3], digit, px[3], MOST), [])


def words(a, b):
    """The texts of two pictures (stage.py writes them beside each): what is not there in the same place, size and colour."""
    a, b = (json.load(open(f[:-4] + ".json", encoding="utf-8")) for f in (a, b)); left, out = list(b), []
    for t in a:
        hit = next((o for o in left if o[0] == t[0] and abs(o[1] - t[1]) <= 1.5 and abs(o[2] - t[2]) <= 1.5 and abs(o[3] - t[3]) <= 2 and o[4:] == t[4:]), None)
        if hit is None:
            out.append("was: %s" % t)
        else:
            left.remove(hit)
    return out + ["now: %s" % o for o in left]


def codes(now=NOW):
    """The QR codes of the phone page, found in the picture square by square: whole, and not mirrored in Persian (they were until 2026-12-30)."""
    import io
    import numpy as np
    from PIL import Image
    sys.path.insert(0, ROOT)
    from lmonitor.engine.qr import Qr
    bad = []; fs = glob.glob(os.path.join(now, "*_phone_code.png"))
    for f in fs:
        a = np.asarray(Image.open(f).convert("L")) < 128
        for text, k, may in (("http://192.168.1.20:47600/#p=" + "9f3ac07be1d45826" * 4, 4, 0.03), ("http://192.168.1.20:47600/app", 2, 0)):        # (3 %: the logo in the middle)
            q = np.asarray(Image.open(io.BytesIO(Qr.png(text))).convert("L")) < 128; n = len(q); best = 1.0
            ys, xs = np.nonzero(a[:800]); on = [i for i in np.nonzero(q.any(0))[0]][0]; top = [i for i in np.nonzero(q.any(1))[0]][0]; m = 7 * k - 1
            for y, x in zip(ys, xs):          # the corner of a finder: seven squares of black to the right and down
                if x >= on * k and y >= top * k and a[y, x:x + m].all() and a[y:y + m, x].all() and not a[y - 1, x:x + m].any() and not a[y:y + m, x - 1].any():
                    g = a[y - top * k + k // 2:, x - on * k + k // 2:][::k, ::k][:n, :n]; best = min(best, (g != q).mean() if g.shape == q.shape else 1.0)
            if best > may:
                bad.append("%s %s: %.1f %% of the squares are wrong" % (os.path.basename(f)[:-4], text[-4:], 100 * best))
    return "the QR codes are whole and not mirrored", bool(fs) and not bad, "; ".join(bad) or "%d pictures" % len(fs), []


def compare(now=NOW, base=BASE):
    dd = os.path.join(V, "diff"); shutil.rmtree(dd, ignore_errors=True); os.makedirs(dd)

    def one(p):
        n = os.path.basename(p); q = os.path.join(base, n)
        if not os.path.exists(q):
            return n[:-4], False, "no approved picture", [p]
        to = os.path.join(dd, n); s = differs(q, p, to)
        w = words(q, p); bad = s > MOST or w
        return n[:-4], not bad, "%d pixels differ (at most %d), %d texts%s" % (s, MOST, len(w), ": " + "; ".join(w[:4]) if w else ""), [q, p, to] if bad and os.path.exists(to) else [q, p] if bad else []
    with cf.ThreadPoolExecutor(4) as ex:
        return list(ex.map(one, sorted(glob.glob(os.path.join(now, "*.png")))))


if __name__ == "__main__":
    a = sys.argv[1:]; os.makedirs(V, exist_ok=True)
    if a[:1] == ["freeze"]:
        if os.path.exists(GOLD):
            raise SystemExit("there is a frozen copy already")
        freeze(os.path.join(os.environ["APPDATA"], "Lmonitor"))
    elif a[:1] == ["base"]:
        approve(a[1])
    else:
        for n, ok, w, _ in check("quick" in a, next((x[5:] for x in a if x.startswith("only=")), "")):
            print("ok  " if ok else "FAIL", n, w)
