"""history.h against sessions.py, coresessions.py and the session part of backend.py (see same.py): two copies of the same file of sessions.
    python native/window/compare_history.py TEST_HISTORY.exe [folder of Lmonitor's data]"""
import json
import os
import random
import shutil
import sqlite3
import sys
import tempfile
import zlib
from types import SimpleNamespace as NS

data = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.environ.get("APPDATA", ""), "Lmonitor")
tmp = tempfile.mkdtemp(prefix="lm_hist_")
two = [os.path.join(tmp, x, "Lmonitor") for x in ("py", "cpp")]
for d in two:
    os.makedirs(d)
os.environ["APPDATA"] = os.path.dirname(two[0])

from same import Same  # noqa: E402
from compare_smart import made  # noqa: E402
from lmonitor import backend as K  # noqa: E402
from lmonitor.engine import AppInfo, Settings, coresessions, sessions as S  # noqa: E402
from lmonitor.engine.optimizer import ChangeLog  # noqa: E402
from lmonitor.engine.watch import ProgramReport  # noqa: E402

AppInfo.VERSION = "1.46.0"


def raws(r, game, exe, start, live, mode):
    """A session as the core leaves it."""
    c = made(r)
    n = len(c["t"])
    t0 = c["t"][0] if n else 0
    c["t"] = [round(x - t0 + start + 2, 3) for x in c["t"]]
    if mode == "away":
        c["fg"] = [False] * n
    fh, hist, frames, ms = [], {}, 0, 0.0
    for f in c["fps"]:
        row = {}
        for _ in range(r.choice([0, 3, 40]) if f else 0):
            b = min(4000, max(1, int(4000 / f * r.uniform(.8, 1.4))))
            row[b] = row.get(b, 0) + 1
        fh.append([x for p in sorted(row.items()) for x in p])
        for b, k in row.items():
            hist[b] = hist.get(b, 0) + k
            frames += k
            ms += k * (b + .5) / 4
    shift = r.choice([0.0, 0.0, 65.0])
    end = (c["t"][-1] if n else start + 70) + 1 + shift
    s = {"game": game, "start": start, "end": end, "duration": end - start - shift, "samples": n, "raw": 1, "shift": shift, "live": live, "cpu_name": "12th gen intel(r) core(tm) i7-12700h cpu @ 2.3ghz", "gpu_name": r.choice(["nvidia geforce rtx 4070 laptop gpu", "amd radeon rx 6600"]),
         "avg_fps": 60, "low1": None, "low01": None, "frames": frames, "total_ms": round(ms, 3), "ft": [16, None, None], "scans": r.randrange(0, 30), "apps": {"chrome.exe": [r.uniform(0, 900), 5000000000, r.uniform(0, 900)], "rtss.exe": [0.1, 5, 0]} if r.random() < .6 else {}, "marks": [round(r.uniform(0, 200), 1) for _ in range(r.randrange(0, 3))],
         "gaps": [{"at": 40.0, "secs": 65, "who": r.choice(["you", "app", "game"])}] if shift else [], "hz": r.choice([0, 60, 165]), "overlay": True, "mode": r.choice(["best", "balanced", ""]), "plan": "Balanced", "windows": "26100.1", "driver": "560.1", "exe": exe, "modes": {"Hardware: Independent Flip": 30, "Composed: Flip": 7} if r.random() < .5 else {}, "hist": [x for p in sorted(hist.items()) for x in p]}
    return s, dict(c, fh=fh)


