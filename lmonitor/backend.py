"""Headless Lmonitor backend: the engine without any window.

A UI (Qt today) creates one Backend, calls ``sample()`` from a worker thread
and reads plain dictionaries from ``dashboard()``. Nothing here imports a UI
toolkit, and nothing here blocks on the UI thread's behalf.
"""
import getpass
import json
import os
from collections import deque
import math
import platform
import re
import threading
import time
import zlib
import psutil
from copy import deepcopy

from lmonitor.graphs import GraphHistory
from lmonitor.hardware.hw_ident import gpu_vendor
from lmonitor.engine import (AppInfo, ProgramReport, ProgramWatch, never_game, GameOptions, Missing, CoolingTest, CoolingSmart, CoolingMarks, CoolingView, CoolingWhy, Precheck, power_mode, process_usage, FmaKernel, on_battery, PartGrades, PartsHistory, BatteryReader, ErrorReport, battery_pct, interface_table, SlowdownCheck, BackgroundReader, CardStatus, ChangeLog, CpuLoad, Hud, SafeMode, Optimizer, Reports, SessionRecorder,
                             SessionStore, SessionView, Storage, fmt_size, pretty_name, Metrics, OverlayModel, CpuReader, DiagAnalyzer,
                             DiagRunner, FpsMonitor, GpuReader, LibreHardwareHost,
                             Logger, MemoryReader,
                             ScanStore, SessionAnalyzer, Settings, Telemetry,
                             Theme, WinApi, GameSettings, fmt_net, OverlayPresets, NetUsage, NetMeter, WhatsNew,
                             Alerts, SessionReport, SessionSmart, windows_build, Paths, Baseline, CalmNumbers, Insights, AsusFans, CoolingTrend,
                             DriveTemps, OverlaySample, OverlayWatch)

HW_TABS = (("CPU / GPU", "rows_processor"), ("Memory", "rows_memory"),
           ("Storage", "rows_storage"), ("Network", "rows_network"),
           ("Sensors", "rows_sensors"), ("System", "rows_system"))
HIST = 62            # samples for a sparkline: 60 shown + the ones sliding in and out


