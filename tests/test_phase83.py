"""1.41.0 phase 4 - new features, real data only.
- throttling: the NVIDIA driver's own "slowed down by heat" is recorded with every session row, counted
  while the card is busy, said in plain words in the report (with a tip) and on the share card;
  the processor's slowdown only where its readings came from the sensor driver
- share a session as a picture: story / wide, dark / light, English / Persian, the PC model can be
  hidden; nothing is sent anywhere (the window draws it into a PNG)
- the 5-minute cooling test: a bounded processor load, auto-stop at 95 / 90 °C, on error, at the end
  and when Lmonitor closes; a score from what was measured; named results compared; never a fan,
  clock, voltage or power change"""
import io, os as _os, re, sys, tempfile, time
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
ok = bad = 0
def chk(name, cond):
    global ok, bad
    ok, bad = ok + bool(cond), bad + (not cond)
    print(("PASS " if cond else "FAIL ") + name)
read = lambda *p: io.open(_os.path.join(ROOT, *p), encoding="utf-8").read()

import lmonitor.engine as E
SA, SR, CT = E.SessionAnalyzer, E.SessionReport, E.CoolingTest

# ---- 1. throttling from the driver
chk("the recorder keeps the driver's heat flag", "g_therm" in E.SessionRecorder.KEYS)
n = 60
c = {"t": list(range(n)), "fps": [90] * n, "g_use": [97] * n, "c_use": [40] * n, "g_plim": [False] * n,
     "g_therm": [i < 12 for i in range(n)]}
lim = SA.limits(c)
chk("thermal share counted while the card is busy (12 of 60)", abs(lim["thermal"] - 0.2) < 1e-9)
c2 = dict(c, g_use=[20] * n)
chk("an idle card is not counted", SA.limits(c2)["thermal"] is None)
c3 = dict(c, g_therm=[None] * n)
chk("no driver answer (AMD / Intel): None, never 0", SA.limits(c3)["thermal"] is None)
s = {"limit": lim, "gpu_status": "possible", "cpu_status": "ok"}
t = SR.throttling(s)
chk("throttling(): gpu_heat from the driver", abs(t["gpu_heat"] - 0.2) < 1e-9 and t["cpu_heat"] is False)
chk("share line says how long", SR.throttle_line(s) == "Graphics card slowed by heat 20% of the time")
texts = [x["text"] for x in SR.noticed(s)]
chk("the report says it in plain words", "The graphics card slowed itself down to stay cool." in texts)
chk("the clock guess is not said twice when the driver spoke",
    not any(x["text"] == txt for x in SR.noticed(s) for k, st, src, sev, txt, tip in SR.PLAIN if k == "gpu_status"))
cool = {"limit": dict(lim, thermal=0.01)}
chk("a little heat is not a finding", SR.throttle_line(cool) == "Heat did not slow anything down"
    and "The graphics card slowed itself down to stay cool." not in [x["text"] for x in SR.noticed(cool)])
chk("nothing measured -> no line", SR.throttle_line({"limit": {}}) == "")
chk("CPU: only with trusted readings", SR.throttling({"cpu_status": "possible", "c_approx": True})["cpu_heat"] is False
    and SR.throttling({"cpu_status": "possible", "c_approx": False})["cpu_heat"] is True)
chk("AI export carries the heat column", '("g_therm", "GPU slowed by heat")' in read("lmonitor/backend.py"))

# ---- 2. the share card
be = read("lmonitor/backend.py")
chk("share_card: no network, PC model can be hidden", "def share_card(self, sid, hide_pc=False):" in be
    and "if not hide_pc:" in be and "urllib" not in be[be.index("def share_card"):be.index("AI_COLS")])
chk("share link is the plain project address", 'SHARE_LINK = "github.com/unrealhamed/Lmonitor"' in be)
card = read("lmonitor/qt/qml/share/ShareCard.qml")
chk("card sizes: story 1080x1920 and wide 1600x900", "1080" in card and "1920" in card and "1600" in card and "900" in card)
chk("card shows avg / 1% / 0.1% Low, frame time, temps, length, link",
    all(k in card for k in ('"Average FPS"', '"1% Low"', '"0.1% Low"', '"Frame time"', "c_max", "g_max", "duration", "d.link")))
chk("card date in its own language", "card.fa ? card.d.when_fa : card.d.when" in card)
dlg = read("lmonitor/qt/qml/components/ShareDialog.qml")
chk("dialog: copy / save / open folder / hide model",
    all(k in dlg for k in ('"Copy image"', '"Save picture"', '"Open folder"', '"Hide my PC\'s model"')))
