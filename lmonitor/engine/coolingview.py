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
            spread = CoolingSmart.spread(watts)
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
                if p.get("limit") and p["max"] >= p["limit"] - 5:           # said only where the hardware tells its limit
                    return "warn", ["%s came close to its heat limit." % en, "%s به حد دمای خودش نزدیک شد." % fa]
                return "warn", ["%s came close to hot." % en, "%s نزدیک داغ شدن بود." % fa]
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
            if p["spread"] is not None and p["spread"] > (CoolingSmart.UNEVEN_G if k == "gpu" else cls.UNEVEN):
                return "warn", ["%s's power use went up and down, so this result is less exact. Leave the PC alone during the test." % en, "مصرف برق %s بالا و پایین شد؛ پس این نتیجه کمتر دقیق است. موقع آزمون با کامپیوتر کار نکن." % fa]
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


class CoolingWhy:
    """Two saved tests on top of each other (1.44.0): under each chart one sentence, what is different and why. The reason
    comes only from what both tests measured or saved; when nothing there explains it, the sentence says so."""
    KEYS = {"cpu": ("cpu_end", "clk_end", "pow_avg", "c"), "gpu": ("gpu_end", "gclk_end", "gpow_avg", "g")}
    FANS = {"cpu": "cfan", "gpu": "gfan", "any": "fan"}
    DID = {"After cleaning": ("after cleaning", "بعد از تمیزکاری"), "After service": ("after service", "بعد از سرویس"),
           "New thermal paste": ("with new thermal paste", "با خمیر سیلیکون نو"), "Cooling pad": ("on a cooling pad", "روی پایه‌ی خنک‌کننده")}
    FAN = 8                     # %: the fans really turned faster / slower
    SHARE = 0.6                 # a reason that explains this much of the difference is the reason, else a part of it

    @classmethod
    def _fan(cls, x, part):
        """The fan in the last minute of the load, from the kept chart."""
        l = x.get("line") or {}
        end = l.get("load") or 0
        v = [f for t, f in zip(l.get("t") or [], l.get(cls.FANS[part]) or []) if f is not None and end - 60 <= t <= end]
        return sum(v) / len(v) if v else None

    @staticmethod
    def _pct(a, b):
        return (b / a - 1) * 100 if a and b else None

    @classmethod
    def _facts(cls, a, b, part):
        t, c, w, i = cls.KEYS[part]
        idle = [((x.get("cond") or {}).get("idle") or {}).get(i) for x in (a, b)]
        cond = [x.get("cond") or {} for x in (a, b)]
        fan = [cls._fan(x, part) for x in (a, b)]
        if None in fan:                     # the same fan on both sides, or the fastest one on both
            fan = [cls._fan(x, "any") for x in (a, b)]
        return {"dt": b[t] - a[t] if a.get(t) is not None and b.get(t) is not None else None, "t": a.get(t), "shown": CoolingSmart.gap(a[t], b[t]) if a.get(t) is not None and b.get(t) is not None else 0, "idle": idle,
                "clk": cls._pct(a.get(c), b.get(c)), "pow": cls._pct(a.get(w), b.get(w)), "fan": cls._pct(*fan),
                "held": part == "cpu" and bool(a.get("held") or b.get("held")),
                "even": part == "gpu" and not CoolingSmart.same_load(a, b),
                "mode": all(cond) and (cond[0].get("plan"), cond[0].get("slider"), cond[0].get("ac")) != (cond[1].get("plan"), cond[1].get("slider"), cond[1].get("ac")),
                "heat": any(x.get("cause") == "heat" and x.get("part") == part for x in b.get("limits") or []),
                "did": next((cls.DID[k] for k in (b.get("tags") or []) if k in cls.DID and k not in (a.get("tags") or [])), None)}

    @classmethod
    def temp(cls, f):
        dt, w = f["dt"], f["pow"]
        if dt is None:
            return None
        n, same, more, less = abs(f["shown"]), CoolingSmart.SAME_TEMP, w is not None and w >= 3, w is not None and w <= -3
        p = abs(round(w or 0))
        if abs(dt) <= same:
            if f["held"]:
                return ["About the same: the test itself holds the processor near 89 °C. The power shows which one cooled better.",
                        "تقریباً یکسان: خود آزمون پردازنده را نزدیک 89 درجه نگه می‌دارد. مصرف برق نشان می‌دهد کدام بهتر خنک شد."]
            if more or less:
                return ["The same temperature with %d%% %s power. So it cooled %s." % (p, "more" if more else "less", "better" if more else "less well"),
                        "همان دما با %d%% برق %s. پس %s خنک شد." % (p, "بیشتر" if more else "کمتر", "بهتر" if more else "کمتر")]
            return ["About the same temperature with about the same work.", "با تقریباً همان کار، تقریباً همان دما."] if w is not None else \
                   ["About the same temperature.", "دما تقریباً یکسان است."]
        hot = dt > 0
        head = ("%d° %s" % (n, "hotter" if hot else "cooler"), "%d درجه %s" % (n, "داغ‌تر" if hot else "خنک‌تر"))
        # the reasons that point the same way, with how many degrees each explains (None: cannot be told in degrees)
        out, (i0, i1) = [], f["idle"]
        if (more if hot else less) and f["t"] is not None:
            room = i0 if i0 is not None else 30
            out.append((abs((f["t"] - room) * w / 100), ("it used %d%% %s power, and %s" % (p, "more" if hot else "less", "more work makes more heat" if hot else "less work makes less heat"),
                                                            "%d%% برق %s مصرف کرد و کار %s گرمای %s می‌سازد" % (p, *(("بیشتر",) * 3 if hot else ("کمتر",) * 3)))))
        if None not in (i0, i1) and (i1 - i0) * (1 if hot else -1) >= 3:
            d = abs(round(i1 - i0))
            out.append((abs(i1 - i0), ("the PC was already %d° %s at the start" % (d, "warmer" if hot else "cooler"), "کامپیوتر از اول %d درجه %s بود" % (d, "گرم‌تر" if hot else "خنک‌تر"))))
        if f["fan"] is not None and (f["fan"] <= -cls.FAN if hot else f["fan"] >= cls.FAN):
            d = abs(round(f["fan"]))
            out.append((None, ("the fans turned %d%% %s" % (d, "slower" if hot else "faster"), "فن‌ها %d%% %s چرخیدند" % (d, "کندتر" if hot else "تندتر"))))
        if not hot and f["did"]:
            out.append((None, ("it ran %s" % f["did"][0], "%s اجرا شد" % f["did"][1])))
        if not out:
            if hot:
                return [head[0] + " with no more power and no slower fans. Dust, blocked air vents or a warmer room are the usual reasons.",
                        head[1] + "، بدون برق بیشتر یا فن کندتر. دلیل معمولش گرد و خاک، دریچه‌ی بسته یا اتاق گرم‌تر است."] if w is not None else \
                       [head[0] + ". The readings do not show why.", head[1] + ". دلیلش در عددها پیدا نیست."]
            return [head[0] + " with no less power: the cooling got better, or the room was cooler.", head[1] + "، بدون برق کمتر: یا خنک‌کننده بهتر شده یا اتاق خنک‌تر بوده."] if w is not None else \
                   [head[0] + ". The readings do not show why.", head[1] + ". دلیلش در عددها پیدا نیست."]
        out = out[:2]
        known = sum(d for d, _ in out if d is not None)
        part = all(d is not None for d, _ in out) and known < cls.SHARE * abs(dt)
        return ["%s, %sbecause %s." % (head[0], "partly " if part else "", " and because ".join(x[0] for _, x in out)),
                "%s، %s %s." % (head[1], "بخشی از آن چون" if part else "چون", " و چون ".join(x[1] for _, x in out))]

    @classmethod
    def power(cls, f):
        w = f["pow"]
        if w is None:
            return None
        n, up = abs(round(w)), w > 0
        if abs(w) < 3:
            return ["About the same power, so both tests made the same amount of heat.", "مصرف برق تقریباً یکسان است؛ پس هر دو آزمون همان‌قدر گرما ساختند."]
        head = ("%d%% %s power" % (n, "more" if up else "less"), "%d%% برق %s" % (n, "بیشتر" if up else "کمتر"))
        if f["even"]:
            return [head[0] + ", because the test itself got more even: the older one gave the card short pauses.", head[1] + "، چون خود آزمون یکنواخت‌تر شده است: در آزمون قدیمی کارت مکث‌های کوتاه داشت."]
        if f["held"]:
            return [head[0] + " at the same temperature. The test gives only as much work as the cooling can carry, so it cooled %s." % ("better" if up else "less well"),
                    head[1] + " در همان دما. آزمون فقط همان‌قدر کار می‌دهد که خنک‌کننده جواب می‌دهد؛ پس %s خنک شد." % ("بهتر" if up else "کمتر")]
        if not up and f["heat"]:
            return [head[0] + ", because it got hot and slowed itself down.", head[1] + "، چون داغ شد و خودش را کند کرد."]
        if f["mode"]:
            return [head[0] + ", because the power mode or the charger was different.", head[1] + "، چون حالت برق یا وضعیت شارژر فرق داشت."]
        return [head[0] + ". The PC sets this limit itself; the readings do not show why it changed.", head[1] + ". این سقف را خود کامپیوتر تعیین می‌کند؛ دلیل تغییرش در عددها پیدا نیست."]

    @classmethod
    def clock(cls, f):
        c, w = f["clk"], f["pow"]
        if c is None:
            return None
        n, up = abs(round(c)), c > 0
        if f["held"]:
            return ["The test changed the processor's work all the time to hold its temperature. So look at the power, not at the clock.",
                    "آزمون برای ثابت ماندن دما مدام کار پردازنده را کم و زیاد می‌کرد. پس به‌جای کلاک، مصرف برق را نگاه کن."]
        if abs(c) < 3:
            return ["About the same clock: neither test was slower.", "کلاک تقریباً یکسان است: هیچ‌کدام کندتر نبود."]
        head = ("%d%% %s clock" % (n, "higher" if up else "lower"), "کلاک %d%% %s" % (n, "بالاتر" if up else "پایین‌تر"))
        if f["even"]:
            return [head[0] + ", because the test itself got more even: in the older one the clock fell in each short pause.", head[1] + "، چون خود آزمون یکنواخت‌تر شده است: در آزمون قدیمی با هر مکث کوتاه، کلاک هم می‌افتاد."]
        if not up and f["heat"]:
            return [head[0] + ", because it got hot and slowed itself down.", head[1] + "، چون داغ شد و خودش را کند کرد."]
        if w is not None and (w >= 3 if up else w <= -3):
            return [head[0] + ", because it could use %s power." % ("more" if up else "less"), head[1] + "، چون برق %s در اختیار داشت." % ("بیشتری" if up else "کمتری")]
        if f["dt"] is not None and (f["dt"] < -2 if up else f["dt"] > 2):
            return [head[0] + ". It was also %s, and a chip keeps a higher clock when it is cool." % ("cooler" if up else "hotter"), head[1] + ". %s هم بود، و قطعه وقتی خنک است کلاک بالاتری نگه می‌دارد." % ("خنک‌تر" if up else "داغ‌تر")]
        return [head[0] + ". The readings do not show why.", head[1] + ". دلیلش در عددها پیدا نیست."]

    @classmethod
    def fan(cls, a, b, part, f):
        x = cls._pct(cls._fan(a, part), cls._fan(b, part))
        if x is None:
            return None
        n, up, dt = abs(round(x)), x > 0, f["dt"] if f["dt"] is not None else 0
        if abs(x) < cls.FAN:
            return ["The fans turned about as fast, so they are not the reason for a difference.", "فن‌ها تقریباً با همان سرعت چرخیدند؛ پس دلیل تفاوت، فن نیست."]
        head = ("%d%% %s" % (n, "faster" if up else "slower"), "%d%% %s" % (n, "تندتر" if up else "کندتر"))
        if (dt > 2) if up else (dt < -2):
            return [head[0] + (", because there was more heat to carry away." if up else ", because there was less heat to carry away."), head[1] + ("، چون گرمای بیشتری برای بیرون بردن بود." if up else "، چون گرمای کمتری برای بیرون بردن بود.")]
        if f["mode"]:
            return [head[0] + ", probably because the power mode was different.", head[1] + "، احتمالاً چون حالت برق فرق داشت."]
        return [head[0] + ". The PC's own fan control decides this. Its fan mode may have been different.", head[1] + ". این را کنترل فن خود کامپیوتر تعیین می‌کند. شاید حالت فن فرق داشته."]

    @classmethod
    def add(cls, ov, a, b):
        """Puts "why" on each chart of CoolingTest.overlay(a, b), and "ends" when one test was clearly shorter."""
        if not ov:
            return ov
        for c in ov["charts"]:
            part = c["part"] if c["part"] in cls.KEYS else "gpu" if a.get("kind") == "gpu" or b.get("kind") == "gpu" else "cpu"
            f = cls._facts(a, b, part)
            c["why"] = None if c["none"] != -1 else cls.fan(a, b, c["part"], f) if c["kind"] == "fan" else {"temp": cls.temp, "clk": cls.clock, "pow": cls.power}[c["kind"]](f)
        la, lb = ((x.get("line") or {}).get("load") or 0 for x in (a, b))
        cls.points(ov, a, b, la, lb)
        ov["ends"] = None
        if la and lb and abs(la - lb) >= 15:
            m, who = CoolingSmart.mmss, (("newer", "تازه‌تر") if lb < la else ("older", "قدیمی‌تر"))
            ov["ends"] = ["The %s test ended sooner (%s instead of %s). From there its lines fall because the work was over, not because it got slower." % (who[0], m(min(la, lb)), m(max(la, lb))),
                          "آزمون %s زودتر تمام شد (%s به‌جای %s). از آنجا خط‌هایش پایین می‌آیند چون کار تمام شده، نه چون کند شده." % (who[1], m(min(la, lb)), m(max(la, lb)))]
        return ov

    # ---- three or four tests (1.44.0): each one against the oldest. {0}, {1}... in a text = the name of that test
    @classmethod
    def many(cls, ov, tests):
        """Puts "whys" [[[test, ...], why], ...] (the same sentence stands once) and "notes" on each chart, and "ends" when they were not equally long."""
        if not ov:
            return ov
        for c in ov["charts"]:
            c["whys"], c["notes"] = [], []
        loads = [(x.get("line") or {}).get("load") or 0 for x in tests]
        for k in range(1, len(tests)):
            two = dict(ov, charts=[dict(c, lines=[c["lines"][0], c["lines"][k]], none=0 if not c["lines"][0] else 1 if not c["lines"][k] else -1) for c in ov["charts"]])
            for c, d in zip(ov["charts"], cls.add(two, tests[0], tests[k])["charts"]):
                if d["why"]:
                    same = next((w for w in c["whys"] if w[1] == d["why"]), None)
                    same[0].append(k) if same else c["whys"].append([[k], d["why"]])
                for i, note in enumerate(d["notes"]):
                    while len(c["notes"]) <= i:
                        c["notes"].append(None)
                    x, y = d["lines"][0][i], d["lines"][1][i]
                    if not note or x is None or y is None:
                        continue
                    t = i * ov["secs"] / max(1, len(d["notes"]) - 1)
                    rank = ((t > loads[0]) == (t > loads[k]), abs(y - x))          # a fair moment first, then the one that stands out most
                    if c["notes"][i] is None or rank > c["notes"][i][0]:
                        c["notes"][i] = (rank, ["{%d} against {0}: %s" % (k, note[0][0].lower() + note[0][1:]), "{%d} نسبت به {0}: %s" % (k, note[1])])
        for c in ov["charts"]:
            c["notes"] = [n and n[1] for n in c["notes"]]
        ov["ends"] = None
        if all(loads) and max(loads) - min(loads) >= 15:
            m = CoolingSmart.mmss
            ov["ends"] = ["The tests were not equally long (%s to %s). Where a line falls early, the work was over." % (m(min(loads)), m(max(loads))),
                          "آزمون‌ها هم‌اندازه نبودند (از %s تا %s). هر جا خطی زودتر پایین می‌آید، کارش تمام شده بود." % (m(min(loads)), m(max(loads)))]
        return ov

    # ---- under the pointer: why the two differ at one moment (1.44.0)
    @classmethod
    def points(cls, ov, a, b, la, lb):
        """Puts "notes" on each chart: one pair of texts for each of its points (None where a test has no number)."""
        n = max((len(l) for c in ov["charts"] for l in c["lines"]), default=0)
        step = ov["secs"] / max(1, n - 1)
        for c in ov["charts"]:
            part = c["part"] if c["part"] in cls.KEYS else ov["parts"][0] if ov.get("parts") else "cpu"
            f = cls._facts(a, b, part)
            by = {x["kind"]: x["lines"] for x in ov["charts"] if x["part"] in (part, "any")}
            c["notes"] = [cls._point(c, i, i * step, step, f, by, la, lb) for i in range(n)] if c["none"] == -1 else []

    @classmethod
    def _near(cls, lines, i, step, secs):
        """How much more b had than a (%) on average over the last `secs` seconds before point i."""
        if not lines or not all(lines):
            return None
        k = max(0, i - max(1, round(secs / step)))
        va, vb = ([v for v in l[k:i + 1] if v is not None] for l in lines)
        return cls._pct(sum(va) / len(va), sum(vb) / len(vb)) if va and vb else None

    @classmethod
    def _point(cls, c, i, t, step, f, by, la, lb):
        x, y = c["lines"][0][i], c["lines"][1][i]
        if x is None or y is None:
            return ["Here only one of the two tests was still being recorded.", "اینجا فقط یکی از دو آزمون هنوز ثبت می‌شد."]
        m = CoolingSmart.mmss
        if (t > la) != (t > lb):
            new = t > lb
            return ["The %s test had already ended at %s and was cooling down, the other one was still working. So this moment is no fair comparison." % ("newer" if new else "older", m(min(la, lb))),
                    "آزمون %s در %s تمام شده بود و داشت خنک می‌شد، ولی آن یکی هنوز کار می‌کرد. پس این لحظه مقایسه‌ی منصفانه‌ای نیست." % ("تازه‌تر" if new else "قدیمی‌تر", m(min(la, lb)))]
        kind = c["kind"]
        if t > la:
            d = CoolingSmart.gap(x, y)
            if kind != "temp" or abs(d) <= 2:
                return ["The work was over in both tests; the PC was resting.", "کار هر دو آزمون تمام شده بود و کامپیوتر داشت استراحت می‌کرد."]
            head = ("%d° %s" % (abs(d), "hotter" if d > 0 else "cooler"), "%d درجه %s" % (abs(d), "داغ‌تر" if d > 0 else "خنک‌تر"))
            if abs(la - lb) >= 15:
                return [head[0] + ", because it had rested for a %s time." % ("shorter" if lb > la else "longer"), head[1] + "، چون زمان %s استراحت کرده بود." % ("کمتری" if lb > la else "بیشتری")] if (d > 0) == (lb > la) else \
                       [head[0] + ", although it had rested for a %s time." % ("shorter" if lb > la else "longer"), head[1] + "، با اینکه زمان %s استراحت کرده بود." % ("کمتری" if lb > la else "بیشتری")]
            return [head[0] + " after the work: it cooled down %s." % ("more slowly" if d > 0 else "faster"), head[1] + " بعد از کار: %s خنک شد." % ("آهسته‌تر" if d > 0 else "سریع‌تر")]
        w = cls._near(by.get("pow"), i, step, 15)               # (heat follows the work a little later)
        if kind == "temp":
            return cls._point_temp(CoolingSmart.gap(x, y), w, cls._near(by.get("fan"), i, step, 15), t, f)
        d = cls._pct(x, y)
        if kind == "fan":
            if min(x, y) < 300 <= max(x, y):
                new = y < x
                return ["The fans of the %s test had not started yet." % ("newer" if new else "older"), "فن‌های آزمون %s هنوز راه نیفتاده بودند." % ("تازه‌تر" if new else "قدیمی‌تر")]
            if d is None or abs(d) < cls.FAN:
                return ["The fans turned about as fast.", "فن‌ها تقریباً با همان سرعت می‌چرخیدند."]
            n, up = abs(round(d)), d > 0
            return ["%d%% %s: the PC's own fan control sets this, mostly by its heat." % (n, "faster" if up else "slower"), "%d%% %s: این را کنترل فن خود کامپیوتر تعیین می‌کند، بیشتر از روی دما." % (n, "تندتر" if up else "کندتر")]
        if d is None:
            return None
        n, up = abs(round(d)), d > 0
        what = ("power", "برق") if kind == "pow" else ("clock", "کلاک")
        if abs(d) < 5:
            return ["About the same %s." % what[0], "%s تقریباً یکسان است." % ("مصرف برق" if kind == "pow" else "کلاک")]
        head = ("%d%% %s %s" % (n, ("more" if up else "less") if kind == "pow" else ("higher" if up else "lower"), what[0]),
                "%d%% برق %s" % (n, "بیشتر" if up else "کمتر") if kind == "pow" else "کلاک %d%% %s" % (n, "بالاتر" if up else "پایین‌تر"))
        if t < 20:
            return [head[0] + ": the work was only just starting.", head[1] + ": کار تازه داشت شروع می‌شد."]
        if f["held"]:
            return [head[0] + ": the test keeps changing the work to hold the temperature. One moment says little; see the sentence under the chart.",
                    head[1] + ": آزمون برای ثابت ماندن دما مدام کار را کم و زیاد می‌کند. یک لحظه چیز زیادی نمی‌گوید؛ جمله‌ی زیر نمودار را ببین."]
        if f["even"] and up:
            return [head[0] + ": the older test gave the card short pauses, the newer one keeps it busy.", head[1] + ": آزمون قدیمی به کارت مکث‌های کوتاه می‌داد، ولی تازه‌تر یکسره مشغولش نگه می‌دارد."]
        if kind == "clk" and w is not None and abs(w) >= 5 and (w > 0) == up:
            return [head[0] + ", because it used %s power." % ("more" if up else "less"), head[1] + "، چون برق %s مصرف می‌کرد." % ("بیشتری" if up else "کمتری")]
        if n < 10:
            return [head[0] + ". Small ups and downs like this are normal.", head[1] + ". این بالا و پایین‌های کم عادی است."]
        return [head[0] + ". The readings do not show why.", head[1] + ". دلیلش در عددها پیدا نیست."]

    @classmethod
    def _point_temp(cls, d, w, fan, t, f):
        n, hot = abs(d), d > 0
        if n <= 2:
            if w is not None and abs(w) >= 5:
                return ["About the same temperature, although it used %d%% %s power." % (abs(round(w)), "more" if w > 0 else "less"), "تقریباً همان دما، با اینکه %d%% برق %s مصرف می‌کرد." % (abs(round(w)), "بیشتر" if w > 0 else "کمتر")]
            return ["About the same temperature.", "دما تقریباً یکسان است."]
        head, why = ("%d° %s" % (n, "hotter" if hot else "cooler"), "%d درجه %s" % (n, "داغ‌تر" if hot else "خنک‌تر")), []
        i0, i1 = f["idle"]
        if t < 90 and None not in (i0, i1) and (i1 - i0) * (1 if hot else -1) >= 3:
            why.append(("the PC started %d° %s" % (abs(round(i1 - i0)), "warmer" if hot else "cooler"), "کامپیوتر از اول %d درجه %s بود" % (abs(round(i1 - i0)), "گرم‌تر" if hot else "خنک‌تر")))
        if w is not None and (w >= 5 if hot else w <= -5):
            why.append(("it used %d%% %s power just before" % (abs(round(w)), "more" if hot else "less"), "کمی قبلش %d%% برق %s مصرف کرد" % (abs(round(w)), "بیشتر" if hot else "کمتر")))
        if fan is not None and (fan <= -cls.FAN if hot else fan >= cls.FAN):
            why.append(("the fans turned %s" % ("slower" if hot else "faster"), "فن‌ها %s می‌چرخیدند" % ("کندتر" if hot else "تندتر")))
        if why:
            return [head[0] + ", because " + " and ".join(x[0] for x in why[:2]) + ".", head[1] + "، چون " + " و ".join(x[1] for x in why[:2]) + "."]
        if n <= 4:
            return [head[0] + ". Small ups and downs like this are normal.", head[1] + ". این بالا و پایین‌های کم عادی است."]
        return [head[0] + ". The readings do not show why.", head[1] + ". دلیلش در عددها پیدا نیست."]
