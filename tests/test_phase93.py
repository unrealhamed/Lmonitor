"""1.41.1, small fixes from the latest reference: step label, values left to right in Persian, how a cooling test stands
to the baseline in plain words, the share card's frame time from 0 with the typical frame, a calm temperature scale."""
import json, os as _os, re, sys
sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
import lmonitor.engine as E
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
Q = ("lmonitor", "qt", "qml")
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1
    else: bad += 1; print("FAIL " + name)
def read(*p):
    with open(_os.path.join(ROOT, *p), encoding="utf-8") as f: return f.read()
from PySide6.QtCore import QCoreApplication, QUrl
from PySide6.QtQml import QQmlEngine, QQmlComponent
app = QCoreApplication.instance() or QCoreApplication([])
en = QQmlEngine(); en.addImportPath(_os.path.join(ROOT, *Q))
c = QQmlComponent(en)
c.setData(b"""import QtQml
import Lmonitor
QtObject { function set(l) { Tr.lang = l } function val(v) { return Tr.val(v) } function t(v) { return Tr.t(v) } }""", QUrl.fromLocalFile(_os.path.join(ROOT, *Q, "x.qml")))
o = c.create()
if o is None: print(c.errorString())
from PySide6.QtCore import QMetaObject, Q_ARG, Q_RETURN_ARG, Qt
def call(f, v): return QMetaObject.invokeMethod(o, f, Qt.DirectConnection, Q_RETURN_ARG("QVariant"), Q_ARG("QVariant", v))
call("set", "fa")
bare = lambda s: re.sub("[\u200e\u200f\u2066-\u2069]", "", s)
v = call("val", "14 %")
chk("a percent stays left to right in Persian: %r" % v, v == "\u200e14%\u200e")
chk("... also inside a value", call("val", "5.2 GB (33 %)") == "\u200e5.2 GB (33%)\u200e")
chk("step label", bare(call("t", "Step 1 of 3")) == "گام 1 از 3")
call("set", "en")
chk("English: 14%, no marks; Step 1 of 3", call("val", "14 %") == "14%" and call("t", "Step 1 of 3") == "Step 1 of 3")

CS = E.CoolingSmart
B = {"when": 1, "kind": "gpu", "gpu_end": 77.0, "gclk_end": 2000, "gpow_avg": 90.0}
st = lambda **k: CS.standing(CS.relative(dict(B, when=2, **k), B))
chk("2 degrees cooler = the same as the baseline (it was 103%)", st(gpu_end=75.0)["tone"] == "same")
x = st(gpu_end=73.0)
chk("4 degrees cooler: 8%% better, good: %s" % x, (x["tone"], x["n"], x["text"][1]) == ("good", 8, "8% بهتر از اولین آزمون کارت گرافیک"))
x = st(gpu_end=80.0)
chk("3 degrees hotter: 6%% worse, warn: %s" % x, (x["tone"], x["n"]) == ("warn", 6))
chk("the first test is the baseline; an old one has no answer", CS.standing({"first": True, "score": 100})["tone"] == "base" and CS.standing(None) is None)
ck, cc, lp = read(*Q, "pages", "CoolingTestPage.qml"), read(*Q, "share", "CoolCard.qml"), read(*Q, "yourpc", "LivePanel.qml")
chk("no bare percent of the baseline is left", not any("rel.score" in t or "cool.score" in t for t in (ck, cc, lp)))
chk("one colour rule", all('=== "good" ? Tokens.good' in t and '=== "warn" ? Tokens.warn' in t for t in (ck, cc, lp)))
sc = read(*Q, "share", "ShareCard.qml")
chk("share card: from 0, the typical frame named", 'card.tr("Usual frame")' in sc and '[[0, "0"]' in sc and "ft_typ" in read("lmonitor", "backend.py"))
da = read(*Q, "pages", "Dashboard.qml")
chk("Classic temperatures: a scale and 20 degrees at least", "minSpan: wd.fit ? 20 : 0" in da and "wtr.range[1]" in da)
hw = read(*Q, "pages", "HardwarePage.qml")
i = hw.index("    function iso(t)"); k = hw.index("    function gb(v)")
def drive(lang):
    c = QQmlComponent(en)
    c.setData(("import QtQml\nimport Lmonitor\nQtObject { id: page\n" + hw[hw.index("    function driveName(m)"):k]
               + '\nfunction get(l) { Tr.lang = l; return page.driveTitle({model: "WD PC SN560 SDDPNQE-1T00-1102", size_gb: 954, letters: ["C:", "D:"]}) } }').encode(),
              QUrl.fromLocalFile(_os.path.join(ROOT, *Q, "y.qml")))
    x = c.create()
    if x is None: print(c.errorString())
    return QMetaObject.invokeMethod(x, "get", Qt.DirectConnection, Q_RETURN_ARG("QVariant"), Q_ARG("QVariant", lang))
