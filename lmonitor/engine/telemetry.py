"""Lmonitor engine - Telemetry (the sampler), CPU load, card status, calm numbers and the overlay model.

Part of lmonitor.engine (split from engine.py in 1.40.4, nothing changed in behaviour).
No window code lives here."""
import ctypes
import re
import sys
import time
from collections import deque
from ctypes import wintypes
import psutil
from lmonitor.engine.base import Logger, Metrics, OverlayPresets, Theme, Thresholds
from lmonitor.engine.appinfo import AppInfo, SystemInfo, fmt_net, fmt_rate, fmt_size, fmt_value
from lmonitor.engine.network import NetworkReader, StorageReader
from lmonitor.engine.sensors import BatteryReader, SensorReader, battery_pct
from lmonitor.engine.diag import DiagAnalyzer


class Telemetry:
    """One place that reads everything the window shows and keeps history.

    sample() is called by the App only while the window is open on a page that
    needs live data, at the user's Refresh interval. Nothing runs otherwise.
    """
    HISTORY = 120                       # samples kept per chart
    CHARTS = ("g_use", "c_use", "r_use", "g_temp", "c_temp", "net_down",
              "net_up", "g_hot")
    ALL = {k: True for k in Metrics.KEYS}

    def __init__(self, host, cpu, gpu, memory):
        self.host, self.cpu, self.gpu, self.memory = host, cpu, gpu, memory
        self.load = CpuLoad()
        self.storage = StorageReader()
        self.network = NetworkReader()
        self.battery = BatteryReader()
        self.sensors = SensorReader(host, gpu)
        self.info = SystemInfo(host, gpu)
        self.history = {k: deque(maxlen=self.HISTORY) for k in self.CHARTS}
        self.snap = {}
        self.interval = 1.0
        self._last = 0.0
        self.driver_ok = lambda: True   # the App connects these two
        self.is_admin = lambda: True
        self.fan_source = None          # Backend.fan_list (the Sensors tab lists every fan it knows)

    # ---- sampling
    def set_interval(self, seconds):
        if seconds != self.interval:
            self.interval = float(seconds)
            for h in self.history.values():
                h.clear()  # samples of another interval would mislead

    def sample(self):
        self.info.start()
        now = time.time()
        if self._last and now - self._last > self.interval * 3 + 1:
            for h in self.history.values():
                h.append(None)  # the window was closed: show a gap
        self._last = now
        use, temp, pw, clk, mem = self.gpu.read(self.ALL)
        t, p, c, approx = self.cpu.read(True, True, True)
        self.network.read()
        down, up = self.network.total()
        self.storage.read()   # cached; read here so the window never waits
        vm, sw = self.memory.ram(), self.memory.swap()
        s = {"g_use": use, "g_temp": temp, "g_pow": pw, "g_clk": clk,
             "g_mem": mem, "g_fan": self.gpu.fan(), "g_hot": self.gpu.hot(),
             "c_use": self.load.read(), "c_temp": t, "c_pow": p, "c_clk": c,
             "c_approx": approx, "vm": vm, "sw": sw, "r_use": vm.percent,
             "net_down": down, "net_up": up}
        for k in self.CHARTS:
            self.history[k].append(s[k])
        self.snap = s
        return s

    # ---- text rows for the Hardware page
    # ("head", title) | ("row", label, value[, color]) | ("bar", label, value, frac)
    STOPPED = "not known (the sensor does not answer right now)"

    def _cpu_hint(self, v):
        if v is not None:
            return None
        if self.cpu.stale:
            return self.STOPPED
        if self.cpu.available and not self.driver_ok():
            return "not known (PawnIO is not installed)"
        if not self.cpu.available and getattr(self.host, "loading", False):
            return "reading..."
        if not self.cpu.available:
            return "not known (the sensor reader did not start)"
        return "n/a"

    def _gpu_vendor(self):
        v = self.gpu.vendor()
        if v == "other":
            return "Intel" if self.host.gpu_type.endswith("Intel") else "Unknown"
        return {"nvidia": "NVIDIA", "amd": "AMD"}[v]

    def rows_processor(self):
        s, h = self.snap, self.host
        name = h.cpu_name_raw or self.info.cpu_registry or "Unknown"
        low = name.lower()
        vendor = ("Intel" if "intel" in low else
                  "AMD" if ("amd" in low or "ryzen" in low) else "Unknown")
        phys, logical = psutil.cpu_count(logical=False), psutil.cpu_count()
        ct, cp, cc = s.get("c_temp"), s.get("c_pow"), s.get("c_clk")
        rows = [("head", "CPU"), ("row", "Model", name),
                ("row", "Vendor", vendor),
                ("row", "Cores", fmt_value(phys, "d")),
                ("row", "Threads", fmt_value(logical, "d")),
                ("row", "Usage", fmt_value(s.get("c_use"), ".0f", " %")),        # a busy part is no warning: no colour
                ("row", "Temperature", self._cpu_hint(ct) or f"{ct:.0f} °C",
                 Thresholds.temp(ct)),
                ("row", "Clock", fmt_value(cc, ".0f", " MHz")
                 + (" (Windows value)" if cc and s.get("c_approx") else "")),
                ("row", "Power", self._cpu_hint(cp) or f"{cp:.0f} W"),
                ("head", "GPU"), ("row", "Vendor", self._gpu_vendor()),
                ("row", "Model", pretty_name(self.gpu.display_name()) + (" Laptop" if "laptop" in self.gpu.display_name().lower() else "")      # another part than the desktop card
                 if self.gpu.display_name() else
                 (self.info.gpu_drivers[0][0] if self.info.gpu_drivers
                  else "Not detected")),
                ("row", "Driver", self._gpu_driver()),
                ("row", "Usage", fmt_value(s.get("g_use"), ".0f", " %")),
                ("row", "Temperature", self._gpu_hint(s.get("g_temp")) or fmt_value(s.get("g_temp"), ".0f", " °C"),
                 Thresholds.temp(s.get("g_temp"), "gpu")),
                ("row", "Hot spot", fmt_value(s.get("g_hot"), ".0f", " °C") if s.get("g_hot") is not None
                 else "n/a (not reported by this card)", Thresholds.temp(s.get("g_hot"), "hot")),
                ("row", "Clock", fmt_value(s.get("g_clk"), ".0f", " MHz")),
                ("row", "Power", fmt_value(s.get("g_pow"), ".0f", " W"))]
        mem = s.get("g_mem")
        rows.append(("row", "VRAM", f"{mem[0]:.1f} / {mem[1]:.1f} GB"
                     if mem else "n/a"))
        if s.get("g_fan") is not None:
            rows.append(("row", "Fan", f"{s['g_fan']:.0f} %"))
        return rows

    def _gpu_hint(self, v):
        return self.STOPPED if v is None and self.gpu.stale else None

    def _gpu_driver(self):
        inf = self.info
        if inf.nvidia_driver:
            return f"{inf.nvidia_driver} (NVIDIA)"
        if inf.gpu_drivers:
            return inf.gpu_drivers[0][1] or "n/a"
        return "reading..." if not inf.ready else "n/a"

    def rows_memory(self):
        s = self.snap
        vm, sw = s.get("vm"), s.get("sw")
        rows = [("head", "Memory (RAM)")]
        if vm is not None:
            rows += [("row", "Total", fmt_size(vm.total)),
                     ("row", "Used", fmt_size(vm.used)),
                     ("row", "Free", fmt_size(vm.available)),
                     ("bar", "Usage", f"{vm.percent:.0f} %", vm.percent / 100)]
        if sw is not None:
            rows.append(("row", "RAM reserve on the drive (page file)", "off" if not sw.total else
                         f"{fmt_size(sw.used)} of {fmt_size(sw.total)}"))
        return rows

    def rows_storage(self):
        rows = [("head", "Storage")]
        drives = self.storage.read()
        if not drives:
            rows.append(("row", "Drives", "n/a"))
        for d in drives:
            name = d["mount"].rstrip("\\") + (f"  {d['label']}" if d["label"]
                                              else "")
            disk = self.info.disk_for(d["mount"])
            kind = self.info.disk_kind(disk) if disk else ""
            rows.append(("bar", f"{name} ({d['fs']}{' · ' + kind if kind else ''})",
                         f"{fmt_size(d['used'])} used · {fmt_size(d['free'])} free"
                         f" of {fmt_size(d['total'])}", d["pct"] / 100))
        rows += self.rows_drive_health()
        return rows

    WEAR = ("remaining", "life", "spare", "percentage used", "wear",
            "written", "read", "power on", "power cycle")

    def rows_drive_health(self):
        """Health Windows reports + the wear / SMART values the drive exposes.

        Only what is really readable is shown; a drive that gives nothing
        says so (an empty value is never shown as "healthy")."""
        rows = [("row", " ", " "), ("head", "Drive health")]  # blank line first
        disks = self.info.disks
        if not disks:
            rows.append(("row", "Drives", "not known (Windows did not answer)"
                         if self.info.ready else "reading..."))
            return rows
        self.host.enable_extras()
        data = [x for x in self.sensors.read() if x[0] == "Storage"]
        colors = {"Healthy": Theme.C_OK, "Warning": Theme.YELLOW,
                  "Unhealthy": Theme.RED}
        for dk in disks[:6]:
            kind = self.info.disk_kind(dk)
            title = f"{dk['name'][:26]}" + (f" ({kind})" if kind else "")
            health = dk["health"] or "unknown"
            rows.append(("row", title, health, colors.get(health)))
            if dk["state"] and dk["state"] not in ("OK", "Unknown"):
                rows.append(("row", "  Status", dk["state"], Theme.YELLOW))
            mine = [x for x in data if dk["name"] and (
                dk["name"].lower() in x[1].lower() or x[1].lower() in dk["name"].lower())]
            shown = 0
            for kind_, hw, st, name, v in mine:
                if st == "Temperature" or any(w in name.lower() for w in self.WEAR):
                    unit = SensorReader.UNITS.get(st, "")
                    rows.append(("row", f"  {name[:26]}", f"{v:.0f}{unit}",
                                 Thresholds.temp(v, "drive") if st == "Temperature" else None))
                    shown += 1
            if not shown:
                rows.append(("row", "  Wear / SMART", "this drive does not say"))
        return rows

    def rows_network(self):
        rows = [("head", "Network")]
        net = self.network
        d, u = net.total()
        rows.append(("row", "Total", f"↓ {fmt_rate(d)}   ↑ {fmt_rate(u)}"))
        items = net.interfaces()
        # 1.29.0: the network cards themselves. Windows also lists every filter layer (QoS, WFP,
        # VPN drivers...) as an adapter of its own with the same traffic - those are counted, not listed
        real = [it for it in items if it[0] not in net.virtual]
        hidden = len(items) - len(real) if real else 0
        if not items:
            rows.append(("row", "Interfaces", "none connected"))
        for name, speed, down, up in (real or items):
            link = f"{speed} Mbit/s" if speed else "connection speed not known"
            rows.append(("head", f"{name[:36]}  ({link})"))
            rows.append(("row", "Speed", f"↓ {fmt_rate(down)}   ↑ {fmt_rate(up)}"))
        if hidden:
            rows.append(("head", "Other adapters"))
            rows.append(("row", "VPN and other virtual ones", f"{hidden} (not listed)"))
        return rows

    def rows_sensors(self):
        rows = [("head", "Battery")]
        b = self.battery.read()
        if b is None:
            rows.append(("row", "Battery", "none detected"))
        else:
            if b.power_plugged is None:
                state = "unknown"
            else:
                state = ("charging" if b.power_plugged and (battery_pct(b) or 0) < 100
                         else "fully charged" if b.power_plugged
                         else "on battery")
            left = ""
            if (not b.power_plugged and b.secsleft is not None
                    and b.secsleft >= 0):
                left = f" · {b.secsleft // 3600}h {b.secsleft % 3600 // 60}m left"
            pc = battery_pct(b)
            rows += [("bar", "Charge", (f"{pc:.0f} %" if pc is not None else "--") + f" ({state}){left}",
                      (pc or 0) / 100),
                     ("row", "Health", self._battery_health())]
        rows.append(("head", "Fans and sensors"))
        self.host.enable_extras()
        data = self.sensors.read()
        fan = self.snap.get("g_fan")
        if fan is not None:
            rows.append(("row", "GPU fan", f"{fan:.0f} %"))
        shown = 0
        for kind, hw, st, name, v in data:
            if st == "Fan":
                rows.append(("row", f"{name[:28]}", f"{v:.0f} RPM"))
                shown += 1
        if not shown and self.fan_source is not None:        # e.g. ASUS laptops' own fan driver
            try:
                for name, v in self.fan_source():
                    rows.append(("row", f"{name[:28]}", "--" if v is None else f"{v:.0f} RPM"))
                    shown += 1
            except Exception:
                Logger.error("sensors tab fans")
        if not shown and fan is None:
            rows.append(("row", "Fans", "not known (this PC does not tell)"))
        board = [x for x in data if x[0] in ("Motherboard", "SuperIO",
                                             "EmbeddedController", "Cooler")]
        temps = [x for x in board if x[2] == "Temperature"][:5]
        for kind, hw, st, name, v in temps:
            rows.append(("row", f"Board · {name[:24]}", f"{v:.0f} °C",
                         Thresholds.temp(v, "board")))
        for kind, hw, st, name, v in [x for x in data if x[0] == "Storage"
                                      and x[2] == "Temperature"][:4]:
            rows.append(("row", f"Drive · {hw[:18]}", f"{v:.0f} °C",
                         Thresholds.temp(v, "drive")))
        for kind, hw, st, name, v in [x for x in board
                                      if x[2] == "Voltage"][:4]:
            rows.append(("row", f"Voltage · {name[:22]}", f"{v:.2f} V"))
        if not board:
            why = ("open as administrator" if not self.is_admin() else
                   "not supported on this PC")
            rows.append(("row", "Motherboard sensors", f"n/a ({why})"))
        return rows

    def _battery_health(self):
        wmi = self.info.battery_wmi
        if wmi and wmi[0] > 0:
            return f"{wmi[1] / wmi[0] * 100:.0f} % of design capacity"
        for kind, hw, st, name, v in self.sensors.read():
            if kind == "Battery" and "Degradation" in name:
                return f"{100 - v:.0f} % of design capacity"
        return "n/a" if self.info.ready else "reading..."

    def rows_system(self):
        inf, h = self.info, self.host
        gpus = inf.gpu_drivers or ([(pretty_name(self.gpu.display_name()), "")]
                                   if self.gpu.display_name() else [])
        rows = [("head", "Windows"),
                ("row", "Version", inf.windows or ("reading..." if not inf.ready
                                                   else "n/a")),
                ("row", "Administrator rights", "yes" if self.is_admin() else "no"),
                ("head", "Hardware"),
                ("row", "CPU", h.cpu_name_raw or inf.cpu_registry or "n/a"),
                ("row", "Motherboard", h.board_name or "n/a")]
        for i, (name, drv) in enumerate(gpus[:3]):
            rows.append(("row", f"GPU {i + 1}", name[:40]))
            rows.append(("row", "  driver", drv or (
                inf.nvidia_driver if "nvidia" in name.lower() else "") or "n/a"))
        if inf.nvidia_driver:
            rows.append(("row", "NVIDIA driver", inf.nvidia_driver))
        rows += [("row", "PawnIO (reads the sensors)", "installed" if self.driver_ok()
                  else "missing"),
                 ("head", AppInfo.NAME),
                 ("row", "Version", AppInfo.VERSION),
                 ("row", "Python", sys.version.split()[0])]
        return rows