def main():
    r = random.Random(4)
    own = os.path.join(tmp, "game")
    os.makedirs(own)
    exe = os.path.join(own, "MyGame.exe")
    shutil.copy(os.path.join(os.environ["WINDIR"], "System32", "notepad.exe"), exe)
    with open(os.path.join(own, "settings.ini"), "w") as f:
        f.write("ResolutionSizeX=1920\nResolutionSizeY=1080\nbUseVSync=False\nTextures=High\nUpscaler=DLSS ; DLSS, FSR\nUpscaleQuality=Quality\n")
    db = os.path.join(two[0], "sessions.db")
    st = S.SessionStore(db)
    if os.path.isfile(os.path.join(data, "sessions.db")):
        shutil.copy(os.path.join(data, "sessions.db"), db)
    for f in ("changes.json",):
        if os.path.isfile(os.path.join(data, f)):
            shutil.copy(os.path.join(data, f), two[0])
    con = st._con()
    now = __import__("time").time()
    if con.execute("SELECT count(*) FROM sessions").fetchone()[0] > 150:
        con.execute("DELETE FROM sessions WHERE id NOT IN (SELECT id FROM sessions ORDER BY start DESC LIMIT 150)")
    for i in range(34):
        start = round(now - r.uniform(0, 40) * 86400, 3) if i != 3 else now + 300
        s, c = raws(r, r.choice(["MyGame.exe", "GoWR.exe", "none.exe"]), r.choice([exe, "", "C:\\x\\none.exe"]), start, i in (3, 9), "away" if i in (5, 9) else "")
        if len(c["t"]) < 5:
            continue
        if i == 12:
            s["note"] = "my own words «سلام»"
        if i == 14:
            c = None
        con.execute("INSERT INTO sessions (game, start, duration, summary, samples) VALUES (?,?,?,?,?)", (s["game"], s["start"], s["duration"], json.dumps(s), zlib.compress(json.dumps(c).encode()) if c else None))
    prog = {"cpu": [2.31, 9.0], "ram": [.8, 1.4], "total": 31.7}
    for k, (fps, p) in enumerate(((None, prog), (61.0, prog), (None, {"cpu": [31.0, 80.0], "ram": [3.0, 9.4], "total": 31.7}))):
        s = {"game": "paint.exe", "start": now - 86400 * k - 500, "duration": 300, "watch": True, "prog": p, "avg_fps": fps, "low1": None, "low01": None, "smart": None, "c_temp": [60.0, 70.0], "g_temp": [None, None], "c_pow": [30.0, 40.0], "g_pow": [None, None], "c_use": [9.0, 20.0], "g_use": [1.0, 2.0], "ram": [50.0, 60.0], "findings": [], "drops": [], "apps": [], "limit": {}, "cpu_name": "amd ryzen 5 5600x", "gpu_name": "", "live": False, "plan": "Balanced"}
        c = {"t": [s["start"] + 2 * i for i in range(150)], "fps": [fps] * 150, "p_use": [r.uniform(0, 40) for _ in range(150)], "c_temp": [60.0] * 150}
        con.execute("INSERT INTO sessions (game, start, duration, summary, samples) VALUES (?,?,?,?,?)", (s["game"], s["start"], 300, json.dumps(s), zlib.compress(json.dumps(c).encode())))
    con.commit()
    con.close()
    for f in os.listdir(two[0]):
        shutil.copy(os.path.join(two[0], f), two[1])
    lay = {}
    try:
        with open(os.path.join(data, "hardware_layout.json"), encoding="utf-8") as f:
            lay = json.load(f).get("layout") or {}
    except (OSError, ValueError):
        pass
    set_ = Settings()
    set_.data = Settings._clean(dict(Settings.DEFAULTS))
    names = set_.data["game_titles"] = {"gowr.exe": "God of War Ragnarök"}
    b = K.Backend.__new__(K.Backend)
    b.settings, b.session_store, b._layout, b.change_log, b._smart, b._sparks = set_, st, lay, ChangeLog(os.path.join(two[0], "changes.json")), {}, {}
    b._title_tried = NS(add=lambda x: 0, __contains__=lambda x: True)
    b._title_tried = {"none.exe", "mygame.exe", "gowr.exe", "paint.exe"} | {(x["game"] or "").lower() for x in st.every()}
    b.telemetry = NS(info=NS(windows="Windows 11 Pro 25H2"))
    q = Same()
    q.add("set", [lay, {"windows": "Windows 11 Pro 25H2"}, names], True)
    q.add("every", 0, [[x["id"], x["game"], x["start"], x["duration"], x["summary"]] for x in st.every()])
    learn = lambda e, t: names.__setitem__(e.lower(), t)
    q.add("adopt", 0, coresessions.CoreSessions.adopt(st, learn))
    q.add("names", 0, names)
    rows = st.every()
    q.add("every", 0, [[x["id"], x["game"], x["start"], x["duration"], x["summary"]] for x in rows])
    b._smart_all()
    q.add("warm", 0, True)
    q.add("groups", 0, b.session_groups(rows))
    ids = [x["id"] for x in rows]
    for i in ids:
        q.add("report", i, b.session_report(i))
        q.add("suggest", i, b.session_suggest(i))
        hide = r.random() < .5
        q.add("share", [i, hide], b.share_card(i, hide))
    for i in r.sample(ids, min(25, len(ids))):
        fa = r.random() < .5
        q.add("ai", [i, fa], b.session_ai_text(i, "fa" if fa else "en"))
    q.add("report", 99999, b.session_report(99999))
    for _ in range(150):
        x = r.choice(ids)
        same = [i for i in ids if st.every() and next(y["game"] for y in rows if y["id"] == i) == next(y["game"] for y in rows if y["id"] == x)]
        y = r.choice(same if r.random() < .8 else ids)
        q.add("compare", [x, y], b.session_compare(x, y))
        more = [r.choice(same) for _ in range(r.randrange(1, 7))]
        q.add("many", [x, more], b.session_compare_many(x, more))
    q.add("groups", 0, b.session_groups(rows))
    for p in ({}, prog, {"cpu": [25.0, 30], "ram": [None, 3.0]}, {"cpu": [12.0, 99.6], "ram": [.2, .3], "total": 8}):
        q.add("prog", p, [ProgramReport.build(p), ProgramReport.level(p)])
    for g in ({"secs": 30, "who": "you"}, {"secs": 89.6, "who": "app"}, {"secs": 150, "who": "game"}):
        q.add("gap", g, S.SessionRecorder.gap_text(g))
    for n in (0, 59, 60, 3600, 3661, 8000.7):
        q.add("total", n, b.total_time(n))
    q.add("note", [ids[0], "  a   b "], (st.annotate(ids[0], "  a   b "), b._summary(ids[0]).get("note"))[1])
    q.add("remove", ids[0], (st.delete([ids[0]]), len(st.every()))[1])
    code = q.run(sys.argv[1], 16, {"APPDATA": os.path.dirname(two[1])})
    # what was written can be read by the other one
    con = sqlite3.connect(os.path.join(two[1], "sessions.db"))
    left = [json.loads(x[0]) for x in con.execute("SELECT summary FROM sessions")]
    print("%d summaries written by C++ read by Python, raw ones left: %d" % (len(left), sum(1 for x in left if x.get("raw"))))
    con.close()
    shutil.rmtree(tmp, True)
    return code


sys.exit(main())
