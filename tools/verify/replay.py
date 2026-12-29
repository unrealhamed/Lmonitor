"""A made-up PC for the tests: Lmonitor's own readers run as always, but what they ask (NVML, the sensor library, the ASUS driver, Windows' counters) is answered from here.
So the same readings come back in the same second of every run, and parts that nobody here owns (AMD, Intel graphics, a desktop with many fans) go through the real code.
SYNTHETIC: every PC except "mine" is invented; "mine" plays back readings Lmonitor recorded in a real game (sessions.db)."""
import ctypes
import json
import os
import sys
import time
from types import SimpleNamespace as NS

GB = 1024 ** 3
_mono = time.monotonic
_real = time.time


class Clock:
    """time.time() starts at a fixed moment (the steady clock stays real); hold(t): from now on it stands still at t."""
    base = held = None

    @classmethod
    def hold(cls, t):
        cls.held = t

    @classmethod
    def freeze(cls, base):
        cls.base, t0, loc, gm, st = base, _mono(), time.localtime, time.gmtime, time.strftime
        time.time = lambda: base + _mono() - t0 if cls.held is None else cls.held
        time.localtime = lambda t=None: loc(time.time() if t is None else t)
        time.gmtime = lambda t=None: gm(time.time() if t is None else t)
        time.strftime = lambda f, t=None: st(f, time.localtime() if t is None else t)


def pc(**k):
    """What a PC is made of. trace: [{reading: value}], one row a second, the last one stays. A missing reading = that sensor does not exist."""
    d = dict(cpu="12th Gen Intel(R) Core(TM) i7-12700H", cores=14, threads=20, gpu="NVIDIA GeForce RTX 4070 Laptop GPU", kind="nvidia", ram=16, laptop=True, asus=True, fans=("CPU", "GPU"),
             board=[], disks=[dict(id="0", name="WD PC SN735 SDBPNHH-1T00", size=1000 * 10 ** 9, bus="NVMe", media="SSD", letters=["C"], free=.21)], maker="ASUSTeK COMPUTER INC.", model="ROG Strix SCAR 15 G533ZW", gpu_fans=0, throttle=0)
    d.update(k)
    return d


CALM = dict(c_use=9.0, c_temp=52.0, c_pow=14.0, c_clk=2400.0, g_use=4, g_temp=43, g_hot=48.0, g_pow=9.0, g_clk=315, vram=1.1, vram_total=8.0, ram=46.0, fan1=2100, fan2=2300, down=240_000.0, up=36_000.0)
BUSY = dict(c_use=41.0, c_temp=83.0, c_pow=58.0, c_clk=3570.0, g_use=88, g_temp=71, g_hot=80.0, g_pow=112.0, g_clk=2310, vram=6.4, vram_total=8.0, ram=71.0, fan1=4300, fan2=4600, down=1_100_000.0, up=90_000.0)
row = lambda b, **k: {q: v for q, v in dict(b, **k).items() if v is not None}
DESK = dict(laptop=False, asus=False, maker="Micro-Star International Co., Ltd.", model="MS-7E26", board=["CPU Fan", "Pump Fan", "Chassis Fan #1", "Chassis Fan #2"], ram=32, gpu_fans=2)
PCS = {
    "laptop": pc(trace=[CALM]),
    "laptop_game": pc(trace=[BUSY]),
    "amd": pc(cpu="AMD Ryzen 7 7800X3D 8-Core Processor", cores=8, threads=16, gpu="AMD Radeon RX 7800 XT", kind="amd", **DESK, trace=[row(BUSY, vram=9.2, vram_total=16.0, g_pow=251.0, g_clk=2430)]),
    "intel_arc": pc(cpu="Intel(R) Core(TM) Ultra 7 265K", cores=20, threads=20, gpu="Intel(R) Arc(TM) B580 Graphics", kind="intel", **DESK, trace=[row(BUSY, vram=7.0, vram_total=12.0, g_hot=None)]),
    "desktop_nvidia": pc(cpu="AMD Ryzen 5 5600X 6-Core Processor", cores=6, threads=12, gpu="NVIDIA GeForce RTX 4070 SUPER", **DESK, trace=[row(BUSY, vram_total=12.0)]),
    "no_gpu": pc(gpu="", kind="none", trace=[{k: v for k, v in CALM.items() if not k.startswith(("g_", "vram"))}]),
    "no_sensors": pc(asus=False, fans=(), trace=[{k: v for k, v in CALM.items() if k in ("c_use", "ram", "down", "up", "g_use")}]),
    "fan_zero": pc(trace=[row(CALM, fan1=0, fan2=0)]),
    "very_hot": pc(throttle=0x20, trace=[row(BUSY, c_temp=101.0, g_temp=92, g_hot=109.0, c_clk=1900.0, g_clk=900, fan1=6200, fan2=6400)]),
    "gpu_lost": pc(trace=[BUSY] * 20 + [row(BUSY, g_use=None, g_temp=None, g_hot=None, g_pow=None, g_clk=None, vram=None)] * 20 + [BUSY]),           # the card's driver stops answering and comes back
    "cpu_lost": pc(trace=[BUSY] * 20 + [row(BUSY, c_temp=None, c_pow=None, c_clk=None)]),
}


