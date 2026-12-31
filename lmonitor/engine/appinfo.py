"""Lmonitor engine - What's new, the app's version and links, value formatting, system info (drives, drivers, battery).

Part of lmonitor.engine (split from engine.py in 1.40.4, nothing changed in behaviour).
No window code lives here."""
import json
import os
import threading
import time

import psutil
try:
    import pynvml
except Exception:
    pynvml = None
from lmonitor.engine.base import Logger, Paths, powershell


class WhatsNew:
    """What each version added, shown once after an update (lmonitor/qt/qml/components/Tour.qml): a card with the titles,
    and a short walk to the new parts. The texts and the places are in lmonitor/data/whatsnew.json, the guided tour of a new
    install in lmonitor/data/tour.json. A version without a block there shows nothing."""
    DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")

    @classmethod
    def _read(cls, name, key):
        try:
            with open(os.path.join(cls.DATA, name), encoding="utf-8") as f:
                return json.load(f)[key]
        except Exception:
            Logger.error("tour texts")
            return []

    @classmethod
    def versions(cls):
        return cls._read("whatsnew.json", "versions")

    @classmethod
    def tour(cls):
        return cls._read("tour.json", "steps")

    @staticmethod
    def parse(v):
        try:
            return tuple(int(x) for x in str(v).split("."))
        except ValueError:
            return ()

    @classmethod
    def pending(cls, seen, current):
        """What to show: {version, items} of every version newer than `seen` up to `current` (newest first), or None."""
        s, c = cls.parse(seen or "0"), cls.parse(current)
        got = [e for e in cls.versions() if s < cls.parse(e["version"]) <= c]
        items = [x for e in got for x in e["items"]]
        return {"version": got[0]["version"], "items": items} if items else None

    @classmethod
    def latest(cls, current):
        """The newest version that has something to show (About > What's new)."""
        return next(({"version": e["version"], "items": e["items"]} for e in cls.versions()
                     if cls.parse(e["version"]) <= cls.parse(current)), {})


# =============================================================== App info
class AppInfo:
    """Name / version shown in the Hardware > System tab."""
    NAME = "Lmonitor"
    VERSION = "1.47.0"
    PUBLISHER = ""      # put your name or company here (empty = "Not set")
    SITE = "https://unrealhamed.github.io/Lmonitor/"


# =============================================================== formatting
def fmt_value(v, spec=".0f", unit="", na="n/a"):
    """A number as text, or "n/a" when the sensor gave nothing."""
    return na if v is None else format(v, spec) + unit


def fmt_size(n):
    """Bytes -> '476.9 GB'."""
    for unit, div in (("TB", 1024 ** 4), ("GB", 1024 ** 3), ("MB", 1024 ** 2)):
        if n >= div:
            return f"{n / div:.1f} {unit}"
    return f"{n / 1024:.0f} KB"


def fmt_rate(bps):
    """Bytes per second -> '1.2 MB/s'."""
    if bps is None:
        return "n/a"
    for unit, div in (("MB/s", 1024 ** 2), ("KB/s", 1024)):
        if bps >= div:
            return f"{bps / div:.1f} {unit}"
    return f"{bps:.0f} B/s"


def fmt_net(bps, unit="bytes"):
    """Short speed for the overlay: '1.2MB/s' or '9.6Mbps' ('--' = no data)."""
    if bps is None:
        return "--"
    if unit == "bits":
        bits = bps * 8
        if bits >= 1e6:
            return f"{bits / 1e6:.1f}Mbps"
        return f"{bits / 1e3:.0f}Kbps"
    if bps >= 1024 ** 2:
        return f"{bps / 1024 ** 2:.1f}MB/s"
    return f"{bps / 1024:.0f}KB/s"


