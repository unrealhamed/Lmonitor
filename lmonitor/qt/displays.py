"""Names of the connected displays for people (1.41.1): "Built-in display" for a laptop's own panel (Windows only
knows its part number, "B156HAN15.H"), the maker's name for a monitor, "Display 2" when there is none.

Reads Windows' display configuration (QueryDisplayConfig); nothing is changed. Any failure -> the plain names."""
import ctypes
import re
from ctypes import wintypes
from lmonitor.engine import Logger

INTERNAL = (0x80000000, 6, 11, 13)          # internal, LVDS, DisplayPort embedded, UDI embedded
CODE = re.compile(r"^[A-Z]{1,4}\d{2,4}[A-Z]{2,4}[\d.A-Z]*$")       # a panel's part number, not a name


class _Luid(ctypes.Structure):
    _fields_ = [("lo", wintypes.DWORD), ("hi", wintypes.LONG)]


class _Source(ctypes.Structure):
    _fields_ = [("adapter", _Luid), ("id", wintypes.UINT), ("mode", wintypes.UINT), ("flags", wintypes.UINT)]


class _Target(ctypes.Structure):
    _fields_ = [("adapter", _Luid), ("id", wintypes.UINT), ("mode", wintypes.UINT), ("tech", wintypes.UINT), ("rotation", wintypes.UINT),
                ("scaling", wintypes.UINT), ("num", wintypes.UINT), ("den", wintypes.UINT), ("scan", wintypes.UINT),
                ("available", wintypes.BOOL), ("flags", wintypes.UINT)]


class _Path(ctypes.Structure):
    _fields_ = [("source", _Source), ("target", _Target), ("flags", wintypes.UINT)]


class _Mode(ctypes.Structure):              # DISPLAYCONFIG_MODE_INFO; for a source: width, height, pixel format, x, y
    _fields_ = [("type", wintypes.UINT), ("id", wintypes.UINT), ("adapter", _Luid), ("w", wintypes.UINT), ("h", wintypes.UINT),
                ("fmt", wintypes.UINT), ("x", wintypes.LONG), ("y", wintypes.LONG), ("rest", ctypes.c_ubyte * 28)]


class _Name(ctypes.Structure):              # DISPLAYCONFIG_TARGET_DEVICE_NAME with its header
    _fields_ = [("type", wintypes.UINT), ("size", wintypes.UINT), ("adapter", _Luid), ("id", wintypes.UINT), ("flags", wintypes.UINT),
                ("tech", wintypes.UINT), ("maker", wintypes.WORD), ("product", wintypes.WORD), ("instance", wintypes.UINT),
                ("name", wintypes.WCHAR * 64), ("path", wintypes.WCHAR * 128)]


def active():
    """-> [{x, y, internal, name}] of the displays in use, or [] when Windows did not say."""
    try:
        u, n, m = ctypes.WinDLL("user32"), wintypes.UINT(), wintypes.UINT()
        if u.GetDisplayConfigBufferSizes(2, ctypes.byref(n), ctypes.byref(m)):          # 2: only active paths
            return []
        paths, modes = (_Path * n.value)(), (_Mode * m.value)()
        if u.QueryDisplayConfig(2, ctypes.byref(n), paths, ctypes.byref(m), modes, None):
            return []
        out = []
        for p in paths[:n.value]:
            if p.source.mode >= m.value or modes[p.source.mode].type != 1:
                continue
            s, d = modes[p.source.mode], _Name()
            d.type, d.size, d.adapter, d.id = 2, ctypes.sizeof(_Name), p.target.adapter, p.target.id
            ok = u.DisplayConfigGetDeviceInfo(ctypes.byref(d)) == 0
            out.append({"x": s.x, "y": s.y, "internal": p.target.tech in INTERNAL, "name": d.name.strip() if ok else ""})
        return out
    except Exception:
        Logger.error("display names")
        return []


def labels(screens, found=None):
    """screens: [(Qt's name, x, y)] -> one label each, in the same order; two alike get a number."""
    found = active() if found is None else found
    out = []
    for i, (raw, x, y) in enumerate(screens):
        d = next((f for f in found if (f["x"], f["y"]) == (x, y)), None)
        name = (d or {}).get("name") or ("" if CODE.match(raw or "") else raw)
        if d and d["internal"]:
            name = "Built-in display"
        elif not name or name.startswith("\\\\") or name.lower().startswith("generic"):
            name = "Display %d" % (i + 1)
        out.append(name)
    return [n if out.count(n) == 1 else "%s (%d)" % (n, out[:i + 1].count(n)) for i, n in enumerate(out)]
