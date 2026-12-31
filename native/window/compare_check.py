"""check.h + optimizer.h against diag.py, reports.py and optimizer.py (see same.py). What changes something is tried in a registry of its own.
    python native/window/compare_check.py TEST_CHECK.exe"""
import ctypes
import json
import os
import random
import shutil
import sys
import tempfile
import time
import winreg
from types import SimpleNamespace as NS

tmp = os.path.realpath(tempfile.mkdtemp(prefix="lm_check_"))
two = [os.path.join(tmp, x) for x in ("py", "cpp")]
for d in two:
    os.makedirs(os.path.join(d, "Lmonitor"))
os.environ["APPDATA"] = two[0]

from same import Same  # noqa: E402
from lmonitor import backend as K  # noqa: E402
from lmonitor.engine import coresessions, optimizer as O, reports as R, sessions as S  # noqa: E402
from lmonitor.engine.diag import DiagAnalyzer, DiagCollector, DiagRunner, ScanStore  # noqa: E402

TEST = r"Software\LmonitorTest_%d" % os.getpid()
adv = ctypes.WinDLL("advapi32")
adv.RegOverridePredefKey.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
HK = {"cu": 0xFFFFFFFF80000001, "lm": 0xFFFFFFFF80000002}


def facts(r):
    many = lambda: None if r.random() < .12 else 1
    ev = lambda: {"p": r.choice(["Microsoft-Windows-Kernel-Power", "Microsoft-Windows-WHEA-Logger", "Display", "disk", "Ntfs", "BugCheck", "DistributedCOM", "Service Control Manager", "volmgr"]), "id": r.choice([41, 17, 4101, 7, 55, 1001, 10016, 7000, 161]), "lvl": r.randrange(1, 4), "t": "2026-12-%02dT1%d:00:00" % (r.randrange(10, 30), r.randrange(10))}
    return {"startup": many() and [{"name": "p%d" % i, "cmd": "x", "where": "HKCU Run", "enabled": r.random() < .7} for i in range(r.randrange(0, 20))],
            "power": many() and {"guid": r.choice(list(DiagAnalyzer.PLANS) + ["x"]), "name": "Balanced", "energy": r.choice([True, False, False, None])},
            "battery": r.choice([{"present": True, "plugged": True}, {"present": True, "plugged": False}, {"present": False, "plugged": None}]),
            "disks": many() and [{"mount": m, "total": t, "free": int(t * r.random())} for m, t in (("C:\\", 500 * 2 ** 30), ("D:\\", 90 * 2 ** 30), ("E:\\", 0))],
            "events": many() and [ev() for _ in range(r.choice([0, 1, 3, 30]))],
            "gpu_drivers": many() and [{"name": r.choice(["NVIDIA GeForce RTX 4070", "Microsoft Basic Display Adapter", "", "Intel(R) UHD Graphics"]), "ver": r.choice(["32.0.1", ""]), "date": r.choice(["2026-11-01", "2025-12-30", "2024-01-05", "", "bad"])} for _ in range(r.randrange(0, 3))],
            "devices": many() and [{"name": "Dev %d" % i, "cls": "", "code": 28} for i in range(r.choice([0, 0, 2, 8]))],
            "services": many() and {n: {"status": r.choice(["Running", "Stopped"]), "start": "Automatic"} for n in r.sample(["SysMain", "WSearch", "Audiosrv", "wuauserv"], r.randrange(0, 5))},
            "settings": many() and {"game_mode": r.choice([None, 0, 1, 5]), "capture": r.choice([None, 0, 1]), "hags": r.choice([None, 1, 2]), "fast_startup": r.choice([None, 0, 1]), "game_dvr": 1},
            "memory": many() and {"ram_gb": r.choice([5.8, 15.7, 31.7]), "swap_gb": r.choice([0.0, 2.4, 0.04])}, "errors": {"power": "Windows did not answer in time"} if r.random() < .5 else {}}


