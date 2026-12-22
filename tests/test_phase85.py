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
from lmonitor import hardware_layout as hl

# ---- 1. the drag in the preview
sp = read(*Q, "components", "ScenePreview.qml")
chk("preview: the page cannot take the drag over", "preventStealing: true" in sp and "onCanceled: box.dragging = false" in sp)

# ---- 2. Overlay page: Style / Density only through the presets, graph overlay settings under Advanced
op = read(*Q, "pages", "OverlayPage.qml")
hs = read(*Q, "components", "HudSettings.qml")
mq = read(*Q, "Main.qml")
chk("no Style or Density rows", 'model: ["Bar", "Card"]' not in op and "backend.setDensity(" not in op)
chk("graph settings under Advanced, bar settings hidden for the Graph preset",
    "visible: page.advanced && page.isGraph" in op and "visible: page.advanced && !page.isGraph" in op)
chk("Graph 1 / Graph 2: preview, place and hotkey follow the pick",
    'backend.setHudSetting(page.hudN, "hud_pos"' in op
    and "page.hudN = i" in op)
chk("no 'Gaming HUD' style and no second place grid", "Gaming HUD" not in hs and "PosGrid" not in hs and '"hud_style"' not in hs)
chk("second graph overlay can be switched on there", 'backend.setHudSetting(1, "hud_on"' in hs)
chk("no Graph overlay tab; old links land on Overlay",
    "HudPage.qml" not in mq and '"Graph overlay": "Overlay"' in mq
    and not _os.path.exists(_os.path.join(ROOT, *Q, "pages", "HudPage.qml")))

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
chk("the hint inside the name field is not flipped twice", "transform" not in ct[i:i + 200] and ct.count("xScale: Tr.rtl ? -1 : 1") == 1)
chk("saved tests: Select, pick, Delete with a question", all(x in ct for x in (
    'objectName: "coolSelect"', "page.togglePick(w)", 'objectName: "coolDelete"', "tools.coolingDeleteMany(page.pickedList())", "ConfirmButton")))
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
chk("Home > System: one Cooling over time row that opens Hardware",
    'objectName: "homeCooling"' in lp and 'title: "Cooling over time"' in lp and lp.count('goTo("Hardware")') >= 2)

# ---- Persian
fa = read(*Q, "Lmonitor", "fa.js")
need = ("Settings for", "Show the second graph overlay", "A second graph overlay with its own charts and place.",
        "Picking numbers here makes the overlay your own (Custom).", "Pick the tests to delete.", " test(s) picked", " test(s)?",
        "Runs hotter than in its first week", "A fair comparison needs about 8 days of games: ",
        " game(s) in the last week, at the same power and load")
miss = [k for k in need if ('"%s":' % k) not in fa]
chk("Persian texts %s" % (miss or ""), not miss)
chk("Persian: the insight pattern says first week", "hotter than in its first week\\.$/" in fa and "هفته‌ی اولش" in fa)

# ---- 7. (third round) Custom preset, Dashboard name, two motion choices, Lite mode, Home's overlay box
P = E.OverlayPresets
base = dict(E.Settings.DEFAULTS)
cus = dict(base, ov_design="bar", hud_on=False, on=True, ov_preset="custom", show=E.Profiles.density_show("compact"))
chk("Custom is a preset of its own, kept even when its numbers equal Minimal's", P.current(cus) == "custom")
chk("picking Custom keeps the numbers (no 'show' written)", "show" not in P.values("custom", True) and P.values("custom", True)["ov_design"] == "bar")
chk("Custom is a saved preset name", E.Settings._clean(dict(base, ov_preset="custom"))["ov_preset"] == "custom")
chk("tiles: five, the card is called Dashboard", '{key: "custom", icon: "layers", title: "Custom"' in op and 'title: "Dashboard"' in op and 'title: "Card"' not in op
    and 'title: "Dashboard"' in read(*Q, "components", "Onboarding.qml"))
i = op.index('objectName: "barShows"')
chk("'What the bar shows' only with Custom, first under Advanced (1.41.0, fourth round)", 'visible: page.advanced && page.preset === "custom"' in op[i:i + 140] and op.index('objectName: "advanced"') < i < op.index("HudSettings {"))
pz = read(*Q, "pages", "PersonalizePage.qml")
chk("Settings: Lite mode replaces Reduce transparency (same key)", 'title: "Lite mode for older PCs"' in pz and "Reduce transparency" not in pz and '"ui_solid"' in pz)
yp = read(*Q, "yourpc", "YourPcPage.qml")
chk("Lite mode: nothing moves on its own, 30 steps a second", 'property: "reduced"; value: page.cfg.ui_solid === true' in yp
    and 'self._b.settings.get("ui_solid") is True' in read("lmonitor", "qt", "bridge.py"))
