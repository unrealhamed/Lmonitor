"""1.42.0 - the sidebar menu, the four overlay looks, one graph overlay, one kind of menu, the update page's way out.
- old settings move over silently: Full -> Custom, two graph overlays -> one, F9 is always on
- the bar and the dashboard are never on together; the switch / F9 bring back what was on
- every page is on the sidebar; every new text has Persian; the new movements stop with Motion.still"""
import glob, os, re, sys
from copy import deepcopy
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
ok = bad = 0
def chk(name, cond):
    global ok, bad
    ok, bad = ok + bool(cond), bad + (not cond)
    print(("PASS " if cond else "FAIL ") + name)
Q = os.path.join(ROOT, "lmonitor", "qt", "qml")
rd = lambda *p: open(os.path.join(Q, *p), encoding="utf-8").read()
from lmonitor.engine import Hud, Metrics, OverlayPresets as O, Settings as S
load = lambda raw: S.__new__(S)._from_raw(raw)
every = dict.fromkeys(Metrics.KEYS, True)

# ---- 1. old settings
new = load({})
chk("a new install: Simple, four numbers", O.current(new) == "minimal" and [k for k in Metrics.KEYS if new["show"][k]] == [k for k in Metrics.KEYS if k in O.SIMPLE])
for raw in ({"ov_preset": "full", "show": every, "on": True}, {"show": every, "on": True}):
    a = load(raw); chk("Full becomes Custom with the same numbers", O.current(a) == "custom" and all(a["show"].values()) and a["on"] is True)
a = load({"hud_on": True, "hud_items": ["fps", "g_use"], "hud2_on": True, "hud2_items": ["g_use", "c_use"], "f9_on": False,
          "game_profiles": {"x.exe": {"hud2_on": True, "hud2_items": ["fans"], "hud_on": False}}})
chk("both graph overlays: one, no chart twice", a["hud_items"] == ["fps", "g_use", "c_use"])
chk("the old keys are gone", not [k for k in a if "hud2" in k or k == "f9_on"] and "hud2" not in str(a["game_profiles"]))
a = load({"hud_on": False, "hud2_on": True, "hud2_items": ["fans"], "hud2_pos": "bl"})
chk("only the second one was on: it becomes the one", a["hud_on"] is True and a["hud_items"] == ["fans"] and a["hud_pos"] == "bl")
a = load({"hud_on": True, "hud_items": ["fps"], "hud2_on": False, "hud2_items": ["fans"]})
chk("the second one was off: nothing is added", a["hud_items"] == ["fps"])
chk("all ten charts fit", load({"hud_items": list(Hud.ORDER)})["hud_items"] == list(Hud.ORDER) and len(Hud.ORDER) == 10)
once = load(deepcopy(a)); chk("read again: the same", once == a)

# ---- 2. the switches
s = deepcopy(new); s.update(on=False, hud_on=False)
def go(d): s.update(d); return O.parts(s)
chk("bar on", go(O.part(s, "bar", True)) == {"bar": True, "dash": False, "graph": False})
chk("graph beside it", go(O.part(s, "graph", True)) == {"bar": True, "dash": False, "graph": True})
chk("dashboard on: the bar goes off", go(O.part(s, "dash", True)) == {"bar": False, "dash": True, "graph": True})
chk("F9 off: nothing left", not any(go(O.switch(s, False)).values()))
chk("F9 on: what was on comes back", go(O.switch(s, True)) == {"bar": False, "dash": True, "graph": True})
chk("not a switch / not a look: refused", O.part(s, "x", True) is None and O.values("full", s) is None)
s = deepcopy(new); s.update(on=True, show=dict(every, fans=False), ov_preset="custom")
s.update(O.values("minimal", s)); chk("Simple: its four numbers", s["show"] == O.simple_show())
s.update(O.values("custom", s)); chk("back to Custom: the own numbers", s["show"] == dict(every, fans=False))