# =============================================================== CPU usage
class CpuLoad:
    """CPU usage of the whole PC in % since the last read (own counters per instance).

    Uses Windows' GetSystemTimes: one cheap call. (psutil.cpu_times() asks for every
    core and took 80 ms per call on a fully loaded 20-thread CPU.)"""

    last = None

    def __init__(self):
        self.prev = self._times()

    @staticmethod
    def _times():
        """-> (idle, busy + idle) in 100 ns units."""
        try:
            idle, kernel, user = wintypes.FILETIME(), wintypes.FILETIME(), wintypes.FILETIME()
            if ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel),
                                                     ctypes.byref(user)):
                v = lambda f: (f.dwHighDateTime << 32) | f.dwLowDateTime
                return v(idle), v(kernel) + v(user)        # kernel time includes idle time
        except Exception:
            pass
        t = psutil.cpu_times()
        return t.idle * 1e7, sum(t) * 1e7

    def read(self):
        cur = self._times()
        a, b = self.prev, cur
        self.prev = cur
        total = b[1] - a[1]
        idle = b[0] - a[0]
        if total <= 0 and self.last is None:        # asked right after it was made: wait for the next clock tick
            time.sleep(0.02)
            self.prev = self._times()
            total, idle = self.prev[1] - a[1], self.prev[0] - a[0]
        if total > 0:                   # asked twice within one clock tick: the value before, never a made-up 0
            self.last = max(0.0, min(100.0, (1 - idle / total) * 100))
        return self.last or 0.0


