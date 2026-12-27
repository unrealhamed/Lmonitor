"""Is the screen on? Windows switches it off after the time set in its settings, and on many laptops the PC then rests too.

Before 1.44.0 Lmonitor did not know: it went on drawing, kept its overlay above everything, read the graphics card and started
PresentMon again and again on a dark screen - also in the moment the screen came back. Windows says so by itself here
(GUID_CONSOLE_DISPLAY_STATE): nothing is asked for again and again, and no window is needed for it."""
import ctypes
from ctypes import wintypes

from PySide6.QtCore import QObject, Signal

PBT_POWERSETTINGCHANGE, DEVICE_NOTIFY_CALLBACK = 0x8013, 2
CALLBACK = ctypes.WINFUNCTYPE(wintypes.ULONG, ctypes.c_void_p, wintypes.ULONG, ctypes.c_void_p)


class _Guid(ctypes.Structure):
    _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]


class _Subscribe(ctypes.Structure):
    _fields_ = [("callback", CALLBACK), ("context", ctypes.c_void_p)]


class _Setting(ctypes.Structure):
    _fields_ = [("guid", _Guid), ("length", wintypes.DWORD), ("data", wintypes.DWORD)]


DISPLAY_STATE = _Guid(0x6FE69556, 0x704A, 0x47A0, (ctypes.c_ubyte * 8)(0x8F, 0x24, 0xC2, 0x8D, 0x93, 0x6F, 0xDA, 0x47))


class _LastInput(ctypes.Structure):
    _fields_ = [("size", wintypes.UINT), ("tick", wintypes.DWORD)]


def input_age():
    """Seconds since the last key or mouse movement in Windows; None = not known."""
    try:
        i = _LastInput(ctypes.sizeof(_LastInput))
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(i)):
            return None
        return ((ctypes.windll.kernel32.GetTickCount() - i.tick) & 0xFFFFFFFF) / 1000.0
    except Exception:
        return None


class ScreenPower(QObject):
    changed = Signal(bool)      # True = on (also dimmed). Sent from a thread of Windows: Qt brings it to the window's thread

    def __init__(self, parent=None):
        super().__init__(parent)
        self._handle, self._call = wintypes.HANDLE(), CALLBACK(self._told)       # kept: Windows calls it later
        self._dll = None

    def start(self):
        """-> does Windows tell us? (It says the state of now at once.)"""
        try:
            self._dll = ctypes.WinDLL("powrprof")
            self._ask = _Subscribe(self._call, None)
            return self._dll.PowerSettingRegisterNotification(ctypes.byref(DISPLAY_STATE), DEVICE_NOTIFY_CALLBACK,
                                                              ctypes.byref(self._ask), ctypes.byref(self._handle)) == 0
        except Exception:
            return False

    def _told(self, _context, kind, setting):
        try:
            if kind == PBT_POWERSETTINGCHANGE and setting:
                self.changed.emit(_Setting.from_address(setting).data != 0)
        except Exception:
            pass
        return 0

    def stop(self):
        if self._handle:
            self._dll.PowerSettingUnregisterNotification(self._handle)
            self._handle = wintypes.HANDLE()
