"""1.44.0: Tools, Settings and About - nothing is deleted for good by accident, a link is not a big folder, the last press of a switch counts."""
import os, subprocess, sys, tempfile, threading, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from lmonitor import engine as E
from lmonitor.engine import optimizer as O
from lmonitor.backend import Backend as B
from lmonitor.qt import bridge as BR
from lmonitor.qt.tools import Tools
bad = 0
def chk(name, ok):
    global bad
    bad += not ok
    print(("ok   " if ok else "FAIL ") + name)
read = lambda *p: open(os.path.join(ROOT, "lmonitor", "qt", "qml", *p), encoding="utf-8").read()

# ---- Storage
d = tempfile.mkdtemp()
mk = lambda p, n: (os.makedirs(os.path.dirname(p), exist_ok=True), open(p, "wb").write(b"0" * n))
mk(os.path.join(d, "elsewhere", "a.bin"), 5000); mk(os.path.join(d, "root", "own", "b.bin"), 1000); os.makedirs(os.path.join(d, "root", "empty"))
subprocess.run(["cmd", "/c", "mklink", "/J", os.path.join(d, "root", "link"), os.path.join(d, "elsewhere")], capture_output=True)
st = O.Storage(O.ChangeLog(os.path.join(d, "changes.json")))
st.scan_folders([os.path.join(d, "root")])
chk("a link is not a big folder, an empty one is not listed", [os.path.basename(f["path"]) for f in st.folders] == ["own"])
f = os.path.join(d, "big.iso"); mk(f, 2000)
moved = []
win, guard = O.WinApi, O.StorageGuard.deletable
class Win(win):
    room = None
    bin_room = classmethod(lambda c, p: c.room)
    to_bin = staticmethod(lambda p: (moved.append(p), os.remove(p)))
O.WinApi, O.StorageGuard.deletable = Win, classmethod(lambda c, p: True)
try:
    st.large = [{"path": f, "bytes": 2000}]
    Win.room = 1000; r1 = st.recycle(f)
    Win.room = 0; r2 = st.recycle(f)
    chk("a file the bin cannot take stays where it is, and the reason is said", not moved and os.path.exists(f) and "does not fit" in r1["message"] and "switched off" in r2["message"])
    Win.room = 2000; r3 = st.recycle(f)
    chk("a file that fits goes to the bin", r3["ok"] and moved == [f] and st.large == [])
    st.large = [{"path": f, "bytes": 2000}]; st.folders = [{"path": f}]; r4 = st.recycle(f)
    chk("a file that is gone already: said, and off the lists", "no longer there" in r4["message"] and st.large == [] and st.folders == [])
finally:
    O.WinApi, O.StorageGuard.deletable = win, guard
go = threading.Event(); st.clean_many = lambda ids: go.wait(5); st.clean_many.__name__ = "clean_many"
st.run(st.clean_many, []); chk("the page knows what is being done", st.job == "clean_many"); go.set()
t = time.time()
while st.busy and time.time() - t < 5: time.sleep(0.01)
chk("... and that it is over", st.job == "" and not st.busy)

# ---- Start with Windows: on and off in a row
class A:
    now, calls = False, []
    @classmethod
    def set(c, on): time.sleep(0.15 if on else 0.01); c.now = on; c.calls.append(on); return ""
    is_on = classmethod(lambda c: c.now)
class Sig:
    got = []
    def emit(self, *a): self.got.append(a)
class Fake:
    _b = type("b", (), {"settings": {"autostart_on": None}})()
    _autostart, _autostart_n, _autostart_lock, _autostart_done = False, 0, threading.Lock(), Sig()
    job = BR.Bridge._autostart_job
real, BR.Autostart = BR.Autostart, A
try:
    x = Fake(); x.job(True); time.sleep(0.03); x.job(False); time.sleep(0.5)
finally:
    BR.Autostart = real
chk("a quick on and off ends as off, and only that is told", A.now is False and Sig.got == [(False, "")])

# ---- the intro
class I:
    intro_plan = B.intro_plan
    settings = {"intro": "full", "ui_solid": True, "motion": "full"}
    windows_animations = staticmethod(lambda: True)
i = I(); a = i.intro_plan()["mode"]; i.settings = dict(i.settings, ui_solid=False, motion="saver")
chk("Lite mode and Power saver: no start animation", a == "none" and i.intro_plan()["mode"] == "none")

# ---- the pages
s = read("pages", "PersonalizePage.qml")
chk("the arrow keys move the text size by one of its steps", "step: backend.uiScales[1] - backend.uiScales[0]" in s and len({b - a for a, b in zip(E.Theme.UI_SCALES, E.Theme.UI_SCALES[1:])}) == 1)
chk("a question ends when something else starts", "onReadyChanged: if (!ready) { asking = false" in read("components", "ConfirmButton.qml"))
chk("the Optimizer's switches are looked at sooner", Tools.SOON_MS <= 120 < Tools.EVERY_MS)
r = read("pages", "ReportsPage.qml")
chk("PC check: the columns of the games have fixed places, two games stand side by side", "places: Math.max(10, values.length)" in r and "step: width / places" in r and "model: gm.empty" in r)
print("FAILED: %d" % bad if bad else "all ok")
sys.exit(1 if bad else 0)
