"""The battery straight from Windows' battery driver (1.45.0): capacities, voltage and the rate, in the same words as the sensor library's.

The window beside LmonitorCore opened the whole sensor library (.NET, 30 MB, half a second of processor time) on a laptop only for these.
rows() -> [("Battery", name, sensor type, sensor name, value)]; [] without a battery or an answer. Needs no administrator rights."""
import ctypes
from ctypes import wintypes

QUERY_TAG, QUERY_INFORMATION, QUERY_STATUS = 0x294040, 0x294044, 0x29404C
UNKNOWN, UNKNOWN_RATE = 0xFFFFFFFF, -0x80000000
RELATIVE = 0x40000000                   # this battery tells percent, not mWh


class _Guid(ctypes.Structure):
    _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]


class _Interface(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("guid", _Guid), ("flags", wintypes.DWORD), ("reserved", ctypes.c_void_p)]


class _Query(ctypes.Structure):
    _fields_ = [("tag", wintypes.DWORD), ("level", wintypes.DWORD), ("at_rate", wintypes.LONG)]


class _Info(ctypes.Structure):
    _fields_ = [("caps", wintypes.DWORD), ("tech", ctypes.c_ubyte * 4), ("chem", ctypes.c_ubyte * 4), ("designed", wintypes.DWORD), ("full", wintypes.DWORD),
                ("alert1", wintypes.DWORD), ("alert2", wintypes.DWORD), ("bias", wintypes.DWORD), ("cycles", wintypes.DWORD)]


class _Wait(ctypes.Structure):
    _fields_ = [("tag", wintypes.DWORD), ("timeout", wintypes.DWORD), ("state", wintypes.DWORD), ("low", wintypes.DWORD), ("high", wintypes.DWORD)]


class _Status(ctypes.Structure):
    _fields_ = [("state", wintypes.DWORD), ("capacity", wintypes.DWORD), ("voltage", wintypes.DWORD), ("rate", wintypes.LONG)]


def paths():
    """The batteries' device paths."""
    s = ctypes.WinDLL("setupapi")
    s.SetupDiGetClassDevsW.restype = ctypes.c_void_p
    s.SetupDiGetClassDevsW.argtypes = [ctypes.POINTER(_Guid), wintypes.LPCWSTR, wintypes.HWND, wintypes.DWORD]
    s.SetupDiEnumDeviceInterfaces.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(_Guid), wintypes.DWORD, ctypes.POINTER(_Interface)]
    s.SetupDiGetDeviceInterfaceDetailW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_Interface), ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
    s.SetupDiDestroyDeviceInfoList.argtypes = [ctypes.c_void_p]
    g = _Guid(0x72631E54, 0x78A4, 0x11D0, (ctypes.c_ubyte * 8)(0xBC, 0xF7, 0x00, 0xAA, 0x00, 0xB7, 0xB3, 0x2A))
    h, out = s.SetupDiGetClassDevsW(ctypes.byref(g), None, None, 0x12), []       # present, with an interface
    if h in (None, ctypes.c_void_p(-1).value):
        return out
    try:
        for i in range(8):
            d = _Interface(ctypes.sizeof(_Interface))
            if not s.SetupDiEnumDeviceInterfaces(h, None, ctypes.byref(g), i, ctypes.byref(d)):
                break
            n = wintypes.DWORD()
            s.SetupDiGetDeviceInterfaceDetailW(h, ctypes.byref(d), None, 0, ctypes.byref(n), None)
            b = ctypes.create_string_buffer(n.value + 4)
            ctypes.cast(b, ctypes.POINTER(wintypes.DWORD))[0] = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
            if s.SetupDiGetDeviceInterfaceDetailW(h, ctypes.byref(d), b, n, None, None):
                out.append(ctypes.wstring_at(ctypes.addressof(b) + 4))
    finally:
        s.SetupDiDestroyDeviceInfoList(h)
    return out


def words(name, info, st):
    """What the driver said -> the sensor library's rows. A value it does not know is left out, never 0."""
    out = []
    add = lambda kind, what, v: out.append(("Battery", name, kind, what, float(v)))
    known = lambda v: v not in (0, UNKNOWN)
    mwh = not info.caps & RELATIVE
    if mwh and known(info.designed):
        add("Energy", "Designed Capacity", info.designed)
    if mwh and known(info.full):
        add("Energy", "Fully-Charged Capacity", info.full)
    if known(info.designed) and known(info.full):
        add("Level", "Degradation Level", max(0.0, 100 - info.full * 100 / info.designed))
    if mwh and st.capacity != UNKNOWN:
        add("Energy", "Remaining Capacity", st.capacity)
    if known(st.voltage):
        add("Voltage", "Voltage", st.voltage / 1000)
    if mwh and st.rate != UNKNOWN_RATE:
        add("Power", "Charge Rate" if st.rate > 0 else "Discharge Rate" if st.rate < 0 else "Charge/Discharge Rate", abs(st.rate) / 1000)
    return out


def rows():
    k, out = ctypes.WinDLL("kernel32"), []
    k.CreateFileW.restype = wintypes.HANDLE
    k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    k.DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    for p in paths():
        h = k.CreateFileW(p, 0xC0000000, 3, None, 3, 0x80, None)
        if h in (None, wintypes.HANDLE(-1).value):
            continue
        try:
            n = wintypes.DWORD()
            ask = lambda code, a, b: bool(k.DeviceIoControl(h, code, ctypes.byref(a), ctypes.sizeof(a), ctypes.byref(b), ctypes.sizeof(b), ctypes.byref(n), None))
            tag, info, st, name = wintypes.DWORD(), _Info(), _Status(), ctypes.create_unicode_buffer(64)
            if not ask(QUERY_TAG, wintypes.DWORD(0), tag) or not tag.value or not ask(QUERY_INFORMATION, _Query(tag.value, 0, 0), info) or not ask(QUERY_STATUS, _Wait(tag.value), st):
                continue
            ask(QUERY_INFORMATION, _Query(tag.value, 4, 0), name)
            out += words(name.value.strip() or "Battery", info, st)
        finally:
            k.CloseHandle(h)
    return out
