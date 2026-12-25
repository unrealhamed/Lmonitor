"""1.43.0, seen on the installed program (2026-12-25): "Both" of the cooling test stopped after 5 s at 95 °C with the score 0, and with an
overlay on the page did not know the charger and the power mode."""
import json, os as _os, random, sys, tempfile, time
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)
from lmonitor.engine import CoolingTest as CT, CoolingSmart, Precheck
from lmonitor.engine.coolingtest import CpuLoad5
from lmonitor.backend import Backend
import lmonitor.backend as B

class Load:
    def __init__(self): self.on, self.ease = False, 1.0
    running = property(lambda s: s.on)
    def start(self, limit): self.on = True
    def stop(self): self.on = False
tmp = tempfile.mkdtemp(); n = [0]
def run(k, most, ease=True, noise=1.0):
    """A laptop as measured on 2026-12-25 (27 W: 62 °C; 116 W: 96 °C after 3 s): k = how badly it cools, most = the watts of a full load."""
    n[0] += 1; rnd = random.Random(3)
    ct = CT(path=_os.path.join(tmp, "c%d.json" % n[0]), load=Load(), gpu_load=Load())
    if not ease: ct._ease = lambda t: setattr(ct.load, "ease", 1.0)
    ct.start("", "both", now=0, smart=True, cond=Precheck().state())
    if not ease: ct.load.ease = 1.0
    sink, die, seen = 48.0, 62.0, []
    for s in range(1000):
        e = ct.load.ease if ct.load.on else 0
        p = 27 + (most - 27) * min(1, e * 2.2) if ct.load.on else 12
        sink += (35 + p * 0.27 * k - sink) / 45
        die += (sink + p * 0.42 * k - die) * 0.75
        t = die + rnd.gauss(0, noise)
        ct.tick({"c_temp": t, "c_clk": 3300 if e < 1 else 3000, "c_pow": p, "c_use": 100, "g_temp": 70, "g_clk": 2300, "g_pow": 80, "g_use": 99, "g_hot": 80}, fans=[2700.0], now=s)
        seen.append((s, t, e))
        if ct.state != "running": break
    return ct, seen
old, _ = run(1, 116, ease=False)
chk("(the full load at once stops this laptop after %d s)" % old.rows[-1][0], old.reason == "cpu_hot" and old.rows[-1][0] < CT.BURST)
new, seen = run(1, 116)
r = new.result
chk("the load grows bit by bit: the same laptop gets a full result", new.state == "done" and r["score"] is not None and r["held"] and max(t for _, t, _ in seen) < CT.CPU_MAX)
chk("... and it is a real load: about the most the cooling carries (%d W at %d °C)" % (r["pow_avg"], r["cpu_end"]), r["pow_avg"] >= 65 and 86 <= r["cpu_end"] <= 94)
chk("... said in words, never a good score", [x["cause"] for x in r["limits"]] == ["held"] and "%d W" % round(r["pow_avg"]) in CoolingSmart.limit_text(r["limits"][0])[1]
    and r["throttled"] and r["score"] <= 45)
worse, _ = run(1.3, 116)
chk("dustier: fewer watts at the same temperature, and the score against the first test falls (%d W, %d)" % (worse.result["pow_avg"], CoolingSmart.relative(worse.result, r)["score"]),
    worse.result["pow_avg"] < r["pow_avg"] - 8 and CoolingSmart.relative(worse.result, r)["score"] < 90)
cool, seen = run(1, 45)
chk("a cool PC: its full load after a few seconds, a good result", not cool.result["held"] and cool.result["score"] >= 80 and next(s for s, _, e in seen if e == 1.0) <= 40 and not cool.result["limits"])
ct = CT(path=_os.path.join(tmp, "stay.json"), load=Load(), gpu_load=Load()); ct.start("", "both", now=0, smart=True, cond=Precheck().state())
for s in range(40, 50): ct.tick({"c_temp": 96, "g_temp": 60}, now=s)
chk("95 °C that stays although the load gave way: stopped after 3 s", ct.reason == "cpu_hot" and ct.rows[-1][0] == 43 and not ct.load.on and not ct.gpu_load.on)
ct.start("", "both", now=0); ct.tick({"c_temp": 100, "g_temp": 60}, now=1); one = ct.state
ct.tick({"c_temp": 100, "g_temp": 60}, now=2)
chk("100 °C: one reading is a spike, the second one stops it", one == "running" and ct.reason == "cpu_hot" and not ct.load.on)