L = lambda t: "\u2066" + t + "\u2069"
v = drive("fa"); chk("drive row, Persian: %r" % v, v.replace("\u200f", "") == "درایو\u00a0" + L("C") + " و " + L("D") + " · " + L("1 TB") + " · " + L("WD SN560"))
v = drive("en"); chk("drive row, English: %r" % v, v == "\u200e" + L("C") + " and " + L("D") + " · " + L("1 TB") + " · " + L("WD SN560"))
# the presets that are not chosen: from the window's readings, not dashes
from collections import namedtuple
from lmonitor.backend import Backend
VM = namedtuple("VM", "total used percent")
om = E.OverlayModel.__new__(E.OverlayModel); om.settings = {"net_unit": "bytes"}
b = Backend.__new__(Backend); b.overlay_model = om; b._pv_good = {}
b.telemetry = type("T", (), {"snap": {"g_use": 29, "g_temp": 42, "g_pow": 9.2, "g_clk": 345, "g_mem": [0.8, 8.0], "c_use": 18, "c_temp": 49,
    "c_pow": 13, "c_clk": 2709, "vm": VM(16 << 30, 4 << 30, 25), "sw": VM(8 << 30, 0, 0), "net_down": 1000, "net_up": 10}})()
out, _ = b.preview_texts({"g_use": ("30%", None), "g_pow": ("--", None), "__fans": "0 rpm"})
chk("tiles: power / clock / fans filled, the newer bar reading kept: %s" % out, out["g_pow"][0] == "9W" and out["g_clk"][0] == "345MHz" and out["c_pow"][0] == "13W"
    and out["g_use"][0] == "30%" and out["fans"][0] == "0 rpm" and not any("--" in v[0] for k, v in out.items() if k[:2] != "__"))
# the overlay over a game: one dash for a missing reading, never "N/A" / "--"
class St(dict):
    show = dict.fromkeys(E.Metrics.KEYS, True)
    data = property(lambda s: dict(E.Settings.DEFAULTS, **dict(s)))
b.fps, b.off_now = type("F", (), {"alive": True})(), set()
b.settings = St(order=E.Metrics.default_order()); b.value_hex = lambda: "#ffffff"; b.group_colors = lambda: {}
v = b.overlay_view({"fps": ("N/A", None), "avg": ("Avg N/A", None), "low": ("1%Low --", None), "ft": ("-- ms", None), "c_temp": ("49°C", None),
                    "fans": ("CPU -- · GPU 2700 rpm", None)}, simple=False)
it = {i["key"]: i for g in v["groups"] for i in g["items"]}
chk("bar: no N/A and no -- anywhere", not re.search("N/A|--", json.dumps(v, ensure_ascii=False)))
chk("bar: FPS / average / 1% Low / frame time are one dash without a unit", all((it[k]["value"], it[k]["unit"]) == ("—", "") for k in ("fps", "avg", "low", "ft"))
    and it["avg"]["tag"] == "avg" and it["low"]["tag"] == "1% Low")
chk("bar: real numbers stay, a silent fan is a dash", (it["c_temp"]["value"], it["c_temp"]["unit"]) == ("49", "°C") and it["fans"]["value"] == "CPU — · GPU 2700 rpm")
chk("card: the same dash", v["card"]["fps"] == "—" and v["card"]["ft"] == "—" and v["card"]["c_temp"] == "49°C")
# Home: the last cooling test is a row of "System", right after "PC cooling"; no temperature chart there
sysrows = lp[lp.index('Tr.t("System")'):]
order = [sysrows.index(t) for t in ('title: "Recent alerts"', 'title: "PC cooling"', 'title: "Last cooling test"', 'title: "Network"', 'title: "Last game session"')]
chk("Home: the rows in order", order == sorted(order))
chk("Home: no temperatures chart, no separate card", "homeHeat" not in lp and "PlainChart" not in lp and lp.count("LiveTrace {") == 1 and 'goTo("Cooling test")' in lp)
call("set", "fa"); chk("Persian: Not tested yet", bare(call("t", "No saved test")) == "آزمون ذخیره‌شده‌ای نیست"); call("set", "en")
sp = read(*Q, "components", "SearchPalette.qml")
chk("page search: a solid background like the menus", "fill: Tokens.menu" in sp and "glassStrong" not in sp)
ls = read(*Q, "yourpc", "LaptopScene.qml"); ll = read(*Q, "yourpc", "parts", "LeaderLabel.qml")
chk("Your PC labels: seven, at the old places; in a small window inside the case", ls.count("lx: 606; ex: 588;") == 7 and ls.count("LeaderLabel {") == 7 and "sc.cs[1] + 14 : 48" in ls and "(sc.cs[3] - 46) / 6 : 62" in ls)
chk("Your PC labels: open through the drawing's own signal, same rule for both", "function pick(l) { sc.picked(l.key, l.px, l.py + g.y) }" in ls
    and ls.count("can: sc.canOpen(key); onActivated: g.pick(this)") == 7 and "visible: sc.canOpen(modelData[0])" in ls)
chk("Your PC labels: hand, keyboard, small caps as before", "activeFocusOnTab: l.can" in ll and "Qt.Key_Space" in ll and "F.caps(l.name)" in ll and "font.letterSpacing: l.latin ? 1.2 : 0" in ll)
chk("Home rows: the two cooling titles keep one line", read(*Q, "yourpc", "LivePanel.qml").count("valueLow: true") == 2)
print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
