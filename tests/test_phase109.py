"""1.43.0, the audit of 2026-12-25: the lines on Graphs can be told apart, key names, "°C" alone in a Persian line, old overlay
settings, what the graph overlay reads, the fresh copy of a source run."""
import json, os as _os, re, sys, tempfile
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, _os.path.join(ROOT, "tools"))
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)
QML = _os.path.join(ROOT, "lmonitor", "qt", "qml")
rd = lambda *p: open(_os.path.join(QML, *p), encoding="utf-8").read()

from lmonitor.engine import Settings, Theme
from lmonitor.backend import Backend

# ================================================================ 1. Graphs: no two lines of one band look alike, whoever made the parts
def rgb(h): return [int(h[i:i + 2], 16) for i in (1, 3, 5)]
def far(a, b): return sum((x - y) ** 2 for x, y in zip(rgb(a), rgb(b))) ** 0.5
src = rd("pages", "GraphsPage.qml")
fix = dict(re.findall(r'\{key: "(\w+)", title: "[^"]+", unit: "\w+", color: "(#\w{6})"\}', src))
amd, other = re.search(r'key: "g_temp".*?redCard \? "(#\w{6})" : "(#\w{6})"', src).groups()
ram = re.search(r'color ram: light \? "(#\w{6})" : "(#\w{6})"', rd("Lmonitor", "Tokens.qml")).groups()          # light, dark: grey (1.43.0)
fans = re.findall(r"#\w{6}", re.search(r"fanColors: \[(.+?)\]", src).group(1))
worst = min(far(a, b) for i, a in enumerate(fans) for b in fans[i + 1:])
for cpu in ("amd", "intel", ""):
    for gpu in ("nvidia", "amd", "intel", ""):
        for light in (0, 1):
            c, g = Theme.brand(cpu, gpu, light)
            use = [c or ("#3B82F6"), g or ("#3DBE7B"), ram[1 - light]]
            temp = [fix["c_temp"], amd if gpu == "amd" else other, fix["g_hot"]]
            for band in (use, temp, [fix["c_pow"], fix["g_pow"]]):
                worst = min([worst] + [far(a, b) for i, a in enumerate(band) for b in band[i + 1:]])
            own = [(temp[0], use[0]), (fix["c_pow"], use[0]), (temp[1], use[1]), (fix["g_pow"], use[1]), (temp[0], fix["c_pow"]), (temp[1], fix["g_pow"])]
            worst = min([worst] + [far(a, b) for a, b in own])
chk("Graphs: the hot spot is not close to the red of the temperature", far(other, fix["g_hot"]) > 100)
chk("Graphs: lines of a band and of a part are far apart (nearest: %.0f)" % worst, worst > 50)

# ================================================================ 2. QML: key names and the text of a Persian page
_os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlComponent, QQmlEngine
app = QGuiApplication.instance() or QGuiApplication([])
eng = QQmlEngine(); eng.addImportPath(QML)
split = re.search(r"root\.cur\)\.split\((/.+?/)\)", rd("components", "KeyRow.qml")).group(1)
comp = QQmlComponent(eng)
comp.setData(("import QtQuick\nimport Lmonitor\nQtObject {\n"
              " function keys(k) { return k.split(%s).join('|') }\n"
              " function fa(s) { Tr.lang = 'fa'; return Tr.line(s) }\n}" % split).encode(), QUrl())
