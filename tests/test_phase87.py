"""1.41.0 - Overlay page previews and the PC check redesign
- Overlay: the large preview at the overlay's real size against the screen; every preset tile shows its own real
  overlay (OverlayBar / OverlayCard / GraphHud) with live numbers; a new wallpaper made by the app (GameScene),
  only in the design system's colours
- PC check: cooling over time on top (verdict, month by month, the cooling test), then one graded card per part
  (A / B / C or not enough data) made only from what Lmonitor keeps (PartGrades), then the checks as before"""
import io, os as _os, sys, re, tempfile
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
G = E.PartGrades

# ---- 1. Overlay page
gs = read(*Q, "components", "GameScene.qml")
chk("wallpaper: drawn by the app, only the design system's colours (but the dark ground of a game, also in light mode)",
    "Canvas {" in gs and re.findall(r'"#[0-9A-Fa-f]{3,8}"', gs) == ['"#0E131A"'] and "Tokens.accent" in gs)
chk("wallpaper: painted again when the accent / light-dark change (nothing moves otherwise)",
    all(x in gs for x in ("onC1Changed: requestPaint()", "onLightChanged: requestPaint()", "onBaseChanged: requestPaint()")) and "Timer" not in gs
    and "FrameAnimation" not in gs)
chk("wallpaper: no road / hills picture any more", "road" not in gs.lower().split("1.40.0")[0] and "hills" not in gs.split("(1.40.0")[0])
sp = read(*Q, "components", "ScenePreview.qml")
chk("preview: real size against the screen, and a no-drag mode for tiles", "property bool realScale" in sp and "root.width / root.screenW" in sp
    and "enabled: root.draggable" in sp)
op = read(*Q, "pages", "OverlayPage.qml")
chk("one small card under the tiles: the place and F9, no large preview (1.41.1)", "CornerPreview" not in op and op.index("id: tileScene") < op.index("id: placeCard") < op.index("PosGrid {") < op.index("id: f9Row"))
chk("each preset tile shows its real overlay", all(x in op for x in ("id: tileScene", "draggable: false", "tileMin", "tileFull", "tileCustom",
                                                                    "OverlayCard { still: true; model:", "info: backend.sampleHuds[0]; animate: false")))
chk("tiles: each preset's own numbers (1.41.1: fixed samples)", all("backend.sampleBars." + k in op for k in ("minimal", "full", "custom", "card")))
chk("presets / Advanced behave as before", 'onClicked: { backend.setOverlayPreset(modelData.key); if (modelData.key === "custom") page.advanced = true }' in op
    and 'objectName: "advanced"' in op)
br = read("lmonitor", "qt", "bridge.py")
chk("bridge: no live preset models any more; the samples only with settings", "presetModels" not in br and "setOverlayPageOpen" not in br
    and "self.settingsChanged.connect(self.refreshSamples)" in br)
be = read("lmonitor", "backend.py")
chk("backend: overlay_view can draw another set of numbers", "def overlay_view(self, texts, show=None):" in be)

# ---- 2. grades: only from data Lmonitor keeps
def ses(c=None, g=None, ram=None, **kw):
    s = {"c_temp": [None, c], "g_temp": [None, g], "ram": [None, ram]}
    s.update(kw)
    return s
none = G.build({"sessions": [], "cooling": {}, "tests": [], "drives": [], "fans": [], "laptop": False})["parts"]
chk("no data at all: every part says 'not enough data' (no grade)", all(p["grade"] is None for p in none) and
    sorted(p["key"] for p in none) == ["cpu", "fans", "gpu", "ram", "storage"])
cool = [ses(70, 65, 60) for _ in range(5)]
r = {p["key"]: p for p in G.build({"sessions": cool, "cooling": {}, "tests": [], "drives": [], "fans": [], "laptop": False})["parts"]}
chk("cool sessions: processor / graphics / memory A, with a trend", r["cpu"]["grade"] == "A" and r["gpu"]["grade"] == "A" and r["ram"]["grade"] == "A"
    and r["cpu"]["trend"] == [70] * 5)
