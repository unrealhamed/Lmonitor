"""1.44.0: marks on a cooling test (by hand, by itself), every reading under the pointer, one voice on the result page."""
import json, os, random, sys, tempfile, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import lmonitor.engine as E
fails = []
def chk(n, ok):
    print(("PASS " if ok else "FAIL ") + n)
    if not ok: fails.append(n)
CM, CS, CT = E.CoolingMarks, E.CoolingSmart, E.CoolingTest


def rows(n, temp, watt, kind="gpu", fan=lambda s: 2800, ease=lambda s: 1.0, seed=1, jitter=0.6, other=lambda s: 10):
    """Readings, one a second: temp(s), watt(s) of the part under load."""
    rnd, out = random.Random(seed), []
    for s in range(n):
        t, w = round(temp(s) + rnd.uniform(-jitter, jitter), 1), watt(s) + rnd.uniform(-1.5, 1.5)
        a, b = (t, w), (45, other(s))
        c, g = (a, b) if kind == "cpu" else (b, a)
        out.append([float(s), c[0], 3000, c[1], 99, g[0], fan(s), False, 2300, g[1], 99, g[0] + 13, ease(s), fan(s), fan(s)])
    return out


def scan(r, kind):
    m = []
    for i in range(5, len(r) + 1, 5):
        CM.add_auto(m, r[max(0, i - 150):i], kind)
    return CM.done(m, r, kind)


import math
warm = lambda s, top=80, tau=25: top - 45 * math.exp(-s / tau)
drop = lambda s, at=150, d=6: warm(s) - (d * (1 - math.exp(-(s - at) / 20)) if s > at else 0)

# ---- by itself: only what is sure
x = scan(rows(300, drop, lambda s: 95), "gpu")
chk("a cooling pad switched on: found by itself, near its moment: %s" % x, len(x) == 1 and 135 <= x[0]["at"] <= 185 and x[0]["effect"]["tone"] == "good" and x[0]["effect"]["dt"] <= -4)
chk("... and in words", CM.view(x)[0]["title"][0] == "It cools better from here" and "cooler than before" in CM.text(x[0])[0] and "خنک‌تر از قبلش" in CM.text(x[0])[1])
bad = [s for s in range(40) if scan(rows(320, warm, lambda s: 95, seed=s, jitter=2.0), "gpu")]
chk("an ordinary test, 40 times with a jumping sensor: never a mark %s" % bad, not bad)
chk("cooler because it works less: nothing", scan(rows(300, drop, lambda s: 95 if s < 150 else 80), "gpu") == [])
chk("cooler because the other part calmed down: nothing", scan(rows(300, drop, lambda s: 95, other=lambda s: 40 if s < 150 else 8), "gpu") == [])
chk("a dip that does not last is not kept", scan(rows(320, lambda s: warm(s) - (6 if 150 < s < 215 else 0), lambda s: 95), "gpu") == [])
over = lambda s: warm(s, 88, 8) + 6 * math.exp(-max(0, s - 20) / 60)
chk("fans that calm the first heat slowly: nothing", scan(rows(300, over, lambda s: 95), "gpu") == [])
held = rows(300, lambda s: warm(s, 89, 10), lambda s: 70 if s < 150 else 78, "cpu", ease=lambda s: 0.6 if s > 5 else 0.2)
x = scan(held, "cpu")
chk("a held processor: more power at the same heat is the sign: %s" % x, len(x) == 1 and x[0]["effect"]["dw"] >= 6 and "it cools better" in CM.text(x[0])[0])
bad = [s for s in range(20) if scan(rows(300, lambda s: warm(s, 89, 10), lambda q: 73 + 7 * math.sin(q / 5.0 + s), "cpu", ease=lambda s: 0.6, seed=s, jitter=2), "cpu")]
chk("a held processor whose power only swings: nothing %s" % bad, not bad)
chk("no power reading: nothing", scan([r[:9] + [None] + r[10:] for r in rows(300, drop, lambda s: 95)], "gpu") == [])

# ---- by hand
r = rows(300, drop, lambda s: 95)
e = CM.effect(r, 150, 299, "gpu")
chk("a mark by hand: 6 degrees cooler, measured: %s" % e, e["tone"] == "good" and -7 <= e["dt"] <= -5)
chk("too early to say while it runs", CM.effect(r, 150, 170, "gpu") == {"wait": True})
chk("in the warming up there is nothing to compare with", CM.effect(r, 20, 299, "gpu") is None and CM.effect(r, 45, 299, "gpu") is None)
chk("nothing changed: said so", CM.effect(rows(300, warm, lambda s: 95), 150, 299, "gpu")["tone"] == "same")
chk("cooler, but with less work: neutral, with its reason", CM.effect(rows(300, drop, lambda s: 95 if s < 150 else 80), 150, 299, "gpu")["tone"] == "same"
    and "less power" in CM.text({"effect": CM.effect(rows(300, drop, lambda s: 95 if s < 150 else 80), 150, 299, "gpu")})[0])
