"""cooling.h + coolingtest.h against coolingsmart.py, coolingmarks.py, coolingview.py and coolingtest.py (see same.py). No load runs: made-up readings.
    python native/window/compare_cooling.py TEST_COOLING.exe"""
import json
import os
import random
import shutil
import sys
import tempfile
from types import SimpleNamespace as NS

tmp = os.path.realpath(tempfile.mkdtemp(prefix="lm_cool_"))
os.environ["APPDATA"] = tmp
from same import Same  # noqa: E402
from lmonitor import backend as K  # noqa: E402
from lmonitor.engine import coolingtest as T  # noqa: E402
from lmonitor.engine.coolingmarks import CoolingMarks  # noqa: E402
from lmonitor.engine.coolingsmart import CoolingSmart, Precheck  # noqa: E402
from lmonitor.engine.coolingview import CoolingView  # noqa: E402

r = random.Random(11)
J = lambda x: json.loads(json.dumps(x))


class Fake:
    ease, on = 1.0, False
    running = property(lambda s: s.on)

    def start(self, limit):
        self.on = True

    def stop(self):
        self.on = False


def world(kind):
    """How this made-up PC behaves -> f(second, ease, under load) = (snap, fans, heat)."""
    top = {"c": r.choice([70, 82, 89, 93, 97, 103]), "g": r.choice([62, 74, 84, 88, 93])}
    jump, drop, step, gone = r.choice([0, .3, 2]), r.choice([0, 0, .1, .3]), r.choice([None, None, 90, 160]), r.choice([None] * 6 + [70])
    fan, gap, shaky, st = r.choice(["both", "one", "zero", None]), r.choice([8, 24]), r.random() < .2, [30.0 + r.random() * 20, 35.0 + r.random() * 10]
    dg = r.choice([-6, 5, -4])

    def f(s, ease, busy):
        out = []
        for i, k in enumerate("cg"):
            on = busy and kind in (("cpu", "gpu")[i], "both")
            goal = (top[k] + (dg if step and s > step else 0) if on else 40) if k == "g" or not on else 40 + (top[k] + (dg if step and s > step else 0) - 40) * (.45 + .55 * ease)
            st[i] += (goal - st[i]) * .04
            out.append(st[i] + r.uniform(-jump, jump))
        c, g = out
        n = lambda v, p=.02: None if r.random() < p else v
        load = lambda k: busy and kind in (k, "both")
        w = 1 + (r.uniform(-.2, .2) if shaky else r.uniform(-.01, .01))
        snap = {"c_temp": None if gone and s > gone else n(round(c, 1)), "c_clk": n(round((4200 if load("cpu") else 1500) * (1 - (drop if s > 60 else 0)) * (.5 + ease / 2), 0)), "c_pow": n(round((95 if load("cpu") else 9) * (.4 + .6 * ease), 1)), "c_use": n(r.choice([100, 98.4])),
                "g_temp": n(round(g)), "g_clk": n(round((2200 if load("gpu") else 300) * (1 - (drop if s > 80 else 0)))), "g_pow": n(round((95 if load("gpu") else 8) * w, 1)), "g_use": n(99 if load("gpu") else 3), "g_hot": n(round(g + gap, 1))}
        rpm = int(2000 + 40 * (max(c, g) - 40)) if fan != "zero" else 0
        fans = [("CPU fan", rpm), ("GPU fan", rpm + 200)] if fan in ("both", "zero") else [("Fan #1", rpm)] if fan else []
        return snap, fans, r.choice([None, False, g > 87])
    return f


def rows(kind, secs):
    f, out, ease = world(kind), [], .1
    for s in range(1, secs):
        snap, fans, heat = f(s, ease, True)
        ease = min(1.0, ease + .03) if (snap["c_temp"] or 0) < 90 else max(.05, ease - .05)
        a, b, c = T.CoolingTest._fans([(n, float(x)) for n, x in fans])
        out.append([s + .1, snap["c_temp"], snap["c_clk"], snap["c_pow"], snap["c_use"], snap["g_temp"], a, heat, snap["g_clk"], snap["g_pow"], snap["g_use"], snap["g_hot"], 1.0 if kind == "gpu" else round(ease, 3), b, c])
    return out


