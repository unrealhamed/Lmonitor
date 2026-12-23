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

# ---- 1-4. the looks of the Overlay page and the switches: test_phase101 (1.42.0)
mq = read("lmonitor", "qt", "qml", "Main.qml")

# ---- 5. Home is one page
chk("Home: only the chosen page (no Your PC / Classic tabs)", 'if (key === "home") return [homePage]' in mq
    and "readonly property int homePage: classicHome ? 1 : 0" in mq)
chk("Home: the other one is not in the search", "hidden: [1 - win.homePage]" in mq
    and "if (hidden.indexOf(i) >= 0) continue" in read("lmonitor", "qt", "qml", "components", "SearchPalette.qml"))
chk("Classic stays in Settings > Home style", 'backend.setSetting("home_style"' in read("lmonitor", "qt", "qml", "pages", "PersonalizePage.qml"))

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
