"""1.41.1, fixes from the second app reference: nice axis steps with their units, local 24-hour times, friendly monitor
names, previews without "N/A", the share card's clipped frame time, the noise rule and verdict of the cooling
comparison, honest endings of "Checking...", drive names, storage / battery bars of the PC check."""
import json, os as _os, re, sys, tempfile, time
_os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
import lmonitor.engine as E
from lmonitor.qt import displays
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
Q = ("lmonitor", "qt", "qml")
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1
    else: bad += 1; print("FAIL " + name)
def read(*p):
    with open(_os.path.join(ROOT, *p), encoding="utf-8") as f: return f.read()
CS = E.CoolingSmart

# ---- axis steps (components/scale.js, run by Qt's own JavaScript)
from PySide6.QtCore import QCoreApplication
from PySide6.QtQml import QJSEngine
app = QCoreApplication.instance() or QCoreApplication([])
js = QJSEngine()
src = re.sub(r"(?m)^\s*\.(pragma|import).*$", "", read(*Q, "components", "scale.js"))
err = js.evaluate(src)
chk("scale.js runs", not err.isError())
def ticks(lo, hi, opt):
    r = js.evaluate("JSON.stringify(nice(%r, %r, %s))" % (lo, hi, json.dumps(opt)))
    if r.isError(): print(r.toString()); return None
    return json.loads(r.toString())
for lo, hi, opt in ((0, 1.4, {"kind": "num"}), (0, 0.3, {"kind": "num"}), (0, 100, {"kind": "num"}), (43.2, 44.1, {"kind": "num"}), (0, 2.4e6, {"kind": "net"}),
                    (0, 900, {"kind": "net"}), (0, 1500, {"kind": "net"}), (0, 0, {"kind": "net"}), (0, 7300, {"kind": "num"})):
    r = ticks(lo, hi, opt)
    names = [t["t"] for t in r["ticks"]] if r else []
    chk("ticks %s..%s are unique: %s" % (lo, hi, names), len(names) >= 3 and len(set(names)) == len(names) and r["hi"] >= hi)

# ---- network usage: Windows' UTC stamps land in the local hour
NU = E.NetUsage
lt = time.localtime()
noon = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 12, 30, 0, 0, 0, -1))
import struct
ole = struct.pack("<d", noon / 86400.0 + 25569.0)      # an OLE date in UTC
chk("SRUM stamps are read as UTC and shown in local time", time.localtime(NU.ole_time(ole)).tm_hour == 12)

# ---- monitors
S = lambda *a: a                                    # (Qt's name, x, y)
two = [{"x": 0, "y": 0, "internal": True, "name": "B156HAN15.H"}, {"x": 1920, "y": 0, "internal": False, "name": "LG27GL850"}]
lab = displays.labels([S("B156HAN15.H", 0, 0), S("LG27GL850", 1920, 0)], two)
chk("the laptop's own panel and a real monitor name: %s" % lab, lab == ["Built-in display", "LG27GL850"])
lab = displays.labels([S("\\\\.\\DISPLAY1", 0, 0), S("B156HAN15.H", 1920, 0)], [])
chk("no part numbers when nothing is known: %s" % lab, lab == ["Display 1", "Display 2"])

# ---- the overlay's previews
from lmonitor.backend import Backend
src = read("lmonitor", "backend.py") + read(*Q, "components", "OverlayCard.qml") + read(*Q, "components", "GraphHud.qml")
chk("cards draw a dash, not two hyphens", "\\u2014" in read(*Q, "components", "OverlayCard.qml") and ".replace(/--/g" in read(*Q, "components", "GraphHud.qml"))
b = Backend.__new__(Backend)

