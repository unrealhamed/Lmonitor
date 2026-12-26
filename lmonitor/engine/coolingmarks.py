"""Lmonitor engine - marks on the chart of a cooling test (1.44.0).

Part of lmonitor.engine. No window code: plain calculations on the readings of coolingtest.CoolingTest.

A mark is a moment of the load in which something changed: {at (s), auto, name, effect}. The person sets one by hand
("cooling pad on"), and Lmonitor sets one by itself when the PC clearly cools better from a moment on. What a mark did is
measured, never guessed: the readings just before it against the last ones under it. When there is nothing sure to say,
nothing is said."""
from lmonitor.engine.coolingsmart import CoolingSmart


class CoolingMarks:
    MOST = 12                   # by hand in one test
    MOST_AUTO = 3
    NAME = 40                   # letters of an own name
    AFTER = 90                  # s a test goes on after a mark by hand: its effect needs time to show
    BEFORE, SKIP, LAST = 40, 20, 40     # s: read before a mark, let the heat move after it, then read the end of what follows
    WAIT = 40                   # s: a mark before this lies in the first warming up: nothing to compare with
    RISE = 4.0                  # °C a minute: warmer than this just before a mark = it was still warming up
    BLOCK = 10                  # s: the change by itself is looked for in blocks of this length ...
    SPAN = 50                   # ... over this long before and after
    DROP, MORE = 3.0, 6.0       # °C cooler with the same work / % more power at the same (held) temperature
    LESS = 0.97                 # the power kept: less work makes less heat, that is not the cooling
    OTHER = 4.0                 # W: the part that is not under load did less by this much: that is why, not the cooling
    FAN = 10                    # %: the fans really got faster
    PARTS = (("cpu", 1, 3, 13), ("gpu", 5, 9, 14))          # columns of a reading: temperature, power, its fan
    LAPTOP = ("Cooling pad on", "Back of the laptop raised")
    DESKTOP = ("Side panel opened",)
    ANY = ("Fan mode changed", "Room made cooler")

    @classmethod
    def names(cls, laptop):
        return list((cls.LAPTOP if laptop else cls.DESKTOP) + cls.ANY)

    @staticmethod
    def _col(rows, i, a, b):
        return [r[i] for r in rows if a <= r[0] < b and r[i] is not None]

    @classmethod
    def _avg(cls, rows, i, a, b, need=8):
        v = cls._col(rows, i, a, b)
        return sum(v) / len(v) if len(v) >= need else None

    @classmethod
    def _held(cls, rows, a, b):
        e = cls._avg(rows, 12, a, b)
        return e is not None and e < CoolingSmart.FULL

    @classmethod
    def effect(cls, rows, at, until, kind):
        """What changed after `at`, measured up to `until`: {tone: good / warn / same, part, dt (°C), dw (%), held, fan (%)};
        {"wait": True}: too early to say; None: there was nothing steady before it to compare with."""
        if at < cls.WAIT:
            return None
        old = [r for r in rows if r[0] < at]
        ups = [(CoolingSmart.slope(old, ti, at, 30), CoolingSmart.noise(old, ti, at, 30)) for p, ti, _, _ in cls.PARTS if kind in (p, "both")]
        ups = [x - n for x, n in ups if x is not None]
        if not ups or max(ups) > cls.RISE:
            return None
        if until - at < cls.SKIP + cls.LAST / 2:
            return {"wait": True}
        a0, b0 = max(at + cls.SKIP, until - cls.LAST), until + 0.01
        seen = []
        for part, ti, pi, fi in cls.PARTS:
            if kind not in (part, "both"):
                continue
            t0, t1 = cls._avg(rows, ti, at - cls.BEFORE, at), cls._avg(rows, ti, a0, b0)
            if t0 is None or t1 is None:
                continue
            w0, w1 = cls._avg(rows, pi, at - cls.BEFORE, at), cls._avg(rows, pi, a0, b0)
            f = next(((x, y) for x, y in ((cls._avg(rows, k, at - cls.BEFORE, at), cls._avg(rows, k, a0, b0)) for k in (fi, 6)) if x and y), None)
            seen.append({"part": part, "dt": round(t1 - t0, 1), "from": round(t0), "to": round(t1), "dw": round((w1 / w0 - 1) * 100, 1) if w0 and w1 else None,
                         "held": part == "cpu" and cls._held(rows, at - cls.BEFORE, at), "fan": round((f[1] / f[0] - 1) * 100) if f else None})
        if not seen:
            return None
        worst = max(seen, key=lambda x: x["dt"])        # both parts under load: one that got hotter counts first
        e = worst if worst["dt"] > CoolingSmart.SAME_TEMP else min(seen, key=lambda x: x["dt"])
        return dict(e, tone=cls._tone(e))

    @classmethod
    def _tone(cls, e):
        dt, dw, same = e["dt"], e["dw"], CoolingSmart.SAME_TEMP
        more, less = dw is not None and dw >= CoolingSmart.SAME_PCT, dw is not None and dw <= -CoolingSmart.SAME_PCT
        if dt < -same:
            return "same" if less or dw is None else "good"         # (cooler with less work, or with work nobody measured)
        if dt > same:
            return "same" if more or dw is None else "warn"
        if e["held"] and abs(dw or 0) >= cls.MORE:
            return "good" if dw > 0 else "warn"
        return "same"

    # ---- by itself
    @classmethod
    def look(cls, rows, kind):
        """The moment SPAN seconds before the last reading, if the PC cools clearly better since then; else None. Every
        block after it must be better than every block before it, with at least the same work, and the time before it must
        have been level: the warming up, a load that gave way or a jumping sensor never look like that."""
        now = rows[-1][0] if rows else 0
        at = now - cls.SPAN
        if at - cls.SPAN < cls.WAIT:
            return None
        blocks = lambda i, a: [cls._avg(rows, i, a + k * cls.BLOCK, a + (k + 1) * cls.BLOCK, 5) for k in range(cls.SPAN // cls.BLOCK)]
        mean = lambda v: sum(v) / len(v)
        good = False
        for part, ti, pi, _ in cls.PARTS:
            w0, w1 = blocks(pi, at - cls.SPAN), blocks(pi, at + 0.01)
            if kind not in (part, "both"):              # not under load: did it calm down just then?
                if None not in w0 + w1 and mean(w1) < mean(w0) - cls.OTHER:
                    return None
                continue
            t0, t1 = blocks(ti, at - cls.SPAN), blocks(ti, at + 0.01)
            if None in t0 + t1 + w0 + w1 or mean(w1) < mean(w0) * cls.LESS:
                return None
            if mean(t1) > mean(t0) + CoolingSmart.SAME_TEMP or mean(t0[:2]) - mean(t0[-2:]) > 1.5:      # one part got hotter / it was falling already
                return None
            if max(t1) < min(t0) and mean(t0) - mean(t1) >= cls.DROP:
                good = True
            elif (part == "cpu" and cls._held(rows, at - cls.SPAN, at) and min(w1) > max(w0) and mean(w1) >= mean(w0) * (1 + cls.MORE / 100)
                  and mean(w0[-2:]) <= mean(w0[:2]) * 1.02):
                good = True
        return round(at, 1) if good else None

    @classmethod
    def add_auto(cls, marks, rows, kind):
        """Looks at the last reading; adds a mark when there is something new to say. Close to a mark by hand it is that one's doing."""
        if sum(1 for m in marks if m.get("auto")) >= cls.MOST_AUTO:
            return
        at = cls.look(rows, kind)
        if at is None or any((m["at"] - 45 <= at <= m["at"] + 120) if not m.get("auto") else abs(at - m["at"]) < 120 for m in marks):
            return
        marks.append({"at": at, "auto": True, "name": ""})
        marks.sort(key=lambda m: m["at"])

    @classmethod
    def done(cls, marks, rows, kind):
        """The marks with what each of them did (up to the next one). One by itself that did not last is left out."""
        out, end = [], rows[-1][0] if rows else 0
        marks = sorted(marks, key=lambda m: m["at"])
        for i, m in enumerate(marks):
            if m["at"] > end:                                   # in the rest after the load
                out.append(dict(m, effect={"rest": True}))
                continue
            nxt = next((x["at"] for x in marks[i + 1:] if x["at"] > m["at"] + 5), end)
            e = cls.effect(rows, m["at"], min(nxt, end), kind)
            if m.get("auto") and (e or {}).get("tone") != "good":
                continue
            out.append(dict(m, effect=e))
        return out

    @classmethod
    def later(cls, x, rows, at, name, marks):
        """A mark put on a saved test: its kept chart (a reading every few seconds) joined by straight lines, one a second."""
        m, full = {"at": at, "auto": False, "name": name}, []
        for a, b in zip(rows, rows[1:]):
            n = max(1, round(b[0] - a[0]))
            for k in range(n):
                full.append([a[i] if k == 0 or a[i] is None or b[i] is None or isinstance(a[i], bool) else a[i] + (b[i] - a[i]) * k / n for i in range(len(a))])
        full += rows[-1:]
        if x.get("held"):                       # the kept chart does not say how much work the test gave: the result does
            for r in full:
                r[12] = min(r[12], CoolingSmart.FULL - 0.1)
        end = full[-1][0] if full else 0
        if at > end:
            return dict(m, effect={"rest": True})
        return dict(m, effect=cls.effect(full, at, min([y["at"] for y in marks if y["at"] > at + 5] + [end]), x.get("kind") or "cpu"))

    @staticmethod
    def changed(x):
        """Did somebody change the cooling in the middle of this test? Then it is not like the others. Fans that got
        faster by themselves are the PC's own work: that test stays comparable."""
        return any((m.get("effect") or {}).get("tone") in ("good", "warn") and (not m.get("auto") or (m["effect"].get("fan") or 0) < CoolingMarks.FAN)
                   for m in x.get("marks") or [])

    # ---- in words
    @classmethod
    def text(cls, m, live=False):
        """What a mark did, as one pair of texts."""
        e = m.get("effect")
        if e is None:
            return ["The PC was still warming up then, so its effect cannot be measured.", "کامپیوتر آن موقع هنوز داشت گرم می‌شد؛ پس اثرش را نمی‌شود اندازه گرفت."]
        if e.get("rest"):
            return ["The work was over then and the PC was cooling down, so there is nothing to measure.", "آن موقع کار تمام شده بود و کامپیوتر داشت خنک می‌شد؛ پس اثری برای اندازه گرفتن نیست."]
        if e.get("wait"):
            return ["Lmonitor is measuring what it does ...", "دارد اثرش را اندازه می‌گیرد …"] if live else \
                   ["The test ended too soon after it to measure its effect.", "آزمون خیلی زود بعد از آن تمام شد و اثرش اندازه گرفته نشد."]
        dt, dw, n = e["dt"], e["dw"], abs(e["to"] - e["from"])
        w = abs(round(dw or 0))
        if abs(dt) > CoolingSmart.SAME_TEMP:
            en, fa = "%d° %s than before" % (n, "hotter" if dt > 0 else "cooler"), "%d درجه %s از قبلش" % (n, "داغ‌تر" if dt > 0 else "خنک‌تر")
            if e["tone"] == "same" and dw is not None:
                en, fa = en + ", but with %d%% %s power" % (w, "more" if dw > 0 else "less"), fa + "، ولی با %d%% برق %s" % (w, "بیشتر" if dw > 0 else "کمتر")
            elif e["tone"] == "good" and w >= CoolingSmart.SAME_PCT:
                en, fa = en + ", even with %d%% more power" % w, fa + "، آن هم با %d%% برق بیشتر" % w
        elif e["tone"] != "same":
            en = "Same temperature, but it can use %d%% %s power: it cools %s" % (w, "more" if dw > 0 else "less", "better" if dw > 0 else "less well")
            fa = "همان دما، ولی با %d%% برق %s: یعنی %s خنک می‌کند" % (w, "بیشتر" if dw > 0 else "کمتر", "بهتر" if dw > 0 else "کمتر")
        else:
            en, fa = "No clear difference" + (" so far" if live else ""), "تفاوت روشنی نکرد" if not live else "فعلاً تفاوت روشنی نکرده"
        if (e.get("fan") or 0) >= cls.FAN:
            en, fa = en + ". The fans also got %d%% faster" % e["fan"], fa + ". فن‌ها هم %d%% تندتر شدند" % e["fan"]
        return [en + ".", fa + "."]

    @classmethod
    def view(cls, marks, live=False):
        """For the window: the marks with their words. title: None = its own name (m["name"])."""
        return [dict(m, id=m["at"], own=m.get("name") or "", tone=(m.get("effect") or {}).get("tone") or "none", text=cls.text(m, live),
                     title=["It cools better from here", "از اینجا بهتر خنک می‌شود"] if m.get("auto") and not m.get("name") else ["Your mark", "علامت تو"] if not m.get("name") else None)
                for m in marks]