o = comp.create()
if o is None: print(comp.errorString())
from PySide6.QtCore import QMetaObject, Q_ARG, Q_RETURN_ARG, Qt
call = lambda f, a: QMetaObject.invokeMethod(o, f, Qt.DirectConnection, Q_RETURN_ARG("QVariant"), Q_ARG("QVariant", a))
chk("key caps: Ctrl | Shift | M", call("keys", "Ctrl+Shift+M") == "Ctrl|Shift|M")
chk("key caps: \"Num +\" stays one key", call("keys", "Num +") == "Num +" and call("keys", "Ctrl+Num +") == "Ctrl|Num +")
chk("a small + between the caps", 'visible: index > 0' in rd("components", "KeyRow.qml") and 'text: "+"' in rd("components", "KeyRow.qml"))
chk("\"°C\" alone keeps its order in a Persian line", "\u2066°C\u2069" in call("fa", "دما · °C"))
chk("... and with a number as before", "\u206639 °C\u2069" in call("fa", "دما 39 °C") and "\u206639°\u2069" in call("fa", "دما 39°"))

# ================================================================ 3. settings of 1.42.0: old looks nobody can change any more go, the rest stays
p = _os.path.join(_os.environ["APPDATA"], "Lmonitor", "settings.json")
_os.makedirs(_os.path.dirname(p), exist_ok=True)
old = {"palette": "neon", "look": "glass", "bg": "wine", "value_color": "amber", "weight": "normal", "label_weight": "normal", "hud_layout": "h",
       "alpha": 45, "card_size": 120, "overlay_key": "Num +", "hud_items": ["fps", "g_temp"], "alert_cpu": 96, "alert_gpu": 80, "ui_accent": "mint", "language": "fa"}
json.dump(old, open(p, "w", encoding="utf-8"))
s = Settings()
gone = ("palette", "look", "bg", "value_color", "weight", "label_weight", "hud_layout")
chk("1.42 -> 1.43: the old overlay looks are gone", not any(k in s.data for k in gone))
chk("1.42 -> 1.43: everything else is kept", all(s[k] == old[k] for k in ("alpha", "card_size", "overlay_key", "hud_items", "alert_gpu", "ui_accent", "language")))
chk("1.42 -> 1.43: only the unchanged limit moves", s["alert_cpu"] == 90)
_os.remove(p)

# ================================================================ 4. the graph overlay alone reads no network and no hot spot 4 times a second
b = Backend()
read = []
b._net_now = lambda: (read.append("net"), (1.0, 2.0))[1]
b.gpu.hot = lambda: (read.append("hot"), 60)[1]
b.gpu.read = lambda *a, **k: (10, 40, 5.0, 500, None)
type(b.gpu).available, keep = True, type(b.gpu).__dict__.get("available")
try:
    b.settings["hud_on"], b.settings["hud_window"] = True, 0
    b.graph_fast = False
    b.hud_tick(now=1000.0); b.hud_tick(now=1001.0)
    chk("overlay alone: no fast network / hot spot reading", read == [])
    b.graph_fast = True
    b.hud_tick(now=1002.0)
    chk("a page with live charts: both are read", set(read) == {"net", "hot"} if b.gpu.available else "net" in read)
finally:
    if keep is not None: type(b.gpu).available = keep
    else: del type(b.gpu).available
    b.close()

# ================================================================ 5. a source run starts with the user's own data of now
import dev
a, d = tempfile.mkdtemp(), tempfile.mkdtemp()
json.dump({"on": True, "hud_on": True, "language": "fa"}, open(_os.path.join(a, "settings.json"), "w"))
open(_os.path.join(a, "sessions.db"), "w").write("new"); open(_os.path.join(d, "sessions.db"), "w").write("old"); open(_os.path.join(a, "error.log"), "w").write("x")
dev.fresh_dev(d, a)
st = json.load(open(_os.path.join(d, "settings.json")))
chk("dev run: a new copy, overlays off, no log", open(_os.path.join(d, "sessions.db")).read() == "new" and st == {"on": False, "hud_on": False, "err_offer": False, "language": "fa"}
    and not _os.path.exists(_os.path.join(d, "error.log")))
chk("dev run: the user's own file is only read", json.load(open(_os.path.join(a, "settings.json"))) == {"on": True, "hud_on": True, "language": "fa"})
print(f"phase109: {ok} ok, {bad} failed")
sys.exit(1 if bad else 0)