class Backend:
    def __init__(self):
        self.settings = Settings()
        self.host = LibreHardwareHost()
        self.cpu = CpuReader(self.host)
        self.gpu = GpuReader(self.host)
        self.memory = MemoryReader()
        self.fps = FpsMonitor()
        self.graphs = GraphHistory()
        self.scanner = DiagRunner(ScanStore())
        self.telemetry = Telemetry(self.host, self.cpu, self.gpu, self.memory)
        self.telemetry.set_interval(self.settings["refresh"])
        self.telemetry.is_admin = lambda: WinApi.admin
        self.telemetry.driver_ok = lambda: True   # the UI may replace this
        self.telemetry.fan_source = lambda: self.fan_list()
        self.overlay_model = OverlayModel(self.settings, self.cpu, self.gpu,
                                          self.memory, self.fps)
        self.overlay_model.fan_source = lambda: self.fan_list(fast=True)
        self._fl_memo = {}
        self._graph_fan_t = 0.0             # read time of the fan speeds last put in the history
        self.session_store = SessionStore()
        self.session_store.clear_live()
        self.change_log = ChangeLog()
        self.optimizer = Optimizer(self.change_log)
        self.storage = Storage(self.change_log)
        self.reports = Reports(self.scanner.store, self.session_store, self.change_log)
        self.reports.system = self.report_system
        self.sessions = SessionRecorder(self.fps, self.cpu, self.gpu, self.session_store)
        self.sessions.extra = self.session_extra
        self.sessions.on_title = self.learn_title       # 1.41.1: the game's own name from its file
        self.watch = ProgramWatch(self.fps, self.cpu, self.gpu, self.session_store, self.sessions)      # 1.42.0: a program the person picked
        self.watch.extra, self.watch.on_title = self.session_extra, self.learn_title
        self.alerts = Alerts()
        self.slowdown = SlowdownCheck()     # PC check: "is something slowing my PC right now?"
        self.baseline = Baseline()
        self.cooling_trend = CoolingTrend()          # 1.40.4: cooling.json, see engine.CoolingTrend
        self.parts_history = PartsHistory()          # 1.41.0: one point a day for the PC check trends
        self._cooling = None
        self._ins, self._ins_t, self._base_t = None, 0.0, 0.0
        self.game, self._game_cand = None, None     # (pid, name) of the game that runs now
        self._sys_cache, self._sys_t, self._fps_try = {}, 0.0, 0.0
        # graph overlay: its own short history (5 min at most, 4 readings/s in real time)
        self.hud_hist = GraphHistory(keys=self.HUD_KEYS, keep=330)
        self._hud_t, self._hud_live = 0.0, {}
        self._hud_fan_t = 0.0
        # (_hud_snap: the once-a-second reading last put in the history; _hud_load: CPU usage
        # with counters of its own, read 4 a second in real time - both class defaults below)
        self.net_meter = NetMeter()         # own count, once a minute (started by the UI)
        self.net_usage = NetUsage(self.net_meter)   # Windows' records: read only when its view is open

    # ---- "Your PC" Home page: which parts this computer has (hardware_layout.py)
    _layout, _layout_busy = None, False

    LAYOUT_FILE = "hardware_layout.json"           # 1.40.1: the last full reading, in %APPDATA%\\Lmonitor
    LAYOUT_DAYS = 7                                # older than this: shown, and read again quietly

    def hardware_layout(self):
        """The parts to draw, or {"ready": False} while detection runs (once, in the background:
        Windows' inventory + what SystemInfo reads; the window never waits). 1.40.1: the last full
        reading is kept on disk and opens the drawing at once at the next start; it is read again
        when Lmonitor was updated, when the memory size changed, after LAYOUT_DAYS days, or when
        asked (relayout(): Settings > Read my PC again)."""
        if self._layout is None and not self._layout_busy:
            saved = self._layout_load()
            if saved is not None:
                self._layout = saved
                if time.time() - (saved.get("saved") or 0) > self.LAYOUT_DAYS * 86400:
                    self.relayout()
            else:
                self._layout_read()
        return self._layout or {"ready": False}

    def relayout(self):
        """Read the hardware again (a part was changed or added). The drawing that is there stays
        until the new reading is ready ("again": the window keeps asking)."""
        if self._layout_busy:
            return
        if self._layout is not None:
            self._layout = dict(self._layout, again=True, refreshing=True)
        self._layout_read()

    @staticmethod
    def _parts(lay):
        """What identifies the parts (to tell whether a new reading found a change)."""
        lay = lay or {}
        return json.dumps([lay.get("kind"), (lay.get("cpu") or {}).get("name"), (lay.get("gpu") or {}).get("name"),
                           (lay.get("gpu") or {}).get("integrated"), (lay.get("ram") or {}).get("sticks"),
                           [(d.get("model"), d.get("size_gb")) for d in lay.get("drives") or []],
                           (lay.get("system") or {}).get("board"), bool(lay.get("battery"))], sort_keys=True, default=str)

    @staticmethod
    def _maps():
        """Tells one edition of the drawings from another: a saved reading carries its laptop's drawing with it."""
        from lmonitor.hardware import hardware_layout as hl
        return zlib.crc32(json.dumps(hl.load_chassis(), sort_keys=True).encode("utf-8"))

    def _layout_path(self):
        return os.path.join(Paths.CFG_DIR, self.LAYOUT_FILE)

    def _layout_load(self):
        """The saved reading, or None when it is not usable."""
        try:
            with open(self._layout_path(), encoding="utf-8") as f:
                d = json.load(f)
            lay = d.get("layout")
            if (d.get("app") != AppInfo.VERSION or d.get("maps") != self._maps() or not isinstance(lay, dict) or lay.get("kind") not in ("laptop", "desktop")
                    or lay.get("failed") or not lay.get("complete")):
                return None
            if (lay.get("ram") or {}).get("total_gb") != round(psutil.virtual_memory().total / 1024 ** 3):
                return None                     # memory was added or taken out
            lay = dict(lay, saved=d.get("saved"), cached=True)
            lay.pop("again", None)
            lay.pop("refreshing", None)
            return lay
        except Exception:
            return None

    def _layout_save(self, lay):
        try:
            p = self._layout_path()
            os.makedirs(os.path.dirname(p), exist_ok=True)
            keep = {k: v for k, v in lay.items() if k not in ("again", "refreshing", "cached", "changed")}
            with open(p + ".tmp", "w", encoding="utf-8") as f:
                json.dump({"app": AppInfo.VERSION, "maps": self._maps(), "saved": lay.get("saved"), "layout": keep}, f)
            os.replace(p + ".tmp", p)
        except Exception:
            Logger.error("your pc: save")

    def _layout_read(self):
        self._layout_busy = True
        before = self._layout
        import threading

        def work():
            from lmonitor.hardware import hardware_layout as hl
            try:
                inf = self.telemetry.info
                inf.start()
                inv = hl.inventory()
                t0 = time.monotonic()
                while not inf.ready and time.monotonic() - t0 < 60:
                    time.sleep(0.25)
                lay = hl.build(inv, inf, self.host, self.gpu)
                Logger.note("your pc", lay["summary"])
                if not inv.get("ok"):
                    # WMI did not answer in time (old / busy PC): show what is known now,
                    # ask once more with more time, then fill in the rest
                    if before is None:
                        self._layout = dict(lay, again=True)
                    inv2 = hl.inventory(90)
                    if inv2.get("ok"):
                        inv = inv2
                        lay = hl.build(inv2, inf, self.host, self.gpu)
                        Logger.note("your pc", "read again: " + lay["summary"])
                lay["complete"] = bool(inv.get("ok"))
                lay["saved"] = time.time()
                if before is not None:
                    lay["changed"] = self._parts(before) != self._parts(lay)
                if lay["complete"] or before is None:
                    self._layout = lay
                    if lay["complete"] and lay.get("kind") in ("laptop", "desktop"):
                        self._layout_save(lay)
                else:                           # a re-read that failed keeps the drawing there was
                    self._layout = dict(before, again=False, refreshing=False, failed_again=True)
            except Exception:
                Logger.error("your pc: detect")
                self._layout = ({"ready": True, "kind": "unknown", "failed": True} if before is None
                                else dict(before, again=False, refreshing=False, failed_again=True))
            self._layout_busy = False
        threading.Thread(target=work, name="hardware layout", daemon=True).start()

    # live readings of the parts, only while the Your PC page is open (set by the window)
    yourpc_open = False
    _yp_io, _yp_io_t = None, 0.0
    _fan_top = 0.0          # the fastest any fan turned since the start (the end of PC check's fan bars may not be under it)
    _fan_max = {}           # sensor fan -> the highest RPM seen this run (a fan that turned once is real)
    _fan_memo = {}          # fan channels: highest speed seen, which channels agree (hw_ident.fan_channels)

    def fan_full(self):
        """The top of every fan chart: the usual full speed, or more when these fans were seen faster (PartGrades.fan_scale,
        the rule of PC check). A scale that ended just over the line made a slow fan look like full speed."""
        if self._fan_laptop is None:
            try:                                    # once: the tests keep how fast the fans have been
                self._fan_top = max([self._fan_top] + [x.get("fan_max") or 0 for x in self.cooling_test.load_all()])
                self._fan_laptop = self.has_battery()
            except Exception:
                self._fan_laptop = False
        kind = (self._layout or {}).get("kind")
        return PartGrades.fan_scale([self._fan_top], kind == "laptop" if kind in ("laptop", "desktop") else self._fan_laptop)
    _fan_laptop = None      # asked once, until the parts are known

    ram_open = False        # the RAM is open on Home: only then the programs are looked at
    _ram_by, _ram_t, _ram_names = None, 0.0, {}

    def _ram_share(self):
        """Who holds the memory: [{name, gb, game}], the running game first, then the biggest other programs (two at most; every
        process of a program counted together). None = not looked at: the RAM is not open, or a game with anti-cheat runs."""
        if not self.ram_open or self.safe_active:
            self._ram_by = None
            return None
        now = time.time()
        if self._ram_by is not None and now - self._ram_t < 3:
            return self._ram_by
        from lmonitor.engine.watch import program_name
        self._ram_t = now
        use = process_usage(True)
        play = use[self.game[0]][0] if self.game and self.game[0] in use else ""
        by = {}
        for pid, (name, _cpu, _ws, _io, own) in use.items():
            if pid > 4 and name:
                e = by.setdefault(name.lower(), [0, 0, pid, name])
                e[0] += own
                if own > e[1]:
                    e[1], e[2] = own, pid
        out = []
        if play:
            out.append({"name": self.game_name(play), "gb": by[play.lower()][0] / 1024 ** 3, "game": True})
        skip = SessionRecorder.SKIP_APPS | {play.lower(), "memory compression", "registry", "svchost.exe"}
        for low, e in sorted(by.items(), key=lambda q: -q[1][0]):
            if len(out) == 2 or e[0] < 100 * 1024 ** 2:
                break
            if low in skip:
                continue
            if low not in self._ram_names:
                try:
                    self._ram_names[low] = program_name(psutil.Process(e[2]).exe())
                except Exception:               # a protected program: its file's name
                    self._ram_names[low] = os.path.splitext(e[3])[0]
            out.append({"name": self._ram_names[low], "gb": e[0] / 1024 ** 3, "game": False})
        self._ram_by = out
        return out

    def yourpc_live(self):
        """The numbers the Your PC page puts on the parts - real readings or None, never a guess.
        Runs on the sampler thread (the sensor library may be loaded here the first time)."""
        tel, s = self.telemetry, self.telemetry.snap
        try:
            self.host.enable_extras()               # drive / board / battery sensors
        except Exception:
            Logger.error("your pc: extras")
        sens = tel.sensors.read()
        fans, gfans, temps, bat_rate, bat_extra = [], [], {}, None, {}
        psu = None                                  # a power supply that reports itself (rare)
        seen = self._fan_max
        for kind, name, st, sn, v in sens:
            if kind == "Psu":
                psu = self._psu_reading(psu, name, st, sn, v)
                continue                            # its fan is not a case fan
            if st == "Fan":
                key = "%s/%s/%s" % (kind, name, sn)
                if v and v > 0:
                    seen[key] = max(seen.get(key, 0), v)
                elif key not in seen:
                    seen[key] = 0           # a header that has not turned (yet): no fan, or stopped
                if seen[key] > 0 and v is not None and kind.startswith("Gpu"):      # 0 = stopped now
                    gfans.append(round(v))
            elif kind == "Storage" and st == "Temperature" and name not in temps:
                temps[name] = v
            elif kind == "Battery":
                # the battery's own readings (LibreHardwareMonitor): mWh capacities, the rate in W.
                # 0 is a real reading (plugged in and full: nothing flows); a missing sensor stays None
                if st == "Power" and v is not None:
                    bat_rate = abs(v)            # signed below from the plug (the sensor's name says both)
                elif st == "Energy" and v:
                    key = {"remaining capacity": "remaining_wh", "fully-charged capacity": "full_wh",
                           "designed capacity": "design_wh"}.get(sn.lower())
                    if key:
                        bat_extra[key] = round(v / 1000, 1)
                elif st == "Voltage" and v:
                    bat_extra["volts"] = round(v, 2)
                elif st == "Level" and "degradation" in sn.lower() and v is not None:
                    bat_extra["health"] = round(100 - v)
        # 1.41.1: the speeds come from fan_list, the one source of every page and overlay (this page read them by
        # itself, and showed 0 for a sensor that gave no value)
        fl = [(n, r) for n, r in self.fan_list() if r is not None and not (gfans and n.startswith("GPU fan"))]
        fans, fan_names, asus = [r for _, r in fl], [], None
        if self._fl_asus:                       # ASUS laptops' own driver names them "CPU" / "GPU"
            asus = [n for n, _ in AsusFans.fans()]
            fan_names = [n[:-4] for n, _ in fl]
        try:
            from lmonitor.hardware.hw_ident import fan_census
            hl = self._layout or {}
            fan_info = fan_census(asus=asus, nvml_fans=(hl.get("gpu") or {}).get("fans"),
                                  sensor_fans={k: v for k, v in seen.items()},
                                  acpi_devices=(hl.get("fans") or {}).get("acpi", 0), laptop=hl.get("kind") == "laptop")
        except Exception:
            fan_info = None
        try:                                    # every fan channel with its state (the desktop map, 1.28.1)
            from lmonitor.hardware.hw_ident import fan_channels
            fan_ch = fan_channels(sens, self._fan_memo)
        except Exception:
            Logger.error("your pc: fan channels")
            fan_ch = None
        inf = tel.info
        # read / write per physical drive (psutil: PhysicalDriveN = Windows' disk number)
        rates = {}
        try:
            io, now = psutil.disk_io_counters(perdisk=True), time.monotonic()
            if self._yp_io is not None and now > self._yp_io_t:
                dt = now - self._yp_io_t
                for k, c in io.items():
                    o = self._yp_io.get(k)
                    if o is not None and k.lower().startswith("physicaldrive"):
                        rates[k[13:]] = (max(0, c.read_bytes - o.read_bytes) / dt / 1e6,
                                         max(0, c.write_bytes - o.write_bytes) / dt / 1e6)
            self._yp_io, self._yp_io_t = io, now
        except Exception:
            pass
        free = {}
        for r in tel.storage._rows:
            num = inf.letter_disk.get(r["mount"][:1].upper())
            if num is not None:
                free[num] = free.get(num, 0) + r["free"] / 1024 ** 3      # as Windows counts it, like every other page
        drives = {}
        try:                                    # Windows' own reading: works without admin
            wt = DriveTemps.read([d.get("id") for d in inf.disks if str(d.get("id", "")).isdigit()])
        except Exception:
            wt = {}
        for d in inf.disks:
            nm = d.get("name") or ""
            t = temps.get(nm)
            if t is None:
                t = next((v for k, v in temps.items() if k and (k in nm or nm in k)), None)
            w = wt.get(str(d.get("id")))
            if t is None and w:
                t = w[0]
            r = rates.get(str(d.get("id")))
            drives[str(d.get("id"))] = {"temp": t, "free_gb": free.get(str(d.get("id"))),
                                        "read": r[0] if r else None, "write": r[1] if r else None,
                                        "health": d.get("health") or ""}
        try:
            b = psutil.sensors_battery()
        except Exception:
            b = None
        battery = None
        if b is not None:
            rate = None if bat_rate is None else (bat_rate if b.power_plugged else -bat_rate)
            battery = {"pct": battery_pct(b), "plugged": bool(b.power_plugged), "rate_w": rate,
                       "secs_left": b.secsleft if isinstance(b.secsleft, int) and b.secsleft > 0 else None,
                       # None = not reported by this battery (never 0 in its place)
                       "remaining_wh": bat_extra.get("remaining_wh"), "full_wh": bat_extra.get("full_wh"),
                       "design_wh": bat_extra.get("design_wh"), "health": bat_extra.get("health"),
                       "volts": bat_extra.get("volts")}
        mem = s.get("g_mem")
        cp, gp = s.get("c_pow"), s.get("g_pow")
        cores = self._yp_cores()
        # network: the busiest real adapter, its kind, and today's total (Lmonitor's own count,
        # kept in netmeter.db across restarts; read from there at most once a minute)
        net = tel.network
        main = net.main_adapter()
        network = {"down": s.get("net_down"), "up": s.get("net_up"),
                   "adapter": main[0] if main else "",
                   "kind": getattr(net, "kinds", {}).get(main[0], "") if main else "",
                   "today": self.net_today()[2], "today_part": self.net_usage.partial()}
        # the system drive (the one holding C:) for the disk row
        sysd = str(inf.letter_disk.get("C", "")) if inf.letter_disk else ""
        g = self.gpu
        # "none" = the driver says nothing holds the clock back; None = it does not say (AMD, Intel)
        limit = "power" if g.power_limit else "thermal" if g.thermal else "none" if g.thermal is False and not g.stale else None
        h = tel.history
        return {
            "cpu": {"temp": s.get("c_temp"), "use": s.get("c_use"), "clock": s.get("c_clk"), "power": cp},
            "gpu": {"temp": s.get("g_temp"), "hot": s.get("g_hot"), "use": s.get("g_use"), "clock": s.get("g_clk"), "power": gp,
                    "vram": list(mem) if mem else None, "fan_pct": s.get("g_fan"), "fans": gfans,
                    "limit": limit},
            "ram": {"used": s["vm"].used / 1024 ** 3, "total": s["vm"].total / 1024 ** 3} if s.get("vm") else None,
            "ram_by": self._ram_share(), "fans": fans, "fan_names": fan_names, "fan_full": self.fan_full(), "fan_info": fan_info, "drives": drives, "battery": battery, "cores": cores,
            "psu": psu,
            "fan_channels": fan_ch,
            "network": network, "system_drive": sysd,
            # CPU + GPU only: the rest of the PC has no sensor (said so on the page)
            "power": (cp or 0) + (gp or 0) if (cp is not None or gp is not None) else None,
            "hist": {"cpu": [v for v in list(h["c_temp"])[-60:]], "gpu": [v for v in list(h["g_temp"])[-60:]],
                     "down": [v for v in list(h["net_down"])[-62:]], "up": [v for v in list(h["net_up"])[-62:]],
                     "cuse": [v for v in list(h["c_use"])[-62:]], "guse": [v for v in list(h["g_use"])[-62:]]},
        }

    @staticmethod
    def _psu_reading(psu, name, st, sn, v):
        """Collect one sensor of a power supply that reports itself (LibreHardwareMonitor's Psu
        group): {"name", "out_w", "in_w", "temp", "fan", "eff"} - each a real reading or None."""
        p = psu or {"name": name, "out_w": None, "in_w": None, "temp": None, "fan": None, "eff": None}
        n = sn.lower()
        if st == "Power" and v is not None:
            if "in" in n.split() or "input" in n:
                p["in_w"] = round(v)
            elif "total" in n or "out" in n or p["out_w"] is None:
                p["out_w"] = round(v)
        elif st == "Temperature" and v is not None and p["temp"] is None:
            p["temp"] = round(v)
        elif st == "Fan" and v is not None:
            p["fan"] = round(v)
        elif st == "Level" and "effic" in n and v is not None:
            p["eff"] = round(v)
        return p

    _yp_ct = None

    def _yp_cores(self):
        """Load of each physical core in % (its busiest thread), from Windows' per-processor times:
        [{"load": 37, "kind": "P"}...]; Intel hybrid: P-cores first (2 threads), then E-cores."""
        try:
            ct = psutil.cpu_times(percpu=True)
        except Exception:
            return []
        old, self._yp_ct = self._yp_ct, ct
        if old is None or len(old) != len(ct):
            return []
        loads = []
        for a, b in zip(old, ct):
            busy = (b.user - a.user) + (b.system - a.system)
            total = busy + (b.idle - a.idle)
            loads.append(max(0.0, min(100.0, busy / total * 100)) if total > 0 else 0.0)
        lay = self._layout or {}
        c = lay.get("cpu") or {}
        n, p = c.get("cores") or 0, c.get("p_cores")
        out = []
        if p and c.get("e_cores") and 2 * p + c["e_cores"] == len(loads):
            for i in range(p):
                out.append({"load": round(max(loads[2 * i], loads[2 * i + 1])), "kind": "P"})
            for v in loads[2 * p:]:
                out.append({"load": round(v), "kind": "E"})
        elif n and len(loads) == 2 * n:                 # two threads per core, side by side
            out = [{"load": round(max(loads[2 * i], loads[2 * i + 1])), "kind": ""} for i in range(n)]
        else:
            out = [{"load": round(v), "kind": ""} for v in loads]
        return out

    # ---- the launch intro (qml/intro): what to play and what it shows
    def intro_plan(self, started_hidden=False):
        """{"mode": "full" / "short" / "none", "brand", "family", "cpu", "gpu", "laptop"}.
        None when started in the tray, when Windows' "Show animations" is off, or when it is
        switched off. "short" plays the full one once after an update (or the first start)."""
        s = self.settings
        mode = s["intro"]
        if started_hidden or mode == "off" or not self.windows_animations():
            plan = "none"
        else:
            plan = "full"                       # "Start animation" on: every launch
        if plan == "none":                      # nothing shows it: not read (1.44.0: 0.3 s of every start without the animation)
            return {"mode": plan, "brand": "", "family": "", "cpu": "", "gpu": "", "laptop": False}
        try:
            from lmonitor.hardware import intro_info
            info = intro_info.read(self.gpu.display_name())
        except Exception:
            Logger.error("intro info")
            info = {"brand": "", "family": "", "cpu": "", "gpu": "", "laptop": False}
        info["mode"] = plan
        return info

    def intro_played(self, mode):
        if mode == "full":
            self.settings["intro_version"] = AppInfo.VERSION
            self.settings.save()

    # ---- anti-cheat safe mode (see engine.SafeMode)
    safe_active, safe_game, _safe_t = False, "", 0.0
    _safe_bg, _safe_found = None, ""

    def _safe_scan(self):
        found = SafeMode.running()
        if found is not None:                   # not readable for once: safe mode stays as it was
            self._safe_found = found

    def safe_tick(self, now=None):
        """Every 5 s: is a protected game running? Then stop using the sensor driver."""
        now = time.monotonic() if now is None else now
        if now - self._safe_t < 5.0 and self._safe_t:
            return self.safe_active
        self._safe_t = now
        mode = self.settings["safe_mode"]
        game = ""
        if mode == "auto":                    # the list of programs is read on its own thread
            if self._safe_bg is None:
                self._safe_bg = BackgroundReader(self._safe_scan, 5.0, "safe mode scan")
            self._safe_bg.poke()
            game = self._safe_found
        active = mode == "always" or bool(game)
        self.safe_game = game
        if active != self.safe_active:
            self.safe_active = active
            self.sessions.safe = self.watch.safe = active
            if active:
                self.host.suspend()
            else:
                self.host.resume()
        return active

    # ---- worker-thread side
    def sample(self):
        """One telemetry reading (call from a worker thread, never the UI)."""
        try:
            snap = self.telemetry.sample()
        except Exception:
            self.telemetry.snap = {}            # nothing old is shown as if it were read now
            raise
        game_fps = self._game_fps()
        self.error_check()
        if self.cooling_test.state == "running":          # 1.41.0: the cooling test records every reading
            try:
                self.cooling_test.limits = self._heat_limits()
                # (a fan that reads 0 is passed on: the result says so honestly)
                self.cooling_test.tick(self.telemetry.snap, [(n, float(r)) for n, r in self.fan_list() if r is not None],
                                       getattr(self.gpu, "thermal", None))
            except Exception:
                Logger.error("cooling test reading")
        elif not self.idle:             # is the PC ready for a fair test? The last minute is kept while something is on screen,
            self.precheck.feed(self.telemetry.snap or {}, time.monotonic())        # so the page knows at once (1.43.0)
            if self.cooling_open:
                self._cooling_watch()
        # Reading the CPU sensors makes the sensor library visit every CPU core, which a game
        # can feel; while a game runs it is done every 2 s instead of every second. With nothing
        # on screen (idle, 1.29.0) it follows this reading's own pace (every 3.5 s): with
        # administrator rights the reads go through the driver and kept the closed app at 3 - 7 %
        # of a core on the author's laptop.
        try:
            self.cpu._bg.period = (CpuReader.GAME_PERIOD if game_fps is not None
                                   else self.IDLE_PERIOD if self.idle else 1.0)
            # the network and the graphics card too: with nothing on screen they were still read every second
            slow = self.IDLE_PERIOD if self.idle and game_fps is None else 1.0
            self.telemetry.network._bg.period = slow
            self.gpu._reader().period = slow
        except Exception:
            pass
        if self.settings["alerts_on"]:
            try:
                st = self.settings
                self.alerts.configure(st.data.get("alerts_off") or (), st.data.get("alert_cpu"), st.data.get("alert_gpu"))
                rows = self.telemetry.storage._rows
                self.alerts.drive_free = min((r["free"] / r["total"] for r in rows if r["total"] > 8 * 1024 ** 3), default=None)
                self.alerts.batt_health = self._batt_health()
                self.alerts.check(snap, game_fps, thermal=self.gpu.thermal)
            except Exception:
                Logger.error("alerts")
        # the real-time charts read the graph-overlay history: while nothing fast runs (another
        # page open, graph overlay off) it gets this once-a-second reading, so coming back to
        # a real-time chart shows a line, not a hole
        if not self.hud_realtime():
            self.hud_tick(min_gap=0.4)
        if self.idle:
            # nothing on screen shows fans: the board / drive sensors are not woken for the history
            # (the fan chart shows a hole for that time instead of keeping them busy all day)
            self.graphs.add(self.telemetry.snap, {}, time.time())
            return
        fans, ft = self.fan_list(with_time=True)
        # a speed goes in once, when it is new (the sensors are read every 1-2 s, not every tick):
        # before, the same reading went in twice and the line came out in steps
        fresh = {n: float(r) for n, r in fans if r is not None} if ft > self._graph_fan_t else {}
        if fresh:
            self._graph_fan_t = ft
            self._fan_top = max(self._fan_top, *fresh.values())
        self.graphs.add(self.telemetry.snap, fresh, time.time())

    _asus_fans = None           # the ASUS driver answers (checked once)
    idle = False                # nothing of Lmonitor on screen (set by the sampler: no window, no overlay)
    IDLE_PERIOD = 3.5           # s; the CPU sensors' pace while idle (= the sampler's)

    _fl_asus = False            # the speeds come from the ASUS driver (fan_list)
    FAN_LIST_TTL = 0.2          # s; the bar, the graph overlay and the charts share one reading
    _fl, _fl_t, _graph_fan_t = ([], 0.0), 0.0, 0.0
    _hud_snap, _hud_fan_t, _hud_load = -1.0, 0.0, None

    @property
    def _hud_cpu(self):
        return self.__dict__.setdefault("_hud_cpu_", deque(maxlen=2))

    @property
    def _hud_net(self):
        return self.__dict__.setdefault("_hud_net_", deque())

    @property
    def _fl_lock(self):
        lk = self.__dict__.get("_fl_lock_")
        if lk is None:
            lk = self.__dict__["_fl_lock_"] = threading.Lock()
        return lk

    def fan_list(self, fast=False, with_time=False):
        """Every fan this PC reports, each once, in a fixed order: [(name, rpm or None)].
        - fan channels of the motherboard / fan controllers (hw_ident.fan_channels): those that
          have turned at least once (a header that never did may be empty), the same fan read
          through two chips once;
        - the graphics card's own fans (the sensor library), named "GPU fan";
        - none of those (ASUS laptops): the ASUS driver's fans ("CPU fan", "GPU fan").
        None = the sensor gave no value right now ("--" on screen), never a made-up speed.
        fast: a fan display is on screen - the sensors are read every second instead of every 2.
        with_time: -> (list, time the speeds were read)."""
        now = time.time()
        with self._fl_lock:
            if now - self._fl_t < self.FAN_LIST_TTL:
                return self._fl if with_time else self._fl[0]
            self._fl_t = now
        out, t = [], 0.0
        memo = self.__dict__.setdefault("_fl_memo", {})
        try:
            from lmonitor.hardware.hw_ident import fan_channels
            sens = self.telemetry.sensors.read(fast=fast)
            t = getattr(self.telemetry.sensors, "t", 0.0) or now      # no read time known: now
            for c in fan_channels(sens, memo):
                if c["confirmed"] and not c["dup_of"]:
                    out.append((c["name"], None if c["state"] == "unreadable" else c["rpm"]))
            gpu = []
            seen = memo.setdefault("gpu", {})
            for kind, name, st, sn, v in sens:
                if st == "Fan" and kind.startswith("Gpu"):
                    if v and v > 0:
                        seen[sn] = True
                    if seen.get(sn):
                        gpu.append(None if v is None else round(v))
            out += [("GPU fan" + (" %d" % (i + 1) if len(gpu) > 1 else ""), r) for i, r in enumerate(gpu)]
        except Exception:
            Logger.error("fan list")
        self._fl_asus = False
        if not out:
            if Backend._asus_fans is None:
                try:
                    Backend._asus_fans = bool(AsusFans.available())
                except Exception:
                    Backend._asus_fans = False
            if Backend._asus_fans:
                try:
                    out = [(n + " fan", int(r)) for n, r in AsusFans.read()]     # ~1 ms: read every time
                    self._fl_asus = bool(out)
                    t = now
                except Exception:
                    pass
        with self._fl_lock:
            self._fl = (out, t)
        return (out, t) if with_time else out

    # ---- report a new error (1.41.0, engine.ErrorReport): offered, shown, never sent by itself
    ERR_EVERY = 15.0            # s between two looks at error.log's size
    err_new = False             # error.log grew since it was last looked at
    err_body = ""               # the report, made on the worker thread (the window only shows it)
    _err_t, _err_size = 0.0, 0

    @property
    def error_report(self):
        er = self.__dict__.get("_error_report")
        if er is None:
            er = self.__dict__["_error_report"] = ErrorReport()
        return er

    def error_check(self, now=None):
        """Worker thread: has error.log grown? Only its size is read; the report text is made only
        when there is something new (and only while the offer is on)."""
        now = time.monotonic() if now is None else now
        if now - self._err_t < self.ERR_EVERY:
            return
        self._err_t = now
        try:
            st = self.settings
            size = self.error_report.size()
            if st.data.get("err_seen", -1) < 0:     # first look (a new install or an update): older errors are not offered
                self._err_mark(size)
                return
            if not st.data.get("err_offer", True) or not self.error_report.has_new(st.data["err_seen"]):
                self.err_new = False
                return
            if not self.err_new or size != self._err_size:
                if self.error_report.only_old(st.data["err_seen"], self.error_report.installed()):
                    self._err_mark(size)            # 1.41.1: an error of the copy that was installed before
                    self.err_new = False
                    return
                self.err_body = self.error_report.body(self.error_facts(), since=st.data["err_seen"])
                self._err_size = size
            self.err_new = True
        except Exception:
            Logger.error("error report check")

    def error_facts(self):
        lay = self._layout if isinstance(self._layout, dict) else {}
        return {"version": AppInfo.VERSION,
                "windows": "%s %s (build %s)" % (platform.system(), platform.release(), windows_build()),
                "kind": lay.get("kind") or "?",
                "cpu": self.host.cpu_name_raw or self.telemetry.info.cpu_registry or "",
                "gpu": self.gpu.display_name() or ""}

    def error_seen(self):
        """The person answered (opened the report or said not now): the next offer is for a newer error."""
        self._err_mark(self._err_size or self.error_report.size())
        self.err_new = False

    def _err_mark(self, size):
        st = self.settings
        st.data["err_seen"] = size
        if st.game and isinstance(st.base, dict):   # a game's own settings are in use: keep it in the normal ones too
            st.base["err_seen"] = size
        st.save()

    def error_url(self):
        from lmonitor import updater
        return self.error_report.url(updater.REPO, self.err_body)

    # ---- the 5-minute cooling test (1.41.0, engine.CoolingTest; Tools > Cooling test)
    @property
    def cooling_test(self):
        ct = self.__dict__.get("_cooling_test")
        if ct is None:
            ct = self.__dict__["_cooling_test"] = CoolingTest()
        return ct

    cooling_open = False            # the Cooling test page is on screen (tools.setPage)
    _precheck = None
    _pre_t = 0.0                    # (its own clock: 1.43.0 shared the overlay's, and with an overlay on the power was never read)

    @property
    def precheck(self):
        if self._precheck is None:
            self._precheck = Precheck()
        return self._precheck

    def _cooling_watch(self):
        """Worker thread, while the page is open: busy programs and the power mode every 4 s."""
        try:
            p, now = self.precheck, time.monotonic()
            if now - self._pre_t >= 4:
                self._pre_t = now
                p.mode = power_mode()
                bat = on_battery()
                p.ac = None if bat is None else not bat
                p.scan(process_usage(), now, os.cpu_count() or 1, SessionRecorder.SKIP_APPS, (0, 4, os.getpid()))
        except Exception:
            Logger.error("cooling test precheck")

    def cooling_start(self, name, kind, endless=False, tags=()):
        """A new test with the conditions of this moment (1.41.1: it ends by itself, or `endless`)."""
        return self.cooling_test.start(name, kind, endless=endless, smart=not endless, cond=self.precheck.state(), tags=tags)

    def cooling_due(self, now=None):
        """True once every three months without a test, when the reminder is on (off by default; nothing leaves the PC)."""
        st = self.settings
        if not st.data.get("cool_remind") or self.cooling_test.state == "running":
            return False
        now = time.time() if now is None else now
        last = max([x.get("when") or 0 for x in self.cooling_test.load_all()] + [st.data.get("cool_reminded") or 0])
        if now - last < CoolingSmart.REMIND:
            return False
        self.set_setting("cool_reminded", int(now))
        return True

    COOL_AUTO_NAME = re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d")      # the names tests without one had before 1.41.1

    def _cooling_rel(self, x, items):
        """The test against its baseline by today's rule (a score saved by an older rule is worked out again), with `vs`:
        how it stands in plain words; None for a test from before 1.41.1."""
        rel = x.get("rel")
        if rel and CoolingMarks.changed(x):
            rel = dict(rel, changed=True)
        if not rel or x.get("reason"):
            return None
        base = None if rel.get("first") else next((i for i in items if i.get("when") == rel.get("base_when") and not i.get("reason")), None)
        if base is not None:
            rel = CoolingSmart.relative(x, base)
        rel = dict(rel, kind=x.get("kind") or "cpu")
        return dict(rel, vs=CoolingSmart.standing(rel))

    def _cooling_item(self, x, items=None):
        """A saved test as the page and the share card show it: every date in one form, texts in both languages."""
        x = dict(x)
        x.setdefault("kind", "cpu")                  # results from before 1.41.0's choice: processor tests
        if self.COOL_AUTO_NAME.fullmatch(x.get("name") or ""):
            x["name"] = ""
        x["rel"] = self._cooling_rel(x, self.cooling_test.load_all() if items is None else items)
        x["limit_texts"] = [CoolingSmart.limit_text(v) for v in x.get("limits") or []]
        x["marks"] = CoolingMarks.view(x.get("marks") or [])
        x["tips"] = CoolingSmart.tips(x) if x.get("cond") and x.get("score") is not None else []
        return x

    _cool_list = None                       # (the file's time and size, its list)

    def _cooling_saved(self):
        """The saved tests for the page's list, the newest first, without their charts: worked out again only when the file changed."""
        try:
            st = os.stat(self.cooling_test.path)
            key = (st.st_mtime_ns, st.st_size)
        except (OSError, AttributeError, TypeError):
            key = None
        if key is None or self._cool_list is None or self._cool_list[0] != key:
            every = self.cooling_test.load_all()
            out = [self._cooling_item(x, every) for x in reversed(every)]
            for x in out:
                x.pop("line", None)
                x.pop("chart", None)
            self._cool_list = (key, out)
        return self._cool_list[1]

    def cooling_compare(self, *whens):
        """Two saved tests side by side, the older one first: {a, b, diff, warn: [pairs of texts]}.
        Three or four of the same kind (1.44.0): {items, warn, chart, verdict}; {0}... in a text = the name of that test."""
        items = {x.get("when"): x for x in self.cooling_test.load_all()}
        whens = sorted(set(whens))
        if not 2 <= len(whens) <= 4 or any(w not in items for w in whens):
            return {}
        tests = [dict(items[w]) for w in whens]
        if len(tests) > 2 and len({x.get("kind") or "cpu" for x in tests}) > 1:
            return {}
        for x in tests:                        # only a part that was under load is compared
            for part, keys in (("gpu", ("cpu_end", "clk_end", "pow_avg")), ("cpu", ("gpu_end", "gclk_end", "spot_max", "gpow_avg"))):
                if (x.get("kind") or "cpu") == part:
                    x.update((k, None) for k in keys)
        if len(tests) > 2:
            warn = CoolingSmart.differs_many(tests)
            return {"items": [self._cooling_item(x) for x in tests], "warn": warn, "chart": CoolingWhy.many(CoolingTest.overlay(*tests), tests),
                    "verdict": CoolingSmart.best(tests, fair=not warn)}
        a, b = tests
        # one scale for both scores: the newer against the older when they are alike, else none
        warn = CoolingSmart.differs(a, b)
        return {"a": self._cooling_item(a), "b": self._cooling_item(b), "diff": CoolingTest.compare(a, b), "warn": warn,
                "chart": CoolingWhy.add(CoolingTest.overlay(a, b), a, b), "verdict": CoolingSmart.verdict(a, b, fair=not warn)}

    _cool_last_c = None

    def _cool_last(self):
        """The newest saved cooling test for Home (1.41.1): {when, kind, vs (how it stands to the baseline, None for a test
        from before 1.41.1)}; None without a test. Read again only when the file changed."""
        try:
            t = os.path.getmtime(self.cooling_test.path)
        except (OSError, AttributeError, TypeError):
            return None
        if self._cool_last_c is None or self._cool_last_c[0] != t:
            every = self.cooling_test.load_all()
            x = max(every, key=lambda v: v.get("when") or 0, default=None)
            out = None
            if x is not None:
                out = {"when": x.get("when"), "kind": x.get("kind") or "cpu", "vs": (self._cooling_rel(x, every) or {}).get("vs")}
            self._cool_last_c = (t, out)
        return self._cool_last_c[1]

    def cooling_card(self, when, hide_pc=False):
        """The share card of one test (only measured numbers; it is drawn into a PNG, nothing is sent)."""
        x = next((x for x in self.cooling_test.load_all() if x.get("when") == when), None)
        if x is None:
            return {}
        lay = self._layout if isinstance(self._layout, dict) else {}
        words = CoolingTest.VERDICTS.get(x.get("verdict") or "", ("", ""))
        return dict(self._cooling_item(x), title=words[0], cpu=self.clean_cpu(self._cpu_name() or ""), gpu=self.clean_gpu(self._gpu_name() or ""),
                    pc="" if hide_pc else self.clean_pc(lay.get("system") or {}), link=self.SHARE_LINK)

    _heat_known = None

    def _heat_limits(self):
        """{cpu / gpu: °C}: the parts' own heat limits, only what the hardware itself tells (kept once it is known)."""
        if self._heat_known is None:
            self._heat_known = {}
        for k, src in (("cpu", self.host), ("gpu", self.gpu)):
            if k not in self._heat_known:
                v = getattr(src, "heat_limit", lambda: None)()
                if v is not None:
                    self._heat_known[k] = v
        return dict(self._heat_known)

    @staticmethod
    def _cooling_tabs(res, line):
        """The numbers and the sentence around the chart of a finished test; an older one: from its kept chart and its result."""
        f = res.get("chart")
        if not f:
            rows = CoolingView.rows_of(line)
            if len(rows) < 2:
                return {}
            f = CoolingView.facts(rows, res.get("kind") or "cpu", done=True)
            f["held"] = bool(res.get("held"))
            for k, keys in (("cpu", (("max", "cpu_max"), ("avg", "cpu_end"), ("clk0", "clk_start"), ("clk", "clk_end"), ("drop", "clk_drop"), ("pow", "pow_avg"), ("pow_max", "pow_max"))),
                            ("gpu", (("max", "gpu_max"), ("avg", "gpu_end"), ("clk0", "gclk_start"), ("clk", "gclk_end"), ("drop", "gclk_drop"), ("pow", "gpow_avg"), ("pow_max", "gpow_max")))):
                if k in f["parts"]:         # the chart kept every third reading: the result knows these exactly
                    f["parts"][k].update((a, res.get(b)) for a, b in keys)
        return CoolingView.tabs(f)

    @staticmethod
    def _cooling_words(res):
        """The two sentences on top of a result: (title, text); None without one."""
        words = CoolingTest.VERDICTS.get(res.get("verdict") or "") if res else None
        if (words and res.get("cpu_score") is not None and (res.get("clk_drop") or 0) >= 10 and res.get("pow_avg")
                and (res.get("cpu_end") or 99) < 80):       # slower although cool: the PC's own power limit
            first = words[1]
            if res["verdict"] == "good":                    # (its usual words say "kept its clock" - here it did not)
                first = "The processor stayed cool enough while fully busy."
            # the lines under it say the power limit and what may help: said once, there
            if not any(x["cause"] == "power" for x in res.get("limits") or []):
                first += " The PC lets the processor use only about %d W." % round(res["pow_avg"])
            words = (words[0], first)
        return words

    def cooling_saved(self, when):
        """A saved test as its result looked when it ended: the same keys the page reads for a new one."""
        x = next((x for x in self.cooling_test.load_all() if x.get("when") == when), None)
        if x is None:
            return {}
        words, line = self._cooling_words(x) or ("", ""), x.get("line") or {}
        prev = self.cooling_test.previous(x)
        return {"result": self._cooling_item(x), "title": words[0], "text": words[1],
                "against": CoolingSmart.against(x, prev) if x.get("cond") else None,
                "times": line.get("t") or [], "line": line.get("c") or [], "gline": line.get("g") or [], "clk": line.get("clk") or [],
                "gclk": line.get("gclk") or [], "pow": line.get("pow") or [], "gpow": line.get("gpow") or [], "fans": line.get("fan") or [],
                "cfan": line.get("cfan") or [], "gfan": line.get("gfan") or [], "hots": line.get("hot") or [],
                "span": line.get("span") or 0, "load_secs": line.get("load") or 0, "steady": line.get("steady"), "tabs": self._cooling_tabs(x, line)}

    def tools_cooling(self):
        """The Cooling test page: the state, the live readings, the result and the saved tests."""
        ct = self.cooling_test
        last = (ct.cool or ct.rows or [None])[-1]
        res = ct.result
        words = self._cooling_words(res)
        saved = self._cooling_saved()
        snap = self.telemetry.snap or {}
        rows = ct.rows
        # the numbers and the sentence around the chart: of the load so far, or of the finished test
        if ct.state == "running":
            tabs = CoolingView.tabs(CoolingView.facts(rows, ct.kind, ct._steady, bool(ct.cool), ct.limits))
        else:
            tabs = self._cooling_tabs(res, res.get("line") or {}) if res else {}
        load = rows[-1][0] if rows else 0
        steps = CoolingView.steps(ct.phase, load, ct._steady, ct.DURATION if ct.endless else ct.limit, ct.cool[-1][0] - load if ct.cool else 0)
        prev = ct.previous(res) if res and res.get("score") is not None else None
        # the chart: load and cool-down in one line, thinned to at most 600 points
        rows = rows + ct.cool
        step = max(1, -(-len(rows) // 600))
        shown = rows[::step] + (rows[-1:] if (len(rows) - 1) % step else [])
        cut = lambda i: [r[i] for r in shown]
        left, most = ct.left()
        return {"state": ct.state, "kind": ct.kind, "secs": round(ct.secs()), "total": CoolingSmart.MAX, "name": ct.name, "endless": ct.endless,
                "axis": rows[-1][0] + left if rows and left is not None and not most else None, "fan_full": self.fan_full(),
                "phase": ct.phase, "left": left, "left_most": most, "steady": ct._steady, "load_secs": ct.rows[-1][0] if ct.rows else 0,
                "pre": self.precheck.state(), "tags": list(CoolingSmart.TAGS), "remind": bool(self.settings.data.get("cool_remind")),
                "has_temp": snap.get("c_temp") is not None, "has_gpu_temp": snap.get("g_temp") is not None,
                "cpu_name": self.clean_cpu(self._cpu_name() or ""), "gpu_name": self.clean_gpu(self._gpu_name() or ""), "heavy": FmaKernel.get() is not None,
                "battery": on_battery() is True,
                "live": None if last is None else {"c_temp": last[1], "c_clk": last[2], "c_pow": last[3],
                                                   "c_use": last[4], "g_temp": last[5],
                                                   "g_clk": last[8], "g_pow": last[9], "g_use": last[10], "g_spot": last[11] if len(last) > 11 else None},
                "tabs": tabs, "steps": steps,
                "times": cut(0), "line": cut(1), "gline": cut(5), "clk": cut(2), "gclk": cut(8), "pow": cut(3), "gpow": cut(9), "fans": cut(6), "cfan": cut(13), "gfan": cut(14), "hots": cut(11),
                "marks": CoolingMarks.view(CoolingMarks.done(ct.marks, ct.rows, ct.kind), not ct.cool) if ct.state == "running" else [],
                "mark_names": CoolingMarks.names(self.has_battery()),
                "span": rows[-1][0] if rows else 0,
                "result": self._cooling_item(res) if res else None,
                "against": CoolingSmart.against(res, prev) if res and res.get("cond") else None, "title": words[0] if words else "", "text": words[1] if words else "",
                "prev": prev, "vs": CoolingTest.compare(prev, res) if prev else None,
                "saved": saved, "stop": [CoolingTest.CPU_STOP, CoolingTest.GPU_STOP]}

    # ---- why a reading shows "--" (1.41.0, engine.Missing)
    def missing_facts(self):
        """What Lmonitor knows for sure about its sensors right now (no guesses)."""
        try:
            cur = self.fps.current() if self.fps.alive else None
        except Exception:
            cur = None
        return {"admin": bool(WinApi.admin), "driver": Missing.pawnio_installed(),
                "lib": bool(self.cpu.available), "loading": bool(getattr(self.host, "loading", False)),
                "stale": bool(self.cpu.stale), "safe": bool(self.safe_active),
                "gpu_vendor": self.gpu.vendor(), "fps_alive": bool(self.fps.alive),
                "fps_file": os.path.exists(Paths.PRESENTMON),
                "game": cur is not None and not never_game(*cur[:2])}

    def missing_why(self):
        """kind -> {cause, text, fix} for cpu / fan / gpu / fps (the window shows the one it needs)."""
        f = self.missing_facts()
        out = {k: Missing.why(k, f) for k in ("cpu", "fan", "fps")}
        f["stale"] = bool(self.gpu.stale)
        out["gpu"] = Missing.why("gpu", f)
        return out

    def readable(self, why, cpu, gpu):
        """kind -> ok / off / wait / missing: one answer for the first-run check and the Overlay page (1.41.1: each
        had a rule of its own, and one said "works" while the other said "not readable")."""
        fans = [r for _, r in self.fan_list() if r is not None]
        have = {"cpu": cpu is not None, "gpu": gpu is not None, "fan": bool(fans), "fps": False}
        out = {k: Missing.state(k, why.get(k) or {}, have[k]) for k in have}
        if fans and not any(fans):
            out["fan"] = "off"                  # they stand still right now
        return out

    def restart_presentmon(self):
        """The "--" fix for FPS: start the frame counter again (on the caller's thread)."""
        self._fps_try = time.monotonic()        # (ensure_fps on another thread must not start one while this one ends)
        try:
            self.fps.stop()
        except Exception:
            pass
        self._fps_off = None                    # a new try: the notice waits for its result
        self.fps.start()
        return self.fps.alive

    FPS_OFF_AFTER, FPS_OK_AFTER = 15.0, 5.0     # s: it needs a moment to start; one that ends at once does not count as running
    _fps_off = _fps_on = None                   # since when the frame counter is off / on

    def _fps_watch(self, want, now=None):
        """1.42.0: since when the frame counter should run but does not (see fps_notice)."""
        now = time.monotonic() if now is None else now
        if not want:
            self._fps_off = self._fps_on = None
        elif self.fps.alive:
            self._fps_on = now if self._fps_on is None else self._fps_on
            if now - self._fps_on >= self.FPS_OK_AFTER:
                self._fps_off = None
        else:
            self._fps_on = None
            self._fps_off = now if self._fps_off is None else self._fps_off

    def fps_notice(self, now=None):
        """The Sessions page: "" or why no game can be recorded now ("admin" / "presentmon" / "presentmon_file")."""
        now = time.monotonic() if now is None else now
        if self._fps_off is None or now - self._fps_off < self.FPS_OFF_AFTER:
            return ""
        return Missing.cause("fps", {"admin": bool(WinApi.admin), "fps_file": os.path.exists(Paths.PRESENTMON), "fps_alive": False})

    def _game_fps(self):
        """Frame rate of the game in front right now, or None (no game / not measured)."""
        try:
            if not self.fps.alive:
                return None
            cur = self.fps.current()
            if cur is None or never_game(*cur[:2]):
                return None
            snap = self.fps.snapshot(False)
            return snap[0] if snap and snap[0] else None
        except Exception:
            return None

    def game_name(self, exe):
        """Your own name for the program if you gave it one (Sessions), else the game's own name learned from its
        file when it was played (1.41.1: "God of War Ragnarök" for GoWR.exe), else
        'FortniteClient-Win64-Shipping.exe' -> 'FortniteClient-Win64-Shipping'"""
        exe = exe or ""
        data = getattr(self.settings, "data", self.settings)
        own = self.settings["game_names"].get(exe.lower()) or (data.get("game_titles") or {}).get(exe.lower())
        if own:
            return own
        # an older session: the name from the program's file, if Windows still knows where it is (looked up once)
        tried = self.__dict__.setdefault("_title_tried", set())
        if exe and exe.lower() not in tried:
            tried.add(exe.lower())
            try:
                from lmonitor.engine.sessions import known_program_path, program_title
                t = program_title(known_program_path(exe))
                if t:
                    self.learn_title(exe, t)
                    return t
            except Exception:
                Logger.error("game title")
        return exe[:-4] if exe.lower().endswith(".exe") else exe

    def learn_title(self, exe, title):
        """Keep the game's own name (read from its file by the recorder; plain text in settings.json)."""
        data = getattr(self.settings, "data", self.settings)
        titles = data.setdefault("game_titles", {})
        key = (exe or "").lower()
        if key and title and titles.get(key) != title:
            titles[key] = title[:60]
            if hasattr(self.settings, "note_change"):
                self.settings.note_change(["game_titles"])

    @staticmethod
    def file_name(exe):
        exe = exe or ""
        return exe[:-4] if exe.lower().endswith(".exe") else exe

    def name_program(self, exe, name):
        """Name a program for good: every session of it, now and later, shows this name."""
        exe = (exe or "").lower()
        if not exe:
            return False
        name = " ".join(str(name or "").split())[:60]
        names = dict(self.settings["game_names"])
        if name and name.lower() != self.file_name(exe).lower():
            names[exe] = name
        else:
            names.pop(exe, None)                 # empty = the program's own name again
        self.settings["game_names"] = names
        self._last_sess_t = 0.0                  # Home shows the new name at once
        return True

    # ---- Home: the few most important things (see engine.Insights / Baseline)
    INSIGHTS_EVERY = 60.0

    def _baseline_now(self):
        inf = self.telemetry.info
        return {"driver": inf.nvidia_driver or (inf.gpu_drivers[0][1] if inf.gpu_drivers else ""),
                "windows": windows_build(), "cpu": self.host.cpu_name_raw or inf.cpu_registry or "",
                "gpu": self.gpu.display_name() or "", "ram_gb": round(psutil.virtual_memory().total / 1024 ** 3)}

    def _batt_health(self):
        """The battery's charge now against its first one, in % (None = not reported)."""
        b = (self._layout or {}).get("battery") or {}
        f, d = b.get("full_wh"), b.get("design_wh")
        if not (f and d):               # the kept drawing was read before Windows' battery report was asked (1.41.1)
            w = getattr(self.telemetry.info, "battery_wmi", None)
            if w and w[0]:
                d, f = round(w[0] / 1000, 1), round(w[1] / 1000, 1)
                if isinstance(b, dict) and b:
                    b.update(design_wh=d, full_wh=f)
        return round(f / d * 100) if f and d else None

    def _home_tips(self):
        """What to fill the suggestions with when nothing more important was measured:
        [{sev, text, why, go, icon}] - each from a real reading."""
        out = []
        rows = self.telemetry.storage._rows
        low = min((r for r in rows if r["total"] > 8 * 1024 ** 3), key=lambda r: r["free"] / r["total"], default=None)
        if low is not None and low["free"] / low["total"] < 0.25:
            out.append({"sev": "notice", "text": "Drive %s has %d GB free." % (low["mount"].rstrip("\\"), low["free"] / 1024 ** 3),
                        "why": "Storage shows what takes up space and what is safe to delete.", "go": "Storage", "icon": "disk"})
        h = self._batt_health()
        if h is not None:
            out.append({"sev": "ok" if h >= 80 else "notice", "text": "The battery holds %d%% of its first charge." % h,
                        "why": "That is healthy." if h >= 80 else "It is a little worn: it lasts a shorter time without the charger than when new.",
                        "go": "Your PC", "icon": "battery"})
        if not self.scanner.issues:
            out.append({"sev": "info", "text": "Your PC has not been checked yet.", "why": "The check takes less than a minute and changes nothing.", "go": "PC check", "icon": "shield"})
        return out

    def insights(self, now=None):
        """Status lines + insights for Home. Rebuilt at most once a minute (it reads the
        session file), and the PC's baseline is compared once an hour."""
        now = time.monotonic() if now is None else now
        if self._ins is not None and now - self._ins_t < self.INSIGHTS_EVERY:
            return self._ins
        self._ins_t = now
        try:
            if now - self._base_t > 3600 or not self._base_t:
                vals = self._baseline_now()
                if vals["driver"] or vals["cpu"]:          # system info is read by then
                    self._base_t = now
                    self.baseline.update(vals)
            rows = sorted(self.session_store.list(), key=lambda x: x["start"])
            sums = []
            for r in rows:
                sm = dict(r["summary"])
                sm["display"] = self.game_name(r["game"])
                sums.append(sm)
            items = Insights.build(sums, self.baseline.changes(), list(self.alerts.recent),
                                   self.scanner.issues)
            try:                                    # 1.40.4: the cooling, compared with its first week
                self._cooling = self.cooling_trend.update(sums)
                ci = CoolingTrend.insight(self._cooling)
                if ci:
                    items = [ci] + items
            except Exception:
                Logger.error("cooling trend")
        except Exception:
            Logger.error("insights")
            items = []
        try:
            learning = [i for i in items if i.get("text") == "Lmonitor is still getting to know your PC."]
            items = [i for i in items if i not in learning] + self._home_tips()
            items = items or learning
        except Exception:
            Logger.error("home tips")
        self._ins = {"items": items, "status": self._status_rows()}
        return self._ins

    def _status_rows(self):
        """Four short lines: temperatures, PC check, stability, graphics driver."""
        snap = self.telemetry.snap or {}
        temps = [t for t in (snap.get("c_temp"), snap.get("g_temp")) if t is not None]
        hot = any(t >= 90 for t in temps)
        warm = any(t >= 80 for t in temps)
        rows = [{"t": "Temperatures", "v": "Not measured" if not temps else ("Hot" if hot else "Warm" if warm else "Normal"),
                 "sev": "none" if not temps else ("warn" if hot else "notice" if warm else "ok")}]
        # 1.41.0: the PC check's worst part grade (no 0-100 score any more)
        worst = self.pc_grades().get("worst")
        rows.append({"t": "PC check", "v": {"C": "Needs attention", "B": "Keep an eye on it", "A": "Fine"}.get(worst, "Not enough data yet"),
                     "sev": {"C": "warn", "B": "notice", "A": "ok"}.get(worst, "none"), "link": "PC check"})
        ev = {i.get("id"): i for i in self.scanner.issues}
        if not self.scanner.issues:
            st = {"v": "Not checked yet", "sev": "none"}
        elif "ev_kernel41" in ev or "ev_bugcheck" in ev:
            st = {"v": "Unexpected restarts", "sev": "warn"}
        else:
            st = {"v": "No crashes lately", "sev": "ok"}
        rows.append(dict(st, t="Crashes and restarts", link="PC check"))
        inf = self.telemetry.info
        drv = inf.nvidia_driver or (inf.gpu_drivers[0][1] if inf.gpu_drivers else "")
        new = [c for c in self.baseline.changes(time.time() - 14 * 86400) if c["key"] == "driver"]
        rows.append({"t": "Graphics driver", "v": (("New: " if new else "") + drv) if drv else "Not known",
                     "sev": "info" if new else ("ok" if drv else "none")})
        return rows

    def session_extra(self):
        """Saved with every session, to explain a difference later: power plan, graphics driver."""
        inf = self.telemetry.info
        drv = inf.nvidia_driver or (inf.gpu_drivers[0][1] if inf.gpu_drivers else "")
        st = self.settings
        p = power_mode()                    # read now: self._plan can be minutes old
        return {"plan": p["plan"] or self._plan or "", "mode": p["mode"], "driver": drv or "", "windows": windows_build(),
                "overlay": bool(st["on"] or st["hud_on"])}

    # ---- every game keeps its own overlay settings (see Settings.begin_game)
    GAME_AFTER = 6.0            # s a program must draw frames in front before it counts as a game

    def game_tick(self, now=None):
        """Every 2 s: did a game start or end? -> True when the overlay settings changed."""
        now = time.monotonic() if now is None else now
        st = self.settings
        if self.game is not None:
            pid, name = self.game
            try:
                alive = psutil.pid_exists(pid)
            except Exception:
                alive = True
            if not alive or not st["profiles_on"]:
                self.game = None
                return st.end_game()
            return False
        if not st["profiles_on"] or not self.fps.alive:
            self._game_cand = None
            return False
        cur = self.fps.current()
        if cur is None or never_game(*cur[:2]):
            self._game_cand = None
            return False
        if self._game_cand is None or self._game_cand[0] != cur[0]:
            self._game_cand = (cur[0], cur[1], now)
            return False
        if now - self._game_cand[2] < self.GAME_AFTER:
            return False
        self.game, self._game_cand = (cur[0], cur[1]), None
        return st.begin_game(cur[1])

    def game_profile(self):
        """For the Overlay page: is a game running, does it have its own settings."""
        st = self.settings
        name = st.game
        return {"on": bool(st["profiles_on"]), "game": self.game_name(name),
                "has_own": bool(name and name in st["game_profiles"]),
                "games": self._own_games()}

    LOOKS = {"minimal": "Simple", "custom": "Custom", "card": "Dashboard", "graph": "Graph"}

    def _own_games(self):
        """The games with an overlay of their own, the newest first: [{"exe", "name", "look"}]."""
        st, out = self.settings, []
        normal = dict(st.data, **st.base)
        for exe, own in reversed(list(st["game_profiles"].items())):
            s = dict(normal, **own)
            if not s.get("on"):
                s["ov_preset"] = "graph" if s.get("hud_on") else s.get("ov_preset")
            out.append({"exe": exe, "name": self.game_name(exe), "look": self.LOOKS[OverlayPresets.current(s)]})
        return out[:12]

    def forget_game(self, exe):
        self.settings.forget_game(exe)

    def graph_series(self, seconds):
        """Lines for the charts of the window. seconds = 0: real time (the last 10 s, from
        the 4-a-second readings); else that many seconds in 60 slots.
        Some slots are kept outside the chart, so a new point is already drawn before it
        scrolls into view. Anchored on the newest reading, so the last slot holds a value."""
        if not seconds:
            n, span, period, hist = int(Hud.REALTIME_SECONDS / Hud.REALTIME_SLOT), Hud.REALTIME_SECONDS, self.hud_period(), self.hud_hist
            # a short hole (a page change, a busy moment) is joined; see sample()
            gap = max(4 * period, 2.5, self.telemetry.interval * 2.2)
        else:
            n, span, period, hist = 120, seconds, Hud.REALTIME_PERIOD, self.hud_hist
            gap = max(GraphHistory.MAX_GAP, self.telemetry.interval * 2.2)
        width = span / n
        late = period * 1.2                          # how long a reading may take to arrive
        extra = math.ceil((late + self.slow_late()) / width) + 3
        latest = hist.latest() or time.time()
        s = hist.series(width * (n + extra), n + extra, latest, gap)
        if hist is not self.graphs and not s.get("fans"):    # no fast fan readings: the 1-2 s ones
            s["fans"] = self.graphs.series(width * (n + extra), n + extra, latest,
                                           max(GraphHistory.MAX_GAP, self.telemetry.interval * 2.2))["fans"]
        s["extra"], s["delay_ms"] = extra, (width + late) * 1000.0
        s["slow_ms"] = s["delay_ms"] + self.slow_late() * 1000.0
        s["points"], s["slot_ms"] = n, width * 1000.0
        s["fan_full"] = self.fan_full()
        return s

    # ---- read side (cheap, no hardware access)
    def version(self):
        return AppInfo.VERSION

    def dashboard(self):
        """Everything the dashboard shows, as plain data. Missing values are
        None and the matching status is "none" - never a made-up number."""
        tel = self.telemetry
        s = tel.snap
        if not s:
            return {"ready": False}
        h = tel.history

        def last(key):
            return [v for v in list(h[key])[-HIST:]]
        t, gt, vm = s["c_temp"], s["g_temp"], s["vm"]
        c = s["c_clk"]
        gclk = s["g_clk"]
        cards = {
            "cpu": {"use": s["c_use"], "temp": t,
                    "status": CardStatus.heat(s["c_use"], t, SessionAnalyzer.CPU_HOT),
                    "clock_mhz": c, "approx": bool(s["c_approx"]),
                    "power_w": s["c_pow"], "hist": last("c_use")},
            "gpu": {"use": s["g_use"], "temp": gt, "hot": s.get("g_hot"),
                    "status": CardStatus.heat(s["g_use"], gt, SessionAnalyzer.GPU_HOT),
                    "clock_mhz": gclk, "power_w": s["g_pow"], "hist": last("g_use")},
            "ram": {"use": s["r_use"], "used_gb": vm.used / 1024 ** 3,
                    "total_gb": vm.total / 1024 ** 3,
                    "status": CardStatus.ram(s["r_use"]), "hist": last("r_use")},
        }
        rows = tel.storage._rows
        if rows:
            d = rows[0]
            free_pct = 100 - d["pct"]
            cards["disk"] = {"use": d["pct"], "free_gb": d["free"] / 1024 ** 3,
                             "mount": d["mount"].rstrip("\\"),
                             "status": CardStatus.disk(free_pct)}
        else:
            cards["disk"] = {"use": None, "status": "none"}
        cards["cpu"]["note"] = self._cpu_note(t)
        cards["cpu"]["name"] = self._cpu_name()
        cards["gpu"]["name"] = self._gpu_name()
        if rows:
            cards["disk"]["total_gb"] = rows[0]["total"] / 1024 ** 3
        fps = self.fps
        net = tel.network
        main = net.main_adapter()
        rx, tx = net.since_boot()
        why = self.missing_why()
        return {
            "ready": True, "cards": cards, "pc": platform.node(), "user": self._user(),
            "network": dict({"down": fmt_net(s["net_down"], self.settings["net_unit"]),
                             "up": fmt_net(s["net_up"], self.settings["net_unit"]),
                             "hist": [v for v in list(h["net_down"])[-HIST:]],
                             "adapter": main[0] if main else "", "link": main[1] if main else 0,
                             "since_boot": fmt_size(rx + tx) if rx is not None else ""},
                            **self._net_details(net, main, h, rx, tx, s)),
            "pc_info": self.pc_info(),
            "insights": self.insights(),
            "cooling": self._cooling,
            "cool_last": self._cool_last(),
            "status": {"cpu_sensor": t is not None, "gpu_sensor": gt is not None,
                       "fps": "ready" if fps.alive else (
                           "missing" if "not found" in (fps.status or "") else "idle")},
            "safe": {"active": self.safe_active, "game": self.safe_game},
            "why": why,                         # 1.41.0: why a reading shows "--" (engine.Missing)
            "can": self.readable(why, t, gt),   # 1.41.1: what can be read here
            "fans": [round(r) for _, r in self.fan_list() if r is not None],     # every fan's speed, for every page
            "err_new": self.err_new and bool(self.settings.data.get("err_offer", True)),    # 1.41.0: offer a report
            "now": self.now_box(),
            # every drive with a letter (Classic Home, 1.40.0): free / total in GB, % used
            "drives": [{"mount": r["mount"].rstrip("\\"), "free_gb": r["free"] / 1024 ** 3,
                        "total_gb": r["total"] / 1024 ** 3, "use": r["pct"]} for r in rows[:6]],
            "yp": self._yp_safe() if self.yourpc_open else None,
        }

    _net_x = None          # (time, adapter, ipv4)

    def _net_details(self, net, main, h, rx, tx, s):
        """What the Network usage page shows live (1.28.0): both speeds with their last minute,
        the active adapter (type, link speed, IPv4 address), the totals since start-up and today.
        The address and today's totals are read again every 30 s, not every second."""
        name = main[0] if main else ""
        now_t = time.time()
        x = self._net_x
        if x is None or now_t - x[0] > 30 or x[1] != name:
            ip = ""
            try:
                import socket
                for a in psutil.net_if_addrs().get(name, []):
                    if a.family == socket.AF_INET:
                        ip = a.address
                        break
            except Exception:
                pass
            x = self._net_x = (now_t, name, ip)
        td, tu, _ = self.net_today()
        return {"down_bps": s.get("net_down"), "up_bps": s.get("net_up"), "today": self.net_today()[2], "today_part": self.net_usage.partial(),
                "hist_up": [v for v in list(h["net_up"])[-HIST:]],
                "kind": getattr(net, "kinds", {}).get(name, "") if name else "",
                "ipv4": x[2], "connected": bool(name),
                "rx": fmt_size(rx) if rx is not None else "", "tx": fmt_size(tx) if tx is not None else "",
                "today_down": self._size(td) if td is not None else "", "today_up": self._size(tu) if tu is not None else ""}

    TODAY_EVERY = 30.0
    _today = (0.0, -1, (None, None, ""))

    def net_today(self):
        """Today's traffic since midnight: (down, up, both as text) - the one number of Home, Hardware and Network usage
        (1.41.1; Home counted only what Lmonitor saw itself, the page Windows' records too). NetUsage: Windows'
        records, and Lmonitor's own count for the time after the newest one."""
        now, ver = time.time(), self.net_usage.version
        t, v, val = self._today
        if not 0 <= now - t < self.TODAY_EVERY or v != ver:
            try:
                if self.net_usage.pending():        # no number rather than a much too low one (642 MB instead of 8.4 GB)
                    return None, None, ""
                d = self.net_usage.today()
                val = (d["down"], d["up"], self._size(d["down"] + d["up"]))
            except Exception:
                Logger.error("network: today")
                val = (None, None, "")
            self._today = (now, ver, val)
        return val

    def usage_first_read(self):
        """Windows' records are read once by itself (a copy of its file, a few seconds in the background), so "today" on
        Home is whole before the Network usage page was ever opened. Only as administrator and never while a game runs.
        -> True when it started or is not needed (any more)."""
        nu = self.net_usage
        if nu.loaded or nu.busy or nu.error or not WinApi.is_admin():
            return True
        if self.game is not None or self._game_fps() is not None or self.safe_active:
            return False
        nu.refresh()
        return True

    def _yp_safe(self):
        try:
            return self.yourpc_live()
        except Exception:
            Logger.error("your pc live")
            return None

    _last_sess, _last_sess_t = None, 0.0
    _boot = None
    _plan, _plan_bg = "", None

    def _read_plan(self):
        from lmonitor.engine import PowerManager
        p = PowerManager.active()
        self._plan = p["name"] if p else ""

    def pc_info(self):
        """The "This PC" card: up time, battery, power plan, last PC check. Cheap: the power
        plan is read on its own thread every 5 minutes, the rest are single quick calls."""
        inf = self.telemetry.info
        out = {"windows": inf.windows or "", "driver": inf.nvidia_driver or (inf.gpu_drivers[0][1] if inf.gpu_drivers else "")}
        try:
            if self._boot is None:
                self._boot = psutil.boot_time()
            up = max(0, int(time.time() - self._boot))
            out["uptime"] = ("%d d %d h" % (up // 86400, up % 86400 // 3600) if up >= 86400
                             else "%d h %d min" % (up // 3600, up % 3600 // 60))
        except Exception:
            out["uptime"] = ""
        try:
            bat = psutil.sensors_battery()
        except Exception:
            bat = None
        out["battery"] = None if bat is None else {"pct": None if battery_pct(bat) is None else round(battery_pct(bat)), "plugged": bool(bat.power_plugged)}
        if self._plan_bg is None:
            self._plan_bg = BackgroundReader(self._read_plan, 300.0, "power plan")
        self._plan_bg.poke()
        out["plan"] = self._plan
        out["scan_when"] = self._when(self.scanner.when) if self.scanner.when else ""
        return out

    def now_box(self):
        """What is going on right now, for the Home page: the game in front and its frame
        rate, the session recorder, the last saved session. Real values or None."""
        game = None
        try:
            if self.fps.alive:
                cur, snap = self.fps.current(), self.fps.snapshot(False)
                # a VPN, a browser, a player ... redraws its window too: only a game is "played" (the recorder's own rule)
                if cur and snap and not never_game(*cur[:2]):
                    game = {"name": self.game_name(cur[1]), "fps": round(snap[0]), "avg": round(snap[1]),
                            "low": round(snap[2]) if snap[2] else None}
        except Exception:
            Logger.error("now box fps")
        text, rec = "", False
        try:
            text, rec = self.sessions.status()
        except Exception:
            Logger.error("now box session")
        now = time.monotonic()
        if now - self._last_sess_t > 15 or not self._last_sess_t:      # the database: not every second
            self._last_sess_t = now
            self._last_sess = None
            try:
                for it in self.session_store.list():
                    if not it["summary"].get("live"):
                        sm = it["summary"]
                        self._last_sess = {"game": self.game_name(it["game"]), "when": self._when(it["start"]),
                                           "avg_fps": sm.get("avg_fps"), "low1": sm.get("low1"),
                                           "duration": it.get("duration") or sm.get("duration"), "start": it.get("start")}
                        break
            except Exception:
                Logger.error("now box last session")
        return {"game": game, "session": text, "recording": bool(rec), "last": self._last_sess}

    def _cpu_note(self, temp):
        """Why the CPU temperature is missing (real reason), else ""."""
        if temp is not None:
            return ""
        if self.safe_active:
            return "Paused while a game with anti-cheat is open"
        if not WinApi.is_admin():
            return "Administrator rights are needed for the temperature"
        hint = self.telemetry._cpu_hint(None) or ""
        return hint.replace("n/a", "").strip(" ()") or "CPU temperature cannot be read"

    def interval_ms(self):
        return int(self.telemetry.interval * 1000)

    def _cpu_name(self):
        try:
            return (self.host.cpu_name_raw or self.telemetry.info.cpu_registry or "").strip()
        except Exception:
            return ""

    def _gpu_name(self):
        try:
            n = self.gpu.display_name()
            return pretty_name(n) if n else ""
        except Exception:
            return ""

    @staticmethod
    def _user():
        try:
            return getpass.getuser()
        except Exception:
            return ""

    def hardware_sections(self, tab):
        """Hardware rows grouped into sections [{title, rows}], and split in
        two columns of similar height for the page."""
        secs = self.sections(self.hardware(tab))
        cols, heights = [[], []], [0, 0]
        for sec in secs:
            i = 0 if heights[0] <= heights[1] else 1
            cols[i].append(sec)
            heights[i] += len(sec["rows"]) + 2
        return cols

    # ---- hardware page
    def hardware(self, tab):
        """Rows of one Hardware tab: ("head", t) / ("row", k, v[, color]) /
        ("bar", k, v, fraction). Reads cached telemetry only."""
        rows = getattr(self.telemetry, HW_TABS[tab][1])()
        return [list(r) for r in rows]

    # ---- settings (validated by the engine, saved by the caller)
    def settings_view(self):
        d = deepcopy(self.settings.data)
        d["value_hex"] = self.value_hex()
        d["group_colors"] = self.group_colors()
        d["sys_anim"] = self.windows_animations()
        return d

    @staticmethod
    def windows_animations():
        """Windows' "Animation effects" switch (Settings > Accessibility > Visual effects)."""
        try:
            import ctypes
            v = ctypes.c_int(1)
            if ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(v), 0):  # SPI_GETCLIENTAREAANIMATION
                return bool(v.value)
        except Exception:
            pass
        return True

    def _take(self, cfg):
        """The checked settings of `cfg`, a changed copy. Only what is different now is written: another thread may have
        noted something of its own meanwhile (a game's name, the scan's version)."""
        data = self.settings.data
        for k, v in Settings._clean(cfg).items():
            if k not in data or data[k] != v and (k in Settings.DEFAULTS):
                data[k] = v

    def set_setting(self, key, value):
        """Set one setting through the engine's validation. -> True if known."""
        if key not in Settings.DEFAULTS:
            return False
        cfg = deepcopy(self.settings.data)
        cfg[key] = value
        self._take(cfg)
        self.settings.note_change([key])
        if key == "profiles_on" and not value and self.settings.game:
            self.game = None
            self.settings.end_game()
        self.overlay_changed()
        return True

    def set_many(self, values):
        """Several settings that only make sense together (a saved place = monitor + x +
        y + "custom"): all are put in first, then checked once. One at a time the check
        would throw away an x that has no y yet."""
        if any(k not in Settings.DEFAULTS for k in values):
            return False
        cfg = deepcopy(self.settings.data)
        cfg.update(values)
        self._take(cfg)
        self.settings.note_change(list(values))
        self.overlay_changed()
        return True

    def set_show(self, key, on):
        if key not in Metrics.KEYS:
            return False
        if not on and not any(v for k, v in self.settings.data["show"].items() if k != key):
            return False                            # 1.42.0: one number always stays (an empty bar looks broken)
        self.settings.data["show"][key] = bool(on)
        changed = ["show"]
        if OverlayPresets.current(self.settings.data) == "custom":     # 1.41.0: the Custom preset keeps its own numbers
            self.settings.data["ov_custom"] = dict(self.settings.data["show"])
            changed.append("ov_custom")
        self.settings.note_change(changed)
        self.overlay_changed()
        return True

    def overlay_preset(self):
        return OverlayPresets.current(self.settings.data)

    def set_overlay_preset(self, key):
        """Pick a look on the Overlay page; the switch stays as it is."""
        vals = OverlayPresets.values(key, self.settings.data)
        return vals is not None and self.set_many(vals)

    def next_overlay_look(self):
        """Ctrl + the overlay's key: the next look; switched off, the last one comes back."""
        s = self.settings.data
        if not OverlayPresets.is_on(s):
            return self.set_overlay_on(True)
        return self.set_overlay_preset(OverlayPresets.after(s))

    def set_overlay_on(self, on):
        """The one switch of the overlay (the sidebar, F9, the tray)."""
        return self.set_many(OverlayPresets.switch(self.settings.data, on))

    def overlays_on(self):
        return OverlayPresets.parts(self.settings.data)

    def set_overlay_part(self, key, on):
        """The sidebar's switch of one overlay: "bar" / "dash" / "graph"."""
        vals = OverlayPresets.part(self.settings.data, key, on)
        return bool(vals) and self.set_many(vals)

    def ui_style(self, mode=None, accent=None):
        """Colors and size of the window (plain data, no UI)."""
        d = Theme.ui_colors(mode or self.settings["ui_mode"], accent or self.settings["ui_accent"],
                            self.settings.data.get("ui_solid") is True)
        d["zoom"] = self.settings["ui_scale"] / 100.0
        return d

    def set_order(self, order):
        self.settings.data["order"] = Metrics.clean_order(order)
        self.settings.note_change(["order"])

    def reset_settings(self):
        """The overlays' look and place back to the start (1.42.0: nothing else; it wiped nearly every setting)."""
        self.settings.note_change(self.settings.reset_overlay())

    def save_settings(self, wait=True):
        self.settings.save(wait)

    @staticmethod
    def value_hex():
        return Theme.WHITE

    @staticmethod
    def vendor(name, cpu=False):
        """The maker of a part from its name, when it has a colour of its own (Theme.BRANDS), else ""."""
        low = (name or "").lower()
        v = ("amd" if "ryzen" in low or "amd" in low else "intel" if "intel" in low else "") if cpu else gpu_vendor(name)
        return v if v in Theme.BRANDS else ""

    def vendors(self):
        """(processor, graphics card) of this PC."""
        g = self.gpu.vendor()
        return (self.vendor(self.host.cpu_name_raw or self.telemetry.info.cpu_registry or "", True),
                g if g in Theme.BRANDS else self.vendor(self.gpu.display_name()))

    def brands(self):
        """{cpu, gpu: [dark, light]}: the colours the window draws them in; ["", ""] = not known, the usual data colours."""
        two = [Theme.brand(*self.vendors(), i) for i in (0, 1)]
        return {"cpu": [x[0] for x in two], "gpu": [x[1] for x in two]}

    def group_colors(self):
        cols = dict(Theme.OVERLAY_GROUPS)
        c, g = Theme.brand(*self.vendors(), 2)      # 1.43.0: the makers' own colours, light enough for small text on dark glass
        cols.update({k: v for k, v in (("CPU", c), ("GPU", g)) if v})
        return cols

    # ---- overlay
    def overlay_read(self, game=False):
        """One reading of the bar's items (worker thread). -> {key: (text, color)}.
        The sensors are read at most once per Refresh interval - while a game draws (game=True,
        1.30.1) every OverlayModel.FAST s, with the card and network read that often too; the FPS
        items (cheap, from memory) are refreshed on every call."""
        need = self.overlay_model.need()
        now = time.monotonic()
        card = self.settings.get("ov_design") == "card"
        game = game or card             # the card's rings move all the time: read for them twice a second
        period = OverlayModel.FAST if game else max(0.5, float(self.settings["refresh"]))
        if now - self._sys_t >= period - 0.05 or not self._sys_cache:
            try:
                self._sys_cache = self.overlay_model.system(need, fast=game)
                self._sys_ok = now
            except Exception:
                Logger.error("overlay reading")
                if now - self._sys_ok > self.OLD_AFTER:     # it fails again and again: "--", not the last numbers
                    self._sys_cache = {}
            self._sys_t = now
        out = dict(self._sys_cache)
        if need.get("FPS"):
            om = self.overlay_model
            # 1.31.5: the graph has a fixed time scale (the newest CARD_GRAPH_SECS s); 1.40.0: the bar's too
            items, graph = om.frames(card or om.show.get("graph", False), OverlayModel.CARD_GRAPH_SECS)
            out.update(items)
            out["__graph"] = graph
        return out

    OLD_AFTER = 6.0             # s without a new reading before a number is no longer shown as live
    _sys_ok = 0.0

    def overlay_changed(self):
        """Settings changed: read the sensors again on the next round."""
        self._sys_t = 0.0

    def ensure_fps(self):
        """PresentMon runs all the time: every game is recorded (1.42.0: no switch for it any more).
        Retried at most every 10 seconds."""
        self._fps_watch(True)
        if not self.fps.alive:
            now = time.monotonic()
            if now - self._fps_try >= 10:
                self._fps_try = now
                self.fps.start()

    # ---- 1.43.0: what is off right now (engine/overlaywatch.py), for the bar and the dashboard
    WATCH_EVERY = 0.25
    _watch, _watch_t, off_now = None, 0.0, frozenset()

    def watch_tick(self):
        """Look again whether something is off (the overlay's thread, only while an overlay is on)."""
        now = time.monotonic()
        if now - self._watch_t < self.WATCH_EVERY:
            return
        self._watch_t = now
        if self._watch is None:
            self._watch = OverlayWatch()
        w, S = self._watch, self.settings
        vals = {k: (self.telemetry.snap or {}).get(k) for k in w.GROUP}
        # the graph overlay's own readings (4 a second), only while they are being read: they stand still when it is off
        if 0 <= time.time() - self._hud_t < 2.0:
            vals.update({k: v for k, v in (self._hud_live or {}).items() if k in w.GROUP and v is not None})
        # and the numbers the bar shows: the one that turns orange is the one that is compared
        if 0 <= now - self._sys_ok < 3.0:
            for k in ("c_use", "c_temp", "g_use", "g_temp", "g_hot", "r_use"):
                m = re.match(r"(\d+)", self._sys_cache.get(k, ("",))[0])
                if m:
                    vals[k] = float(m.group(1))
        self.off_now = frozenset(w.look(vals, now, S["alert_cpu"], S["alert_gpu"], S["alerts_off"]))

    OVERLAY_TAGS = {"avg": "avg", "low": "1% Low", "g_hot": "hot", "r_swap": "swap"}
    OVERLAY_PREFIX = ("Avg ", "1%Low ", "Swap ")
    _OVERLAY_NUM = re.compile(r"^([\u2193\u2191]\s*)?(--|N/A|\u2014|~?\d[\d.]*(?:/\d[\d.]*)?)\s*(.*)$")

    @staticmethod
    def overlay_dash(text):
        """A missing reading as the overlay shows it, over a game and in the previews (1.41.1): one dash, never "N/A" or "--"
        and no unit after it ("Avg N/A" -> "Avg —", "-- ms" -> "—", one silent fan of two -> "CPU — · GPU 2700 rpm")."""
        t = re.sub(r"N/A|--", "—", str(text))
        return "—" if re.match(r"—\s*ms$", t) else t

    @classmethod
    def overlay_parts(cls, key, text):
        """'62°C' -> ('', '62', '°C'); 'Avg 118' -> ('avg', '118', ''); '1%Low 90' -> ('1% Low', '90', '');
        '↓ 1.2 MB/s' -> ('↓', '1.2', 'MB/s'). The bar draws the number big, the rest small (1.30.0).
        Text it cannot split (the fan list) stays whole in value."""
        t = str(text)
        for p in cls.OVERLAY_PREFIX:
            if t.startswith(p):
                t = t[len(p):]
                break
        tag = cls.OVERLAY_TAGS.get(key, "")
        m = cls._OVERLAY_NUM.match(t)
        if not m:
            return tag, t, ""
        arrow, value, unit = m.groups()
        if arrow:
            tag = arrow.strip()
        return tag, value, unit.strip()

    # ---- the window's previews of the overlay (1.41.1): no "N/A" and no "--" there
    DASH = {"avg": "Avg \u2014", "low": "1%Low \u2014", "r_swap": "Swap \u2014", "n_down": "\u2193 \u2014", "n_up": "\u2191 \u2014"}
    _pv_good = None

    def preview_texts(self, texts):
        """-> (texts, last). A reading that is missing right now shows its last real value: the newest one since the
        start, for the FPS numbers also those of the last saved game; without either a dash. last: the FPS shown is such
        an earlier one (the page says so)."""
        if self._pv_good is None:
            self._pv_good = {}
            try:
                sm = (max(self.session_store.list(), key=lambda x: x["start"], default=None) or {}).get("summary") or {}
                avg, low = sm.get("avg_fps"), sm.get("low1")
                if avg:
                    self._pv_good.update(fps=("%.0f" % avg, None), avg=("Avg %.0f" % avg, None), ft=("%.1fms" % (1000.0 / avg), None))
                    if low:
                        self._pv_good["low"] = ("1%%Low %.0f" % low, None)
            except Exception:
                Logger.error("preview values")
        good, out, last = self._pv_good, dict(texts), False
        try:
            more = self.overlay_model.from_snap(self.telemetry.snap or {})
        except Exception:
            Logger.error("preview readings")
            more = {}
        if texts.get("__fans"):
            more["fans"] = (texts["__fans"], None)
        texts = dict(texts)
        for key, v in more.items():             # not read for the chosen preset: the window's own newest reading
            if texts.get(key) is None or re.search(r"N/A|--", texts[key][0]):
                texts[key] = out[key] = v
        for key in Metrics.KEYS:
            v = texts.get(key)
            if v is not None and key != "graph" and not re.search(r"N/A|--", v[0]):
                good[key] = v
            elif key == "g_hot" and key not in good:
                continue                            # a card without a hot spot: overlay_view leaves it out
            elif key in good:
                out[key] = good[key]
                last = last or key == "fps"
            elif key != "graph":
                out[key] = (re.sub(r"--", "\u2014", v[0]) if v is not None and key == "fans" and "N/A" not in v[0]
                            else self.DASH.get(key, "\u2014"), None)
        if texts.get("__graph"):
            good["__graph"] = texts["__graph"]
        elif good.get("__graph"):
            out["__graph"] = good["__graph"]
        return out, last

    def overlay_view(self, texts, show=None, off=None, simple=None):
        """Compose what the bar draws: groups in the user's order, only the
        items that are switched on. Plain data (no colors resolved by the UI).
        show (1.41.0): another set of numbers (the Overlay page's fixed previews), else the user's.
        1.43.0: the Simple bar is white; what is off (watch_tick) says so with "off": the bar opens, orange, for it. The numbers of
        Custom and Dashboard have the colour of their temperature or load, "tone" (engine.Thresholds; user, 2026-12-25)."""
        om = self.overlay_model
        simple = om.simple if simple is None else simple
        off = self.off_now if off is None else off
        tones = {} if simple else {k: v[1] for k, v in texts.items() if not k.startswith("__") and v[1] and v[1] != Theme.WHITE}
        show, gc = (show if show is not None else om.show if simple else self.settings.show), self.group_colors()
        bad = {"r_amt": "r_use"}
        groups = []
        for gname, items in Metrics.ordered(self.settings["order"]):
            vis = [it for it in items if show.get(it[0])]
            if not vis:
                continue
            hot = {k for k in off if OverlayWatch.GROUP[k] == gname.lower()}
            if hot and simple:              # while a part is off: its load and temperature side by side, also when not picked
                extra = {k for k in hot.union(OverlayWatch.PAIR[gname]) if not show.get(k)}
                if any(texts.get(k, ("--",))[0] == "--" for k in extra):      # not read for the bar ("--"): from the window's own readings
                    texts = dict(self.overlay_model.from_snap(self.telemetry.snap or {}), **{k: t for k, t in texts.items() if not (k in extra and t[0] == "--")})
                extra = {k for k in extra if k in texts and texts[k][0] != "--"}
                vis = [it for it in items if show.get(it[0]) or it[0] in extra]
            rows = []
            for key, label, _w in vis:
                if key == "graph":
                    continue
                text = texts.get(key, ("--", None))[0]
                if key == "g_hot" and text == "--":
                    continue                    # a card without a hot spot: nothing to show
                text = Backend.overlay_dash(text)
                tag, value, unit = self.overlay_parts(key, text)
                rows.append({"key": key, "label": label, "text": text,
                             "tag": tag, "value": value, "unit": unit,
                             "tone": tones.get(key, ""), "off": bad.get(key, key) in off})
            if not rows and not any(it[0] == "graph" for it in vis):
                continue
            groups.append({"name": gname, "color": gc.get(gname, Theme.WHITE),
                           "items": rows,
                           "graph": any(it[0] == "graph" for it in vis)})
        # 1.31.2: the Card design's fixed values (plain texts; the card draws them its own way)
        card = {k: Backend.overlay_dash(texts.get(k, ("--", None))[0]) for k in OverlayModel.CARD_KEYS if k != "graph"}
        game = not re.search(r"N/A|--|—", texts.get("fps", ("--", None))[0])
        card.update(game=game, reads=bool(self.fps.alive))
        return {"groups": groups, "graph": texts.get("__graph"), "card": card, "simple": simple, "off": sorted(off), "tones": tones,
                "tints": {k: gc[k] for k in ("GPU", "CPU", "RAM") if gc.get(k)},
                "graph_gap": texts.get("__graph_gap", 0.0), "graph_ms": texts.get("__graph_ms", 0.0)}

    # ---- the Overlay page's fixed previews (1.41.1): sample numbers in the user's own choice, order and colours
    def sample_bars(self):
        """{"minimal", "alert", "custom", "card", "idle"}: what overlay_view gives, made of OverlaySample only (nothing
        is read). "alert": the Simple bar when something is off; "idle": the dashboard with no game open."""
        t = dict(self.overlay_model.from_snap(OverlaySample.SNAP), **OverlaySample.FRAMES)
        t["fans"] = (OverlaySample.fans_text(), None)
        graph = OverlaySample.frames()

        def view(show, simple=False):
            return self.overlay_view(dict(t, __graph=graph if show.get("graph") else None), show, off=(), simple=simple)
        s = self.settings
        own = dict(s["show"])
        if OverlayPresets.current(s.data) != "custom" and s.get("ov_custom"):
            own.update(s["ov_custom"])
        rest = dict(t, fps=("N/A", None), g_use=("4%", None), c_use=("12%", None), g_temp=("41°C", None), c_temp=("48°C", None))
        rest_view = self.overlay_view(rest, OverlayModel.CARD_SHOW, off=(), simple=False)
        rest_view["card"]["reads"] = True
        simple = dict(OverlayPresets.simple_show(), low=True)
        # the Simple bar at the moment something is off: a hot processor
        warm = self.overlay_view(dict(t, c_use=("92%", None), c_temp=("%d°C" % (OverlayWatch.CPU_HOT + 3), None)), simple, off=("c_temp",), simple=True)
        return {"minimal": view(simple, True), "alert": warm,
                "custom": view(own), "card": view(OverlayModel.CARD_SHOW),
                "idle": rest_view}

    def sample_huds(self):
        """The same for the graph overlay: hud_view's form, with fixed lines."""
        return [self._sample_hud(p) for p in Settings.HUD_PREFIXES]

    def _sample_hud(self, prefix):
        S, items = self.settings, []
        realtime = S[prefix + "window"] == 0
        n = int(Hud.CAPSULE_SECONDS / Hud.REALTIME_SLOT) if realtime else self.HUD_POINTS
        accent, colors = Hud.theme(S[prefix + "theme"])
        for i, key in enumerate(S[prefix + "items"]):
            title, unit, fixed = Hud.ITEMS[key]
            c = colors[i % len(colors)]
            it = {"key": key, "title": title, "unit": unit, "color": c, "late_ms": 0.0}
            if key == "fans":
                lines = [{"name": f, "series": OverlaySample.series(f, n), "color": colors[(i + j) % len(colors)], "text": "%d" % rpm}
                         for j, (f, rpm) in enumerate(OverlaySample.FANS)]
                it["text"] = "%d" % max(v for _, v in OverlaySample.FANS)
            else:
                lines = [{"series": OverlaySample.series(key, n)}]
                it["text"] = self._hud_text(key, OverlaySample.LINES[key][0])
            seen = [v for l in lines for v in l["series"]]
            it.update(series=lines[0]["series"], max=fixed or (max(self.fan_full(), self._nice_max(seen, 0.1)) if key == "fans" else self._nice_max(seen, self.HUD_FLOOR.get(key, 10))))
            if len(lines) > 1:
                it["lines"] = lines
            items.append(it)
        return {"items": items, "accent": accent, "realtime": realtime, "points": n, "extra": 0,
                "end_ms": 0.0, "slot_ms": 1000.0, "delay_ms": 0.0}

    # ================================================= graph overlay (HUD)
    LATE = 1.5                            # a sliding line waits this many readings, so it never runs out of them
    HUD_POINTS = 60                       # points per chart (the frame-time chart: 2x)
    HUD_FLOOR = {"fps": 60, "ft": 20, "g_pow": 40, "c_pow": 30}   # smallest scale top

    HUD_KEYS = ("fps", "ft", "g_temp", "c_temp", "g_use", "c_use", "r_use", "g_pow", "c_pow",
                "net_down", "net_up", "g_hot")
    HUD_FAST = {"g_use": True, "g_temp": True, "g_pow": True, "g_clk": True, "g_mem": True}

    def _hud_active(self):
        """Prefixes of the graph overlays that are switched on."""
        S = self.settings
        return [p for p in Settings.HUD_PREFIXES if S[p + "on"]]

    def hud_wants_fps(self):
        return any(k in ("fps", "ft") for p in self._hud_active() for k in self.settings[p + "items"])

    graph_fast = False                  # a page of the window shows real-time charts

    def hud_realtime(self):
        """Are fast readings (4 a second) needed now?"""
        return self.graph_fast or any(self.settings[p + "window"] == 0 for p in self._hud_active())

    def hud_period(self):
        """Seconds between two graph-overlay readings."""
        if not self.hud_realtime():
            return 1.0
        return Hud.FPS_PERIOD if self._fps_charted() else Hud.REALTIME_PERIOD

    def _fps_charted(self):
        """Does a real-time chart show a game's FPS or frame time now? Those come from memory (cheap) and
        are read 8 times a second; everything else stays at 4."""
        shown = self.hud_wants_fps() or (self.graph_fast and "fps" in (self.settings.get("graph_lines") or ()))
        return bool(shown and time.time() - self._fps_seen < 3.0)

    _fps_seen, _hud_rest = 0.0, 0.0

    def hud_tick(self, now=None, min_gap=None):
        """One graph-overlay reading when it is due (worker thread). Normal spans reuse the
        dashboard's reading of each second; real time reads 4x a second, but only cheap
        sources: NVML (NVIDIA), Windows CPU / RAM counters and PresentMon's frame list.
        CPU temperature / power stay at the once-a-second sensor reading. -> True if read."""
        now = time.time() if now is None else now
        period = self.hud_period()
        # min_gap: the once-a-second reading of sample() only skips a turn when the last
        # reading is very new (it skipped whenever one was under 0.85 s old - right after
        # the fast readings of another page stopped, two turns in a row: a 1.7 s hole)
        if now - self._hud_t < (period * 0.85 if min_gap is None else min_gap):
            return False
        since, self._hud_t = self._hud_t or now - period, now
        live = self.telemetry.snap or {}
        # the once-a-second reading stopped (a sensor call that never comes back): its numbers are old
        t_snap = getattr(self.telemetry, "_last", None)
        if t_snap and not -5 < time.time() - t_snap < self.OLD_AFTER + 2.5 * self.telemetry.interval:
            live, self._hud_live = {}, {}
        # 1.28.2: a once-a-second value goes in once, when that reading is new. Before, in real time
        # (4 readings a second) the same old value went in 4 times and the line came out in steps;
        # now the line runs straight from one real reading to the next (GraphHistory joins short holes)
        # the sampler puts a NEW dict in snap at the end of each reading (a stand-in without a
        # sampler clock counts as new every time)
        stamp = id(live) if hasattr(self.telemetry, "_last") else None
        fresh = stamp is None or stamp != self._hud_snap
        self._hud_snap = stamp
        slow = ("g_temp", "c_temp", "g_use", "c_use", "r_use", "g_pow", "c_pow", "net_down", "net_up", "g_hot")
        vals = {k: (live.get(k) if fresh else None) for k in slow}
        rest = now - self._hud_rest >= Hud.REALTIME_PERIOD * 0.85 or now < self._hud_rest
        if self.hud_realtime() and rest:
            self._hud_rest = now
            try:
                use, temp, pw, clk, mem = self.gpu.read(self.HUD_FAST, nvml_only=True)
                self._fast_more = {"g_clk": clk, "g_mem": list(mem) if mem else None}
                if self.gpu.available:
                    vals.update(g_use=use, g_temp=temp, g_pow=pw)
                # CPU usage from GetSystemTimes (own counters, one cheap call: CpuLoad), RAM from
                # one call too: both really read 4 times a second
                if self._hud_load is None:
                    self._hud_load = CpuLoad()
                # a load is always over a span: the newest half second (1.43.0; a whole one came late to the line)
                self._hud_cpu.append(self._hud_load.read())
                vals["c_use"] = sum(self._hud_cpu) / len(self._hud_cpu)
                vals["r_use"] = psutil.virtual_memory().percent
                if self.graph_fast:                 # only pages of the window show these two; with an overlay alone once a second is enough
                    if self.gpu.available:
                        vals["g_hot"] = self.gpu.hot()
                    vals["net_down"], vals["net_up"] = self._net_now()
                if self.yourpc_open:                # Home / Hardware: the rest of their numbers
                    self._fast_more.update(drives=self._disk_now(), ram_gb=psutil.virtual_memory().used / 1024 ** 3)
            except Exception:
                Logger.error("hud fast read")
        prev = self._hud_live or {}
        st = self.fps.recent_stats(since) if self.fps.alive else None
        vals["fps"], vals["ft"] = (st if st else (None, None))
        if st:
            self._fps_seen = now
        fans = None
        if self.hud_wants_fans():
            fl, ft = self.fan_list(fast=True, with_time=True)
            vals["fans"] = fl
            if ft > self._hud_fan_t:            # a new reading only (no repeated old value)
                self._hud_fan_t = ft
                fans = {n: float(r) for n, r in fl if r is not None}
        self.hud_hist.add(vals, fans, now)
        # the numbers on screen: a value that was not read this time keeps the last reading
        # (it is not old: the once-a-second reading); a sensor that gives nothing shows "--"
        self._hud_live = {k: (v if v is not None or fresh or k in ("fps", "ft", "fans") else prev.get(k))
                          for k, v in vals.items()}
        return True

    _fast_more = {}                     # readings only the numbers of Home and Hardware use
    _io_q = None

    def _disk_now(self):
        """{Windows' disk number: [read, write]} in MB/s over the newest second."""
        now = time.monotonic()
        io = {k[13:]: (c.read_bytes, c.write_bytes) for k, c in (psutil.disk_io_counters(perdisk=True) or {}).items()
              if k.lower().startswith("physicaldrive")}
        if self._io_q is None:
            self._io_q = deque()
        q = self._io_q
        if q and now - q[-1][0] > 2.5:
            q.clear()                               # a pause: start again
        q.append((now, io))
        while len(q) > 2 and now - q[1][0] >= 1.0:
            q.popleft()
        dt, old = now - q[0][0], q[0][1]
        if dt < 0.15:
            return {}
        return {k: [max(0, r - old[k][0]) / dt / 1e6, max(0, w - old[k][1]) / dt / 1e6]
                for k, (r, w) in io.items() if k in old}

    def _net_now(self):
        """Download / upload in bytes a second over the newest second, from Windows' own byte counters
        of the real adapters (about 1 ms a call). (None, None) when Windows does not answer."""
        table = interface_table()
        now = time.monotonic()
        if not table:
            self._hud_net.clear()
            return None, None
        up = [t for t in table.values() if t.up and t.hardware] or [t for t in table.values() if t.up]
        cur = (now, len(up), sum(t.recv for t in up), sum(t.sent for t in up))
        q = self._hud_net
        if q and (q[-1][1] != cur[1] or now - q[-1][0] > 2.5 or cur[2] < q[-1][2] or cur[3] < q[-1][3]):
            q.clear()                               # an adapter came or went, or a pause: start again
        q.append(cur)
        while len(q) > 2 and now - q[1][0] >= 1.0:
            q.popleft()
        dt = cur[0] - q[0][0]
        if dt < 0.15:
            return None, None
        return (cur[2] - q[0][2]) / dt, (cur[3] - q[0][3]) / dt

    # the small live charts of the window (Your PC, Classic, Network usage): the newest LIVE_SECS
    LIVE_SECS = 30
    LIVE_KEYS = ("c_use", "g_use", "r_use", "c_temp", "g_temp", "net_down", "net_up")

    NET_BRIDGE = 5.0            # s: a hole up to this long is joined, a longer one is drawn as no traffic

    @staticmethod
    def _no_holes(vals, short):
        """A speed line without holes between its first and last reading (an adapter that came or went, a reading that
        was late): short ones go straight on, longer ones lie at 0. Before the first reading nothing is made up."""
        out, last = list(vals), None
        for i, v in enumerate(vals):
            if v is None:
                continue
            if last is not None:
                for j in range(last + 1, i):
                    out[j] = round(vals[last] + (v - vals[last]) * (j - last) / (i - last), 1) if i - last <= short else 0.0
            last = i
        return out

    @staticmethod
    def _since_pause(out, keys, short):
        """1.43.0: nothing is read while the window is covered or shows another page, and that left pieces of line behind.
        A pause (neither the processor nor the RAM was read) up to `short` slots is joined; after a longer one the lines
        start again, so what is seen is one line of real readings."""
        read = [i for i, (a, b) in enumerate(zip(out["c_use"], out["r_use"])) if a is not None or b is not None]
        start = 0
        for a, b in zip(read, read[1:]):
            if b - a - 1 > short:
                start = b
            elif b - a > 1:
                for k in keys:
                    v, w = out[k][a], out[k][b]
                    if v is not None and w is not None:
                        out[k][a + 1:b] = [round(v + (w - v) * (i - a) / (b - a), 1) for i in range(a + 1, b)]
        for k in keys:
            out[k] = [None] * start + out[k][start:]

    def live_view(self):
        """Their lines on fixed time slots (as the real-time charts) and the newest readings."""
        w = Hud.REALTIME_PERIOD
        n = int(self.LIVE_SECS / w)
        late = w * 1.5
        delay, slow = w + late, w + late + self.slow_late()
        extra = math.ceil(slow / w) + 2
        latest = self.hud_hist.latest() or time.time()
        s = self.hud_hist.series(w * (n + extra), n + extra, latest, max(2.5, self.telemetry.interval * 2.2))
        live = self._hud_live or {}
        out = {k: [None if v is None else round(v, 1) for v in s.get(k) or []] for k in self.LIVE_KEYS}
        self._since_pause(out, self.LIVE_KEYS, int(self.NET_BRIDGE / w))
        for k in ("net_down", "net_up"):                    # 1.41.1: one line without holes
            out[k] = self._no_holes(out[k], int(self.NET_BRIDGE / w))
        out.update(points=n, extra=extra, end_ms=s["end_ms"], slot_ms=w * 1000.0, delay_ms=delay * 1000.0,
                   slow_ms=slow * 1000.0, now=self._now_numbers(live))
        return out

    _now_held, _now_t, _net_now_t = None, 0.0, 0.0

    def _now_numbers(self, live):
        """The readings for the numbers of the window: all of them together, once per Refresh interval
        (a second), as up to 1.31.5 - 4 times a second they could not be read. The lines next to them
        still follow every reading."""
        now, out = time.monotonic(), self._now_fresh(live)
        if (self._now_held is None or set(out) != set(self._now_held)
                or not 0 <= now - self._now_t < self.telemetry.interval - 0.05):
            self._now_held, self._now_t = out, now
        # 1.41.1: the network speeds every second, also with a slower Refresh interval
        if not 0 <= now - self._net_now_t < 0.95:
            self._net_now_t = now
            self._now_held = dict(self._now_held, net_down=out["net_down"], net_up=out["net_up"])
        return self._now_held

    def _now_fresh(self, live):
        snap = self.telemetry.snap or {}
        out = {k: live.get(k) for k in self.LIVE_KEYS + ("g_pow", "c_pow", "g_hot")}
        out["fans"] = [round(r) for _, r in live.get("fans") or [] if r is not None]
        out["c_clk"] = snap.get("c_clk")
        out.update(self._fast_more)
        if out.get("g_clk") is None:
            out["g_clk"] = snap.get("g_clk")
        return out

    # readings that come once a second (the sensor library): their line is drawn this much later, so
    # the next reading is there before the line needs it and its end never jumps
    SLOW_LATE, SLOW_LATE_GAME = 1.1, 2.4        # while a game runs these are read every 2 s

    def slow_late(self):
        try:
            late = self.SLOW_LATE_GAME if self.cpu._bg.period > 1.5 else self.SLOW_LATE
        except Exception:
            late = self.SLOW_LATE
        return max(late, self.telemetry.interval * 1.1)
    SLOW_KEYS = ("c_temp", "c_pow", "fans")

    def hud_wants_fans(self):
        return self.graph_fast or any("fans" in self.settings[p + "items"] for p in self._hud_active())

    def _hud_fans_item(self, s, raw, live, slots, colors, i):
        """The graph overlay's fan chart: one line per fan (its own color) and the fastest one's speed as
        the value; no fans: "--" and no line."""
        now_list = live.get("fans") or []
        series = s.get("fans") or {}
        names = [n for n, _ in now_list] or sorted(series)
        lines, seen = [], []
        for j, n in enumerate(names):
            ser = list(series.get(n) or [None] * slots)
            seen += [v for v in ser if v is not None]
            v = dict(now_list).get(n)
            lines.append({"name": OverlayModel.fan_label(n), "series": ser, "color": colors[(i + j) % len(colors)],
                          "text": "--" if v is None else "%d" % round(v)})
        cur = dict(now_list)
        turning = [cur[n] for n in names if cur.get(n) is not None]
        text = "%d" % round(max(turning)) if turning else "--"          # 1.43.0: one number, the fastest fan's
        return {"key": "fans", "title": "Fans", "unit": "rpm", "text": text,
                "series": lines[0]["series"] if lines else [None] * slots, "lines": lines,
                "max": max([self.fan_full()] + seen),
                "color": colors[i % len(colors)]}

    @staticmethod
    def _nice_max(vals, floor):
        """Top of a scale: a round number a little above the data (never below `floor`)."""
        m = max([v for v in vals if v is not None] or [0]) * 1.08
        m = max(float(floor), m)
        p = 10 ** math.floor(math.log10(m))
        for f in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
            if m <= f * p + 1e-9:
                return f * p
        return 10 * p

    @staticmethod
    def _hud_text(key, v):
        if v is None:
            return "--"
        if key == "ft":
            return f"{v:.1f}"
        return f"{v:.0f}"

    @property
    def _hud_held(self):
        return self.__dict__.setdefault("_hud_held_", {})

    @property
    def _hud_calm(self):
        return self.__dict__.setdefault("_hud_calm_", {})

    def _hud_frames(self, prefix, live, now):
        """{"fps", "ft"}: what the bar shows; without the bar the same numbers from a reading of our own."""
        fps = live.get("fps")
        if fps is None:
            self._hud_calm.pop(prefix, None)
            return {"fps": None, "ft": None}
        om = getattr(self, "overlay_model", None)
        if om and not om.shown_frames or om and not 0 <= time.monotonic() - om.shown_frames[0] < 0.3:
            om.frames(False)
        if om and om.shown_frames:
            return {"fps": om.shown_frames[1], "ft": om.shown_frames[2]}
        c = self._hud_calm.setdefault(prefix, CalmNumbers(OverlayModel.CALM)).read({"fps": fps, "ft": fps}, now)
        return {"fps": c["fps"], "ft": 1000.0 / c["ft"] if c["ft"] else None}

    def hud_views(self):
        """One view per graph overlay (1 and 2)."""
        return [self.hud_view(p) for p in Settings.HUD_PREFIXES]

    def hud_view(self, prefix="hud_"):
        """What a graph overlay draws: one entry per chosen chart. Plain data; a missing
        sensor gives "--" and an empty line (never a made-up number).

        The charts sit on fixed time slots (like the Graphs page): `extra` slots are kept
        outside the plot so a new point is already drawn before it scrolls into view;
        end_ms / slot_ms / delay_ms let the overlay scroll smoothly between readings.
        1.43.0: it shows no warnings (user, 2026-12-25)."""
        S = self.settings
        realtime = S[prefix + "window"] == 0
        sec = Hud.CAPSULE_SECONDS if realtime else S[prefix + "window"]
        n = int(sec / Hud.REALTIME_SLOT) if realtime else self.HUD_POINTS
        w = sec / n
        period = self.hud_period()            # readings come at the fastest overlay's pace
        late = period * self.LATE                            # a reading may come this late
        extra = math.ceil((late + (self.slow_late() if realtime else 0)) / w) + 2
        now = time.time()
        latest = self.hud_hist.latest() or now
        # a once-a-second value is joined to the next one (it is not read 4 times a second)
        gap = max(4 * period, 2.5, self.telemetry.interval * 2.2) if realtime else GraphHistory.MAX_GAP
        s = self.hud_hist.series(w * (n + extra), n + extra, latest, gap)
        raw = self.hud_hist.raw(latest - sec)
        accent, colors = Hud.theme(S[prefix + "theme"])
        live = self._hud_live or {}
        # the line follows every reading, the number next to it stays readable (see CalmNumbers)
        # and it is the bar's number: the frame time said 14.9 ms in the bar and 17.5 (the slowest frame) here
        calm = self._hud_frames(prefix, live, now) if realtime else {}
        # the other numbers once a second, all together
        t_, held = self._hud_held.get(prefix, (0.0, None))
        if held is None or set(held) != set(live) or not 0 <= now - t_ < 0.95:
            held = dict(live)
            self._hud_held[prefix] = (now, held)
        items = []
        for i, key in enumerate(S[prefix + "items"]):
            title, unit, fixed = Hud.ITEMS[key]
            if key == "fans":
                items.append(self._hud_fans_item(s, raw, held, n + extra, colors, i))
                continue
            series = list(s.get(key) or [None] * (n + extra))
            seen = [v[key] for _, v in raw if v.get(key) is not None]
            items.append({"key": key, "title": title, "unit": unit,
                          "text": self._hud_text(key, calm.get(key, held.get(key))),
                          "series": series,
                          "max": fixed or self._nice_max(seen, self.HUD_FLOOR.get(key, 10)),
                          "color": colors[i % len(colors)]})
        for it in items:
            it["late_ms"] = self.slow_late() * 1000.0 if realtime and it["key"] in self.SLOW_KEYS else 0.0
        return {"items": items, "accent": accent, "window": sec, "realtime": realtime,
                "points": n, "extra": extra, "end_ms": s["end_ms"], "slot_ms": w * 1000.0,
                "delay_ms": (w + late) * 1000.0}

    # ================================================= tools pages (plain data)
    @staticmethod
    def _when(t):
        return time.strftime("%d %b %Y, %H:%M", time.localtime(t)) if t else ""

    @staticmethod
    def sections(rows):
        """("head", t) / ("row", k, v[, color]) / ("bar", ...) rows -> [{title, rows}]"""
        secs = []
        for r in rows:
            if r[0] == "head":
                secs.append({"title": str(r[1]), "rows": []})
                continue
            if not secs:
                secs.append({"title": "", "rows": []})
            secs[-1]["rows"].append({"kind": r[0], "a": str(r[1]),
                                     "b": str(r[2]) if len(r) > 2 else "",
                                     "c": r[3] if len(r) > 3 else None})
        return secs

    OPEN_TEXT = {"ms-settings:startupapps": "Open startup programs",
                 "control powercfg.cpl": "Open power settings",
                 "ms-settings:storagesense": "Open Storage Sense",
                 "devmgmt.msc": "Open Device Manager",
                 "eventvwr.msc": "Open Event Viewer",
                 "services.msc": "Open Services",
                 "ms-settings:gaming-gamemode": "Open Game Mode",
                 "SystemPropertiesPerformance.exe": "Open Performance options"}
    # issues Lmonitor itself can act on: area -> page that does it
    GOTO = {"Startup": "Optimizer", "Power": "Optimizer", "Settings": "Optimizer",
            "Disks": "Storage"}

    def tools_diag(self):
        r = self.scanner
        issues = [{"id": i["id"], "area": i["area"], "title": i["title"], "sev": i["sev"],
                   "word": DiagAnalyzer.SEV_WORD.get(i["sev"], ""),
                   "evidence": [str(e) for e in i["evidence"]],
                   "explain": i["explain"], "fix": i["fix"],
                   "open": i.get("open") or "",
                   "open_text": self.OPEN_TEXT.get(i.get("open") or "", ""),
                   "goto": self.GOTO.get(i["area"], "") if i["sev"] in ("warn", "notice", "info") else ""}
                  for i in r.issues]
        return {"running": r.running, "progress": r.progress, "has": bool(r.when),
                "when": self._when(r.when), "summary": r.summary or {}, "issues": issues}

    def tools_opt(self):
        o = self.optimizer
        startup = [{"key": i["key"], "name": i["name"], "where": i["where"],
                    "cmd": i["cmd"], "enabled": bool(i["enabled"])} for i in o.startup]
        plans = [dict(p) for p in o.plans] if o.plans else []
        settings = []
        for sid, it in GameSettings.ITEMS.items():
            st = o.settings.get(sid)
            if st:
                on = GameSettings.state(sid, st)
                if on is None:
                    continue
                settings.append({"sid": sid, "title": it["title"], "sub": it["sub"], "on": on,
                                 "good": bool(st[1]), "text": st[2], "button": it["button"]})
        presets = []
        for name, title, sub in o.PRESETS:
            if name == "battery" and not self.has_battery():       # a desktop PC: nothing to save
                continue
            presets.append({"name": name, "title": title, "sub": sub,
                            "steps": [x[0] for x in o.preset_steps(name)],
                            "note": o.preset_note(name)})
        hist = []
        for c in reversed(self.change_log.load()[-30:]):
            hist.append({"id": c["id"], "t": c["t"], "when": self._when(c["t"]), "title": c["title"],
                         "before": c.get("before", ""), "after": c.get("after", ""),
                         "status": c.get("status", ""),
                         "undo": bool(c.get("revert")) and c.get("status") == "applied"})
        return {"busy": o.busy, "refreshed": o.refreshed, "startup": startup,
                "plans": plans, "plans_ok": o.plans is not None, "settings": settings,
                "presets": presets, "history": hist, "last": o.last}

    def has_battery(self):
        """A laptop? (A desktop on a UPS also "has a battery" for Windows: the kind of PC is asked first.)"""
        kind = (self._layout or {}).get("kind")
        return kind == "laptop" or (kind != "desktop" and BatteryReader.read() is not None)

    def tools_storage(self):
        st = self.storage
        caches = []
        for lid, title, path, note in st.cache_locations():
            r = st.caches.get(lid)
            caches.append({"id": lid, "title": title, "note": note,
                           "recommended": lid in st.RECOMMENDED,
                           "scanned": lid in st.caches, "present": bool(path) and r is not None,
                           "old": fmt_size(r["old_bytes"]) if r else "",
                           "old_bytes": r["old_bytes"] if r else 0,
                           "files": r["old_files"] if r else 0,
                           "all": fmt_size(r["bytes"]) if r else ""})
        drives = [{"mount": d["mount"].rstrip("\\"), "label": d["label"], "pct": d["pct"],
                   "free": fmt_size(d["free"]), "total": fmt_size(d["total"])}
                  for d in self.telemetry.storage.read()]
        fol = [{"path": f["path"], "size": fmt_size(f["bytes"]), "files": f["files"],
                "partial": f["partial"], "reason": f["reason"] or ""} for f in (st.folders or [])]
        big = [{"path": f["path"], "size": fmt_size(f["bytes"]), "reason": f["reason"] or "",
                "deletable": bool(f["deletable"])} for f in (st.large or [])]
        return {"busy": st.busy, "progress": st.progress, "scanned": st.scanned,
                "reclaimable": fmt_size(st.reclaimable()), "caches": caches, "drives": drives,
                "folders": fol, "large": big, "folders_done": st.folders is not None,
                "large_done": st.large is not None, "large_partial": st.large_partial, "last": st.last}


    def slowdown_sensors(self):
        """What the slowdown check takes from the readings Lmonitor already has (no extra reads)."""
        s = self.telemetry.snap or {}
        return {"c_temp": s.get("c_temp"), "g_temp": s.get("g_temp"), "g_use": s.get("g_use"),
                "gpu_thermal": self.gpu.thermal}

    def slowdown_start(self):
        sd = self.slowdown
        if sd.busy:
            return False
        sd.busy = True
        sd.version += 1
        threading.Thread(target=sd.run, args=(self.slowdown_sensors,), name="slowdown check", daemon=True).start()
        return True

    # ---- PC check (1.41.0): one graded card per part
    def pc_grades(self):
        """The PC check's grades for Home (worked out again at most every 5 minutes, or after a new scan)."""
        now = time.monotonic()
        c = getattr(self, "_grades", None)
        if c is None or now - c[0] >= 300 or c[1] != self.scanner.version:
            try:
                g = PartGrades.build(self.part_facts())
                worst = min((p["grade"] for p in g["parts"] if p["grade"]), key=lambda x: PartGrades.ORDER[x], default=None)
                c = (now, self.scanner.version, {"worst": worst, "verdict": g["verdict"]})
            except Exception:
                Logger.error("pc grades")
                c = (now, self.scanner.version, {})
            self._grades = c
        return c[2]

    # ---- the full scan by itself (1.41.0): once a day, and once after an update - never during a game
    AUTO_SCAN_EVERY = 24 * 3600
    AUTO_SCAN_AFTER_START = 180          # s after Lmonitor started (the start stays light)
    _started = time.monotonic()

    def auto_scan_tick(self, now=None):
        """Called every few seconds from the worker thread. -> True when it started the scan."""
        now = time.time() if now is None else now
        if now - getattr(self, "_auto_t", 0) < 60:           # looked at most once a minute
            return False
        self._auto_t = now
        if self.scanner.running or time.monotonic() - self._started < self.AUTO_SCAN_AFTER_START:
            return False
        if self.sessions.cur is not None or self.safe_active:   # a game is running: never then
            return False
        last = self.scanner.when
        new_version = self.settings.data.get("scan_ver") != AppInfo.VERSION
        if last is not None and now - last < self.AUTO_SCAN_EVERY and not new_version:
            return False
        self.settings.data["scan_ver"] = AppInfo.VERSION        # this version was scanned (plain text, saved with the rest)
        self.settings.note_change(["scan_ver"])
        self.settings.save()                                    # (written now: after a crash or "End task" it would scan again)
        return bool(self.scanner.start())

    def part_facts(self):
        """What PartGrades grades from - everything already kept or read (nothing new is measured)."""
        rows = sorted(self.session_store.list(), key=lambda x: x["start"])
        lay = self._layout or {}
        inf = self.telemetry.info
        drives = []
        try:
            # what the drives themselves report (LibreHardwareMonitor): life left / % used (SMART) and temperature
            life, used, temp = {}, {}, {}
            for x in self.telemetry.sensors.read():
                if x[0] != "Storage" or x[4] is None:
                    continue
                n = x[3].lower()
                if any(w in n for w in ("remaining life", "life left", "available spare")):
                    life[x[1]] = x[4]
                elif "percentage used" in n:
                    used[x[1]] = x[4]
                elif x[2] == "Temperature":
                    temp[x[1]] = max(temp.get(x[1], 0), x[4])
            def mine(vals, d):
                return next((v for n, v in vals.items() if d.get("name") and (d["name"].lower() in n.lower() or n.lower() in d["name"].lower())), None)
            # 1.41.1: Windows' own readings where LibreHardwareMonitor gives none for a drive (as on Home)
            wt = DriveTemps.read([d.get("id") for d in inf.disks or [] if str(d.get("id", "")).isdigit()])
            for d in inf.disks or []:
                lf, us, tp = mine(life, d), mine(used, d), mine(temp, d)
                if tp is None and wt.get(str(d.get("id"))):
                    tp = wt[str(d.get("id"))][0]
                if us is None and lf is None and isinstance(d.get("wear"), (int, float)) and 0 <= d["wear"] <= 100:
                    us = d["wear"]
                drives.append({"name": d.get("name") or "", "health": d.get("health") or "", "life": None if lf is None else round(lf),
                               "used": None if us is None else round(us), "temp": None if tp is None else round(tp)})
        except Exception:
            Logger.error("part facts: drives")
        free_min = None
        try:
            for r in self.telemetry.storage._rows:
                if r["total"] > 8 * 1024 ** 3:
                    pct = round(r["free"] / r["total"] * 100)
                    drives.append({"name": r["mount"].rstrip("\\"), "mount": r["mount"].rstrip("\\"), "health": "", "life": None, "free_pct": pct,
                                   "free_gb": round(r["free"] / 1024 ** 3, 1), "total_gb": round(r["total"] / 1024 ** 3, 1)})
                    free_min = pct if free_min is None else min(free_min, pct)
        except Exception:
            Logger.error("part facts: free space")
        batt = self._batt_health()
        bat = (self._layout or {}).get("battery") or {}
        try:
            hist = self.parts_history.add(batt, free_min)
        except Exception:
            hist = []
        old = any((i.get("area") == "Drivers" and str(i.get("id", "")).startswith("gpu_") and i.get("sev") == "notice")
                  for i in self.scanner.issues or [])
        try:
            fans = self.fan_list()
        except Exception:
            fans = []
        tests = self.cooling_test.load_all()    # each with its standing to the baseline (as on the Cooling test page)
        tests = [dict(x, rel=self._cooling_rel(x, tests)) for x in tests]
        return {"sessions": [dict(x["summary"], ref={"id": x["id"], "name": self.game_name(x["game"]), "when": self._when(x["start"])}, start=x["start"]) for x in rows],
                "fan_top": self._fan_top, "cooling": self._cooling or {}, "tests": tests,
                "scan": list(self.scanner.issues or []),
                "drives": drives, "history": hist, "fans": fans, "driver_old": old, "battery": batt,
                "battery_wh": [round(bat["full_wh"], 1), round(bat["design_wh"], 1)] if bat.get("full_wh") and bat.get("design_wh") else None,
                "laptop": lay.get("kind") == "laptop", "battery_present": bool(lay.get("battery")) or BatteryReader.read() is not None}

    def tools_reports(self):
        rp = self.reports
        rep = rp.report
        sd = self.slowdown
        out = {"busy": rp.busy, "last": rp.last, "folder": rp.folder(), "built": rep is not None,
               "slow": dict(sd.result or {}, busy=sd.busy, has=sd.result is not None, when=self._when(sd.when))}
        if rep:                                  # 1.41.0: no 0-100 score any more (the part grades say it)
            out.update({"generated": self._when(rep["generated"]), "sessions": len(rep["sessions"]),
                        "changes": len(rep["changes"])})
        # the full scan: its time (under the header button) and whether it runs now (by hand or by itself)
        out["scan_time"] = self._when(self.scanner.when) if self.scanner.when else ""
        out["scan_t"] = self.scanner.when or 0
        out["scanning"] = bool(self.scanner.running)
        out["has_scan"] = self.scanner.when is not None
        # 1.41.0: the graded parts (worked out at most every 30 s: they read the sessions,
        # the drives and the fans - cheap, but the page asks for this on every change)
        now = time.monotonic()
        if now - getattr(self, "_parts_t", -99) >= 30 or getattr(self, "_parts_scan", None) != self.scanner.version:
            try:
                parts = PartGrades.build(self.part_facts())
            except Exception:
                Logger.error("pc check parts")
                parts = {"parts": [], "verdict": None, "extra": [], "battery_note": False}
            if parts != getattr(self, "_part_cards", None):
                self._part_cards, self._parts_rev = parts, getattr(self, "_parts_rev", 0) + 1
            self._parts_t, self._parts_scan = now, self.scanner.version
        out.update(self._part_cards, parts_rev=self._parts_rev)
        return out

    def _every_session(self):
        """The games and the programs the person had watched: what the Sessions page lists."""
        st = self.session_store
        return st.every() if hasattr(st, "every") else st.list()

    def tools_sessions(self):
        rows = self._every_session()
        self.smart_warm(rows)
        status, rec = self.sessions.status()
        items = []
        for s in rows:
            sm = s["summary"]
            items.append({"id": s["id"], "game": self.game_name(s["game"]),
                          "when": self._when(s["start"]),
                          "duration": self.total_time(s["duration"]),
                          "avg_fps": sm.get("avg_fps"), "low1": sm.get("low1"),
                          "live": bool(sm.get("live")), "bench": bool(sm.get("benchmark"))})
        return {"status": status, "recording": rec, "off": self.fps_notice(),
                "watch": self.watch.view(),
                "items": items, "groups": self.session_groups(rows)}

    @staticmethod
    def total_time(secs):
        secs = int(secs or 0)
        h, m = secs // 3600, secs % 3600 // 60
        return ("%d h %d min" % (h, m)) if h else ("%d min" % max(1, m) if secs >= 60 else "%d s" % secs)

    # ---- held at a cap or not, for the colours of the list (1.41.1)
    smart_gen = 0               # grows when the older sessions were worked out: the list is built again
    _smart_busy = False

    def _smart_known(self, sid, sm):
        """The session's analysis if it is there already (no reading of samples), else None."""
        if sm.get("live"):
            return None
        s = sm.get("smart") if isinstance(sm.get("smart"), dict) else None
        return s if s and s.get("v") == SessionSmart.VERSION else self._smart.get(sid) or s

    def _played(self, sid, sm):
        """The summary with its analysis and the played numbers (SessionReport.played)."""
        return SessionReport.played(dict(sm, smart=self._smart_known(sid, sm)))

    def _real_secs(self, sm):
        """How long a session was, without its pauses (1.43.0)."""
        return max(0, (sm.get("duration") or 0) - (sm.get("paused") or 0))

    def _uncapped(self, pairs):
        """A game's sessions that no cap held: {(graphics card, frame generation): [(id, FPS)]}. pairs: [(id, summary)]."""
        out = {}
        for i, o in pairs:
            known = self._smart_known(i, o)
            if SessionSmart.held(known) is False:
                out.setdefault((o.get("gpu_name") or "", bool(known.get("fgen"))), []).append((i, self._played(i, o).get("avg_fps")))
        return out

    def _uncapped_usual(self, free, sid, sm):
        """The middle frame rate of this game's OTHER sessions that no cap held, on the same graphics card and with the
        same frame generation (1.42.0): SessionSmart.usual. free: _uncapped() of the game."""
        mine = free.get((sm.get("gpu_name") or "", bool((self._smart_known(sid, sm) or {}).get("fgen"))), [])
        return SessionSmart.usual([fps for i, fps in mine if i != sid])

    def _smart_all(self):
        """Works out the older sessions the list still needs (about 10 ms each), with a breath after each one: the window
        draws in between. The small lines first, the newest session first: they are what the list shows."""
        rows = sorted(self.session_store.list(), key=lambda x: x["start"])
        for x in reversed(rows):
            if not x["summary"].get("live") and x["id"] not in self._sparks:
                self.session_spark(x["id"])
                time.sleep(0.004)
        for k, x in enumerate(rows):
            sm = x["summary"]
            if not sm.get("live") and x["id"] not in self._smart and (sm.get("smart") or {}).get("v") != SessionSmart.VERSION:
                self.session_smart(x["id"], sm, [y["summary"] for y in rows[:k] if y["game"] == x["game"]])
                time.sleep(0.004)

    def smart_warm(self, rows=None):
        """The same on a thread of its own (a moment after the start, and when the page asks): the window never waits for it."""
        if self._smart_busy:
            return
        need = [x for x in (self._every_session() if rows is None else rows) if not x["summary"].get("live") and (x["id"] not in self._sparks
                or x["id"] not in self._smart and (x["summary"].get("smart") or {}).get("v") != SessionSmart.VERSION)]
        if not need:
            return
        self._smart_busy = True

        def work():
            try:
                self._smart_all()
            except Exception:
                Logger.error("sessions, older ones")
            finally:
                self._smart_busy = False
                self.smart_gen += 1
        threading.Thread(target=work, name="sessions-smart", daemon=True).start()

    def session_groups(self, rows=None):
        """One entry per program (never two programs in one entry), newest played first, each
        with its launches (sessions) and how its latest launch compares with its usual."""
        groups, order = {}, []
        rows = sorted(self._every_session() if rows is None else rows, key=lambda x: x["start"])
        for s in rows:
            key = (s["game"] or "").lower()
            g = groups.get(key)
            if g is None:
                g = groups[key] = {"exe": s["game"], "name": self.game_name(s["game"]), "sessions": [],
                                   "total": 0.0, "last_start": 0.0, "summaries": []}
                order.append(key)
            sm = self._played(s["id"], s["summary"])
            g["sessions"].append({"id": s["id"], "when": self._when(s["start"]),
                                  "day": self.day_name(s["start"]), "day_fa": self.day_name(s["start"], True), "time": time.strftime("%H:%M", time.localtime(s["start"])),
                                  # 1.41.1: start - end and the length ("22:54 - 23:20 · 26 min")
                                  "end": time.strftime("%H:%M", time.localtime((s.get("summary") or {}).get("end") or s["start"] + (s["duration"] or 0))),
                                  # still recording: how long it runs; the player looks at this list, so the game is behind it and paused
                                  # (1.43.0 said "0 s" the whole time)
                                  "dur": self.total_time(s["duration"] if sm.get("live") else self._real_secs(sm)),
                                  "duration": SessionView.clock(self._real_secs(sm)),
                                  "avg_fps": sm.get("avg_fps"), "low1": sm.get("low1"),
                                  "live": bool(sm.get("live")), "bench": bool(sm.get("benchmark")), "note": sm.get("note") or "",
                                  # a watched program without an FPS of its own: how busy it kept the processor
                                  "use": ProgramReport.pct(sm["prog"]["cpu"][0]) if self._only_program(sm) else "",
                                  "spark": [] if sm.get("live") else self._sparks.get(s["id"]) or []})      # (smart_warm reads them)
            g["total"] += self._real_secs(sm)
            g["last_start"] = max(g["last_start"], s["start"])
            g["summaries"].append(s["summary"])
        out = []
        for key in order:
            g = groups[key]
            # 1.41.1: a session held at its cap runs as it was told to: "same". Only sessions without a cap are compared,
            # and only with this game's other ones without a cap (3 % apart is a difference). Not known yet: no colour
            pairs = list(zip([x["id"] for x in g["sessions"]], g["summaries"]))
            free = self._uncapped(pairs)
            for (sid, sm), se in zip(pairs, g["sessions"]):
                known = self._smart_known(sid, sm)
                held, se["tone"] = SessionSmart.held(known), ""
                # 1.42.0: a dot in the list for a session that was not smooth, by the rule of its report's first sentence
                se["rough"] = bool(known and known.get("play_fps")) and SessionSmart.level(known, sm.get("duration")) == "warn"
                if held:
                    se["tone"] = "same"
                elif held is False and se["avg_fps"]:
                    mid = self._uncapped_usual(free, sid, sm)
                    if mid:
                        d = (se["avg_fps"] - mid["fps"]) / mid["fps"]
                        se["tone"] = "good" if d >= 0.03 else "low" if d <= -0.03 else "same"
            done = [x for x in g["sessions"] if not x["live"]]
            status = {"good": "faster than usual", "low": "slower than usual", "same": "as usual"}.get(done[-1]["tone"], "") if done else ""
            out.append({"exe": g["exe"], "name": g["name"], "count": len(g["sessions"]),
                        "total": self.total_time(g["total"]), "last": self._when(g["last_start"]),
                        "status": status, "live": any(x["live"] for x in g["sessions"]),
                        "sessions": list(reversed(g["sessions"])), "t": g["last_start"]})
        out.sort(key=lambda x: -x["t"])
        return out

    # ---- clean hardware names for people (1.41.1: the share card showed "12th gen intel core i7-12700h")
    @staticmethod
    def _case(w):
        """One word of a model name: brand words capitalised, model codes upper case ("i7-12700H", "RTX", "4070")."""
        low = w.lower()
        known = {"core": "Core", "ryzen": "Ryzen", "radeon": "Radeon", "geforce": "GeForce", "rtx": "RTX", "gtx": "GTX",
                 "rx": "RX", "arc": "Arc", "iris": "Iris", "xe": "Xe", "uhd": "UHD", "laptop": "Laptop", "ti": "Ti",
                 "super": "Super", "xt": "XT", "xtx": "XTX", "ultra": "Ultra", "pro": "Pro", "max": "Max", "graphics": "Graphics"}
        if low in known:
            return known[low]
        if any(ch.isdigit() for ch in low):
            up = low.upper()
            return up[0].lower() + up[1:] if low[:2] in ("i3", "i5", "i7", "i9") else up
        return w[:1].upper() + w[1:]

    @classmethod
    def clean_cpu(cls, raw):
        """'12th Gen Intel(R) Core(TM) i7-12700H' -> 'Core i7-12700H'; 'AMD Ryzen 7 5800H with Radeon Graphics' ->
        'Ryzen 7 5800H'."""
        import re
        s = re.sub(r"\((r|tm)\)|®|™", "", raw or "", flags=re.I)
        s = re.sub(r"@.*$|\bwith\b.*$|\b\d+(st|nd|rd|th)\s+gen\b|\b(intel|amd|cpu|processor|\d+-core)\b", " ", s, flags=re.I)
        return " ".join(cls._case(w) for w in s.split())[:40] or (raw or "")

    @classmethod
    def clean_gpu(cls, raw):
        """'NVIDIA GeForce RTX 4070 Laptop GPU' -> 'RTX 4070 Laptop'; 'AMD Radeon RX 7600' -> 'Radeon RX 7600'."""
        import re
        s = re.sub(r"\((r|tm)\)|®|™", "", raw or "", flags=re.I)
        s = re.sub(r"\b(nvidia|amd|intel\(?r?\)?|corporation|gpu)\b", " ", s, flags=re.I)
        words = s.split()
        if len(words) > 2 and words[0].lower() == "geforce":
            words = words[1:]                    # "RTX 4070 Laptop" says it already
        return " ".join(cls._case(w) for w in words)[:40] or (raw or "")

    @staticmethod
    def clean_pc(sysinfo):
        """The PC's own model name: the family the drawing knows ('ASUS TUF Gaming F15'), else the model, without
        the maker when the model already names it ('ASUSTeK COMPUTER INC. · ASUS TUF ...')."""
        fam = (sysinfo.get("family") or "").strip()
        if fam:
            return fam[:48]
        model, maker = (sysinfo.get("model") or "").strip(), (sysinfo.get("maker") or "").strip()
        brand = maker.split()[0].lower().rstrip(",.") if maker else ""
        if model and brand and (model.lower().startswith(brand[:4])):
            return model[:48]
        return ((maker + " " + model).strip() if model else (sysinfo.get("label") or ""))[:48]

    def day_name(self, t, fa=False):
        """'Today' / 'Yesterday' / the date - the list's day headers (both languages are sent: the
        list is not built again when the language changes)."""
        lt = time.localtime(t)
        now = time.time()
        if lt[:3] == time.localtime(now)[:3]:
            return "Today"
        if lt[:3] == time.localtime(now - 86400)[:3]:
            return "Yesterday"
        if fa:
            return "%s %d %s %d" % (self.FA_DAYS[lt.tm_wday], lt.tm_mday, self.FA_MONTHS[lt.tm_mon - 1], lt.tm_year)
        return time.strftime("%A %d %B %Y", lt).replace(" 0", " ")

    SPARK_POINTS = 24
    _sparks = {}                # session id -> its small FPS line (a finished session never changes)

    def session_spark(self, sid):
        """The FPS of a finished session in SPARK_POINTS averages, for the small line in the list."""
        if sid in self._sparks:
            return self._sparks[sid]
        fps = [v for v in ((self.session_store.samples(sid) or {}).get("fps") or [])]
        if len(fps) >= 40:              # without the start and the closing of the game: every line ended in a "fall"
            fps = fps[5:-10]
        out = []
        if len(fps) >= 4:
            step = max(1, -(-len(fps) // self.SPARK_POINTS))
            for i in range(0, len(fps), step):
                c = [x for x in fps[i:i + step] if x is not None]
                out.append(round(sum(c) / len(c), 1) if c else None)
        self._sparks[sid] = out
        return out

    def _summary(self, sid):
        return next((x["summary"] for x in self._every_session() if x["id"] == sid), None)

    def session_report(self, sid):
        """The report of one session: main numbers, plain findings, details on request."""
        sm = self._summary(sid)
        if sm is None:
            return {}
        self._smart_kind()
        noticed = SessionReport.noticed(sm)
        tiles = SessionReport.tiles(self._played(sid, sm))
        for t in tiles:
            v = t["value"]
            t["text"] = (None if v is None else SessionView.clock(v) if t["unit"] == "time"
                         else "%.0f" % v)
        rows = [x for x in sorted(self._every_session(), key=lambda x: x["start"])
                if x["game"] == sm["game"] and x["start"] < sm["start"] and not x["summary"].get("live")]
        earlier = [x["summary"] for x in rows]
        own = self.settings["game_names"].get((sm["game"] or "").lower(), "")
        smart = self.session_smart(sid, sm, earlier)
        if smart and smart.get("main") == "cap":            # 1.41.1: what the PC could do without the cap, what the cap gains
            smart = SessionSmart.judge(smart, sm, self.free_runs(sid, sm))
        if smart and smart.get("main") and smart.get("play_low1") is None:      # older sessions: only the whole session's 1% Low is saved
            smart = dict(smart, low1=sm.get("low1"))
            smart["verdict"] = SessionSmart.verdict(smart, sm.get("duration"))
        # like with like (1.42.0: also frame generation, battery and graphics card; not known = not compared)
        ids = {id(x["summary"]): x["id"] for x in rows}
        me = dict(sm, smart=smart)
        past = [self._played(ids[id(e)], e) for e in earlier]
        mine = SessionReport.played(me)
        same = [e for e in past if SessionReport.kin(me, e)]
        last = next((e for e in reversed(past) if not e.get("watch") and bool(e.get("benchmark")) == bool(sm.get("benchmark"))), None)
        held = SessionSmart.held(smart)
        if held is False:
            pairs = [(x["id"], x["summary"]) for x in self.session_store.list() if x["game"] == sm["game"]]
            u = self._uncapped_usual(self._uncapped(pairs), sid, sm)
            smart = dict(smart, usual=dict(u, kind="free") if u else None)
        if smart and smart.get("play_fps"):
            # the played numbers (no loading screens, menus or alt-tab) where the session has them
            play = {"avg_fps": smart.get("play_avg"), "low1": smart.get("play_low1"), "low01": smart.get("play_low01")}
            for t in tiles:
                if play.get(t["key"]) is not None:
                    t["value"] = play[t["key"]]
                    t["text"] = "%.0f" % t["value"]
            # its own drops (with their causes) take the place of the old "dropped sharply" line
            # ... and "what limited the game" takes the place of the old graphics-card-load lines
            noticed = [x for x in noticed if not x["text"].startswith(("FPS fell suddenly",
                       "The graphics card was often not fully busy", "The graphics card worked at full power most"))
                       # at an FPS lock a lower end is a changed lock, not a game that got slower
                       and not (smart.get("main") == "cap" and x["text"].startswith("The longer you played"))]
        # the colour says the same as the first sentence of the verdict (1.42.0: "slowed down 29 times" was green)
        rank = ("good", "notice", "warn")
        tone = "warn" if any(n["sev"] == "warn" for n in noticed) else "notice" if any(n["sev"] == "notice" for n in noticed) else "good"
        if smart and smart.get("play_fps"):
            tone = max(tone, SessionSmart.level(smart, sm.get("duration")), key=rank.index)
        only = self._only_program(sm)
        if only:                                # a watched program that is not a game: what it used; nothing about "the game"
            return {"id": sid, "game": self.game_name(sm["game"]), "exe": sm["game"], "note": sm.get("note") or "", "title": own,
                    "game_name": self.file_name(sm["game"]), "when": self._when(sm["start"]), "live": bool(sm.get("live")), "smart": None,
                    "watch": True, "prog": ProgramReport.build(sm["prog"]), "tiles": [], "heat": SessionReport.heat(sm),
                    "tone": {"light": "good", "busy": "notice"}.get(ProgramReport.level(sm["prog"]), "none"),
                    "dur": self.total_time(sm.get("duration")), "played": self.total_time(sm.get("duration")),
                    "c_pow": SessionReport._m(sm.get("c_pow"), 0), "g_pow": SessionReport._m(sm.get("g_pow"), 0),
                    "c_max": SessionReport._m(sm.get("c_temp"), 1), "g_max": SessionReport._m(sm.get("g_temp"), 1),
                    "details": self._program_detail(sid, sm), "chart": self.session_chart(sid)}
        if sm.get("live") and smart and not smart.get("play_secs") and smart.get("pauses"):
            # another window has been in front since the start (often Lmonitor itself): nothing was played, so there is no number and
            # no verdict yet. 1.43.0 showed the numbers of the pause, and "smooth"
            return {"id": sid, "game": self.game_name(sm["game"]), "exe": sm["game"], "note": sm.get("note") or "", "title": own,
                    "game_name": self.file_name(sm["game"]), "when": self._when(sm["start"]), "live": True, "waiting": True, "smart": None,
                    "tiles": [], "tone": "none", "dur": self.total_time(sm.get("duration")), "played": self.total_time(0), "heat": {},
                    "brands": self._session_brands(sm), "chart": dict(self.session_chart(sid) or {}, ft=[]),
                    "verdict": "The game is behind another window, so nothing is counted yet. Go back to the game and the numbers will come."}
        first = SessionSmart.tips(smart) if smart else []
        tips = GameOptions.tips(first, sm.get("opts"), smart or {}, sm.get("gpu_name"), SessionSmart.TIPS["gpu"], SessionSmart.TIPS["vram"])
        return {"id": sid, "game": self.game_name(sm["game"]), "exe": sm["game"], "note": sm.get("note") or "", "trend_n": min(5, len(same)),
                "drop_groups": SessionReport.drop_groups((smart or {}).get("drops"), first + tips),
                "opts": GameOptions.line(sm.get("opts")), "opts_rows": GameOptions.rows(sm.get("opts")),
                "c_pow": SessionReport._m(sm.get("c_pow"), 0), "g_pow": SessionReport._m(sm.get("g_pow"), 0),
                "title": own, "game_name": self.file_name(sm["game"]),
                "bench": bool(sm.get("benchmark")), "watch": bool(sm.get("watch")), "trend": SessionReport.trend(mine, same),
                # 1.43.0: against this game's usual, against the session before, and is it hotter than it once was
                "versus": self._versus(mine, same, past), "since": SessionReport.since_last(last, mine) if last and not sm.get("live") else [],
                "hotter": SessionReport.hotter(mine, past), "brands": self._session_brands(sm),
                "whatif": SessionReport.what_if(sm),
                "when": self._when(sm["start"]), "live": bool(sm.get("live")),
                "verdict": SessionReport.verdict(sm, noticed), "noticed": noticed, "tiles": tiles,
                "smart": smart, "tips": tips,
                "tone": "none" if sm.get("avg_fps") is None else tone, "dur": self.total_time(sm.get("duration")),
                "heat": SessionReport.heat(sm), "drop_sum": SessionSmart.drop_sum(smart or {}, sm.get("duration")),
                "played": self.total_time((smart or {}).get("play_secs") or sm.get("duration")),
                "low1": sm.get("low1"), "c_max": SessionReport._m(sm.get("c_temp"), 1),
                "g_max": SessionReport._m(sm.get("g_temp"), 1),
                "ft": [None if v is None else round(v, 1) for v in (sm.get("ft") or [None] * 3)],
                "details": self.session_detail(sid), "chart": self.session_chart(sid)}

    def _versus(self, mine, same, past):
        v = SessionReport.versus(mine, same, past)
        return dict(v, time=self.total_time(v["secs"]) if v["secs"] else "")

    def _session_brands(self, sm):
        """The makers' colours of the parts THIS session ran on (the card may have been another one)."""
        c, g = self.vendor(sm.get("cpu_name"), True), self.vendor(sm.get("gpu_name"))
        two = [Theme.brand(c, g, i) for i in (0, 1)]
        return {"cpu": [x[0] for x in two], "gpu": [x[1] for x in two]}

    @staticmethod
    def _only_program(sm):
        """A watched program that did not draw all the time: no FPS, its own use of the PC instead."""
        return bool(sm.get("watch") and sm.get("prog") and sm.get("avg_fps") is None)

    def _program_detail(self, sid, sm):
        p = ProgramReport.build(sm["prog"])
        item = lambda label, v, top="": {"label": label, "value": v, "note": ("highest: " + top) if top else "", "frac": None}
        d = self.session_detail(sid)
        return {"groups": [{"title": "This program", "items": [item("Processor", p["cpu"], p["cpu_max"]), item("Memory (RAM)", p["ram"], p["ram_max"])]}]
                          + [dict(g, title="Settings at that time") if g["title"] == "Settings during the game" else g for g in d.get("groups") or []],
                "checks": [], "apps": []}

    _smart = {}                 # session id -> SessionSmart of an older session (worked out once from its samples)

    def _smart_kind(self):
        """What the sentences need to know about this PC: "your laptop" / "your PC", and is there a hard disk?"""
        lay = self._layout or {}
        SessionSmart.LAPTOP = lay.get("kind") == "laptop"
        kinds = [d.get("kind") for d in lay.get("drives") or []]
        SessionSmart.HDD = not kinds or "hdd" in kinds

    def session_smart(self, sid, sm, earlier):
        """What limited the game, moment by moment (1.41.0): saved with new sessions; for an older session
        it is worked out from its samples (the newest SessionStore.KEEP_SAMPLES keep them), else None."""
        self._smart_kind()
        s = sm.get("smart") if isinstance(sm.get("smart"), dict) else None
        if s and s.get("v") == SessionSmart.VERSION:
            # 1.41.1: the sentence in today's words (saved ones may be older wording)
            return SessionSmart.today(s, sm.get("duration"))
        if sid in self._smart and not sm.get("live"):
            return self._smart[sid]
        try:
            smp = self.session_store.samples(sid)
            if smp and s:                   # saved by an older version: the same samples by today's rules
                n = s.get("normal")
                if n and "free" not in n:           # its normal, from the sessions without a cap (1.41.1)
                    n = dict(n, free=(SessionSmart.learn(earlier) or {}).get("free"))
                out = SessionSmart.analyze(smp, n, s.get("hz"), joints=[(smp["t"][0] or 0) + g["at"] for g in sm.get("gaps") or []] if smp.get("t") else ())
                out.update({k: s[k] for k in ("play_avg", "play_low1", "play_low01") if k in s})
            else:
                out = SessionSmart.analyze(smp, SessionSmart.learn(earlier)) if smp else None
            if out or s:
                out = SessionSmart.today(out or s, sm.get("duration"))
        except Exception:
            Logger.error("session smart (older)")
            out = None
        if not sm.get("live"):
            self._smart[sid] = out
        return out

    FREE_LOOK, FREE_NEW = 40, 6     # sessions looked at, and of those at most this many worked out from their samples now

    def free_runs(self, sid, sm):
        """This game's other sessions on this graphics card, newest first: what this PC really did in it
        (SessionSmart.judge). capped: held at a cap of its own; full: the PC itself was the limit."""
        rows = [x for x in sorted(self.session_store.list(), key=lambda x: -x["start"])
                if x["game"] == sm["game"] and x["id"] != sid and not x["summary"].get("live")
                and (x["summary"].get("gpu_name") or "") == (sm.get("gpu_name") or "")]
        out, new = [], self.FREE_NEW
        for x in rows[:self.FREE_LOOK]:
            o = x["summary"]
            s = o.get("smart") if isinstance(o.get("smart"), dict) else self._smart.get(x["id"])
            if s is None and x["id"] not in self._smart and new > 0:
                new -= 1
                s = self.session_smart(x["id"], o, [y["summary"] for y in reversed(rows) if y["start"] < x["start"]])
            if not s or not s.get("play_fps") or s.get("fgen") or (s.get("play_secs") or 0) < 120:
                continue
            m = SessionReport._m
            lt = time.localtime(o["start"])
            out.append({"fps": s["play_fps"], "capped": bool(s.get("cap")) and (s.get("share") or {}).get("cap", 0) >= SessionSmart.FREE_SHARE,
                        "full": s.get("main") in ("gpu", "cpu", "thermal", "power"), "secs": o.get("duration"), "g_temp": m(o.get("g_temp"), 0), "c_temp": m(o.get("c_temp"), 0),
                        "g_pow": m(o.get("g_pow"), 0), "when": [time.strftime("%d %b", lt).lstrip("0"), "%d %s" % (lt.tm_mday, self.FA_MONTHS[lt.tm_mon - 1])]})
        return out

    CHART_POINTS = 240

    def session_chart(self, sid):
        """The session's lines for its chart, thinned to CHART_POINTS (the average of each moment;
        the lowest FPS of it, so a stutter stays visible). Missing readings stay None."""
        smp = self.session_store.samples(sid) or {}
        t = smp.get("t") or []
        n = len(t)
        if n < 2:
            return {}
        step = max(1, -(-n // self.CHART_POINTS))
        def thin(key, low=False):
            v, out = smp.get(key) or [], []
            for i in range(0, n, step):
                c = [x for x in v[i:i + step] if x is not None]
                out.append(None if not c else round(min(c) if low else sum(c) / len(c), 1))
            return out
        span = max(1.0, t[-1] - t[0])
        sm = self._summary(sid) or {}
        smart = self._smart.get(sid) or (SessionSmart.today(sm["smart"], sm.get("duration")) if isinstance(sm.get("smart"), dict) else None)
        parts = self._chart_parts(smart or {}, span)
        # 1.43.0: no line runs through a pause; its low FPS is taken out before the thinning, else the point beside it would show it
        off = [(p["from"] - 1e-4, p["to"] - 1e-4) for p in parts if p["kind"] == "pause"]
        if off:
            smp = dict(smp, fps=[None if any(x <= (at - t[0]) / span < y for x, y in off) else v for at, v in zip(t, smp.get("fps") or [])])
        lines = {"fps": thin("fps", True), "c_temp": thin("c_temp"), "g_temp": thin("g_temp")}
        if smp.get("p_use"):                    # a watched program: how busy it kept the processor
            lines["p_use"] = thin("p_use")
        # 1.41.1: the frame time tab: the slowest frame pace of each moment (the same readings as the FPS line) and, in
        # sessions since 1.41.0, the typical (median) frame of it
        lines["ft"] = [None if not v else round(1000.0 / v, 1) for v in lines["fps"]]
        med = thin("ft_med")
        lines["ft_med"] = med if len([x for x in med if x is not None]) >= 2 else []
        top = {k: max([x for x in smp.get(k) or [] if x is not None], default=None) for k in ("c_temp", "g_temp")}
        # where the frame rate fell sharply (the report's own drops) and where the graphics driver
        # said "slowed by heat" (NVIDIA only; nothing is drawn where it said nothing) - 0..1 of the width
        if smart and smart.get("play_fps") is not None:          # 1.41.0: drops under the cap / this game's normal
            drops = [{"at": min(1.0, max(0.0, (d.get("at") or 0) / span)), "before": d.get("ref"), "low": d.get("low"),
                      "len": min(1.0, (d.get("secs") or 0) / span)}          # how long it was slow: the band of the drop that is pointed out
                     for d in smart.get("drops") or []]
        else:
            drops = [{"at": min(1.0, max(0.0, (d.get("at") or 0) / span)), "before": round(d.get("before") or 0),
                      "low": round(d.get("low") or 0)} for d in (sm.get("drops") or [])]
        heat, th = [], smp.get("g_therm") or []
        i = 0
        while i < min(n, len(th)):
            if th[i]:
                j = i
                while j + 1 < min(n, len(th)) and th[j + 1]:
                    j += 1
                heat.append([(t[i] - t[0]) / span, (t[j] - t[0]) / span])
                i = j + 1
            else:
                i += 1
        xs = [round((t[i] - t[0]) / span, 5) for i in range(0, n, step)]
        return dict(lines, xs=xs, span=span, mins=max(1, round((t[-1] - t[0]) / 60)), end=self._clock(t[-1] - t[0]), c_max=top["c_temp"], g_max=top["g_temp"],
                    drops=drops, heat=heat, gaps=[{"at": min(1.0, g["at"] / span)} for g in sm.get("gaps") or []], parts=parts,
                    events=self._chart_events(sm, smart or {}, smp, drops, span), timeline=(smart or {}).get("timeline") or [])

    @staticmethod
    def _clock(secs):
        h, r = divmod(int(secs), 3600)
        return "%d:%02d:%02d" % ((h,) + divmod(r, 60)) if h else "%d:%02d" % divmod(r, 60)

    PAUSED = {"away": ("Paused: another window was in front", "مکث: پنجره‌ی دیگری جلوی بازی بود"),
              "still": ("Paused: the game drew no new picture", "مکث: بازی تصویر تازه‌ای نساخت"),
              "menu": ("Paused: the game drew much less than usual, as with a menu open", "مکث: بازی خیلی کمتر از همیشه کار می‌کشید، مثل وقتی منو باز است"),
              "": ("Paused", "مکث")}

    def _chart_parts(self, smart, span):
        """The parts that are in none of the numbers, hatched on the chart: [{from, to, kind: "pause" / "wait", text}]."""
        out, why = [], [(p["at"] / span, (p["at"] + p["secs"]) / span, p["why"]) for p in smart.get("pauses") or []]
        for st, a, b in smart.get("timeline") or []:
            if st not in ("pause", "loading", "menu") or b <= a:
                continue
            if st == "pause":
                w = next((x[2] for x in why if a < x[1] and b > x[0]), "")
                out.append({"from": a, "to": b, "kind": "pause", "text": list(self.PAUSED[w])})
            else:
                out.append({"from": a, "to": b, "kind": "wait", "text": ["Loading", "بارگذاری"] if st == "loading" else ["Menu", "منو"]})
        return out

    HEAT_JOIN, HEAT_MOST = 30, 6        # s between two slow-downs that count as one, and how many get an icon

    def _chart_events(self, sm, smart, smp, drops, span):
        """The small icons under the chart, in the order of time: [{at, kind: drop / heat / gap / mark, n, text: [en, fa]}] - only
        what was measured at that moment."""
        t, out = smp["t"], []
        near = lambda at: min(range(len(t)), key=lambda i: abs(t[i] - t[0] - at))
        num = lambda key, i: (smp.get(key) or [None] * len(t))[i]
        iso = lambda v: "\u2066%s\u2069" % v
        for k, d in enumerate(drops):
            g = num("g_use", near(d["at"] * span))
            en, fa = "Sudden drop: FPS fell to %.0f" % d["low"], "افت ناگهانی: FPS به %s رسید" % iso("%.0f" % d["low"])
            if g is not None:
                en, fa = en + " · graphics card %.0f%%" % g, fa + " · کارت گرافیک " + iso("%.0f%%" % g)
            out.append({"at": d["at"], "kind": "drop", "n": k, "text": [en, fa]})
        hot = []
        for st, a, b in smart.get("timeline") or []:
            if st == "thermal":
                if hot and (a - hot[-1][1]) * span <= self.HEAT_JOIN:
                    hot[-1][1] = b
                else:
                    hot.append([a, b])
        for a, b in sorted(sorted(hot, key=lambda x: x[0] - x[1])[:self.HEAT_MOST]):
            at = range(near(a * span), near(b * span) + 1)
            gpu = any(num("g_therm", i) for i in at)
            top = max([v for v in (num("g_temp" if gpu else "c_temp", i) for i in at) if v is not None], default=None)
            if top is None:
                en, fa = ("The graphics card" if gpu else "The processor") + " got hot and slowed down", ("کارت گرافیک" if gpu else "پردازنده") + " داغ شد و کمی کند شد"
            else:
                en, fa = ("The graphics card" if gpu else "The processor") + " reached %.0f° and slowed down" % top, ("کارت گرافیک" if gpu else "پردازنده") + " به %s رسید و کمی کند شد" % iso("%.0f°" % top)
            out.append({"at": a, "kind": "heat", "n": -1, "text": [en, fa]})
        for g in sm.get("gaps") or []:
            out.append({"at": min(1.0, g["at"] / span), "kind": "gap", "n": -1, "text": SessionRecorder.gap_text(g)})
        for m in sm.get("marks") or []:
            i, en, fa = near(m), ["Your own mark"], ["علامت خودت"]
            for a, b, u, h in (("graphics card", "کارت گرافیک", "g_use", "g_temp"), ("processor", "پردازنده", "c_use", "c_temp")):
                vals = " ".join(x for x in ("%.0f%%" % num(u, i) if num(u, i) is not None else "", "%.0f°" % num(h, i) if num(h, i) is not None else "") if x)
                if vals:
                    en.append(a + " " + vals)
                    fa.append(b + " " + iso(vals))
            out.append({"at": min(1.0, max(0.0, m / span)), "kind": "mark", "n": -1, "text": [" · ".join(en), " · ".join(fa)]})
        return sorted(out, key=lambda e: e["at"])

    # ---- the share card of one session (1.41.0, share/ShareCard.qml): only measured numbers
    SHARE_LINK = "github.com/unrealhamed/Lmonitor"
    SHARE_POINTS = 120

    def share_card(self, sid, hide_pc=False):
        """What the card shows. Nothing is sent anywhere: the window draws it into a PNG.
        ft: the frame time (ms) of each moment of the game, from its lowest FPS (a stutter stays
        visible); None where nothing was measured. hide_pc leaves the PC's model name out."""
        sm = self._summary(sid)
        if sm is None:
            return {}
        sm = self._played(sid, sm)
        r1, r2 = (lambda v: None if v is None else round(v)), (lambda v: None if v is None else round(v, 1))
        smp = self.session_store.samples(sid) or {}
        fps = smp.get("fps") or []
        n = len(fps)
        step = max(1, -(-n // self.SHARE_POINTS))
        ft = []
        for i in range(0, n, step):
            c = [x for x in fps[i:i + step] if x]
            ft.append(round(1000.0 / min(c), 1) if c else None)
        # the top of the drawing: 99.5 % of the seconds fit under it, so one hitch does not flatten the rest;
        # what is higher is cut there and marked. A game without such spikes keeps its real highest value
        every = sorted(1000.0 / x for x in fps if x)
        ft_max = every[-1] if every else None
        # the typical frame, as on the Sessions page: the middle of the seconds' own typical frames
        meds = sorted(x for x in smp.get("ft_med") or [] if x) or every
        ft_typ = meds[len(meds) // 2] if meds else None
        ft_top = every[int(0.995 * (len(every) - 1))] if every else None
        if ft_top is not None:
            if ft_max <= ft_top * 1.25:
                ft_top = ft_max
        m = SessionReport._m
        pc = ""
        if not hide_pc:
            lay = self._layout or {}
            pc = self.clean_pc((lay.get("system") or {}) if isinstance(lay, dict) else {})
        v = (self.session_report(sid).get("smart") or {}).get("verdict") or ["", ""]         # was the game smooth: the first sentence of the verdict
        line = [re.split(r"(?<=[.!?؟])\s", x)[0].rstrip(".") for x in v]
        return {"line": line[0], "line_fa": line[1], "game": self.game_name(sm["game"]), "avg": r1(sm.get("avg_fps")), "low1": r1(sm.get("low1")),
                "low01": r1(sm.get("low01")), "ft": ft, "ft_avg": (sm.get("ft") or [None])[0],
                "ft_top": r2(ft_top), "ft_max": r2(ft_max), "ft_typ": r2(ft_typ),
                "cpu": self.clean_cpu(sm.get("cpu_name") or ""), "gpu": self.clean_gpu(sm.get("gpu_name") or ""), "pc": pc,
                "c_max": r1(m(sm.get("c_temp"), 1)), "g_max": r1(m(sm.get("g_temp"), 1)),
                "duration": self.total_time(self._real_secs(sm)),       # "14 min": 14:10 looked like a time of day
                "when": time.strftime("%d %b %Y", time.localtime(sm["start"])).lstrip("0"),     # the card's own language
                "when_fa": "%d %s %d" % (time.localtime(sm["start"]).tm_mday, self.FA_MONTHS[time.localtime(sm["start"]).tm_mon - 1],
                                         time.localtime(sm["start"]).tm_year),
                "throttle": SessionReport.throttle_line(sm), "bench": bool(sm.get("benchmark")),
                "link": self.SHARE_LINK}

    # ---- "Export for AI analysis": one plain text file with everything about one session
    AI_COLS = (("t", "time (s)"), ("fps", "FPS"), ("c_use", "CPU %"), ("c_temp", "CPU °C"), ("c_clk", "CPU MHz"),
               ("c_pow", "CPU W"), ("g_use", "GPU %"), ("g_temp", "GPU °C"), ("g_clk", "GPU MHz"), ("g_pow", "GPU W"),
               ("vram", "VRAM GB"), ("ram", "RAM %"), ("avail", "RAM free GB"), ("g_plim", "GPU power-limited"),
               ("g_therm", "GPU slowed by heat"))

    def session_ai_text(self, sid, lang="en"):
        """Markdown for an AI: a ready question, this PC, the session summary, what Lmonitor found,
        earlier sessions of the same game and every reading (CSV). No user or PC name in it."""
        it = next((x for x in self.session_store.list() if x["id"] == sid), None)
        if it is None:
            return ""
        sm = it["summary"]
        lay = self._layout or {}
        inf = self.telemetry.info
        L = []
        ask = ("Answer in Persian (Farsi), in simple words. " if lang == "fa" else "Answer in simple words. ")
        L += ["# Lmonitor game session - for AI analysis", "",
              "## What I want from you",
              ask + "You are a PC gaming performance expert. Below is one game session recorded by Lmonitor "
              "(a Windows overlay and system monitor) on my PC: the hardware, the summary, what Lmonitor "
              "already noticed, earlier sessions of the same game, and every reading taken every 2 seconds. "
              "Please tell me: 1) how well the game ran (smoothness, stutters, 1% lows); 2) what limited the "
              "frame rate (GPU, CPU, power limit, heat, memory, drive, background programs) with the evidence "
              "from the numbers; 3) temperatures and power - normal or not for this hardware; 4) concrete "
              "steps that would most likely help, most useful first (game settings, Windows / driver "
              "settings, cooling, upgrades), and what each would probably change. Do not guess values that "
              "are missing: empty cells mean the sensor gave no reading.", ""]
        L += ["## This PC"]
        c, g = lay.get("cpu") or {}, lay.get("gpu") or {}
        L.append("- Type: " + {"laptop": "laptop", "desktop": "desktop PC"}.get(lay.get("kind"), "not detected"))
        if c.get("name"):
            L.append("- CPU: %s (%s cores, %s threads%s)" % (c["name"], c.get("cores"), c.get("threads"),
                     ", %s P + %s E" % (c["p_cores"], c["e_cores"]) if c.get("p_cores") else ""))
        if g.get("name"):
            L.append("- Graphics: " + g["name"] + (" (+ " + ", ".join(g.get("integrated") or []) + ")" if g.get("integrated") else ""))
        ram = lay.get("ram") or {}
        if ram.get("sticks"):
            s0 = ram["sticks"][0]
            L.append("- RAM: %d x %s GB %s-%s %s (%s slots)" % (len(ram["sticks"]), s0.get("gb"), s0.get("type"), s0.get("speed"),
                                                               s0.get("form"), ram.get("slots")))
        for d in lay.get("drives") or []:
            L.append("- Drive: %s, %s, %s GB %s" % (d.get("model"), d.get("kind"), d.get("size_gb"), " ".join(d.get("letters") or [])))
        if inf.windows:
            L.append("- Windows: " + inf.windows)
        for k, label in (("driver", "Graphics driver"), ("plan", "Power mode"), ("windows_build", "Windows build")):
            if sm.get(k):
                L.append("- %s during the session: %s" % (label, sm[k]))
        L.append("")
        L += (["## Session", "- Game: %s (%s)" % (self.game_name(sm.get("game")), sm.get("game")),
              "- When: " + self._when(sm.get("start")), "- Length: %.0f min" % ((sm.get("duration") or 0) / 60),
              "- Benchmark run: " + ("yes" if sm.get("benchmark") else "no")]
              + (["- My own note (not measured): " + sm["note"]] if sm.get("note") else []) + [""])
        skip = {"apps", "start", "game", "note"}
        L += ["## Summary (Lmonitor's numbers)", "```json",
              json.dumps({k: v for k, v in sm.items() if k not in skip}, ensure_ascii=False, indent=1, default=str), "```", ""]
        try:
            noticed = SessionReport.noticed(sm)
            if noticed:
                L.append("## What Lmonitor noticed")
                for n in noticed:
                    L.append("- [%s] %s%s%s" % (n.get("sev", ""), n.get("text", ""), (" Tip: " + n["tip"]) if n.get("tip") else "",
                                                 (" (" + n["more"] + ")") if n.get("more") else ""))
                L.append("")
        except Exception:
            Logger.error("ai export noticed")
        if sm.get("apps"):
            L += ["## Other programs during the session (CPU / memory / disk)", "```json",
                  json.dumps(sm["apps"], ensure_ascii=False, indent=1, default=str), "```", ""]
        earlier = [x for x in self.session_store.list() if x["game"] == sm.get("game") and x["id"] != sid
                   and not x["summary"].get("live")][:5]
        if earlier:
            L.append("## Earlier sessions of the same game (newest first)")
            L.append("| when | min | avg FPS | 1% Low | CPU °C | GPU °C | GPU % |")
            L.append("|---|---|---|---|---|---|---|")
            for e in earlier:
                es = e["summary"]

                def f(k):
                    v = es.get(k)
                    return "" if v is None else ("%.0f" % v if isinstance(v, (int, float)) else str(v))
                L.append("| %s | %.0f | %s | %s | %s | %s | %s |" % (self._when(e["start"]), (e.get("duration") or 0) / 60,
                         f("avg_fps"), f("low1"), f("c_temp_avg") or f("c_temp"), f("g_temp_avg") or f("g_temp"), f("g_use_avg") or f("g_use")))
            L.append("")
        smp = self.session_store.samples(sid)
        L.append("## Every reading (one row every 2 s)")
        if not smp:
            L += ["Not kept for this session (only the newest sessions keep their readings).", ""]
        else:
            cols = [(k, h) for k, h in self.AI_COLS if k in smp]
            n = max(len(smp[k]) for k, _ in cols) if cols else 0
            t0 = (smp.get("t") or [None])[0]
            L += ["```csv", ",".join(h for _, h in cols)]
            for i in range(n):
                row = []
                for k, _ in cols:
                    v = smp[k][i] if i < len(smp[k]) else None
                    if k == "t" and v is not None and t0 is not None:
                        v = v - t0
                    row.append("" if v is None else ("%d" % v if isinstance(v, bool) else
                                                     ("%.1f" % v if isinstance(v, float) else str(v))))
                L.append(",".join(row))
            L += ["```", ""]
        L.append("_Made by Lmonitor %s. Empty = no reading. No user name or PC name is included._" % AppInfo.VERSION)
        return "\n".join(L)

    def session_ai_export(self, sid, folder=None, lang="en"):
        """Write the AI file to Documents\\Lmonitor\\AI (or `folder`) -> its path, or "" on failure."""
        import os
        import re
        try:
            text = self.session_ai_text(sid, lang)
            if not text:
                return ""
            sm = self._summary(sid) or {}
            folder = folder or os.path.join(os.path.expanduser("~"), "Documents", "Lmonitor", "AI")
            os.makedirs(folder, exist_ok=True)
            safe = re.sub(r'[\\/:*?"<>|]+', "_", self.game_name(sm.get("game")) or "session")[:60].strip() or "session"
            path = os.path.join(folder, "%s %s.md" % (safe, time.strftime("%Y-%m-%d %H-%M-%S", time.localtime(sm.get("start") or time.time()))))
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
            return path
        except Exception:
            Logger.error("ai export")
            return ""

    def session_suggest(self, sid):
        """The session "Compare" starts with, or -1: the last one of the same game played the same way."""
        sm = self._summary(sid)
        if sm is None:
            return -1
        with_smart = self._played
        got = SessionReport.suggest(with_smart(sid, sm), [(x["id"], with_smart(x["id"], x["summary"])) for x in self.session_store.list()
                                                          if x["game"] == sm["game"] and x["id"] != sid])
        return -1 if got is None else got

    def session_compare(self, a, b):
        sa, sb = self._summary(a), self._summary(b)
        if sa is None or sb is None:
            return {"ok": False, "note": "One of the sessions no longer exists.", "rows": [], "changed": []}
        sa, sb = self._played(a, sa), self._played(b, sb)
        r = SessionReport.compare(sa, sb, self.change_log.load())
        old, new = (sa, sb) if sa["start"] <= sb["start"] else (sb, sa)
        r["before"], r["after"] = self._when(old["start"]), self._when(new["start"])
        r["before_dur"], r["after_dur"] = self.total_time(old.get("duration")), self.total_time(new.get("duration"))
        r["before_note"], r["after_note"] = old.get("note") or "", new.get("note") or ""
        for row in r["rows"]:
            row["before_text"] = "%.0f%s" % (row["before"], (" " + row["unit"]) if row["unit"] else "")
            row["after_text"] = "%.0f%s" % (row["after"], (" " + row["unit"]) if row["unit"] else "")
        return r

    def session_compare_many(self, base, others):
        """The opened session beside up to four others (SessionReport.compare_many), with what each column is called."""
        ids = [base] + [i for i in dict.fromkeys(others) if i != base][:SessionReport.MOST - 1]
        sums = [self._summary(i) for i in ids]
        if None in sums:
            return {"ok": False, "note": "One of the sessions no longer exists.", "rows": [], "cols": []}
        sums = [self._played(i, s) for i, s in zip(ids, sums)]
        r = SessionReport.compare_many(sums[0], sums[1:])
        r["cols"] = [{"id": ids[i], "base": i == 0, "when": self._when(sums[i]["start"]), "dur": self.total_time(sums[i].get("duration")),
                      "note": sums[i].get("note") or "", "fair": r["fair"][n], "why": r["why"][n]} for n, i in enumerate(r["order"])]
        return r

    def clear_history(self):
        """About > Delete my history: game sessions, PC check results and network counts.
        Settings and the Optimizer's undo list stay (the list is needed to undo changes)."""
        done = []
        for name, fn in (("sessions", self.session_store.clear), ("network", self.net_meter.clear)):
            try:
                fn()
                done.append(name)
            except Exception:
                Logger.error("clear " + name)
        try:
            p = self.scanner.store.path
            if os.path.exists(p):
                os.remove(p)
            self.scanner.issues, self.scanner.when, self.scanner.summary = [], None, None
            done.append("scans")
        except Exception:
            Logger.error("clear scans")
        self.reports.report = None
        self._last_sess_t = 0.0
        return done

    # ---- what goes into the diagnostic report about this PC (no names, no serial numbers)
    def report_system(self):
        import re
        tel, inf = self.telemetry, self.telemetry.info
        s = tel.snap or {}
        def state(v, stale=False, ok=True):
            if stale:
                return "stopped answering"
            return "available" if v is not None else ("not available" if ok else "not supported")
        mem = s.get("g_mem")
        errors = []
        try:
            with open(Paths.LOG_FILE, encoding="utf-8", errors="replace") as f:
                for ln in f:
                    m = re.match(r"\[(\d{4}-\d\d-\d\d) [\d:]+\] (.+)", ln)
                    if m and m.group(2).strip():
                        errors.append(m.group(1) + "  " + m.group(2).strip()[:60])
        except OSError:
            pass
        return {
            "cpu": self.host.cpu_name_raw or inf.cpu_registry or "",
            "gpu": self.gpu.display_name() or (inf.gpu_drivers[0][0] if inf.gpu_drivers else ""),
            "gpu_driver": inf.nvidia_driver or (inf.gpu_drivers[0][1] if inf.gpu_drivers else ""),
            "ram_gb": round(psutil.virtual_memory().total / 1024 ** 3, 1),
            "vram_gb": round(mem[1], 1) if mem else None,
            "windows": "%s %s (build %s)" % (platform.system(), platform.release(), windows_build()),
            "admin": bool(WinApi.admin),
            "sensors": {"CPU temperature": state(s.get("c_temp"), self.cpu.stale),
                        "CPU power": state(s.get("c_pow"), self.cpu.stale),
                        "GPU temperature": state(s.get("g_temp"), self.gpu.stale),
                        "GPU power": state(s.get("g_pow"), self.gpu.stale),
                        "GPU memory": state(s.get("g_mem"), self.gpu.stale),
                        "Frame rate (PresentMon)": "available" if self.fps.alive else "not running"},
            "errors": errors[-10:], "error_count": len(errors),
        }

    def session_detail(self, sid):
        """Every measured number of one session (SessionView.measures), for "All measurements"."""
        sm = self._summary(sid)
        return SessionView.measures(sm, bool(sm.get("smart") or self._smart.get(sid))) if sm is not None else {}

    # ================================================= What's new (once after an update)
    def whats_new(self):
        """The What's new box to show now, or None. A new install shows nothing (the version
        is just remembered); an update shows what was added since the last seen version."""
        cur, seen = AppInfo.VERSION, self.settings["seen_version"]
        if not seen and not self.settings.existed:
            self.whats_new_seen()
            return None
        return WhatsNew.pending(seen, cur)

    def whats_new_seen(self):
        self.settings["seen_version"] = AppInfo.VERSION
        self.settings.save()

    # ================================================= network usage (Home > Network)
    USAGE_RANGES = (1, 7, 15, 30)
    # the parts of a day on the Network usage page: name, its hours
    DAY_PARTS = (("Late night", range(0, 6)), ("Morning", range(6, 12)), ("Afternoon", range(12, 18)), ("Evening", range(18, 24)))
    FA_DAYS = ("دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه", "شنبه", "یکشنبه")
    FA_MONTHS = ("ژانویه", "فوریه", "مارس", "آوریل", "مه", "ژوئن", "ژوئیه", "اوت", "سپتامبر",
                 "اکتبر", "نوامبر", "دسامبر")

    def _date_text(self, t, short=False):
        lt = time.localtime(t)
        if self.settings["language"] == "fa":
            if short:
                return "%d %s" % (lt.tm_mday, self.FA_MONTHS[lt.tm_mon - 1])
            return "%s %d %s %d" % (self.FA_DAYS[lt.tm_wday], lt.tm_mday, self.FA_MONTHS[lt.tm_mon - 1],
                                    lt.tm_year)
        return time.strftime("%d %b" if short else "%A %d %B %Y", lt).lstrip("0")

    def _hm_time(self, t):
        return time.strftime("%H:%M", time.localtime(t))

    @staticmethod
    def _hours_text(a, b):
        """The hours a..b of a day, this PC's own time, 24 h in both languages: '06:00 – 12:00' (the day ends at 24:00).
        Kept together left to right: a Persian line would swap the two ends."""
        return "\u2066%02d:00 \u2013 %02d:00\u2069" % (a, b)

    @staticmethod
    def _size(n):
        return "0 MB" if not n else fmt_size(n)

    def _day_name(self, t, today):
        """A day in the list: "Today" / "Yesterday" / its weekday and date."""
        ago = round((today - t) / 86400)
        if ago in (0, 1):
            fa = self.settings["language"] == "fa"
            return (("امروز", "دیروز") if fa else ("Today", "Yesterday"))[ago]
        return self._date_text(t).rsplit(" ", 1)[0]

    def net_usage_view(self, days=1, day=None, hour=-1, part=-1):
        """Everything the Network usage view shows, as plain data.
        days: 1 / 15 / 30; day: start time of the chosen day (None = the newest);
        hour: 0-23 to list the programs of one hour, -1 = the whole day;
        part: 0-3 the same for one part of the day (DAY_PARTS), with its six hours in "partHours"
        (hour: one of them)."""
        nu = self.net_usage
        if days not in self.USAGE_RANGES:
            days = 1
        state = ("admin" if nu.error == "admin" else "loading" if nu.busy and not nu.loaded
                 else "error" if nu.error and not nu.loaded else "ready" if nu.loaded else "idle")
        out = {"state": state, "busy": nu.busy, "live": NetUsage.LIVE, "error": "" if nu.error == "admin" else nu.error,
               "days": days, "hour": hour, "part": part,
               "updated": self._date_text(nu.newest, True) + "  " + self._hm_time(nu.newest)
               if nu.newest else ""}
        if not nu.loaded:
            # Windows' records cannot be read (no admin rights / a failed copy): still show what
            # Lmonitor measured itself (totals per hour, no programs) instead of an empty page
            own = nu.error and nu.meter is not None and nu.meter.slots(time.time() - days * 86400)
            if not own:
                return out
            out.update(state="ready", partial="admin" if nu.error == "admin" else "error")
        ds = nu.days(days)
        top = max([d["down"] + d["up"] for d in ds] or [0]) or 1
        starts = [d["start"] for d in ds]
        td = ds[-1]                             # Home shows the very same number (net_today)
        self._today = (time.time(), nu.version, (td["down"], td["up"], self._size(td["down"] + td["up"])))
        if day not in starts:
            day = starts[-1]
        total_d, total_u = sum(d["down"] for d in ds), sum(d["up"] for d in ds)
        out.update(total=self._size(total_d + total_u), down=self._size(total_d), up=self._size(total_u),
                   day=day, dayText=self._date_text(day), dayName=self._day_name(day, starts[-1]),
                   bars=[{"start": d["start"], "label": self._date_text(d["start"], True), "name": self._day_name(d["start"], starts[-1]),
                          "day": time.localtime(d["start"]).tm_mday,
                          "down": d["down"] / top, "up": d["up"] / top,
                          "text": self._size(d["down"] + d["up"]), "sel": d["start"] == day} for d in ds])
        hours, progs = nu.day(day, hour if hour >= 0 else self.DAY_PARTS[part][1] if 0 <= part < 4 else None)
        hmax = max([h["down"] + h["up"] for h in hours] or [0]) or 1
        out["hours"] = [{"h": i, "down": h["down"] / hmax, "up": h["up"] / hmax,
                         "text": self._size(h["down"] + h["up"]), "empty": not (h["down"] or h["up"])}
                        for i, h in enumerate(hours)]
        # the simple list of the page: one row per hour that had traffic, in time order
        now = time.localtime()
        today = nu.day_start(time.time()) == day
        out["usedHours"] = [{"h": i, "range": self._hours_text(i, i + 1),
                             "text": self._size(h["down"] + h["up"]),
                             "down": self._size(h["down"]), "up": self._size(h["up"]),
                             "frac": (h["down"] + h["up"]) / hmax, "now": today and i == now.tm_hour}
                            for i, h in enumerate(hours) if h["down"] or h["up"]]
        sums = [sum(hours[h]["down"] + hours[h]["up"] for h in hs) for _, hs in self.DAY_PARTS]
        out["parts"] = [{"name": n, "range": self._hours_text(hs[0], hs[-1] + 1), "text": self._size(v),
                         "frac": v / (max(sums) or 1), "empty": not v, "sel": i == part}
                        for i, ((n, hs), v) in enumerate(zip(self.DAY_PARTS, sums))]
        hs = self.DAY_PARTS[part][1] if 0 <= part < 4 else []       # the hours of the chosen part
        vals = [hours[h]["down"] + hours[h]["up"] for h in hs]
        out["partHours"] = [{"h": h, "range": self._hours_text(h, h + 1), "text": self._size(v), "frac": v / (max(vals) or 1),
                             "empty": not v, "sel": h == hour, "later": today and h > now.tm_hour} for h, v in zip(hs, vals)]
        out["hourText"] = self._hours_text(hour, hour + 1) if hour >= 0 else ""
        best = max(range(24), key=lambda i: hours[i]["down"] + hours[i]["up"])
        most = hours[best]["down"] + hours[best]["up"]
        out["peak"] = {"range": self._hours_text(best, best + 1), "text": self._size(most)} if most else None
        dd, du = sum(h["down"] for h in hours), sum(h["up"] for h in hours)
        out.update(dayTotal=self._size(dd + du), dayDown=self._size(dd), dayUp=self._size(du))
        pmax = max([p["down"] + p["up"] for p in progs] or [0]) or 1
        out["apps"] = [{"name": p["name"], "total": self._size(p["down"] + p["up"]),
                        "down": self._size(p["down"]), "up": self._size(p["up"]),
                        "frac": (p["down"] + p["up"]) / pmax} for p in progs[:40]]
        return out

    def close(self):
        """Stop what the engine started (readers, PresentMon, sensor library).

        The readers stop first; then the sensor library is closed under its lock, so no
        thread is inside it when Python and .NET shut down. (Before, a reader thread could
        still call it during shutdown: "'MethodObject' object is not callable" in
        error.log.) Closing it also lets go of the PawnIO driver cleanly."""
        BackgroundReader.stopped = True
        try:                                    # the session of a game that still runs is saved up to now
            bg = getattr(self.sessions, "_bg", None)
            t = bg._thread if bg else None
            if t is not None:
                t.join(2)
            self.watch.stop()
            self.sessions.stop()
        except Exception:
            Logger.error("session at exit")
        try:
            self.net_meter.stop()
        except Exception:
            Logger.error("network meter stop")
        try:
            self.fps.stop()
        except Exception:
            Logger.error("backend close")
        try:
            self.host.suspend()
        except Exception:
            Logger.error("sensor library close at exit")