def part_facts(r, now, issues):
    pair = lambda lo, hi: [None, None] if r.random() < .15 else [lo, r.uniform(lo, hi)]
    ss = [{"live": r.random() < .05, "start": now - r.uniform(0, 90) * 86400, "ref": {"id": i, "name": "g", "when": "x"}, "c_temp": pair(60, 101), "g_temp": pair(60, 92), "ram": pair(40, 99), "mem_status": r.choice(["ok", "ok", "low"]), "cpu_status": r.choice(["no", "no", "possible"]), "gpu_status": "no",
           "limit": {"thermal": r.choice([0, 0, .2])}, "c_approx": r.random() < .1, "findings": [{"title": "VRAM", "sev": "notice"}] if r.random() < .2 else []} for i in range(r.choice([0, 2, 5, 14]))]
    ss.sort(key=lambda s: s["start"])
    vs = lambda: r.choice([None, {"tone": t, "n": r.randrange(0, 30), "text": ["Stayed 5% cooler", "پنج درصد خنک‌تر"], "changed": r.random() < .1} if (t := r.choice(["good", "same", "warn", "base", "none"])) else None])
    tests = [{"when": now - r.uniform(0, 90) * 86400, "kind": r.choice(["cpu", "gpu", "both"]), "verdict": r.choice(["ok", "burst"]), "reason": r.choice([None, None, "", "cpu_hot", "gpu_hot", "spot_hot", "user"]), "cpu_end": r.choice([None, 80.0, 91.2]), "cpu_max": r.choice([None, 95.4]), "gpu_end": r.choice([None, 70, 85]), "gpu_max": 88, "held": r.choice([None, 1]),
              "fan_max": r.choice([None, 0, 2800, 5400, 6300]), "tags": r.choice([[], [], ["After cleaning"]]), "rel": r.choice([None, {"vs": vs()}])} for _ in range(r.randrange(0, 5))]
    trend = lambda: r.choice([{}, {"status": r.choice(["same", "cooler", "warmer", "learning"]), "diff": r.choice([None, -2.0, 1.2, 3.5, 7.7])}])
    drives = [{"name": "Disk %d" % i, "health": r.choice(["Healthy", "Healthy", "Warning", "Unhealthy", ""]), "life": r.choice([None, 5, 25, 97]), "used": r.choice([None, 3, 80]), "temp": r.choice([None, 41, 73])} for i in range(r.randrange(0, 3))]
    drives += [{"name": m, "mount": m, "health": "", "life": None, "free_pct": r.randrange(0, 90), "free_gb": 12.5, "total_gb": 476.9} for m in ("C:", "D:")[:r.randrange(0, 3)]]
    return {"sessions": ss, "fan_top": r.choice([0, 4100, 7300]), "cooling": r.choice([{}, {"cpu": trend(), "gpu": trend()}]), "tests": tests, "scan": issues, "drives": drives, "history": [{"day": "2026-12-%02d" % d, "batt": r.choice([None, 88.4]), "disk_free": r.choice([None, 31])} for d in range(1, r.randrange(1, 16))],
            "fans": [["Fan %d" % i, r.choice([None, 0, 2500, 3100])] for i in range(r.randrange(0, 6))], "driver_old": r.random() < .3, "battery": r.choice([None, 45, 72, 91]), "battery_wh": [80.1, 90.0], "laptop": r.random() < .7, "battery_present": r.random() < .8}


def near(q, what, given, answer):
    q.add(what, given, answer)


def fill(root):
    for hive, path, name, val, kind in (("cu", O.StartupManager.RUN, "Discord", '"C:\\x\\Discord.exe" --go', 1), ("cu", O.StartupManager.RUN, "Steam", "steam.exe", 1), ("lm", O.StartupManager.RUN, "Audio", "a.exe", 1), ("lm", O.StartupManager.SOURCES[2][2], "Old32", "b.exe", 2),
                                        ("cu", O.StartupManager.APPROVED + r"\Run", "Steam", b"\x03\0\0\0" + b"\1" * 8, 3), ("cu", O.StartupManager.APPROVED + r"\Run", "Discord", "text", 1), ("cu", r"Software\Microsoft\GameBar", "AutoGameModeEnabled", 0, 4),
                                        ("cu", O.GameSettings.MOUSE, "MouseSpeed", "1", 1), ("cu", O.GameSettings.MOUSE, "MouseThreshold1", "6", 1), ("cu", O.GameSettings.MOUSE, "MouseThreshold2", "10", 1)):
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, root + "\\" + hive + "\\" + path) as k:
            winreg.SetValueEx(k, name, 0, kind, val)


