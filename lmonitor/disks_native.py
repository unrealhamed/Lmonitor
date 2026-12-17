"""The PC's drives straight from Windows' storage drivers (1.40.4).

Before, the drives came from PowerShell's Get-PhysicalDisk only. On slower or older PCs its first
answer (the storage module and its service starting) took longer than Lmonitor waited, and then no
drive was shown at all - not on the drawing, not on Hardware. These driver questions (the same ones
Windows' own tools ask) answer in a few milliseconds and need neither WMI nor PowerShell:
  - the bus (NVMe, SATA, RAID, USB ...) and the name    IOCTL_STORAGE_QUERY_PROPERTY (device)
  - spinning disk or not                                IOCTL_STORAGE_QUERY_PROPERTY (seek penalty)
  - the size                                            IOCTL_DISK_GET_DRIVE_GEOMETRY_EX
  - which drive a letter is on                          IOCTL_STORAGE_GET_DEVICE_NUMBER
Read-only: every handle is opened without read or write access to the disk's data.
"""
import ctypes
import os
import struct

IOCTL_STORAGE_QUERY_PROPERTY = 0x002D1400
IOCTL_DISK_GET_DRIVE_GEOMETRY_EX = 0x000700A0
IOCTL_STORAGE_GET_DEVICE_NUMBER = 0x002D1080
STORAGE_DEVICE_PROPERTY = 0
STORAGE_SEEK_PENALTY_PROPERTY = 7
FILE_SHARE_RW = 0x1 | 0x2
OPEN_EXISTING = 3
DRIVE_FIXED = 3
MAX_DISKS = 32

# STORAGE_BUS_TYPE (the same numbers as Get-PhysicalDisk's BusType)
BUS = {0: "Unknown", 1: "SCSI", 2: "ATAPI", 3: "ATA", 4: "1394", 5: "SSA", 6: "Fibre Channel", 7: "USB",
       8: "RAID", 9: "iSCSI", 10: "SAS", 11: "SATA", 12: "SD", 13: "MMC", 14: "Virtual",
       15: "File Backed Virtual", 16: "Storage Spaces", 17: "NVMe", 18: "SCM", 19: "UFS"}


def _api():
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.restype = ctypes.c_void_p
    k.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
                              ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p]
    k.DeviceIoControl.restype = ctypes.c_int
    k.DeviceIoControl.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32,
                                  ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p]
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    k.GetDriveTypeW.argtypes = [ctypes.c_wchar_p]
    return k


def _open(k, path):
    h = k.CreateFileW(path, 0, FILE_SHARE_RW, None, OPEN_EXISTING, 0, None)
    return None if h in (None, ctypes.c_void_p(-1).value) else h


def _ioctl(k, h, code, inbuf=b"", size=1024):
    out = ctypes.create_string_buffer(size)
    got = ctypes.c_uint32(0)
    src = ctypes.create_string_buffer(inbuf, len(inbuf)) if inbuf else None
    ok = k.DeviceIoControl(h, code, src, len(inbuf), out, size, ctypes.byref(got), None)
    return out.raw[:got.value] if ok else None


def _text(raw, off):
    if not off or off >= len(raw):
        return ""
    end = raw.find(b"\0", off)
    return raw[off:end if end >= 0 else len(raw)].decode("ascii", "replace").strip()


def parse_device(raw):
    """STORAGE_DEVICE_DESCRIPTOR -> (bus name, name, removable)."""
    if not raw or len(raw) < 32:
        return None
    removable = bool(raw[10])
    vend_off, prod_off = struct.unpack_from("<II", raw, 12)
    bus = struct.unpack_from("<I", raw, 28)[0]
    vendor, product = _text(raw, vend_off), _text(raw, prod_off)
    # ATA drives report no vendor (or "ATA"); NVMe drives often repeat it in the product name
    name = product if (not vendor or vendor.upper() in ("ATA", "NVME") or product.lower().startswith(vendor.lower())) \
        else (vendor + " " + product)
    return BUS.get(bus, "Unknown"), name.strip(), removable


def parse_seek_penalty(raw):
    """DEVICE_SEEK_PENALTY_DESCRIPTOR -> True (spinning) / False (solid) / None."""
    if not raw or len(raw) < 9:
        return None
    return bool(raw[8])


def parse_size(raw):
    """DISK_GEOMETRY_EX -> bytes (the LARGE_INTEGER after the 24-byte DISK_GEOMETRY)."""
    if not raw or len(raw) < 32:
        return None
    return struct.unpack_from("<q", raw, 24)[0] or None


def _query(prop):
    return struct.pack("<II4x", prop, 0)          # STORAGE_PROPERTY_QUERY (PropertyStandardQuery)


def read():
    """-> (disks, letter_disk) in SystemInfo's form, or ([], {}) when not on Windows / nothing answered.
    disks: [{id, name, media 'SSD'/'HDD'/'', bus, size, spindle, pnp '', health '', state ''}]."""
    if os.name != "nt":
        return [], {}
    k = _api()
    disks = []
    for n in range(MAX_DISKS):
        h = _open(k, r"\\.\PhysicalDrive%d" % n)
        if h is None:
            continue
        try:
            dev = parse_device(_ioctl(k, h, IOCTL_STORAGE_QUERY_PROPERTY, _query(STORAGE_DEVICE_PROPERTY)))
            if dev is None:
                continue
            bus, name, _removable = dev
            seek = parse_seek_penalty(_ioctl(k, h, IOCTL_STORAGE_QUERY_PROPERTY, _query(STORAGE_SEEK_PENALTY_PROPERTY), 64))
            size = parse_size(_ioctl(k, h, IOCTL_DISK_GET_DRIVE_GEOMETRY_EX, size=256))
            disks.append({"id": str(n), "name": name, "bus": bus,
                          "media": "" if seek is None else ("HDD" if seek else "SSD"),
                          "size": size, "spindle": None, "pnp": "", "health": "", "state": ""})
        finally:
            k.CloseHandle(h)
    letters = {}
    mask = k.GetLogicalDrives()
    for i in range(26):
        if not mask & (1 << i):
            continue
        L = chr(65 + i)
        if k.GetDriveTypeW(L + ":\\") != DRIVE_FIXED:
            continue
        h = _open(k, r"\\.\%s:" % L)
        if h is None:
            continue
        try:
            raw = _ioctl(k, h, IOCTL_STORAGE_GET_DEVICE_NUMBER, size=64)
            if raw and len(raw) >= 8:
                letters[L] = str(struct.unpack_from("<I", raw, 4)[0])
        finally:
            k.CloseHandle(h)
    return disks, letters
