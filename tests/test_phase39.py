"""v1.18.6 - "What's new" after an update.

After an update that added something, a card shows the titles once and offers a short walk to the new parts
(components/Tour.qml). A new install gets the guided tour instead; closing remembers the version (settings
"seen_version"). For a later version only a new block in lmonitor/data/whatsnew.json is needed."""
import os as _os, sys, json
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))

ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)

def read(*p): return open(_os.path.join(ROOT, *p), encoding="utf-8").read()

import lmonitor.engine as E
W = E.WhatsNew

# ---- what is shown (lmonitor/data/whatsnew.json)
p = W.pending("", E.AppInfo.VERSION)
chk("update from a version that never saw it: shown", p is not None and p["items"])
chk("already seen: nothing", W.pending(E.AppInfo.VERSION, E.AppInfo.VERSION) is None)
chk("an entry newer than the running program is not shown", W.pending("", "1.18.4") is None and W.latest("1.18.4") == {})
old = W.versions
W.versions = classmethod(lambda c: [{"version": "9.1.0", "items": [{"title": ["B"]}]}, {"version": "9.0.0", "items": [{"title": ["A"]}]}])
try:
    q = W.pending("8.9.0", "9.1.0")
    chk("two updates skipped: both shown, newest first", [s["title"][0] for s in q["items"]] == ["B", "A"] and q["version"] == "9.1.0")
    chk("only the missed one", [s["title"][0] for s in W.pending("9.0.0", "9.1.0")["items"]] == ["B"])
    chk("a version without a block shows nothing", W.pending("9.1.0", "9.2.0") is None)
    chk("asked for again: only the newest version", [s["title"][0] for s in W.latest("9.2.0")["items"]] == ["B"])
finally:
    W.versions = old

# ---- new install / update / seen (the test runner gives every test a new APPDATA)
from lmonitor.backend import Backend
cfg = E.Paths.CFG_FILE
if _os.path.exists(cfg):
    _os.remove(cfg)
b = Backend()
chk("new install: nothing shown, version remembered", b.whats_new() is None
    and b.settings["seen_version"] == E.AppInfo.VERSION and _os.path.exists(cfg))
json.dump({"on": True}, open(cfg, "w", encoding="utf-8"))          # settings of an older version
b2 = Backend()
chk("update (old settings, nothing seen): shown", b2.settings.existed and (b2.whats_new() or {}).get("items"))
b2.whats_new_seen()
chk("closing it is saved", json.load(open(cfg, encoding="utf-8")).get("seen_version") == E.AppInfo.VERSION)
chk("next start: not shown again", Backend().whats_new() is None)
b2.reset_settings()
chk("'Reset settings' does not bring it back", b2.settings["seen_version"] == E.AppInfo.VERSION)

# ---- the window (the tour itself: phase 103)
chk("About can open it again", "showWhatsNew()" in read("lmonitor", "qt", "qml", "pages", "About.qml"))
chk("the build keeps Qt's effects module", "QtQuick/Effects/*" in read("tools", "trim_build.py")
    and "Qt6QuickEffects.dll" in read("tools", "trim_build.py"))
chk("version 1.18.6 or newer", tuple(map(int, E.AppInfo.VERSION.split("."))) >= (1, 18, 6))
print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
