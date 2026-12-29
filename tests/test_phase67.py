"""v1.29.0 - "is something slowing my PC right now?" (SlowdownCheck); PC check counts only what needs
attention; the sensor library opens on its own thread; an NVIDIA card is read once (NVML), not
also through the sensor library every 2 s; the Hardware page lists real network cards and every
fan; the tray menu speaks the window's language; unused code removed. The 2D maps are untouched."""
import os as _os, sys, time, zipfile
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from srcread import engine_source
sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)
def read(*p): return open(_os.path.join(ROOT, *p), encoding="utf-8").read()
Q = ("lmonitor", "qt", "qml")
import lmonitor.engine as E

# ---- 1. slowdown check: pure analysis
S = E.SlowdownCheck
base = {"cpu": 12.0, "procs": [], "ram_pct": 40.0, "ram_avail_gb": 9.0, "commit_pct": 40.0, "disk_mb": 1.0,
        "on_battery": False, "saver": False, "c_temp": 60.0, "g_temp": 50.0, "g_use": 5.0, "gpu_thermal": False}
r = S.analyze(dict(base))
chk("idle PC: nothing is slowing it", r == {"ok": True, "findings": []})
P = lambda n, c=0.0, g=0.1, io=0.0: {"name": n, "cpu": c, "rss_gb": g, "io_mb": io}
r = S.analyze(dict(base, cpu=97.0, procs=[P("game.exe", 60), P("chrome.exe", 10), P("chrome.exe", 12), P("x.exe", 0.2)]))
f = r["findings"][0]
chk("busy processor: a warning naming the programs, copies added up", f["kind"] == "cpu" and f["sev"] == "warn"
    and f["items"][0] == ["game.exe", "60%"] and f["items"][1] == ["chrome.exe", "22%"] and len(f["items"]) == 2)
r = S.analyze(dict(base, cpu=40.0, procs=[P("miner.exe", 30)]))
chk("one program hogging part of the processor: a notice", r["findings"][0]["kind"] == "cpu_one" and r["ok"] is False)
r = S.analyze(dict(base, ram_pct=93.0, ram_avail_gb=1.1, procs=[P("a.exe", g=3.0), P("b.exe", g=1.0)]))
chk("memory almost full: warning, biggest programs first", r["findings"][0]["kind"] == "ram" and r["findings"][0]["items"][0] == ["a.exe", "3.0 GB"])
r = S.analyze(dict(base, commit_pct=95.0))
chk("commit limit nearly reached also counts as full memory", any(x["kind"] == "ram" for x in r["findings"]))
r = S.analyze(dict(base, disk_mb=150.0, procs=[P("steam.exe", io=120.0)]))
chk("busy drives: the program that reads / writes most", r["findings"][0]["kind"] == "disk" and r["findings"][0]["items"][0][0] == "steam.exe")
r = S.analyze(dict(base, procs=[P("MsMpEng.exe", 12.0, io=30.0)]))
bgf = [x for x in r["findings"] if x["kind"] == "background"]
chk("Windows' background work is named for what it is", bgf and bgf[0]["items"][0][0] == "Microsoft Defender (looking for viruses)")
r = S.analyze(dict(base, c_temp=99.0))
chk("processor at its heat limit", any(x["kind"] == "cpu_hot" for x in r["findings"]))
r = S.analyze(dict(base, gpu_thermal=True))
chk("graphics card held down by heat (driver's own flag)", any(x["kind"] == "gpu_hot" for x in r["findings"]))
r = S.analyze(dict(base, saver=True, on_battery=True))
chk("battery saver: a notice (and not also 'on battery')", [x["kind"] for x in r["findings"]] == ["saver"])
r = S.analyze(dict(base, energy=True))
chk("Energy saver with the charger in: a notice of its own", [(x["kind"], x["sev"]) for x in r["findings"]] == [("energy", "notice")] and r["ok"] is False)
chk("battery saver goes before it, off or not known says nothing", [x["kind"] for x in S.analyze(dict(base, energy=True, saver=True))["findings"]] == ["saver"]
    and S.analyze(dict(base, energy=False))["ok"] and S.analyze(dict(base, energy=None))["ok"])
