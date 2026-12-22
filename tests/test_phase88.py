"""1.41.0 - PC check refinements
- the full scan is a header button with the last scan's time; it also runs by itself (once a day, after an update,
  never during a game); its findings go into the matching part card or "Good to know"
- no 0-100 health score anywhere (page, Home, saved report, What's New)
- one sentence that follows the worst grade; cards worst first, C highlighted, why + one action for B / C,
  a labelled trend, the legend always in the header; letters A / B / C in Latin in both languages
- cooling over time: a progress bar while it learns; battery: no card when Windows never gives its capacity;
  storage: free space, temperature and wear when the drive reports them"""
import io, os as _os, sys, re, time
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

cool = [{"c_temp": [0, 70], "g_temp": [0, 65], "ram": [0, 60]} for _ in range(5)]
hot = cool[:-1] + [{"c_temp": [0, 97], "g_temp": [0, 65], "ram": [0, 60]}]
base = {"sessions": hot, "cooling": {}, "tests": [], "fans": [], "laptop": False,
        "drives": [{"name": "SSD", "health": "Healthy", "used": 3, "temp": 41}, {"name": "C:", "mount": "C:", "free_pct": 45}]}
r = G.build(base)
chk("one sentence that follows the worst grade", r["verdict"][0] == "One thing needs attention: the processor gets very hot."
    and r["verdict"][1].startswith("یک چیز را باید ببینی"))
chk("cards worst first (C, B, A, no data)", [p["grade"] for p in r["parts"]] == sorted([p["grade"] for p in r["parts"]], key=lambda g: G.ORDER[g])
    and r["parts"][0]["key"] == "cpu")
cpu = r["parts"][0]
chk("a C card says why, in plain words, with one action", cpu["why"][0] == "It reached 97 °C. That is as hot as it may get." and cpu["action"] == "cooling_test")
chk("every card's chart has a label in both languages", all(p["chart"] and len(p["chart"]) == 2 and p["chart"][1] for p in r["parts"])
    and cpu["chart"][0] == "Hottest temperature, last 5 games")
chk("A cards have no why / action", all(p["why"] is None and p["action"] is None for p in r["parts"] if p["grade"] == "A"))
st = next(p for p in r["parts"] if p["key"] == "storage")
txt = " ".join(l[0] for l in st["lines"])
chk("storage: free space, wear and temperature when the drive reports them", "Free space: 45%" in txt and "3% of its life is used" in txt and "Temperature: 41 °C" in txt)
chk("storage: a hot drive (70 °C+) is B", G.storage([{"name": "SSD", "health": "Healthy", "temp": 72}], [])["grade"] == "B")
chk("storage: almost full -> 'Free up space'", G.storage([{"name": "SSD", "health": "Healthy"}, {"name": "C:", "mount": "C:", "free_pct": 5}], [])["action"] == "storage")
chk("memory low -> 'See what uses memory'", G.ram([dict(c, mem_status="low") for c in cool])["action"] == "slow_check")
# battery
bn = G.build(dict(base, laptop=True, battery_present=True, battery=None, history=[]))
chk("battery never reported: no card, a note instead", bn["battery_note"] is True and "battery" not in [p["key"] for p in bn["parts"]])
bh = G.build(dict(base, laptop=True, battery_present=True, battery=None, history=[{"day": "2026-12-01", "batt": 88}]))
chk("battery reported before but not today: the card stays (not enough data today)", bh["battery_note"] is False
    and next(p for p in bh["parts"] if p["key"] == "battery")["grade"] is None)
# the scan's findings
scan = [{"id": "disks", "area": "Storage", "sev": "warn", "title": "A drive reports a problem"},
        {"id": "pagefile", "area": "Memory", "sev": "notice", "title": "Page file is small", "open": "sysdm"},
        {"id": "gpu_nvidia", "area": "Drivers", "sev": "notice", "title": "Graphics driver: NVIDIA"},
        {"id": "ev_other", "area": "Event Log", "sev": "notice", "title": "Other errors in Windows' list"},
        {"id": "startup", "area": "Startup", "sev": "info", "title": "Programs that open with Windows"},
        {"id": "power", "area": "Power", "sev": "ok", "title": "Power plan"}]
rs = G.build(dict(base, scan=scan))
by = {p["key"]: p for p in rs["parts"]}
chk("scan findings go into their part: a warning = C, a notice = B", by["storage"]["grade"] == "C" and by["ram"]["grade"] in ("B", "C")
    and by["gpu"]["grade"] == "B")
chk("a finding with a Windows page gets 'Open settings'", by["ram"]["action"] == "open:sysdm")
chk("the rest go to 'Good to know' (no 'ok' items)", [i["id"] for i in rs["extra"]] == ["ev_other", "startup"])
chk("no data at all: one plain sentence", G.build({})["verdict"][0].startswith("Not enough data yet"))

# ---- the full scan by itself
from lmonitor.backend import Backend
class FakeScanner:
    def __init__(self, when): self.when, self.running, self.started, self.version = when, False, 0, 0
    def start(self): self.started += 1; self.running = True; return True
class FakeSettings:
    def __init__(self, v): self.data = {"scan_ver": v}; self.changed = []
    def note_change(self, k): self.changed += k
class FakeSessions:
    cur = None
