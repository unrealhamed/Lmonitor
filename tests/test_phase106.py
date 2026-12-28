"""1.42.0, the full audit: every bug found by reading and measuring the whole app has a check here - broken files, two threads at
once, a mandatory update whose signed file cannot be read, work that went on while nobody looked, and the overlay's cost."""
import io, os, sys, time, json, tempfile, threading, types, urllib.error
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
bad = 0
def chk(name, cond):
    global bad
    bad += not cond; print("PASS" if cond else "FAIL", name)
def read(*p): return open(os.path.join(ROOT, *p), encoding="utf-8").read()
import lmonitor.engine as E
from lmonitor.engine import optimizer as O, diag as D, reports as R, base as B
T = tempfile.mkdtemp()

# ---- the Optimizer: undo of a game setting, and its list on a bad day
real = O.Reg.get
O.Reg.get = staticmethod(lambda h, p, n: (1, 4) if n == "A" else None)
try:
    chk("game setting: 'is it back?' compares values, not (value, type)", O.GameSettings.back({"HKCU|x|A": 1, "HKCU|x|B": None}) is True)
    chk("game setting: still changed is still changed", O.GameSettings.back({"HKCU|x|A": 0}) is False)
finally:
    O.Reg.get = real
p = os.path.join(T, "changes.json")
open(p, "w").write('[{"id": 1')
c = O.ChangeLog(p)
chk("a damaged undo list is kept aside, not overwritten", c.load() == [] and os.path.exists(p + ".damaged"))
c._save([{"id": 7}])
chk("the undo list is written and read again", c.load() == [{"id": 7}])

# ---- files of a wrong shape
p = os.path.join(T, "scans.json")
json.dump([1, None, {"t": 5}, {"t": 5, "issues": "x"}, {"t": 6, "issues": []}], open(p, "w"))
chk("scans.json: only whole scans are taken (a wrong one stopped the start)", D.ScanStore(p).load() == [{"t": 6, "issues": []}])
h = R.PartsHistory(os.path.join(T, "parts.json"))
h.add(90, 40, now=1e9); m = os.stat(h.path).st_mtime_ns; time.sleep(0.05); h.add(90, 40, now=1e9)
chk("parts history: the same numbers are not written again", os.stat(h.path).st_mtime_ns == m)
red = R.ReportBuilder.redact
chk("a report hides a user name with spaces", "Smith" not in red(r"C:\Users\John Smith\AppData\x.log") and red(r"C:\Users\John Smith\AppData\x.log").endswith(r"<user>\AppData\x.log"))
chk("... and one at the end of a line", "john" not in red("open C:\\Users\\john\nnext") and "next" in red("open C:\\Users\\john\nnext"))
if os.name == "nt":
    try:
        B.powershell("exit 1", strict=True); told = False
    except RuntimeError:
        told = True
    chk("PowerShell that failed is 'not known', not 'nothing found'", told and B.powershell("exit 1") == "")

# ---- settings: old keys go away, two threads save, a change made meanwhile is kept
st = E.Settings()
old = E.Settings._clean(dict(E.Settings.DEFAULTS, show_mode="hotkey", hotkey_secs=5, driver_asked=True, hud_mode="x", hud_style="y"))
chk("settings nothing reads any more are dropped silently", not {"show_mode", "hotkey_secs", "driver_asked", "hud_mode", "hud_style"} & set(old))
st["ui_scale"] = 110
ts = [threading.Thread(target=st.save) for _ in range(6)]
[t.start() for t in ts]; [t.join() for t in ts]
chk("six saves at once: one whole file", json.load(open(E.Paths.CFG_FILE, encoding="utf-8"))["ui_scale"] == 110)
st["ui_scale"] = 115; st.save(wait=False); t0 = time.time()
while time.time() - t0 < 5 and json.load(open(E.Paths.CFG_FILE, encoding="utf-8"))["ui_scale"] != 115: time.sleep(0.05)
chk("a save that does not hold the window reaches the file", json.load(open(E.Paths.CFG_FILE, encoding="utf-8"))["ui_scale"] == 115)
from lmonitor.backend import Backend
b = Backend.__new__(Backend); b.settings = st
cfg = json.loads(json.dumps(st.data)); st.data["game_titles"] = {"x.exe": "X"}      # another thread, after the copy was made
cfg["ui_scale"] = 120
b._take(cfg)
chk("the changed setting is taken", st["ui_scale"] == 120)

