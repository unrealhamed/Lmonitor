"""F11, the way back to a maximized window. Qt first gives the window its small size and maximizes it after that: for a moment (and in
Windows' own animation) the window jumped small, and the whole page was laid out twice. While Qt leaves full screen, the small size is
refused here, so the window goes straight from full screen to maximized; its small size is given back to Windows afterwards."""
import ctypes
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter, QCoreApplication

WM_WINDOWPOSCHANGING = 0x46
SWP_NOSIZE, SWP_NOMOVE = 1, 2


class _Pos(ctypes.Structure):
    _fields_ = [("hwnd", wintypes.HWND), ("after", wintypes.HWND), ("x", ctypes.c_int), ("y", ctypes.c_int),
                ("cx", ctypes.c_int), ("cy", ctypes.c_int), ("flags", wintypes.UINT)]


class _Placement(ctypes.Structure):
    _fields_ = [("length", wintypes.UINT), ("flags", wintypes.UINT), ("showCmd", wintypes.UINT),
                ("ptMin", wintypes.POINT), ("ptMax", wintypes.POINT), ("normal", wintypes.RECT)]


def _user32():
    u = ctypes.WinDLL("user32")
    for f in (u.GetWindowPlacement, u.SetWindowPlacement):
        f.argtypes = [wintypes.HWND, ctypes.POINTER(_Placement)]
    u.IsZoomed.argtypes = [wintypes.HWND]
    return u


class _Hold(QAbstractNativeEventFilter):
    """Only installed while Qt leaves full screen: a filter sees every message, so it must not stay."""
    def __init__(self, hwnd):
        super().__init__()
        self.hwnd = hwnd

    def nativeEventFilter(self, kind, message):
        m = wintypes.MSG.from_address(int(message))
        if m.message == WM_WINDOWPOSCHANGING and m.hWnd == self.hwnd and not _u.IsZoomed(self.hwnd):
            _Pos.from_address(m.lParam).flags |= SWP_NOSIZE | SWP_NOMOVE
        return False, 0


_u = None
_before = None          # the window's place before F11
_filter = None


def remember(hwnd):
    global _u, _before
    _u = _u or _user32()
    p = _Placement(length=ctypes.sizeof(_Placement))
    _before = p if hwnd and _u.GetWindowPlacement(hwnd, ctypes.byref(p)) else None


def hold(hwnd):
    global _filter
    if _before is not None and _filter is None:
        _filter = _Hold(hwnd)
        QCoreApplication.instance().installNativeEventFilter(_filter)


def release():
    global _filter
    if _filter is None:
        return
    f, _filter = _filter, None
    QCoreApplication.instance().removeNativeEventFilter(f)
    now = _Placement(length=ctypes.sizeof(_Placement))
    if _u.GetWindowPlacement(f.hwnd, ctypes.byref(now)) and _u.IsZoomed(f.hwnd):
        now.normal = _before.normal                     # "restore" gives the size from before F11
        _u.SetWindowPlacement(f.hwnd, ctypes.byref(now))
