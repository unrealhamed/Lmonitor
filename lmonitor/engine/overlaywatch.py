"""Lmonitor engine - what the overlays point at (1.43.0): is a part very hot or completely busy right now?

Part of lmonitor.engine. No window code lives here.

The overlays have one alarm: a soft orange on the one number that is off. Only the parts of the PC count - their
temperature and their load, RAM and VRAM - never the FPS (user, 2026-12-25). Only real readings count, and a kind of
warning the user switched off (Hardware page) is not shown here either."""


class OverlayWatch:
    # From where the user should look. The overlay is a quiet hint, so it speaks before the Windows notification (alert_cpu /
    # alert_gpu) and before the part slows itself down: processors at 95 - 100 °C, graphics cards at 83 - 87 °C, their hot
    # spot at 105 - 110 °C. Lower would be lit in nearly every game on a laptop. A lower limit of the user's own wins.
    CPU_HOT, GPU_HOT, SPOT_HOT = 85, 80, 95     # °C
    BUSY, RAM_FULL, VRAM_FULL = 95, 90, 95      # %
    HOLD = 3.0                  # s it must last: no orange for one short peak
    BACK = 3                    # °C / % it must fall under the limit to be over: no blinking around the limit
    LINGER = 3.0                # s it stays lit after it is over: long enough to be seen
    OPEN = 6.0                  # s the smart bar stays open to say it
    AGAIN = 60.0                # s before the same thing opens the bar again
    # key -> the label before its number, the most important first: the first one that is off is named
    LABELS = {"c_temp": "CPU", "g_temp": "GPU", "g_hot": "GPU", "g_mem": "VRAM", "r_use": "RAM", "c_use": "CPU", "g_use": "GPU"}
    HEAT = ("c_temp", "g_temp", "g_hot")
    GROUP = {"c_temp": "cpu", "c_use": "cpu", "g_temp": "gpu", "g_hot": "gpu", "g_use": "gpu", "g_mem": "gpu", "r_use": "ram"}

    def __init__(self):
        self.since, self.until = {}, {}         # key -> when it began / until when it is lit
        self.told = {}                          # key -> when the bar last opened for it
        self.open_until, self.cause = 0.0, None

    @classmethod
    def limits(cls, cpu_hot=100, gpu_hot=100):
        """key -> its limit; cpu_hot / gpu_hot: the user's own limits for the Windows notifications."""
        return {"c_temp": min(cls.CPU_HOT, cpu_hot), "g_temp": min(cls.GPU_HOT, gpu_hot), "g_hot": cls.SPOT_HOT,
                "c_use": cls.BUSY, "g_use": cls.BUSY, "r_use": cls.RAM_FULL, "g_mem": cls.VRAM_FULL}

    @staticmethod
    def reading(key, vals):
        """The number that is compared and shown: °C or %; None = not read."""
        v = vals.get(key)
        if key == "g_mem":
            return 100.0 * v[0] / v[1] if v and v[1] and v[0] is not None else None
        return v

    def look(self, vals, now, cpu_hot=100, gpu_hot=100, off=()):
        """vals: {c_temp, g_temp, g_hot, c_use, g_use, r_use, g_mem (used, all)}; any may be None. -> the keys that are off."""
        for k, limit in self.limits(cpu_hot, gpu_hot).items():
            v = self.reading(k, vals)
            lit = now < self.until.get(k, 0.0)
            if v is None or self.GROUP[k] in off or v < limit - (self.BACK if lit else 0):
                self.since.pop(k, None)
                if self.GROUP[k] in off:
                    self.until.pop(k, None)
            elif lit or now - self.since.setdefault(k, now) >= self.HOLD:
                self.until[k] = now + self.LINGER
        self.until = {k: t for k, t in self.until.items() if now < t}
        lit = set(self.until)
        self._tell(lit, now)
        return lit

    def _tell(self, lit, now):
        """The smart bar opens for a new cause, a few seconds, and closes again. Heat does not wait for the end of a
        message about a busy part."""
        if now < self.open_until and (self.cause in self.HEAT or not lit & set(self.HEAT)):
            return
        for k in self.LABELS:
            if k in lit and now - self.told.get(k, -1e9) >= self.AGAIN:
                self.cause, self.open_until = k, now + self.OPEN
                self.told[k] = now
                return
            if k in lit:
                self.told[k] = now              # still going on: it is not said again and again
        if now >= self.open_until:
            self.cause = None
