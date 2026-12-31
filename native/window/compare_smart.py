"""smart.h, report.h and gameopts.h against sessions.py and gameoptions.py (see same.py).   python native/window/compare_smart.py TEST_SMART.exe [sessions.db]
    The recorded games of this PC (a copy, only read) and made-up ones."""
import copy
import json
import os
import random
import shutil
import sys
import tempfile
import zlib

from same import Same, plain
from lmonitor.engine import sessions as S
from lmonitor.engine.gameoptions import GameOptions as O
from lmonitor.engine.coresessions import CoreSessions

A, Q, R, I, C, W = S.SessionAnalyzer, S.SessionSmart, S.SessionReport, S.Insights, S.CoolingTrend, S.SessionView


def real(path):
    import sqlite3
    d = tempfile.mkdtemp()
    p = os.path.join(d, "s.db")
    shutil.copy(path, p)
    con = sqlite3.connect(p)
    rows = con.execute("SELECT id, game, start, duration, summary, samples FROM sessions ORDER BY start").fetchall()
    con.close()
    return [(json.loads(r[4]), json.loads(zlib.decompress(r[5])) if r[5] else None) for r in rows]


def made(r):
    """The readings of a game nobody played."""
    n, t, c = r.choice([0, 1, 2, 5, 20, 60, 150, 400]), 1.79e9 + r.random() * 1e6, {k: [] for k in S.SessionRecorder.KEYS}
    base, cap, gone, full = r.uniform(25, 160), r.choice([None, 60, 60.0, 120, 144, 72]), {k for k in c if r.random() < .06}, r.choice([8.0, 12.0])
    mode, left = "play", 0
    g_use, c_use, core, temp = r.uniform(30, 99), r.uniform(10, 80), r.uniform(40, 99), r.uniform(50, 85)
    for i in range(n):
        if left <= 0:
            mode, left = r.choice(["play"] * 6 + ["pause", "away", "load", "menu", "drop", "hot", "power", "bg", "batt", "still"]), r.randrange(1, 40)
        left -= 1
        t += r.choice([2, 2, 2, 2.01, 1.98, 2.5, 30 if r.random() < .02 else 2])
        f = min(base * r.uniform(.93, 1.1), cap * r.uniform(.99, 1.01) if cap else 1e9)
        q = {"fps": f, "c_use": c_use + r.uniform(-4, 4), "c_temp": temp + r.uniform(-3, 9), "c_clk": 4000 + r.uniform(-90, 90), "c_pow": r.uniform(30, 90), "g_use": min(100, g_use + r.uniform(-3, 3)), "g_temp": temp, "g_clk": 1900 + r.uniform(-50, 50),
             "g_pow": r.uniform(60, 130), "vram": r.uniform(.6, 1) * full, "vram_total": full, "ram": r.uniform(50, 91), "avail": r.uniform(1.2, 9), "g_plim": r.random() < .1, "g_therm": False, "core": core + r.uniform(-3, 3), "fg": True, "ac": True, "io": r.uniform(0, 30),
             "ft_med": 1000 / f, "hitch": 1 if r.random() < .03 else 0, "frames": int(2 * f), "sync": r.choice([0.0, 0.0, 1.0]) if cap == 60 else 0.0, "bg": None, "rfps": None, "gen": 0.0, "lat": r.choice([None, 20.0]), "jit": r.uniform(.003, .05), "g_hot": temp + 10}
        if mode == "away":
            q.update(fg=False, fps=r.choice([None, 20.0]))
        elif mode == "still":
            q.update(fps=None, io=r.choice([0, 50]))
        elif mode == "load":
            q.update(fps=r.choice([2.0, f * .4]), io=80)
        elif mode == "menu":
            q.update(fps=f * 2.6, g_use=30)
        elif mode == "pause":
            q.update(fps=f * .5 * r.uniform(.98, 1.02), g_use=min(20, g_use * .3))
        elif mode == "drop":
            q.update(fps=f * r.uniform(.3, .74), g_use=r.choice([60, 99, 85]), core=r.choice([99.0, 92.0, 60.0]), io=r.choice([10, 60]))
        elif mode == "hot":
            q.update(g_temp=86, g_therm=r.random() < .7, g_clk=1500, fps=f * .7, c_temp=r.choice([93, 80]), c_clk=r.choice([2600, 4000]))
        elif mode == "power":
            q.update(g_plim=True, fps=f * .8)
        elif mode == "bg":
            q.update(bg=[r.choice(["chrome.exe", "MsMpEng.exe", "OneDrive.exe", "svchost.exe"]), r.uniform(5, 40), r.uniform(0, 70)], fps=f * r.choice([1, .6]))
        elif mode == "batt":
            q.update(ac=False, fps=f * .7)
        if r.random() < .3 and base > 90:
            q.update(rfps=q["fps"] and q["fps"] / 2, gen=.5)
        for k in c:
            v = None if k in gone or r.random() < .01 else q.get(k)
            c[k].append(t if k == "t" else round(v, r.choice([1, 2, 6])) if isinstance(v, float) else v)
    return c