chk("faster fans are named", "fans also got" in CM.text({"effect": CM.effect(rows(300, drop, lambda s: 95, fan=lambda s: 2000 if s < 150 else 2800), 150, 299, "gpu")})[0])


# ---- in the test itself: it waits for the effect, keeps the mark, and is like no other test then
class Load:
    running, ease = True, 1.0
    def start(self, limit): pass
    def stop(self): pass
def run(d, marks=(), temp=warm, seed=3):
    ct = CT(os.path.join(d, "c.json"), Load(), Load()); n0 = len(ct.load_all())
    rs = rows(700, temp, lambda s: 95, seed=seed, jitter=0.2)
    ct.start("x", "gpu", now=0, smart=True, cond={"ac": True, "plan": "Balanced", "slider": "", "apps": [], "idle": {"g": 35}})
    at = {}
    for x in rs:
        s = x[0]
        if ct.phase != "cool" and int(s) in marks: at[int(s)] = ct.mark("Cooling pad on")
        cool = ct.phase == "cool"
        ct.tick({"c_temp": 45, "c_clk": 3000, "c_pow": 10, "c_use": 5, "g_temp": 40 if cool else x[5], "g_clk": 2300, "g_pow": 5 if cool else x[9], "g_use": 99, "g_hot": x[11]}, [("GPU", 2800)], False, now=s)
        if ct.state != "running": break
    assert len(ct.load_all()) == n0 + 1
    return ct, at
with tempfile.TemporaryDirectory() as d:
    a, _ = run(d); b, at = run(d, (140,), lambda s: drop(s, 140))
    la, lb = a.result["secs"], b.result["secs"]
    chk("the test goes on until the mark's effect is measured: %s -> %s s" % (la, lb), la < 140 + CM.AFTER <= lb)
    m = b.result["marks"]
    chk("one mark, by hand, with what it did (not a second one by itself): %s" % m, len(m) == 1 and not m[0]["auto"] and m[0]["effect"]["tone"] == "good")
    chk("such a test is not judged against the others", b.result["rel"].get("changed") and CS.standing(b.result["rel"])["tone"] == "base"
        and b.previous(b.result) is None and any("in the middle" in t[0] for t in CS.differs(a.result, b.result)))
    c, _ = run(d)
    chk("... nor are later ones judged against it", c.previous(c.result)["when"] == a.result["when"] and not c.result["marks"])
    w = b.result["when"]
    c.mark_edit(w, m[0]["at"], "opened the window")
    get = lambda: next(x for x in c.load_all() if x["when"] == w)
    chk("its name can be changed later", get()["marks"][0]["name"] == "opened the window")
    c.mark_edit(w, m[0]["at"])
    chk("taken away: like the others again", get()["marks"] == [] and not get()["rel"].get("changed") and get()["rel"]["base_when"] == a.result["when"])
    chk("the hotspot is kept with the chart", len(get()["line"]["hot"]) == len(get()["line"]["t"]) and get()["line"]["hot"][5] is not None)
    chk("no mark after the load, or without a test", c.mark() is None)

