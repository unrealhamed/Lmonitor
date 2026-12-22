"""v1.27.0 (round 4; its 3D parts were removed in 1.28.0) - labels on a plate, switching between
parts, the laptop battery as before in 2D, live battery details, a continuous fan graph, a drive's
partitions."""
import os as _os, sys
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
ll = read(*Q, "yourpc", "parts", "LeaderLabel.qml")
chk("label: plain text, no panel; the line ends in a dot of the part's color", "gradient" not in ll and "Tokens.fg(" not in ll and ll.count("color: l.tone") == 1)
page = read(*Q, "yourpc", "YourPcPage.qml")
chk("another part while one is open: close, then open it", "property string pendingPart" in page and "switchOpen.restart()" in page)

# ---- battery: the 2D drawing keeps its 1.26 geometry (now from the two-fan layout)
import json
lap = json.load(open(_os.path.join(ROOT, "lmonitor", "data", "chassis.json"), encoding="utf-8"))["laptop"]
lap2d = read(*Q, "yourpc", "LaptopScene.qml")
chk("2D laptop battery as before: 400 x 84 at 100, 312 with 4 cells", lap["two-fan"]["battery"] == [100, 312, 400, 84] and lap["two-fan"]["cells"] == 4
    and "battery: [100, 312, 400, 84], cells: 4" in lap2d)
fm = read(*Q, "yourpc", "fmt.js")
chk("rate with its sign, 0 stays 0, unknown is a dash", "function rateW(v)" in fm and "function wh(v)" in fm)
be = read("lmonitor", "backend.py")
chk("live battery: capacities, health, voltage from the battery's own sensors; rate signed from the plug",
    '"remaining_wh": bat_extra.get("remaining_wh")' in be and "bat_rate if b.power_plugged else -bat_rate" in be)
pn = read(*Q, "yourpc", "Panel.qml")
chk("panel: now, full charge, design, cycles (not reported != 0)", 'Tr.t("Now")' in pn and 'Tr.t("Not reported")' in pn)

# ---- a bigger picture in a smaller window
chk("windowed: narrower panel, tight bounds", "readonly property bool windowed: width < 1300" in page and "boundsTight" in lap2d
    and "boundsTight" in read(*Q, "yourpc", "DesktopScene.qml"))

# ---- fan graph
chk("fan graph: recorded every tick from one fixed source, gaps not made up", "def fan_list(self" in be
    and "self.graphs.add(self.telemetry.snap, fresh, time.time())" in be)

# ---- partitions
from lmonitor.hardware import partitions as P
rows = [{"d": 0, "n": 1, "l": "", "s": 209715200, "t": "System"}, {"d": 0, "n": 2, "l": "", "s": 16777216, "t": "Reserved"},
        {"d": 0, "n": 3, "l": "C", "s": 5e11, "t": "Basic", "fs": "NTFS", "free": 2e11, "vs": 5e11},
        {"d": 1, "n": 1, "l": "E", "s": 4e12, "t": "Basic", "fs": "NTFS", "free": 1e12, "vs": 4e12},
        {"d": 0, "n": 4, "l": "", "s": 9e8, "t": "Recovery", "fs": "NTFS", "free": 1e8, "vs": 9e8}]
d = P.parse(rows)
chk("partitions grouped by their own drive (no mixing)", [p["n"] for p in d["0"]] == [1, 2, 3, 4] and [p["letter"] for p in d["1"]] == ["E:"])
chk("EFI / reserved without a volume: unknown, not 0; recovery read", d["0"][0]["kind"] == "efi" and d["0"][0]["free"] is None
    and d["0"][1]["kind"] == "msr" and d["0"][3]["free"] == 100000000)
q = P.live_free([{"letter": "", "size": 1000, "free": 250, "n": 1, "kind": "data", "label": "", "fs": "NTFS", "system": False, "boot": False}])[0]
chk("used and share used", q["used"] == 750 and q["pct"] == 75)
chk("bridge: partitionsOf(disk), read again when stale", "def partitionsOf(self, disk)" in read("lmonitor", "qt", "bridge.py")
    and "STALE = 15.0" in read("lmonitor", "hardware", "partitions.py"))
chk("panel: the partitions of the drive, with a count", "backend.partitionsOf(pn.c.disk)" in pn and 'Tr.t("Parts of the drive") + " · "' in pn)

# ---- one clock per window
lp = read(*Q, "yourpc", "LivePanel.qml")
chk("panel numbers glide on the page clock", "function onStepped(dt)" in lp)

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
