"""Home's map for the page on the phone (1.45.0): phone_map.json.

LmonitorCore starts "Lmonitor.exe --job phone-map" when a phone asks for the map and the file is older than the last look at the
hardware. The same QML as in the window is loaded without a window, once in dark and once in light, and written down as shapes
(qml/phone/MapOut.qml). So the phone shows the same map in every detail, and a change of the map needs no second drawing.

{"app", "hw", "bounds", "boxes", "can", "vents", "n": [shape], "fans": [{x, y, r, m, p, n}], "glows", "heat"}; every colour is
"dark|light", a colour of the accent is "@", a text is {"en", "fa"}."""
import json
import os
import re

COLOR = re.compile(r"^#[0-9a-f]{6}([0-9a-f]{2})?$")
ACCENT = "#010203"                              # a colour nobody uses: the phone puts the person's own accent in its place


def merge(dark, light):
    """Both looks in one: the same shapes, two colours."""
    if isinstance(dark, dict):
        if set(dark) != set(light):             # a shape that only one look fills: "" = nothing there
            both = {k: dark.get(k, light.get(k)) for k in {**dark, **light}}
            return {k: merge(dark[k], light[k]) if k in dark and k in light else "%s|%s" % (dark.get(k, "#00000000"), light.get(k, "#00000000")) if isinstance(v, str) and COLOR.match(v) else v
                    for k, v in both.items()}
        return {k: {"en": dark[k], "fa": light[k]} if (k == "t" and dark.get("k") == "t" or k == "note") and dark[k] != light[k] else merge(dark[k], light[k]) for k in dark}
    if isinstance(dark, list):
        if len(dark) != len(light):
            raise ValueError("the two looks differ: %d and %d shapes" % (len(dark), len(light)))
        return [merge(a, b) for a, b in zip(dark, light)]
    if isinstance(dark, str) and COLOR.match(dark) and dark != light:
        return dark + "|" + light
    if isinstance(dark, str) and dark.startswith(ACCENT):
        return "@" + dark[7:]
    return dark


def facts(hw):
    """What the phone says about the parts: no serial numbers, no more than the map itself shows."""
    keep = {"cpu": ("name", "model", "brand"), "gpu": ("name", "vendor", "discrete"), "battery": ("health",)}
    out = {k: {q: (hw.get(k) or {}).get(q) for q in v} for k, v in keep.items() if hw.get(k)}
    ram = hw.get("ram") or {}
    out["ram"] = {"total": ram.get("total_gb"), "sticks": [s.get("gb") for s in ram.get("sticks") or []], "slots": ram.get("slots")}
    out["drives"] = [{k: d.get(k) for k in ("id", "kind", "size_gb", "letters", "media")} for d in hw.get("drives") or [] if d.get("kind") != "usb"]
    out["board"], out["psu"] = (hw.get("system") or {}).get("board"), (hw.get("psu") or {}).get("model") or (hw.get("psu") or {}).get("name")
    return dict(out, kind=hw.get("kind"))


def draw(hw, live=None):
    """The map of this hardware as one dict. Shows no window: the scene is only read. (Qt runs on Windows' own platform here, as in the
    window: the installed program has no other, see KEEP_PLUGINS in tools/trim_build.py.)"""
    from PySide6.QtCore import QMetaObject, QObject, Qt, QUrl, Q_ARG, Q_RETURN_ARG, Slot
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlComponent, QQmlEngine
    from PySide6.QtQuick import QQuickItem  # noqa: F401  (the types of the scene)
    from lmonitor.engine import Theme
    app = QGuiApplication.instance() or QGuiApplication(["lmonitor"])
    qml = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qml")

    class Nobody(QObject):                      # the scene speaks to `backend` only when it is used
        @Slot(str)
        def copyText(self, _t):
            pass
    eng, nobody = QQmlEngine(), Nobody()
    eng.addImportPath(qml)
    eng.rootContext().setContextProperty("backend", nobody)

    kept = []

    def make(path, **props):
        c = QQmlComponent(eng, QUrl.fromLocalFile(os.path.join(qml, *path.split("/"))))
        o = c.createWithInitialProperties(props)
        if o is None:
            raise RuntimeError("; ".join(e.toString() for e in c.errors()))
        kept.append((c, o))                     # (the component goes on owning what it made)
        return o
    reader = make("phone/MapOut.qml")

    def call(name, *args):
        reader_args = [Q_ARG("QVariant", a) for a in args]
        return QMetaObject.invokeMethod(reader, name, Qt.ConnectionType.DirectConnection, Q_RETURN_ARG("QVariant"), *reader_args)
    looks = []
    for mode, lang in (("dark", "en"), ("light", "fa")):
        call("words", lang)
        call("theme", {k: v for k, v in Theme.ui_colors(mode).items() if not k.startswith("accent")}, ACCENT)
        scene = make("yourpc/%s.qml" % ("DesktopScene" if hw.get("kind") == "desktop" else "LaptopScene"), hw=hw, live=live or sample(hw))
        for _ in range(5):
            app.processEvents()
        looks.append(json.loads(call("read", scene)))
        scene.deleteLater()
        app.processEvents()
    out = merge(*looks)
    for x in [out] + out["fans"]:
        x["n"] = [n for n in x["n"] if n["k"] not in "pr" or any(k in n for k in ("f", "g", "s"))]
    return dict(out, hw=facts(hw))


def sample(hw, fans=()):
    """Readings that make every part of the map appear: each fan is there, the battery is full (the phone draws its real charge)."""
    n = max(2, len((((hw.get("chassis") or {}).get("laptop") or {}).get("fans")) or []))
    return {"fans": [3000] * n, "fan_full": 6000, "fan_channels": [{"name": f, "rpm": 3000, "confirmed": True} for f in fans], "battery": {"pct": 100, "plugged": True}, "cpu": {"temp": 60, "use": 20}, "gpu": {"temp": 60, "use": 20}, "drives": {}, "ram": {"used": 8, "total": 16}}


def run(live=None):
    from lmonitor.engine import AppInfo, CoolingTest, PartGrades, Paths, write_file
    with open(os.path.join(Paths.CFG_DIR, "hardware_layout.json"), encoding="utf-8") as f:
        hw = json.load(f)["layout"]
    if hw.get("kind") not in ("laptop", "desktop"):
        out = {"unknown": True}
    else:
        fans = []
        try:                                    # the fans the core reads right now (phone.h: more_fans)
            with open(os.path.join(Paths.CFG_DIR, "phone_now.json"), encoding="utf-8") as f:
                fans = [x[0] for x in json.load(f).get("fans") or []]
        except (OSError, ValueError):
            pass
        out = dict(draw(hw, live or sample(hw, fans)), seen=99 if hw["kind"] == "laptop" else len(fans))
        out["fan_full"] = PartGrades.fan_scale([max([0] + [x.get("fan_max") or 0 for x in CoolingTest(None).load_all()])], hw["kind"] == "laptop")
    write_file(os.path.join(Paths.CFG_DIR, "phone_map.json"), json.dumps(dict(out, app=AppInfo.VERSION), ensure_ascii=False, separators=(",", ":")))
    return 0