def bk(when, ver, game=False, up=999):
    b = Backend.__new__(Backend)
    b.scanner, b.settings, b.sessions, b.safe_active = FakeScanner(when), FakeSettings(ver), FakeSessions(), False
    if game: b.sessions.cur = {"pid": 1}
    b._started = time.monotonic() - up
    return b
now = 2_000_000_000.0
b = bk(now - 3600, E.AppInfo.VERSION)
chk("scanned an hour ago on this version: no new scan", b.auto_scan_tick(now) is False and b.scanner.started == 0)
b = bk(now - 25 * 3600, E.AppInfo.VERSION)
chk("a day old: it scans by itself", b.auto_scan_tick(now) is True and b.scanner.started == 1)
b = bk(now - 3600, "1.40.4")
chk("after an update: it scans once, and remembers the version", b.auto_scan_tick(now) is True and b.settings.data["scan_ver"] == E.AppInfo.VERSION
    and "scan_ver" in b.settings.changed)
b = bk(None, "", game=True)
chk("never during a game", b.auto_scan_tick(now) is False and b.scanner.started == 0)
b = bk(None, "", up=30)
chk("not in the first minutes after Lmonitor starts", b.auto_scan_tick(now) is False)
b = bk(None, "")
b.auto_scan_tick(now); b.scanner.running = False
chk("looked at once a minute at most", b.auto_scan_tick(now + 10) is False and b.scanner.started == 1)
chk("the setting is cleaned like the others", E.Settings._clean(dict(E.Settings.DEFAULTS, scan_ver=5))["scan_ver"] == ""
    and "scan_ver" in E.Settings.EXTRA_KEYS)
br = read("lmonitor", "qt", "bridge.py")
chk("the worker thread asks every few seconds (no UI call from that thread)", "                    b.auto_scan_tick()\n" in br.replace("\r\n", "\n")
    and "if b.auto_scan_tick()" not in br)

# ---- no 0-100 score anywhere
rp = read(*Q, "pages", "ReportsPage.qml")
yp = read(*Q, "yourpc", "YourPcPage.qml")
be = read("lmonitor", "backend.py")
rep = read("lmonitor", "engine", "reports.py")
chk("no score on the page, Home, the saved report or the dashboard data",
    "hasScore" not in rp and "Health score" not in rp and "page.st.score" not in yp and "Health score</h2>" not in rep
    and '"score": cls.score(issues)' not in rep and 'out["score"] = sc["value"]' not in be and '"status": {"score"' not in be)
chk("Home's PC check row follows the worst grade", '"Needs attention", "B": "Keep an eye on it", "A": "Fine"' in be)
chk("What's New no longer speaks of a check score", "PC check score" not in read("lmonitor", "engine", "appinfo.py"))

# ---- the page
chk("the grade banner holds Full scan and the last scan's time (1.41.1)", rp.index('objectName: "pcVerdict"') < rp.index('Tr.t("Last check: ")') < rp.index('objectName: "fullScan"') < rp.index('objectName: "pcCooling"')
    and "property Component acts" not in rp)
chk("order: the sentence, cooling, the parts, then Good to know, then 'slowing right now'",
    rp.index('objectName: "pcVerdict"') < rp.index('objectName: "pcCooling"') < rp.index('objectName: "pcParts"')
    < rp.index('objectName: "goodToKnow"') < rp.index('Tr.t("Is something slowing your PC down right now?")'))
chk("C cards highlighted, B / C why + action", 'visible: modelData.grade === "C"' in rp and "page.both(modelData.why)" in rp and "page.act(modelData.action)" in rp)
chk("the legend always in the 'Part by part' header", 'Tr.t("A = fine · B = keep an eye on it · C = needs attention · – = not enough data yet")' in rp)
chk("grade letters are never translated", "text: modelData.grade || \"–\"" in rp and 'text: page.worst || "–"' in rp)
chk("the small charts are labelled", "page.both(modelData.chart)" in rp)
chk("cooling: a progress bar while it learns", 'objectName: "coolProgress"' in rp and 'Tr.t("of")' in rp)
chk("battery note when it is never reported", 'objectName: "batteryNote"' in rp)
chk("the report can still be saved", 'tools.repSave("html")' in rp and 'tools.repSave("json")' in rp and "tools.repOpen()" in rp)
chk("only the design system's colours", not re.search(r'"#[0-9A-Fa-f]{3,8}"', rp))
fa = read(*Q, "Lmonitor", "fa.js")
chk("Persian legend: the user's words, Latin letters",
    '"A = fine · B = keep an eye on it · C = needs attention · – = not enough data yet": "A = خوب · B = زیر نظر · C = نیاز به توجه · – = داده‌ی کافی نیست"' in fa)
need = ("Full check", "Run the 5-minute test", "See what uses RAM", "Free up space", "Open settings", "Keep an eye on it", "of", "days",
        "Battery: Windows does not say how healthy this battery is, so it has no grade.", "The full check runs by itself once a day.",
        "Nothing else needs your attention.", "No full check yet. It runs by itself, or press \"Full check\" at the top.")
miss = [k for k in need if ('"%s":' % k.replace('"', '\\"')) not in fa]
chk("Persian texts %s" % (miss or ""), not miss)
fe = read("docs", "FEATURES.md")
chk("FEATURES: auto scan, no score, where findings go", "اسکن خودکار" in fe and "بدون امتیاز ۰ تا ۱۰۰" in fe and "یافته‌های اسکن" in fe)

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
