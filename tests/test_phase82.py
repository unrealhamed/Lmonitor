"""1.41.0 phase 3 - the first run and missing readings.
- every "--" on Home, Hardware and the overlay preview gets an "i": the real reason (engine.Missing, from
  facts Lmonitor knows: admin, the PawnIO driver, the sensor library, safe mode, PresentMon) and its fix
  (restart as administrator / install PawnIO / restart the frame counter; none when the hardware has no sensor)
- the in-game overlays stay clean (no "i" there)
- three first-run screens (sensors, overlay, hotkey) on a new install only, skippable, never after an update
- the Overlay page's preset is read back from the settings file (it was saved but not loaded)"""
import io, json, os as _os, sys, tempfile
from copy import deepcopy
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
ok = bad = 0
def chk(name, cond):
    global ok, bad
    ok, bad = ok + bool(cond), bad + (not cond)
    print(("PASS " if cond else "FAIL ") + name)
read = lambda *p: io.open(_os.path.join(ROOT, *p), encoding="utf-8").read()

import lmonitor.engine as E
M, S = E.Missing, E.Settings

# ---- 1. the reason behind a "--"
base = {"admin": True, "driver": True, "lib": True, "loading": False, "stale": False, "safe": False,
        "gpu_vendor": "nvidia", "fps_alive": True, "fps_file": True, "game": False}
def f(**kw):
    d = dict(base); d.update(kw); return d
chk("still starting: reading, no fix", M.why("cpu", f(loading=True)) == {"cause": "reading", "text": M.TEXTS["reading"], "fix": ""})
chk("no admin: restart as administrator", M.why("cpu", f(admin=False))["fix"] == "admin")
chk("no PawnIO: install it", M.why("cpu", f(driver=False))["fix"] == "pawnio")
chk("PawnIO unknown (registry not readable) is never called missing", M.cause("cpu", f(driver=None)) == "unsupported")
chk("safe mode explains the CPU, not the fans", M.cause("cpu", f(safe=True)) == "safe" and M.cause("fan", f(safe=True)) == "unsupported")
chk("library not loaded", M.cause("cpu", f(lib=False)) == "library")
chk("sensor stopped answering", M.cause("cpu", f(stale=True)) == "stopped")
chk("all fine and still --: the hardware has no sensor, no button", M.why("fan", f()) ["fix"] == "" and M.cause("fan", f()) == "unsupported")
chk("NVIDIA reads without admin: never told to restart", M.cause("gpu", f(admin=False)) == "unsupported")
chk("AMD / Intel graphics without admin: restart", M.cause("gpu", f(admin=False, gpu_vendor="amd")) == "admin")
chk("FPS without admin", M.why("fps", f(admin=False))["fix"] == "admin")
chk("FPS: PresentMon.exe missing -> install again, no button", M.why("fps", f(fps_file=False))["fix"] == "")
chk("FPS: counter not running -> restart it", M.why("fps", f(fps_alive=False))["fix"] == "presentmon")
chk("FPS: no game in front", M.cause("fps", f()) == "nogame")
chk("every cause has its text, every fix is a known one",
    all(c in M.TEXTS for c in M.FIXES) and set(M.FIXES.values()) == {"admin", "pawnio", "presentmon"})
chk("the PawnIO page is the official one", M.PAWNIO_URL.startswith("https://github.com/namazso/PawnIO"))
M._pawn = (None, 0.0)
v = M.pawnio_installed(now=1000.0)
chk("PawnIO check reads the registry (True / False / None)", v in (True, False, None))
M._pawn = ("cached", 1000.0)
chk("PawnIO check is cached for 10 s", M.pawnio_installed(now=1005.0) == "cached")
M._pawn = (None, 0.0)

# ---- 2. the backend hands it to the window, and the fixes are only what the user clicks
from lmonitor.backend import Backend
b = Backend()
w = b.missing_why()
chk("backend: a reason for cpu / fan / gpu / fps", set(w) == {"cpu", "fan", "gpu", "fps"} and all("text" in x for x in w.values()))
chk("backend: the reason rides along with every second's data", 'why = self.missing_why()' in read("lmonitor", "backend.py"))
br = read("lmonitor", "qt", "bridge.py")
chk("bridge: fixMissing does admin / pawnio / presentmon only",
    "def fixMissing(self, fix):" in br and 'fix == "admin"' in br and 'fix == "pawnio"' in br and 'fix == "presentmon"' in br)
chk("bridge: PresentMon restarts off the window's thread", 'target=self._b.restart_presentmon' in br)

