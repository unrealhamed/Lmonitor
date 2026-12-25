"""Lmonitor engine - what the overlays point at (1.43.0): is something off right now?

Part of lmonitor.engine. No window code lives here.

The overlays have one alarm: a soft orange on the one number that is off. "Off" is what the app already warns about
(Alerts: a very hot processor / graphics card at the user's own limits, RAM or VRAM almost full, FPS under half of
usual) and its measure of a Stutter (SessionSmart: a frame over twice the usual one, ten of them a minute). A kind of
warning the user switched off is not shown here either. Only real readings count."""
from collections import deque

from lmonitor.engine.base import Thresholds
from lmonitor.engine.sessions import Alerts, SessionSmart


class OverlayWatch:
    HOLD = {"c_temp": 3.0, "g_temp": 3.0, "g_hot": 3.0, "r_use": 3.0, "g_mem": 3.0, "fps": 1.0, "ft": 0.0}   # s before it counts
    LINGER = 3.0                # s it stays lit after it is over: long enough to be seen
    OPEN = 6.0                  # s the smart bar stays open to say it
    AGAIN = 60.0                # s before the same thing opens the bar again
    SMOOTH_MS = 1000.0 / 60     # a frame under this is no visible pause, however short the others are
    HITCH_SECS = 12.0           # SessionSmart.BAD_HITCH (10 a minute), looked at over the newest 12 s: 2 of them
    # key -> (the label, the plain word after its number): the first one that is off is named
    WORDS = {"c_temp": ("CPU", "hot"), "g_temp": ("GPU", "hot"), "g_hot": ("GPU", "hot"), "fps": ("", "dropped a lot"),
             "ft": ("Stutter", "short pauses"), "g_mem": ("VRAM", "almost full"), "r_use": ("RAM", "almost full")}
    GROUP = {"c_temp": "cpu", "g_temp": "gpu", "g_hot": "gpu", "g_mem": "gpu", "r_use": "ram", "fps": "fps", "ft": "fps"}

    def __init__(self):
        self.since, self.until = {}, {}         # key -> when it began / until when it is lit
        self.told = {}                          # key -> when the bar last opened for it
        self.fps_hist = deque(maxlen=120)       # (t, fps), once a second
        self.hitches = deque(maxlen=200)        # when a frame took much longer than the others
        self.frames_at = 0.0
        self.pid = None
        self.open_until, self.cause = 0.0, None

    def frames(self, pid, ms, now):
        """The game's newest frame times: which of them were short pauses."""
        if pid != self.pid:                     # another game, or none
            self.pid = pid
            self.hitches.clear()
            self.fps_hist.clear()
        if len(ms) >= 5:
            med = sorted(ms)[len(ms) // 2]
            for m in ms:
                if m > 2 * med and m > self.SMOOTH_MS:
                    self.hitches.append(now)
        while self.hitches and now - self.hitches[0] > self.HITCH_SECS:
            self.hitches.popleft()

    def look(self, vals, now, cpu_hot, gpu_hot, off=()):
        """vals: {c_temp, g_temp, g_hot, r_use, g_mem (used, all), fps}; any may be None. -> the keys that are off now."""
        on = set()

        def over(key, limit):
            v = vals.get(key)
            if v is not None and v >= limit:
                on.add(key)
        over("c_temp", cpu_hot)
        over("g_temp", gpu_hot)
        over("g_hot", Thresholds.TEMPS["hot"][0][0])
        over("r_use", Alerts.RAM_FULL)
        mem = vals.get("g_mem")
        if mem and mem[1] and mem[0] / mem[1] >= Alerts.VRAM_FULL:
            on.add("g_mem")
        fps = vals.get("fps")
        if fps is None:
            self.fps_hist.clear()
        else:
            if not self.fps_hist or now - self.fps_hist[-1][0] >= 1.0:
                self.fps_hist.append((now, fps))
            if Alerts.fell(self.fps_hist, fps, now):
                on.add("fps")
            if len(self.hitches) >= SessionSmart.BAD_HITCH * self.HITCH_SECS / 60.0:
                on.add("ft")
        on = {k for k in on if self.GROUP[k] not in off}
        for k in self.HOLD:
            if k in on:
                if now - self.since.setdefault(k, now) >= self.HOLD[k]:
                    self.until[k] = now + self.LINGER
            else:
                self.since.pop(k, None)
        lit = {k for k, t in self.until.items() if now < t}
        self.until = {k: self.until[k] for k in lit}
        self._tell(lit, now)
        return lit

    def _tell(self, lit, now):
        """The smart bar opens for a new cause, a few seconds, and closes again."""
        if now < self.open_until:
            return
        for k in self.WORDS:
            if k in lit and now - self.told.get(k, -1e9) >= self.AGAIN:
                self.cause, self.open_until = k, now + self.OPEN
                self.told[k] = now
                return
            if k in lit:
                self.told[k] = now              # still going on: it is not said again and again
        self.cause = None
