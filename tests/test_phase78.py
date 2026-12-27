"""v1.40.1 - the last reading of the parts is kept on disk: Home opens with it at the next start; it is
read again after an update, a memory change, a week, or Settings > Read my PC again."""
import os as _os, sys, json, tempfile, time
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))
import psutil
import lmonitor.engine as E
from lmonitor.hardware import hardware_layout as H
from types import SimpleNamespace as NS
ok = bad = 0
def chk(name, cond):
    global ok, bad
    ok, bad = ok + bool(cond), bad + (not cond)
    print(("PASS " if cond else "FAIL ") + name)
def read(*p): return open(_os.path.join(ROOT, *p), encoding="utf-8").read()
tmp = tempfile.mkdtemp(prefix="lm78_")
E.Paths.CFG_DIR = tmp
E.Paths.LOG_FILE = _os.path.join(tmp, "error.log")
from lmonitor import backend as BK

GB = round(psutil.virtual_memory().total / 1024 ** 3)
calls = []
answer = {"ok": True, "ram": 1}
import threading
go = threading.Event(); go.set()          # cleared: the reading takes as long as the test wants
def inv(timeout=25):
    calls.append(timeout); go.wait(10); return dict(answer)
def build(i, *a, **k):
    return {"ready": True, "kind": "laptop", "summary": "Laptop", "cpu": {"name": "Core i3"}, "gpu": {"name": "920M"},
            "ram": {"sticks": [{"gb": 4}] * i.get("ram", 1), "total_gb": GB}, "drives": [], "system": {"board": "X"}, "battery": {}}
H.inventory, H.build = inv, build

class FB(BK.Backend):
    def __init__(self):
        self._layout, self._layout_busy = None, False
        self.telemetry = NS(info=NS(start=lambda: None, ready=True)); self.host = self.gpu = None
def wait(b):
    b.hardware_layout()
    t = time.time() + 10
    while (b._layout_busy or b._layout is None) and time.time() < t:
        time.sleep(0.02)
    return b.hardware_layout()

b = FB(); L = wait(b)
p = _os.path.join(tmp, "hardware_layout.json")
chk("first start: read and saved", len(calls) == 1 and L["kind"] == "laptop" and _os.path.exists(p) and json.load(open(p))["app"] == E.AppInfo.VERSION)
b2 = FB(); L2 = b2.hardware_layout()
chk("next start: opens at once from the saved reading, Windows not asked", L2.get("cached") and L2["ready"] and len(calls) == 1 and not b2._layout_busy)
go.clear()
b2.relayout()
chk("read again: the old drawing stays meanwhile", b2._layout.get("refreshing") and b2._layout.get("again") and b2._layout["kind"] == "laptop")
go.set()
L3 = wait(b2); t = time.time() + 5
while b2._layout_busy and time.time() < t: time.sleep(0.02)
L3 = b2.hardware_layout()
chk("read again: nothing changed is said", len(calls) == 2 and L3.get("changed") is False and not L3.get("again"))
answer["ram"] = 2; b2.relayout(); t = time.time() + 5
while b2._layout_busy and time.time() < t: time.sleep(0.02)
chk("read again: an added part is found", b2.hardware_layout().get("changed") is True and len(b2.hardware_layout()["ram"]["sticks"]) == 2)
chk("... and saved for the next start", len(FB().hardware_layout()["ram"]["sticks"]) == 2)
answer.clear(); answer.update(ok=False); b2.relayout(); t = time.time() + 5
while b2._layout_busy and time.time() < t: time.sleep(0.02)
L4 = b2.hardware_layout()
chk("a failed re-read keeps the drawing there was", L4.get("failed_again") and len(L4["ram"]["sticks"]) == 2 and not L4.get("again"))
chk("... and does not overwrite the saved one", len(json.load(open(p))["layout"]["ram"]["sticks"]) == 2)
d = json.load(open(p)); d["app"] = "1.0.0"; json.dump(d, open(p, "w"))
answer.update(ok=True, ram=1); n = len(calls); wait(FB())
chk("after an update it is read again", len(calls) == n + 1)
d = json.load(open(p)); d["maps"] = 1; json.dump(d, open(p, "w")); n = len(calls); wait(FB())
chk("a drawing was corrected: read again, not the old one from the disk", len(calls) == n + 1)
d = json.load(open(p)); d["layout"]["ram"]["total_gb"] = GB + 8; json.dump(d, open(p, "w")); n = len(calls); wait(FB())
chk("memory size changed: read again", len(calls) == n + 1)
d = json.load(open(p)); d["saved"] = time.time() - 8 * 86400; json.dump(d, open(p, "w")); n = len(calls); b5 = FB(); L5 = b5.hardware_layout()
chk("a week old: shown at once and read again quietly", L5.get("ready") and len(calls) >= n)
t = time.time() + 5
while b5._layout_busy and time.time() < t: time.sleep(0.02)
chk("... the quiet read happened", len(calls) == n + 1)
open(p, "w").write("{broken"); n = len(calls); wait(FB())
chk("a damaged file: simply read again", len(calls) == n + 1)
d = json.load(open(p)); d["layout"]["kind"] = "unknown"; json.dump(d, open(p, "w")); n = len(calls); wait(FB())
chk("an unsure reading is never used from the file", len(calls) == n + 1)
pp = read("lmonitor", "qt", "qml", "pages", "PersonalizePage.qml")
chk("Settings has the button", "title: \"Find my PC's parts again\"" in pp and "backend.relayout()" in pp and "def relayout(self)" in read("lmonitor", "qt", "bridge.py"))
# ---- 1.40.2: the update check on an older Windows; the guessed laptop layout
from lmonitor import updater as U
import ssl
ctx = U._context()
try:
    import certifi                      # lives in the user's site-packages: hidden by the tests' temporary APPDATA
    has_certifi = True