def numbers(r, c, s=None, live=False, game=None):
    t = c["t"] or [1.79e9]
    fr = r.choice([900, 5000, 80000])
    meta = {"game": game or r.choice(["GoW.exe", "Witcher3.exe"]), "start": t[0] - 2, "end": t[-1], "c_approx": r.random() < .3, "apps": {"chrome.exe": [r.uniform(0, 900), r.uniform(0, 5e10), r.uniform(0, 900)], "a.exe": [r.uniform(0, 900), 3e9, 0], "b.exe": [9.0, 1e6, r.uniform(0, 3000)]}, "scans": r.randrange(1, 40),
            "cpu_name": "12th gen intel core i7", "gpu_name": r.choice(["nvidia geforce rtx 4070 laptop gpu", "amd radeon rx 6600"]), "plan": r.choice(["Balanced", "High performance", ""]), "driver": r.choice(["560.1", "561.2"]), "windows": r.choice(["26100.1", "26100.2"])}
    frames = {"count": fr, "total_ms": fr * 10.3, "low1": r.choice([55.3, None]), "low01": r.choice([33.0, None])}
    return meta, frames


def finish(r, c, prev):
    meta, frames = numbers(r, c)
    s = A.summarize(c, copy.deepcopy(meta), frames)
    st = []
    sm = Q.analyze(c, Q.learn(prev), r.choice([60, 144, 165, None]), r.random() < .3, [], st)
    if sm.get("play_fps"):
        sm.update(play_avg=round(sm["play_fps"] * .98, 1), play_low1=r.choice([None, round(sm["play_fps"] * r.uniform(.5, .9), 1)]), play_low01=None)
    s.update(smart=sm, live=False, overlay=r.choice([True, False, None]), mode=r.choice(["saver", "balanced", "best", None]), exe_ver=r.choice(["1.0", "1.1"]), exe_size=r.choice([5, 6]), benchmark=r.random() < .15)
    if r.random() < .3:
        s["paused"] = r.randrange(1, 60)
    if r.random() < .8:
        s["opts"] = opts(r)
    return s, meta, frames


def opts(r):
    o = {"res": r.choice(["1920×1080", "2560×1440"]), "ups": r.choice(["DLSS", "FSR", "off", "?x"]), "ups_q": r.choice(["quality", "balanced", "native", None]), "fg": r.choice(["on", "off", "?1"]), "cap": r.choice(["off", 60, 120]), "vsync": r.choice(["on", "off"]),
         "preset": r.choice(["ultra", "high", "custom", "low"]), "rt": r.choice(["on", "off"]), "texture": r.choice(["low", "high"]), "shadow": r.choice(["low", "ultra", "?3"]), "can": ["DLSS", "DLSS FG"], "has": ["FSR", "FSR FG"]}
    o = {k: v for k, v in o.items() if v is not None and r.random() < .7}
    if o.get("ups") in (None, "off", "?x"):
        o.pop("ups_q", None)            # (as understand() leaves it)
    return o