# ---- 3. the sidebar
mq, nav, op = rd("Main.qml"), rd("components", "NavMenu.qml"), rd("pages", "OverlayPage.qml")
pages = re.findall(r'\{label: "([^"]+)"[^}]*?group: "(\w+)"', mq)
groups = re.findall(r'\{key: "(\w+)", label: "([^"]+)"', mq)
chk("the menu's order", [g for g, _ in groups][:6] == ["home", "ses", "ovl", "hw", "gr", "tools"] or [l for _, l in groups][:6] == ["Home", "Sessions", "Overlay", "Hardware", "Graphs", "Tools"])
chk("every page belongs to a group of the menu", all(g in dict(groups) for _, g in pages) and len(pages) >= 12)
chk("no switch beside the word Overlay (its three parts have their own)", "navMaster" not in nav and "setMaster" not in nav)
chk("the light under the mouse goes from name to name, never back to the top (bug found by the user, 2026-12-23)",
    "y: part.lastHot ? part.lastHot.y : 0" in nav and "enabled: ghost.opacity > 0.05" in nav and "part.hot ? part.hot.y" not in nav)
chk("the pages are not in tabs on top any more", "tabTile" not in mq and not os.path.exists(os.path.join(Q, "components", "SideButton.qml")))
chk("overlay page: the four looks, all charts, no Advanced", all(k in op for k in O.KEYS) and "Advanced settings" not in op and '"f9_on"' not in op)

# ---- 4. menus, glass, movement
menus = [f for f in glob.glob(os.path.join(Q, "**", "*.qml"), recursive=True) if "PopMenu {" in open(f, encoding="utf-8").read()]
chk("one kind of menu: sidebar, Sessions, Graphs", {"NavMenu.qml", "SessionsPage.qml", "GraphsPage.qml"} <= {os.path.basename(f) for f in menus})
flat = [os.path.basename(f) for f in glob.glob(os.path.join(Q, "**", "*.qml"), recursive=True) if re.search(r"\bcolor: Tokens\.menu\b", open(f, encoding="utf-8").read())]
chk("every menu and dialog is glass %s" % flat, not flat)
chk("Lite mode: solid panels", "lit: !Tokens.solid" in rd("components", "Glass.qml"))
raw = [os.path.basename(f) for f in glob.glob(os.path.join(Q, "pages", "*.qml")) + [os.path.join(Q, "components", x + ".qml") for x in ("NavMenu", "Fold", "FoldRow", "PopMenu", "PopRow", "HwItem", "Disclose", "SearchPalette", "Tour", "Pill")]
       if re.search(r"Behavior on [^\n]*duration: \d", open(f, encoding="utf-8").read())]
chk("movements stop with Motion.still %s" % raw, not raw)
still = re.search(r'readonly property bool calm: ([^\n]*)', mq).group(1)
chk("... in Lite mode, Power saver, and with animations off in Windows", all(x in still for x in ("ui_solid", '"saver"', "sys_anim")))

# ---- 5. a download that stands still
up, gh = rd("components", "UpdateProgress.qml"), rd("components", "GetFromGitHub.qml")
chk("20 seconds without a new byte: the way by hand", "interval: 20000" in up and "GetFromGitHub { open: up.stuck && !up.full }" in up and "if (d !== lastDone)" in up)
chk("also after a failed download, with Try again", all("GetFromGitHub {" in t for t in (mq, rd("pages", "About.qml"))) and "SiteCard {" in rd("components", "MandatoryUpdate.qml") and "Lmonitor/releases\"" in gh)

# ---- 6. the logo's light has the logo's shape
from PySide6.QtGui import QImage
from PySide6.QtCore import Qt
a, b = (QImage(os.path.join(Q, "Lmonitor", n)).scaled(84, 84, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation) for n in ("logo.png", "logo_light.png"))
al = lambda im, x, y: im.pixelColor(x, y).alpha()
chk("the light's picture has the logo's own round corners", al(b, 0, 0) == 0 and al(b, 42, 42) > 250 and max(abs(al(a, x, y) - al(b, x, y)) for x in range(84) for y in range(84)) < 60)

# ---- 7. Persian
fa = rd("Lmonitor", "fa.js"); miss = set()
for f in ("pages/OverlayPage.qml", "pages/SessionsPage.qml", "components/NavMenu.qml", "components/GetFromGitHub.qml"):
    for m in re.findall(r'Tr\.t\("((?:[^"\\]|\\.)*)"', rd(*f.split("/"))):
        if re.search("[A-Za-z]{2}", m) and '"%s":' % m not in fa and not m.startswith(("Compared with your last", " sessions like")): miss.add(m)
chk("every text has Persian %s" % sorted(miss)[:5], not miss)
print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
