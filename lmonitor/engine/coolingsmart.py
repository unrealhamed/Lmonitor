"""Lmonitor engine - what the smart cooling test makes of its readings (1.41.1).

Part of lmonitor.engine. No window code, no load and no hardware control here: plain calculations on what
coolingtest.CoolingTest recorded, plus the conditions a test ran under (mains power, Windows' power mode,
busy programs, the idle temperatures before it).

- plateau: the temperatures stopped rising (under 0.5 °C a minute)
- limits: when and how much a part was held back, by heat or by its power limit
- relative: a score against this PC's FIRST test under the same conditions (that one is 100)
- against: the last similar test in words ("4° hotter than 3 months ago")
- tips: what the pattern of this test points to

Texts for the window are pairs [English, Persian]. A number that was not measured takes no part in anything."""
import ctypes
import math
from ctypes import wintypes
from lmonitor.engine.base import Logger


def power_mode():
    """-> {plan, slider, mode}: the power plan's name (laptop makers add their own: "Silent", "Turbo") and Windows'
    power-mode slider ("saver" / "" / "best"; mode: the same with "balanced" by name, "" = not known). Two small Windows calls, no program is started; "" = unknown."""
    out = {"plan": "", "slider": "", "mode": ""}
    try:
        class GUID(ctypes.Structure):
            _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]
        pp = ctypes.WinDLL("powrprof")
        pp.PowerGetActiveScheme.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.POINTER(GUID))]
        pp.PowerReadFriendlyName.argtypes = [ctypes.c_void_p, ctypes.POINTER(GUID), ctypes.c_void_p, ctypes.c_void_p,
                                             ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD)]
        k32 = ctypes.WinDLL("kernel32")
        k32.LocalFree.argtypes = [ctypes.c_void_p]
        k32.LocalFree.restype = ctypes.c_void_p
        g = ctypes.POINTER(GUID)()
        if pp.PowerGetActiveScheme(None, ctypes.byref(g)) == 0 and g:
            buf, n = ctypes.create_unicode_buffer(256), wintypes.DWORD(512)
            if pp.PowerReadFriendlyName(None, g, None, None, buf, ctypes.byref(n)) == 0:
                out["plan"] = buf.value.strip()[:60]
            k32.LocalFree(g)
        ov = GUID()
        if pp.PowerGetEffectiveOverlayScheme(ctypes.byref(ov)) == 0:
            out["slider"] = {0x961CC777: "saver", 0xDED574B5: "best"}.get(ov.a, "")
            out["mode"] = out["slider"] or ("balanced" if ov.a == 0 else "")
    except Exception:
        Logger.error("cooling test power mode")
    return out


class Precheck:
    """The PC before a test, watched while the Cooling test page is open: is it ready for a fair one?
    feed() with every reading, apps() with the busy programs, state() for the page and the saved conditions."""
    WINDOW = 60                 # s of idle temperatures looked at
    NEED = 6                    # readings before "stable" can be said
    STEADY = 3.0                # °C between the average of the older and the newer half
    IDLE_USE = 15.0             # % processor use: more is not idle
    APP_CPU = 5.0               # % of the whole processor: a program that would disturb the test

    def __init__(self):
        self.rows = []          # [t, c_temp, g_temp, c_use]
        self.busy = []          # [{name, cpu}]
        self.mode = {"plan": "", "slider": ""}
        self.ac = None          # True: mains power, False: on battery, None: unknown
        self._snap, self._t = None, 0.0
        self.version = 0

    def feed(self, snap, now):
        if self.rows and now - self.rows[-1][0] > 10:          # the page was closed for a while: start over
            self.rows = []
        self.rows.append([now, snap.get("c_temp"), snap.get("g_temp"), snap.get("c_use")])
        self.rows = [r for r in self.rows if now - r[0] <= self.WINDOW]
        self.version += 1

    def scan(self, usage, now, ncpu, skip=(), me=()):
        """usage: {pid: (name, cpu time in 100 ns, ...)} (process_usage); compared with the last one."""
        prev, dt = self._snap, now - self._t
        self._snap, self._t = usage, now
        if not prev or not 0.5 <= dt <= 60:
            return
        per = {}
        for pid, row in usage.items():
            name, old = (row[0] or "").lower(), prev.get(pid)
            if pid in me or not name or name in skip or old is None or (old[0] or "").lower() != name:
                continue
            per[name] = per.get(name, 0.0) + max(0.0, (row[1] - old[1]) / 1e7 / dt * 100.0 / max(1, ncpu))
        self.busy = [{"name": n, "cpu": round(c, 1)} for n, c in sorted(per.items(), key=lambda x: -x[1]) if c >= self.APP_CPU][:4]

    def idle(self):
        """-> {c, g, use, stable}: the idle temperatures (last readings) and whether they stand still."""
        avg = lambda v: sum(v) / len(v) if v else None
        col = lambda i, rows: [r[i] for r in rows if r[i] is not None]
        rows, half = self.rows, len(self.rows) // 2
        use = avg(col(3, rows))
        stable = None
        if len(rows) >= self.NEED:
            stable = use is None or use < self.IDLE_USE
            for i in (1, 2):
                a, b = avg(col(i, rows[:half])), avg(col(i, rows[half:]))
                if a is not None and b is not None and abs(b - a) > self.STEADY:
                    stable = False
        last = rows[-10:]
        r1 = lambda v: None if v is None else round(v, 1)
        return {"c": r1(avg(col(1, last))), "g": r1(avg(col(2, last))), "use": r1(use), "stable": stable,
                "done": round(min(1.0, len(rows) / self.NEED), 2)}        # how far the watching is

    def state(self):
        return {"ac": self.ac, "plan": self.mode.get("plan", ""), "slider": self.mode.get("slider", ""),
                "apps": [dict(a) for a in self.busy], "idle": self.idle()}