# ---- one voice: the sentence and the banner of the result page (the user's two processor tests of 2026-12-26)
cond = {"ac": True, "plan": "Turbo", "slider": "", "apps": [], "idle": {"c": 37}}
old = {"when": 1, "kind": "cpu", "held": True, "smart": True, "cpu_end": 89.1, "pow_avg": 70.9, "score": 45, "cond": cond, "fan": {"state": "ok", "end": 2800}, "recovery": {"pct": 79}}
new = dict(old, when=2, cpu_end=89.2, pow_avg=78.7, fan={"state": "ok", "idle": 2800, "end": 2790, "secs": None}, recovery={"pct": 100})
rel = CS.relative(new, old); vs, ag = CS.standing(rel), CS.against(new, old)
chk("both say better: %s / %s" % (vs["text"][0], ag["text"][0]), vs["tone"] == ag["tone"] == "good" and "11% more power" in ag["text"][0])
chk("no made-up percent of added points", "%" not in vs["text"][0] + vs["text"][1] + vs["short"][0])
chk("the reason names the power at the same temperature", ["11% more power at the same temperature", "11% برق بیشتر در همان دما"] in [p["text"] for p in rel["parts"]])
x = CS.verdict(old, new)
chk("side by side: power, not speed: %s" % x["text"][0], x["tone"] == "good" and "11% more power at the same temperature" in x["text"][0] and "faster" not in x["text"][0])
x = CS.verdict({"kind": "gpu", "gpu_end": 67.4}, {"kind": "gpu", "gpu_end": 71.8})
chk("67 and 72 are 5 degrees apart", "5° hotter" in x["text"][0])
ag = CS.against(dict(old, when=2), old)
chk("the same power: about as cool", ag["tone"] == "same" and "About as cool" in ag["text"][0])
pg = open(os.path.join(ROOT, "lmonitor", "qt", "qml", "pages", "CoolingTestPage.qml"), encoding="utf-8").read()
chk("fans that were fast from the start: in words", '"The same from the start"' in pg)
fa = open(os.path.join(ROOT, "lmonitor", "qt", "qml", "Lmonitor", "fa.js"), encoding="utf-8").read()
chk("each name of a mark has its Persian text and is known to the page", all('"%s":' % n in fa and '"%s"' % n in pg for n in set(CM.names(True) + CM.names(False))))

# ---- two tests side by side: why, under each chart
W = E.CoolingWhy
ln = lambda load, fan: {"t": [float(i) for i in range(0, load + 121, 4)], "load": load, "span": load + 120, "gfan": [fan if i <= load else 0 for i in range(0, load + 121, 4)],
                        "cfan": [fan if i <= load else 0 for i in range(0, load + 121, 4)], "g": [70.0] * 200, "gclk": [2300.0] * 200, "gpow": [90.0] * 200}
g = lambda **k: dict({"kind": "gpu", "when": 1, "gpu_end": 68.0, "gclk_end": 2200, "gpow_avg": 80.0, "gload": 2, "limits": [], "tags": [], "line": ln(200, 2800),
                      "cond": {"ac": True, "plan": "Turbo", "slider": "best", "apps": [], "idle": {"g": 35}}}, **k)
def why(a, b):
    f = W._facts(a, b, "gpu"); return {"temp": W.temp(f), "clk": W.clock(f), "pow": W.power(f), "fan": W.fan(a, b, "gpu", f)}
x = why(g(gload=1), g(gpu_end=74.0, gpow_avg=97.0, gclk_end=2385))
chk("the user's two graphics tests: hotter because of more power, more power because the test is even: %s" % [v[0] for v in x.values()],
    x["temp"][0].startswith("6° hotter, because it used 21% more power") and "more even" in x["pow"][0] and "more even" in x["clk"][0] and "not the reason" in x["fan"][0])
x = why(g(), g(gpu_end=74.0))
chk("hotter with the same work: dust, vents or the room", "no more power" in x["temp"][0] and "Dust" in x["temp"][0] and "About the same power" in x["pow"][0])
chk("a little more power explains only a part", why(g(), g(gpu_end=80.0, gpow_avg=84.0))["temp"][0].startswith("12° hotter, partly because"))
chk("cooler after cleaning", "it ran after cleaning" in why(g(), g(gpu_end=62.0, tags=["After cleaning"]))["temp"][0])
chk("slower fans are a reason", "the fans turned 25% slower" in why(g(), g(gpu_end=74.0, line=ln(200, 2100)))["temp"][0])
chk("it started warmer", "already 5° warmer" in why(g(), g(gpu_end=73.0, cond=dict(g()["cond"], idle={"g": 40})))["temp"][0])
x = why(g(), g(gpow_avg=70.0))
chk("no reason in the readings: said so", "do not show why" in x["pow"][0])
h = W._facts(dict(old, clk_end=3000, line=ln(154, 2800)), dict(new, clk_end=3200, line=ln(161, 2800)), "cpu")
chk("a held processor: the power is the measure", "better" in W.power(h)[0] and "holds the processor" in W.temp(h)[0] and "look at the power" in W.clock(h)[0])
ov = W.add(CT.overlay(g(line=ln(256, 2800)), g(line=ln(191, 2800))), g(line=ln(256, 2800)), g(line=ln(191, 2800)))
chk("the shorter one is said (3:11 instead of 4:16), each chart has its sentence", "3:11 instead of 4:16" in ov["ends"][0] and all(c["why"] and len(c["why"]) == 2 for c in ov["charts"]) and len(ov["charts"]) == 4)
chk("tests as long as each other: nothing about the end", W.add(CT.overlay(g(), g()), g(), g())["ends"] is None)
# ---- ... and at each moment under the pointer
A, B = g(line=ln(256, 2800)), g(line=dict(ln(191, 2800), g=[75.0] * 200, gpow=[108.0] * 200))
ov = W.add(CT.overlay(A, B), A, B); t = {c["kind"]: c["notes"] for c in ov["charts"]}; at = lambda s: round(s / ov["secs"] * 179)
chk("each point of each chart has its reason", all(len(n) == 180 and all(n) for n in t.values()))
chk("under load: %s" % t["temp"][at(120)][0], t["temp"][at(120)][0] == "5° hotter, because it used 20% more power just before.")
chk("one of them was over: no fair moment", "no fair comparison" in t["temp"][at(220)][0])