# ---- a mandatory update whose signed file cannot be read for once
br = read("lmonitor", "qt", "bridge.py")
from lmonitor.qt import bridge as BR
class Sig:
    def __init__(s): s.got = []
    def emit(s, *a): s.got.append(a[0] if a else None)
def fake(state):
    x = types.SimpleNamespace(_info={"version": "9.9.9", "mandatory": True, "manifest": {"a": 1}}, _upd={"state": "available", "mandatory": True}, _told="9.9.9",
        blocked=True, _sim=None, updateChanged=Sig(), mandatoryShown=Sig(), updateFound=Sig(), _update_done=Sig(), kept=[], host=None, hud_hosts=[])
    x._remember_mandatory = lambda i: x.kept.append(i)
    x._mandatory_state = lambda s, **k: dict(k, state=s, mandatory=True)
    x._plain_error = str
    return x
real = BR.updater.latest
try:
    x = fake("a"); BR.updater.latest = lambda v: {"version": "9.9.9", "mandatory": False, "signed": False}
    BR.Bridge._update_job(x, False)
    chk("mandatory update: not readable this time -> it stays mandatory", x._update_done.got[-1].get("mandatory") is True and x._info["mandatory"])
    x = fake("b"); BR.updater.latest = lambda v: {"version": "9.9.10", "mandatory": False, "signed": True, "manifest": {"b": 1}}
    BR.Bridge._update_job(x, False)
    BR.Bridge._on_update(x, x._update_done.got[-1])
    chk("... a newer signed release that is not mandatory lifts it", x.blocked is False and x._upd["version"] == "9.9.10")
    seen = []; x = fake("c"); x.host = types.SimpleNamespace(apply=lambda: seen.append(1))
    BR.Bridge._on_update(x, {"state": "none"})
    chk("... withdrawn: the overlays that waited come back", x.blocked is False and seen == [1])
    def broken(kind):
        x = fake("d"); x._plain_error = BR.Bridge._plain_error
        x._sim = {"folder": tempfile.mkdtemp()}
        def opener(*a, **k):
            if isinstance(kind, Exception):
                raise kind
            return io.BytesIO(kind)
        x._sim["opener"] = opener
        x._info.update(signed=True, url="https://example.invalid/a.exe", size=10, sha256="0" * 64, name="Lmonitor_Setup_9.9.9.exe")
        BR.Bridge._update_job(x, True); return x._update_done.got[-1]
    said = lambda e: (lambda d: (d["cause"], d["text"]))(broken(e))
    http = lambda n: urllib.error.HTTPError("https://example.invalid", n, "x", {}, None)
    chk("every way a download can fail has its own cause and words", [said(e) for e in (TimeoutError(), OSError(28, "full"), b"0123456789", b"0123", http(404), http(503))] == [
        ("net", "Download failed: No internet connection right now. Try again later."), ("", "Download failed: There is not enough free space on the drive."),
        ("file", "Download failed: The downloaded file was not the right one, so it was not installed."), ("net", "Download failed: No internet connection right now. Try again later."),
        ("", "Download failed: The new version was not found on the download page (error 404)."), ("", "Download failed: GitHub did not answer. Try again later.")])
    got = broken(ConnectionResetError("lost"))
    chk("a download the internet broke off is told as that (2026-12-28): %r" % got.get("cause"), got["state"] == "error" and got["cause"] == "net" and got["text"].startswith("Download failed: "))