r = S.analyze(dict(base, on_battery=True))
chk("on battery only: information, the PC still counts as fine", r["ok"] is True and r["findings"][0]["sev"] == "info")
r = S.analyze(dict(base, cpu=None, ram_pct=None, disk_mb=None, c_temp=None, g_temp=None, g_use=None))
chk("missing readings: no made-up findings", r == {"ok": True, "findings": []})
r = S.analyze(dict(base, cpu=99.0, c_temp=99.0, on_battery=True, procs=[P("a.exe", 90)]))
chk("warnings first, information last", [x["sev"] for x in r["findings"]] == sorted([x["sev"] for x in r["findings"]],
    key=lambda s_: {"warn": 0, "notice": 1, "info": 2}[s_]))
import re as _re
blk = engine_source()
blk = blk[blk.index("class SlowdownCheck"):blk.index("class ReportBuilder")]
chk("explanations are fixed texts (translatable), numbers only in items",
    not _re.search(r'"explain": "[^"]*%[^"]*" %', blk))
snap = S._snapshot()
chk("snapshot: every program in one Windows call (System included)", len(snap) > 20 and any(v[0] == "System" for v in snap.values()))
t0 = time.perf_counter(); S._snapshot()
chk("snapshot is cheap (< 60 ms)", (time.perf_counter() - t0) < 0.06)
m = S().measure(seconds=0.3)
chk("measure: real numbers of this PC", m["cpu"] is not None and m["ram_pct"] > 0 and m["procs"])

# ---- 2. PC check page
pg = read(*Q, "pages", "ReportsPage.qml")
chk("PC check: one button for the right-now check and the full scan (1.42.0)", pg.count("onClicked: tools.pcCheck()") == 1 and "slowCheck" not in pg and "repScan" not in pg)
chk("PC check: no unexplained 'Rebuild' button", "repBuild" not in pg and "Rebuild" not in pg)
# 1.41.0: findings that belong to a part go into its card (a warning = C, a notice = B), the rest into "Good to know"
chk("PC check: findings in their part card, the rest in 'Good to know'", '"Good to know"' in pg and "page.extra" in pg
    and "def split_scan(issues)" in read("lmonitor", "engine", "reports.py"))
be = read("lmonitor", "backend.py")
chk("only warnings and notices change a part's grade", 'if key and i.get("sev") in ("warn", "notice"):' in read("lmonitor", "engine", "reports.py"))
chk("tray menu: 'Why is my PC slow?' opens PC check and starts the check", "Why is my PC slow?" in read("lmonitor", "qt", "app.py")
    and 'bridge.pageRequested.emit("PC check")' in read("lmonitor", "qt", "app.py") and "onPageRequested" in read(*Q, "Main.qml"))
chk("tray menu in the window's language", "چرا کامپیوترم کند است؟" in read("lmonitor", "qt", "app.py"))

# ---- 3. performance
en = engine_source()
chk("sensor library opens on its own thread (window appears ~0.5 s sooner)", 'name="sensor library open"' in en and "self.loading = True" in en)
chk(".NET loaded only by that thread", "\nimport clr\n" not in en and "import clr          #" in en)
chk("NVIDIA read once: board sensors skip the card when NVML reads it", "def _gpu_by_library(self)" in en
    and "if h.gpu_hw is not None and self._gpu_by_library():" in en)
chk("NVIDIA fan RPM from NVML, in the same sensor list", "def _nvml_fan_rpms(self)" in en and '"GPU Fan"' in en)
g = E.GpuReader.__new__(E.GpuReader)
class FakeGpu:
    available, _lhm, name, fan_rpms = True, False, "RTX", (1500, 1520)
