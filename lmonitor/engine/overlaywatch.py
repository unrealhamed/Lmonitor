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
    BACK = {"c_temp": 5, "g_temp": 5, "g_hot": 5, "c_use": 10, "g_use": 10, "r_use": 3, "g_mem": 3}
    # °C / % under the limit where it is normal again: the warning stays until then and does not come and go around the limit
    LINGER = 3.0                # s it stays lit after that
    AT_ONCE = ("r_use", "g_mem")        # memory does not swing: once it was freed, a normal number is not orange for 3 s more
    GROUP = {"c_temp": "cpu", "c_use": "cpu", "g_temp": "gpu", "g_hot": "gpu", "g_use": "gpu", "g_mem": "gpu", "r_use": "ram"}
    # what the bar shows of a part while it is off: its load and its temperature side by side
    PAIR = {"CPU": ("c_use", "c_temp"), "GPU": ("g_use", "g_temp"), "RAM": ("r_use",)}

    def __init__(self):
        self.since, self.until = {}, {}         # key -> when it began / until when it is lit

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
            if v is None or self.GROUP[k] in off or v < limit - (self.BACK[k] if lit else 0):
                self.since.pop(k, None)
                if self.GROUP[k] in off or (v is not None and k in self.AT_ONCE):
                    self.until.pop(k, None)
            elif lit or now - self.since.setdefault(k, now) >= self.HOLD:
                self.until[k] = now + self.LINGER
        self.until = {k: t for k, t in self.until.items() if now < t}
        return set(self.until)