finally:
    BR.updater.latest = real
chk("a worker thread asks for the save, the window's thread starts the timer", "self._save_asked.emit()" in br and "self._save_asked.connect(self._save.start)" in br)

# ---- no work while nobody looks
n = []
x = types.SimpleNamespace(_ui_visible=False, _covered=False, _nu_build=lambda: n.append(1))
BR.Bridge._nu_poll(x)
chk("Network usage: a hidden window reads nothing", n == [])
from lmonitor.qt import tools as TL
x = types.SimpleNamespace(paused=True, _warm_due=False, _b=types.SimpleNamespace(smart_warm=lambda: n.append(1)), _fill=lambda: None)
TL.Tools._warm(x)
chk("started with Windows: the sessions are worked out when the window opens", n == [] and x._warm_due)
chk("the bar beside a chart is read at its own pace", "if shown and (woken or now >= next_bar - 0.005)" in br)
part = read("lmonitor", "hardware", "partitions.py")
chk("a drive's panel asks for its own drive only", "def one(self, disk)" in part and "_parts.one(disk)" in br)
ap = read("lmonitor", "qt", "app.py")
chk("a changed display puts the overlays back on the screen", all(k in ap for k in ("app.screenAdded", "app.screenRemoved", "geometryChanged.connect(later.start)", "bridge.screensChanged.emit()")))
ov = read("lmonitor", "qt", "overlay.py")
chk("an overlay that is off gives its graphics memory back", ov.count("setPersistentGraphics(False)") == 1 and ov.count("QObject, _Place, _Slide") == 2)

# ---- the window: found by reading the QML
Q = ("lmonitor", "qt", "qml")
allq = {os.path.join(d, f): open(os.path.join(d, f), encoding="utf-8").read() for d, _, fs in os.walk(os.path.join(ROOT, *Q)) for f in fs if f.endswith(".qml")}
fmt = read(*Q, "yourpc", "fmt.js")
import re
names = set(re.findall(r"^function (\w+)", fmt, re.M))
miss = {(os.path.basename(p), n) for p, s in allq.items() if 'fmt.js" as F' in s for n in re.findall(r"\bF\.(\w+)\(", s) if n not in names}
chk("every F.name() of the drawing exists (F.ghz did not) %s" % (sorted(miss) or ""), not miss)
chk("Dashboard rings: 30 steps, not every frame of the screen", "Behavior on shown" not in read(*Q, "components", "OverlayCard.qml"))

chk("the bar's hidden second chart gets no data", "values: bar.horizontal && bar.graphOn ? bar.model.graph : []" in read(*Q, "components", "OverlayBar.qml"))
chk("read-again icon turns on every page", "Motion.active" not in read(*Q, "components", "RefreshIcon.qml"))
chk("animations off in Windows: nothing moves by itself on Home either", "page.cfg.sys_anim === false" in read(*Q, "yourpc", "YourPcPage.qml"))
import json, tempfile
from lmonitor.engine import Baseline
A, B = "12th Gen Intel Core i7-12700H", "12th Gen Intel(R) Core(TM) i7-12700H"
f = os.path.join(tempfile.mkdtemp(), "baseline.json")
json.dump({"values": {"cpu": A}, "changes": [{"key": "cpu", "before": B, "after": A, "t": 1}, {"key": "driver", "before": "1", "after": "2", "t": 1}]}, open(f, "w"))
bl = Baseline(f)
chk("one processor written in two ways is not a new processor, also not in the saved list", bl.update({"cpu": B}) == [] and [c["key"] for c in bl.changes()] == ["driver"])
chk("a real new part is still told", len(bl.update({"cpu": "AMD Ryzen 7 7800X3D", "ram_gb": 32})) == 1)
chk("no hint of the page above the share box", "if (q === stage) return" in read(*Q, "Main.qml"))
print("phase106: %d failed" % bad)
sys.exit(1 if bad else 0)