class CoolingSmart:
    MIN, MAX = 150, 600         # s under load: shorter than MIN never ends by itself (the first seconds are a power boost)
    HOLD = 60                   # s the temperature must stand still
    SLOPE = 0.5                 # °C a minute
    COOL = 120                  # s of cooling down afterwards
    HOT_C, HOT_G = 88, 83       # °C: from here a falling clock is called heat (the makers' limits are 90-100 / 83-87)
    FULL = 0.95                 # of the processor's full load: under it the test gave it less, to hold its temperature
    HELD = 0.05                 # a clock 5 % under its start is held back
    REMIND = 90 * 86400         # s: the optional reminder
    SAME_TEMP, SAME_PCT = 2.0, 3.0      # up to 2 °C / under 3 % = about the same: the rule of the Sessions comparison
    TAGS = ("Before cleaning", "After cleaning", "After service", "New thermal paste", "Cooling pad")

    # ---- while it runs
    @staticmethod
    def slope(rows, i, secs, span):
        """°C a minute of column i over the last `span` seconds (least squares); None without enough readings."""
        v = [(r[0], r[i]) for r in rows if r[0] >= secs - span and r[i] is not None]
        if len(v) < 8 or v[-1][0] - v[0][0] < span * 0.8:
            return None
        mt, mv = sum(x for x, _ in v) / len(v), sum(y for _, y in v) / len(v)
        d = sum((x - mt) ** 2 for x, _ in v)
        return sum((x - mt) * (y - mv) for x, y in v) / d * 60 if d else None

    @classmethod
    def noise(cls, rows, i, secs, span):
        """How far the slope over `span` seconds can be off only because the readings jump up and down (2 standard errors)."""
        b = cls.slope(rows, i, secs, span)
        v = [(r[0], r[i]) for r in rows if r[0] >= secs - span and r[i] is not None]
        if b is None:
            return 0.0
        mt, mv = sum(x for x, _ in v) / len(v), sum(y for _, y in v) / len(v)
        d = sum((x - mt) ** 2 for x, _ in v)
        e = sum((y - mv - b / 60 * (x - mt)) ** 2 for x, y in v)
        return 2 * 60 * math.sqrt(e / (len(v) - 2) / d) if d else 0.0

    @classmethod
    def plateau(cls, rows, cols):
        """The temperature stood still for the last minute. A sensor that jumps by a few degrees from second to second
        (measured on an RTX 4070 laptop: 72-76 while level) hides a slope that small in one minute: then the last two
        minutes have to be level as well."""
        secs = rows[-1][0] if rows else 0
        def level(i):
            a = cls.slope(rows, i, secs, cls.HOLD)
            if a is None:
                return True                     # no reading: the other part decides (flat() wants at least one)
            if abs(a) < cls.SLOPE:
                # ... in both halves of that minute: a fall that turns into a rise is level only on average
                half = [[r for r in rows if r[0] <= secs - x] for x in (0, 30)]
                return all(abs(cls.slope(h, i, h[-1][0], 30) or 0) < 3 * cls.SLOPE + cls.noise(h, i, h[-1][0], 30) for h in half if h)
            two = cls.slope(rows, i, secs, 2 * cls.HOLD)
            return abs(a) < cls.SLOPE + cls.noise(rows, i, secs, cls.HOLD) and two is not None and abs(two) < cls.SLOPE
        return any(cls.slope(rows, i, secs, cls.HOLD) is not None for i in cols) and all(level(i) for i in cols)

    # ---- the result
    @staticmethod
    def gap(a, b):
        """b - a in whole degrees, as the two numbers stand on the page: 67 and 72 are 5 apart, also when they were 67.4 and 71.8."""
        return round(b) - round(a)

    @staticmethod
    def _avg(v):
        v = [x for x in v if x is not None]
        return sum(v) / len(v) if v else None

    @classmethod
    def recovery(cls, rows, cool, idle, i):
        """How much of the heat above idle was gone after the cool-down: {from, to, pct (None without an idle
        temperature or with little heat to lose)}; None when it was not measured to its end."""
        if not cool or cool[-1][0] - rows[-1][0] < cls.COOL - 10:
            return None
        end = cls._avg([r[i] for r in rows if r[0] >= rows[-1][0] - 15])
        after = cls._avg([r[i] for r in cool if r[0] >= cool[-1][0] - 10])
        if end is None or after is None:
            return None
        pct = None if idle is None or end - idle < 8 else round(max(0.0, min(100.0, (end - after) / (end - idle) * 100)))
        return {"from": round(end, 1), "to": round(after, 1), "pct": pct}

    @classmethod
    def fans(cls, rows):
        """{state: ok / zero / unknown, idle, end, secs (until 90 % of the way up)}. zero: the PC lists its fans but
        they read 0 the whole time - with a full load that says nothing about the fans themselves."""
        v = [(r[0], r[6]) for r in rows if r[6] is not None]
        if not v:
            return {"state": "unknown", "idle": None, "end": None, "secs": None}
        if max(x for _, x in v) <= 0:
            return {"state": "zero", "idle": 0, "end": 0, "secs": None}
        first = cls._avg([x for s, x in v if s <= 5])
        end = cls._avg([x for s, x in v if s >= v[-1][0] - 60])
        up = None
        if first is not None and end - first >= 200:
            up = next((round(s) for s, x in v if x >= first + 0.9 * (end - first)), None)
        return {"state": "ok", "idle": None if first is None else round(first), "end": round(end), "secs": up}

    @classmethod
    def held(cls, rows):
        """Did the processor get less than its full load at the end, because it would have got too hot (CoolingTest._ease)?"""
        e = cls._avg([r[12] for r in rows if len(r) > 12 and r[0] >= rows[-1][0] - 60])
        return e is not None and e < cls.FULL

    @classmethod
    def limits(cls, rows, kind):
        """When a loaded part's clock was held back: [{part, cause (heat / power), at, secs, share, drop, watts, temp}],
        the longest first. heat: the graphics driver said so, or the part was at its heat range while its clock was
        5 %+ down; power: the same while it was cool enough. Not said for a few seconds or without clocks."""
        out, secs = [], rows[-1][0] if rows else 0
        for part, ti, ci, pi, hot in (("cpu", 1, 2, 3, cls.HOT_C), ("gpu", 5, 8, 9, cls.HOT_G)):
            if kind not in (part, "both"):
                continue
            if part == "cpu" and cls.held(rows):        # its clock says nothing then; the watts it could hold do
                low = [r for r in rows if len(r) > 12 and r[12] < cls.FULL]
                w = cls._avg([r[pi] for r in rows if r[0] >= secs - 60])
                out.append({"part": part, "cause": "held", "at": round(low[0][0]), "secs": round(secs - low[0][0]),
                            "drop": 0, "watts": None if w is None else round(w), "temp": round(max([r[ti] for r in rows if r[ti] is not None], default=0))})
                continue
            at = next((r[0] + 1 for r in reversed(rows) if len(r) > 12 and r[12] < cls.FULL), 0) if part == "cpu" else 0
            ref = cls._avg([r[ci] for r in rows if at + 5 <= r[0] < at + 25])
            if not ref:
                continue
            seen = {}
            for a, b in zip(rows, rows[1:] + [None]):
                if a[0] < at + 10 or not a[ci] or a[ti] is None or a[ci] > ref * (1 - cls.HELD):
                    continue
                cause = "heat" if a[ti] >= hot or (part == "gpu" and a[7]) else "power"
                e = seen.setdefault(cause, {"at": a[0], "secs": 0.0, "clk": [], "w": [], "t": []})
                e["secs"] += min(5.0, (b[0] - a[0]) if b else 1.0)
                e["clk"].append(a[ci]); e["w"].append(a[pi]); e["t"].append(a[ti])
            # its power went up and down to the end: gaps in the work, not a limit it was held at (user's test, 2026-12-31: "74 W" beside 94 W)
            shaky = part == "gpu" and (cls.spread([r[pi] for r in rows if r[0] >= secs - 60]) or 0) > cls.UNEVEN_G
            for cause, e in seen.items():
                if e["secs"] < 10 or e["secs"] < secs * 0.05 or (cause == "power" and shaky):
                    continue
                w = cls._avg(e["w"])
                out.append({"part": part, "cause": cause, "at": round(e["at"]), "secs": round(e["secs"]),
                            "drop": round((1 - cls._avg(e["clk"]) / ref) * 100), "watts": None if w is None else round(w),
                            "temp": round(max(e["t"]))})
        return sorted(out, key=lambda x: -x["secs"])

    UNEVEN_G = 0.06             # the graphics card's power against its average; an undisturbed test has 0.02

    @classmethod
    def spread(cls, watts):
        """How far the power went up and down against its average (0.02 = 2 %), None with too few readings."""
        w = [x for x in watts if x is not None]
        mid = cls._avg(w)
        return (sum((x - mid) ** 2 for x in w) / len(w)) ** 0.5 / mid if mid and len(w) >= 15 else None

    @classmethod
    def uneven(cls, tests):
        """[the pair of texts] when the graphics card's power went up and down in some of these tests, else []."""
        if not any(((((x.get("chart") or {}).get("parts") or {}).get("gpu") or {}).get("spread") or 0) > cls.UNEVEN_G for x in tests):
            return []
        return [["The graphics card's power use went up and down in at least one of them, so this comparison is less exact.",
                 "مصرف برق کارت گرافیک دست‌کم در یکی از آن‌ها بالا و پایین شد؛ پس این مقایسه کمتر دقیق است."]]

    PARTS = {"cpu": ("The processor", "پردازنده"), "gpu": ("The graphics card", "کارت گرافیک")}

    @staticmethod
    def mmss(s):
        return "%d:%02d" % (s // 60, s % 60)

    @classmethod
    def limit_text(cls, x):
        en, fa = cls.PARTS[x["part"]]
        if x["cause"] == "held":
            w = x["watts"]
            return ["%s would go over 90 °C at full work. So the test gave it only as much work as the cooling can carry%s." % (en, ": about %d W" % w if w else ""),
                    "%s با کار کامل از 90 درجه بالاتر می‌رود. پس آزمون فقط همان‌قدر کار داد که خنک‌کننده جواب می‌دهد%s." % (fa, ": حدود %d W" % w if w else "")]
        t = cls.mmss(x["at"])
        if x["cause"] == "heat":
            return ["%s got hot and slowed itself down: %d%% slower from minute %s on. It reached %d °C." % (en, x["drop"], t, x["temp"]),
                    "%s از گرما کند شد: از دقیقه‌ی %s به بعد %d%% کندتر. دمایش به %d درجه رسید." % (fa, t, x["drop"], x["temp"])]
        w = x["watts"]
        return ["%s got %d%% slower from minute %s on, but not because of heat. It may not use more power than this%s." % (en, x["drop"], t, " (about %d W)" % w if w else ""),
                "%s از دقیقه‌ی %s به بعد %d%% کندتر شد، ولی نه از گرما. بیشتر از این اجازه‌ی مصرف برق ندارد%s." % (fa, t, x["drop"], " (حدود %d W)" % w if w else "")]

    # ---- like with like
    PLAN_FA = {"Balanced": "متعادل", "High performance": "پرقدرت", "Power saver": "کم‌مصرف", "Silent": "بی‌صدا", "Turbo": "توربو", "Performance": "عادی"}

    GPU_LOAD = 2                # the graphics card load of a test ("gload"; 1 or none: before it was even, 1.43.0)

    @staticmethod
    def same_load(a, b):
        """The graphics card worked alike in both tests (processor tests: always True)."""
        return "cpu" in (a.get("kind") or "cpu", b.get("kind") or "cpu") or (a.get("gload") or 1) == (b.get("gload") or 1)

    @staticmethod
    def differs(a, b):
        """What was different between two tests, as pairs of texts; [] = a fair comparison."""
        out = []
        if a.get("kind", "cpu") != b.get("kind", "cpu"):
            if "both" in (a.get("kind"), b.get("kind")):
                one = b if a.get("kind") == "both" else a
                n = ("graphics card", "کارت گرافیک") if one.get("kind") == "gpu" else ("processor", "پردازنده")
                out.append(["One test ran only the %s, the other ran the processor and the graphics card together. Both together make more heat, so this result may not be right." % n[0],
                            "یک آزمون فقط %s را سنجید و دیگری پردازنده و کارت گرافیک را با هم. هر دو با هم گرمای بیشتری می‌سازند؛ پس ممکن است این نتیجه درست نباشد." % n[1]])
            else:
                out.append(["One test ran the processor, the other the graphics card. They cannot be compared.",
                            "یک آزمون پردازنده را سنجید و دیگری کارت گرافیک را. این دو قابل مقایسه نیستند."])
        if not CoolingSmart.same_load(a, b):
            out.append(["The graphics card test has become more even since the older one, and the card works harder in it. So a higher temperature is normal.",
                        "آزمون کارت گرافیک از آن زمان یکنواخت‌تر شده و کارت در آن بیشتر کار می‌کند؛ پس دمای بالاتر طبیعی است."])
        if bool(a.get("endless")) != bool(b.get("endless")) or bool(a.get("smart")) != bool(b.get("smart")):
            out.append(["They ended in different ways (by themselves, after five minutes, or by hand).",
                        "یک جور تمام نشدند (خودکار، بعد از 5 دقیقه، یا با دست)."])
        from lmonitor.engine.coolingmarks import CoolingMarks          # (it builds on this module)
        if CoolingMarks.changed(a) or CoolingMarks.changed(b):
            out.append(["The cooling was changed in the middle of one of them (see its marks).", "وسط یکی از آن‌ها چیزی در خنک‌کنندگی عوض شد (علامت‌هایش را ببین)."])
        ca, cb = a.get("cond"), b.get("cond")
        if not ca or not cb:
            if ca or cb or not (a.get("smart") or b.get("smart")):
                out.append(["An older test did not save if the charger was in or what else was open.", "در آزمون قدیمی‌تر ذخیره نشده که شارژر وصل بود یا برنامه‌ی دیگری باز بود."])
            return out
        if None not in (ca.get("ac"), cb.get("ac")) and ca["ac"] != cb["ac"]:        # (unknown is not "on the battery")
            out.append(["One ran with the charger, the other on the battery.", "یکی با شارژر بود و دیگری با باتری."])
        if (ca.get("plan"), ca.get("slider")) != (cb.get("plan"), cb.get("slider")):
            def n(c, fa):
                plan = c.get("plan") or ("Unknown" if not fa else "نامشخص")
                s = {"best": ("best performance", "بیشترین قدرت"), "saver": ("power saver", "کم‌مصرف")}.get(c.get("slider"))
                return (CoolingSmart.PLAN_FA.get(plan, plan) if fa else plan) + (" · " + s[fa] if s else "")
            out.append(["Different power modes: %s and %s." % (n(ca, 0), n(cb, 0)), "حالت برق فرق داشت: %s و %s." % (n(ca, 1), n(cb, 1))])
        if bool(ca.get("apps")) != bool(cb.get("apps")):
            out.append(["Other programs were busy during one of them.", "موقع یکی از آن‌ها برنامه‌های دیگری هم مشغول بودند."])
        return out

    @classmethod
    def similar(cls, a, b):
        return bool(a.get("cond") and b.get("cond")) and not cls.differs(a, b)

    @staticmethod
    def main(r):
        """The loaded part the test is judged by: (its last-minute temperature, idle, name)."""
        idle = (r.get("cond") or {}).get("idle") or {}
        c, g = (r.get("cpu_end"), idle.get("c"), "cpu"), (r.get("gpu_end"), idle.get("g"), "gpu")
        if r.get("kind") == "gpu":
            return g
        if r.get("kind") == "both" and c[0] is None:
            return g
        return c

    # ---- the score
    @classmethod
    def relative(cls, r, base):
        """The score against `base`, this PC's first test under the same conditions (it is 100; better cooling goes
        over 100): {score, base_when, first, parts: [{k, points, text}]}. Four things count, each only when both
        tests measured it: the temperature in the last minute (2 points a degree, at most 40), the speed and power it
        kept (1 a percent, at most 25), the fans (at most 15) and the cooling down (1 for 2 %, at most 20)."""
        if base is None or base.get("when") == r.get("when"):
            return {"score": 100, "first": True, "kind": r.get("kind") or "cpu", "base_when": r.get("when"), "parts": []}
        clamp = lambda v, m: int(round(max(-m, min(m, v))))
        parts = []

        def add(k, points, en, fa):
            parts.append({"k": k, "points": points, "text": [en, fa]})
        diffs = [(r[k] - base[k], cls.gap(base[k], r[k])) for k, n in (("cpu_end", "cpu"), ("gpu_end", "gpu"))
                 if r.get("kind") in (n, "both") and r.get(k) is not None and base.get(k) is not None]
        dt, shown = max(diffs) if diffs else (None, None)
        if dt is not None:
            n = 0 if abs(dt) <= cls.SAME_TEMP else abs(shown)             # within the noise: no points
            add("temp", clamp(-2 * dt, 40) if n else 0, "%d° %s when fully busy" % (n, "hotter" if dt > 0 else "cooler") if n else "About as warm when fully busy",
                "%d درجه %s موقع کار سنگین" % (n, "داغ‌تر" if dt > 0 else "خنک‌تر") if n else "موقع کار سنگین تقریباً همان دما")
        keep = []
        for k, n in (("clk_end", "cpu"), ("pow_avg", "cpu"), ("gclk_end", "gpu"), ("gpow_avg", "gpu")):
            if r.get("kind") in (n, "both") and r.get(k) and base.get(k) and not (k == "clk_end" and (r.get("held") or base.get("held"))):
                keep.append((r[k] / base[k] - 1) * 100)
        if (r.get("held") or base.get("held")) and r.get("pow_avg") and base.get("pow_avg"):
            keep = [(r["pow_avg"] / base["pow_avg"] - 1) * 100]         # held at one temperature: the watts ARE what the cooling is worth
        if keep:
            d = sum(keep) / len(keep)
            n = 0 if abs(d) < cls.SAME_PCT else abs(round(d))
            add("keep", clamp(d, 25) if n else 0, "%d%% %s clock and power kept" % (n, "more" if d > 0 else "less") if n else "About the same clock and power kept",
                "%d%% کلاک و مصرف برق %s" % (n, "بیشتر" if d > 0 else "کمتر") if n else "تقریباً همان کلاک و مصرف برق")
            if n and (r.get("held") or base.get("held")):
                parts[-1]["text"] = ["%d%% %s power at the same temperature" % (n, "more" if d > 0 else "less"), "%d%% برق %s در همان دما" % (n, "بیشتر" if d > 0 else "کمتر")]
        fa_, fb = r.get("fan") or {}, base.get("fan") or {}
        if fa_.get("state") == "ok" and fb.get("state") == "ok" and fa_.get("end") and fb.get("end"):
            d = (fa_["end"] / fb["end"] - 1) * 100
            n = abs(round(d))
            # slower fans on a hotter PC: they do not answer the heat; faster ones at the same heat: they work harder for it
            pts = clamp(d / 2, 15) if d < -8 and (dt or 0) >= 2 else clamp(-d / 4, 15) if d > 8 and (dt or 0) > -2 else 0
            add("fan", pts, "Fans %d%% %s" % (n, "faster" if d > 0 else "slower") if n else "Fans as fast", "فن‌ها %d%% %s" % (n, "تندتر" if d > 0 else "کندتر") if n else "سرعت فن همان است")
        ra, rb = (r.get("recovery") or {}).get("pct"), (base.get("recovery") or {}).get("pct")
        if ra is not None and rb is not None:
            d = ra - rb
            add("cool", clamp(d / 2, 20), "Cooled down by %d%% in 2 minutes (before: %d%%)" % (ra, rb), "در 2 دقیقه %d%% خنک شد (قبلاً %d%%)" % (ra, rb))
        return {"score": max(0, 100 + sum(p["points"] for p in parts)), "first": False, "kind": r.get("kind") or "cpu", "start": cls.start(r, base), "base_when": base.get("when"), "parts": parts}

    @classmethod
    def standing(cls, rel):
        """A score against the baseline in plain words: {tone: good / warn / same / base, text: [en, fa], short: [en, fa],
        n}. The rule of verdict(): when the heat and the kept speed are within the noise, or the score is under 3 % away,
        it is the same as the baseline. n: the points it is away. They add up different things (degrees, power, cooling
        down), so they are never shown as a percent (1.44.0: "21% better" beside "about as cool")."""
        if not rel:
            return None
        if rel.get("changed"):
            return {"tone": "base", "n": 0, "changed": True, "text": ["Something was changed during this test", "وسط این آزمون چیزی عوض شد"], "short": ["Changed on the way", "تغییر وسط آزمون"]}
        en, fa = cls.FIRST.get(rel.get("kind"), cls.FIRST[None])       # which first test: one of the same kind, said so
        if rel.get("first") and rel.get("renewed"):
            return {"tone": "base", "n": 0, "text": ["This test is more accurate now. Later ones compare to it", "این آزمون دقیق‌تر شده؛ بعدی‌ها با همین مقایسه می‌شوند"], "short": ["New start", "شروع تازه"]}
        if rel.get("first"):
            return {"tone": "base", "n": 0, "text": ["Your first %s. Later ones are compared with it" % en, "اولین آزمون%s؛ بعدی‌ها با این مقایسه می‌شوند" % fa], "short": ["First test", "اولین آزمون"]}
        d = rel["score"] - 100
        main = [p["points"] for p in rel.get("parts") or [] if p.get("k") in ("temp", "keep")]
        if abs(d) < cls.SAME_PCT or (main and not any(main)):
            return {"tone": "same", "n": 0, "text": ["Same as your first %s" % en, "مثل اولین آزمون%s" % fa], "short": ["Same", "یکسان"]}
        n = abs(d)
        if rel.get("start") == (1 if d < 0 else -1):                    # not the cooling: no "worse" and no "better"
            return {"tone": "same", "n": 0, "text": ["Not a fair comparison: the PC started warmer", "مقایسه‌ی منصفانه‌ای نیست: کامپیوتر از اول گرم‌تر بود"] if d < 0 else
                    ["Not a fair comparison: the PC started cooler", "مقایسه‌ی منصفانه‌ای نیست: کامپیوتر از اول خنک‌تر بود"],
                    "short": ["Started warmer", "شروع گرم‌تر"] if d < 0 else ["Started cooler", "شروع خنک‌تر"]}
        if d > 0:
            return {"tone": "good", "n": n, "text": ["Better than your first %s" % en, "بهتر از اولین آزمون%s" % fa], "short": ["Better", "بهتر"]}
        return {"tone": "warn", "n": n, "text": ["Worse than your first %s" % en, "بدتر از اولین آزمون%s" % fa], "short": ["Worse", "بدتر"]}

    FIRST = {None: ("test", "ت"), "cpu": ("processor test", " پردازنده"), "gpu": ("graphics card test", " کارت گرافیک"), "both": ("test of both parts", " «هر دو»")}

    @classmethod
    def start(cls, r, base):
        """Does the temperature before the test explain the difference? 1: it started warmer and got hotter, -1: it started
        cooler and stayed cooler, 0: no (or not known). A room or a game just before is not the cooling."""
        for k, i in (("gpu_end", "g"), ("cpu_end", "c")):
            if (k == "gpu_end") == ((r.get("kind") or "cpu") == "cpu") or (k == "cpu_end" and r.get("kind") == "gpu"):
                continue                                                # not under load
            a, b = (((x.get("cond") or {}).get("idle") or {}).get(i) for x in (r, base))
            if None in (a, b, r.get(k), base.get(k)):
                continue
            d, warm = r[k] - base[k], a - b
            if abs(warm) >= 3 and d * warm > 0 and abs(warm) >= 0.6 * abs(d):
                return 1 if warm > 0 else -1
        return 0

    @classmethod
    def verdict(cls, a, b, fair=True):
        """Two tests in one plain sentence, b (the newer one) against a: {tone: good / warn / same, text: [en, fa]}, None
        without a temperature in both. The same rule as Sessions: up to 2 °C / under 3 % is about the same."""
        dt = [(b[k] - a[k], cls.gap(a[k], b[k])) for k in ("cpu_end", "gpu_end") if a.get(k) is not None and b.get(k) is not None]
        if not dt:
            return None
        t, shown = max(dt, key=lambda x: abs(x[0]))
        keep = [(b[k] / a[k] - 1) * 100 for k in ("pow_avg" if a.get("held") or b.get("held") else "clk_end", "gclk_end") if a.get(k) and b.get(k)]
        k = sum(keep) / len(keep) if keep else 0.0
        warm, cool = t > cls.SAME_TEMP, t < -cls.SAME_TEMP
        fast, slow = k >= cls.SAME_PCT, k <= -cls.SAME_PCT
        n, m = abs(shown), abs(round(k))
        held = a.get("kind") != "gpu" and bool(a.get("held") or b.get("held"))         # then k is power, not speed (1.44.0)
        if not fair:
            how = ("about as warm", "تقریباً به همان گرمی") if not (warm or cool) else \
                ("%d° %s" % (n, "hotter" if warm else "cooler"), "%d درجه %s" % (n, "داغ‌تر" if warm else "خنک‌تر"))
            return {"tone": "same", "text": ["The newer test was %s, but the two tests were not done the same way. So it says little about the cooling." % how[0],
                                             "آزمون تازه‌تر %s بود، ولی این دو آزمون در شرایط یکسان نبودند. پس چیز زیادی درباره‌ی خنک‌کننده نمی‌گوید." % how[1]]}
        started = cls.start(b, a)
        if started and (warm or cool) and (started > 0) == warm:
            return {"tone": "same", "text": ["The newer test was %d° %s, but the PC was already %s at the start. So it says little about the cooling." % ((n, "hotter", "warmer") if warm else (n, "cooler", "cooler")),
                                             "آزمون تازه‌تر %d درجه %s بود، ولی کامپیوتر از اول هم %s بود. پس چیز زیادی درباره‌ی خنک‌کننده نمی‌گوید." % ((n, "داغ‌تر", "گرم‌تر") if warm else (n, "خنک‌تر", "خنک‌تر"))]}
        if held and (fast or slow) and not (warm if fast else cool):
            return {"tone": "good" if fast else "warn", "text": ["The cooling got %s: the newer test carried %d%% %s power at %s temperature." % (*(("better", m, "more") if fast else ("weaker", m, "less")), "a lower" if cool else "a higher" if warm else "the same"),
                                                                 "خنک‌کننده %s شده: آزمون تازه‌تر در %s %d%% برق %s را جواب داد." % ("بهتر" if fast else "ضعیف‌تر", "دمای پایین‌تر" if cool else "دمای بالاتر" if warm else "همان دما", m, "بیشتر" if fast else "کمتر")]}
        if warm and fast:
            return {"tone": "same", "text": ["%d° hotter, but also %d%% faster. More work makes more heat, so this is normal." % (n, m),
                                             "%d درجه داغ‌تر، ولی %d%% هم سریع‌تر. کار بیشتر گرمای بیشتری می‌سازد؛ پس عادی است." % (n, m)]}
        if cool and slow:
            return {"tone": "same", "text": ["%d° cooler, but also %d%% slower. Less work makes less heat, so this is normal." % (n, m),
                                             "%d درجه خنک‌تر، ولی %d%% هم کندتر. کار کمتر گرمای کمتری می‌سازد؛ پس عادی است." % (n, m)]}
        if warm or slow:
            en = " and ".join(x for x in ("%d° hotter" % n if warm else "", "%d%% slower" % m if slow else "") if x)
            fa = " و ".join(x for x in ("%d درجه داغ‌تر" % n if warm else "", "%d%% کندتر" % m if slow else "") if x)
            return {"tone": "warn", "text": ["The cooling got weaker: the newer test was %s." % en, "خنک‌کننده ضعیف‌تر شده: آزمون تازه‌تر %s بود." % fa]}
        if cool or fast:
            en = " and ".join(x for x in ("%d° cooler" % n if cool else "", "%d%% faster" % m if fast else "") if x)
            fa = " و ".join(x for x in ("%d درجه خنک‌تر" % n if cool else "", "%d%% سریع‌تر" % m if fast else "") if x)
            return {"tone": "good", "text": ["The cooling got better: the newer test was %s." % en, "خنک‌کننده بهتر شده: آزمون تازه‌تر %s بود." % fa]}
        return {"tone": "same", "text": ["About the same. Such a small difference is normal between two tests.",
                                         "تقریباً یکسان. این تفاوت کم بین دو آزمون عادی است."]}

    # ---- against the last similar test
    @staticmethod
    def ago(secs):
        d = secs / 86400
        for n, en, fa in ((365, "year", "سال"), (30, "month", "ماه"), (7, "week", "هفته"), (1, "day", "روز")):
            if d >= n:
                v = int(d // n)
                return ["%d %s%s ago" % (v, en, "" if v == 1 else "s"), "%d %s پیش" % (v, fa)]
        return ["earlier today", "کمی پیش"]

    @classmethod
    def differs_many(cls, tests):
        """What was different between three or four tests: each text once, with the names ({0}...) of the tests it is about."""
        who, text = {}, {}
        for i, x in enumerate(tests[1:], 1):
            for t in cls.differs(tests[0], x):
                who.setdefault(t[0], []).append(i)
                text[t[0]] = t
        every = len(tests) - 1
        return [t if len(who[k]) == every else [", ".join("{%d}" % i for i in who[k]) + ": " + t[0], "، ".join("{%d}" % i for i in who[k]) + ": " + t[1]] for k, t in text.items()]

    @classmethod
    def best(cls, tests, fair=True):
        """Three or four tests of one kind in one plain sentence: which one cooled best. {tone, text, best (its place or None)}; None without numbers."""
        kind = tests[0].get("kind") or "cpu"
        held = kind == "cpu" and any(x.get("held") for x in tests)
        keys = {"gpu": ("gpu_end",), "cpu": ("cpu_end",)}.get(kind, ("cpu_end", "gpu_end"))
        temps = [sum(x[k] for k in keys) / len(keys) if all(x.get(k) is not None for k in keys) else None for x in tests]
        if None in temps:
            return None
        n, lo, hi = len(tests), min(temps), max(temps)
        even = {"tone": "same", "best": None, "text": ["All %d tests came out about the same." % n, "نتیجه‌ی هر %d آزمون تقریباً یکسان است." % n]}
        i, j = temps.index(lo), temps.index(hi)
        en, fa = "", ""
        if hi - lo > cls.SAME_TEMP:
            d = cls.gap(lo, hi)
            two = (" on average of both parts", " به‌طور میانگین برای هر دو قطعه") if len(keys) > 1 else ("", "")
            en, fa = "{%d} was the coolest: %d° less than {%d}%s" % (i, d, j, two[0]), "{%d} از همه خنک‌تر بود: %d درجه کمتر از {%d}%s" % (i, d, j, two[1])
            pows = [sum(x.get(k) or 0 for k in {"gpu": ("gpow_avg",), "cpu": ("pow_avg",)}.get(kind, ("pow_avg", "gpow_avg"))) for x in tests]
            if fair and all(pows) and pows[i] < pows[j] * (1 - cls.SAME_PCT / 100):
                return {"tone": "same", "best": None, "text": [en + ". But it also used less power, so it had less heat to carry away.", fa + ". ولی برق کمتری هم مصرف کرد؛ پس گرمای کمتری برای بیرون بردن داشت."]}
        elif held and all(x.get("pow_avg") for x in tests):
            p = [x["pow_avg"] for x in tests]
            i, j = p.index(max(p)), p.index(min(p))
            more = round((p[i] / p[j] - 1) * 100)
            if more >= cls.SAME_PCT:
                en, fa = "{%d} cooled best: %d%% more power than {%d} at the same temperature" % (i, more, j), "{%d} از همه بهتر خنک شد: %d%% برق بیشتر از {%d} در همان دما" % (i, more, j)
        if not en:
            return even
        if not fair:
            return {"tone": "same", "best": None, "text": [en + ". But the tests were not done the same way, so it says little about the cooling.", fa + ". ولی آزمون‌ها در شرایط یکسان نبودند؛ پس چیز زیادی درباره‌ی خنک‌کننده نمی‌گوید."]}
        return {"tone": "good", "best": i, "text": [en + ".", fa + "."]}

    @classmethod
    def against(cls, r, old):
        """One sentence against the last similar test, with the likely reason: {tone, text}."""
        if not old or (r.get("reason") and not r.get("score")):         # stopped early: nothing fair to compare
            return None
        t, idle, _ = cls.main(r)
        t0, idle0, _ = cls.main(old)
        who = None
        if r.get("kind") == "both" and old.get("kind") == "both":      # both parts worked: the one that changed for the worse
            both = [(r[k + "_end"] - old[k + "_end"], k) for k in ("cpu", "gpu") if r.get(k + "_end") is not None and old.get(k + "_end") is not None]
            if both:
                who = max(both)[1] if max(both)[0] > cls.SAME_TEMP else min(both)[1]
                i = {"cpu": "c", "gpu": "g"}[who]
                t, t0 = r[who + "_end"], old[who + "_end"]
                idle, idle0 = (((x.get("cond") or {}).get("idle") or {}).get(i) for x in (r, old))
        if t is None or t0 is None:
            return None
        we, wf = {"cpu": ("The processor was ", "پردازنده "), "gpu": ("The graphics card was ", "کارت گرافیک ")}.get(who, ("", ""))
        d, gap = cls.gap(t0, t), (r.get("when") or 0) - (old.get("when") or 0)
        en, fa = cls.ago(gap)
        if abs(t - t0) <= cls.SAME_TEMP:
            part = who or cls.main(r)[2]                                # the same heat: then the work it could do counts
            held = part == "cpu" and bool(r.get("held") or old.get("held"))
            k = "pow_avg" if held else "clk_end" if part == "cpu" else "gclk_end"
            k = (r[k] / old[k] - 1) * 100 if r.get(k) and old.get(k) else 0
            if abs(k) >= cls.SAME_PCT:
                n, up = abs(round(k)), k > 0
                return {"tone": "good" if up else "warn",
                        "text": ["The same temperature as %s, but with %d%% %s. So it cooled %s." % (en, n, ("more " if up else "less ") + "power" if held else ("higher " if up else "lower ") + "clock", "better" if up else "less well"),
                                 "همان دمای %s، ولی با %s %d%% %s. یعنی %s خنک کرد." % (fa, "مصرف برق" if held else "کلاک", n, "بیشتر" if up else "کمتر", "بهتر" if up else "کمتر")]}
            return {"tone": "same", "text": ["About as cool as %s, in the same mode." % en, "تقریباً به خنکیِ %s، در همان حالت." % fa]}
        warm = None if idle is None or idle0 is None else idle - idle0
        if d > 0:
            tone = "warn"
            if warm is not None and warm >= 0.6 * d:
                tone = "same"
                why = ("But the PC was already %d° warmer at the start, so a warmer room or earlier use explains it." % round(warm),
                       "ولی کامپیوتر از اول هم %d درجه گرم‌تر بود؛ پس دلیلش گرمای اتاق یا کار قبل از آزمون است." % round(warm))
            elif gap >= 30 * 86400:
                why = ("The reason is probably dust in the fans and vents.", "احتمالاً دلیلش گرد و خاک در فن‌ها و دریچه‌هاست.")
            else:
                why = ("Check that nothing blocks the air vents, then test again.", "ببین چیزی جلوی دریچه‌های هوا را نگرفته باشد و دوباره آزمون بگیر.")
            return {"tone": tone, "text": ["%s%d° hotter than %s, in the same mode. %s" % (we, d, en, why[0]), "%s%d درجه داغ‌تر از %s%s، در همان حالت. %s" % (wf, d, fa, " بود" if who else "", why[1])]}
        why = ("", "")
        if warm is not None and -warm >= 0.6 * -d:
            why = (" The PC also started %d° cooler." % round(-warm), " کامپیوتر از اول هم %d درجه خنک‌تر بود." % round(-warm))
        return {"tone": "good", "text": ["%s%d° cooler than %s, in the same mode.%s" % (we, -d, en, why[0]), "%s%d درجه خنک‌تر از %s%s، در همان حالت.%s" % (wf, -d, fa, " بود" if who else "", why[1])]}

    # ---- what the pattern points to
    @classmethod
    def tips(cls, r):
        """At most four [English, Persian] lines; only what this test's own readings point to."""
        if r.get("verdict") == "burst":         # too short to say anything
            return []
        out, lim = [], r.get("limits") or []
        heat = [x for x in lim if x["cause"] == "heat"] or r.get("throttled")
        rec = (r.get("recovery") or {}).get("pct")
        fan = (r.get("fan") or {}).get("state")
        if (r.get("cond") or {}).get("ac") is False:
            out.append(["It ran on the battery, and Windows keeps a laptop slower then. Plug in the charger for a real result.",
                        "با باتری اجرا شد و ویندوز با باتری لپ‌تاپ را کندتر نگه می‌دارد. برای نتیجه‌ی واقعی شارژر را وصل کن."])
        if heat:
            out.append(["The heat could not get out fast enough. Clean the fans and air vents. Lifting the back of a laptop a little gives it more air.",
                        "گرما به‌اندازه‌ی کافی سریع بیرون نرفت. فن‌ها و دریچه‌های هوا را تمیز کن. اگر پشت لپ‌تاپ را کمی بالا بدهی، هوای بیشتری می‌رسد."])
        elif str(r.get("verdict") or "").replace("g_", "") in ("hot", "attention"):
            out.append(["It got hot, but it did not slow down yet. Open air vents and clean fans make it cooler.",
                        "داغ شد، ولی هنوز کند نشد. دریچه‌ی باز و فن تمیز خنک‌ترش می‌کند."])
        elif any(x["cause"] == "power" for x in lim) and "turbo" in str((r.get("cond") or {}).get("plan") or "").lower():
            out.append(["The cooling is fine. The PC was already in Turbo mode and still did not use more power than this.",
                        "خنک‌کننده خوب است. کامپیوتر همین حالا هم در حالت توربو بود و باز بیشتر از این برق مصرف نکرد."])
        elif any(x["cause"] == "power" for x in lim):
            out.append(["The cooling is fine. The maker lets it use only this much power. The maker's performance mode may allow more.",
                        "خنک‌کننده خوب است. سازنده فقط همین‌قدر مصرف برق را اجازه داده است. شاید حالت پرقدرت خود سازنده بیشتر اجازه بدهد."])
        if (r.get("spot_gap") or 0) > 20:
            out.append(["The Hotspot of the graphics card is %d° above the rest of it. Its thermal paste may be old. A service shop can check it." % round(r["spot_gap"]),
                        "Hotspot کارت گرافیک %d درجه از بقیه‌ی آن داغ‌تر است. شاید خمیر سیلیکونش کهنه شده باشد. تعمیرکار می‌تواند نگاهش کند." % round(r["spot_gap"])])
        if rec is not None and rec < 50:
            out.append(["It cooled down slowly after the test. Air vents may be blocked or dusty.",
                        "بعد از آزمون آهسته خنک شد. شاید دریچه‌ها بسته یا پر از گرد و خاک باشند."])
        if fan == "zero":
            out.append(["The fan speed showed 0 the whole time. This PC may not tell the real speed. Listen: do you hear the fans?",
                        "سرعت فن‌ها تمام مدت 0 نشان داده شد. شاید این کامپیوتر سرعت واقعی را نمی‌گوید. گوش کن: صدای فن‌ها را می‌شنوی؟"])
        elif fan == "unknown":
            out.append(["This PC does not tell its fans' speed, so the result does not count them.",
                        "این کامپیوتر سرعت فن‌هایش را نمی‌گوید؛ پس در نتیجه حساب نشده‌اند."])
        if not heat and not out:
            out.append(["Nothing to do now. Test again in a few months in the same way to see if it changed.", "الان کاری لازم نیست. چند ماه دیگر به همین شکل دوباره آزمون بگیر تا ببینی فرق کرده یا نه."])
        return out[:4]