hot = cool[:-1] + [ses(97, 65, 60)]
chk("a processor at 95 °C+ in a recent game: C, and it says why", G.chip("cpu", hot, {}, [], {})["grade"] == "C"
    and any("as hot as it may get" in l[0] for l in G.chip("cpu", hot, {}, [], {})["lines"]))
warmish = [ses(89, 84, 60) for _ in range(5)]
chk("usually hot (88 / 83 °C): B", G.chip("cpu", warmish, {}, [], {})["grade"] == "B" and G.chip("gpu", warmish, {}, [], {})["grade"] == "B")
thr = [ses(80, 70, 60, cpu_status="possible") for _ in range(2)] + cool
chk("slowed down from heat in 2 games: C (only with trusted temperatures)", G.chip("cpu", thr, {}, [], {})["grade"] == "C"
    and G.chip("cpu", [dict(x, c_approx=True) for x in thr], {}, [], {})["grade"] == "A")
gthr = [ses(70, 70, 60, limit={"thermal": 0.2})] + cool
chk("graphics card: the driver's heat flag once: B", G.chip("gpu", gthr, {}, [], {})["grade"] == "B")
chk("cooling over time 6° warmer: C; 3-6°: B", G.chip("cpu", cool, {"status": "warmer", "diff": 7}, [], {})["grade"] == "C"
    and G.chip("cpu", cool, {"status": "warmer", "diff": 4}, [], {})["grade"] == "B")
vs = lambda k, tone, n=0: {"kind": k, "rel": {"vs": {"tone": tone, "n": n, "text": ["x", "x"]}}}
chk("cooling test against the baseline: same A, 20 % worse C (1.41.1); it also grades with no games",
    G.chip("cpu", [], {}, [vs("cpu", "warn", 25)], {})["grade"] == "C" and G.chip("gpu", [], {}, [vs("gpu", "same")], {})["grade"] == "A")
chk("an old graphics driver (last full scan): B at most", G.chip("gpu", cool, {}, [], {"driver_old": True})["grade"] == "B")
low = [ses(70, 65, 85, mem_status="low") for _ in range(2)] + cool
chk("memory ran low in 2 games: C; once: B", G.ram(low)["grade"] == "C" and G.ram(low[1:])["grade"] == "B")
chk("drives: unhealthy C, healthy A, 20 % life B, no report = not enough data",
    G.storage([{"name": "SSD", "health": "Unhealthy"}], [])["grade"] == "C" and G.storage([{"name": "SSD", "health": "Healthy"}], [])["grade"] == "A"
    and G.storage([{"name": "SSD", "health": "Healthy", "life": 20}], [])["grade"] == "B" and G.storage([], [])["grade"] is None)
chk("drives: under 10 % free: C (one rule, 1.42.0)", G.storage([{"name": "SSD", "health": "Healthy"}, {"name": "C:", "mount": "C:", "free_pct": 5}], [])["grade"] == "C")
chk("fans: graded only from cooling over time", G.fans([("CPU", 2500)], {}, [])["grade"] is None
    and G.fans([("CPU", 2500)], {"cpu": {"status": "warmer", "diff": 7}}, [])["grade"] == "C"
    and G.fans([("CPU", 2500)], {"cpu": {"status": "same", "diff": 1}}, [])["grade"] == "A"
    and G.fans([], {}, [])["lines"][0][0].startswith("Not enough data"))
chk("battery (laptops only): 80 %+ A, 60-79 B, under 60 C, unknown = not enough data",
    G.battery(85, [])["grade"] == "A" and G.battery(70, [])["grade"] == "B" and G.battery(50, [])["grade"] == "C" and G.battery(None, [])["grade"] is None
    and "battery" in [p["key"] for p in G.build({"laptop": True, "battery_present": True, "battery": 90})["parts"]]
    and "battery" not in [p["key"] for p in G.build({"laptop": False, "battery": 90})["parts"]])