tl = read("lmonitor/qt/tools.py")
chk("tools: shareCard / shareImagePath / copyImage", all(k in tl for k in ("def shareCard", "def shareImagePath", "def copyImage")))
chk("Sessions page has a Share button (not while recording)", 'objectName: "shareSession"' in read("lmonitor/qt/qml/pages/SessionsPage.qml"))
chk("the window behind the share box is blurred", "win.shareSid >= 0 ? 1 : 0" in read("lmonitor/qt/qml/Main.qml")
    and "active: win.shareSid >= 0" in read("lmonitor/qt/qml/Main.qml"))

# ---- 3. the cooling test (engine, with a fake load and fake time)
class FakeLoad:
    def __init__(self): self.on = False; self.limit = None; self.stops = 0
    @property
    def running(self): return self.on
    def start(self, limit): self.on = True; self.limit = limit
    def stop(self): self.on = False; self.stops += 1
tmp = tempfile.mkdtemp()
_n = [0]
def test():
    _n[0] += 1
    return CT(path=_os.path.join(tmp, "ct%d.json" % _n[0]), load=FakeLoad(), gpu_load=FakeLoad())
ct = test()
chk("start: the load is bounded by the test length", ct.start("Before cleaning", now=0) and ct.load.limit <= CT.DURATION + 10)
chk("one test at a time", ct.start("again", now=1) is False)
for s_ in range(0, CT.DURATION + 1):
    ct.tick({"c_temp": 70 + min(s_, 100) / 10, "c_clk": 4000 - min(s_, 100), "c_pow": 45, "c_use": 100, "g_temp": 50},
            fans=[4200.0], g_heat=False, now=s_)
chk("ends by itself after five minutes", ct.state == "done" and not ct.load.on)
r = ct.result
chk("result: score and verdict from what was measured", r["score"] is not None and r["verdict"] in CT.VERDICTS)
chk("result: hottest, last minute, clocks, fans", r["cpu_max"] == 80 and abs(r["cpu_end"] - 80) < 1e-9
    and r["clk_start"] and r["clk_end"] == 3900 and r["fan_max"] == 4200)
chk("saved under its name", [x["name"] for x in ct.load_all()] == ["Before cleaning"])

ct = test(); ct.start("hot", now=0)
ct.tick({"c_temp": 60, "g_temp": 50}, now=20)
for s_ in (40, 41, 42, 43):                              # (in the first 30 s: test 110)
    ct.tick({"c_temp": 96, "g_temp": 60}, now=s_)
chk("stops at 95 °C (processor)", ct.state == "stopped" and ct.reason == "cpu_hot" and not ct.load.on
    and ct.result["verdict"] == "too_hot")
ct = test(); ct.start("gpu", now=0)
ct.tick({"c_temp": 70, "g_temp": 91}, now=5)
chk("stops at 90 °C (graphics card)", ct.state == "stopped" and ct.reason == "gpu_hot" and not ct.load.on)
ct = test(); ct.start("err", now=0); ct.load.on = False
ct.tick({"c_temp": 70, "g_temp": 50}, now=3)
chk("stops when the load died (error)", ct.state == "stopped" and ct.reason == "error")
ct = test(); ct.start("bad", now=0)
ct.tick(None, now=2)
chk("stops on any error in a reading", ct.state == "stopped" and not ct.load.on)
ct = test(); ct.start("user", now=0); ct.tick({"c_temp": 70}, now=10); ct.stop("user")
chk("stopped early: no score, not saved", ct.result["score"] is None and ct.result["verdict"] == "stopped" and ct.load_all() == [])
ct = test(); ct.start("no temp", now=0)
for s_ in range(0, CT.DURATION + 1):
    ct.tick({"c_temp": None, "c_clk": 3000}, now=s_)
chk("no processor temperature: no score", ct.result["score"] is None and ct.result["verdict"] == "no_temp")
chk("... and the load ends after LOST seconds, not at the end of the test", ct.reason == "no_sensor" and ct.rows[-1][0] == CT.LOST and not ct.load.on)

# 1.42.0: the temperature is lost in the middle: the 95 / 90 / 105 limits are blind, so the load must end
FULL = {"c_temp": 80, "g_temp": 60, "c_clk": 3000, "g_clk": 2000, "g_use": 99}
def lose(kind, gone, back=None, **kw):
    t = test(); t.start("lost", kind, now=0, **kw)
    for s_ in range(0, 100):
        t.tick(dict(FULL, **({k: None for k in gone} if s_ > 60 and (back is None or s_ < back) else {})), now=s_)
    return t
for kind, gone, words in (("cpu", ["c_temp"], "temp_lost"), ("gpu", ["g_temp"], "g_temp_lost"),
                          ("both", ["c_temp"], "temp_lost"), ("both", ["g_temp"], "g_temp_lost")):
    for kw in ({}, {"smart": True}, {"endless": True, "cond": {}}):
        t = lose(kind, gone, **kw)
        chk("lost %s in a %s test %s: stops, says why, not saved" % (gone[0], kind, sorted(kw)), t.state == "stopped" and t.reason == "no_sensor"
            and t.rows[-1][0] == 60 + CT.LOST and not t.load.on and not t.gpu_load.on and t.result["score"] is None
            and t.result["verdict"] == words and words in CT.VERDICTS and t.load_all() == [])
