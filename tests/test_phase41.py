"""v1.19.1 - less RAM while Lmonitor sits in the tray.

Measured before: ~160 MB in Task Manager after the window was open once and closed again
(graphics driver, Qt, sensor library keep it). Now, 4 s after the window is closed or
minimized (and 20 s after a start at sign-in), Lmonitor gives the RAM it does not use back
to Windows (EmptyWorkingSet); every 5 min again if it grew above 60 MB. Measured after:
~17 MB (overlays off) / ~30 MB (overlay bar on)."""
import os as _os, sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))

ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)

def read(*p): return open(_os.path.join(ROOT, *p), encoding="utf-8").read()

import lmonitor.engine as E
W = E.WinApi
junk = [bytearray(1024 * 1024) for _ in range(40)]       # 40 MB touched
for b in junk:
    b[::4096] = b"\x01" * len(b[::4096])
before = W.memory_mb()
chk("memory can be read (%.0f MB)" % (before or -1), before and before > 30)
chk("trim works", W.trim_memory() is True)
after = W.memory_mb()
chk("working set went down (%.0f -> %.0f MB)" % (before, after), after < before * 0.5)
chk("the data is still there", all(b[0] == 1 for b in junk))

br = read("lmonitor", "qt", "bridge.py")
chk("trimmed after the window is closed / minimized", "self._trim_once.start()" in br and "TRIM_AFTER_MS = 4000" in br)
chk("not while the window is open", "if only_if_big:\n                self._drop_fonts()               # the window is open: only the font files, nothing it needs\n            return\n" in br and "self._trim_once.stop()" in br)
chk("again now and then only if it grew", "TRIM_EVERY_MS = 5 * 60 * 1000" in br and "TRIM_ABOVE_MB = 60" in br)
# 1.44.0: the fonts Qt opens to look for a letter leave the RAM; nothing else does, and they can still be read
import mmap, tempfile
from lmonitor.engine import WinApi as _W
_d = tempfile.mkdtemp()
_held = []
for _n in ("a.ttf", "b.dat"):
    with open(_os.path.join(_d, _n), "wb") as _f:
        _f.write(b"\x07" * (40 * 2 ** 20))
    _f = open(_os.path.join(_d, _n), "rb")
    _held.append(mmap.mmap(_f.fileno(), 0, access=mmap.ACCESS_READ))
_all = lambda m: sum(m[i] for i in range(0, len(m), 4096))
_s0 = [_all(m) for m in _held]
_before = _W.memory_mb()
_mb = _W.release_fonts()
_after = _W.memory_mb()
chk("font files leave the RAM, other files stay (%.0f -> %.0f MB)" % (_before, _after), _mb >= 40 and 30 < _before - _after < 60)
chk("a released font reads the same", [_all(m) for m in _held] == _s0)
chk("asked for after the start and now and then, on a thread", "FONTS_AT_MS = (5000, 15000, 45000)" in br
    and "threading.Thread(target=WinApi.release_fonts" in br)
chk("start at sign-in (tray only) is trimmed too", "QTimer.singleShot(20000, self._trim)" in br)
# 1.44.0: Intel graphics are looked for only when there is no other card (a stand-in for the library, with its own order rule)
class _Kind(str):
    def ToString(self): return str(self)
class _Hw:
    def __init__(self, kind): self.HardwareType = _Kind(kind); self.Name = kind; self.Sensors = []; self.SubHardware = []
    def Update(self): pass
def _open_with(cards):
    class Pc:
        def __init__(self): self.g = []; self.c = []; self.on = False
        Hardware = property(lambda s: s.c + s.g)
        def Open(self): self.on = True
        def cpu(self, v): self.c = [_Hw("Cpu")] if v else []
        def gpu(self, v): self.g = [_Hw(k) for k in cards if k != "GpuIntel" or self.c] if v else []
        IsCpuEnabled, IsGpuEnabled = property(None, cpu), property(None, gpu)
    import types
    lib = types.ModuleType("LibreHardwareMonitor.Hardware"); lib.Computer = Pc
    net = types.ModuleType("clr"); net.AddReference = lambda p: None
    keep = {k: sys.modules.get(k) for k in ("clr", "LibreHardwareMonitor", "LibreHardwareMonitor.Hardware")}
    sys.modules.update({"clr": net, "LibreHardwareMonitor": types.ModuleType("LibreHardwareMonitor"), "LibreHardwareMonitor.Hardware": lib})
    try:
        h = _Host.__new__(_Host)
        h.cpu_hw = h.cpu_temp = h.cpu_power = h.gpu_hw = None; h.gpu_type = ""; h.gpu = {}; h.cpu_clocks = []
        h._open()
        return h.gpu_type, h.cpu_hw is not None, [x.Name for x in h.computer.Hardware]
    finally:
        for k, v in keep.items():
            sys.modules.pop(k, None) if v is None else sys.modules.__setitem__(k, v)
from lmonitor.engine import winapi as _wm
_Host = next(c for c in vars(_wm).values() if isinstance(c, type) and "_open" in vars(c) and "_map_gpu" in vars(c))
chk("beside an NVIDIA / AMD card no Intel graphics are loaded", _open_with(["GpuNvidia", "GpuIntel"]) == ("GpuNvidia", True, ["Cpu", "GpuNvidia"])
    and _open_with(["GpuAmd", "GpuIntel"])[0] == "GpuAmd")
chk("Intel graphics alone are still found", _open_with(["GpuIntel"]) == ("GpuIntel", True, ["Cpu", "GpuIntel"]))
chk("no card at all: the processor still reads", _open_with([]) == ("", True, ["Cpu"]))
# 1.44.0: used-up QML values are collected twice a minute (+15 MB a minute before), not in a movement, not while nothing is drawn
import time as _t
from lmonitor.qt import bridge as _bm
_B = next(c for c in vars(_bm).values() if isinstance(c, type) and "_sweep" in vars(c))
_later = []
class _Timer:
    @staticmethod
    def singleShot(ms, *a): _later.append(ms)
def _swept(visible, hud=False, bar=False, ago=10.0):
    n = []
    class Me: pass
    me = Me(); me._ui_visible = visible; me._hud_wanted = lambda: hud; me.HOLD_MS = _B.HOLD_MS; me._sweep = None
    me.host = type("H", (), {"wanted": lambda s: bar})(); me._hurry_t = _t.monotonic() - ago; me.collect = lambda: n.append(1)
    keep, _bm.QTimer = _bm.QTimer, _Timer
    try: _B._sweep(me)
    finally: _bm.QTimer = keep
    return len(n)
chk("QML's used-up memory is collected while something is drawn", _swept(True) == 1 and _swept(False, hud=True) == 1 and _swept(False, bar=True) == 1)
chk("nothing to collect in the tray alone", _swept(False) == 0 and not _later)
chk("never in the middle of a movement: a little later", _swept(True, ago=0.0) == 0 and len(_later) == 1 and _later[0] > 500)
chk("the engine is given to the bridge", "bridge.collect = engine.collectGarbage" in read("lmonitor", "qt", "app.py") and "self._sweep_timer.start()" in br)
chk("the fonts leave again each time the window comes back", br.count("self._fonts_soon()") == 2
    and "self._trim_once.stop()\n                self._fonts_soon()" in br)
chk("version 1.19.1 or newer", tuple(map(int, E.AppInfo.VERSION.split("."))) >= (1, 19, 1))
print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