def main():
    r, s = random.Random(11), Same()
    db = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.environ.get("APPDATA", ""), "Lmonitor", "sessions.db")
    have = real(db) if os.path.isfile(db) else []
    sums = [x for x, _ in have]
    laptop = lambda on, hdd=True: (setattr(Q, "LAPTOP", on), setattr(Q, "HDD", hdd))
    laptop(False)

    def readings(c, normal, hz, rtss, joints):
        st = []
        o = Q.analyze(copy.deepcopy(c), normal, hz, rtss, joints, st)
        s.add("analyze", [c, normal, hz, rtss, joints], [o, [x or "" for x in st]])
        t0 = (c["t"] or [0])[0]
        marks = [round(r.uniform(0, max(1, (c["t"] or [1])[-1] - t0)), 1) for _ in range(3)]
        s.add("moments", [c, marks, hz, joints], Q.moments(copy.deepcopy(c), marks, hz, joints))
    for sm, c in have:
        if c and c.get("t"):
            c = CoreSessions.clean(c)
            old = sm.get("smart") or {}
            readings(c, old.get("normal"), old.get("hz"), r.random() < .3, [c["t"][0] + g["at"] for g in sm.get("gaps") or []])
            meta, fr = numbers(r, c)
            s.add("sum", [c, meta, fr], A.summarize(copy.deepcopy(c), copy.deepcopy(meta), fr))
    fake = []
    for i in range(260):
        c = made(r)
        one = lambda: r.choice([None, {"fps": round(r.uniform(40, 150), 1), "ft": 9.1, "n": 3, "free": r.choice([None, 80.0]), "g": r.choice([None, 90.0])}])
        readings(c, one(), r.choice([None, 60, 120, 144, 165]), r.random() < .4, [c["t"][len(c["t"]) // 2]] if c["t"] and r.random() < .3 else [])
        if len(c["t"]) > 1:
            x, meta, fr = finish(r, c, fake[-6:])
            x["start"] = 1.79e9 + i * 86400 * .4
            fake.append(x)
            s.add("sum", [c, meta, fr], A.summarize(copy.deepcopy(c), copy.deepcopy(meta), fr))
    every = [x for x in sums if not x.get("raw")] + fake
    for x in every:
        n = R.noticed(copy.deepcopy(x))
        s.add("view", x, [W.findings(x), W.measures(x, True), n, R.verdict(x, n), R.what_if(x), R.throttle_line(x), R.heat(x), C.point(x), O.rows(x.get("opts"))])
        q = x.get("smart") if isinstance(x.get("smart"), dict) else None
        if q:
            on, hdd = r.random() < .5, r.random() < .5
            laptop(on, hdd)
            d, real_ = x.get("duration"), Q.real_secs(x)
            t = Q.today(copy.deepcopy(q), d, real_)
            tp = Q.tips(copy.deepcopy(t))
            s.add("today", [q, d, real_, on, hdd], [t, tp, Q.level(t, d), Q.drop_sum(t, d), R.drop_groups(t["drops"], tp)])
            free = [{"fps": r.choice([None, round(r.uniform(40, 200), 1)]), "capped": r.random() < .3, "full": r.random() < .5, "secs": r.choice([100, 400, 900]), "g_temp": r.uniform(50, 90), "c_temp": r.uniform(50, 90), "g_pow": r.uniform(50, 130), "when": ["1 Jan", "x"]} for _ in range(r.randrange(0, 7))]
            j = Q.judge(copy.deepcopy(t), x, copy.deepcopy(free))
            s.add("judge", [t, x, free, on], [j, Q.tips(copy.deepcopy(j))])
            laptop(False)
    for _ in range(300):
        pool = r.choice([sums or every, fake, every])
        a, b = r.choice(pool), r.choice(pool)
        if r.random() < .6:
            b = dict(b, game=a["game"], gpu_name=a.get("gpu_name"))
        ch = [{"t": r.uniform(min(a["start"], b["start"]), max(a["start"], b["start"]) + 1), "status": r.choice(["applied", "reverted", "failed"]), "title": r.choice(["Some change", "", "Other change"])} for _ in range(r.randrange(0, 12))]
        s.add("pair", [a, b, ch], [R.since_last(a, b), R.kin(a, b), R.alike(a, b), R.alike(a, b, False), R.compare(copy.deepcopy(a), copy.deepcopy(b), ch)])
        more = [dict(r.choice(pool), game=a["game"], benchmark=a.get("benchmark")) for _ in range(r.randrange(1, 6))]
        s.add("many", [a, more], R.compare_many(a, more))
        s.add("trend", [a, more], [R.trend(a, more), R.versus(a, more, more), R.hotter(a, more)])
        others = [[i, x] for i, x in enumerate(more)]
        s.add("suggest", [a, others], R.suggest(a, others))
        k = r.randrange(0, 12)
        some = sorted([x for x in (dict(r.choice(pool), game=r.choice(["a.exe", "b.exe"])) for _ in range(k))], key=lambda x: x["start"])
        now = (some[-1]["start"] if some else 1.79e9) + r.uniform(0, 5) * 86400
        chg = [{"key": r.choice(["driver", "windows", "cpu"]), "label": "Graphics driver", "before": "1", "after": r.choice(["2", 3]), "t": now - r.uniform(0, 20) * 86400} for _ in range(r.randrange(0, 3))]
        al = [{"title": "GPU is hot", "t": now - r.uniform(0, 2) * 86400} for _ in range(r.randrange(0, 2))]
        iss = [{"id": r.choice(["ev_kernel41", "x"]), "sev": "warn", "title": "PC stopped", "evidence": ["3 times"]}]
        s.add("insights", [some, chg, al, iss, now], I.build(copy.deepcopy(some), chg, al, iss, now))
        s.add("learn", some, Q.learn(some))
    for k in range(40):
        lot = []
        for i in range(r.randrange(1, 40)):
            t = 1.79e9 + r.uniform(0, 30) * 86400
            hot = r.choice([0, 8]) if t > 1.79e9 + 20 * 86400 else 0
            lot.append({"game": "a.exe", "start": t, "duration": r.choice([500, 900, 4000]), "c_temp": [70.0 + hot + r.random(), 90], "c_use": [30.0 + r.random(), 1], "c_pow": [r.choice([45.0, 60.0, None]), 1], "g_temp": [65.0 + hot + r.random(), 80], "g_use": [90.0, 1], "g_pow": [100.0 + 9 * r.random(), 1], "c_approx": False})
        pts = sorted((C.point(x) for x in lot if C.point(x)), key=lambda p: p["t"])
        lot.sort(key=lambda x: x["start"])
        now = 1.79e9 + r.uniform(1, 31) * 86400
        st = {"cpu": C.part(pts, "c", now), "gpu": C.part(pts, "g", now)}
        s.add("cooling", [lot, now], [st, C.insight(st)])
    # ---- the games' own settings files
    keys = ["MaxFPS", "bUseVSync", "FrameRateLimit", "sg.ShadowQuality", "ShadowQuality", "Textures", "texture_quality", "Upscaler", "UpscalingMethod", "UpscaleQuality", "DLSS", "DLSSMode", "FSRQuality", "FrameGeneration", "RayTracing", "QualityPreset", "ResolutionSizeX", "ResolutionSizeY", "Resolution", "Width", "Height", "LimitFPS", "GrassDensity", "ReflectionQuality", "Volume", "XeSS", "ViewDistanceQuality"]
    vals = ["0", "1", "60", "60.0", "1000", "true", "false", "High", "kSettingLevel_High", "Ultra", "veryhigh", "off", "On", "Quality", "Balanced", "DLSS", "FSR3", "TAA", "1920", "1080", "2560x1440", "1920 x 1080", "3", "4", "9", "Epic", "None", "Performance", "Native", "", "limit 120 fps", "custom", "1/2"]
    texts = ["", "{", "{\"a\": [1, {\"name\": \"VSync\", \"value\": true}, {\"key\": \"Shadows\", \"value\": {\"x\": 2.5}}], \"Textures\": \"High\", \"MaxFPS\": 1e2}", "<a><b name='VSync' value='1'/><Shadows>High</Shadows><r w='3' h='4' Resolution='1920x1080'/><c>x<d/>y</c></a>", "<a><b></a>", "<!DOCTYPE a [<!ENTITY x 'y'>]><a>&x;</a>",
             "Shadows(\"High\") // yes\nUpscaler(\"DLSS\")\nset r_vsync \"1\"\nseta maxfps \"144\"\n; note\n[ScalabilityGroups]\nsg.ShadowQuality=3\nsg.TextureQuality=9\nUpscaler=off ; DLSS, FSR3, none\nFrameGeneration : off ; DLSS-G, FSR\n\"Textures\" = \"Low\",\n"]
    for _ in range(400):
        ls = ["%s%s%s" % (r.choice(keys), r.choice(["=", " = ", ": "]), r.choice(vals)) for _ in range(r.randrange(1, 14))]
        if r.random() < .3:
            ls.insert(0, r.choice(["[Scalability]", "[x]"]))
        texts.append(r.choice(["\n", "\r\n"]).join(ls))
        texts.append(json.dumps({r.choice(keys): r.choice([1, True, False, 2.0, "High", 60, None, "off", {"value": "DLSS", "name": "Upscaler"}]) for _ in range(6)}))
        texts.append("<s>%s</s>" % "".join("<%s>%s</%s>" % (k, v, k) for k, v in ((r.choice(keys), r.choice(vals)) for _ in range(6))))
    for t in texts:
        p = O.pairs(t)
        o = O.understand(p)
        s.add("opt", t, [p, o, O.sure(o), O.rows(o)])
    gpus = ["nvidia geforce rtx 4070 laptop gpu", "NVIDIA GeForce RTX 2060", "AMD Radeon RX 6600", "Intel(R) Arc(TM) A770", "nvidia geforce gtx 1060", ""]
    for _ in range(500):
        a, b, sm = opts(r), opts(r), {"play_avg": r.choice([None, 45.0, 70.0]), "play_fps": 66.0, "hz": r.choice([None, 60, 144]), "fgen": r.random() < .2, "share": {"cap": r.choice([0.1, .6])}}
        g = r.choice(gpus)
        tp = [list(Q.TIPS["gpu"]), list(Q.TIPS["vram"]), ["x", "y"]]
        s.add("optpair", [a, b, sm, g, tp], [O.changes(a, b), O.advice(a, sm, g, a.get("has")), O.tips(tp, a, sm, g, Q.TIPS["gpu"], Q.TIPS["vram"])])
    d = tempfile.mkdtemp()
    put = lambda p, x: (os.makedirs(os.path.dirname(os.path.join(d, p)), exist_ok=True), open(os.path.join(d, p), "w").write(x))
    text = "ResolutionSizeX=1920\nResolutionSizeY=1080\nbUseVSync=False\nsg.ShadowQuality=3\n[ScalabilityGroups]\nsg.TextureQuality=2\n"
    put("games/My Game/Proj/Binaries/Win64/Proj-Win64-Shipping.exe", "x"), put("games/My Game/Proj/Binaries/Win64/nvngx_dlss.dll", "x"), put("local/Proj/Saved/Config/Windows/GameUserSettings.ini", text), put("local/Proj/Saved/Config/Windows/Input.ini", text)
    put("games/Other/bin/other.exe", "x"), put("games/Other/bin/config/settings.json", '{"vsync": 1, "textures": "high", "shadows": "low"}'), put("games/Online/EasyAntiCheat/x.txt", "x"), put("games/Online/online.exe", "x"), put("games/Online/settings.ini", text), put("local/Maker/Third/video.cfg", text), put("games/third.exe", "x")
    for exe, title in (("games/My Game/Proj/Binaries/Win64/Proj-Win64-Shipping.exe", ""), ("games/Other/bin/other.exe", "Other"), ("games/Online/online.exe", ""), ("games/third.exe", "The Third"), ("games/none.exe", "")):
        p = os.path.join(d, exe).replace("/", "\\")
        g = O(p, title, [os.path.join(d, "local")])
        s.add("optfind", [p, title, [os.path.join(d, "local")]], [dict(g.now, has=g.has), g.stamp] if g.now else None)
        s.add("names", [p, title], O._names(p, title))
    for p, t in (("C:\\G\\The Witcher 3\\bin\\x64\\witcher3.exe", "The Witcher 3: Wild Hunt"), ("D:\\cs2.exe", ""), ("C:\\Games\\GoW_Ragnarök\\GoWR.exe", "God of War Ragnarök")):
        s.add("names", [p, t], O._names(p, t))
    code = s.run(sys.argv[1], 40)
    shutil.rmtree(d, True)
    return code


if __name__ == "__main__":
    sys.exit(main())
