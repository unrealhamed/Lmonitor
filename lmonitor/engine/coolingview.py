"""Lmonitor engine - the numbers and the one sentence around the chart of the cooling test (1.43.0).

Part of lmonitor.engine. No window code: plain calculations on the readings of coolingtest.CoolingTest.

- facts: what was measured, as numbers (kept with a saved test, so it reads the same when it is opened again)
- tabs: those numbers as the row above the chart, and the sentence under it, for each tab
- steps: how far each of the three phases is

A limit is only there when the hardware itself gave it (CpuHost.heat_limit, GpuReader.heat_limit); a number that was not
measured is None. Texts for the window are pairs [English, Persian]; the names of the numbers are English keys of fa.js."""
from lmonitor.engine.coolingsmart import CoolingSmart


class CoolingView:
    HOT = 90                    # °C: the dashed line of the temperature chart
    NEAR = {"cpu": CoolingSmart.HOT_C, "gpu": CoolingSmart.HOT_G}       # from here "close to hot"
    WARM = {"cpu": 80, "gpu": 75}
    EARLY = 20                  # s: before this nothing is said
    SETTLE = 10                 # s: the load is still starting; these readings are in no average and no lowest
    FALL = 5.0                  # %: a clock this much lower has fallen (CoolingSmart.HELD)
    PEAK = 1.15                 # the highest power over the usual one: a peak
    UNEVEN = 0.12               # spread of the power against its average: it went up and down
    FASTER = 1.10               # a fan 10 % faster than at the start has sped up
    PARTS = (("cpu", 1, 2, 3), ("gpu", 5, 8, 9))                        # columns of a reading: temperature, clock, power
    FANS = (("cpu", 13), ("gpu", 14), ("any", 6))
    WHO = {"cpu": ("The processor", "پردازنده"), "gpu": ("The graphics card", "کارت گرافیک")}

    @staticmethod
    def _avg(v):
        v = [x for x in v if x is not None]
        return sum(v) / len(v) if v else None

    @classmethod
    def rows_of(cls, line):
        """The kept chart of a saved test as readings (its load only)."""
        t = line.get("t") or []
        col = lambda k: (line.get(k) or []) + [None] * len(t)
        c, g, clk, pw, gclk, gpw, fan, cf, gf = (col(k) for k in ("c", "g", "clk", "pow", "gclk", "gpow", "fan", "cfan", "gfan"))
        return [[s, c[i], clk[i], pw[i], None, g[i], fan[i], None, gclk[i], gpw[i], None, None, 1.0, cf[i], gf[i]]
                for i, s in enumerate(t) if s <= (line.get("load") or 0)]

    @classmethod
    def facts(cls, rows, kind, steady=None, done=False, limits=None):
        """The numbers of the load. done: the averages are those of the last minute, the ones the result counts;
        before that they come from the steady phase, and are None until it begins."""
        secs = rows[-1][0] if rows else 0
        since = max(secs - 60, cls.SETTLE) if done else steady
        out = {"secs": secs, "done": bool(done), "held": bool(kind != "gpu" and secs >= 40 and CoolingSmart.held(rows)), "parts": {}, "fans": {}}
        usual = [r for r in rows if since is not None and r[0] >= since]
        for part, ti, ci, pi in cls.PARTS:
            if kind not in (part, "both"):
                continue
            hot = max((r for r in rows if r[ti] is not None), key=lambda r: r[ti], default=None)
            top = max((r for r in rows if r[pi] is not None), key=lambda r: r[pi], default=None)
            # the processor's first seconds are eased in: its clock counts from when it had its full load
            at = next((r[0] + 1 for r in reversed(rows) if r[12] < CoolingSmart.FULL), 0) if part == "cpu" else 0
            first = cls._avg([r[ci] for r in rows if at + 5 <= r[0] < at + 35])
            clk, watts = cls._avg([r[ci] for r in usual]), [r[pi] for r in usual if r[pi] is not None]
            pw = cls._avg(watts)
            spread = (sum((x - pw) ** 2 for x in watts) / len(watts)) ** 0.5 / pw if pw and len(watts) >= 15 else None
            out["parts"][part] = {
                "start": next((r[ti] for r in rows if r[ti] is not None), None), "max": hot and hot[ti], "max_at": hot and hot[0],
                "avg": cls._avg([r[ti] for r in usual]), "hot_at": next((r[0] for r in rows if r[ti] is not None and r[ti] >= cls.HOT), None),
                "limit": (limits or {}).get(part),
                "clk0": first, "clk": clk, "clk_min": min((r[ci] for r in rows if r[ci] and r[0] >= cls.SETTLE), default=None),
                "drop": max(0.0, (first - clk) / first * 100) if first and clk else None,
                "pow_max": top and top[pi], "pow_at": top and top[0], "pow": pw, "spread": spread}
        for name, i in cls.FANS:
            v = [(r[0], r[i]) for r in rows if len(r) > i and r[i] is not None]
            if v:
                out["fans"][name] = {"start": cls._avg([x for s, x in v if s <= v[0][0] + 5]), "end": cls._avg([x for s, x in v if s >= v[-1][0] - (60 if done else 3)]),
                                     "max": max(x for _, x in v)}
        return out

    # ---- the row above the chart: [{label, v, u, sub: [en, fa] or None, part}]
    @classmethod
    def tabs(cls, f):
        """{temp / clk / pow / fan: {stats, tone: ok / warn / info, text}} from facts()."""
        parts, one = list(f["parts"].items()), len(f["parts"]) == 1
        usual = "Average, last minute" if f["done"] else "Average, steady phase"
        clock = lambda s: "%d:%02d" % (int(s) // 60, int(s) % 60)
        n = lambda v: None if v is None else int(round(v))
        row = lambda part, label, v, u, sub=None: {"part": "" if one else part, "label": label, "v": n(v), "u": u, "sub": sub}
        temp, clk, pw = [], [], []
        for k, p in parts:
            if one:
                temp.append(row(k, "At the start", p["start"], "°C"))
            temp.append(row(k, "Highest", p["max"], "°C", None if p["max_at"] is None else ["at " + clock(p["max_at"]), "دقیقه‌ی " + clock(p["max_at"])]))
            temp.append(row(k, usual, p["avg"], "°C"))
            if p["limit"] is not None and p["max"] is not None:
                temp.append(row(k, "Room to its limit", max(0, p["limit"] - p["max"]), "°C", ["limit: %d °C" % p["limit"], "حد: %d °C" % p["limit"]]))
            if p["clk0"] is not None:
                clk.append(row(k, "At the start", p["clk0"], "MHz"))
            clk.append(row(k, usual, p["clk"], "MHz"))
            if one:
                clk.append(row(k, "Lowest", p["clk_min"], "MHz"))
            if p["drop"] is not None:
                clk.append(dict(row(k, "Clock drop", -p["drop"], "%", ["against the start", "نسبت به اول آزمون"])))
            pw.append(row(k, "Peak", p["pow_max"], "W", None if p["pow_at"] is None else ["at " + clock(p["pow_at"]), "دقیقه‌ی " + clock(p["pow_at"])]))
            pw.append(row(k, usual, p["pow"], "W"))
        fans = f["fans"]
        two = "cpu" in fans and "gpu" in fans
        show = [] if not fans or max(x["max"] for x in fans.values()) <= 0 else [k for k in (("cpu", "gpu") if two else ("any",)) if k in fans]
        fan = [{"part": k if two else "", "label": {"cpu": "CPU fan", "gpu": "GPU fan", "any": "Fastest fan speed"}[k], "v": n(fans[k]["end"]), "u": "rpm",
                "sub": ["from %d at the start" % n(fans[k]["start"]), "از %d در شروع" % n(fans[k]["start"])]} for k in show]
        out = {}
        for key, stats, say in (("temp", temp, cls._temp), ("clk", clk, cls._clk), ("pow", pw, cls._pow), ("fan", fan, cls._fan)):
            if f["secs"] < cls.EARLY and not f["done"]:
                tone, text = "info", ["Too early to say. Wait a little.", "هنوز زود است؛ کمی صبر کن."]
            else:
                tone, text = say(f)
            out[key] = {"stats": stats, "tone": tone, "text": text}
        return out

    # ---- the sentence under it: fixed limits, the worse part when both work
    @classmethod
    def _worst(cls, f, say):
        rank = {"warn": 2, "ok": 1, "info": 0}
        got = [say(k, p, *cls.WHO[k]) for k, p in f["parts"].items()]
        return max(got, key=lambda x: rank[x[0]]) if got else ("info", ["Not measured.", "اندازه‌گیری نشد."])

    @classmethod
    def _temp(cls, f):
        def say(k, p, en, fa):
            if p["max"] is None:
                return "info", [en + "'s temperature could not be read.", "دمای %s خوانده نشد." % fa]
            if p["hot_at"] is not None:
                m = int(p["hot_at"] // 60)
                a, b = ("in under a minute", "در کمتر از یک دقیقه") if m < 1 else ("after %d min" % m, "بعد از %d دقیقه" % m)
                if k == "cpu" and f["held"]:
                    return "warn", ["%s got hot %s. The test made its work lighter, so that it does not get hotter: this is all the cooling can carry." % (en, a),
                                    "%s %s داغ شد. آزمون کارش را سبک‌تر کرد تا داغ‌تر نشود؛ خنک‌کننده بیشتر از این نمی‌کشد." % (fa, b)]
                if p["avg"] is not None and p["avg"] >= cls.HOT - 2:
                    return "warn", ["%s got hot %s and stayed there: the cooling is too weak for this load." % (en, a),
                                    "%s %s داغ شد و همان‌جا ماند؛ خنک‌کننده برای این بار کم است." % (fa, b)]
                return "warn", ["%s got hot for a moment, but did not stay there." % en, "%s چند لحظه داغ شد، ولی همان‌جا نماند." % fa]
            if k == "cpu" and f["held"]:
                return "warn", ["%s was close to hot. The test made its work lighter, so that it does not get hotter." % en,
                                "%s نزدیک داغ شدن بود. آزمون کارش را سبک‌تر کرد تا داغ‌تر نشود." % fa]
            if p["max"] >= cls.NEAR[k]:
                return "warn", ["%s came close to its heat limit." % en, "%s به حد داغی نزدیک شد." % fa]
            if p["max"] >= cls.WARM[k]:
                return "ok", ["%s got warm, but not hot. That is normal for such heavy work." % en, "%s گرم شد، ولی داغ نشد. برای کار به این سنگینی عادی است." % fa]
            return "ok", ["%s stays cool, even with this heavy work." % en, "%s با این کار سنگین هم خنک مانده است." % fa]
        return cls._worst(f, say)

    @classmethod
    def _clk(cls, f):
        def say(k, p, en, fa):
            if k == "cpu" and f["held"]:
                return "warn", ["The test made the processor's work lighter because of the heat, so its clock went down too.", "آزمون به خاطر گرما کار پردازنده را سبک‌تر کرد؛ برای همین کلاک هم پایین آمد."]
            if p["drop"] is None:
                return "info", ["Whether the clock falls shows once the temperature is steady.", "وقتی دما ثابت شد معلوم می‌شود کلاک افت کرده یا نه."]
            if p["drop"] < cls.FALL:
                return "ok", ["%s kept its clock." % en, "%s کلاکش را نگه داشت." % fa]
            if p["avg"] is not None and p["avg"] >= cls.NEAR[k]:
                return "warn", ["%s's clock went down after it got hot, so that it does not get hotter (Thermal throttling)." % en, "کلاک %s بعد از داغ شدن پایین آمد تا دما بالاتر نرود (Thermal throttling)." % fa]
            return "info", ["%s's clock went down, although it is not hot. The usual reason is its power limit." % en, "کلاک %s پایین آمد، با اینکه داغ نیست. دلیل معمولش سقف مصرف برق است." % fa]
        return cls._worst(f, say)

    @classmethod
    def _pow(cls, f):
        def say(k, p, en, fa):
            if p["pow_max"] is None:
                return "info", [en + "'s power use could not be read.", "مصرف برق %s خوانده نشد." % fa]
            if p["pow"] is None:
                return "info", ["The usual power use shows once the temperature is steady.", "وقتی دما ثابت شد، مصرف معمولش معلوم می‌شود."]
            if p["spread"] is not None and p["spread"] > cls.UNEVEN:
                return "warn", ["%s's power use went up and down a lot, so its load was not even." % en, "مصرف برق %s زیاد بالا و پایین شد؛ یعنی فشار یکنواخت نبود." % fa]
            if p["pow_max"] >= p["pow"] * cls.PEAK and p["pow_at"] < 60:
                return "ok", ["After the first peak %s's power use became even. That is normal." % en.lower(), "مصرف برق %s بعد از اوج اول ثابت شد؛ طبیعی است." % fa]
            return "ok", ["%s's power use stayed even." % en, "مصرف برق %s ثابت ماند." % fa]
        return cls._worst(f, say)

    @classmethod
    def _fan(cls, f):
        fans = f["fans"]
        if not fans:
            return "info", ["This PC does not tell how fast its fans turn.", "این کامپیوتر سرعت فن‌هایش را نمی‌گوید."]
        if max(x["max"] for x in fans.values()) <= 0:
            return "info", ["The fans show 0 rpm: either they stand still or this PC does not tell their speed.", "فن‌ها 0 rpm نشان می‌دهند؛ یا نمی‌چرخند یا این کامپیوتر سرعتشان را نمی‌گوید."]
        if any(x["end"] >= x["start"] * cls.FASTER and x["end"] - x["start"] >= 100 for x in fans.values()):
            return "ok", ["The fans turned faster as it got warmer. That is how it should be.", "فن‌ها با گرم شدن تندتر شدند؛ همین درست است."]
        if any((p["max"] or 0) >= cls.HOT for p in f["parts"].values()):
            return "warn", ["It got hot, but the fans did not turn faster.", "کامپیوتر داغ شد، ولی فن‌ها تندتر نشدند."]
        return "info", ["The fans turn about as fast as at the start.", "سرعت فن‌ها تقریباً مثل اول آزمون است."]

    # ---- the three phases
    @staticmethod
    def steps(phase, secs, steady, longest, cooled):
        """0..1 of each phase. The first has no known length: its bar is the time used of the longest it can take."""
        if phase == "cool":
            return [1.0, 1.0, min(1.0, cooled / CoolingSmart.COOL)]
        if phase == "steady" and steady is not None:
            need = max(CoolingSmart.MIN, steady + CoolingSmart.HOLD) - steady
            return [1.0, min(1.0, (secs - steady) / need), 0.0]
        return [min(1.0, secs / max(1.0, longest)), 0.0, 0.0]
