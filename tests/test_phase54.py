"""v1.23.1 - live usage panel, the three switches on Home, real ASUS fan speeds, and the
"Export for AI analysis" file of a session."""
import os as _os, sys, tempfile, json, getpass
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)
def read(*p): return open(_os.path.join(ROOT, *p), encoding="utf-8").read()
Q = ("lmonitor", "qt", "qml")

import lmonitor.engine as E
from lmonitor import backend as BK

# ---- network adapter kind
chk("adapter kind: Wi-Fi (71) / Ethernet (6)", E.IF_KIND[71] == "Wi-Fi" and E.IF_KIND[6] == "Ethernet")
chk("old IfInfo rows still work (kind defaults to '')", E.IfInfo("a", 1, 2, True, 100, True).kind == "")

# ---- ASUS fans: the driver's answer -> RPM
class FakeFans(E.AsusFans):
    answers = {}
FakeFans._tried, FakeFans._h, FakeFans._present = True, 1, None
FakeFans._status = classmethod(lambda cls, dev: cls.answers.get(dev))
FakeFans.answers = {0x00110013: 0x10016, 0x00110014: 0x10000, 0x00110031: 0}
chk("present fans found once (bit 16)", [n for n, _ in FakeFans.fans()] == ["CPU", "GPU"])
chk("speed in hundreds of RPM; 0 = standing still", FakeFans.read() == [("CPU", 2200), ("GPU", 0)])
FakeFans.answers[0x00110013] = 0x10000 | 5000
chk("an impossible value is skipped", FakeFans.read() == [("GPU", 0)])
class NoAsus(E.AsusFans):
    pass
NoAsus._tried, NoAsus._h, NoAsus._present = True, None, None
chk("not an ASUS laptop: nothing, no error", NoAsus.read() == [] and NoAsus.available() is False)
be = read("lmonitor", "backend.py")
chk("live data uses ASUS fans when the sensor library has none", "af = AsusFans.read()" in be and '"fan_names": fan_names' in be)
chk("the fan chart (Graphs) too", 'out = [(n + " fan", int(r)) for n, r in AsusFans.read()]' in be)
lap = read(*Q, "yourpc", "LaptopScene.qml")
chk("a fan reported at 0 stands still; unknown turns evenly", "rpm <= 0 ? 0" in lap and "rpm === undefined || rpm === null ? 0.55" in lap)

# ---- live panel data
chk("network: adapter kind + today's total (kept in netmeter.db)", '"today": self._yp_today' in be and "self.net_meter.slots(midnight)" in be)
chk("system drive for the disk row", '"system_drive": sysd' in be)
chk("network history for the 60 s chart", '"down": [v for v in list(h["net_down"])[-62:]]' in be)
chk("last session has its length, 1% low and start", '"low1": sm.get("low1")' in be and '"start": it.get("start")' in be)

page = read(*Q, "yourpc", "YourPcPage.qml")
lp = read(*Q, "yourpc", "LivePanel.qml")
# 1.40.0: live usage, the parts and the system next to the drawing; the part's details when one is open
chk("Home shows the live panel, part details when a part is open", "LivePanel {" in page and 'showLive: page.openPart === ""' in page)
chk("the live panel lists the parts and opens them", all(k in lp for k in ('p: "ram"', 'p: "fans"', 'p: "pipes"', 'p: "battery"', 'p: "board"', "lp.pick(modelData)", "page.open(p, -1, -1)")))
chk("the switches on Home (1.41.0: overlay + Start with Windows in a box, the graph overlay in its menu)", page.count("Sw {") == 1 and "MenuRow {" in page and "property Component acts" in page and 'backend.setHudSetting(0, "hud_on", v)' in page
    and "backend.setAutostart(v)" in page)
chk("panel: cards, RAM, warnings, network, disk, last session",
    all(k in lp for k in ('name: "GPU"', 'name: "CPU"', 'title: "RAM"', 'title: "Recent alerts"',
                          'title: "Network"', 'title: "Disk"', '"Last game session"')))
chk("CPU / GPU cards show the load (1.24.0: design M, a line of the last minute)", "LiveTrace {" in lp and "Math.round(gu.v * lp.countK)" in lp)
chk("numbers glide in 300 ms (on the page clock since 1.27.0)", "gl.k + dt / 0.3" in lp)
chk("every small chart of the window is the one LiveLine", "LiveLine {" in read(*Q, "components", "LiveTrace.qml"))
chk("small window: the page scrolls, panel below", "interactive: page.narrow" in page)

# ---- Export for AI analysis
d = tempfile.mkdtemp()
st = E.SessionStore(_os.path.join(d, "s.db"))
sm = {"game": "game.exe", "start": 1764000000.0, "duration": 600, "avg_fps": 120.0, "low1": 90.0,
      "apps": [{"name": "chrome.exe", "cpu": 3.0}], "driver": "617.42"}
smp = {"t": [1764000000.0, 1764000002.0], "fps": [120.0, None], "c_temp": [70.0, 71.0], "g_plim": [False, True]}
sid = st.save(sm, smp)
chk("samples come back", st.samples(sid)["c_temp"] == [70.0, 71.0])
b = BK.Backend.__new__(BK.Backend)
b.session_store = st
b.settings = {"game_names": {}, "language": "en"}
class Inf: windows = "Windows 11"; letter_disk = {}
class Tel: info = Inf()
b.telemetry = Tel()
b._layout = {"kind": "laptop", "cpu": {"name": "Intel Core i7", "cores": 14, "threads": 20}, "gpu": {"name": "RTX"}, "ram": {}, "drives": []}
txt = b.session_ai_text(sid, "fa")
chk("a ready question first (answer in Persian for a Persian user)", txt.startswith("# Lmonitor game session") and "Answer in Persian" in txt)
chk("hardware, summary, programs, readings", all(k in txt for k in ("## This PC", "Intel Core i7", "## Summary", "chrome.exe", "```csv")))
chk("readings as CSV from 0 s, empty = no reading", "0.0,120.0,70.0" in txt and "2.0,,71.0,1" in txt)
chk("no user name / PC name", getpass.getuser() not in txt.split("```csv")[0] or getpass.getuser() in ("game",))
p = b.session_ai_export(sid, folder=d)
chk("file written as .md", p.endswith(".md") and _os.path.exists(p) and open(p, encoding="utf-8").read() == b.session_ai_text(sid))
chk("Sessions: button + where the file went", "tools.sessionAiExport(page.sel)" in read(*Q, "pages", "SessionsPage.qml")
    and "def sessionAiExport" in read("lmonitor", "qt", "tools.py"))

# ---- Persian, What's new, version
fa = read(*Q, "Lmonitor", "fa.js")
chk("Persian texts", all('"%s":' % k in fa for k in ("Live usage", "Last game session", "Export for AI analysis",
                                                    "stopped: the laptop is cool", "Real fan speeds on ASUS laptops")))
e = next(x for x in E.WhatsNew.ENTRIES if x["version"] == "1.23.1")
chk("What's new 1.23.1", len(e["slides"]) == 3)
chk("version 1.23.1 or newer", tuple(map(int, E.AppInfo.VERSION.split("."))) >= (1, 23, 1))

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