# =============================================================== SystemInfo
class SystemInfo:
    """Facts that do not change while the app runs.

    Collected once in a background thread (PowerShell can take a second or
    two), so the window never waits for it.
    """

    def __init__(self, host, gpu):
        self.host, self.gpu = host, gpu
        self.ready = False
        self.windows = ""           # "Windows 11 Pro 23H2 (build 22631.3007)"
        self.cpu_registry = ""      # CPU name from the registry
        self.gpu_drivers = []       # [(name, driver version)]
        self.gpu_adapters = []      # [{name, pnp}] every display adapter (hw_ident.pick_gpu)
        self.battery_wmi = None     # (design mWh, full-charge mWh)
        self.nvidia_driver = ""
        self.disks = []             # physical drives (Windows storage API)
        self.letter_disk = {}       # "C" -> disk number
        self.started = False

    def start(self):
        """Begin collecting (once, in the background)."""
        if not self.started:
            self.started = True
            threading.Thread(target=self._collect, daemon=True).start()

    @staticmethod
    def _powershell(script, timeout=12, strict=False):
        return powershell(script, timeout, strict=strict)

    @classmethod
    def _json_t(cls, script, timeout):
        out = cls._powershell(script, timeout, True)
        if not out:
            return []
        data = json.loads(out)
        return data if isinstance(data, list) else [data]

    @staticmethod
    def disk_kind(d):
        """'NVMe SSD' / 'SSD' / 'HDD' / 'eMMC' / 'USB' / '' (empty = Windows does not say)."""
        from lmonitor.hardware.hw_ident import drive_kind
        k = drive_kind(d.get("bus"), d.get("media"), d.get("name", ""), d.get("pnp", ""), d.get("spindle"), d.get("form") or "")
        return {"nvme": "NVMe SSD", "sata_ssd": "SSD", "sata_m2": "SSD", "hdd": "HDD", "emmc": "eMMC", "usb": "USB"}.get(k, "SSD" if d.get("media") == "SSD" else "")

    def disk_for(self, mount):
        """The physical drive behind a mount point such as 'C:\\' (or None)."""
        num = self.letter_disk.get(mount[:1].upper())
        for d in self.disks:
            if num is not None and d["id"] == num:
                return d
        return None

    def _collect(self):
        try:
            self._windows()
        except Exception:
            Logger.error("system info: windows")
        try:
            if pynvml is not None and self.gpu.available:
                v = pynvml.nvmlSystemGetDriverVersion()
                self.nvidia_driver = v.decode() if isinstance(v, bytes) else str(v)
        except Exception:
            pass
        # 1.40.4: the drives straight from the storage drivers (milliseconds, no WMI / PowerShell).
        # Before, Get-PhysicalDisk alone gave them: on slower PCs it did not answer within its 12 s
        # and no drive was shown anywhere. Get-PhysicalDisk now only adds the health afterwards.
        try:
            from lmonitor.hardware import disks_native
            self.disks, self.letter_disk = disks_native.read()
        except Exception:
            Logger.error("system info: drives (native)")
        # 1.40.4: one PowerShell for the rest (graphics drivers, drive paths, battery capacity)
        # instead of six one after another - each one starts PowerShell again (seconds on older PCs)
        try:
            o = self._kept("inventory", self.KEEP)
            out = None if o else self._powershell(
                "$o=@{};"
                "$o.video=@(Get-CimInstance Win32_VideoController -EA SilentlyContinue | Select-Object Name,DriverVersion,PNPDeviceID);"
                "$o.dd=@(Get-CimInstance Win32_DiskDrive -EA SilentlyContinue | Select-Object Index,PNPDeviceID);"
                "$o.bdes=@((Get-CimInstance -Namespace root\\wmi -ClassName BatteryStaticData -EA SilentlyContinue).DesignedCapacity);"
                "$o.bful=@((Get-CimInstance -Namespace root\\wmi -ClassName BatteryFullChargedCapacity -EA SilentlyContinue).FullChargedCapacity);"
                # 1.41.1: many laptops answer the first question with "Generic failure" - Windows' own battery
                # report knows the design capacity there (needs no admin; the file is removed again)
                "if($o.bful[0] -and -not $o.bdes[0]){$f=Join-Path $env:TEMP 'lmonitor_battery.xml';"
                "powercfg /batteryreport /xml /output $f /duration 1 | Out-Null;"
                "if(Test-Path $f){[xml]$x=Get-Content $f;"
                "$b=@($x.BatteryReport.Batteries.Battery)[0];"
                "if($b){$o.bdes=@([double]$b.DesignCapacity);$o.bful=@([double]$b.FullChargeCapacity)};"
                "Remove-Item $f -Force -EA SilentlyContinue}};"
                "$o | ConvertTo-Json -Compress -Depth 3", 40)
            if out:
                o = json.loads(out)
                self._keep("inventory", o)
            self._apply_wmi(o or {})
        except Exception:
            Logger.error("system info: windows inventory")
        self.ready = True
        # the health Windows reports (and the drives themselves when the drivers did not answer):
        # after the window has what it needs, with time for the storage service to start
        try:
            time.sleep(0 if not self.disks or self._kept("health", self.KEEP_HEALTH) else 8)
            self._physical_disks()
        except Exception:
            Logger.error("system info: physical disks")

    # 1.45.0: the window opens and ends often, and each start asked PowerShell for the same facts (two starts of it, 1 s of processor time). They are kept
    # until Windows starts again, a drive or the graphics driver changes, or they are too old: the parts for a day, the drives' health for an hour.
    KEEP, KEEP_HEALTH, KEPT_FILE = 86400, 3600, "windows_facts.json"

    def _mark(self):
        return [round(psutil.boot_time() / 300), self.nvidia_driver, self.windows, [[str(d.get("id")), str(d.get("name")), d.get("size")] for d in self.disks]]

    def _kept(self, what, secs):
        try:
            with open(os.path.join(Paths.CFG_DIR, self.KEPT_FILE), encoding="utf-8") as f:
                d = json.load(f)[what]
            return d["facts"] if d["mark"] == self._mark() and 0 <= time.time() - d["t"] < secs else None
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def _keep(self, what, facts):
        p = os.path.join(Paths.CFG_DIR, self.KEPT_FILE)
        try:
            with open(p, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            d = {}
        try:
            d = dict(d if isinstance(d, dict) else {}, **{what: {"t": time.time(), "mark": self._mark(), "facts": facts}})
            with open(p + ".tmp", "w", encoding="utf-8") as f:
                json.dump(d, f)
            os.replace(p + ".tmp", p)
        except (OSError, TypeError):
            pass

    def _apply_wmi(self, o):
        def lst(x):
            return x if isinstance(x, list) else ([] if x is None else [x])
        for d in lst(o.get("video")):
            if isinstance(d, dict) and d.get("Name"):
                self.gpu_drivers.append((str(d["Name"]), str(d.get("DriverVersion") or "")))
                self.gpu_adapters.append({"name": str(d["Name"]), "pnp": str(d.get("PNPDeviceID") or "")})
        # the device path tells NVMe drives that sit behind Intel RST / VMD or an old vendor
        # driver (their bus then reads "RAID" / "SCSI"): ...\DISK&VEN_NVME&...
        pnp = {str(x.get("Index")): str(x.get("PNPDeviceID") or "") for x in lst(o.get("dd")) if isinstance(x, dict)}
        self._pnp = pnp
        for d in self.disks:
            d["pnp"] = pnp.get(d["id"], d.get("pnp", ""))
        des, ful = [x for x in lst(o.get("bdes")) if x], [x for x in lst(o.get("bful")) if x]
        if des and ful:
            self.battery_wmi = (float(des[0]), float(ful[0]))

    def _physical_disks(self):
        """Get-PhysicalDisk: health and state for the drives the drivers gave; when they gave none,
        the drives themselves (and their letters), as before 1.40.4."""
        rows, kept = [], self._kept("health", self.KEEP_HEALTH) if self.disks else None
        for d in kept or self._json_t(
                "Get-PhysicalDisk | Select-Object DeviceId,FriendlyName,"
                "@{n='Media';e={\"$($_.MediaType)\"}},"
                "@{n='Bus';e={\"$($_.BusType)\"}},"
                "@{n='Health';e={\"$($_.HealthStatus)\"}},"
                "@{n='State';e={\"$($_.OperationalStatus)\"}},"
                # 1.41.1: % worn as Windows reads it from the drive (needs admin; nothing when it says no)
                "@{n='Wear';e={try{($_ | Get-StorageReliabilityCounter -EA Stop).Wear}catch{$null}}},"
                "Size,SpindleSpeed,Model | "
                "ConvertTo-Json -Compress", 60):
            rows.append({
                "id": str(d.get("DeviceId")), "name": str(d.get("FriendlyName") or d.get("Model") or ""),
                "media": str(d.get("Media") or ""), "bus": str(d.get("Bus") or ""),
                "health": str(d.get("Health") or ""), "state": str(d.get("State") or ""),
                "size": d.get("Size"), "spindle": d.get("SpindleSpeed"), "wear": d.get("Wear"),
                "pnp": getattr(self, "_pnp", {}).get(str(d.get("DeviceId")), "")})
        if rows and not kept:
            self._keep("health", [{"DeviceId": r["id"], "FriendlyName": r["name"], "Media": r["media"], "Bus": r["bus"], "Health": r["health"], "State": r["state"],
                                   "Size": r["size"], "SpindleSpeed": r["spindle"], "Wear": r["wear"]} for r in rows])
        if not self.disks:
            self.disks = rows
            if not self.letter_disk:
                for p in self._json_t("Get-Partition | Where-Object DriveLetter | "
                                      "Select-Object DriveLetter,DiskNumber | ConvertTo-Json -Compress", 30):
                    self.letter_disk[str(p["DriveLetter"]).upper()] = str(p["DiskNumber"])
            return
        by_id = {r["id"]: r for r in rows}
        for d in self.disks:
            r = by_id.get(d["id"])
            if r:
                d["health"], d["state"], d["wear"] = r["health"], r["state"], r.get("wear")
                if not d.get("media") and r["media"] not in ("", "Unspecified", "0"):
                    d["media"] = r["media"]
                if d.get("spindle") is None:          # the drive's own answer (disks_native) stays
                    d["spindle"] = r["spindle"]

    def _windows(self):
        import platform
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\Microsoft\Windows NT\CurrentVersion")

            def get(name):
                try:
                    return str(winreg.QueryValueEx(key, name)[0])
                except OSError:
                    return ""
            name = get("ProductName")
            build, ubr = get("CurrentBuildNumber"), get("UBR")
            if build.isdigit() and int(build) >= 22000:  # 11 starts at 22000
                name = name.replace("Windows 10", "Windows 11")
            ver = get("DisplayVersion") or get("ReleaseId")
            self.windows = (f"{name} {ver} (build {build}"
                            f"{'.' + ubr if ubr else ''})").replace("  ", " ")
            try:
                cpu = winreg.OpenKey(
                    winreg.HKEY_LOCAL_MACHINE,
                    r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
                self.cpu_registry = str(
                    winreg.QueryValueEx(cpu, "ProcessorNameString")[0]).replace("(R)", "").replace("(TM)", "").strip()      # as the sensor library writes it: one name on every page
            except OSError:
                pass
        except ImportError:
            self.windows = platform.platform()


# =============================================================== Storage