# ---- 3. where the "i" shows (and where not)
lp, hw, ov = read("lmonitor/qt/qml/yourpc/LivePanel.qml"), read("lmonitor/qt/qml/pages/HardwarePage.qml"), read("lmonitor/qt/qml/pages/OverlayPage.qml")
chk("Home: CPU / GPU temperature (the fans are on the map, 1.41.1)", lp.count("WhyDot {") == 1)
chk("Hardware: CPU, GPU and fans", hw.count("whyKind:") == 3)
chk("Overlay page: the preview lists what shows -- in games", 'objectName: "missingRow"' in ov and "WhyDot" in ov)
clean = all("WhyDot" not in read("lmonitor/qt/qml", p) for p in ("OverlayWindow.qml", "HudWindow.qml",
            "components/OverlayBar.qml", "components/OverlayCard.qml", "components/GraphHud.qml"))
chk("the in-game overlays stay clean", clean)
mq = read("lmonitor/qt/qml/Main.qml")
chk("one reason box above every page, Esc closes it", "WhyBox {" in mq and "function explainMissing(kind, item)" in mq and "why.close()" in mq)

# ---- 4. the first-run screens
chk("settings: onboard is 'done' by default (people who update never see it)", S.DEFAULTS["onboard"] == "done")
cfg = deepcopy(S.DEFAULTS); cfg["onboard"] = "weird"
chk("settings: a strange onboard value is cleaned", S._clean(cfg)["onboard"] == "done")
tmp = tempfile.mkdtemp()
old = (E.Paths.CFG_DIR, E.Paths.CFG_FILE)
try:
    E.Paths.CFG_DIR, E.Paths.CFG_FILE = tmp, _os.path.join(tmp, "settings.json")
    s_new = S.__new__(S); s_new.existed = False; s_new.data = s_new._load()
    if not s_new.existed:
        s_new.data["onboard"] = "pending"
    chk("a new install: pending", s_new.data["onboard"] == "pending")
    raw = {"on": True, "seen_version": "1.40.4", "ov_preset": "graph"}
    loaded = S.__new__(S)._from_raw(raw)
    chk("an update (old file without the key): done", loaded["onboard"] == "done")
    chk("the Overlay page's preset is read back from the file", loaded["ov_preset"] == "graph")
    s_new.reset()
    chk("Settings > Reset keeps onboard", s_new.data["onboard"] == "pending")
finally:
    E.Paths.CFG_DIR, E.Paths.CFG_FILE = old
src = read("lmonitor", "engine", "base.py")
chk("Settings.__init__ marks only a new install", 'if not self.existed:\n            self.data["onboard"] = "pending"' in src.replace("\r\n", "\n"))
ob = read("lmonitor/qt/qml/components/Onboarding.qml")
chk("three screens: sensors, overlay, hotkey", '["What Lmonitor can read", "Pick your overlay", "One key for games"]' in ob)
chk("skippable (a button and Esc)", "Tr.t(\"Skip\")" in ob and "Keys.onEscapePressed: ob.finish()" in ob)
chk("the sensors screen shows the real reason and its fix", "ob.why[modelData.k]" in ob and "backend.fixMissing(" in ob)
chk("the overlay screen uses the same presets", "backend.setOverlayPreset(modelData.key)" in ob)
chk("the hotkey screen: F9 and the Sessions page", '"F9"' in ob and "Sessions page" in ob)
chk("uses the design's tokens", ob.count("Tokens.") > 20)
chk("Main: after the intro, never with What's new or a mandatory update",
    "readonly property bool obOpen: shown && !obDone && backend.onboardPending && !introOn && !wnOpen && backend.update.mandatory !== true" in mq)
chk("bridge: onboardPending / onboardDone", "def onboardPending(self):" in br and "def onboardDone(self):" in br)

# ---- 5. Persian texts
fa = read("lmonitor/qt/qml/Lmonitor/fa.js")
need = list(M.TEXTS.values()) + ["Why there is no number", "Shows -- in games:", "Open again as administrator", "Install PawnIO",
        "Start the FPS counter again", "Skip", "What Lmonitor can read", "Pick your overlay", "One key for games", "Works",
        "Checking...", "Not available", "Start using Lmonitor", "Your games are recorded by themselves",
        "CPU temperature and power use", "Graphics card temperature", "FPS in games"]
miss = [k for k in need if ('"%s":' % k) not in fa]
chk("Persian texts %s" % (miss or ""), not miss)

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
