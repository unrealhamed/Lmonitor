"""1.44.0: a dark screen (qt/screenpower.py): nothing is drawn or read, no overlay stands there; and the Overlay page left half-made."""
import os, sys, threading, time, types
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QCoreApplication
from lmonitor.engine import BackgroundReader
from lmonitor.qt import bridge as B, overlay, screenpower
bad = 0
def chk(name, ok):
    global bad
    bad += not ok
    print(("ok   " if ok else "FAIL ") + name)
read = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
app = QCoreApplication.instance() or QCoreApplication([])

# ---- Windows' word
got = []
p = screenpower.ScreenPower()
p.changed.connect(got.append)
chk("Windows takes the question", p.start())
t = time.time()
while not got and time.time() - t < 3:
    app.processEvents(); time.sleep(0.01)
chk("... and says the state of now", len(got) >= 1 and isinstance(got[0], bool))
s = screenpower._Setting(); told = []
q = screenpower.ScreenPower(); q.changed.connect(told.append)
for v in (0, 1, 2):
    s.data = v; q._told(None, screenpower.PBT_POWERSETTINGCHANGE, screenpower.ctypes.addressof(s))
q._told(None, 4, None)
chk("0 = off, 1 = on, 2 = dimmed (still seen); other words are not for us", told == [False, True, True])
p.stop(); p.stop()

# ---- what the app does then
class Host:
    n = 0
    def apply(self): self.n += 1
def fake(game=False, test="idle"):
    f = types.SimpleNamespace(dark=False, resting=False, _dark_t=0.0, _covered=False, host=Host(), hud_hosts=[Host()], log=[],
        _settle=types.SimpleNamespace(start=lambda: f.log.append("wait"), stop=lambda: None), _on_covered=lambda c: f.log.append(("covered", c)),
        screenBack=types.SimpleNamespace(emit=lambda: f.log.append("draw")), _screen_seen=types.SimpleNamespace(emit=lambda on: f.log.append("seen")),
        _ov_wake=threading.Event(), _wake=threading.Event(), _b=types.SimpleNamespace(cooling_test=types.SimpleNamespace(state=test), in_game=lambda: game))
    for n in ("screenPower", "_place_overlays", "_settled", "_at_rest", "_aside"):
        setattr(f, n, types.MethodType(getattr(B.Bridge, n), f))
    return f
age, screenpower.input_age = screenpower.input_age, lambda: None
f = fake()
f.screenPower(True); chk("on while it is on: nothing happens", f.log == [] and not f._at_rest())
f.screenPower(False); chk("off: the pages stop, the overlays go, nothing is read", ("covered", True) in f.log and f.host.n == 1 and f._at_rest() and BackgroundReader.resting)
f.screenPower(True)
chk("on: the window is drawn at once, the sensors wait a moment", "draw" in f.log and f.log.count("wait") == 1 and not f._covered and f._at_rest())
f._settled(); chk("... then all goes on", not f._at_rest() and not BackgroundReader.resting and f._wake.is_set() and f._ov_wake.is_set())
for kw in ({"game": True}, {"test": "running"}):
    f = fake(**kw); f.screenPower(False)
    chk("a game or a cooling test is read on a dark screen too %s" % kw, not f._at_rest())
f = fake(); f.screenPower(False); f._dark_t -= 10
screenpower.input_age = lambda: 0.2; f._at_rest(); chk("Windows' word was missed, but somebody types: the screen is on", "seen" in f.log)
f = fake(); f.screenPower(False)
screenpower.input_age = lambda: 0.2; f._at_rest(); chk("the key that switched it off does not count", "seen" not in f.log)
screenpower.input_age = age
BackgroundReader.resting = False
h = types.SimpleNamespace(bridge=types.SimpleNamespace(blocked=False, resting=True))
chk("no overlay while it rests", overlay._Place._not_now(h) and not overlay._Place._not_now(types.SimpleNamespace(bridge=types.SimpleNamespace(blocked=False, resting=False))))
r = BackgroundReader(lambda: None, 0.05, "t"); r.poke(); r.poke(); th = r._thread
BackgroundReader.resting = True; th.join(2); chk("the readers end", not th.is_alive())
BackgroundReader.resting = False; n = r.runs; r.poke(); time.sleep(0.4); chk("... and start again with the next question", r.runs > n)

# ---- the Overlay page, left while its cards are made
op, mn = read("lmonitor", "qt", "qml", "pages", "OverlayPage.qml"), read("lmonitor", "qt", "qml", "Main.qml")
turns = [int(x.split(";")[0]) for x in op.split("Part { turn: ")[1:]]
chk("the cards are made one after the other, each one whole", turns == list(range(len(turns))) and "page.warm < %d " % len(turns) in op and "asynchronous" not in op)
chk("a pick on its way is kept until the page is gone", "backend.keepOverlayPreset(wanted)" in op and "Component.onDestruction: if (wanted" not in op and "once.item.leaving()" in mn)
sys.exit(1 if bad else 0)