except ImportError:
    has_certifi = False
chk("the update check trusts Mozilla's list too (certifi)", (len(ctx.get_ca_certs()) >= 100 or not has_certifi)
    and ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname and "certifi.where()" in read("lmonitor", "updater.py"))
chk("every request of the updater uses it", "context=_context()" in read("lmonitor", "updater.py") and "opener=urllib.request.urlopen" not in read("lmonitor", "updater.py"))
chk("the build carries certifi and its license note", "--collect-data certifi" in read("scripts", "build_app.bat") and "certifi" in read("docs", "licenses", "NOTICES.txt") and "certifi" in read("tools", "collect_licenses.py"))
ab = read("lmonitor", "qt", "qml", "pages", "About.qml")
chk("no 'Could not check: Could not check:'", 'return str(e) or type(e).__name__' in read("lmonitor", "qt", "bridge.py") and '"Download failed: ") === 0' in ab)
T = H.load_chassis()
lap = T["laptop"]
fams = [m["layout"] for m in T["models"]["list"]]
chk("1.40.2: no family is sent to a made-up layout", not set(fams) & {"one-fan", "two-fan", "three-fan", "one-fan-left"})
chk("every family layout exists and says where it is drawn from", all(k in lap and lap[k].get("_pipes") for k in fams))
chk("an unknown laptop gets the neutral drawing", H.chassis("laptop", "acme gamer", None, True)[0] == "neutral")
chk("the user's test laptop is its own family", H.chassis("laptop", "asustek computer inc. x540lj x540lj", None, True)[:3:2] == ("asus-x540", "family"))
chk("a 2.5-inch drive is drawn as a drive, an empty bay as a frame", "isDisk(" in read("lmonitor", "qt", "qml", "yourpc", "LaptopScene.qml") and "Empty 2.5" in read("lmonitor", "qt", "qml", "yourpc", "LaptopScene.qml"))
chk("labels take the slot of their part's height", "readonly property var slot:" in read("lmonitor", "qt", "qml", "yourpc", "LaptopScene.qml"))
chk("a family named 'X' is not the title", "y.family.length > 2" in read("lmonitor", "qt", "qml", "yourpc", "LivePanel.qml"))

# ---- 1.40.3: every year of a family that shares the same inside (the Victus 15 15-fa0 showed the plain drawing)
for raw, want in (("HP Victus by HP Laptop 15-fa0xxx 103C_5335KV HP Victus", "hp-victus-15-fb0"),
                  ("HP Victus by HP Laptop 15-fa1xxx", "hp-victus-15-fb0"),
                  ("HP Victus by HP Gaming Laptop 15-fb1xxx", "hp-victus-15-fb0"),
                  ("HP Victus by HP Laptop 16-d0xxx", None),
                  ("HP HP Pavilion Laptop 15-eh1xxx", "hp-pavilion-15-eg"),
                  ("HP HP Laptop 15s-fq2xxx", "hp-15s-eq3"),
                  ("LENOVO 82H8 IdeaPad 3 15ITL6", "lenovo-ideapad-3-15-2022"),
                  ("Dell Inc. Dell G15 5515", "dell-g15-5510"),
                  ("Dell Inc. Dell G15 5530", "dell-g15-5520"),
                  ("Acer Nitro AN515-45", "acer-nitro-5-an515-57"),
                  ("Acer Aspire A515-55", "acer-aspire-5-a515-54"),
                  ("Acer Predator PH315-53", None)):
    chk("1.40.3: %s -> %s" % (raw, want), H.match_model(raw.lower())[0] == want)

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
