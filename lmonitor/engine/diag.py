"""Lmonitor engine - Diagnostics: scans, collector, analyzer, runner.

Part of lmonitor.engine (split from engine.py in 1.40.4, nothing changed in behaviour).
No window code lives here."""
import json
import os
import subprocess
import threading
import time
import psutil
from lmonitor.engine.base import Logger, Paths
from lmonitor.engine.appinfo import SystemInfo
from lmonitor.engine.winapi import WinApi


class ScanStore:
    """The last scans (issues only), kept in %APPDATA%\\Lmonitor\\scans.json.
    Reports and before/after comparisons read them later."""
    KEEP = 20

    def __init__(self, path=None):
        self.path = path or os.path.join(Paths.CFG_DIR, "scans.json")

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return [s for s in data if isinstance(s, dict) and isinstance(s.get("issues"), list) and "t" in s] if isinstance(data, list) else []
        except Exception:
            return []

    def add(self, scan):
        scans = (self.load() + [scan])[-self.KEEP:]
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(scans, f)
            os.replace(tmp, self.path)
        except Exception:
            Logger.error("scan store")


class DiagCollector:
    """Reads the facts from Windows (PowerShell, registry, psutil). Every
    reader returns None when Windows did not answer - never a guess."""
    APPROVED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved"

    @staticmethod
    def _reg(hive, path, name=None):
        import winreg
        h = {"HKCU": winreg.HKEY_CURRENT_USER, "HKLM": winreg.HKEY_LOCAL_MACHINE}[hive]
        key = winreg.OpenKey(h, path)
        try:
            return winreg.QueryValueEx(key, name)[0] if name is not None else key
        except OSError:
            return None

    @classmethod
    def reg_value(cls, hive, path, name):
        try:
            return cls._reg(hive, path, name)
        except Exception:
            return None

    # ---- each reader
    @classmethod
    def startup(cls):
        from lmonitor.engine.optimizer import StartupManager  # a later part: imported when used
        return [{"name": i["name"], "cmd": i["cmd"], "where": i["where"],
                 "enabled": i["enabled"]} for i in StartupManager.list()]

    @staticmethod
    def power():
        # powercfg itself: starting PowerShell only to start it took more than 8 s on an older laptop
        from lmonitor.engine.optimizer import PowerManager    # a later part: imported when used
        p = PowerManager.active()
        return p and dict(p, energy=WinApi.energy_saver())

    @staticmethod
    def battery():
        try:
            b = psutil.sensors_battery()
        except Exception:
            b = None
        return {"present": b is not None, "plugged": bool(b.power_plugged) if b else None}

    @staticmethod
    def disks():
        out = []
        for p in psutil.disk_partitions(all=False):
            if "cdrom" in p.opts or "removable" in p.opts or not p.fstype:
                continue
            try:
                u = psutil.disk_usage(p.mountpoint)
            except OSError:
                continue
            if u.total > 8 * 1024 ** 3:             # (a small service partition is always "full", as in part_facts)
                out.append({"mount": p.mountpoint, "total": u.total, "free": u.free})
        return out

    @classmethod
    def events(cls):
        rows = SystemInfo._json_t(
            # (no event found is an error for Get-WinEvent too; every other error means: not known)
            "try{$e=Get-WinEvent -FilterHashtable @{LogName='System'; Level=1,2,3; "
            "StartTime=(Get-Date).AddDays(-7)} -MaxEvents 1500 -ErrorAction Stop}"
            "catch{if($_.FullyQualifiedErrorId -like 'NoMatchingEventsFound*'){$e=@()}else{exit 1}};"
            "$e | Select-Object ProviderName,Id,Level,"
            "@{n='T';e={$_.TimeCreated.ToString('s')}} | ConvertTo-Json -Compress", 40)
        return [{"p": str(r.get("ProviderName") or ""), "id": int(r.get("Id") or 0),
                 "lvl": int(r.get("Level") or 0), "t": str(r.get("T") or "")}
                for r in rows]

    @staticmethod
    def gpu_drivers():
        rows = SystemInfo._json_t(
            "Get-CimInstance Win32_VideoController -ErrorAction Stop | Select-Object Name,"
            "DriverVersion,@{n='Date';e={if($_.DriverDate){$_.DriverDate.ToString("
            "'yyyy-MM-dd')}else{''}}} | ConvertTo-Json -Compress", 20)
        return [{"name": str(r.get("Name") or ""), "ver": str(r.get("DriverVersion") or ""),
                 "date": str(r.get("Date") or "")} for r in rows]

    @staticmethod
    def problem_devices():
        rows = SystemInfo._json_t(
            "Get-CimInstance Win32_PnPEntity -ErrorAction Stop | Where-Object {$_.ConfigManagerErrorCode"
            " -ne 0 -and $_.ConfigManagerErrorCode -ne 22} | Select-Object Name,"
            "PNPClass,ConfigManagerErrorCode | ConvertTo-Json -Compress", 25)
        return [{"name": str(r.get("Name") or "?"), "cls": str(r.get("PNPClass") or ""),
                 "code": r.get("ConfigManagerErrorCode")} for r in rows]

    @staticmethod
    def services():
        rows = SystemInfo._json_t(
            "Get-Service -Name SysMain,WSearch,DiagTrack,wuauserv,Audiosrv "
            "-ErrorAction SilentlyContinue | Select-Object Name,@{n='S';e={\"$($_.Status)\"}}"
            ",@{n='T';e={\"$($_.StartType)\"}} | ConvertTo-Json -Compress", 15)
        return {str(r.get("Name")): {"status": str(r.get("S")), "start": str(r.get("T"))}
                for r in rows}

    @classmethod
    def settings(cls):
        g = cls.reg_value
        return {
            "game_mode": g("HKCU", r"Software\Microsoft\GameBar", "AutoGameModeEnabled"),
            "game_dvr": g("HKCU", r"System\GameConfigStore", "GameDVR_Enabled"),
            "capture": g("HKCU", r"Software\Microsoft\Windows\CurrentVersion\GameDVR",
                         "AppCaptureEnabled"),
            "hags": g("HKLM", r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers", "HwSchMode"),
            "fast_startup": g("HKLM", r"SYSTEM\CurrentControlSet\Control\Session Manager\Power",
                              "HiberbootEnabled")}

    @staticmethod
    def memory():
        vm, sw = psutil.virtual_memory(), psutil.swap_memory()
        return {"ram_gb": vm.total / 1024 ** 3, "swap_gb": sw.total / 1024 ** 3}

    @classmethod
    def collect(cls, progress=lambda i, n, name: None):
        """-> facts dict. A reader that fails gives None and an entry in errors."""
        steps = [("startup", cls.startup), ("power", cls.power), ("battery", cls.battery),
                 ("disks", cls.disks), ("events", cls.events),
                 ("gpu_drivers", cls.gpu_drivers), ("devices", cls.problem_devices),
                 ("services", cls.services), ("settings", cls.settings),
                 ("memory", cls.memory)]
        facts, errors = {}, {}
        for i, (key, fn) in enumerate(steps):
            progress(i, len(steps), key)
            try:
                facts[key] = fn()
            except Exception as e:
                facts[key] = None
                # (shown on the PC check page: never the raw text of the error, that is for error.log)
                errors[key] = "Windows did not answer in time" if isinstance(e, subprocess.TimeoutExpired) else "Lmonitor could not read this"
                Logger.error(f"diagnostics: {key}")
        facts["errors"] = errors
        return facts


class DiagAnalyzer:
    """Turns facts into issues. An issue = {id, area, title, sev, evidence,
    explain, fix, open}. sev: ok / info / notice / warn / unknown.

    'warn' needs hard evidence. A missing answer is 'unknown', never red.
    Thresholds that are our own choice are named in the text."""
    GIB = 1024 ** 3
    PLANS = {"381b4222-f694-41f0-9685-ff5bb260df2e": "balanced",
             "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c": "high",
             "a1841308-3541-4fab-bc81-f71556f20b4a": "saver",
             "e9a42b02-d5df-448d-aa00-03f14749eb61": "ultimate"}
    STARTUP_MANY = 10               # our threshold for "many" enabled items
    LOW_FREE_PCT, CRIT_FREE_PCT, LOW_FREE_GB = 20, 10, 10
    DRIVER_OLD_DAYS = 365
    ORDER = {"warn": 0, "notice": 1, "unknown": 2, "info": 3, "ok": 4}
    SEV_WORD = {"warn": "Warning", "notice": "Notice", "unknown": "Unknown",
                "info": "Info", "ok": "OK"}

    @staticmethod
    def issue(id_, area, title, sev, evidence, explain, fix, open_=None):
        return {"id": id_, "area": area, "title": title, "sev": sev,
                "evidence": list(evidence), "explain": explain, "fix": fix,
                "open": open_}

    @classmethod
    def unknown(cls, id_, area, title, facts, key):
        why = (facts.get("errors") or {}).get(key) or "Windows did not answer"
        return cls.issue(id_, area, title, "unknown", [why],
                         "This could not be checked. It does not mean something is wrong.",
                         "Run the check again. If it stays unknown, that part of Windows may be switched off.")

    @classmethod
    def analyze(cls, facts, now=None):
        out = []
        for fn in (cls.startup, cls.power, cls.disks, cls.events, cls.drivers,
                   cls.devices, cls.memory, cls.services, cls.settings):
            try:
                out += fn(facts)
            except Exception:
                Logger.error(f"diagnostics analyze {fn.__name__}")
        out.sort(key=lambda i: (cls.ORDER[i["sev"]], i["area"]))
        return out

    # ---- startup
    @classmethod
    def startup(cls, f):
        items = f.get("startup")
        if items is None:
            return [cls.unknown("startup", "Startup", "Programs that open with Windows", f, "startup")]
        on = [i for i in items if i["enabled"]]
        off = len(items) - len(on)
        ev = [f"{len(on)} on, {off} off"]
        ev += [f"{i['name']}  -  {i['where']}" for i in on[:6]]
        if len(on) > 6:
            ev.append(f"+{len(on) - 6} more")
        many = len(on) >= cls.STARTUP_MANY
        return [cls.issue(
            "startup", "Startup", "Programs that open with Windows",
            "notice" if many else "ok", ev,
            ("These programs open together with Windows. They use some RAM and make the start slower. "
             + (f"{len(on)} is a lot; up to {cls.STARTUP_MANY} is fine."
                if many else "The number is fine.")
             + " Only you know which ones you need."),
            "Open the list and switch off what you do not need. You can switch it on again at any time.",
            "ms-settings:startupapps")]

    # ---- power plan
    @classmethod
    def power(cls, f):
        p = f.get("power")
        if p is None:
            return [cls.unknown("power", "Power", "Power mode", f, "power")]
        kind = cls.PLANS.get(p["guid"], "custom")
        bat = f.get("battery") or {}
        laptop, plugged = bat.get("present"), bat.get("plugged")
        ev = [f"Power mode now: {p['name']}"]
        if laptop:
            ev.append("Laptop, " + ("plugged in" if plugged else "on battery"))
        if p.get("energy") and not (laptop and not plugged):       # any plan: it lies over the maker's "Turbo" too
            return [cls.issue(
                "power", "Power", "Energy saver slows your PC down", "notice", ev,
                "Windows holds the processor back to save electricity, also when the charger is in.",
                "Switch Energy saver off in Windows Settings > System > Power & battery.",
                "ms-settings:powersleep")]
        if kind == "saver" and not (laptop and not plugged):
            return [cls.issue(
                "power", "Power", "The power mode slows your PC down", "notice", ev,
                "Power saver makes the processor slower to save electricity, so games get less FPS" + (". The charger is in, so you do not need to save power." if laptop else "."),
                "Choose \"Balanced\", or \"High performance\" for games.",
                "control powercfg.cpl")]
        if kind == "custom":
            return [cls.issue(
                "power", "Power", "Power mode", "info", ev,
                "This power mode was made by you or the maker, so Lmonitor cannot say if it slows the PC down.", "Nothing to do. If games feel slow, try \"Balanced\" or \"High performance\".", "control powercfg.cpl")]
        note = {"balanced": "\"Balanced\" is good for most PCs.",
                "high": "\"High performance\" keeps the PC fast. Good for games.",
                "ultimate": "\"Ultimate Performance\" keeps the PC fast. Good for games.",
                "saver": "Saving power on the battery is normal."}[kind]
        return [cls.issue("power", "Power", "Power mode", "ok", ev, note,
                          "No change needed.", "control powercfg.cpl")]

    # ---- disk space
    @classmethod
    def disks(cls, f):
        disks = f.get("disks")
        if disks is None:
            return [cls.unknown("disks", "Storage", "Free disk space", f, "disks")]
        out = []
        for d in disks:
            if not d["total"]:
                continue
            pct = 100.0 * d["free"] / d["total"]
            gb = d["free"] / cls.GIB
            ev = [f"{d['mount']}  {gb:.1f} GB free of {d['total'] / cls.GIB:.0f} GB "
                  f"({pct:.0f} % free)"]
            if pct < cls.CRIT_FREE_PCT or gb < cls.LOW_FREE_GB:
                sev = "warn"
            elif pct < cls.LOW_FREE_PCT:
                sev = "notice"
            else:
                sev = "ok"
            low = sev != "ok"
            out.append(cls.issue(
                "disk_" + d["mount"].rstrip(":\\").lower(), "Storage",
                f"Free space on {d['mount'].rstrip(chr(92))}", sev, ev,
                ("Windows and games need free space to work and to update. With less than "
                 f"{cls.CRIT_FREE_PCT} % or {cls.LOW_FREE_GB} GB free, things get slow or stop working." if low else "There is enough free space."),
                ("Remove games you no longer play and empty the Recycle Bin. The Storage page shows what is safe to delete." if low else "No change needed."),
                "ms-settings:storagesense" if low else None))
        return out

    # ---- event log
    GROUPS = [
        ("kernel41", "The PC switched off suddenly",
         lambda p, i: "kernel-power" in p and i == 41, "warn",
         "Your PC did not shut down normally. It crashed, froze or lost power. Windows does not say which one.",
         "If it happens again: look at the temperatures, check the power cable, and undo any overclocking."),
        ("whea", "A part reported an error",
         lambda p, i: "whea" in p, None,
         "A part of your PC reported an error to Windows. Now and then it is harmless. Often, or marked \"Error\", it is serious.",
         "Update the drivers and the BIOS from the maker's site, and undo any overclocking. If it goes on, a service shop can check the parts."),
        ("tdr", "The graphics driver stopped for a moment",
         lambda p, i: p == "display" and i == 4101, "notice",
         "The graphics driver froze and Windows started it again. The screen may have flickered or a game may have closed.",
         "Install the newest graphics driver. If it happens again, look at the graphics card's temperature and undo any overclocking."),
        ("storage", "Drive errors",
         lambda p, i: (p in ("disk", "storport", "stornvme", "iastora", "iastorv")
                       and i in (7, 11, 51, 129, 153, 157))
                      or ("ntfs" in p and i in (50, 55, 98, 140)), "warn",
         "Windows had trouble reading or writing a drive. The drive may be failing, or a cable is loose.",
         "First copy your important files somewhere else. Then see the drive's health under Hardware > Storage."),
        ("bugcheck", "Blue screen (crash)",
         lambda p, i: ("systemerrorreporting" in p or p == "bugcheck") and i == 1001, "warn",
         "Windows crashed with a blue screen and started again.",
         "Common reasons: a driver, the RAM, or too much heat. The error code is in Event Viewer."),
    ]

    @classmethod
    def events(cls, f):
        ev = f.get("events")
        if ev is None:
            return [cls.unknown("events", "Event Log", "Windows' list of errors (7 days)",
                                f, "events")]
        out, used = [], set()
        for key, title, test, sev, why, fix in cls.GROUPS:
            hit = [e for e in ev if test(e["p"].lower(), e["id"])]
            if not hit:
                continue
            used.update(id(e) for e in hit)
            s = sev
            if key == "whea":
                errs = [e for e in hit if e["lvl"] <= 2]
                s = "warn" if errs else ("notice" if len(hit) >= 5 else "info")
            ids = sorted({(e["p"], e["id"]) for e in hit})[:4]
            last = max(e["t"] for e in hit)
            evid = [f"{len(hit)} time(s) in 7 days, last on {last.replace('T', ' ')}",
                    "Sources: " + ", ".join(f"{p} {i}" for p, i in ids)]
            if key == "kernel41" and len(hit) == 1:
                s = "notice"     # a single one can be a power cut
            out.append(cls.issue("ev_" + key, "Event Log", title, s, evid, why,
                                 fix, "eventvwr.msc"))
        rest = [e for e in ev if id(e) not in used and e["lvl"] <= 2]
        if rest:
            top = {}
            for e in rest:
                top[(e["p"], e["id"])] = top.get((e["p"], e["id"]), 0) + 1
            best = sorted(top.items(), key=lambda kv: -kv[1])[:3]
            out.append(cls.issue(
                "ev_other", "Event Log", "Other errors in Windows' list", "info",
                [f"{len(rest)} error(s) in 7 days"]
                + [f"{p} {i}: {n}x" for (p, i), n in best],
                "Lmonitor does not see these as a problem with your PC. Many Windows errors are harmless.",
                "Only look into them if your PC also crashes or gets slow.", "eventvwr.msc"))
        if not out:
            out.append(cls.issue(
                "ev_clean", "Event Log", "Windows' list of errors (7 days)", "ok",
                [f"{len(ev)} notes of Windows checked, no known problem"],
                "No crash, part error or drive error in the last 7 days.",
                "No change needed.", "eventvwr.msc"))
        return out

    # ---- drivers
    @classmethod
    def drivers(cls, f, today=None):
        drv = f.get("gpu_drivers")
        if drv is None:
            return [cls.unknown("gpu_driver", "Drivers", "Graphics driver", f, "gpu_drivers")]
        out = []
        today = today or time.strftime("%Y-%m-%d")
        for d in drv:
            name = d["name"] or "Display adapter"
            ev = [f"{name}  version {d['ver'] or '?'}"
                  + (f"  dated {d['date']}" if d["date"] else "")]
            if "basic display" in name.lower() or "basic render" in name.lower():
                out.append(cls.issue(
                    "gpu_" + name.lower()[:12], "Drivers", "The graphics driver is not installed",
                    "warn", ev,
                    "Windows uses a simple driver instead, so games run very slowly.",
                    "Install the driver from the NVIDIA, AMD or Intel site, or from Windows Update.",
                    "devmgmt.msc"))
                continue
            age = cls._days(d["date"], today)
            if age is None:
                out.append(cls.issue(
                    "gpu_" + name.lower()[:12], "Drivers", f"Graphics driver: {name}",
                    "unknown", ev + ["Windows did not say how old the driver is"],
                    "So Lmonitor cannot tell if it is old.", "Look in the app or site of your graphics card's maker.", None))
                continue
            old = age > cls.DRIVER_OLD_DAYS
            ev.append(f"{age // 30} months old")
            out.append(cls.issue(
                "gpu_" + name.lower()[:12], "Drivers", f"Graphics driver: {name}",
                "notice" if old else "ok", ev,
                ("The driver is over a year old. New games may run better with a newer one. Lmonitor does not look online for it." if old else
                 "The driver is recent. Lmonitor does not look online for a newer one."),
                ("Look for a newer driver in the NVIDIA, AMD or Intel app or on their site." if old else "No change needed."), None))
        return out

    @staticmethod
    def _days(date, today):
        try:
            a = time.mktime(time.strptime(date, "%Y-%m-%d"))
            b = time.mktime(time.strptime(today, "%Y-%m-%d"))
            return int((b - a) // 86400)
        except (ValueError, TypeError):
            return None

    @classmethod
    def devices(cls, f):
        dev = f.get("devices")
        if dev is None:
            return [cls.unknown("devices", "Drivers", "Devices with problems", f, "devices")]
        if not dev:
            return [cls.issue("devices", "Drivers", "Devices with problems", "ok",
                              ["Windows sees no device with a problem"],
                              "All devices work without an error.",
                              "No change needed.", "devmgmt.msc")]
        ev = [f"{d['name']}  (code {d['code']})" for d in dev[:5]]
        if len(dev) > 5:
            ev.append(f"+{len(dev) - 5} more")
        return [cls.issue(
            "devices", "Drivers", "Devices with problems", "notice", ev,
            "Windows says these devices do not work properly. Usually a driver is missing. Some are harmless.",
            "Open Device Manager, double-click the device and read the message. Then install its driver again.", "devmgmt.msc")]

    # ---- memory and page file
    @classmethod
    def memory(cls, f):
        m = f.get("memory")
        if m is None:
            return [cls.unknown("memory", "Memory", "RAM and its reserve on the drive", f, "memory")]
        out = []
        ram, sw = m["ram_gb"], m["swap_gb"]
        out.append(cls.issue(
            "ram_size", "Memory", "Installed RAM",
            "notice" if ram < 8 else "ok", [f"{ram:.1f} GB RAM"],
            ("Many new games want 16 GB. With under 8 GB they pause or do not start." if ram < 8 else "Enough for most games today. 16 GB or more is comfortable."),
            "Adding RAM is the fix. Also check that both RAM slots are used." if ram < 8
            else "No change needed."))
        out.append(cls.issue(
            "pagefile", "Memory", "RAM reserve on the drive (page file)",
            "notice" if sw <= 0 else "ok",
            [f"RAM reserve on the drive: {sw:.1f} GB" if sw > 0 else "The RAM reserve on the drive is off"],
            ("Without it, some games close when RAM runs out." if sw <= 0 else "It is on."),
            "Switch on \"Automatically manage paging file size\" in Windows' performance options." if sw <= 0 else "No change needed.",
            "SystemPropertiesPerformance.exe" if sw <= 0 else None))
        return out

    # ---- services
    @classmethod
    def services(cls, f):
        s = f.get("services")
        if s is None:
            return [cls.unknown("services", "Services", "Some Windows services", f, "services")]
        out = []
        au = s.get("Audiosrv")
        if au and au["status"] != "Running":
            out.append(cls.issue(
                "audiosrv", "Services", "Windows' sound service is not running", "warn",
                [f"Audiosrv: {au['status']} (start type {au['start']})"],
                "Without it there is no sound.", "Open Services and start \"Windows Audio\".",
                "services.msc"))
        lines = [f"{n}: {v['status']}, start type {v['start']}"
                 for n, v in sorted(s.items()) if n != "Audiosrv"]
        out.append(cls.issue(
            "services", "Services", "Some Windows services (just so you know)", "info",
            lines or ["None of these services was found"],
            "These parts of Windows work in the background. Switching them off rarely helps and can break things.",
            "Leave them as they are.",
            "services.msc"))
        return out

    # ---- gaming related settings
    @classmethod
    def settings(cls, f):
        s = f.get("settings")
        if s is None:
            return [cls.unknown("settings", "Settings", "Windows' game settings", f, "settings")]
        names = {1: "on", 0: "off", 2: "on"}
        ev = []
        gm = s.get("game_mode")
        ev.append("Game Mode: " + ("not set (Windows decides)" if gm is None
                                   else names.get(gm, str(gm))))
        hags = s.get("hags")
        ev.append("Hardware-accelerated GPU scheduling: " + (
            "not set / not supported" if hags is None else
            {2: "on", 1: "off"}.get(hags, str(hags))))
        cap = s.get("capture")
        ev.append("Background game recording: " + ("not set" if cap is None
                                                    else names.get(cap, str(cap))))
        fs = s.get("fast_startup")
        ev.append("Fast Startup: " + ("not set" if fs is None else names.get(fs, str(fs))))
        issues = []
        if gm == 0:
            issues.append("Game Mode is off")
        if cap == 1:
            issues.append("Windows is recording your games in the background")
        return [cls.issue(
            "win_settings", "Settings", "Windows' game settings",
            "notice" if issues else "info", ev + (["Noticed: " + ", ".join(issues)]
                                                  if issues else []),
            "Game Mode gives your game priority. Background recording films all the time and can cost some speed.",
            "Switch Game Mode on in Windows Settings > Gaming. Switch background recording off if you do not use it.", "ms-settings:gaming-gamemode")]

    # ---- one scan = facts + issues
    @classmethod
    def summary(cls, issues):
        c = {k: 0 for k in cls.ORDER}
        for i in issues:
            c[i["sev"]] += 1
        return c


class DiagRunner:
    """Runs one scan in a worker thread; the window polls .status / .version."""

    def __init__(self, store, collector=DiagCollector):
        self.store, self.collector = store, collector
        self.issues, self.summary, self.when = [], None, None
        self.running, self.progress = False, ""
        self.version = 0
        last = store.load()
        if last:
            self.issues, self.when = last[-1]["issues"], last[-1]["t"]
            self.summary = DiagAnalyzer.summary(self.issues)

    def start(self):
        if self.running:
            return False
        self.running, self.progress = True, "Starting"
        threading.Thread(target=self._run, daemon=True).start()
        return True


    def _run(self):
        try:
            facts = self.collector.collect(self._progress)
            issues = DiagAnalyzer.analyze(facts)
            self.issues, self.when = issues, time.time()
            self.summary = DiagAnalyzer.summary(issues)
            self.store.add({"t": self.when, "issues": issues,
                            "counts": self.summary})
        except Exception:
            Logger.error("diagnostics scan")
        finally:
            self.running, self.progress = False, ""
            self.version += 1

    def _progress(self, i, n, name):
        self.progress = f"Checking… {i + 1} of {n}"


# =============================================================== Safe Optimizer


class Missing:
    """Why a reading shows "--", and the fix when there is one (1.41.0).

    The cause comes only from what Lmonitor knows for sure (facts gathered by the backend):
    administrator rights, the PawnIO driver's service, the sensor library, the anti-cheat safe
    mode, PresentMon. When none of them explains it, the answer is that this hardware does not
    report the reading - never a guess. Kinds: "cpu" (temperature / power / clock through the
    sensor library), "fan", "gpu", "fps". -> {"cause", "text", "fix"} ("fix" = "" when none).

    Fixes the window offers: "admin" (start again as administrator), "pawnio" (the official
    PawnIO page in the browser), "presentmon" (start the frame counter again)."""
    PAWNIO_URL = "https://github.com/namazso/PawnIO.Setup/releases"
    TEXTS = {
        "reading": "Lmonitor has just started and is still reading. Wait a few seconds.",
        "safe": "Paused while a game with anti-cheat is open. It comes back when you close the game.",
        "admin": "Windows only gives this number to a program opened as administrator.",
        "pawnio": "A small helper (PawnIO) is not installed. Lmonitor needs it to read the processor's temperature.",
        "library": "The part that reads the temperatures did not start. Opening Lmonitor again usually fixes it.",
        "stopped": "The sensor does not answer right now. The number comes back by itself.",
        "unsupported": "This PC does not give this number. There is nothing to fix.",
        "presentmon_file": "The part that counts FPS (PresentMon) is missing. Install Lmonitor again to put it back.",
        "presentmon": "The part that counts FPS (PresentMon) is not running.",
        "nogame": "No game is open. FPS shows as soon as you play.",
    }
    FIXES = {"admin": "admin", "pawnio": "pawnio", "presentmon": "presentmon"}
    _pawn = (None, 0.0)

    @classmethod
    def pawnio_installed(cls, now=None):
        """True / False from the driver's own service key (readable without admin), None when it
        cannot be read. Read again after 10 s (it can be installed while Lmonitor runs)."""
        now = time.monotonic() if now is None else now
        val, t = cls._pawn
        if t and now - t < 10:
            return val
        try:
            import winreg
            try:
                winreg.CloseKey(winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Services\PawnIO"))
                val = True
            except FileNotFoundError:
                val = False
        except Exception:
            val = None
        cls._pawn = (val, now)
        return val

    @classmethod
    def why(cls, kind, f):
        """f: admin, driver (True / False / None), lib (the sensor library loaded), loading, stale,
        safe (the safe mode is on now), gpu_vendor, fps_alive, fps_file (PresentMon.exe exists),
        game (a program draws frames in front)."""
        cause = cls.cause(kind, f)
        return {"cause": cause, "text": cls.TEXTS[cause], "fix": cls.FIXES.get(cause, "")}

    @staticmethod
    def state(kind, why, reads):
        """ok / wait (still starting) / missing (1.41.1). The frame counter is fine when only a game is missing."""
        cause = why.get("cause")
        if reads or (kind == "fps" and cause in ("nogame", "unsupported")):
            return "ok"
        return "wait" if cause == "reading" else "missing"

    @staticmethod
    def cause(kind, f):
        if kind in ("cpu", "fan"):
            if f.get("loading"):
                return "reading"
            if kind == "cpu" and f.get("safe"):
                return "safe"
            if not f.get("admin"):
                return "admin"
            if f.get("driver") is False:
                return "pawnio"
            if not f.get("lib"):
                return "library"
            if f.get("stale"):
                return "stopped"
            return "unsupported"
        if kind == "gpu":
            if f.get("stale"):
                return "stopped"
            if f.get("gpu_vendor") != "nvidia" and not f.get("admin"):   # NVIDIA reads through its own driver
                return "admin"
            return "unsupported"
        if kind == "fps":
            if not f.get("admin"):
                return "admin"
            if f.get("fps_file") is False:
                return "presentmon_file"
            if not f.get("fps_alive"):
                return "presentmon"
            if not f.get("game"):
                return "nogame"
            return "unsupported"
        return "unsupported"
