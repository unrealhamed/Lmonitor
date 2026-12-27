"""How often Lmonitor draws (1.43.0): at most 60 pictures a second, whatever the screen.

Qt's usual way draws a picture for every refresh of the screen while anything moves: 144 a second on a 144 Hz screen,
2.4 times the work of a 60 Hz one for the same movement. Here Qt draws on its simple loop (prepare), where every
animation is moved by one timer of Qt's own; set() gives that timer its step:
  - a whole number of refreshes, so every picture stays on the screen equally long (144 Hz: every 3rd one = 48 a second.
    60 a second there would stand for 2, 3, 2, 3 refreshes, and an uneven movement looks rougher than a slower even one);
  - 33 ms with Lite mode or Power saver;
  - for a moment after a click, a key or the wheel a shorter one (quick_ms).
The timer is private to Qt: when it cannot be reached, it keeps its own 16 ms (60 a second), which is under the cap too."""
import ctypes
import math
import os

LOOP = "QSG_RENDER_LOOP"
WAIT = "QT_D3D_MAX_FRAME_LATENCY"
SAVER_MS = 33
_now = [None]


def prepare():
    """Before the QApplication: Qt's simple drawing loop. And no waiting for the graphics card's "ready for the next picture"
    sign: when an overlay changed its size, that sign was sometimes lost and Qt waited its full second for it, with the whole
    app standing still (measured: 3 of 26 changes of the look; without the wait 0 of 52). The timer above keeps the pace."""
    os.environ.setdefault(LOOP, "basic")
    os.environ.setdefault(WAIT, "0")


def step_ms(hz, saver=False):
    """The step of every movement on a screen of hz refreshes a second."""
    if saver:
        return SAVER_MS
    hz = hz if hz and hz > 20 else 60
    if hz <= 62:
        return 16                               # the screen itself is the cap
    rate = hz / math.ceil(hz / 60.0 - 0.02)
    if rate < 45:                               # 75 Hz: every 2nd refresh would be 37 a second, visibly slow
        rate = 60.0
    return max(17, int(round(1000.0 / rate)))


def quick_ms(hz, saver=False):
    """The step while a menu or a page moves, just after a click, a key or the wheel (1.44.0, user): a whole number of refreshes too,
    75 a second at most. 144 Hz: every 2nd refresh = 72 a second. Where no such even step exists (60, 100, 120, 165, 240 Hz) it is step_ms()."""
    usual = step_ms(hz, saver)
    if saver or not hz or hz <= 62:
        return usual
    return min(usual, int(round(1000.0 * math.ceil(hz / 75.0 - 0.02) / hz)))


def set_step(ms):
    """Give Qt's animation timer its step. -> could it be set?"""
    if ms == _now[0]:
        return True
    try:
        core = ctypes.WinDLL("Qt6Core.dll")     # the one PySide6 has loaded already
        inst = core["?instance@QUnifiedTimer@@SAPEAV1@XZ"]
        inst.restype, inst.argtypes = ctypes.c_void_p, []
        put = core["?setTimingInterval@QUnifiedTimer@@QEAAXH@Z"]
        put.restype, put.argtypes = None, [ctypes.c_void_p, ctypes.c_int]
        timer = inst()
        if not timer:
            return False
        put(timer, int(ms))
        _now[0] = ms
        return True
    except Exception:
        return False
