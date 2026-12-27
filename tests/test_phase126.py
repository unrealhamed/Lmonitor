"""1.44.0, the scan before the release: a load nobody watches, history that stayed, a check that hid a download, pauses in the numbers."""
import json, os, subprocess, sys, tempfile, time, types
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from lmonitor import engine as E
from lmonitor.engine import base as B, coolingview as CV
E.Logger.error = staticmethod(lambda *a, **k: None)
E.Logger.note = staticmethod(lambda *a, **k: None)
bad = 0
def chk(name, ok):
    global bad
    bad += not ok
    print(("ok   " if ok else "FAIL ") + name)
def part(name, fn):                     # one part that breaks does not hide the others
    try:
        fn()
    except Exception as e:
        chk("%s: %s: %s" % (name, type(e).__name__, e), False)
def read(*p): return open(os.path.join(ROOT, *p), encoding="utf-8").read()
tmp = tempfile.mkdtemp()

# ---- the cooling test's loads
class Load:
    ease = 1.0
    def __init__(self, during=None): self.running, self.during = False, during
    def start(self, limit):
        if self.during: self.during()
        self.running = True
    def stop(self): self.running = False
def loads():
    ct = E.CoolingTest(os.path.join(tmp, "c.json"))
    # a reading that comes while the graphics card's window opens: the processor already at 100 °C, the processor's load still off
    ct.load, ct.gpu_load = Load(), Load(lambda: ct.tick({"c_temp": 100.0, "g_temp": 95.0}))
    ct.start("x", "both")
    chk("a reading during the start never leaves a load without a running test", ct.state == "running" or not (ct.load.running or ct.gpu_load.running))
    ct.tick({"c_temp": 100.0, "g_temp": 95.0})
    chk("... and the next one stops both loads", ct.state == "stopped" and not ct.load.running and not ct.gpu_load.running)
    def broken(): raise OSError("no window")
    ct.load, ct.gpu_load = Load(), Load(broken)
    chk("a load that cannot start ends the test", ct.start("x", "both") is False and ct.state == "stopped" and not ct.load.running)
part("loads", loads)

from lmonitor.backend import Backend
def blind():
    class Tel:
        snap = {}
        def sample(self): raise OSError("sensors")
    ticks = []
    b = types.SimpleNamespace(telemetry=Tel(), cooling_test=types.SimpleNamespace(state="running", tick=lambda *a, **k: ticks.append(a)))
    try: Backend.sample(b)
    except OSError: pass
    chk("a reading that failed still reaches the test", ticks == [({},)])
    class Tel2:
        snap = {"c_temp": 99.0}
        def sample(self): return self.snap
    def no(): raise OSError("fans")
    b = types.SimpleNamespace(telemetry=Tel2(), cooling_test=types.SimpleNamespace(state="running", tick=lambda *a, **k: ticks.append(a)), gpu=None,
                              _game_fps=lambda: None, error_check=lambda: None, _heat_limits=no, fan_list=no)
    try: Backend.sample(b)
    except Exception: pass
    chk("fans that cannot be read do not keep the temperature from it", ticks[-1][0] == {"c_temp": 99.0})
part("blind", blind)

# ---- sessions
class Fps:
    alive = True
    def __init__(self): self.cnt = [0, 0.0, [0] * 4001, {}]
    def current(self): return (77, "game.exe")
    def counters(self, pid): return [self.cnt[0], self.cnt[1], list(self.cnt[2]), {}]
    def recent(self, pid, within): return True
class Cpu:
    name = "cpu"
    def read(self, *a): return 60.0, 40.0, 4000.0, False
class Gpu:
    power_limit = False
    def read(self, want): return 90.0, 70.0, 100.0, 2000.0, (4.0, 8.0)
    def display_name(self): return "gpu"
def scene():
    d = tempfile.mkdtemp()
    r = E.SessionRecorder(Fps(), Cpu(), Gpu(), E.SessionStore(os.path.join(d, "s.db")))
    r._ptime, r._alive, r._options, r.t = (lambda pid: 1.0), (lambda cur: True), (lambda pid, title: None), 100000.0
    def play(secs):
        for _ in range(int(secs / 2)):
            r.fps.cnt[0] += 120; r.fps.cnt[1] += 2000.0; r.fps.cnt[2][66] += 120
            r.step(r.t); r.t += 2
    return r, play
def sleep():
    r, play = scene()
    play(120); r.t += 1200; play(120); r.finish(r.t)
    s = r.store.list()[0]["summary"]
    print("       length", s["duration"], "pauses", s.get("paused"))
    chk("20 minutes of sleep are a pause, not played time", 1150 <= (s.get("paused") or 0) <= 1210)
    b = types.SimpleNamespace(_summary=lambda sid: {"smart": {"pauses": [{"at": 4, "secs": 4}]}})
    chk("the small line and the shared picture leave a pause out", Backend._played_fps(b, 1, {"t": [0, 2, 4, 6, 8], "fps": [60, 60, 9, 9, 60]}) == [60, 60, None, None, 60])
