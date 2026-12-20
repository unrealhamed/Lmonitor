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
import psutil
from copy import deepcopy

from lmonitor.graphs import GraphHistory
from lmonitor.engine import (AppInfo, Missing, CoolingTest, FmaKernel, on_battery, ErrorReport, battery_pct, interface_table, SlowdownCheck, BackgroundReader, CardStatus, ChangeLog, CpuLoad, Hud, SafeMode, Optimizer, Reports, SessionRecorder,
                             SessionStore, SessionView, Storage, fmt_size, pretty_name, Metrics, OverlayModel, CpuReader, DiagAnalyzer,
                             DiagRunner, FpsMonitor, GpuReader, LibreHardwareHost,
                             Logger, MemoryReader, ReportBuilder,
                             ScanStore, SessionAnalyzer, Settings, Telemetry,
                             Theme, WinApi, GameSettings, fmt_net, Profiles, OverlayPresets, NetUsage, NetMeter, WhatsNew,
                             Alerts, SessionReport, SessionSmart, windows_build, Paths, Baseline, CalmNumbers, Insights, AsusFans, CoolingTrend,
                             DriveTemps)

HW_TABS = (("CPU / GPU", "rows_processor"), ("Memory", "rows_memory"),
           ("Storage", "rows_storage"), ("Network", "rows_network"),
           ("Sensors", "rows_sensors"), ("System", "rows_system"))
HIST = 62            # samples for a sparkline: 60 shown + the ones sliding in and out
RANGES = (("Real time", 0), ("1 min", 60))     # time spans of every chart in the window


