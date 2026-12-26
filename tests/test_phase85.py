"""1.41.0 phase 7 - the user's list after the first 1.41.0 build:
- the overlay preview: a mostly vertical drag is no longer taken over by the scrolling page (every overlay kind)
- Overlay > Advanced: no Style / Density (the presets set them); the graph overlay's settings moved there
  (HudSettings, no page of its own, no "Gaming HUD" style, no second place grid)
- a VPN (Surfshark) and other always-redrawing apps are not recorded as games
- a laptop whose Windows reports FEWER fans than its family keeps the family drawing (ASUS TUF F15 FX507ZC4)
- Cooling test: the Persian hint in the name field is no longer mirrored; saved tests: Select + Delete
- Cooling over time: the first week against the last week (was a month, 6 weeks to wait); a row on Home"""
import io, json, os as _os, sys, tempfile
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
ok = bad = 0
def chk(name, cond):
    global ok, bad
    ok, bad = ok + bool(cond), bad + (not cond)
    print(("PASS " if cond else "FAIL ") + name)
read = lambda *p: io.open(_os.path.join(ROOT, *p), encoding="utf-8").read()
Q = ("lmonitor", "qt", "qml")

import lmonitor.engine as E
from lmonitor.hardware import hardware_layout as hl

# ---- 1. the drag in the preview
sp = read(*Q, "components", "ScenePreview.qml")
chk("preview: the page cannot take the drag over", "preventStealing: true" in sp and "onCanceled: box.dragging = false" in sp)

mq = read(*Q, "Main.qml")
chk("no Graph overlay tab; old links land on Overlay", '"Graph overlay": "Overlay"' in mq and not _os.path.exists(_os.path.join(ROOT, *Q, "pages", "HudPage.qml")))

# ---- 3. not a game
ign = E.SessionRecorder.IGNORE
chk("Surfshark and other VPNs are not games", all(x in ign for x in ("surfshark.exe", "nordvpn.exe", "protonvpn.exe", "expressvpn.exe")))
chk("game launchers and recorders are not games", all(x in ign for x in ("epicgameslauncher.exe", "battle.net.exe", "medal.exe", "rtss.exe")))
chk("lowercase names only", all(x == x.lower() for x in ign))

# ---- 4. fewer reported fans keep the family drawing
s = "asustek computer inc. asus tuf gaming f15 fx507zc4_fx507zc4"
chk("TUF F15 FX507ZC4: family drawing with 1, 2 or no fan reported",
    all(hl.chassis("laptop", s, fans=f)[:3:2] == ("asus-tuf-f15", "family") for f in (None, 1, 2)))
chk("more fans than the family has: neutral, 'reported'", hl.chassis("laptop", s, fans=3)[2] == "reported")

# ---- 5. Cooling test page
ct = read(*Q, "pages", "CoolingTestPage.qml")
i = ct.index('text: Tr.t("Name (optional)")')
chk("the hint inside the name field is not flipped twice", "transform" not in ct[i:i + 200] and ct.count("xScale: Tr.rtl ? -1 : 1") == 2)          # (two fields since 1.44.0: the name and the own word of a mark)
chk("saved tests: Select, pick, Delete with a question", all(x in ct for x in (
    'objectName: "coolSelect"', "page.togglePick(w)", 'objectName: "coolCmpMode"', "Qt.RightButton", 'text: "Select several tests"', 'objectName: "testMenu"', 'objectName: "coolDelete"', "tools.coolingDeleteMany(page.pickedList())", "ConfirmButton")))
tl = read("lmonitor", "qt", "tools.py")
chk("bridge: delete several", '@Slot("QVariantList")\n    def coolingDeleteMany(self, whens):' in tl.replace("\r\n", "\n"))
tmp = tempfile.mkdtemp()
c = E.CoolingTest.__new__(E.CoolingTest)
c.path = _os.path.join(tmp, "cooling_tests.json")
with open(c.path, "w", encoding="utf-8") as f:
    json.dump([{"when": 1.5, "name": "a"}, {"when": 2.25, "name": "b"}, {"when": 3.0, "name": "c"}], f)
c.delete([1.5, 3.0])
chk("engine: a list deletes those, keeps the rest", [x["name"] for x in c.load_all()] == ["b"])
c.delete(2.25)
chk("engine: one still works", c.load_all() == [])

# ---- 6. cooling over time: a week
CT = E.CoolingTrend
chk("first week against the last week, about 8 days to wait", (CT.EARLY_DAYS, CT.RECENT_DAYS, CT.NEED_DAYS) == (7, 7, 8))
hw = read(*Q, "pages", "HardwarePage.qml")
chk("no '6 weeks' or 'first month' left on Hardware", "6 weeks" not in hw and "first month" not in hw and "last month" not in hw)
lp = read(*Q, "yourpc", "LivePanel.qml")
chk("Home > System: one PC cooling row that opens its page",
    'objectName: "homeCooling"' in lp and 'title: "PC cooling"' in lp and lp[lp.index('objectName: "homeCooling"'):].split("onClicked")[1].startswith(': lp.Window.window.goTo("Cooling test")'))

