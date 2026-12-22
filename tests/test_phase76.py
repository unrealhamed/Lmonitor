"""v1.40.0 - the new design in the app: grouped sidebar, Back, search, glass panels, your own
combined chart (lines, hidden lines, range saved), Settings (was Personalize), Reduce
transparency, Hardware parts list with live readings, readable accent colors, the TUF F15 pipes."""
import os as _os, sys, json, re
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))
import lmonitor.engine as E

bad = []
def chk(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        bad.append(name)
def read(*p):
    return open(_os.path.join(ROOT, *p), encoding="utf-8").read()
Q = ("lmonitor", "qt", "qml")

# ---- version and What's new
chk("version 1.40.x or newer", E.AppInfo.VERSION.startswith(("1.40.", "1.41.", "1.42.")))
e = [x for x in E.WhatsNew.ENTRIES if x["version"] == "1.40.0"][0]
fa = read(*Q, "Lmonitor", "fa.js")
chk("What's new 1.40.0 kept, three slides (1.40.1 to 1.42.0 above it)", E.WhatsNew.ENTRIES[6] is e and len(e["slides"]) == 3)
chk("What's new in Persian", all('"%s":' % sl["title"] in fa and '"%s":' % sl["text"] in fa for sl in e["slides"]))
art = read(*Q, "components", "WhatsNewArt.qml")
chk("What's new animations", all('art.kind === "%s"' % sl["art"] in art for sl in e["slides"]))

# ---- settings: new keys are cleaned
T = E.Theme
s = E.Settings()
s.data.update(graph_lines=["c_temp", "c_temp", 5, "x" * 200], graph_off="bad", graph_secs=42, ui_solid="yes")
c = s._clean(dict(s.data))
chk("graph_lines: strings, no doubles", c["graph_lines"] == ["c_temp"])
chk("graph_off / graph_secs / ui_solid fall back", c["graph_off"] == [] and c["graph_secs"] == 0 and c["ui_solid"] is False)
c2 = s._clean(dict(s.data, graph_lines=[], graph_secs=300, ui_solid=True))
chk("empty chart gets the default lines; a saved 5 min becomes 1 min; solid kept", c2["graph_lines"] == ["c_temp", "g_temp"]
    and c2["graph_secs"] == 60 and c2["ui_solid"] is True)
chk("new keys are saved", all(k in E.Settings.EXTRA_KEYS for k in ("graph_lines", "graph_off", "graph_secs", "ui_solid")))

# ---- colors
chk("three modes", T.UI_MODES == ("dark", "light", "auto"))
chk("auto follows Windows", T.ui_colors("auto", "blue")["light"] == T.windows_light())
glass, solid = T.ui_colors("dark", "blue"), T.ui_colors("dark", "blue", True)
chk("glass panels see-through, solid ones opaque", len(glass["card"]) == 9 and len(solid["card"]) == 7)
def lum(h):
    f = lambda x: x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4
    r, g, b = (f(int(h[i:i + 2], 16) / 255) for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b
def con(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)
chk("text on every accent readable (the approved colors: 2.8:1 or more)", all(con(T.ui_colors(m, a[0])["accentText"], T.ui_colors(m, a[0])["accent"]) >= 2.8
    for m in ("dark", "light") for a in T.UI_ACCENTS))

# ---- the window
main = read(*Q, "Main.qml")
chk("groups in the sidebar, Settings at the foot", all('key: "%s"' % k in main for k in ("home", "hw", "graphs", "ovl", "ses", "tools"))
    and "footGroup" in main)
chk("Back: button, Alt+Left, mouse back button", "goBack()" in main and '"Alt+Left"' in main and "Qt.BackButton" in main)
chk("search with Ctrl+K", '"Ctrl+K"' in main and "SearchPalette" in main)
chk("old names still open the right page", '"Personalize"' in main and '"Home"' in main)
chk("Hardware part opens Your PC with it", "function openPart(" in main and "it.open(win.wantPart" in main)
chk("no prototype controls", not re.search(r"prototype|demo data|simulat", main, re.I))
# ---- Settings page
st = read(*Q, "pages", "PersonalizePage.qml")
chk("Settings: language, home, start with Windows, intro, mode, accent, transparency, size, motion",
    all(x in st for x in ('"language"', '"home_style"', "setAutostart", '"intro"', '"ui_mode"', "uiAccents", '"ui_solid"', "uiScales", '"motion"')))
chk("Personalize is Settings in Persian", '"Personalize": "تنظیمات"' in fa and '"Settings": "تنظیمات"' in fa)
# ---- Graphs
gp = read(*Q, "pages", "GraphsPage.qml")
chk("Graphs: lines saved, hidden lines, range saved", all(x in gp for x in ('"graph_lines"', '"graph_off"', '"graph_secs"')))
chk("Graphs: one scale per unit", "lanes" in gp and "laneScale" in gp)
chk("Graphs: honest empty states", all(x in gp for x in ('"No sensor data"', '"No game in front"')))
# ---- Hardware
hw = read(*Q, "pages", "HardwarePage.qml")
chk("Hardware: parts from the detected layout, live readings, missing = —", "backend.hardwareLayout" in hw
    and "backend.setYourPcOpen(true)" in hw and "backend.setYourPcOpen(false)" in hw and '"—"' in hw)
chk("Hardware: layout says family / reported / estimated", all(x in hw for x in ('"family"', '"reported"', "Estimated:")))
# ---- Classic Home
dash = read(*Q, "pages", "Dashboard.qml")
chk("Classic: state from real readings, tiles open the part, every drive", "page.mood" in dash and "Window.window.openPart(tl.part)" in dash
    and "page.drives" in dash and '"—"' in dash)
from lmonitor.backend import Backend
chk("dashboard lists every drive", '"drives": [{"mount"' in read("lmonitor", "backend.py"))
# ---- the TUF F15 map
ch = json.loads(read("lmonitor", "data", "chassis.json"))["laptop"]["asus-tuf-f15"]
chk("TUF F15: six heat pipes (one loops under each fan), fins at the back corners", len(ch["pipes"]) == 6 and ch["pipes"][5].startswith("M572,100") and ch["fins"] == [[64, 60, 108, 28], [428, 60, 108, 28]])
chk("TUF F15: pipes bend (curves)", all("Q" in p for p in ch["pipes"]))
# ---- warnings the user can switch off (Hardware) and their limits
a = E.Alerts()
a.configure(["fps"], 90, 80)
chk("Alerts.configure: groups off, limits set", "fps" in a.off and a.cpu_hot == 90 and a.gpu_hot == 80)
a.configure(["nope"], 500, 10)
chk("Alerts.configure: unknown groups dropped, limits kept in range",
    "nope" not in a.off and E.Alerts.CPU_RANGE[0] <= a.cpu_hot <= E.Alerts.CPU_RANGE[1] and E.Alerts.GPU_RANGE[0] <= a.gpu_hot <= E.Alerts.GPU_RANGE[1])
d = E.Settings.DEFAULTS
chk("settings: alerts_off / alert_cpu / alert_gpu", d.get("alerts_off") == [] and d.get("alert_cpu") == 96 and d.get("alert_gpu") == 88)
chk("Hardware: a switch per warning and the two limits", all(x in hw for x in ('"alerts_off"', '"alert_cpu"', '"alert_gpu"')))
# ---- Home: the tiles' three numbers stay on one line at fixed places; the laptop parts are strong in light mode
lpq, lsq = read(*Q, "yourpc", "LivePanel.qml"), read(*Q, "yourpc", "LaptopScene.qml")
chk("GPU / CPU tiles: fixed places, from the left in Persian too", "nums.width * [0, 0.28, 0.58][index]" in lpq and "Tr.rtl ? nums.width - at - width : at" in lpq and "Flow {" not in lpq)
chk("laptop drawing: one set of strong light colors", "sc.partFace" in lsq and "Tokens.ypBody" in lsq and "ypDie" in read(*Q, "Lmonitor", "Tokens.qml"))
pq = read(*Q, "yourpc", "Panel.qml")
chk("CPU and GPU panels name their own fan's speed", 'stat(Tr.t("GPU fan"), chipFan("GPU"))' in pq and 'stat(Tr.t("CPU fan"), chipFan("CPU"))' in pq)
chk("session chart: a moment without new frames is joined, a long pause is not", "b - j <= root.bridge" in read(*Q, "components", "PlainChart.qml"))
chk("maps: leaving one part never puts out the light of the next", all('else if (hoverPart === part) hovered("")' in read(*Q, "yourpc", f) and "sc.hovered(containsMouse" not in read(*Q, "yourpc", f) for f in ("LaptopScene.qml", "DesktopScene.qml")))
# ---- the pages made like the approved design (no page header, lists, scene previews)
pg = {n: read(*Q, "pages", n + ".qml") for n in ("About", "ReportsPage", "StoragePage", "OptimizerPage", "NetUsagePage", "OverlayPage")}
pg["HudPage"] = read(*Q, "components", "HudSettings.qml")   # 1.41.0: under Overlay > Advanced
chk("pages: no old page header left", not any("PageHeader {" in t for t in pg.values()))
chk("About: logo, updates, data and privacy list", all(x in pg["About"] for x in ("logo.png", '"Updates"', '"Your data and privacy"', "backend.clearHistory()")))
chk("PC check: the slowing check, the full scan and the part cards (1.41.0: no score ring)",
    all(x in pg["ReportsPage"] for x in ("tools.slowCheck()", "tools.repScan()", 'objectName: "pcParts"')) and "id: ring" not in pg["ReportsPage"])
chk("Storage: drives, caches, folders and files side by side", all(x in pg["StoragePage"] for x in ("tools.storClean(", "tools.storScanFolders()", "tools.storScanLarge()", '"Biggest folders"')))
chk("Optimizer: presets in a row, toggles, power plan", all(x in pg["OptimizerPage"] for x in ("id: presets", "tools.optStartup(", "tools.optPower(", "tools.optUndo(")))
chk("Network usage: days, parts of the day, programs", all(x in pg["NetUsagePage"] for x in ("dayList", "partsRow", "page.d.apps")))
chk("Overlays: game picture preview and place grid", "PosGrid" in pg["OverlayPage"] and "hud_pos" in pg["OverlayPage"]
    and "ScenePreview" in pg["OverlayPage"] and "HudSettings {" in pg["OverlayPage"])
chk("Overlays: more options keep every setting", all(x in pg["OverlayPage"] for x in ('"safe_mode"', '"profiles_on"', '"f9_on"', '"monitor"'))
    and all(x in pg["HudPage"] for x in ('"hud_monitor"', '"hud_motion"', '"hud_window"', "backend.resetHud(")))
# ---- third pass: the approved design page by page
chk("all thirteen icons of the shell and pages exist", all('"%s"' % k in read(*Q, "Lmonitor", "icons.js") for k in ("home", "chip", "graph", "overlay", "game", "sliders", "gear", "search", "chev", "back", "bell", "net", "disk")))
names = set(re.findall(r'"(\w+)": "M', read(*Q, "Lmonitor", "icons.js")))
used = set()
for d in ("pages", "components", "yourpc"):
    for f in _os.listdir(_os.path.join(ROOT, *Q, d)):
        if f.endswith(".qml"):
            used |= set(re.findall(r'\bicon: "(\w+)"', read(*Q, d, f)))
chk("every icon named in a page is drawn %s" % sorted(used - names), used and not (used - names))
chk("page controls sit on the title's line", "content.item.acts" in main and all("property Component acts" in read(*Q, "pages", n + ".qml") for n in ("OverlayPage", "SessionsPage", "NetUsagePage")))
from lmonitor.qt.overlay import OverlayHost
chk("nine places, old names kept", [OverlayHost.place_of(p) for p in ("left", "center", "right", "ml", "mc", "br")] == [(0, 0), (.5, 0), (1, 0), (0, .5), (.5, .5), (1, 1)]
    and {"left", "center", "right", "ml", "mc", "mr", "bl", "bc", "br", "custom"} == set(E.Settings.POS) and len(E.Hud.POS) == 10)
# the two slow warnings: once a day, can be switched off
a = E.Alerts(); a.drive_free = 0.05; a.batt_health = 60
snap = {}
chk("drive almost full and battery wear are reported once", sorted(x["key"] for x in a.check(snap, None, now=1e9)) == ["batt_worn", "disk_full"] and not a.check(snap, None, now=1e9 + 5))
a = E.Alerts(); a.drive_free = 0.05; a.batt_health = 60; a.configure(["disk", "batt"])
chk("... and not when switched off or fine", not a.check(snap, None, now=1e9))
a = E.Alerts(); a.drive_free = 0.4; a.batt_health = None
chk("... nor with enough room / an unknown battery", not a.check(snap, None, now=1e9))
# Windows game settings: both ways, put back by undo (a fake registry)
class FakeReg(E.Reg):
    d = {}
    @classmethod
    def get(cls, h, p, n): return cls.d.get((h, p, n))
    @classmethod
    def set(cls, h, p, n, v, kind): cls.d[(h, p, n)] = (v, kind)
    @classmethod
    def delete(cls, h, p, n): cls.d.pop((h, p, n), None)
real = E.Reg; E._patch("Reg", FakeReg)
moused = []; real_now, E.GameSettings.mouse_now = E.GameSettings.mouse_now, classmethod(lambda cls: moused.append(1))
G = E.GameSettings
M = G.MOUSE
FakeReg.d = {("HKCU", M, "MouseSpeed"): ("1", "sz"), ("HKCU", M, "MouseThreshold1"): ("6", "sz"), ("HKCU", M, "MouseThreshold2"): ("10", "sz")}
start = dict(FakeReg.d)
chk("mouse acceleration on is read as on", G.state("mouse", G.read("mouse")) is True)
before = G.apply("mouse")
chk("switched off, written as text", G.state("mouse", G.read("mouse")) is False and FakeReg.d[("HKCU", M, "MouseSpeed")] == ("0", "sz") and moused)
G.restore(before)
chk("undo puts the mouse values back", FakeReg.d == start)
chk("a setting Windows does not have is not shown", G.state("hags", G.read("hags")) is None and G.state("fso", G.read("fso")) is True)
before = G.apply("fso", good=False)
chk("the other way round too, and back to not set", G.state("fso", G.read("fso")) is False and (G.restore(before) or not [k for k in FakeReg.d if "FSE" in k[2]]))
E._patch("Reg", real); E.GameSettings.mouse_now = real_now
o = E.Optimizer(None)
o.plans = [{"guid": E.PowerManager.BALANCED, "name": "Balanced", "active": False}, {"guid": "x", "name": "Silent", "active": False}, {"guid": "y", "name": "Turbo", "active": True}]
chk("presets use the plans this PC has", o.preset_steps("gaming") == [] and o.preset_steps("quiet")[0][0] == "Power plan: Turbo -> Silent" and o.preset_steps("battery") == [] and o.preset_note("battery"))
# ---- no other operating system named in the new files
new = main + st + gp + hw + read(*Q, "components", "Card.qml") + read(*Q, "components", "Wallpaper.qml") + "".join(pg.values()) \
    + read(*Q, "components", "GameScene.qml") + read(*Q, "components", "ScenePreview.qml") + read(*Q, "components", "PosGrid.qml")
# the words are kept rot13 here, so this file does not name them either
import codecs
words = [codecs.decode(w, "rot13") for w in ("znp ?bf", "nccyr", "yvdhvq tynff", "fna senapvfpb")]
chk("no other system's name in the new files", not re.search("|".join(words), new, re.I))
chk("new QML imports are kept by the build", "QtQuick.Shapes" in read("tools", "trim_build.py") or "Shapes" in read("tools", "trim_build.py"))

# ---- an update over an older version: no page file of the old one may stay (it was loaded instead of the new one)
iss = open(_os.path.join(ROOT, "installer", "Lmonitor.iss"), encoding="utf-8-sig").read()
chk("installer removes the old pages first", 'Type: filesandordirs; Name: "{app}\\_internal\\lmonitor\\qt\\qml"' in iss
    and iss.index("[InstallDelete]") < iss.index("[Files]"))
print("\n%d failed" % len(bad) if bad else "\nall passed")
sys.exit(1 if bad else 0)