part("sleep", sleep)
def late():
    r, play = scene()
    play(120); r.fps.cnt[0] += 1200; r.fps.cnt[1] += 20000.0; r.fps.cnt[2][66] += 1200; r.t += 20; play(120); r.finish(r.t)
    s = r.store.list()[0]["summary"]
    chk("a reading that came 20 s late while the game went on drawing is no pause", not s.get("paused"))
    short = {"duration": 3600, "paused": 3000, "avg_fps": 60}
    drops = {"drops": [{"secs": 2}] * 4}
    chk("4 drops in 10 played minutes are judged by those 10 minutes", E.SessionSmart.level(drops, E.SessionSmart.real_secs(short)) == "warn" != E.SessionSmart.level(drops, 3600))
    long4 = dict(drops, main="gpu", drops=[{"secs": 2, "at": 60 * k, "cause": "unknown"} for k in range(1, 5)])
    say, whole = E.SessionSmart.today(long4, 3600, 600)["verdict"][0], E.SessionSmart.today(long4, 3600)["verdict"][0]
    print("       ", say, "|", whole)
    chk("... the sentence says the same as the colour", say.startswith("Not smooth") and not whole.startswith("Not smooth"))
    chk("... and one minute of play beside a long sleep is too short to compare", not E.SessionReport.long_enough({"duration": 1260, "paused": 1200}))
part("late", late)
def watched():
    r, play = scene()
    r._about = lambda cur: {"watch": True}
    play(120); r.t += 1200; play(120); r.finish(r.t)
    s = r.store.every()[0]["summary"]
    chk("a watched program: the time the PC slept is not watched time", 1150 <= (s.get("paused") or 0) <= 1210)
part("watched", watched)
def unread():
    ct = E.CoolingTest(os.path.join(tmp, "c2.json")); ct.load = Load(); ct.load.ease = 0.5
    ct._ease(None)
    chk("no temperature: the processor's load never goes up", ct.load.ease == 0.5)
    ct.rows = [[0, 97.0]] * 4; ct._ease(None)
    chk("... but still goes down when the last readings were hot", ct.load.ease < 0.5)
part("unread", unread)
def history():
    r, play = scene()
    play(120); path = r._keep_path()
    there = os.path.exists(path)
    r.store.clear(); r.forget()
    chk("Delete my history: the last game's own file goes too", there and not os.path.exists(path))
    play(60); r.finish(r.t)
    chk("... and the game that still runs is saved", len(r.store.list()) == 1)
    chk("the button calls it", "self.sessions.forget" in read("lmonitor", "backend.py"))
part("history", history)

# ---- the update
from lmonitor.qt import bridge as BR
from lmonitor import updater
def update():
    class Sig:
        def emit(s, *a): pass
    x = types.SimpleNamespace(_upd={"state": "downloading", "progress": 0.4}, updateChanged=Sig(), updateFound=Sig(), mandatoryShown=Sig(), blocked=False, _told="", _info={})
    for d in ({"state": "none"}, {"state": "available", "version": "9"}, {"state": "error", "text": "x", "download": False}):
        BR.Bridge._on_update(x, dict(d))
    chk("the answer of a check does not hide a running download", x._upd == {"state": "downloading", "progress": 0.4})
    BR.Bridge._on_update(x, {"state": "error", "text": "Download failed: x", "download": True})
    chk("... its own failure is shown", x._upd["state"] == "error")
    old, new = {"version": "9.0.1", "mandatory": True, "sha256": "a"}, {"version": "9.0.2", "mandatory": False, "signed": True, "manifest": {"b": 1}}
    kept = []
    def screen(state):
        x = types.SimpleNamespace(_upd={"state": state, "mandatory": True}, _info=old, updateChanged=Sig(), updateFound=Sig(), mandatoryShown=Sig(), blocked=True, _told="",
                                  _sim=None, _update_done=types.SimpleNamespace(emit=lambda d: got_.append(d)), _remember_mandatory=kept.append,
                                  _mandatory_state=lambda s, info=None, **k: dict(k, state=s, mandatory=True), _plain_error=str)
        got_.clear(); real, updater.latest = updater.latest, lambda v: new
        try: BR.Bridge._update_job(x, False)
        finally: updater.latest = real
        before = x._info
        BR.Bridge._on_update(x, got_[-1])
        return x, before
    got_ = []
    x, before = screen("error"); BR.Bridge._on_update(x, {"state": "none", "info": None, "quiet": False})
    chk("a withdrawn update is not remembered as the one to install", x._info is None)
    x._failed_version, x._upd = "9.0.2", {"state": "error", "known": True}
    BR.Bridge._on_update(x, {"state": "available", "version": "9.0.2", "info": new, "quiet": True})
    chk("an install that failed stays said while nothing newer is there", x._upd["state"] == "error" and x._info is new)
    kept.clear()
    x, before = screen("downloading")
    chk("a newer version found during a download does not change what is downloaded", before is old and x._info is old and not kept and x._upd["state"] == "downloading")
    x, before = screen("error")
    chk("... and is taken over when nothing is downloaded", before is old and x._info is new and kept and x.blocked is False and x._upd["version"] == "9.0.2")
    chk("a dead line and a file that was taken away, in plain words", BR.Bridge._plain_error(OSError(10051, "x")).startswith("No internet")
        and BR.Bridge._plain_error(FileNotFoundError(2, "x")).startswith("Windows did not let")
        and BR.Bridge._plain_error(ValueError("x")).startswith("GitHub did not answer"))
    chk("a full drive in plain words", BR.Bridge._plain_error(OSError(28, "No space left")) == "There is not enough free space on the drive.")
    import io, urllib.error
    def op(req, timeout=20):
        u = req.full_url if hasattr(req, "full_url") else req
        if u.endswith(".atom"):
            f = io.BytesIO(b'<a href="https://github.com/x/releases/tag/99.0.0">'); f.geturl = lambda: u; return f
        if u.endswith(updater.MANIFEST): raise OSError("down")
        raise urllib.error.HTTPError(u, 403, "limit", {}, None)
    try: got = updater.latest("1.44.0", op)
    except OSError: got = "error"
    chk("GitHub half answers: a failed check, not 'no update'", got == "error")