# ---- Persian
fa = read(*Q, "Lmonitor", "fa.js")
need = ("Pick the tests to delete.", " test(s)?",
        "Hotter than in its first week", "A good comparison needs about 8 days of games: ")
miss = [k for k in need if ('"%s":' % k) not in fa]
chk("Persian texts %s" % (miss or ""), not miss)
chk("Persian: the insight pattern says first week", "hotter than in its first week\\.$/" in fa and "هفته‌ی اولش" in fa)

# ---- 7. Lite mode (the looks and the switches: test_phase101)
P = E.OverlayPresets
base = dict(E.Settings.DEFAULTS)
pz = read(*Q, "pages", "PersonalizePage.qml")
chk("Settings: Lite mode replaces Reduce transparency (same key)", 'title: "Lite mode for older PCs"' in pz and "Reduce transparency" not in pz and '"ui_solid"' in pz)
yp = read(*Q, "yourpc", "YourPcPage.qml")
chk("Lite mode: nothing moves on its own, 30 steps a second", 'property: "reduced"; value: page.cfg.ui_solid === true' in yp
    and 'self._b.settings.get("ui_solid") is True' in read("lmonitor", "qt", "bridge.py"))
c = E.Settings._clean(dict(base, ov_custom="bad", show_mode="hotkey", hud_mode="hotkey", hud_style="hud"))
chk("old / bad settings: what nothing reads any more goes away",
    c["ov_custom"] == {} and not {"show_mode", "hud_mode", "hud_style"} & set(c))
ov = read("lmonitor", "qt", "overlay.py")
chk("F9 is the app's own switch (the switch and the texts stay true)",
    "self.bridge.setOverlayOn(not OverlayPresets.is_on(self.b.settings.data))" in ov and "hold_until" not in ov and "hotkey_secs" not in ov)
chk("every overlay slides in from the nearest edge and out again",
    "class _Slide" in ov and "class OverlayHost(QObject, _Slide, _Drag, _Top)" in ov and "class HudHost(QObject, _Slide, _Drag, _Top)" in ov
    and ov.count("self._slide_in()") >= 2 and ov.count("self._slide_out()") >= 2 and "VK_F10" not in ov)
gh = read(*Q, "components", "GraphHud.qml")
chk("graph overlay: no gaming look at all", "gaming" not in gh.replace("live charts for gaming", "") and "Gaming HUD" not in fa)

# ---- 10. 1.41.0: the cooling test loads the processor at full power, the graphics card, or both
import tempfile as _tf, time
CT2 = E.CoolingTest
class _FL:
    def __init__(self): self.on = False; self.n = 0
    @property
    def running(self): return self.on
    def start(self, limit): self.on = True; self.n += 1
    def stop(self): self.on = False
_d = _tf.mkdtemp()
c2 = CT2(path=_os.path.join(_d, "a.json"), load=_FL(), gpu_load=_FL())
c2.start("g", "gpu", now=0)
chk("graphics card test: only the graphics load runs", c2.gpu_load.on and not c2.load.on and c2.kind == "gpu")
for s_ in range(0, CT2.DURATION + 1):
    c2.tick({"c_temp": None, "g_temp": 60 + min(s_, 100) / 10, "g_clk": 2400 - min(s_, 100), "g_pow": 95, "g_use": 99}, fans=[4000.0], now=s_)
r2 = c2.result
chk("graphics card test: its own score and words, no processor temperature needed",
    r2["kind"] == "gpu" and r2["gpu_score"] is not None and r2["score"] == r2["gpu_score"] and r2["verdict"].startswith("g_")
    and r2["gpu_max"] == 70 and r2["gclk_end"] == 2300 and r2["gpow_avg"] == 95 and r2["verdict"] in CT2.VERDICTS)
c3 = CT2(path=_os.path.join(_d, "b.json"), load=_FL(), gpu_load=_FL())
c3.start("b", "both", now=0)
chk("both: both loads run", c3.load.on and c3.gpu_load.on)
for s_ in range(0, CT2.DURATION + 1):
    c3.tick({"c_temp": 88, "c_clk": 3000, "g_temp": 70, "g_clk": 2300}, now=s_)
chk("both: the lower score counts, each part keeps its own", c3.result["cpu_score"] < c3.result["gpu_score"]
    and c3.result["score"] == c3.result["cpu_score"] and not c3.result["verdict"].startswith("g_"))