def pretty_name(raw):
    """'nvidia geforce rtx 3060 laptop gpu' -> 'GeForce RTX 3060' (short)."""
    if not raw:
        return "Not detected"
    fix = {"geforce": "GeForce", "rtx": "RTX", "gtx": "GTX", "radeon": "Radeon",
           "ryzen": "Ryzen", "gpu": "GPU", "core": "Core", "graphics": "Graphics",
           "iris": "Iris", "arc": "Arc", "xe": "Xe", "uhd": "UHD", "rx": "RX",
           "ti": "Ti", "super": "Super", "xt": "XT", "ultra": "Ultra"}
    drop = {"nvidia", "amd", "intel", "(r)", "(tm)", "cpu", "processor", "@",
            "laptop", "with"}
    words = []
    for w in raw.split():
        low = w.lower().replace("(r)", "").replace("(tm)", "")
        if not low or low in drop or low.endswith("ghz"):
            continue
        if low in fix:
            words.append(fix[low])
        elif any(ch.isdigit() for ch in low):
            up = low.upper()
            words.append(up[0].lower() + up[1:] if low[:2] in
                         ("i3", "i5", "i7", "i9") else up)
        else:
            words.append(low.capitalize())
    while words and words[-1] in ("GPU", "Graphics"):
        words.pop()  # "... Laptop GPU" -> model name only
    text = " ".join(words) or raw
    return text if len(text) <= 24 else text[:23].rstrip() + "…"