def stopped(at):
    ct = CT(path=_os.path.join(tmp, "s%d.json" % at), load=Load(), gpu_load=Load()); ct.start("", "both", now=0, smart=True, cond=Precheck().state())
    ct.tick({"c_temp": 60, "g_temp": 50}, now=max(0, at - 5))
    for s in range(at - 3, at + 1): ct.tick({"c_temp": 95, "g_temp": 50}, now=s)
    return ct
a, b = stopped(5), stopped(29)
chk("95 °C in the first seconds: stopped, no score, not saved", all(x.state == "stopped" and x.result["score"] is None and x.result["verdict"] == "burst" and not x.load_all() for x in (a, b)))
chk("... and no advice from so short a test", CoolingSmart.tips(a.result) == [])
c = stopped(31)
chk("later: too hot, as before", c.result["verdict"] == "too_hot" and c.result["score"] == 0)
json.dump([{"name": "", "kind": "both", "when": 5.0, "secs": 5, "reason": "cpu_hot", "score": 0, "cpu_score": 0, "gpu_score": None, "verdict": "too_hot", "cpu_max": 95.0}], open(a.path, "w"))
x = a.load_all()[0]
chk("a saved one of before: still in the list, without its 0", x["score"] is None and x["cpu_score"] is None and x["cpu_max"] == 95.0)

# ---- the real load really gives way (short: 2 x 0.7 s)
ld = CpuLoad5(); real = _os.cpu_count; _os.cpu_count = lambda: 1
try:
    ld.ease = 1.0; ld.start(5); time.sleep(0.2)
    def used(sec):
        a = time.process_time(); time.sleep(sec); return (time.process_time() - a) / sec
    full = used(0.7); ld.ease = 0.3; time.sleep(0.1); less = used(0.7)
finally:
    _os.cpu_count = real; ld.stop()
chk("one thread of the real load: %.2f of a core, eased %.2f" % (full, less), less < full * 0.6)

# ---- the charger and the power mode are read while an overlay is on
b = Backend()
B_power, B_bat, B_use = B.power_mode, B.on_battery, B.process_usage
B.power_mode, B.on_battery, B.process_usage = lambda: {"plan": "Turbo", "slider": "best"}, lambda: False, lambda: {}
try:
    b._watch_t = time.monotonic()         # the overlay has just looked
    b._cooling_watch()
finally:
    B.power_mode, B.on_battery, B.process_usage = B_power, B_bat, B_use
st = b.precheck.state()
# the temperature of now is known as soon as the page opens: it was watched before
class Tel:
    snap = {"c_temp": 45.0, "g_temp": 38.0, "c_use": 4.0}