sr = E.SensorReader.__new__(E.SensorReader)
sr.gpu = FakeGpu()
chk("NVML card: not read through the sensor library", sr._gpu_by_library() is False)
FakeGpu.available = False
chk("AMD / Intel card: read through the sensor library as before", sr._gpu_by_library() is True)

chk("idle (nothing on screen): CPU sensors at the sampler's pace, board sensors not woken for fan history",
    "else self.IDLE_PERIOD if self.idle else 1.0" in be and "if not self.idle:\n            fans, ft = self.fan_list(with_time=True)" in be.replace("\r", "") and "IDLE_PERIOD = 3.5" in be)
br_src = read("lmonitor", "qt", "bridge.py")
chk("overlay bar: FPS 5 times a second only while a game draws frames", 'game = fps_in_bar and (texts.get("fps") or ("N/A",))[0] != "N/A"' in br_src
    and "next_bar = now + (self.BAR_FPS_PERIOD if game else" in br_src)
chk("overlay bar: the same numbers are not drawn again", "if data == self._ov:" in br_src)
chk("the sampler says when Lmonitor is idle", "self._b.idle = not busy" in read("lmonitor", "qt", "bridge.py"))

# ---- 4. hardware page
chk("network tab: real cards listed, virtual / filter layers counted", "VPN and other virtual ones" in en and "real = [it for it in items if it[0] not in net.virtual]" in en)
chk("sensors tab: every fan Lmonitor reads (ASUS driver too)", "self.fan_source()" in en and "self.telemetry.fan_source = lambda: self.fan_list()" in be)
chk("system tab: no meaningless 'Publisher: Not set'", '"Publisher"' not in en)

# ---- 5. unused code removed
tl, br = read("lmonitor", "qt", "tools.py"), read("lmonitor", "qt", "bridge.py")
for n in ("def diagScan", "def saveWindowArea", "def sessionDetail", "def sessionRename", "def repBuild"):
    chk("removed: " + n, n not in tl)
chk("removed: redetectLayout / redetect_layout", "def redetectLayout" not in br and "def redetect_layout" not in be)
chk("kept: tools_reports (called by name)", "def tools_reports(self)" in be)

# ---- 6. the 2D maps: changed on purpose in the last 1.29.0 round (test_phase68 checks what changed);
# the layout data (chassis.json) is still the same
arch = _os.path.join(ROOT, "archive", "Lmonitor_v1.28.2_sources.zip")
if _os.path.exists(arch):
    old = zipfile.ZipFile(arch).read("lmonitor/data/chassis.json").replace(b"\r\n", b"\n")
    new = open(_os.path.join(ROOT, "lmonitor", "data", "chassis.json"), "rb").read().replace(b"\r\n", b"\n")
    # 1.40.0 changed only the ASUS TUF F15 heat pipes and back fins (from a teardown photo)
    import json as _j
    o, n = _j.loads(old), _j.loads(new)
    for d in (o, n):
        for t, k in ((d["laptop"][m], k) for m in ("asus-tuf-f15", "two-fan") for k in ("pipes", "pipes_igpu", "fins", "side_fins", "_pipes", "fans", "air", "even")):      # 1.43.0: only the left half is written down, the right one is its mirror
            t.pop(k, None)
    # 1.40.2 added families drawn from teardown photos, a neutral drawing, and dropped the rules that
    # sent families to the generic layouts: every old layout and the desktop data are still the same
    chk("layout data unchanged: chassis.json (but the even coolers; 1.40.2 only adds)",
        o["desktop"] == n["desktop"] and all(n["laptop"].get(k) == v for k, v in o["laptop"].items() if k != "_about"))

chk("version 1.29.0 or later", tuple(map(int, E.AppInfo.VERSION.split("."))) >= (1, 29, 0))
fa = read(*Q, "Lmonitor", "fa.js")
for k in ("Nothing is slowing your PC down right now.", "Why is my PC slow?",
          "Microsoft Defender (looking for viruses)", "Needs attention"):
    chk("fa: " + k, '"%s":' % k in fa)
print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