# =============================================================== Card status
class CardStatus:
    """Status word of a dashboard card (shared by every UI).

    Limits are Lmonitor's own choices (see SessionAnalyzer / DiagAnalyzer):
    hot = GPU 80 / CPU 90 C, warm = 10 C below, high load = 90 %,
    RAM warm >= 80 %, disk low < 20 % free, almost full < 10 % free.
    Missing data is "none" - never a guess.
    """

    @staticmethod
    def heat(use, temp, hot):
        if use is None and temp is None:
            return "none"
        if temp is not None and temp >= hot:
            return "hot"
        if use is not None and use >= 90:
            return "high"
        if temp is not None and temp >= hot - 10:
            return "warm"
        return "ok"

    @staticmethod
    def ram(use):
        return "none" if use is None else "high" if use >= 90 else \
            "warm" if use >= 80 else "ok"

    @staticmethod
    def disk(free_pct):
        return "full" if free_pct < DiagAnalyzer.CRIT_FREE_PCT else \
            "low" if free_pct < DiagAnalyzer.LOW_FREE_PCT else "ok"


# =============================================================== Overlay data
class CalmNumbers:
    """Numbers that follow the game at once and can still be read (1.40.0). Every reading (10 a second)
    counts. A number that stood for EVERY s changes with the next real difference: BIG away at once, MOVE
    away when two readings in a row say so (one hitch made 72 -> 69 -> 72 within 0.2 s: seen in a real
    game, not readable) - and the numbers next to it with it, so they belong together. After that it stands
    for EVERY s again (QUICK when the next difference is BIG too: the first reading after a drop still
    holds old frames). Smaller differences are averaged and shown every EVERY s. A number that comes or
    goes ("N/A") is shown at once."""
    EVERY, QUICK = 0.5, 0.2         # s
    MOVE, BIG = 0.03, 0.15          # part of the number on screen

    def __init__(self, steps):
        self.steps = steps              # key -> the smallest difference worth showing
        self.shown, self._sum, self._far = {}, {}, {}
        self._t = self._turn = 0.0      # the last change; the start of the readings that are averaged now

    def read(self, vals, now, newest=()):
        """vals: {key: number or None} -> the ones to show. newest: keys that are averages already."""
        moved = big = False
        for k, v in vals.items():
            old = self.shown.get(k)
            if v is None or old is None:
                self.shown[k] = v
                self._sum[k], self._far[k] = [] if v is None else [v], 0
                continue
            self._sum.setdefault(k, []).append(v)
            far = max(self.MOVE * abs(old), min(self.steps.get(k, 1.0), self.MOVE * 2 * abs(old)))
            way = 0 if abs(v - old) <= far else 1 if v > old else -1
            if way and abs(v - old) > self.BIG * abs(old):
                big = True
            elif way and way == self._far.get(k):
                moved = True
            self._far[k] = way
        stood = now - self._t
        moved = (moved or big) and not 0 <= stood < (self.QUICK if big else self.EVERY) - 0.02
        due = not 0 <= stood < self.EVERY - 0.02 and not 0 <= now - self._turn < self.EVERY - 0.02
        if moved or due:
            changed = False
            for k, xs in self._sum.items():
                old = self.shown.get(k)
                if not xs or old is None:
                    continue
                v = xs[-1] if moved or k in newest else sum(xs) / len(xs)
                if moved or abs(v - old) >= min(self.steps.get(k, 1.0), 0.05 * abs(old)):
                    changed = changed or v != old
                    self.shown[k] = v
                self._sum[k] = []
            self._turn = now
            if changed:
                self._t = now           # else: ready for the next real change, whenever it comes
        return {k: self.shown.get(k) for k in vals}