p = Precheck()
for i in range(6): p.feed(Tel.snap, 100.0 + i)
chk("steady after 6 readings (was 15)", p.idle()["stable"] is True and p.idle()["done"] == 1.0)
b._precheck, b.idle, b.cooling_open = Precheck(), False, False
b.telemetry.sample = lambda: Tel.snap
b.telemetry.snap = Tel.snap
for i in range(3): b.sample()
chk("the temperatures are kept before the page is open", len(b.precheck.rows) == 3)
b.close()
chk("overlay on: charger and power mode are known", st["ac"] is True and st["plan"] == "Turbo")
f = CT(path=_os.path.join(tmp, "fan.json"), load=Load(), gpu_load=Load()); f.start("", "both", now=0, smart=True, cond=Precheck().state())
f.tick({"c_temp": 60, "g_temp": 50}, fans=[("CPU fan", 2500.0), ("GPU fan", 2700.0)], now=1); f.tick({"c_temp": 60, "g_temp": 50}, fans=[2400.0], now=2)
chk("the two fans are kept apart, nameless ones only as the fastest", [(r[6], r[13], r[14]) for r in f.rows] == [(2700.0, 2500.0, 2700.0), (2400.0, None, None)])
f._end("user"); chk("... and saved for the chart", f.result["line"]["cfan"] == [2500.0, None] and f.result["line"]["gfan"] == [2700.0, None])
long = CT(path=_os.path.join(tmp, "long.json"), load=Load(), gpu_load=Load()); long.start("", "both", now=0, smart=True, cond=Precheck().state())
for i in range(1, 208): long.tick({"c_temp": 60, "g_temp": 50}, now=i)
if long.state == "running": long._end("user")
last = (long.rows + long.cool)[-1][0]
chk("a saved line reaches the last reading", long.result["line"]["t"][-1] == round(last, 1) and len(long.result["line"]["t"]) == len(long.result["line"]["c"]))
t1 = {"kind": "both", "secs": 100, "line": {"t": [0, 50, 100], "c": [40, 80, 90], "g": [30, 60, 70], "cfan": [2000, None, None], "gfan": [], "fan": [2000, 3000, 4000]}}
t2 = {"kind": "cpu", "secs": 200, "line": {"t": [0, 100, 200], "c": [40, 60, 50], "g": [], "fan": [2000, 2000, 2000]}}
o = CT.overlay(t1, t2, points=5)
by = {(c["kind"], c["part"]): c for c in o["charts"]}
chk("two tests over each other: on one time line, nothing made up after the end", o["secs"] == 200 and o["parts"] == ["cpu"] and by["temp", "cpu"]["lines"] == [[40, 80, 90, None, None], [40, 50, 60, 55, 50]])
chk("... the fans by name only when both tests have them", ("fan", "any") in by and ("fan", "cpu") not in by and ("clk", "cpu") not in by)
t3 = dict(t1, line=dict(t1["line"], clk=[4000, 3900, 3800]))
c3 = next(c for c in CT.overlay(t2, t3, points=5)["charts"] if c["kind"] == "clk")
chk("... what only one test saved is shown, and said", c3["none"] == 0 and c3["lines"][0] == [] and c3["lines"][1][0] == 4000)
z = lambda g0, g1, when: {"kind": "both", "when": when, "score": 45, "cpu_end": 89.0, "gpu_end": g1, "gpow_avg": 95.0, "cond": {"ac": True, "idle": {"c": 40.0, "g": g0}}}
s = lambda x: CoolingSmart.standing(CoolingSmart.relative(x, z(33.0, 75.0, 1)))
chk("a warmer start is not called worse, a cooler one not better", s(z(37.0, 79.0, 2))["tone"] == "same" and "warmer" in s(z(37.0, 79.0, 2))["text"][0] and "cooler" in s(dict(z(29.0, 71.0, 2), cpu_end=85.0))["text"][0])
chk("... the same start: worse, and than which first test", s(z(33.0, 79.0, 2))["tone"] == "warn" and s(z(33.0, 79.0, 2))["text"][0].endswith("your first test of both parts"))
chk("... nor in the comparison", CoolingSmart.verdict(z(33.0, 75.0, 1), z(37.0, 79.0, 2))["tone"] == "same" and CoolingSmart.verdict(z(33.0, 75.0, 1), z(33.0, 79.0, 2))["tone"] == "warn")
d = CoolingSmart.differs({"kind": "cpu", "smart": True}, {"kind": "both", "smart": True})
chk("one part against both: the result may not be right", "may not be right" in d[0][0] and "ممکن است" in d[0][1])
chk("... a test without a chart: none", CT.overlay(t1, {"kind": "cpu", "secs": 0}) is None)
class Fan:
    _fan_top, _fan_laptop, _layout = 0.0, None, {"kind": "laptop"}
    cooling_test = type("T", (), {"load_all": staticmethod(lambda: [{"fan_max": 2800.0}, {}])})
    has_battery = lambda self: True
    full = B.Backend.fan_full
x = Fan(); a = x.full(); x._fan_top = 6400.0; c = x.full(); x._layout, x._fan_top = {"kind": "desktop"}, 900.0
chk("the top of a fan chart: a usual full speed, more only when it was seen", (a, c, x.full()) == (6000, 7000, 3000))
ab = lambda a, b: any("battery" in x[0] for x in CoolingSmart.differs({"cond": {"ac": a}}, {"cond": {"ac": b}}))
chk("compare: an unknown charger is not called the battery", ab(True, False) and not ab(None, True))
fa = open(_os.path.join(ROOT, "lmonitor", "qt", "qml", "Lmonitor", "fa.js"), encoding="utf-8").read()
chk("Persian texts", all(json.dumps(t, ensure_ascii=False) + ":" in fa for t in CT.VERDICTS["burst"]))
print(f"phase110: {ok} ok, {bad} failed")
sys.exit(1 if bad else 0)