def mine(path):
    """Readings of a real game on this PC (record() wrote them), one row a second."""
    with open(path, encoding="utf-8") as f:
        return pc(trace=json.load(f))


def record(db, path):
    """The longest God of War session of sessions.db (or the longest one) as such a file."""
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from lmonitor.engine import SessionStore
    st = SessionStore(db)
    rows = sorted(st.list(), key=lambda x: (x["game"].lower() == "gowr.exe", x["duration"]))
    c = st.samples(rows[-1]["id"])
    keys = [k for k in ("c_use", "c_temp", "c_pow", "c_clk", "g_use", "g_temp", "g_hot", "g_pow", "g_clk", "vram", "vram_total", "ram") if k in c]
    out = []
    for i in range(0, min(len(c["t"]), 3600)):
        r = {k: c[k][i] for k in keys if c[k][i] is not None}
        r.update(fan1=100 * round(20 + (r.get("c_temp", 50) - 40) * .6), fan2=100 * round(22 + (r.get("g_temp", 45) - 40) * .8), down=2e5, up=3e4)      # (sessions keep no fan speeds)
        out += [r, r]                                      # a reading every 2 s
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f)
    return len(out)


class Fake:
    """now() = the row of this second. stand: seconds to stay at (pictures: every reading the same)."""
    def __init__(self, d, stand=None):
        self.d, self.t0, self.stand = d, None, stand

    def now(self):
        if self.t0 is None:
            self.t0 = _mono()
        i = self.stand if self.stand is not None else int(_mono() - self.t0)
        return self.d["trace"][min(i, len(self.d["trace"]) - 1)]

    # ---- the sensor library (LibreHardwareMonitor)
    def library(self):
        f, d = self, self.d
        T = lambda s: NS(ToString=lambda: s)

        class Sensor:
            def __init__(s, kind, name, key=None, k=1):
                s.SensorType, s.Name, s.key, s.k = T(kind), name, key, k

            @property
            def Value(s):
                v = f.now().get(s.key)
                return None if v is None else v * s.k

        def hw(kind, name, sensors, sub=()):
            return NS(HardwareType=T(kind), Name=name, Sensors=sensors, SubHardware=list(sub), Update=lambda: None)
        has = lambda *keys: any(k in r for r in d["trace"] for k in keys)
        cpu = [Sensor("Load", "CPU Total", "c_use")] + ([Sensor("Temperature", "Core (Tctl/Tdie)" if "AMD" in d["cpu"] else "CPU Package", "c_temp")] if has("c_temp") else []) \
            + ([Sensor("Power", "Package" if "AMD" in d["cpu"] else "CPU Package", "c_pow")] if has("c_pow") else []) + ([Sensor("Clock", "CPU Core #%d" % (i + 1), "c_clk") for i in range(4)] if has("c_clk") else [])
        out = [hw("Cpu", d["cpu"], cpu)]
        if d["gpu"]:
            g = [Sensor("Load", "GPU Core", "g_use"), Sensor("Load", "GPU Memory", "ram"), Sensor("Temperature", "GPU Core", "g_temp"), Sensor("Power", "GPU Package", "g_pow"), Sensor("Clock", "GPU Core", "g_clk"),
                 Sensor("Clock", "GPU Memory", "g_clk"), Sensor("SmallData", "GPU Memory Used", "vram", 1024), Sensor("SmallData", "GPU Memory Total", "vram_total", 1024)] + ([Sensor("Temperature", "GPU Hot Spot", "g_hot")] if has("g_hot") else [])
            g += [Sensor("Fan", "GPU Fan %d" % (i + 1), "fan%d" % (i + 1)) for i in range(d["gpu_fans"])]
            out.append(hw({"nvidia": "GpuNvidia", "amd": "GpuAmd", "intel": "GpuIntel"}[d["kind"]], d["gpu"], g))
        if d["board"]:
            out.append(hw("Motherboard", "MSI B650", [], [hw("SuperIO", "Nuvoton NCT6799D", [Sensor("Fan", n, "fan%d" % (1 + i % 2)) for i, n in enumerate(d["board"])])]))
        return NS(Hardware=out, Close=lambda: None, IsGpuEnabled=True, IsCpuEnabled=True)

    # ---- NVIDIA's own library
    def nvml(self):
        f, m = self, type(sys)("pynvml")

        class NVMLError_LibraryNotFound(Exception):
            pass

        def need():
            if f.d["kind"] != "nvidia":
                raise NVMLError_LibraryNotFound("NVML Shared Library Not Found")

        def ask(key, make):
            def q(*a):
                v = f.now().get(key)
                if v is None:
                    raise RuntimeError("GPU is lost")
                return make(v)
            q.__name__ = "nvml_" + key
            return q
        m.NVML_TEMPERATURE_GPU = m.NVML_CLOCK_GRAPHICS = 0
        m.nvmlInit, m.nvmlShutdown = need, lambda: None
        m.nvmlDeviceGetHandleByIndex = lambda i: 1
        m.nvmlDeviceGetName = lambda h: f.d["gpu"]
        m.nvmlDeviceGetUtilizationRates = ask("g_use", lambda v: NS(gpu=int(v)))
        m.nvmlDeviceGetTemperature = ask("g_temp", int)
        m.nvmlDeviceGetPowerUsage = ask("g_pow", lambda v: v * 1000)
        m.nvmlDeviceGetClockInfo = ask("g_clk", int)
        m.nvmlDeviceGetMemoryInfo = ask("vram", lambda v: NS(used=v * GB, total=f.now().get("vram_total", 8) * GB))
        m.nvmlDeviceGetNumFans = lambda h: f.d["gpu_fans"]
        m.nvmlDeviceGetFanSpeed = lambda h: 40
        m.nvmlDeviceGetCurrentClocksEventReasons = lambda h: f.d["throttle"]
        m.nvmlFanSpeedInfo_v1, m.c_nvmlFanSpeedInfo_t = 1, type("Info", (ctypes.Structure,), {"_fields_": [("version", ctypes.c_uint), ("fan", ctypes.c_uint), ("speed", ctypes.c_uint)]})

        def rpm(handle, ref):
            ref._obj.speed = int(f.now().get("fan%d" % (ref._obj.fan + 1), 0))
            return 0
        m._nvmlGetFunctionPointer = lambda n: rpm
        m.nvmlSystemGetDriverVersion = lambda: "617.42"
        return m

    def install(self, base=None):
        """Before lmonitor is imported. base: the frozen clock."""
        f, d = self, self.d
        if base:
            Clock.freeze(base)
        sys.modules["pynvml"] = self.nvml()
        import psutil
        ram = lambda: NS(total=d["ram"] * GB, percent=f.now()["ram"], used=int(d["ram"] * GB * f.now()["ram"] / 100), available=int(d["ram"] * GB * (1 - f.now()["ram"] / 100)), free=1 * GB)
        psutil.virtual_memory, psutil.swap_memory = ram, lambda: NS(total=8 * GB, used=int(1.6 * GB), free=int(6.4 * GB), percent=20.0)
        psutil.sensors_battery = lambda: NS(percent=80, power_plugged=True, secsleft=-2) if d["laptop"] else None
        psutil.cpu_freq = lambda *a, **k: None
        import lmonitor.engine as E
        from lmonitor.engine import sensors, network, telemetry, winapi, appinfo
        from lmonitor.hardware import hardware_layout as hl, nvhot
        H = winapi.LibreHardwareHost

        def opened(h):
            h.computer = f.library()
            for hw in h.computer.Hardware:
                k = hw.HardwareType.ToString()
                if k == "Cpu":
                    h._map_cpu(hw)
                elif k.startswith("Gpu"):
                    h.gpu_hw, h.gpu_type = hw, k
            if h.gpu_hw is not None:
                h._map_gpu(h.gpu_hw)
        H._open, H.SYNC = opened, True
        nvhot.hot_spot = lambda: f.now().get("g_hot") if d["kind"] == "nvidia" else None
        telemetry.CpuLoad.read = lambda s: float(f.now()["c_use"])
        sensors.AsusFans.available = classmethod(lambda c: d["asus"])
        sensors.AsusFans.read = classmethod(lambda c: [(n, int(f.now().get("fan%d" % (i + 1), 0))) for i, n in enumerate(d["fans"])] if d["asus"] else [])
        sensors.DriveTemps.read = classmethod(lambda c, numbers, max_age=5.0: {x["id"]: (38.0, 70, 80) for x in d["disks"]})
        t0 = _mono()

        def table():
            r, t = f.now(), _mono() - t0
            return {"Wi-Fi": network.IfInfo("Wi-Fi", int(5 * GB + r["down"] * t), int(GB + r["up"] * t), True, 866, True, "Wi-Fi")}
        E._patch("interface_table", table)
        psutil.disk_io_counters = lambda perdisk=False: {}  if perdisk else None
        network.NetworkReader.total = lambda s: (f.now()["down"], f.now()["up"])
        rows = [{"mount": x["letters"][0] + ":\\", "fs": "NTFS", "label": "Windows" if not i else "Data", "total": x["size"], "used": int(x["size"] * (1 - x["free"])), "free": int(x["size"] * x["free"]), "pct": round(100 * (1 - x["free"]), 1)}
                for i, x in enumerate(d["disks"])]

        def drives(s):
            s._rows, s._t = rows, time.time()
            return rows
        network.StorageReader.read = drives

        def collect(s):
            s.windows, s.cpu_registry, s.nvidia_driver = "Windows 11 Pro 25H2 (build 26200.1)", d["cpu"], "617.42" if d["kind"] == "nvidia" else ""
            s.gpu_adapters = [{"name": d["gpu"], "pnp": "PCI\\VEN_%s&DEV_2820" % {"nvidia": "10DE", "amd": "1002", "intel": "8086"}[d["kind"]]}] if d["gpu"] else []
            s.gpu_drivers = [(d["gpu"], "32.0.16.1742")] if d["gpu"] else []
            s.disks = [dict(x, health="Healthy", state="OK", wear=6, spindle=0, pnp="") for x in d["disks"]]
            s.letter_disk = {x["letters"][0]: x["id"] for x in d["disks"]}
            s.battery_wmi = (90000.0, 66000.0) if d["laptop"] else None
            s.ready = True
        appinfo.SystemInfo._collect = collect

        def inventory(timeout=25):
            return {"ok": True, "native": {"chassis": [10 if d["laptop"] else 3], "role": 2 if d["laptop"] else 1, "lid": d["laptop"], "ups": False}, "cpu": [{"Name": d["cpu"], "NumberOfCores": d["cores"], "NumberOfLogicalProcessors": d["threads"]}],
                    "sys": [{"Manufacturer": d["maker"], "Model": d["model"], "SystemFamily": "", "PCSystemType": 2 if d["laptop"] else 1}], "board": [{"Manufacturer": d["maker"], "Product": d["model"]}],
                    "chassis": [10 if d["laptop"] else 3], "cycles": [210] if d["laptop"] else [], "prod": [], "acpifans": 0,
                    "ram": [{"Capacity": d["ram"] // 2 * GB, "DeviceLocator": "DIMM %d" % i, "ConfiguredClockSpeed": 4800, "FormFactor": 12 if d["laptop"] else 8, "SMBIOSMemoryType": 34, "Manufacturer": "Samsung", "PartNumber": "M425R1GB4BB0"} for i in (0, 1)], "slots": 2}
        hl.inventory = inventory
        try:
            from lmonitor.qt import gpu_pick
            gpu_pick.adapter_memory = lambda: {d["gpu"]: int(f.now().get("vram_total", 0) * 1024)}
        except Exception:
            pass
        return E
