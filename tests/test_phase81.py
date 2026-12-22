"""1.41.0 phase 2 - simpler without taking anything away.
- the Overlay page: one switch, four presets (Minimal / Full / Card / Graph), position and hotkey;
  every other setting under "Advanced"; settings that match no preset are "Custom" and unchanged
- Home is one page: Your PC, or Classic when Settings > Home style says so (no tabs, not in search)"""
import os as _os, sys
from copy import deepcopy
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
ok = bad = 0
def chk(name, cond):
    global ok, bad
    ok, bad = ok + bool(cond), bad + (not cond)
    print(("PASS " if cond else "FAIL ") + name)
read = lambda *p: open(_os.path.join(ROOT, *p), encoding="utf-8").read()

import lmonitor.engine as E
P, S, Pr = E.OverlayPresets, E.Settings, E.Profiles
D = deepcopy(S.DEFAULTS)

# ---- 1. the presets in the engine
chk("five presets (1.41.0: + Custom)", P.KEYS == ("minimal", "full", "card", "graph", "custom"))
chk("a new user starts on Full (the bar with everything, as before)", P.current(D) == "full")
def with_(**kw):
    s = deepcopy(D); s.update(kw); return s
chk("Minimal = the bar with the compact numbers", P.current(with_(show=Pr.density_show("compact"))) == "minimal")
chk("Card", P.current(with_(ov_design="card")) == "card")
chk("Graph = the graph overlay on, the bar off", P.current(with_(on=False, hud_on=True)) == "graph")
chk("own numbers (balanced) = custom", P.current(with_(show=Pr.density_show("balanced"))) == "custom")
mine = Pr.density_show("compact"); mine["fans"] = True
chk("an own pick of numbers = custom", P.current(with_(show=mine)) == "custom")
chk("the bar and the graph overlay together = custom", P.current(with_(hud_on=True)) == "custom")
chk("the second graph overlay is an extra: it does not change the preset", P.current(with_(hud2_on=True)) == "full")
chk("everything off: the bar's design still names the preset", P.current(with_(on=False)) == "full")
chk("Graph switched off is still Graph (remembered)", P.current(with_(on=False, hud_on=False, ov_preset="graph")) == "graph")
chk("a remembered preset that no longer matches is not trusted",
    P.current(with_(ov_preset="minimal")) == "full")
v = P.values("minimal", True)
chk("a preset writes only what is shown, not place / size / colors",
    set(v) == {"ov_design", "show", "hud_on", "on"} and v["on"] is True and v["hud_on"] is False)
chk("a preset keeps the switch as it is", P.values("card", False)["on"] is False and P.values("graph", True) == {"hud_on": True, "on": False})
chk("not a preset: nothing (1.41.0: Custom is one)", P.values("custom", True) is not None and P.values("x", True) is None)
sw = P.switch(with_(on=False, hud_on=False, ov_preset="graph"), True)
chk("the switch turns on the overlay of the preset (Graph -> graph overlay)", sw.get("hud_on") is True and "on" not in sw)
sw = P.switch(with_(on=False, show=Pr.density_show("balanced")), True)
chk("the switch on Custom turns on the bar", sw.get("on") is True and "hud_on" not in sw)
sw = P.switch(with_(hud_on=True), False)
chk("off: the bar and the graph overlay both", sw["on"] is False and sw["hud_on"] is False)

# ---- 2. settings: a new key, old files keep working
chk("new setting ov_preset, empty by default", D.get("ov_preset") == "")
chk("a bad ov_preset is dropped", S._clean(with_(ov_preset="3d"))["ov_preset"] == "")
old = {k: v for k, v in deepcopy(D).items() if k != "ov_preset"}
old["show"] = Pr.density_show("balanced"); old["text"] = 14; old["pos"] = "br"
c = S._clean(deepcopy(old))
chk("an old settings file loads unchanged (custom numbers, size, place)",
    c["show"] == old["show"] and c["text"] == 14 and c["pos"] == "br" and c["ov_preset"] == "")
chk("...and shows as Custom", P.current(c) == "custom")

# ---- 3. the backend: a preset and the switch go through the engine's checks
from lmonitor.backend import Backend
b = Backend()
b.settings.data.update(deepcopy(D))
chk("backend: Full at the start", b.overlay_preset() == "full")
b.settings.data["text"] = 15; b.settings.data["pos"] = "bc"
chk("pick Minimal", b.set_overlay_preset("minimal") and b.overlay_preset() == "minimal" and b.density() == "compact")
chk("place and text size stay", b.settings.data["text"] == 15 and b.settings.data["pos"] == "bc")
chk("pick Graph: graph overlay on, bar off", b.set_overlay_preset("graph") and b.settings.data["hud_on"] is True
    and b.settings.data["on"] is False and b.overlay_preset() == "graph")
