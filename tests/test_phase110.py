"""1.43.0, seen on the installed program (2026-12-25): "Both" of the cooling test stopped after 5 s at 95 °C with the score 0, and with an
overlay on the page did not know the charger and the power mode."""
import json, os as _os, sys, tempfile, time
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
    def start(self, limit): self.on, self.ease = True, 1.0
    def stop(self): self.on = False
tmp = tempfile.mkdtemp(); n = [0]
def run(watts, fan_secs, kind="both", secs=400, ease=True):
    """A simple laptop: heat of the chip over the heatsink, fans that need `fan_secs`; watts(second) = what a full load may draw."""
    n[0] += 1
    ct = CT(path=_os.path.join(tmp, "c%d.json" % n[0]), load=Load(), gpu_load=Load())
    if not ease: ct._ease = lambda s, t: None
    ct.start("", kind, now=0, smart=True, cond=Precheck().state())
    sink, seen = 38.0, []
    for s in range(0, secs):
        p = watts(s) * ct.load.ease if ct.load.on else 10
        cool = 1.2 + 1.8 * min(1, s / fan_secs)
        sink += (p + 40 - (sink - 25) * cool) / 60
        t = sink + p * 0.42
        ct.tick({"c_temp": t, "c_clk": 3300, "c_pow": p, "c_use": 100, "g_temp": 55, "g_clk": 2300, "g_pow": 80, "g_use": 99, "g_hot": 65}, fans=[2700.0], now=s)
        seen.append((s, t, ct.load.ease))
        if ct.state != "running" or ct.phase == "cool": break
    return ct, seen
boost = lambda s: 125 if s < 56 else 60
old, _ = run(boost, 15, ease=False)
new, seen = run(boost, 15)
chk("(the model stops in the first seconds without the gentle start: %d s)" % old.rows[-1][0], old.reason == "cpu_hot" and old.rows[-1][0] < CT.BURST)
chk("gentle start: the same PC goes on to a full result", new.phase == "cool" and not new.reason and max(t for _, t, _ in seen) < CT.CPU_STOP)
chk("... the load gave way at first and is full at the end", min(e for _, _, e in seen) < 1 and seen[-1][2] == 1.0)
cold, seen = run(lambda s: 60, 15)
chk("a cool PC: full load from the first second, as before", all(e == 1.0 for _, _, e in seen))
bad_pc, seen = run(lambda s: 170, 15)
chk("a PC that stays too hot is still stopped at 95 °C", bad_pc.reason == "cpu_hot" and not bad_pc.load.on and not bad_pc.gpu_load.on)
chk("the limit itself has not moved", CT.CPU_STOP == 95 and CT.EASE_AT < CT.CPU_STOP)

def stopped(at):
    ct = CT(path=_os.path.join(tmp, "s%d.json" % at), load=Load(), gpu_load=Load()); ct.start("", "both", now=0, smart=True, cond=Precheck().state())
    ct.tick({"c_temp": 60, "g_temp": 50}, now=max(0, at - 5)); ct.tick({"c_temp": 95, "g_temp": 50}, now=at); return ct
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
    ld.start(5); time.sleep(0.2)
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
fa = open(_os.path.join(ROOT, "lmonitor", "qt", "qml", "Lmonitor", "fa.js"), encoding="utf-8").read()
chk("Persian texts", all(json.dumps(t, ensure_ascii=False) + ":" in fa for t in CT.VERDICTS["burst"]))
print(f"phase110: {ok} ok, {bad} failed")
sys.exit(1 if bad else 0)