class OverlayModel:
    """What the overlay bar shows: text + color per item, no drawing.

    Both the Tk bar and the Qt bar use this. ``color`` is a Thresholds color,
    or None for "normal" (the UI then uses the user's value color).
    """

    def __init__(self, settings, cpu, gpu, memory, fps):
        self.settings = settings
        self.cpu, self.gpu, self.memory, self.fps = cpu, gpu, memory, fps
        self.network = NetworkReader()      # its own counters
        self.fan_source = None              # Backend.fan_list: [(name, rpm or None)]

    @staticmethod
    def fan_label(name):
        """'CPU Fan' -> 'CPU', 'Fan #2' -> '#2', 'GPU fan 2' -> 'GPU 2': short, still telling."""
        n = re.sub(r"(?i)\bfans?\b", "", str(name)).strip(" :-_")
        return re.sub(r"\s+", " ", n) or str(name)

    def fans_text(self):
        """The bar's fan item: every fan with its speed ('CPU 2400 · GPU 2700 rpm'); a fan whose
        sensor gave no value now shows '--'; no fans reported: 'N/A'."""
        fans = self.fan_source() if self.fan_source else []
        if not fans:
            return "N/A"
        parts = ["%s %s" % (self.fan_label(n), "--" if r is None else "%d" % round(r)) for n, r in fans]
        return " · ".join(parts) + " rpm"

    # 1.31.2: the Card design shows a fixed set (no choosing): FPS + frame time + its line, CPU / GPU
    # temperature and load, RAM used. These are read whatever the bar's own choice is.
    CARD_KEYS = ("fps", "ft", "graph", "c_temp", "c_use", "g_temp", "g_use", "r_use", "r_amt")
    CARD_SHOW = dict.fromkeys(Metrics.KEYS, False)
    CARD_SHOW.update(dict.fromkeys(CARD_KEYS, True))

    @property
    def show(self):
        """What is read: the user's items for the bar; the fixed set for the card."""
        if self.settings.get("ov_design") == "card":
            return self.CARD_SHOW
        # 1.43.0: the Simple bar has its 1% Low beside the FPS
        return dict(self.settings.show, low=True) if self.simple else self.settings.show

    @property
    def simple(self):
        """Is the bar the Simple one (the smart bar)?"""
        return self.settings.get("ov_design") != "card" and OverlayPresets._bar_look(self.settings.data) == "minimal"

    def need(self):
        """group name -> is any item of it switched on"""
        show = self.show
        return {g: any(show.get(k) for k, _, _ in items)
                for g, items in Metrics.GROUPS}

    _calm = None
    CALM = {"fps": 1.0, "avg": 1.0, "low": 1.0, "ft": 0.0}      # frames a second worth a new number
    _calm_of = None
    FAST = 0.5      # s; 1.30.1: the graphics card / network readings while a game draws (see system)
    CPU_FAST = 1.0  # s; 1.31.0: the CPU sensors while a game draws and the bar shows them

    def system(self, need=None, fast=False):
        """GPU / CPU / RAM / NET items -> {key: (text, color|None)}.
        fast (a game draws, the bar shows it): the NVIDIA card and the network are read every FAST s
        instead of every second, so the bar is never more than about half a second behind."""
        show = self.show
        need = self.need() if need is None else need
        out = {}
        if fast:
            try:
                if need.get("GPU") and self.gpu.available and not self.gpu._lhm:   # NVML only: cheap
                    self.gpu._reader().poke(self.FAST)
                if need.get("NET"):
                    self.network._bg.poke(self.FAST)
                # 1.31.0: the CPU sensors stayed at the game pace (every 2 s): a CPU temperature,
                # power or clock in the bar could be 2 s old. While the bar shows one of them they
                # are read every CPU_FAST s (one visit of the CPU cores per second, as outside a game).
                if (need.get("CPU") and getattr(self.cpu, "available", False)
                        and any(show.get(k) for k in ("c_temp", "c_pow", "c_clk"))):
                    self.cpu._bg.poke(self.CPU_FAST)
            except Exception:
                Logger.error("overlay fast readings")
        if need.get("GPU"):
            use, temp, pw, clk, mem = self.gpu.read(show)
            out["g_use"] = (f"{use:.0f}%" if use is not None else "--", Thresholds.use(use, "gpu"))
            out["g_temp"] = (f"{temp:.0f}°C" if temp is not None else "--", Thresholds.temp(temp, "gpu"))
            if show.get("g_hot"):
                hot = self.gpu.hot()
                out["g_hot"] = (f"{hot:.0f}°C" if hot is not None else "--", Thresholds.temp(hot, "hot"))
            out["g_pow"] = (f"{pw:.0f}W" if pw is not None else "--", None)
            out["g_clk"] = (f"{clk:.0f}MHz" if clk is not None else "--", None)
            if mem is not None:
                out["g_mem"] = (f"{mem[0]:.1f}/{mem[1]:.0f}GB",
                                Thresholds.use(mem[0] / mem[1] * 100, "mem"))
            else:
                out["g_mem"] = ("--", None)
        if need.get("CPU"):
            if show["c_use"]:
                v = self.cpu.usage()
                out["c_use"] = (f"{v:.0f}%", Thresholds.use(v, "cpu"))
            if show["c_temp"] or show["c_pow"] or show["c_clk"]:
                t, p, c, approx = self.cpu.read(show["c_temp"], show["c_pow"],
                                                show["c_clk"])
                out["c_temp"] = (f"{t:.0f}°C" if t is not None else "--", Thresholds.temp(t))
                out["c_pow"] = (f"{p:.0f}W" if p is not None else "--", None)
                out["c_clk"] = ((f"{'~' if approx else ''}{c:.0f}MHz"
                                 if c is not None else "--"), None)
        if need.get("RAM"):
            if show["r_use"] or show["r_amt"]:
                vm = self.memory.ram()
                out["r_use"] = (f"{vm.percent:.0f}%", Thresholds.use(vm.percent, "mem"))
                out["r_amt"] = (f"{vm.used / 1024**3:.1f}/{vm.total / 1024**3:.0f}GB", None)
            if show["r_swap"]:
                sw = self.memory.swap()
                if sw.total:
                    out["r_swap"] = (f"Swap {sw.percent:.0f}% {sw.used / 1024**3:.1f}GB",
                                     Thresholds.use(sw.percent, "mem"))
                else:
                    out["r_swap"] = ("Swap off", None)
        if need.get("FAN"):
            try:
                out["fans"] = (self.fans_text(), None)
            except Exception:
                Logger.error("overlay fans")
                out["fans"] = ("--", None)
        if need.get("NET"):
            self.network.read()
            down, up = self.network.total()
            unit = self.settings["net_unit"]
            out["n_down"] = ("↓ " + fmt_net(down, unit), None)
            out["n_up"] = ("↑ " + fmt_net(up, unit), None)
        return out

    def from_snap(self, s):
        """The same texts out of the window's own readings (Telemetry.snap), nothing is read here: for the previews of
        the presets that are not chosen - system() reads only what the chosen one shows. Missing ones are left out."""
        out = {}

        def put(k, v, text, color=None):
            if v is not None:
                out[k] = (text(v), color)
        n = lambda unit: lambda v: f"{v:.0f}{unit}"
        put("g_use", s.get("g_use"), n("%"), Thresholds.use(s.get("g_use"), "gpu"))
        put("g_temp", s.get("g_temp"), n("°C"), Thresholds.temp(s.get("g_temp"), "gpu"))
        put("g_hot", s.get("g_hot"), n("°C"), Thresholds.temp(s.get("g_hot"), "hot"))
        put("g_pow", s.get("g_pow"), n("W"))
        put("g_clk", s.get("g_clk"), n("MHz"))
        mem = s.get("g_mem")
        put("g_mem", mem, lambda m: f"{m[0]:.1f}/{m[1]:.0f}GB", Thresholds.use(mem[0] / mem[1] * 100, "mem") if mem else None)
        put("c_use", s.get("c_use"), n("%"), Thresholds.use(s.get("c_use"), "cpu"))
        put("c_temp", s.get("c_temp"), n("°C"), Thresholds.temp(s.get("c_temp")))
        put("c_pow", s.get("c_pow"), n("W"))
        put("c_clk", s.get("c_clk"), lambda v: f"{'~' if s.get('c_approx') else ''}{v:.0f}MHz")
        vm, sw, unit = s.get("vm"), s.get("sw"), self.settings["net_unit"]
        if vm:
            put("r_use", vm.percent, n("%"), Thresholds.use(vm.percent, "mem"))
            put("r_amt", vm, lambda v: f"{v.used / 1024**3:.1f}/{v.total / 1024**3:.0f}GB")
        if sw:
            put("r_swap", sw, lambda v: f"Swap {v.percent:.0f}% {v.used / 1024**3:.1f}GB" if v.total else "Swap off", Thresholds.use(sw.percent, "mem") if sw.total else None)
        put("n_down", s.get("net_down"), lambda v: "↓ " + fmt_net(v, unit))
        put("n_up", s.get("net_up"), lambda v: "↑ " + fmt_net(v, unit))
        return out

    CARD_GRAPH_SECS = 2.0   # s of frames in the Card's frame-time graph (1.31.5: a fixed time scale)

    shown_frames = None             # (time.monotonic(), FPS, frame time in ms) of the newest reading

    def frames(self, want_graph, graph_secs=None):
        """FPS items -> ({key: (text, color|None)}, graph list | None).
        graph is None when there is nothing to draw. graph_secs: see FpsMonitor.snapshot; the
        items then also hold "__graph_gap" (s)."""
        data = self.fps.snapshot(want_graph, graph_secs + 0.3) if graph_secs else self.fps.snapshot(want_graph)
        if data is None:
            self._calm, self.shown_frames = None, None
            return ({"fps": ("N/A", None), "avg": ("Avg N/A", None),
                     "low": ("1%Low N/A", None), "ft": ("-- ms", None)}, None)
        fps, avg, low, ft, graph = data
        pid = getattr(self.fps, "_target", None)
        if self._calm is None or pid != self._calm_of:      # another program: its numbers at once
            self._calm, self._calm_of = CalmNumbers(self.CALM), pid
        # "ft" is the same FPS without a smallest step (the frame time stood still while the FPS moved by
        # less than 1: at 30 FPS more than a millisecond, at 1 FPS for ever)
        c = self._calm.read({"fps": fps, "ft": fps, "avg": avg, "low": low}, time.monotonic(), newest=("avg", "low"))
        fps, avg, low = c["fps"], c["avg"], c["low"]
        ft = 1000.0 / c["ft"] if c["ft"] else ft
        self.shown_frames = (time.monotonic(), fps, ft)     # the graph overlays show the same two numbers
        items = {"fps": (f"{fps:.0f}", None), "avg": (f"Avg {avg:.0f}", None),
                 "low": (f"1%Low {low:.0f}" if low else "1%Low --", None),
                 "ft": (f"{ft:.1f}ms" if ft else "-- ms", None)}
        if graph_secs and graph is not None:
            items["__graph_gap"] = getattr(self.fps, "graph_gap", 0.0)
            items["__graph_ms"] = getattr(self.fps, "graph_ms", 0.0)
        return items, graph