class Backend:
    def __init__(self):
        self.settings = Settings()
        self.host = LibreHardwareHost()
        self.cpu = CpuReader(self.host)
        self.gpu = GpuReader(self.host)
        Theme.apply_vendor(self.gpu.vendor())
        self.memory = MemoryReader()
        self.fps = FpsMonitor()
        self.graphs = GraphHistory()
        self.graph_fans = False         # fan RPM is read only while the Graphs page is open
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
        self.sessions = SessionRecorder(self.fps, self.cpu, self.gpu, self.session_store,
                                        lambda: self.settings["sessions_on"])
        self.sessions.extra = self.session_extra
        self.alerts = Alerts()
        self.slowdown = SlowdownCheck()     # PC check: "is something slowing my PC right now?"
        self.baseline = Baseline()
        self.cooling_trend = CoolingTrend()          # 1.40.4: cooling.json, see engine.CoolingTrend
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

    def _layout_path(self):
        return os.path.join(Paths.CFG_DIR, self.LAYOUT_FILE)

    def _layout_load(self):
        """The saved reading, or None when it is not usable."""
        try:
            with open(self._layout_path(), encoding="utf-8") as f:
                d = json.load(f)
            lay = d.get("layout")
            if (d.get("app") != AppInfo.VERSION or not isinstance(lay, dict) or lay.get("kind") not in ("laptop", "desktop")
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
                json.dump({"app": AppInfo.VERSION, "saved": lay.get("saved"), "layout": keep}, f)
            os.replace(p + ".tmp", p)
        except Exception:
            Logger.error("your pc: save")

    def _layout_read(self):
        self._layout_busy = True
        before = self._layout
        import threading

        def work():
            from lmonitor import hardware_layout as hl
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
    _fan_max = {}           # sensor fan -> the highest RPM seen this run (a fan that turned once is real)
    _fan_memo = {}          # fan channels: highest speed seen, which channels agree (hw_ident.fan_channels)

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
                if seen[key] > 0:           # a fan that turned stays listed (0 = stopped now), no flicker
                    (gfans if kind.startswith("Gpu") else fans).append(round(v or 0))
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
        fan_names = []
        asus = None
        if not fans:                            # the sensor library has none: ASUS laptops' own driver
            try:
                af = AsusFans.read()
                asus = [n for n, _ in AsusFans.fans()] if AsusFans.available() else None
            except Exception:
                af = []
            fans = [r for _, r in af]           # 0 = that fan stands still right now
            fan_names = [n for n, _ in af]
        try:
            from lmonitor.hw_ident import fan_census
            hl = self._layout or {}
            fan_info = fan_census(asus=asus, nvml_fans=(hl.get("gpu") or {}).get("fans"),
                                  sensor_fans={k: v for k, v in seen.items()},
                                  acpi_devices=(hl.get("fans") or {}).get("acpi", 0), laptop=hl.get("kind") == "laptop")
        except Exception:
            fan_info = None
        try:                                    # every fan channel with its state (the desktop map, 1.28.1)
            from lmonitor.hw_ident import fan_channels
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
                free[num] = free.get(num, 0) + r["free"] / 1e9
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
        now_t = time.time()
        if now_t - self._yp_today_t > 60 or not self._yp_today_t:
            self._yp_today_t = now_t
            try:
                lt = time.localtime(now_t)
                midnight = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1))
                self._yp_today = sum(d + u for _, d, u in self.net_meter.slots(midnight))
            except Exception:
                Logger.error("your pc: today")
                self._yp_today = None
        network = {"down": s.get("net_down"), "up": s.get("net_up"),
                   "adapter": main[0] if main else "",
                   "kind": getattr(net, "kinds", {}).get(main[0], "") if main else "",
                   "today": self._yp_today}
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
            "fans": fans, "fan_names": fan_names, "fan_info": fan_info, "drives": drives, "battery": battery, "cores": cores,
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
    _yp_today, _yp_today_t = None, 0.0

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
        from lmonitor import intro_info
        s = self.settings
        mode = s["intro"]
        if started_hidden or mode == "off" or not self.windows_animations():
            plan = "none"
        else:
            plan = "full"                       # "Start animation" on: every launch
        try:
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
        self._safe_found = SafeMode.running()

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
            self.sessions.safe = active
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
                self.cooling_test.tick(self.telemetry.snap, [float(r) for _, r in self.fan_list() if r],
                                       getattr(self.gpu, "thermal", None))
            except Exception:
                Logger.error("cooling test reading")
        # Reading the CPU sensors makes the sensor library visit every CPU core, which a game
        # can feel; while a game runs it is done every 2 s instead of every second. With nothing
        # on screen (idle, 1.29.0) it follows this reading's own pace (every 3.5 s): with
        # administrator rights the reads go through the driver and kept the closed app at 3 - 7 %
        # of a core on the author's laptop.
        try:
            self.cpu._bg.period = (CpuReader.GAME_PERIOD if game_fps is not None
                                   else self.IDLE_PERIOD if self.idle else 1.0)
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
        self.graphs.add(self.telemetry.snap, fresh, time.time())

    _asus_fans = None           # the ASUS driver answers (checked once)
    idle = False                # nothing of Lmonitor on screen (set by the sampler: no window, no overlay)
    IDLE_PERIOD = 3.5           # s; the CPU sensors' pace while idle (= the sampler's)

    FAN_LIST_TTL = 0.2          # s; the bar, both graph overlays and the charts share one reading
    _fl, _fl_t, _graph_fan_t = ([], 0.0), 0.0, 0.0
    _hud_snap, _hud_fan_t, _hud_load = -1.0, 0.0, None

    @property
    def _hud_cpu(self):
        return self.__dict__.setdefault("_hud_cpu_", deque(maxlen=4))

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
            from lmonitor.hw_ident import fan_channels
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
        if not out:
            if Backend._asus_fans is None:
                try:
                    Backend._asus_fans = bool(AsusFans.available())
                except Exception:
                    Backend._asus_fans = False
            if Backend._asus_fans:
                try:
                    out = [(n + " fan", int(r)) for n, r in AsusFans.read()]     # ~1 ms: read every time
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

    def tools_cooling(self):
        """The Cooling test page: the state, the live readings, the result and the saved tests."""
        ct = self.cooling_test
        last = ct.rows[-1] if ct.rows else None
        res = ct.result
        words = CoolingTest.VERDICTS.get(res["verdict"]) if res else None
        saved = list(reversed(ct.load_all()))
        for s in saved:
            s["date"] = self._date_text(s.get("when") or 0, True)
            s.setdefault("kind", "cpu")                  # results from before 1.41.0's choice: processor tests
        snap = self.telemetry.snap or {}
        rows = ct.rows
        # while it runs: the hottest so far and how much each clock fell since the start (live, measured)
        def first_clk(i):
            v = [r[i] for r in rows if 5 <= r[0] < 35 and r[i]]
            return sum(v) / len(v) if v else None
        def fall(i):
            a, b = first_clk(i), (last[i] if last and last[i] else None)
            return None if a is None or b is None or rows[-1][0] < 40 else max(0.0, (a - b) / a * 100)
        prev = ct.previous(res) if res and res.get("score") is not None else None
        return {"state": ct.state, "kind": ct.kind, "secs": round(ct.secs()), "total": CoolingTest.DURATION, "name": ct.name,
                "has_temp": snap.get("c_temp") is not None, "has_gpu_temp": snap.get("g_temp") is not None,
                "cpu_name": self._cpu_name(), "gpu_name": self._gpu_name(), "heavy": FmaKernel.get() is not None,
                "battery": on_battery() is True,
                "live": None if last is None else {"c_temp": last[1], "c_clk": last[2], "c_pow": last[3],
                                                   "c_use": last[4], "g_temp": last[5], "fan": last[6],
                                                   "g_clk": last[8], "g_pow": last[9], "g_use": last[10],
                                                   "c_hot": max([r[1] for r in rows if r[1] is not None], default=None),
                                                   "g_hot": max([r[5] for r in rows if r[5] is not None], default=None),
                                                   "c_fall": fall(2), "g_fall": fall(8)},
                "line": [r[1] for r in rows][-300:], "gline": [r[5] for r in rows][-300:],
                "result": res, "title": words[0] if words else "", "text": words[1] if words else "",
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
                "game": cur is not None and cur[1].lower() not in SessionRecorder.IGNORE}

    def missing_why(self):
        """kind -> {cause, text, fix} for cpu / fan / gpu / fps (the window shows the one it needs)."""
        f = self.missing_facts()
        out = {k: Missing.why(k, f) for k in ("cpu", "fan", "fps")}
        f["stale"] = bool(self.gpu.stale)
        out["gpu"] = Missing.why("gpu", f)
        return out

    def restart_presentmon(self):
        """The "--" fix for FPS: start the frame counter again (on the caller's thread)."""
        try:
            self.fps.stop()
        except Exception:
            pass
        self._fps_try = 0.0
        self.fps.start()
        return self.fps.alive

    def _game_fps(self):
        """Frame rate of the game in front right now, or None (no game / not measured)."""
        try:
            if not self.fps.alive:
                return None
            cur = self.fps.current()
            if cur is None or cur[1].lower() in SessionRecorder.IGNORE:
                return None
            snap = self.fps.snapshot(False)
            return snap[0] if snap and snap[0] else None
        except Exception:
            return None

    def game_name(self, exe):
        """Your own name for the program if you gave it one (Sessions), else
        'FortniteClient-Win64-Shipping.exe' -> 'FortniteClient-Win64-Shipping'"""
        exe = exe or ""
        own = self.settings["game_names"].get(exe.lower())
        if own:
            return own
        return exe[:-4] if exe.lower().endswith(".exe") else exe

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
        mem = (self.telemetry.snap or {}).get("g_mem")
        return {"driver": inf.nvidia_driver or (inf.gpu_drivers[0][1] if inf.gpu_drivers else ""),
                "windows": windows_build(), "cpu": self.host.cpu_name_raw or inf.cpu_registry or "",
                "gpu": self.gpu.display_name() or "", "ram_gb": round(psutil.virtual_memory().total / 1024 ** 3)}

    def _batt_health(self):
        """The battery's charge now against its first one, in % (None = not reported)."""
        b = (self._layout or {}).get("battery") or {}
        f, d = b.get("full_wh"), b.get("design_wh")
        return round(f / d * 100) if f and d else None

    def _home_tips(self):
        """What to fill the suggestions with when nothing more important was measured:
        [{sev, text, why, go, icon}] - each from a real reading."""
        out = []
        rows = self.telemetry.storage._rows
        low = min((r for r in rows if r["total"] > 8 * 1024 ** 3), key=lambda r: r["free"] / r["total"], default=None)
        if low is not None and low["free"] / low["total"] < 0.25:
            out.append({"sev": "notice", "text": "Drive %s has %d GB free." % (low["mount"].rstrip("\\"), low["free"] / 1024 ** 3),
                        "why": "Storage shows what takes the space and what can be cleaned safely.", "go": "Storage", "icon": "disk"})
        h = self._batt_health()
        if h is not None:
            out.append({"sev": "ok" if h >= 80 else "notice", "text": "The battery holds %d%% of its first charge." % h,
                        "why": "That is healthy." if h >= 80 else "It has worn a little: the time away from the charger is shorter than when new.",
                        "go": "Your PC", "icon": "battery"})
        if not self.scanner.issues:
            out.append({"sev": "info", "text": "No PC check yet.", "why": "A read-only check takes about a minute.", "go": "PC check", "icon": "shield"})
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
            learning = [i for i in items if i.get("text") == "Lmonitor is still learning your PC."]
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
        sc = ReportBuilder.score(self.scanner.issues)
        rows.append({"t": "PC check", "v": ("%d / 100" % sc["value"]) if sc["value"] is not None else "Not scanned yet",
                     "sev": "none" if sc["value"] is None else ("ok" if sc["value"] >= 80 else "notice" if sc["value"] >= 60 else "warn"),
                     "link": "PC check"})
        ev = {i.get("id"): i for i in self.scanner.issues}
        if not self.scanner.issues:
            st = {"v": "Not checked yet", "sev": "none"}
        elif "ev_kernel41" in ev or "ev_bugcheck" in ev:
            st = {"v": "Unexpected restarts", "sev": "warn"}
        else:
            st = {"v": "No recent crashes", "sev": "ok"}
        rows.append(dict(st, t="Stability", link="PC check"))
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
        return {"plan": self._plan or "", "driver": drv or "", "windows": windows_build(),
                "overlay": bool(st["on"] or st["hud_on"] or st["hud2_on"])}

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
        if cur is None or cur[1].lower() in SessionRecorder.IGNORE:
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
                "count": len(st["game_profiles"])}

    def forget_game_profile(self):
        self.settings.forget_game(self.settings.game)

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
        return s

    # ---- read side (cheap, no hardware access)
    def version(self):
        return AppInfo.VERSION

    def dashboard(self, range_index=0):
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
        sc = ReportBuilder.score(self.scanner.issues)
        fps = self.fps
        net = tel.network
        main = net.main_adapter()
        rx, tx = net.since_boot()
        return {
            "ready": True, "cards": cards, "pc": platform.node(), "user": self._user(),
            "network": dict({"down": fmt_net(s["net_down"], self.settings["net_unit"]),
                             "up": fmt_net(s["net_up"], self.settings["net_unit"]),
                             "hist": [v for v in list(h["net_down"])[-HIST:]],
                             "adapter": main[0] if main else "", "link": main[1] if main else 0,
                             "since_boot": fmt_size(rx + tx) if rx is not None else ""},
                            **self._net_details(net, main, h, rx, tx, s)),
            "pc_info": self.pc_info(sc),
            "insights": self.insights(),
            "cooling": self._cooling,
            "status": {"score": sc["value"], "covered": sc["covered"],
                       "total": sc["total"],
                       "cpu_sensor": t is not None, "gpu_sensor": gt is not None,
                       "fps": "ready" if fps.alive else (
                           "missing" if "not found" in (fps.status or "") else "idle")},
            "safe": {"active": self.safe_active, "game": self.safe_game},
            "why": self.missing_why(),          # 1.41.0: why a reading shows "--" (engine.Missing)
            "err_new": self.err_new and bool(self.settings.data.get("err_offer", True)),    # 1.41.0: offer a report
            "now": self.now_box(),
            # every drive with a letter (Classic Home, 1.40.0): free / total in GB, % used
            "drives": [{"mount": r["mount"].rstrip("\\"), "free_gb": r["free"] / 1024 ** 3,
                        "total_gb": r["total"] / 1024 ** 3, "use": r["pct"]} for r in rows[:6]],
            "yp": self._yp_safe() if self.yourpc_open else None,
        }

    _net_x = None          # (time, adapter, ipv4, today down, today up)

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
            td = tu = None
            try:
                lt = time.localtime(now_t)
                midnight = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1))
                sl = self.net_meter.slots(midnight)
                td, tu = sum(d for _, d, _u in sl), sum(u for _, _d, u in sl)
            except Exception:
                Logger.error("network: today")
            x = self._net_x = (now_t, name, ip, td, tu)
        return {"down_bps": s.get("net_down"), "up_bps": s.get("net_up"),
                "hist_up": [v for v in list(h["net_up"])[-HIST:]],
                "kind": getattr(net, "kinds", {}).get(name, "") if name else "",
                "ipv4": x[2], "connected": bool(name),
                "rx": fmt_size(rx) if rx is not None else "", "tx": fmt_size(tx) if tx is not None else "",
                "today_down": fmt_size(x[3]) if x[3] is not None else "",
                "today_up": fmt_size(x[4]) if x[4] is not None else ""}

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

    def pc_info(self, score=None):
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
        sc = score or ReportBuilder.score(self.scanner.issues)
        out["score"] = sc["value"]
        out["scan_when"] = self._when(self.scanner.when) if self.scanner.when else ""
        return out

    def now_box(self):
        """What is going on right now, for the Home page: the game in front and its frame
        rate, the session recorder, the last saved session. Real values or None."""
        game = None
        try:
            if self.fps.alive:
                cur, snap = self.fps.current(), self.fps.snapshot(False)
                if cur and snap:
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
            return "Paused by anti-cheat safe mode"
        if not WinApi.is_admin():
            return "Needs admin for temperature"
        hint = self.telemetry._cpu_hint(None) or ""
        return hint.replace("n/a", "").strip(" ()") or "CPU sensor not available"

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

    def set_setting(self, key, value):
        """Set one setting through the engine's validation. -> True if known."""
        if key not in Settings.DEFAULTS:
            return False
        cfg = deepcopy(self.settings.data)
        cfg[key] = value
        self.settings.data.update(Settings._clean(cfg))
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
        self.settings.data.update(Settings._clean(cfg))
        self.settings.note_change(list(values))
        self.overlay_changed()
        return True

    def set_show(self, key, on):
        if key not in Metrics.KEYS:
            return False
        self.settings.data["show"][key] = bool(on)
        changed = ["show"]
        if OverlayPresets.current(self.settings.data) == "custom":     # 1.41.0: the Custom preset keeps its own numbers
            self.settings.data["ov_custom"] = dict(self.settings.data["show"])
            changed.append("ov_custom")
        self.settings.note_change(changed)
        self.overlay_changed()
        return True

    def set_density(self, key):
        show = Profiles.density_show(key)
        if show is None:
            return False
        self.settings.data["show"] = show
        self.settings.note_change(["show"])
        self.overlay_changed()
        return True

    def density(self):
        return Profiles.density_of(self.settings.show)

    def overlay_preset(self):
        return OverlayPresets.current(self.settings.data)

    def set_overlay_preset(self, key):
        """Pick a preset on the Overlay page; the switch stays as it is."""
        s = self.settings.data
        vals = OverlayPresets.values(key, OverlayPresets.is_on(s))
        if vals is None:
            return False
        # 1.41.0: Custom keeps its own numbers - saved when another preset is picked, back when it is picked again
        if OverlayPresets.current(s) == "custom" and key != "custom":
            vals["ov_custom"] = dict(s["show"])
        elif key == "custom" and s.get("ov_custom"):
            vals["show"] = dict(s["show"], **s["ov_custom"])
        vals["ov_preset"] = key
        return self.set_many(vals)

    def set_overlay_on(self, on):
        """The Overlay page's one switch."""
        return self.set_many(OverlayPresets.switch(self.settings.data, on))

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
        """Overlay settings back to the start; the window's look and language stay."""
        keep = {k: self.settings[k] for k in ("ui_mode", "ui_accent", "ui_scale", "language")}
        self.settings.reset()
        self.game = None
        self.settings.data.update(keep)

    def save_settings(self):
        self.settings.save()

    @staticmethod
    def value_hex():
        return Theme.WHITE

    def group_colors(self):
        cols = {"FPS": Theme.WHITE, "GPU": self.gpu.brand_color(),
                "CPU": self.cpu.brand_color(), "RAM": Theme.GRAY,
                "NET": Theme.NET_COLOR, "FAN": Theme.FAN_COLOR}
        cols.update(Theme.palette(self.settings["palette"]) or {})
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

    def ensure_fps(self, overlay_wants_fps):
        """PresentMon runs only while something needs it (FPS in the bar, or
        session recording). Retried at most every 10 seconds."""
        want = bool(overlay_wants_fps or self.settings["sessions_on"] or self.settings["profiles_on"]
                    or self.sessions.bench)
        if want and not self.fps.alive:
            now = time.monotonic()
            if now - self._fps_try >= 10:
                self._fps_try = now
                self.fps.start()
        elif not want and self.fps.alive:
            self.fps.stop()

    OVERLAY_TAGS = {"avg": "avg", "low": "1% low", "g_hot": "hot", "r_swap": "swap"}
    OVERLAY_PREFIX = ("Avg ", "1%Low ", "Swap ")
    _OVERLAY_NUM = re.compile(r"^([\u2193\u2191]\s*)?(--|N/A|~?\d[\d.]*(?:/\d[\d.]*)?)\s*(.*)$")

    @classmethod
    def overlay_parts(cls, key, text):
        """'62°C' -> ('', '62', '°C'); 'Avg 118' -> ('avg', '118', ''); '1%Low 90' -> ('1% low', '90', '');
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

    def overlay_view(self, texts):
        """Compose what the bar draws: groups in the user's order, only the
        items that are switched on. Plain data (no colors resolved by the UI)."""
        show, vh, gc = self.settings.show, self.value_hex(), self.group_colors()
        groups = []
        for gname, items in Metrics.ordered(self.settings["order"]):
            vis = [it for it in items if show.get(it[0])]
            if not vis:
                continue
            rows = []
            for key, label, _w in vis:
                if key == "graph":
                    continue
                text, color = texts.get(key, ("--", None))
                if key == "g_hot" and text == "--":
                    continue                    # a card without a hot spot: nothing to show
                tag, value, unit = self.overlay_parts(key, text)
                rows.append({"key": key, "label": label, "text": text,
                             "tag": tag, "value": value, "unit": unit,
                             "color": color if color and color != Theme.WHITE else vh})
            if not rows and not any(it[0] == "graph" for it in vis):
                continue
            groups.append({"name": gname, "color": gc.get(gname, Theme.WHITE),
                           "items": rows,
                           "graph": any(it[0] == "graph" for it in vis)})
        # 1.31.2: the Card design's fixed values (plain texts; the card draws them its own way)
        card = {k: texts.get(k, ("--", None))[0] for k in OverlayModel.CARD_KEYS if k != "graph"}
        return {"groups": groups, "graph": texts.get("__graph"), "card": card,
                "graph_gap": texts.get("__graph_gap", 0.0), "graph_ms": texts.get("__graph_ms", 0.0)}

    # ================================================= graph overlay (HUD)
    HUD_POINTS = 60                       # points per chart (the frame-time chart: 2x)
    HUD_FLOOR = {"fps": 60, "ft": 20, "g_pow": 40, "c_pow": 30}   # smallest scale top

    HUD_KEYS = ("fps", "ft", "g_temp", "c_temp", "g_use", "c_use", "r_use", "g_pow", "c_pow",
                "net_down", "net_up", "g_hot")
    HUD_FAST = {"g_use": True, "g_temp": True, "g_pow": True, "g_clk": True, "g_mem": True}

    hud_page_open = False               # the settings page shows a live preview

    def _hud_active(self):
        """Prefixes of the graph overlays that are switched on (all while the page is open)."""
        S = self.settings
        return [p for p in Settings.HUD_PREFIXES if S[p + "on"] or self.hud_page_open]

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
                    vals.update(g_use=use, g_temp=temp, g_pow=pw, g_hot=self.gpu.hot())
                # CPU usage from GetSystemTimes (own counters, one cheap call: CpuLoad), RAM from
                # one call too: both really read 4 times a second
                if self._hud_load is None:
                    self._hud_load = CpuLoad()
                # a load is always over a span: the newest second, worked out 4 times a second
                self._hud_cpu.append(self._hud_load.read())
                vals["c_use"] = sum(self._hud_cpu) / len(self._hud_cpu)
                vals["r_use"] = psutil.virtual_memory().percent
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
        out.update(points=n, extra=extra, end_ms=s["end_ms"], slot_ms=w * 1000.0, delay_ms=delay * 1000.0,
                   slow_ms=slow * 1000.0, now=self._now_numbers(live))
        return out

    _now_held, _now_t = None, 0.0

    def _now_numbers(self, live):
        """The readings for the numbers of the window: all of them together, once per Refresh interval
        (a second), as up to 1.31.5 - 4 times a second they could not be read. The lines next to them
        still follow every reading."""
        now, out = time.monotonic(), self._now_fresh(live)
        if (self._now_held is None or set(out) != set(self._now_held)
                or not 0 <= now - self._now_t < self.telemetry.interval - 0.05):
            self._now_held, self._now_t = out, now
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

    HOT_COLOR = "#ff5a4e"

    def _hud_gpu_temp_item(self, s, raw, live, slots, colors, i):
        """GPU temperature (1.30.0): the core and the hot spot (the hottest point of the chip) as two
        lines and two numbers, "57 / 68"; a card that reports no hot spot keeps one line."""
        core = list(s.get("g_temp") or [None] * slots)
        hot = list(s.get("g_hot") or [None] * slots)
        seen = [v["g_temp"] for _, v in raw if v.get("g_temp") is not None]
        seen_h = [v["g_hot"] for _, v in raw if v.get("g_hot") is not None]
        c = colors[i % len(colors)]
        item = {"key": "g_temp", "title": "GPU temp", "unit": "°C", "series": core, "max": 100, "color": c,
                "text": self._hud_text("g_temp", live.get("g_temp")),
                "lo": self._hud_text("g_temp", min(seen)) if seen else "--",
                "hi": self._hud_text("g_temp", max(seen + seen_h)) if seen else "--"}
        if seen_h or live.get("g_hot") is not None:
            item["text"] = "%s / %s" % (self._hud_text("g_temp", live.get("g_temp")), self._hud_text("g_temp", live.get("g_hot")))
            item["lines"] = [{"name": "core", "series": core, "color": c},
                             {"name": "hot spot", "series": hot, "color": self.HOT_COLOR}]
            item["max"] = 110 if max(seen_h or [0]) > 95 else 100
        return item

    def _hud_fans_item(self, s, raw, live, slots, colors, i):
        """The graph overlay's fan chart: one line per fan (its own color), the speeds of all of
        them as the value; a fan without a reading now shows "--"; no fans: "--" and no line."""
        now_list = live.get("fans") or []
        series = s.get("fans") or {}
        names = [n for n, _ in now_list] or sorted(series)
        lines, seen = [], []
        for j, n in enumerate(names):
            ser = list(series.get(n) or [None] * slots)
            seen += [v for v in ser if v is not None]
            lines.append({"name": OverlayModel.fan_label(n), "series": ser, "color": colors[(i + j) % len(colors)]})
        cur = dict(now_list)
        text = " / ".join("--" if cur.get(n) is None else "%d" % round(cur[n]) for n in names) if names else "--"
        lo, hi = (min(seen), max(seen)) if seen else (None, None)
        return {"key": "fans", "title": "Fans", "unit": "rpm", "text": text,
                "series": lines[0]["series"] if lines else [None] * slots, "lines": lines,
                "max": self._nice_max(seen, 1000),
                "lo": "--" if lo is None else "%d" % lo, "hi": "--" if hi is None else "%d" % hi,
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
        lo / hi are the real lowest / highest readings of the span (not slot averages)."""
        S = self.settings
        realtime = S[prefix + "window"] == 0
        sec = Hud.REALTIME_SECONDS if realtime else S[prefix + "window"]
        n = int(sec / Hud.REALTIME_SLOT) if realtime else self.HUD_POINTS
        w = sec / n
        period = self.hud_period()            # readings come at the fastest overlay's pace
        late = period * 1.5                                  # a reading may come this late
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
            if key == "g_temp":
                items.append(self._hud_gpu_temp_item(s, raw, held, n + extra, colors, i))
                continue
            series = list(s.get(key) or [None] * (n + extra))
            seen = [v[key] for _, v in raw if v.get(key) is not None]
            # the chart shows the slowest frames; the lowest is the best average, so the number (an
            # average) lies between the two
            low = [1000.0 / v["fps"] for _, v in raw if v.get("fps")] if key == "ft" else []
            items.append({"key": key, "title": title, "unit": unit,
                          "text": self._hud_text(key, calm.get(key, held.get(key))),
                          "series": series,
                          "max": fixed or self._nice_max(seen, self.HUD_FLOOR.get(key, 10)),
                          "lo": self._hud_text(key, min(seen + low)) if seen else "--",
                          "hi": self._hud_text(key, max(seen)) if seen else "--",
                          "color": colors[i % len(colors)]})
        for it in items:
            it["late_ms"] = self.slow_late() * 1000.0 if realtime and it["key"] in self.SLOW_KEYS else 0.0
        return {"items": items, "accent": accent, "window": sec, "realtime": realtime,
                "points": n, "extra": extra, "end_ms": s["end_ms"], "slot_ms": w * 1000.0,
                "delay_ms": (w + late) * 1000.0}

    # ================================================= tools pages (plain data)
    @staticmethod
    def _when(t):
        return time.strftime("%d %b %Y  %H:%M", time.localtime(t)) if t else ""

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

    OPEN_TEXT = {"ms-settings:startupapps": "Open Startup Apps",
                 "control powercfg.cpl": "Open Power Options",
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
            presets.append({"name": name, "title": title, "sub": sub,
                            "steps": [x[0] for x in o.preset_steps(name)],
                            "note": o.preset_note(name)})
        hist = []
        for c in reversed(self.change_log.load()[-30:]):
            hist.append({"id": c["id"], "when": self._when(c["t"]), "title": c["title"],
                         "before": c.get("before", ""), "after": c.get("after", ""),
                         "status": c.get("status", ""),
                         "undo": bool(c.get("revert")) and c.get("status") == "applied"})
        return {"busy": o.busy, "refreshed": o.refreshed, "startup": startup,
                "plans": plans, "plans_ok": o.plans is not None, "settings": settings,
                "presets": presets, "history": hist, "last": o.last}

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
                "large_done": st.large is not None, "last": st.last}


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

    def tools_reports(self):
        rp = self.reports
        rep = rp.report
        sd = self.slowdown
        out = {"busy": rp.busy, "last": rp.last, "folder": rp.folder(), "built": rep is not None,
               "slow": dict(sd.result or {}, busy=sd.busy, has=sd.result is not None, when=self._when(sd.when))}
        if rep:
            sc = rep["score"]
            out.update({"score": sc["value"], "covered": sc["covered"], "total": sc["total"],
                        "generated": self._when(rep["generated"]),
                        "scan_time": self._when(rep["scan_time"]),
                        # "to look at" = warnings and notices; information is counted apart
                        "issues": sum(1 for i in rep["issues"] if i.get("sev") in ("warn", "notice")),
                        "info_count": sum(1 for i in rep["issues"] if i.get("sev") not in ("warn", "notice")),
                        "ok_count": rep["ok_count"], "sessions": len(rep["sessions"]),
                        "changes": len(rep["changes"])})
        return out

    def tools_sessions(self):
        status, rec = self.sessions.status()
        items = []
        for s in self.session_store.list():
            sm = s["summary"]
            items.append({"id": s["id"], "game": self.game_name(s["game"]),
                          "when": self._when(s["start"]),
                          "duration": self.total_time(s["duration"]),
                          "avg_fps": sm.get("avg_fps"), "low1": sm.get("low1"),
                          "live": bool(sm.get("live")), "bench": bool(sm.get("benchmark"))})
        bench = self.sessions.bench
        return {"status": status, "recording": rec, "enabled": bool(self.settings["sessions_on"]),
                "bench": bench["state"] if bench else "",
                "items": items, "groups": self.session_groups()}

    @staticmethod
    def total_time(secs):
        secs = int(secs or 0)
        h, m = secs // 3600, secs % 3600 // 60
        return ("%d h %d min" % (h, m)) if h else ("%d min" % max(1, m) if secs >= 60 else "%d s" % secs)

    def session_groups(self):
        """One entry per program (never two programs in one entry), newest played first, each
        with its launches (sessions) and how its latest launch compares with its usual."""
        groups, order = {}, []
        rows = sorted(self.session_store.list(), key=lambda x: x["start"])
        for s in rows:
            key = (s["game"] or "").lower()
            g = groups.get(key)
            if g is None:
                g = groups[key] = {"exe": s["game"], "name": self.game_name(s["game"]), "sessions": [],
                                   "total": 0.0, "last_start": 0.0, "summaries": []}
                order.append(key)
            sm = s["summary"]
            g["sessions"].append({"id": s["id"], "when": self._when(s["start"]),
                                  "day": self.day_name(s["start"]), "day_fa": self.day_name(s["start"], True), "time": time.strftime("%H:%M", time.localtime(s["start"])),
                                  "duration": SessionView.clock(s["duration"]),
                                  "avg_fps": sm.get("avg_fps"), "low1": sm.get("low1"),
                                  "live": bool(sm.get("live")), "bench": bool(sm.get("benchmark")),
                                  "spark": [] if sm.get("live") else self.session_spark(s["id"])})
            g["total"] += s["duration"] or 0
            g["last_start"] = max(g["last_start"], s["start"])
            g["summaries"].append(sm)
        out = []
        for key in order:
            g = groups[key]
            # each session against this game's usual (the middle of its other finished sessions):
            # the same 3 % line as the report's "Compared with your earlier sessions"
            avgs = [None if x.get("live") else x.get("avg_fps") for x in g["summaries"]]     # same order as sessions
            for k, se in enumerate(g["sessions"]):
                rest = sorted(v for j, v in enumerate(avgs) if j != k and v) if se["avg_fps"] else []
                if se["live"] or len(rest) < 2:
                    se["tone"] = ""
                else:
                    mid = rest[len(rest) // 2]
                    d = (se["avg_fps"] - mid) / mid
                    se["tone"] = "good" if d >= 0.03 else "low" if d <= -0.03 else "same"
            done = [x for x in g["summaries"] if not x.get("live")]
            status = ""
            if done:
                fp = [t for t in SessionReport.trend(done[-1], done[:-1]) if t["label"] == "Average FPS"]
                if fp:
                    status = {None: "as usual", True: "faster than usual", False: "slower than usual"}[fp[0]["better"]]
            out.append({"exe": g["exe"], "name": g["name"], "count": len(g["sessions"]),
                        "total": self.total_time(g["total"]), "last": self._when(g["last_start"]),
                        "status": status, "live": any(x["live"] for x in g["sessions"]),
                        "sessions": list(reversed(g["sessions"])), "t": g["last_start"]})
        out.sort(key=lambda x: -x["t"])
        return out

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
        out = []
        if len(fps) >= 4:
            step = max(1, -(-len(fps) // self.SPARK_POINTS))
            for i in range(0, len(fps), step):
                c = [x for x in fps[i:i + step] if x is not None]
                out.append(round(sum(c) / len(c), 1) if c else None)
        self._sparks[sid] = out
        return out

    def _summary(self, sid):
        return next((x["summary"] for x in self.session_store.list() if x["id"] == sid), None)

    def session_report(self, sid):
        """The report of one session: main numbers, plain findings, details on request."""
        sm = self._summary(sid)
        if sm is None:
            return {}
        noticed = SessionReport.noticed(sm)
        tiles = SessionReport.tiles(sm)
        for t in tiles:
            v = t["value"]
            t["text"] = (None if v is None else SessionView.clock(v) if t["unit"] == "time"
                         else "%.0f" % v)
        earlier = [x["summary"] for x in sorted(self.session_store.list(), key=lambda x: x["start"])
                   if x["game"] == sm["game"] and x["start"] < sm["start"] and not x["summary"].get("live")]
        own = self.settings["game_names"].get((sm["game"] or "").lower(), "")
        smart = self.session_smart(sid, sm, earlier)
        if smart and smart.get("play_fps"):
            # the played numbers (no loading screens, menus or alt-tab) where the session has them
            play = {"avg_fps": smart.get("play_avg"), "low1": smart.get("play_low1"), "low01": smart.get("play_low01")}
            for t in tiles:
                if play.get(t["key"]) is not None:
                    t["value"] = play[t["key"]]
                    t["text"] = "%.0f" % t["value"]
            # its own drops (with their causes) take the place of the old "dropped sharply" line
            # ... and "what limited the game" takes the place of the old graphics-card-load lines
            noticed = [x for x in noticed if not x["text"].startswith(("The frame rate dropped sharply",
                       "Your graphics card often had power to spare", "Your graphics card set the frame rate"))]
        return {"id": sid, "game": self.game_name(sm["game"]), "exe": sm["game"],
                "title": own, "game_name": self.file_name(sm["game"]),
                "bench": bool(sm.get("benchmark")), "trend": SessionReport.trend(sm, earlier),
                "whatif": SessionReport.what_if(sm),
                "when": self._when(sm["start"]), "live": bool(sm.get("live")),
                "verdict": SessionReport.verdict(sm, noticed), "noticed": noticed, "tiles": tiles,
                "smart": smart, "tips": SessionSmart.tips(smart) if smart else [],
                "tone": "none" if sm.get("avg_fps") is None else "warn" if any(n["sev"] == "warn" for n in noticed)
                        else "notice" if any(n["sev"] == "notice" for n in noticed) else "good",
                "low1": sm.get("low1"), "c_max": SessionReport._m(sm.get("c_temp"), 1),
                "g_max": SessionReport._m(sm.get("g_temp"), 1),
                "ft": [None if v is None else round(v, 1) for v in (sm.get("ft") or [None] * 3)],
                "details": self.session_detail(sid), "chart": self.session_chart(sid)}

    _smart = {}                 # session id -> SessionSmart of an older session (worked out once from its samples)

    def session_smart(self, sid, sm, earlier):
        """What limited the game, moment by moment (1.41.0): saved with new sessions; for an older session
        it is worked out from its samples (the newest SessionStore.KEEP_SAMPLES keep them), else None."""
        s = sm.get("smart")
        if isinstance(s, dict) and s.get("v") == SessionSmart.VERSION:
            return s
        if sid in self._smart and not sm.get("live"):
            return self._smart[sid]
        try:
            smp = self.session_store.samples(sid)
            out = SessionSmart.analyze(smp, SessionSmart.learn(earlier)) if smp else None
        except Exception:
            Logger.error("session smart (older)")
            out = None
        if not sm.get("live"):
            self._smart[sid] = out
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
        lines = {"fps": thin("fps", True), "c_temp": thin("c_temp"), "g_temp": thin("g_temp")}
        top = {k: max([x for x in smp.get(k) or [] if x is not None], default=None) for k in ("c_temp", "g_temp")}
        span = max(1.0, t[-1] - t[0])
        # where the frame rate fell sharply (the report's own drops) and where the graphics driver
        # said "slowed by heat" (NVIDIA only; nothing is drawn where it said nothing) - 0..1 of the width
        sm = self._summary(sid) or {}
        smart = sm.get("smart") if isinstance(sm.get("smart"), dict) else self._smart.get(sid)
        if smart and smart.get("play_fps") is not None:          # 1.41.0: drops under the cap / this game's normal
            drops = [{"at": min(1.0, max(0.0, (d.get("at") or 0) / span)), "before": d.get("ref"), "low": d.get("low")}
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
        return dict(lines, mins=max(1, round((t[-1] - t[0]) / 60)), c_max=top["c_temp"], g_max=top["g_temp"],
                    drops=drops, heat=heat, timeline=(smart or {}).get("timeline") or [])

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
        r1 = lambda v: None if v is None else round(v)
        smp = self.session_store.samples(sid) or {}
        fps = smp.get("fps") or []
        n = len(fps)
        step = max(1, -(-n // self.SHARE_POINTS))
        ft = []
        for i in range(0, n, step):
            c = [x for x in fps[i:i + step] if x]
            ft.append(round(1000.0 / min(c), 1) if c else None)
        m = SessionReport._m
        pc = ""
        if not hide_pc:
            lay = self._layout or {}
            pc = ((lay.get("system") or {}).get("label") or "") if isinstance(lay, dict) else ""
        return {"game": self.game_name(sm["game"]), "avg": r1(sm.get("avg_fps")), "low1": r1(sm.get("low1")),
                "low01": r1(sm.get("low01")), "ft": ft, "ft_avg": (sm.get("ft") or [None])[0],
                "cpu": sm.get("cpu_name") or "", "gpu": sm.get("gpu_name") or "", "pc": pc,
                "c_max": r1(m(sm.get("c_temp"), 1)), "g_max": r1(m(sm.get("g_temp"), 1)),
                "duration": SessionView.clock(sm.get("duration") or 0),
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
        for k, label in (("driver", "Graphics driver"), ("plan", "Power plan"), ("windows_build", "Windows build")):
            if sm.get(k):
                L.append("- %s during the session: %s" % (label, sm[k]))
        L.append("")
        L += ["## Session", "- Game: %s (%s)" % (self.game_name(sm.get("game")), sm.get("game")),
              "- When: " + self._when(sm.get("start")), "- Length: %.0f min" % ((sm.get("duration") or 0) / 60),
              "- Benchmark run: " + ("yes" if sm.get("benchmark") else "no"), ""]
        skip = {"apps", "start", "game"}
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
            L.append("| when | min | avg FPS | 1% low | CPU °C | GPU °C | GPU % |")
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

    def session_compare(self, a, b):
        sa, sb = self._summary(a), self._summary(b)
        if sa is None or sb is None:
            return {"ok": False, "note": "One of the sessions is gone.", "rows": [], "changed": []}
        r = SessionReport.compare(sa, sb, self.change_log.load())
        old, new = (sa, sb) if sa["start"] <= sb["start"] else (sb, sa)
        r["before"], r["after"] = self._when(old["start"]), self._when(new["start"])
        for row in r["rows"]:
            row["before_text"] = "%.0f%s" % (row["before"], (" " + row["unit"]) if row["unit"] else "")
            row["after_text"] = "%.0f%s" % (row["after"], (" " + row["unit"]) if row["unit"] else "")
        return r

    def clear_history(self):
        """About > Delete my history: game sessions, PC check results and network counts.
        Settings and the Optimizer's undo list stay (the list is needed to undo changes)."""
        import os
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
        import os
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
        """Sections of one session: summary, findings, drops, apps."""
        sm = next((x["summary"] for x in self.session_store.list() if x["id"] == sid), None)
        if sm is None:
            return []
        rows = (SessionView.rows_summary(sm) + [("head", "What was found")]
                + SessionView.rows_findings(sm) + SessionView.rows_drops(sm)
                + SessionView.rows_apps(sm))
        return self.sections(rows)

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

    def _clock_text(self, h):
        """0-23 -> '4 PM' / '4 بعدازظهر' (which part of the day an hour is)."""
        n = h % 12 or 12
        if self.settings["language"] == "fa":
            part = ("بامداد" if h < 5 else "صبح" if h < 12 else "ظهر" if h == 12
                    else "بعدازظهر" if h < 18 else "شب")
            return "%d %s" % (n, part)
        return "%d %s" % (n, "AM" if h < 12 else "PM")

    @staticmethod
    def _ampm(h):
        """0-24 -> '12 AM', '6 AM', '12 PM' ... in both languages (the Network usage page)."""
        return "%d %s" % (h % 12 or 12, "AM" if h % 24 < 12 else "PM")

    def _ampm_time(self, t):
        lt = time.localtime(t)
        return "%d:%02d %s" % (lt.tm_hour % 12 or 12, lt.tm_min, "AM" if lt.tm_hour < 12 else "PM")

    def _hours_text(self, a, b):
        return "%s - %s" % (self._ampm(a), self._ampm(b))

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
               "updated": self._date_text(nu.newest, True) + "  " + self._ampm_time(nu.newest)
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
        out["usedHours"] = [{"h": i, "range": "%02d:00 - %02d:00" % (i, (i + 1) % 24),
                             "clock": self._clock_text(i), "text": self._size(h["down"] + h["up"]),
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