# ---- a mark put on the chart by a right click, also on a saved test
ct = E.CoolingTest.__new__(E.CoolingTest); ct.path = os.path.join(tempfile.mkdtemp(), "c.json"); ct.state, ct.result, ct.rows, ct.cool, ct.marks, ct.lock = "idle", None, [], [], [], threading.RLock()
sec = [float(i) for i in range(0, 261, 4)]
sv = g(when=5.0, name="", score=100, line={"t": sec, "load": 260.0, "span": 260, "g": [drop(i) for i in sec], "gclk": [2300.0] * 66, "gpow": [95.0] * 66, "gfan": [2800] * 66})
open(ct.path, "w", encoding="utf-8").write(json.dumps([sv])); ct.mark_add(5.0, 150.0, "Cooling pad on"); m = json.load(open(ct.path, encoding="utf-8"))[0]["marks"]
chk("a mark on a saved test: what it did comes from its chart: %s" % m, len(m) == 1 and m[0]["name"] == "Cooling pad on" and m[0]["effect"]["tone"] == "good" and -7 <= m[0]["effect"]["dt"] <= -4)
ct.mark_edit(5.0, 150.0, "Room made cooler"); m = json.load(open(ct.path, encoding="utf-8"))[0]["marks"]; chk("its name can change", m[0]["name"] == "Room made cooler")
ct.mark_edit(5.0, 150.0); chk("and it can go", not json.load(open(ct.path, encoding="utf-8"))[0]["marks"])
ct.state, ct.rows = "running", rows(200, warm, lambda s: 95)
chk("a running test: the moment under the pointer, not now", ct.mark("", 120.2) == 120.0 and ct.mark() == 199.0)

# ---- three or four tests of one kind
four = [g(when=i, gpu_end=68.0 + d, line=dict(ln(200, 2800), g=[68.0 + d] * 200)) for i, d in enumerate((0, 5, -4, 1))]
ov = W.many(CT.overlay(*four), four)
chk("four lines on each chart, every test in one reason, a note at each point", all(len(c["lines"]) == 4 and sorted(sum((w[0] for w in c["whys"]), [])) == [1, 2, 3] and all(c["notes"]) for c in ov["charts"]) and len(ov["charts"]) == 4)
chk("the note is about the one that stands out: %s" % ov["charts"][0]["notes"][60][0], ov["charts"][0]["notes"][60][0].startswith("{1} against {0}: 5° hotter"))
x = CS.best(four); chk("the coolest one is named: %s" % x["text"][0], x["best"] == 2 and x["text"][0] == "{2} was the coolest: 9° less than {1}.")
chk("less power, less heat: not called better", CS.best(four[:2] + [dict(four[2], gpow_avg=60.0)])["best"] is None)
chk("about the same", "about the same" in CS.best([four[0], four[3], four[0]])["text"][0])
x = CS.best([dict(old, when=i, pow_avg=w) for i, w in enumerate((70, 71, 80))]); chk("a held processor: the most power is the best: %s" % x["text"][0], x["best"] == 2 and "14% more power than {0}" in x["text"][0])
x = CS.differs_many([dict(four[0], gload=1), four[1], four[2]]); chk("what was different: said once", len(x) == 1)
from types import SimpleNamespace as NS
from lmonitor.backend import Backend
bk = lambda l: NS(cooling_test=NS(load_all=lambda: l), _cooling_item=lambda x: x)
chk("four together, never five, never of two kinds", len(Backend.cooling_compare(bk(four), 0, 1, 2, 3)["items"]) == 4 and Backend.cooling_compare(bk(four + [dict(four[0], when=9)]), 0, 1, 2, 3, 9) == {}
    and Backend.cooling_compare(bk(four[:2] + [dict(old, when=9)]), 0, 1, 9) == {})
sys.exit(1 if fails else 0)