part("update", update)

# ---- the overlay's look belongs to the game it was picked in
def look():
    B.Paths.CFG_DIR, B.Paths.CFG_FILE = tmp, os.path.join(tmp, "settings.json")
    s = E.Settings(); s.data["ov_preset"] = "minimal"
    s.begin_game("game.exe")
    s.data["ov_preset"] = "custom"; s.note_change(["ov_preset"])
    s.end_game()
    chk("a look picked in a game does not stay after it", s.data["ov_preset"] == "minimal")
    s.begin_game("game.exe")
    chk("... and comes back with the game", s.data["ov_preset"] == "custom")
    chk("what the overlay key brings back belongs to the same look", ("ov_last" in s.PROFILE_KEYS) == ("ov_preset" in s.PROFILE_KEYS))
part("look", look)

# ---- cooling texts: a real limit is named only when it is known, fans are compared with the same fan
def words():
    rows = [[float(i), 60.0 + min(28, i), 4000.0, 60.0, 100.0, 50.0, 2000.0, None, 1000.0, 50.0, 10.0, None, 1.0, 2000.0, None] for i in range(200)]
    say = lambda lim: CV.CoolingView.tabs(CV.CoolingView.facts(rows, "cpu", None, True, lim))["temp"]["text"][0]
    print("       ", say({}), "|", say({"cpu": 90}))
    chk("no known limit: none is claimed", "limit" not in say({}))
    chk("a known one is", "its heat limit" in say({"cpu": 90}))
part("words", words)

# ---- one limit for RAM, everywhere
tk = read("lmonitor", "qt", "qml", "Lmonitor", "Tokens.qml")
chk("the map's RAM colours have the overlay's limits", "memLimits: [%.2f, %.2f]" % tuple(x[0] / 100 for x in E.Thresholds.MEM) in tk
    and not any(k in read("lmonitor", "qt", "qml", "yourpc", *f) for f in (("DesktopScene.qml",), ("details", "Opened.qml"), ("details", "RamLift.qml")) for k in ("0.93 ?", ">= 0.85 ?")))
chk("Classic Home is green only under the yellow limit", read("lmonitor", "qt", "qml", "pages", "Dashboard.qml").count("< Tokens.tempLimits.") == 2)
chk("... and says very hot from the dark red limit", read("lmonitor", "qt", "qml", "pages", "Dashboard.qml").count(">= Tokens.tempLimits.") == 2)
lap = json.load(open(os.path.join(ROOT, "lmonitor", "data", "chassis.json"), encoding="utf-8"))["laptop"]
for k in ("dell-g15-5510", "lenovo-legion-5-2022"):
    far = [abs((a[0] - 20) - (580 - b[0] - b[2])) for a, b in (lap[k]["fins"], lap[k]["side_fins"])]
    print("       ", k, far)
    chk(k + ": the vents of both sides are mirror images, inside the case", max(far) <= 1 and all(b[0] + b[2] <= 580 for b in lap[k]["fins"] + lap[k]["side_fins"]))
print("FAILED" if bad else "all ok"); sys.exit(bool(bad))