c3.start("b2", "both", now=0); c3.gpu_load.on = False; c3.tick({"c_temp": 70, "g_temp": 60}, now=2)
chk("both: a closed graphics window stops the test", c3.state == "stopped" and c3.reason == "error" and not c3.load.on)
c4 = CT2(path=_os.path.join(_d, "a.json"), load=_FL(), gpu_load=_FL())
c4.start("g2", "gpu", now=0)
for s_ in range(0, CT2.DURATION + 1):
    c4.tick({"g_temp": 65, "g_clk": 2400}, now=s_)
prev = c4.previous(c4.result)
chk("the result is compared with the last test of the same kind", prev is not None and prev["name"] == "g"
    and CT2.compare(prev, c4.result)["gpu_end"] is not None)
chk("old results without a kind count as processor tests", c4.previous({"kind": "cpu", "when": 9e12}) is None)
k = E.FmaKernel.code()
chk("the heavy loop: 112 multiply-adds, xmm6-15 saved and restored, ends with vzeroupper + ret (1.41.1)",
    k.startswith(bytes.fromhex("4881ECA8000000")) and k.endswith(bytes.fromhex("4881C4A8000000C5F877C3")) and len(k) < 4096)
import ctypes as _ct
_keep, _at = E.FmaKernel.data()
if E.FmaKernel.get():
    E.FmaKernel.get()(1000, _at)
chk("... it runs and its numbers stay small", all(abs(x) < 1000 for x in (_ct.c_float * 2048).from_address(_at)))
ld = E.CpuLoad5(); ld.start(3)
time.sleep(0.4)
chk("the processor load runs (heavy where the processor has AVX2) and stops", ld.running and ld.heavy in (True, False))
ld.stop()
chk("... and stops", not ld.running)
src2 = read("lmonitor", "engine", "coolingtest.py")
chk("graphics load: Lmonitor's own window, its own process, no console", '"--gpu-load"' in src2 and "creationflags=0x08000000" in src2)
gl = read("lmonitor", "qt", "gpuload.py")
chk("graphics load window: the game's card, ends with Lmonitor or its time", "QT_D3D_ADAPTER_INDEX" in gl and "_parent_alive(parent)" in gl and "time.monotonic() >= end" in gl)
chk("app: --gpu-load starts only the load window", 'if "--gpu-load" in sys.argv:' in read("lmonitor", "qt", "app.py"))
chk("the shader is compiled and ships beside the window", _os.path.exists(_os.path.join(ROOT, "lmonitor", "qt", "qml", "gpuload.frag.qsb"))
    and 'fragmentShader: "gpuload.frag.qsb"' in read(*Q, "GpuLoad.qml"))
cp = read(*Q, "pages", "CoolingTestPage.qml")
chk("page: choose, battery warning, time ring, phases, both parts live, rings for the score, against the last test",
    all(x in cp for x in ('objectName: "coolKinds"', 'o: "coolBattery"', "component Ring", 'objectName: "coolPhases"',
                          "component LivePart", 'objectName: "coolVsLast"', "[c || [], g || []]")))
need = ("Both", "Warming up", "Last minute", "left", "Only to compare", "Processor + graphics card",
        "The laptop is on its battery, so Windows makes it slower. Plug it in for a correct result.")
miss = [k for k in need if ('"%s":' % k) not in fa]
chk("Persian texts, cooling test %s" % (miss or ""), not miss)

# ---- 9. 1.41.0 fourth round, part two: the Sessions page
sp = read(*Q, "pages", "SessionsPage.qml")
pc = read(*Q, "components", "PlainChart.qml")
chk("chart: bands, drops and a dashed level line", "property var bands" in pc and "property var drops" in pc and "property real level: -1" in pc)
b = E.Backend if hasattr(E, "Backend") else None
bk = read("lmonitor", "backend.py")
chk("backend: day (both languages), tone against the game's usual, small line, chart marks",
    '"day_fa": self.day_name(s["start"], True)' in bk and 'se["tone"] = "good" if d >= 0.03 else "low" if d <= -0.03 else "same"' in bk
    and "def session_spark(self, sid, secs)" in bk and "drops=drops, heat=heat" in bk and '"tone": "none" if sm.get("avg_fps") is None' in bk)
need = ("Yesterday", "Compare", "Processor, hottest", "FPS fell suddenly", "Slowed by heat")
miss = [k for k in need if ('"%s":' % k) not in fa]
chk("Persian texts, Sessions %s" % (miss or ""), not miss)

print("\n%d passed, %d failed" % (ok, bad))
sys.stdout.flush()
_os._exit(1 if bad else 0)      # (a plain exit could meet the sensor library still loading in its thread)
