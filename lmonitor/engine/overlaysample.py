"""Lmonitor engine - the sample numbers of the Overlay page's previews (1.41.1).

Part of lmonitor.engine. No window code lives here.

The previews on the Overlay page are fixed pictures: always the same numbers and the same lines, so nothing is
read, timed or drawn again while the page is open. The page says that they are samples. Backend.sample_bars() and
Backend.sample_huds() put them into the user's own choice of numbers, order, colours and charts. The overlay in a
game never uses anything from here."""
import math
from types import SimpleNamespace

GB = 1024 ** 3


class OverlaySample:
    # one moment of a game, in the form of Telemetry.snap (OverlayModel.from_snap makes the texts and warning colours)
    SNAP = {"g_use": 62, "g_temp": 68, "g_hot": 79, "g_pow": 115, "g_clk": 2310, "g_mem": (5.9, 12),
            "c_use": 35, "c_temp": 71, "c_pow": 58, "c_clk": 4200, "c_approx": False,
            "vm": SimpleNamespace(percent=31, used=9.8 * GB, total=32 * GB),
            "sw": SimpleNamespace(percent=12, used=1.9 * GB, total=16 * GB),
            "net_down": 1.2 * 1024 ** 2, "net_up": 180 * 1024}
    FRAMES = {"fps": ("144", None), "avg": ("Avg 139", None), "low": ("1%Low 118", None), "ft": ("6.9ms", None)}
    FANS = (("CPU", 2400), ("GPU", 2700))
    # chart -> (its number, how far the line moves around it)
    LINES = {"fps": (144, 13), "ft": (6.9, 1.1), "g_temp": (68, 4), "g_hot": (79, 5), "c_temp": (71, 8), "g_use": (62, 12),
             "c_use": (35, 12), "r_use": (31, 2), "g_pow": (115, 14), "c_pow": (58, 10), "CPU": (2400, 160), "GPU": (2700, 190)}

    @classmethod
    def fans_text(cls):
        return " · ".join("%s %d" % f for f in cls.FANS) + " rpm"

    @staticmethod
    def _wave(t, shift):
        """A calm line with small detail, -1..1; t: 0 = the left edge, 1 = the newest point."""
        return (0.50 * math.sin(6.3 * (1.3 * t + shift)) + 0.28 * math.sin(6.3 * (3.4 * t + 2.1 * shift))
                + 0.14 * math.sin(6.3 * (8.7 * t + 0.7 * shift)) + 0.08 * math.sin(6.3 * (19.1 * t + shift)))

    @classmethod
    def series(cls, key, n):
        """The drawn line of a chart: n points, the last one is the number beside it."""
        value, swing = cls.LINES[key]
        shift = 0.17 * (1 + list(cls.LINES).index("fps" if key == "ft" else key))
        end = cls._wave(1.0, shift)
        out = []
        for i in range(n):
            t = i / max(1, n - 1)
            w = cls._wave(t, shift) - end
            if key in ("fps", "ft"):                       # one short drop, seen in both lines
                w -= 1.6 * math.exp(-((t - 0.58) / 0.018) ** 2)
            out.append(value + swing * (-w if key == "ft" else w))
        return out

    @classmethod
    def frames(cls, secs=2.4):
        """Frame times (ms) of the bar's and the card's little graph, oldest first."""
        out, at = [], 0.0
        while at < secs * 1000:
            i, t = len(out), at / (secs * 1000)
            ms = 6.9 + 1.4 * cls._wave(t * 1.6, 0.3) + (0.35 if i % 3 == 0 else -0.15)
            if i in (96, 97, 214):                         # a few slower frames, as in a real game
                ms += 4.2
            out.append(round(ms, 2))
            at += ms
        return out
