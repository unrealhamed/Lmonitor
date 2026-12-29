"""Lmonitor engine - Drive temperatures, ASUS fans, the battery and the sensor reader.

Part of lmonitor.engine (split from engine.py in 1.40.4, nothing changed in behaviour).
No window code lives here."""
import ctypes
import os
import struct
import threading
import time
from ctypes import wintypes
import psutil
from lmonitor.engine.base import Logger
from lmonitor.engine.winapi import hw_locked
from lmonitor.engine.readers import BackgroundReader


class DriveTemps:
    """Drive temperatures from Windows itself (no admin, no driver): IOCTL_STORAGE_QUERY_PROPERTY
    with StorageDeviceTemperatureProperty on PhysicalDriveN opened with no access rights.
    NVMe and most SATA SSDs answer; ~2 ms per drive. {disk number: (temp, warning, critical)}."""
    IOCTL = 0x2D1400
    PROP = 52                       # StorageDeviceTemperatureProperty
    _cache, _t = {}, 0.0

    @classmethod
    def read(cls, numbers, max_age=5.0):
        now = time.monotonic()
        if cls._t and now - cls._t < max_age:
            return cls._cache
        out = {}
        if os.name == "nt":
            import struct
            k = ctypes.WinDLL("kernel32", use_last_error=True)
            k.CreateFileW.restype = wintypes.HANDLE
            k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                                      wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
            k.DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD,
                                          wintypes.LPVOID, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID]
            k.CloseHandle.argtypes = [wintypes.HANDLE]
            for n in numbers:
                try:
                    h = k.CreateFileW(r"\\.\PhysicalDrive%d" % int(n), 0, 3, None, 3, 0, None)
                    if not h or h == wintypes.HANDLE(-1).value:
                        continue
                    try:
                        q = struct.pack("<II4x", cls.PROP, 0)
                        buf = ctypes.create_string_buffer(512)
                        got = wintypes.DWORD()
                        if k.DeviceIoControl(h, cls.IOCTL, q, len(q), buf, 512, ctypes.byref(got), None):
                            _v, _s, crit, warn, cnt = struct.unpack_from("<IIhhH", buf.raw, 0)
                            if cnt:
                                t = struct.unpack_from("<Hh", buf.raw, 24)[1]      # sensor 0: the drive's own
                                if -40 < t < 150:
                                    out[str(n)] = (float(t), warn if 0 < warn < 150 else None,
                                                   crit if 0 < crit < 150 else None)
                    finally:
                        k.CloseHandle(h)
                except Exception:
                    continue
        cls._cache, cls._t = out, now
        return out


class AsusFans:
    """Fan speeds of ASUS laptops, read the way Armoury Crate reads them: the ASUS ACPI driver
    (the ATKACPI device) answers a "device status" question (DSTS) per fan. Read only - nothing is set.
    The answer has bit 16 = the fan exists, the low bits = speed in hundreds of RPM (0 = stopped,
    common when the laptop is idle). Not an ASUS laptop / no driver: available() is False."""
    DSTS = 0x53545344
    IOCTL = 0x0022240C
    FANS = (("CPU", 0x00110013), ("GPU", 0x00110014), ("Middle", 0x00110031))
    _h = None
    _tried = False
    _lock = threading.RLock()           # asked from three threads: the second one waits for the answer of the first
    _present = None                     # the fans this laptop has (asked once)

    @classmethod
    def _open(cls):
        with cls._lock:
            return cls._open_once()

    @classmethod
    def _open_once(cls):
        if cls._tried:
            return cls._h
        cls._tried = True
        if os.name != "nt":
            return None
        try:
            from ctypes import wintypes
            k = ctypes.WinDLL("kernel32", use_last_error=True)
            k.CreateFileW.restype = wintypes.HANDLE
            k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                      wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
            k.DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                          ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
            h = k.CreateFileW("\\\\.\\ATKACPI", 0xC0000000, 3, None, 3, 0x80, None)
            if h is None or h in (0, -1, 0xFFFFFFFFFFFFFFFF, 0xFFFFFFFF):
                return None
            cls._k, cls._h = k, h
        except Exception:
            Logger.error("asus fans open")
            cls._h = None
        return cls._h

    @classmethod
    def _status(cls, dev):
        from ctypes import wintypes
        inb = struct.pack("<IIII", cls.DSTS, 8, dev, 0)
        out = ctypes.create_string_buffer(16)
        n = wintypes.DWORD()
        if not cls._k.DeviceIoControl(cls._h, cls.IOCTL, inb, len(inb), out, 16, ctypes.byref(n), None):
            return None
        return struct.unpack("<I", out.raw[:4])[0]

    @classmethod
    def available(cls):
        return cls._open() is not None and bool(cls.fans())

    @classmethod
    def fans(cls):
        """[(name, device id)] of the fans this laptop reports."""
        with cls._lock:
            if cls._present is None:
                found = []
                if cls._open() is not None:
                    for name, dev in cls.FANS:
                        try:
                            v = cls._status(dev)
                        except Exception:
                            v = None
                        if v is not None and v & 0x10000:
                            found.append((name, dev))
                cls._present = found
            return cls._present

    @classmethod
    def read(cls):
        """[(name, RPM)] now (0 = the fan stands still), or [] when not available."""
        out = []
        if cls._open() is None:
            return out
        for name, dev in cls.fans():
            try:
                v = cls._status(dev)
            except Exception:
                v = None
            if v is None or not v & 0x10000:
                continue
            speed = v & 0xFFFF
            if speed <= 200:                    # hundreds of RPM (more would not be a fan speed)
                out.append((name, speed * 100))
        return out