def wipe(root):
    adv.RegDeleteTreeW(ctypes.c_void_p(HK["cu"]), root)


def main():
    r, now = random.Random(7), time.time()
    q = Same()
    today = "2026-12-31"
    DiagAnalyzer.drivers.__func__.__defaults__ = (today,)
    issues = []
    for _ in range(400):
        f = facts(r)
        a = DiagAnalyzer.analyze(f)
        issues.append(a)
        q.add("analyze", [f, today], a)
    q.add("summary", issues[0], DiagAnalyzer.summary(issues[0]))
    for i in range(1500):
        f = part_facts(r, now, r.choice(issues))
        q.add("grades", [f, now], (lambda t: R.PartGrades.build(f))(setattr(R.time, "time", lambda: now)))
    R.time.time = time.__dict__["time"] if False else R.time.time
    be = K.Backend.__new__(K.Backend)
    be.scanner = NS(running=False, progress="", when=now, issues=issues[3], summary=DiagAnalyzer.summary(issues[3]))
    ScanStore().add({"t": now, "issues": issues[3]})
    q.add("scan", {"t": now, "issues": issues[3]}, [1, be.tools_diag()])
    # the report, with the sessions of a made-up file
    st = S.SessionStore()
    con = st._con()
    for i in range(14):
        s = {"game": r.choice(["a.exe", "b.exe"]), "start": now - i * 90000, "duration": 1000.0 + i, "avg_fps": r.choice([None, r.uniform(30, 90)]), "low1": r.uniform(20, 60), "low01": None, "g_temp": [70, r.uniform(70, 80)], "c_temp": [None, None], "paused": r.choice([None, 100]), "findings": [{"sev": "warn", "title": "<Heat> & 'x'", "text": "C:\\Users\\Someone Else\\x"}], "smart": None}
        con.execute("INSERT INTO sessions (game, start, duration, summary, samples) VALUES (?,?,?,?,NULL)", (s["game"], s["start"], s["duration"], json.dumps(s)))
    con.commit()
    con.close()
    shutil.copy(os.path.join(two[0], "Lmonitor", "sessions.db"), os.path.join(two[1], "Lmonitor"))
    for n in (0, 1, 2, 5):
        scans = [{"t": now - 1000 * (9 - k), "issues": r.choice(issues)} for k in range(n)]
        ch = [{"id": k, "t": now - 500 * k, "title": "T%d" % k, "before": "a", "after": "b", "status": r.choice(["applied", "reverted"])} for k in range(n * 8)]
        sy = r.choice([None, {"cpu": "i7 <x>", "gpu": "", "gpu_driver": "1", "ram_gb": 15.7, "vram_gb": None, "windows": "W", "admin": True, "sensors": {"CPU temperature": "available", "GPU power": "not available"}, "errors": ["2026 x"], "error_count": 3}])
        rep = R.ReportBuilder.build(scans, st.list(), ch, "1.46.0", now)
        rep["system"] = sy
        q.add("report", [scans, ch, now, sy], [rep, R.ReportBuilder.to_html(rep), R.ReportBuilder.to_json(rep)])
    ph = R.PartsHistory()
    for k in range(6):
        g = [r.choice([None, 91.2]), r.choice([None, 33]), now + 86400 * (k // 2)]
        q.add("history", g, ph.add(*g))
    log = os.path.join(tmp, "error.log")
    with open(log, "w", encoding="utf-8", newline="\n") as f:
        for i in range(9):
            f.write("[2026-12-%02d 10:00:0%d] part %d\nTraceback\n  File \"C:\\Users\\Hans\\x\\lmonitor\\qt\\a.py\", line %d\nValueError: hans@example.com on HANSPC \\\\srv\\share file:///C:/a/b.qml:3 é\n" % (10 + i, i, i % 3, i) + "line\n" * (i * 9))
    n = os.path.getsize(log)
    er = R.ErrorReport(log)
    old = {k: os.environ.get(k) for k in ("USERNAME", "COMPUTERNAME", "USERDOMAIN")}
    os.environ.update(USERNAME="Hans", COMPUTERNAME="HANSPC", USERDOMAIN="HANSPC")
    ft = {"version": "1.46.0", "windows": "Windows 11", "kind": "laptop", "cpu": "i7", "gpu": ""}
    for since in (0, n // 2, n - 40, n + 5):
        for inst in ("", "2026-12-14 00:00:00", "2027-01-01 00:00:00"):
            b = er.body(ft, since=since)
            q.add("error", [log, since, ft, inst], [er.entries(since), er.only_old(since, inst), er.only_known(since, inst), b, er.url("x/y", b)])
    for t in ("Hans went C:/Users/Hans/lmonitor/x.py", "hansel and HANS, a.b+c@d-e.co.uk", "\\\\server\\x y D:\\q\\w.txt)"):
        q.add("clean", [t, "Hans", "PC1"], er.clean(t, ["Hans", "PC1"]))
    for _ in range(400):
        procs = [{"name": r.choice(["chrome.exe", "MsMpEng.exe", "game.exe", "TiWorker.exe", "x.exe"]), "cpu": r.choice([.2, 9, 30, 60]) * r.random(), "rss_gb": r.uniform(0, 4), "io_mb": r.choice([None, 0, 3, 30, 90])} for _ in range(r.randrange(0, 9))]
        m = {"cpu": r.choice([None, 20, 90]), "procs": procs, "ram_pct": r.choice([50, 93]), "ram_avail_gb": r.choice([.5, 8]), "commit_pct": r.choice([None, 95, 40]), "disk_mb": r.choice([None, 10, 80]), "on_battery": r.choice([None, True, False]), "saver": r.random() < .2, "energy": r.choice([None, True, False]), "c_temp": r.choice([None, 80, 97.5]), "g_temp": r.choice([None, 70, 88.5]), "gpu_thermal": r.random() < .1}
        q.add("slow", m, O.SlowdownCheck.analyze(m))
    # this PC, only read
    q.add("startup", 0, O.StartupManager.list())
    pl = O.PowerManager.plans()
    q.add("plans", 0, [pl, O.PowerManager.active(), [O.PowerManager.saver_at(p["guid"]) for p in pl], O.WinApi.energy_saver()])
    # clean-up, in folders of its own
    home = os.path.join(tmp, "home")
    for d in ("Downloads", "Documents", "big", "AppData", ".hidden", "Games"):
        os.makedirs(os.path.join(home, d))
    for p, size in (("Downloads/a.iso", 5000), ("Documents/b.bin", 4000), ("big/c.bin", 9000), ("Games/d.pak", 7000), ("AppData/e.bin", 6000), ("Downloads/small", 10)):
        with open(os.path.join(home, p), "wb") as f:
            f.write(b"x" * size)
    for k in (0, 1):
        t = os.path.join(two[k], "Temp")
        for d in (t, os.path.join(two[k], "la", "CrashDumps"), os.path.join(t, "sub", "deep")):
            os.makedirs(d, exist_ok=True)
        for p, age, size in (("old.tmp", 3, 100), ("new.tmp", 0, 50), ("sub/deep/x", 9, 2048), ("sub/y", 2, 7)):
            with open(os.path.join(t, p), "wb") as f:
                f.write(b"x" * size)
            os.utime(os.path.join(t, p), (now - age * 86400 - 60,) * 2)
        for d in ("sub/deep", "sub"):
            os.utime(os.path.join(t, d), (now - 9 * 86400,) * 2)
    env = {"APPDATA": two[1], "TEMP": os.path.join(two[1], "Temp"), "LOCALAPPDATA": os.path.join(two[1], "la"), "USERPROFILE": home, "USERNAME": "Hans", "COMPUTERNAME": "HANSPC", "USERDOMAIN": "HANSPC"}
    was = dict(os.environ)
    os.environ.update({k: v.replace(two[1], two[0]) for k, v in env.items()})
    b2, s2 = K.Backend.__new__(K.Backend), O.Storage(O.ChangeLog())
    b2.storage, b2.telemetry = s2, NS(storage=NS(read=lambda: []))
    freed = lambda x: json.loads(json.dumps(x))

    def stor(*a):
        if a[0] == "caches":
            for lid, _, path, _ in s2.cache_locations():
                if lid != "win_temp":
                    s2.caches[lid] = O.StorageCleaner.scan(path) if path else None
        elif a[0] == "folders":
            s2.scan_folders([a[1]])
        elif a[0] == "large":
            s2.scan_large([a[1]], a[2])
        elif a[0] == "clean":
            s2.clean_many([a[1]])
        elif a[0] == "recycle":
            s2.recycle(a[1])
        elif a[0] == "show":
            s2.show(a[1])
        q.add("stor", list(a), freed(b2.tools_storage()))
    h = lambda p: os.path.join(home, *p.split("/"))
    for a in (("caches",), ("folders", home), ("large", home, 3000), ("clean", "none"), ("recycle", h("Documents/b.bin")), ("recycle", "C:\\no"), ("show", "C:\\no"), ("clean", "user_temp"), ("clean", "dumps")):
        stor(*a)
    for p in (h("Downloads/a.iso"), h("Documents/b.bin"), "", "C:\\Windows\\x", "D:/SteamLibrary/steamapps/a", "D:\\Photos\\a.jpg", h("Downloads/none")):
        q.add("guard", p, [O.StorageGuard.reason(p), O.StorageGuard.deletable(p)])
    # what changes something: in a registry of its own; the mouse pointer and the power mode of this PC are left alone
    O.GameSettings.mouse_now = classmethod(lambda c: None)
    keys = [TEST + "_a", TEST + "_b"]
    try:
        for k in keys:
            fill(k)
        q.add("fake", [keys[1] + r"\cu", keys[1] + r"\lm"], True)
        hs = [winreg.CreateKey(winreg.HKEY_CURRENT_USER, keys[0] + "\\" + x) for x in ("lm", "cu")]
        adv.RegOverridePredefKey(HK["lm"], hs[0].handle)
        adv.RegOverridePredefKey(HK["cu"], hs[1].handle)
        lg = O.ChangeLog(os.path.join(tmp, "py_changes.json"))
        o = O.Optimizer(lg)
        b2.optimizer, b2.change_log, b2._layout = o, lg, {"kind": "laptop"}
        for a in (("refresh",), ("startup", "HKCU|Run|Steam", True), ("startup", "HKCU|Run|Discord", False), ("startup", "HKLM|Run32|Old32", False), ("startup", "HKCU|Run|None", True), ("setting", "game_mode", True), ("setting", "capture", True), ("setting", "hags", False), ("setting", "mouse", True),
                  ("undo", 1), ("undo", 1), ("undo", 99), ("undo", 2), ("undo", 3), ("undo", 7), ("undo", 5), ("dismiss",), ("setting", "fso", False), ("power", "00000000-0000-0000-0000-000000000000"), ("undo", 8)):
            if a[0] == "refresh":
                o.refresh()
            elif a[0] == "dismiss":
                o.last = None
            else:
                {"startup": o.set_startup, "setting": lambda s, g: o.set_setting(s, "", g), "undo": o.revert, "power": o.set_power}[a[0]](*a[1:])
            p = b2.tools_opt()
            p.pop("history")
            q.add("opt", list(a), [json.loads(json.dumps(p)), [{k: v for k, v in x.items() if k != "t"} for x in lg.load()]])
        for x in HK.values():
            adv.RegOverridePredefKey(x, None)
        os.environ.clear()
        os.environ.update(was)
        for a in q.want:                       # the time of a switch and the room of the drive move on their own
            pass
        return q.run(sys.argv[1], 14, env)
    finally:
        for x in HK.values():
            adv.RegOverridePredefKey(x, None)
        for k in keys:
            wipe(k)
        shutil.rmtree(tmp, True)


if __name__ == "__main__":
    sys.exit(main())