chk("a short gap does not end it", lose("cpu", ["c_temp"], back=68).state == "running")
chk("the other part's temperature is not needed", lose("cpu", ["g_temp"]).state == "running" and lose("gpu", ["c_temp"]).state == "running")
chk("its words are in Persian too", all(('"%s":' % x) in open(_os.path.join(ROOT, "lmonitor", "qt", "qml", "Lmonitor", "fa.js"), encoding="utf-8").read()
    for k in ("temp_lost", "g_temp_lost") for x in CT.VERDICTS[k]))

def rows(base, drop):
    return [[s_, base + min(s_, 120) / 120 * 15, 4200 - drop * min(s_, 200) / 200, 45, 100, 55, 4800, False] for s_ in range(301)]
a = CT.summarize("before", rows(78, 700)); b = CT.summarize("after", rows(68, 150))
chk("cooler and faster after cleaning scores higher", b["score"] > a["score"])
d = CT.compare(a, b)
chk("compare: after minus before", d["cpu_end"] == -10 and d["clk_end"] == 550 and d["score"] == b["score"] - a["score"])
chk("compare: not measured stays None", CT.compare({"cpu_end": None}, {"cpu_end": 70})["cpu_end"] is None)
ct = test()
for i in range(CT.KEEP + 5):
    ct.save({"name": "t%d" % i, "when": float(i)})
chk("keeps the newest %d" % CT.KEEP, len(ct.load_all()) == CT.KEEP and ct.load_all()[-1]["name"] == "t%d" % (CT.KEEP + 4))
ct.delete(float(CT.KEEP + 4))
chk("delete one", all(x["name"] != "t%d" % (CT.KEEP + 4) for x in ct.load_all()))

# the real load: really runs, really stops
ld = E.CpuLoad5(); ld.start(5)
time.sleep(0.3)
running = ld.running
ld.stop()
chk("the processor load starts and stops", running and not ld.running)

src = read("lmonitor/engine/coolingtest.py")
code = "\n".join(l for l in src.splitlines() if not l.strip().startswith("#"))
code = re.sub(r'"""[\s\S]*?"""', "", code)
chk("reads only: no fan / clock / power / voltage call",
    not re.search(r"set_?fan|SetFan|powercfg|set_?clock|voltage|undervolt|overclock|Control\(", code, re.I))
chk("the load threads are daemons (end with Lmonitor)", "daemon=True" in src)
br = read("lmonitor/qt/bridge.py")
chk("the test stops when Lmonitor closes", 'self._b.cooling_test.stop("closed")' in br)
chk("every second while the test runs, even hidden", 'or self._b.cooling_test.state == "running"' in br)
chk("the sampler feeds the test", "self.cooling_test.tick(" in be)
mq = read("lmonitor/qt/qml/Main.qml")
chk("Hardware > PC cooling page (1.42.0)", '{label: "Cooling test", name: "PC cooling", src: "pages/CoolingTestPage.qml", group: "hw", tool: "cooling"}' in mq)
pg = read("lmonitor/qt/qml/pages/CoolingTestPage.qml")
chk("a warning screen before the start", 'objectName: "coolWarning"' in pg and "coolAccept" not in pg and 'objectName: "coolStart"' in pg)
chk("a Stop button while it runs", 'objectName: "coolStop"' in pg)
chk("the processor, the graphics card or both (1.41.0)", 'objectName: "coolKinds"' in pg and "tools.coolingStart(nameIn.text, page.kind, page.pickEndless, page.tags)" in pg)
chk("the cooling of the games stands beside the saved tests, not beside a running test or a result", 'objectName: "coolNow"; visible: !page.running && !page.inner' in pg)

# ---- 4. Persian texts
fa = read("lmonitor/qt/qml/Lmonitor/fa.js")
need = ["Share", "Share this session", "Copy image", "Save picture", "Hide my PC's model", "Game session", "free and open source",
        "The graphics card slowed itself down to stay cool.", "The processor slowed down from heat", "Heat did not slow anything down",
        "Cooling test", "Take the cooling test", "Start the test", "Saved tests"]
need += [x for v in CT.VERDICTS.values() for x in v]
miss = [k for k in need if ('"%s":' % k) not in fa]
chk("Persian texts %s" % (miss or ""), not miss)
chk("Persian patterns for the numbers", "Graphics card slowed by heat (\\d+)% of the time" in fa
    and "slowed by heat for (\\d+) % of the time it was busy" in fa)

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