chk("switch off, still Graph", b.set_overlay_on(False) and b.settings.data["hud_on"] is False and b.overlay_preset() == "graph")
chk("switch on again: the graph overlay comes back", b.set_overlay_on(True) and b.settings.data["hud_on"] is True)
chk("pick Card while on", b.set_overlay_preset("card") and b.settings.data["ov_design"] == "card"
    and b.settings.data["on"] is True and b.settings.data["hud_on"] is False)
chk("not a preset: refused, nothing changes", not b.set_overlay_preset("x") and b.overlay_preset() == "card")

# ---- 4. the Overlay page
br, op = read("lmonitor", "qt", "bridge.py"), read("lmonitor", "qt", "qml", "pages", "OverlayPage.qml")
chk("bridge: overlayPreset / overlayOn / setOverlayPreset / setOverlayOn",
    all(x in br for x in ("def overlayPreset(self)", "def overlayOn(self)", "def setOverlayPreset(self, key)", "def setOverlayOn(self, on)")))
chk("page: one switch for all overlays", "checked: backend.overlayOn" in op and "backend.setOverlayOn(v)" in op)
chk("page: four preset tiles + Custom", all('key: "%s"' % k in op for k in P.KEYS) and 'page.preset === "custom"' in op
    and "backend.setOverlayPreset(modelData.key)" in op)
chk("page: position and hotkey in the simple view, the rest under Advanced",
    'objectName: "placeCard"' in op and '"f9_on"' in op and 'objectName: "advanced"' in op and 'Tr.t("Advanced settings")' in op
    and "visible: page.advanced" in op)
# 1.41.0: Style and Density come only from the presets (the user asked to remove them from Advanced)
chk("page: Style and Density only through the presets", "backend.setDensity(" not in op and 'backend.setSetting("ov_design"' not in op)
chk("page: all the other old settings are still there", all(x in op for x in (
    '"layout"', '"text"', '"alpha"', '"card_size"', '"card_alpha"', "backend.setShow(",
    '"monitor"', '"f9_on"', "backend.setMoving(", "backend.moveGroup(", '"profiles_on"',
    '"safe_mode"', "backend.resetSettings()")))
chk("page: the Graph preset previews the graph overlay and shows its settings under Advanced",
    "tileHud" in op and "HudSettings {" in op and "visible: page.advanced && page.isGraph" in op
    # 1.41.1: with fixed sample charts, nothing is read for it
    and "backend.sampleHuds[0]" in op and "setHudPageOpen" not in op and 'goTo("Graph overlay")' not in op)
mq = read("lmonitor", "qt", "qml", "Main.qml")
chk("sidebar: 'On' and the footer count the graph overlay too", 'backend.overlayOn ? Tr.t("On")' in mq
    and 'backend.overlayOn ? Tr.t("The overlay is ready")' in mq)

# ---- 5. Home is one page
chk("Home: only the chosen page (no Your PC / Classic tabs)", 'if (key === "home") return [homePage]' in mq
    and "readonly property int homePage: classicHome ? 1 : 0" in mq)
chk("Home: the other one is not in the search", "hidden: [1 - win.homePage]" in mq
    and "if (hidden.indexOf(i) >= 0) continue" in read("lmonitor", "qt", "qml", "components", "SearchPalette.qml"))
chk("Classic stays in Settings > Home style", 'backend.setSetting("home_style"' in read("lmonitor", "qt", "qml", "pages", "PersonalizePage.qml"))

# ---- 6. Persian
fa = read("lmonitor", "qt", "qml", "Lmonitor", "fa.js")
need = ("Choose your overlay", "Custom", "Minimal", "Full", "Card", "Graph", "Hotkey", "Advanced settings", "F9 turns the overlay on and off",
        "A thin bar with FPS and how busy your PC is.", "Every number, with a small graph.", "FPS, CPU, GPU and RAM in one small card.",
        "Moving graphs of FPS, Frame time and temperatures.", "Graph overlay settings",
        "Preview - the overlay is off. Turn it on to see it in games.")
miss = [k for k in need if ('"%s":' % k) not in fa]
chk("Persian texts %s" % (miss or ""), not miss)

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
