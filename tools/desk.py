"""python tools/desk.py <program> [...]: runs it (and all it starts) on a desktop of its own, which is never shown: its windows are real, but they cover nothing and take neither the
mouse nor the keyboard from the person at this PC. What needs the real display, the mouse or the pace of the monitor cannot be tested there."""
import ctypes
import subprocess
import sys
from ctypes import wintypes as w

u, k = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)


class SI(ctypes.Structure):
    _fields_ = [("cb", w.DWORD), ("r", w.LPWSTR), ("desk", w.LPWSTR), ("title", w.LPWSTR)] + [(n, w.DWORD) for n in ("x", "y", "cx", "cy", "ccx", "ccy", "fill", "flags")] + [("show", w.WORD), ("n2", w.WORD), ("r2", ctypes.c_void_p), ("i", w.HANDLE), ("o", w.HANDLE), ("e", w.HANDLE)]


class PI(ctypes.Structure):
    _fields_ = [("p", w.HANDLE), ("t", w.HANDLE), ("pid", w.DWORD), ("tid", w.DWORD)]


def main():
    u.CreateDesktopW.restype = w.HANDLE
    u.CreateDesktopW.argtypes = [w.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p, w.DWORD, w.DWORD, ctypes.c_void_p]
    d = u.CreateDesktopW("LmonitorTests", None, None, 0, 0x10000000, None)
    if not d:
        sys.exit("desk: Windows gave no desktop (%d)" % ctypes.get_last_error())
    k.GetStdHandle.restype = w.HANDLE
    s, p = SI(), PI()
    s.cb, s.desk, s.flags = ctypes.sizeof(SI), "WinSta0\\LmonitorTests", 0x100
    s.i, s.o, s.e = (k.GetStdHandle(w.DWORD(n)) for n in (-10 & 0xFFFFFFFF, -11 & 0xFFFFFFFF, -12 & 0xFFFFFFFF))
    for h in (s.i, s.o, s.e):
        k.SetHandleInformation(w.HANDLE(h), 1, 1)
    line = ctypes.create_unicode_buffer(subprocess.list2cmdline(sys.argv[1:]))
    if not k.CreateProcessW(None, line, None, None, True, 0x08000000, None, None, ctypes.byref(s), ctypes.byref(p)):
        sys.exit("desk: could not start (%d)" % ctypes.get_last_error())
    k.WaitForSingleObject(p.p, 0xFFFFFFFF)
    c = w.DWORD()
    k.GetExitCodeProcess(p.p, ctypes.byref(c))
    return c.value


if __name__ == "__main__":
    sys.exit(main())