# ---- the cooling test's comparison
A = {"cpu_end": 88.0, "clk_end": 3000}
v = lambda **k: CS.verdict(A, dict(A, **k))
chk("up to 2 °C / under 3 % = about the same", v(cpu_end=90.0)["tone"] == "same" and v(clk_end=3080)["tone"] == "same" and v(cpu_end=86.0)["tone"] == "same")
chk("cooler / hotter / slower", v(cpu_end=83.0)["tone"] == "good" and v(cpu_end=92.0)["tone"] == "warn" and v(clk_end=2700)["tone"] == "warn")
chk("cooler because slower is not 'better'", v(cpu_end=80.0, clk_end=2500)["tone"] == "same")
chk("different conditions: never green", CS.verdict(A, {"cpu_end": 70.0, "clk_end": 3000}, fair=False)["tone"] == "same")
chk("no temperature, no verdict", CS.verdict({}, {}) is None)
ss = read("lmonitor", "engine", "sessions.py")
chk("the same rule as Sessions", "SAME_FPS, SAME_TEMP, SAME_POW = 3.0, 2.0, 3.0" in ss and (CS.SAME_TEMP, CS.SAME_PCT) == (2.0, 3.0))
ct = read(*Q, "pages", "CoolingTestPage.qml")
chk("page: % of the baseline, dash for old tests, progress and end of the watching", 'page.vsText(modelData.rel); color: hot ? Tokens.danger : page.vsColor(modelData.rel)' in ct
    and "coolIdleBar" in ct and "idleWait >= 45" in ct and "coolVerdict" in ct)
ob = read(*Q, "components", "Onboarding.qml")
chk("first start: 'Checking...' ends", "waited >= 15" in ob and '"late"' in ob and '"off"' in ob)

# ---- PC check
G = E.PartGrades
r = G.build({"sessions": [], "drives": [{"name": "WD", "mount": "C:", "temp": None, "life": None, "free_pct": 20, "free_gb": 100.0, "total_gb": 500.0}],
             "fans": [["CPU fan", 2300], ["GPU fan", 2400]], "laptop": True, "battery_present": True, "battery": 82, "battery_wh": [73.8, 90.0], "history": []})
by = {p["key"]: p for p in r["parts"]}
txt = json.dumps(by, ensure_ascii=False)
chk("both fans written, not fan(s)", "2300 / 2400 rpm" in txt and "fan(s)" not in txt)
chk("storage has each drive's room, the battery its Wh", by["storage"]["bars"][0]["free_gb"] == 100.0 and by["battery"]["wh"] == [73.8, 90.0])
chk("one way to write percent", not re.search(r"\d %", txt))

# ---- Hardware, Sessions, What's New, intro
hw = read(*Q, "pages", "HardwarePage.qml")
m = re.search(r"    function driveName\(m\) \{.*?\n    \}", hw, re.S)
f = js.evaluate("(" + m.group(0).strip() + ")")
chk("drive names without part numbers", [js.evaluate("(%s)(%s)" % (m.group(0).strip(), json.dumps(x))).toString() for x in
    ("WD PC SN560 SDDPNQE-1T00-1002", "Samsung SSD 990 PRO 1TB", "SDDPNQE-1T00-1002")] == ["WD SN560", "Samsung 990 PRO 1TB", "SDDPNQE-1T00-1002"])
chk("All details sits in the parts card", 'objectName: "allDetails"' in hw and "Disclose" not in hw)
se = read(*Q, "pages", "SessionsPage.qml")
chk("Sessions: line for the frame time, green dot, arrows for Persian", "fill: !chartBox.ft" in se and "? Tokens.dim : page.d.off ? Tokens.warn : Tokens.good }" in se and "\\u2069  ←  \\u2066" in se)
wn = read(*Q, "components", "WhatsNew.qml")
chk("What's New runs from the right in Persian", "LayoutMirroring.enabled: Tr.rtl" in wn)
it = read(*Q, "intro2d", "Intro2D.qml")
chk("intro: the screen is dark, no white flash", "scr.bright" not in it and 'color: root.lt ? "#E9EDF2"' not in it)
sc = read(*Q, "share", "ShareCard.qml")
chk("share card: the frame time is cut at its top", "ft_top" in sc and "ft_max" in sc)
print("phase92: %d ok, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