chk("Home: one box, overlay menu with bar / dashboard / graph switches",
    all(x in yp for x in ('objectName: "homeSwitches"', 'objectName: "homeOverlayMenu"', 'objectName: "homeOverlayList"',
                          'title: "Bar overlay"', 'title: "Dashboard overlay"', 'title: "Graph overlay"', 'goTo("Overlay")'))
    and 'Sw { label: "Graph overlay"' not in yp)
chk("bar and dashboard: one at a time", 'if (v) backend.setSetting("ov_design", "card"); backend.setSetting("on", v)' in yp
    and 'if (v) backend.setSetting("ov_design", "bar"); backend.setSetting("on", v)' in yp)
need = ("Dashboard", "Dashboard size", "The bar with the numbers you pick yourself.", "Overlays", "Bar overlay", "Dashboard overlay",
        "Overlay settings", "Lite mode for older PCs", "Lite mode is on: nothing moves on its own.",
        "Full: fans turn, air and heat move, as smooth as your screen.", "Live charts over the game.",
        "Custom: pick what the bar shows and how it looks under Advanced settings. Your picks stay saved when you try another overlay.")
miss = [k for k in need if ('"%s":' % k) not in fa]
chk("Persian texts, third round %s" % (miss or ""), not miss)

# ---- 8. fourth round: Custom keeps its numbers, F9 on / off with a slide, Advanced button, no gaming look
from copy import deepcopy
from lmonitor.backend import Backend
b = Backend()
b.settings.data.update(deepcopy(E.Settings.DEFAULTS))
b.set_overlay_preset("custom")
mine = {k: False for k in E.Metrics.KEYS}
for k in list(mine)[:3]:
    b.set_show(k, True); mine[k] = True
for k in list(mine)[3:]:
    b.set_show(k, False)
chk("Custom: the picks are kept in ov_custom", b.settings.data["ov_custom"] == mine)
b.set_overlay_preset("full")
chk("Full changes what the bar shows", b.settings.data["show"] != mine and b.overlay_preset() == "full")
b.set_overlay_preset("minimal"); b.set_overlay_preset("custom")
chk("back to Custom: its own picks come back (the user's bug)", b.settings.data["show"] == mine and b.overlay_preset() == "custom")
c = E.Settings._clean(dict(base, ov_custom="bad", f9_on="x", show_mode="hotkey", hud_mode="hotkey", hud_style="hud"))
chk("old / bad settings: no hidden-until-F9, no F10, one clean look, F9 allowed",
    c["ov_custom"] == {} and c["f9_on"] is True and c["show_mode"] == "always" and c["hud_mode"] == "always" and c["hud_style"] == "clean")
ov = read("lmonitor", "qt", "overlay.py")
chk("F9 is the app's own switch (the switch and the texts stay true)",
    "self.bridge.setOverlayOn(not OverlayPresets.is_on(self.b.settings.data))" in ov and "hold_until" not in ov and "hotkey_secs" not in ov)
chk("every overlay slides in from the nearest edge and out again",
    "class _Slide" in ov and "class OverlayHost(QObject, _Slide)" in ov and "class HudHost(QObject, _Slide)" in ov
    and ov.count("self._slide_in()") >= 2 and ov.count("self._slide_out()") >= 2 and "VK_F10" not in ov)
op = read(*Q, "pages", "OverlayPage.qml")
chk("page: one F9 row for every overlay, no 'See it now' / F10 / seconds",
    'objectName: "f9Row"' in op and 'backend.setSetting("f9_on", v)' in op and "tryReveal" not in op and "F10" not in op and "hotkey_secs" not in op)
chk("page: the box is called 'Choose your overlay'", 'Tr.t("Choose your overlay")' in op and "Start from a preset" not in op)
i = op.index('objectName: "barShows"')
chk("Custom: Position and Hotkey up top like the other presets, the bar's numbers and design under Advanced",
    op.index('objectName: "placeCard"') < op.index('objectName: "advanced"') < i < op.index('title: "Design"') and "id: designCol" in op and 'page.preset !== "custom"' not in op
    and 'if (modelData.key === "custom") page.advanced = true' in op)