chk("every line in both languages", all(len(l) == 2 and l[0] and l[1] for p in r.values() for l in p["lines"]))
d = tempfile.mkdtemp()
h = E.PartsHistory(_os.path.join(d, "ph.json"))
h.add(90, 40, now=0); h.add(89, 39, now=10); h.add(88, 38, now=90000)
pts = h.load()
chk("daily history: one point a day (the newest of the day kept)", len(pts) == 2 and pts[0]["batt"] == 89 and pts[1]["batt"] == 88)
chk("storage / battery trends come from that history", G.battery(88, pts)["trend"] == [89, 88] and G.storage([{"name": "S", "health": "Healthy"}], pts)["trend"] == [39, 38])
src = read("lmonitor", "engine", "reports.py")
code = "\n".join(l for l in src[src.index("class PartGrades"):].splitlines() if not l.strip().startswith("#"))
chk("grading reads only (no sensor, process or setting touched there)", not any(x in code for x in ("psutil", "subprocess", "powercfg", "SetWindow", "open(self.path, \"w\"") ))

# ---- 3. PC check page
rp = read(*Q, "pages", "ReportsPage.qml")
chk("page: cooling over time first, then the parts, then the checks", rp.index('objectName: "pcCooling"') < rp.index('objectName: "pcParts"')
    < rp.index('objectName: "goodToKnow"') < rp.index('Tr.t("Is something slowing your PC down right now?")'))
chk("cooling card: verdict, chart by month / week, the cooling test and compare buttons", all(x in rp for x in (
    "page.cool.title", "page.cool.labels", 'objectName: "pcCoolTest"', 'objectName: "pcCoolCompare"', 'goTo("Cooling test")')))
chk("part cards: grade, plain lines, a small trend; 'not enough data' when missing", all(x in rp for x in (
    "modelData.grade || \"–\"", "page.both(modelData)", "bare: true", 'Tr.t("Not enough data yet")')))
chk("all the existing checks and actions stay", all(x in rp for x in ("tools.slowCheck()", "tools.repScan()", 'tools.repSave("html")', 'tools.repSave("json")',
                                                                      "tools.repOpen()", "tools.diagOpen(", "page.extra")))
chk("no new nav item (PC check stays under Tools)", read(*Q, "Main.qml").count('src: "pages/ReportsPage.qml"') == 1)
chk("only the design system's colours on the page", not re.search(r'"#[0-9A-Fa-f]{3,8}"', rp))
chk("cards: as many columns as fit (1.41.1)", "Math.floor((width + 14) / 374)" in rp and "n % c === c - 1" in rp)
pc = read(*Q, "components", "PlainChart.qml")
chk("charts: names for points (months) and a bare small trend", "property var labels" in pc and "property bool bare" in pc)
chk("backend: the parts and cooling over time on the page, worked out at most every 30 s",
    "PartGrades.build(self.part_facts())" in be and "self.cooling_summary()" in be and "now - getattr(self, \"_parts_t\", -99) >= 30" in be)
fe = read("docs", "FEATURES.md")
chk("the grading rules are written in FEATURES.md", "قانون‌های نمره (`PartGrades`" in fe and "پس‌زمینه‌ی پیش‌نمایش" in fe)
fa = read(*Q, "Lmonitor", "fa.js")
need = ("Compare before and after cleaning", "Part by part", "A = fine · B = keep an eye on it · C = needs attention · – = not enough data yet", "Not enough data yet",
        "The graph grows day by day.", "The graph grows as you play.", "Memory (RAM)", "Storage", "Fans", "Battery", "Take a cooling test")
miss = [k for k in need if ('"%s":' % k) not in fa]
chk("Persian texts %s" % (miss or ""), not miss)

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