def battery_pct(b):
    """The charge in % of a psutil battery, or None: Windows says 255 when it does not know it
    (seen on old laptops, 1.40.1: shown as "255%")."""
    p = getattr(b, "percent", None)
    return p if isinstance(p, (int, float)) and 0 <= p <= 100 else None


class BatteryReader:
    @staticmethod
    def read():
        """psutil battery info, or None on PCs without a battery."""
        try:
            return psutil.sensors_battery()
        except Exception:
            return None


# =============================================================== Sensors
class SensorReader:
    """Fans, board / drive temperatures, voltages (LibreHardwareMonitor)."""
    TTL = 2.0
    UNITS = {"Temperature": " °C", "Fan": " RPM", "Voltage": " V",
             "Control": " %", "Level": " %", "Load": " %", "Power": " W",
             "Clock": " MHz", "Current": " A"}

    FAST = 1.0              # s between readings while a fan display (overlay, chart) is shown

    def __init__(self, host, gpu):
        self.host, self.gpu = host, gpu
        self._data = []
        self.t = 0.0                # time.time() of the newest list (fan charts place it there)
        self._bg = BackgroundReader(self._read, self.TTL, "board sensors")

    def read(self, fast=False):
        """[(hardware type, hardware name, sensor type, sensor name, value)].
        Read on a background thread every TTL seconds (FAST while fan speeds are on screen);
        this returns the newest list."""
        self._bg.poke(self.FAST if fast else None)
        return self._data

    def _gpu_by_library(self):
        """Read the graphics card through the sensor library too? Not for an NVIDIA card that NVML
        reads (1.29.0): updating it there cost ~50 ms every 2 s on the author's RTX 4070 Laptop,
        all the time, for nothing NVML does not give (its fan speeds come from NVML below)."""
        g = self.gpu
        return not (g is not None and getattr(g, "available", False) and not getattr(g, "_lhm", False))

    @hw_locked
    def _read(self):
        h = self.host
        hardware = list(h.extra_hw)
        if h.gpu_hw is not None and self._gpu_by_library():
            hardware.append(h.gpu_hw)
        out = []
        if not self._gpu_by_library():       # NVIDIA via NVML: its fans in the same list
            name = getattr(self.gpu, "name", "") or "NVIDIA GPU"
            rpms = getattr(self.gpu, "fan_rpms", ()) or ()
            for i, r in enumerate(rpms):
                out.append(("GpuNvidia", name, "Fan", "GPU Fan" + (" %d" % (i + 1) if len(rpms) > 1 else ""), float(r)))
        if not hardware and getattr(h, "loading", False):       # the library is not open (yet): the battery from Windows itself
            try:
                from lmonitor.hardware import battery_native
                out += battery_native.rows()
            except Exception:
                Logger.error("battery")
        for hw in hardware:
            try:
                hw.Update()
                kind, name = hw.HardwareType.ToString(), str(hw.Name)
                for x in hw.Sensors:
                    v = h.value(x)
                    if v is not None:
                        out.append((kind, name, x.SensorType.ToString(),
                                    str(x.Name), v))
            except Exception:
                Logger.error("sensor read")
        self._data = out
        self.t = time.time()
        return out


# =============================================================== Game sessions