chk("Advanced: a big button with an icon and what is inside", 'Tr.t("Advanced settings")' in op and 'name: "sliders"' in op and "Disclose" not in op)
hs = read(*Q, "components", "HudSettings.qml")
chk("graph overlay: Graph 1 / 2 is in Look", hs.index('title: "Look"') < hs.index('objectName: "hudPick"') and 'title: "Graph overlay"' not in hs)
gh = read(*Q, "components", "GraphHud.qml")
chk("graph overlay: no gaming look at all", "gaming" not in gh.replace("live charts for gaming", "") and "Gaming HUD" not in fa)
need = ("Choose your overlay", "Advanced settings", "F9 turns the overlay on and off", "Press F9 in a game: it slides in. Press it again: it slides out.",
        "Off: F9 does nothing. Use the switch at the top.", "Turns the overlay on and off in a game.", "Every overlay - it slides in and out",
        "Charts, how long they show, look, and a second graph overlay", "Design, screen, order, settings for each game and anti-cheat safe mode")
miss = [k for k in need if ('"%s":' % k) not in fa]
chk("Persian texts, fourth round %s" % (miss or ""), not miss)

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
                          "component LivePart", 'objectName: "coolVsLast"', "page.padded(page.d.gline)")))
need = ("Both", "Warming up", "Holding the load", "Last minute", "left", "not under load", "Against your last test", "Processor + graphics card",
        "Your laptop runs on its battery, so Windows holds its power back. Plug it in for a real result.")
miss = [k for k in need if ('"%s":' % k) not in fa]
chk("Persian texts, cooling test %s" % (miss or ""), not miss)

# ---- 9. 1.41.0 fourth round, part two: the Sessions page
sp = read(*Q, "pages", "SessionsPage.qml")
chk("report: Compare / Share / more at the top, beside the name", sp.index("id: headActs") < sp.index("id: verdictBox") < sp.index('objectName: "keyNumbers"')
    and 'label: page.comparing ? Tr.t("Stop comparing") : Tr.t("Compare")' in sp and "// ---- actions\n" not in sp)
chk("report: one coloured line, the key numbers with the hottest temperatures",
    "page.toneColor" in sp and "columns: width < 520 ? 2 : 4" in sp and '"Hottest"' in sp and "page.rep.c_max" in sp and "page.rep.g_max" in sp)
chk("report: drops, 1% low and heat on the chart", "drops: chartBox.temps ? [] : (chartBox.ch.drops || [])" in sp and "bands: chartBox.ch.heat || []" in sp
    and "level: chartBox.temps || chartBox.ft || !page.known(page.rep.low1) ? -1" in sp)
chk("report: noticed and what would help apart, the note behind an i", sp.count("ListGroup {") >= 3 and "Show the measurements" not in sp and "page.tipOpen" in sp)
chk("list: day headers, coloured FPS, a small line (upright in Persian)", "row.newDay" in sp and "page.fpsTone(row.se.tone)" in sp and "id: spark" in sp
    and "Math.max(300, Math.min(420, page.width * 0.31))" in sp and "property real top" not in sp)
chk("compare: its result shows right under the buttons that start it (not at the end of a long report)",
    sp.index("id: headActs") < sp.index("id: cmpBox") < sp.index("id: verdictBox") and "Card {                                           // ---- comparison" not in sp
    and "page.reload(); flick.contentY = 0" in sp)
pc = read(*Q, "components", "PlainChart.qml")
chk("chart: bands, drops and a dashed level line", "property var bands" in pc and "property var drops" in pc and "property real level: -1" in pc)
b = E.Backend if hasattr(E, "Backend") else None
bk = read("lmonitor", "backend.py")
chk("backend: day (both languages), tone against the game's usual, small line, chart marks",
    '"day_fa": self.day_name(s["start"], True)' in bk and 'se["tone"] = "good" if d >= 0.03 else "low" if d <= -0.03 else "same"' in bk
    and "def session_spark(self, sid)" in bk and "drops=drops, heat=heat" in bk and '"tone": "none" if sm.get("avg_fps") is None' in bk)
need = ("Yesterday", "Compare", "Processor, hottest", "Graphics, hottest", "Sharp drop", "Slowed by heat", "What the bar shows, its design, screen, order and more")
miss = [k for k in need if ('"%s":' % k) not in fa]
chk("Persian texts, Sessions %s" % (miss or ""), not miss)

print("\n%d passed, %d failed" % (ok, bad))
sys.stdout.flush()
_os._exit(1 if bad else 0)      # (a plain exit could meet the sensor library still loading in its thread)