def main():
    q = Same()
    q.add("code", 0, T.FmaKernel.code().hex())
    T.time.time = lambda: 5
    for i in range(240):
        kind = r.choice(["cpu", "gpu", "both"])
        rw = rows(kind, r.choice([2, 15, 28, 120, 200, 320]))
        steady, done, lim, why, full = r.choice([None, 60.1, 90.1]), r.random() < .5, r.choice([{}, {"cpu": 100, "gpu": 87}]), r.choice(["", "", "cpu_hot", "gpu_hot", "spot_hot", "no_sensor", "gpu_idle", "user", "error"]), r.random() < .5
        f = CoolingView.facts(rw, kind, steady, done, lim)
        q.add("facts", [rw, kind, steady, done, lim, why, full], [f, CoolingView.tabs(f), CoolingSmart.limits(rw, kind), CoolingSmart.fans(rw), T.CoolingTest.summarize("x", rw, why, kind, full), CoolingSmart.plateau(rw, [1, 5])])
        at = float(r.randrange(10, 190))
        e = CoolingMarks.effect(rw, at, rw[-1][0], kind)
        q.add("effect", [rw, at, rw[-1][0], kind], [e, CoolingMarks.text({"effect": e}, True), CoolingMarks.text({"effect": e}), CoolingMarks.look(rw, kind)])
    import time as real
    # whole tests, second by second, through both programs
    path = [os.path.join(tmp, x) for x in ("py.json", "cpp.json")]
    cpu, gpu, clock = Fake(), Fake(), [1000.0, 1.7e9]
    ct = T.CoolingTest(path[0], cpu, gpu)
    T.time.time, mono = lambda: clock[1], real.monotonic
    T.time.monotonic = lambda: clock[0]
    b = K.Backend.__new__(K.Backend)
    b.__dict__.update(_cooling_test=ct, telemetry=NS(snap={"c_temp": 50, "g_temp": None}), settings=NS(data={"cool_remind": True}), _layout={})
    b.fan_full, b.has_battery = lambda: 6000.0, lambda: True
    b._cpu_name = b._gpu_name = lambda: ""
    b.clean_cpu, b.clean_gpu, b.clean_pc, b.SHARE_LINK = lambda x: "CPU", lambda x: "GPU", lambda x: "PC", "L"
    q.add("open", path[1], True)
    page = lambda: q.add("page", b.telemetry.snap, J(dict(b.tools_cooling(), secs=0)))
    pre = Precheck()
    try:
        for n in range(44):
            clock[0], clock[1] = clock[0] + 500, clock[1] + r.choice([1, 9, 40]) * 86400
            for k in range(12):
                clock[0] += 5
                snap = {"c_temp": 40 + r.uniform(0, r.choice([1, 9])), "g_temp": r.choice([None, 39]), "c_use": r.choice([3, 5, 40])}
                pre.feed(snap, clock[0])
                usage = {i: (x, int(clock[0] * 1e7 * c)) for i, x, c in ((4, "me.exe", 3), (9, "Chrome.exe", 1.1), (10, "chrome.exe", .2), (11, "skip.exe", 3), (12, "small.exe", .1))}
                pre.scan({i: v for i, v in usage.items()}, clock[0], 8, {"skip.exe"}, (4,))
                q.add("pre", [snap, clock[0], [[i, a, c] for i, (a, c) in usage.items()]], J(pre.state()))
            kind = ("cpu", "gpu", "both")[n % 3]
            smart, endless = n % 4 != 3, n % 11 == 10
            cond = J(dict(pre.state(), ac=True, plan=r.choice(["Balanced", "Balanced", "Turbo"]))) if n % 13 != 12 else None
            tags = r.choice([[], ["After cleaning"], ["Cooling pad", "none"]])
            name = r.choice(["", "  one ", "2026-01-02 10:11"])
            ok = ct.start(name, kind, clock[0], endless, smart and not endless, cond, tags)
            q.add("start", [clock[0], clock[1], name, kind, endless, smart, cond, tags], [ok, ct.state])
            f, given, want, t0, end = world(kind), [], [], clock[0], r.choice([None, None, 40, 400])
            for s in range(1, 900):
                clock[0] += 1.0 if s != 200 or n != 7 else 45
                snap, fans, heat = f(s, cpu.ease, ct.phase != "cool")
                given.append([clock[0], snap, [[a, float(v)] for a, v in fans], heat])
                ct.tick(snap, [(a, float(v)) for a, v in fans], heat, clock[0])
                want.append([ct.state, ct.phase, cpu.ease, cpu.on, gpu.on, ct.reason])
                if s in (50, 130, 260) or ct.state != "running":
                    q.add("tick", given, J(want))
                    given, want = [], []
                    page()
                    if s == 130 and n % 2:
                        q.add("mark", ["fan", None], ct.mark("fan"))
                        q.add("mark", ["pad " * 20, 100.0], ct.mark("pad " * 20, 100.0))
                if end and s == end and ct.state == "running":
                    if given:
                        q.add("tick", given, J(want))
                        given, want = [], []
                    ct.stop("user")
                    q.add("stop", "user", J([ct.state, ct.result]))
                if ct.state != "running":
                    break
            if given:
                q.add("tick", given, J(want))
            if ct.state == "running":
                ct.stop("user")
                q.add("stop", "user", J([ct.state, ct.result]))
            q.add("all", 0, J(ct.load_all()))
        items = ct.load_all()
        whens = [x["when"] for x in items]
        for x in items:
            q.add("saved", x["when"], J([b.cooling_saved(x["when"]), b._cool_last(), b._cooling_saved(), b.cooling_card(x["when"])]))
        for _ in range(60):
            w = r.sample(whens, r.choice([2, 2, 3, 4]))
            q.add("compare", w, J(b.cooling_compare(*w)))
        for k in ("cpu", "gpu", "both"):
            s = [x["when"] for x in items if x["kind"] == k][:4]
            for j in (2, 3, 4):
                q.add("compare", s[:j], J(b.cooling_compare(*s[:j])))
        for _ in range(500):
            x, y = (dict(r.choice(items)) for _ in "ab")
            for z in (x, y):
                for k in ("cpu_end", "gpu_end", "clk_end", "pow_avg", "gclk_end", "gpow_avg"):
                    if z.get(k) is not None:
                        z[k] = z[k] * r.uniform(.93, 1.07) if r.random() < .6 else r.choice([z[k], None])
                if z.get("cond"):
                    z["cond"] = r.choice([z["cond"], items[-1].get("cond"), None])
            y["when"] = x["when"] + r.choice([0, 3000, 90000, 9e5, 9e6])
            fair, rel = r.random() < .5, CoolingSmart.relative(y, x)
            q.add("two", [x, y, fair], J([CoolingSmart.differs(x, y), CoolingSmart.verdict(x, y, fair), CoolingSmart.against(y, x), rel, CoolingSmart.standing(rel), CoolingSmart.tips(y)]))
        for w in whens[2:6]:
            at = 77.3
            ct.mark_add(w, at, " mine ")
            q.add("markadd", [w, at, " mine "], J(ct.load_all()))
            ct.mark_edit(w, at, "new")
            q.add("markedit", [w, at, "new"], J(ct.load_all()))
            ct.tag(w, "After service")
            q.add("tag", [w, "After service"], J(ct.load_all()))
            ct.mark_edit(w, at)
            q.add("markedit", [w, at, None], J(ct.load_all()))
        ct.delete(whens[3])
        q.add("delete", whens[3], J(ct.load_all()))
        ct.delete(whens[5:9])
        q.add("delete", whens[5:9], J(ct.load_all()))
        page()
        print("saved tests: %d, verdicts: %s" % (len(items), sorted({x["verdict"] for x in items})))
    finally:
        T.time.monotonic = mono
    try:
        return q.run(sys.argv[1], 8)
    finally:
        shutil.rmtree(tmp, True)


if __name__ == "__main__":
    sys.exit(main())
