"""Lmonitor engine - the 5-minute cooling test (1.41.0).

Part of lmonitor.engine. No window code lives here.

The processor, the graphics card or both are kept fully busy for five minutes while the readings Lmonitor
already takes once a second are recorded (temperatures, clocks, power, usage, fans, the graphics driver's
"slowed by heat"). At the end: how hot each part got, whether its clock held, a simple score and a verdict
in plain words. Named results ("before cleaning", "after cleaning") are kept and can be compared.

Only reads: no fan, clock, voltage or power-limit change, ever. The load is bounded: it stops after
DURATION, when the processor reaches CPU_STOP °C or the graphics card GPU_STOP °C, on any error, when the
user stops it, and when Lmonitor closes (daemon threads; the graphics window watches Lmonitor and its own
time limit).

The processor load: one thread per logical processor. Where the processor has AVX2 + FMA (every desktop
and laptop processor since 2013-2015), each thread runs a small loop of 256-bit multiply-add
instructions - the same kind of work processor stress tools and heavy games / renderers use, which is
what makes a processor draw its full power (the first 1.41.0 build summed a CRC instead: every core at
100 % but only 30-40 W on an i7 laptop, measured by a user). The loop is 160 bytes of machine code in one
read-only executable page of Lmonitor's own memory; it only touches its own registers and reads 96 bytes
it is given. Without AVX2 the CRC load stays. ctypes lets go of Python's lock during each call, so every
core really works. No extra process, no new dependency.

The graphics card load: a small window of Lmonitor itself (lmonitor/qt/gpuload.py, started as its own
process) draws a moving picture with a heavy shader on the graphics card with the most own memory (the
game's card, not the one Lmonitor's window uses), and makes the picture heavier until the card is fully
busy."""
import ctypes
import json
import os
import subprocess
import sys
import threading
import time
from ctypes import wintypes
from lmonitor.engine.base import Logger, Paths, write_file


class FmaKernel:
    """The heavy loop: f(loops, data) runs `loops` rounds of 24 256-bit float operations (8 multiply-adds
    in two chains, 16 multiplies). Windows x64 calling convention: loops in rcx, data in rdx; only ymm0-5
    (free to use there) are touched. Made once per process; None when the processor lacks AVX2."""
    PF_AVX2 = 40                    # IsProcessorFeaturePresent: AVX2 (every AVX2 processor also has FMA3)
    _fn = None
    _tried = False

    @staticmethod
    def code():
        head = bytes.fromhex(
            "C5FC1002" "C5FC100A" "C5FC1012" "C5FC101A"         # vmovups ymm0..ymm3, [rdx]
            "C5FC106220" "C5FC106A40")                         # vmovups ymm4, [rdx+32]; ymm5, [rdx+64]
        fma0, fma1 = bytes.fromhex("C4E25DB8C5"), bytes.fromhex("C4E25DB8CD")   # vfmadd231ps ymm0/1, ymm4, ymm5
        mul2, mul3 = bytes.fromhex("C5DC59D5"), bytes.fromhex("C5DC59DD")       # vmulps ymm2/3, ymm4, ymm5
        body = (fma0 + mul2 + mul3 + fma1 + mul2 + mul3) * 4 + bytes.fromhex("48FFC9")    # dec rcx
        body += bytes([0x75, (-(len(body) + 2)) & 0xFF])                                    # jnz loop
        return head + body + bytes.fromhex("C5F877C3")                                     # vzeroupper; ret

    @classmethod
    def get(cls):
        if cls._tried:
            return cls._fn
        cls._tried = True
        try:
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.IsProcessorFeaturePresent.argtypes = [wintypes.DWORD]
            if not k32.IsProcessorFeaturePresent(cls.PF_AVX2):
                return None
            k32.VirtualAlloc.restype = ctypes.c_void_p
            k32.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD, wintypes.DWORD]
            k32.VirtualProtect.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
            k32.FlushInstructionCache.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_size_t]
            code = cls.code()
            mem = k32.VirtualAlloc(None, 4096, 0x3000, 0x04)                 # commit + reserve, read / write
            if not mem:
                return None
            ctypes.memmove(mem, code, len(code))
            old = wintypes.DWORD()
            if not k32.VirtualProtect(mem, 4096, 0x20, ctypes.byref(old)):    # then execute / read only
                return None
            k32.FlushInstructionCache(k32.GetCurrentProcess(), mem, len(code))
            cls._fn = ctypes.CFUNCTYPE(None, ctypes.c_uint64, ctypes.c_void_p)(mem)
        except Exception:
            Logger.error("cooling test kernel")
            cls._fn = None
        return cls._fn


class CpuLoad5:
    """The processor load: start() / stop(); never runs longer than `limit` seconds."""
    BUF = 1 << 24
    LOOPS = 1_000_000               # one call of the heavy loop: about 5 ms

    def __init__(self):
        self._stop = threading.Event()
        self._threads = []
        self.heavy = None           # True: the AVX2 multiply-add loop, False: the CRC load (set by start)

    @property
    def running(self):
        return any(t.is_alive() for t in self._threads)

    def start(self, limit):
        self.stop()
        self._stop = threading.Event()
        end = time.monotonic() + limit
        stop = self._stop
        fn = FmaKernel.get()
        self.heavy = fn is not None
        if fn is not None:
            data = (ctypes.c_float * 24)(*([1.5] * 8 + [1.0001] * 8 + [0.9999] * 8))
            addr = ctypes.addressof(data)

            def work():
                keep = data             # the numbers stay alive while the thread runs
                while not stop.is_set() and time.monotonic() < end:
                    fn(self.LOOPS, addr)
                del keep
        else:
            crc = ctypes.WinDLL("ntdll").RtlComputeCrc32
            crc.argtypes = [ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32]
            crc.restype = ctypes.c_uint32
            buf = ctypes.create_string_buffer(self.BUF)

            def work():
                while not stop.is_set() and time.monotonic() < end:
                    crc(0, buf, self.BUF)
        self._threads = [threading.Thread(target=work, name="cooling test load", daemon=True)
                         for _ in range(os.cpu_count() or 4)]
        for t in self._threads:
            t.start()

    def stop(self):
        self._stop.set()
        for t in self._threads:
            t.join(timeout=1.0)
        self._threads = []


class GpuLoad:
    """The graphics card load: Lmonitor's own small window (lmonitor/qt/gpuload.py) in its own process.
    It ends itself after `limit` seconds or when Lmonitor is gone; stop() ends it at once."""

    def __init__(self):
        self.proc = None

    @property
    def running(self):
        return self.proc is not None and self.proc.poll() is None

    @staticmethod
    def command(limit):
        args = ["--gpu-load", str(int(limit)), str(os.getpid())]
        if getattr(sys, "frozen", False):
            return [sys.executable] + args, None
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        return [sys.executable, "-m", "lmonitor.qt.gpuload"] + args, root

    def start(self, limit):
        self.stop()
        cmd, cwd = self.command(limit)
        env = dict(os.environ)
        env.pop("QT_D3D_ADAPTER_INDEX", None)        # the load window picks the game's card itself
        self.proc = subprocess.Popen(cmd, cwd=cwd, env=env, creationflags=0x08000000,     # no console window
                                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def stop(self):
        p, self.proc = self.proc, None
        if p is not None and p.poll() is None:
            try:
                p.terminate()
                p.wait(timeout=3)
            except Exception:
                Logger.error("cooling test graphics stop")


def on_battery():
    """True when a laptop runs on its battery (Windows limits the power then), None when unknown."""
    class _Status(ctypes.Structure):
        _fields_ = [("ac", ctypes.c_ubyte), ("flag", ctypes.c_ubyte), ("percent", ctypes.c_ubyte),
                    ("saver", ctypes.c_ubyte), ("life", wintypes.DWORD), ("full", wintypes.DWORD)]
    try:
        s = _Status()
        if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s)):
            return None
        if s.flag == 128:               # no battery: a desktop
            return False
        return {0: True, 1: False}.get(s.ac)
    except Exception:
        return None


class CoolingTest:
    """One test at a time. tick() is called with every reading (the worker thread, once a second).
    kind: "cpu" (the processor), "gpu" (the graphics card) or "both"."""
    DURATION = 300                  # s
    CPU_STOP, GPU_STOP = 95, 90     # °C: stop at once
    KEEP = 30                       # named results kept
    FILE = "cooling_tests.json"
    KINDS = ("cpu", "gpu", "both")

    def __init__(self, path=None, load=None, gpu_load=None):
        self.path = path or os.path.join(Paths.CFG_DIR, self.FILE)
        self.load = load or CpuLoad5()
        self.gpu_load = gpu_load or GpuLoad()
        self.lock = threading.Lock()
        self.state = "idle"         # idle / running / done / stopped
        self.kind = "cpu"
        self.name = ""
        self.t0 = 0.0
        # [secs, c_temp, c_clk, c_pow, c_use, g_temp, fan, g_heat, g_clk, g_pow, g_use]
        self.rows = []
        self.reason = ""            # why it stopped early
        self.result = None

    def _loads(self):
        return [ld for k, ld in (("cpu", self.load), ("gpu", self.gpu_load)) if self.kind in (k, "both")]

    # ---- control
    def start(self, name, kind="cpu", now=None):
        with self.lock:
            if self.state == "running":
                return False
            self.kind = kind if kind in self.KINDS else "cpu"
            self.name = (name or "").strip()[:40] or time.strftime("%Y-%m-%d %H:%M")
            self.t0 = time.monotonic() if now is None else now
            self.rows, self.reason, self.result = [], "", None
            self.state = "running"
        try:
            for ld in self._loads():
                ld.start(self.DURATION + 5)
        except Exception:
            Logger.error("cooling test load")
            self._end("error")
            return False
        return True

    def stop(self, reason="user"):
        if self.state == "running":
            self._end(reason)

    def secs(self, now=None):
        now = time.monotonic() if now is None else now
        return max(0.0, now - self.t0) if self.state == "running" else 0.0

    def tick(self, snap, fans=(), g_heat=None, now=None):
        """One reading while the test runs. snap: the telemetry reading (c_temp, c_clk, c_pow, c_use,
        g_temp, g_clk, g_pow, g_use)."""
        if self.state != "running":
            return
        now = time.monotonic() if now is None else now
        try:
            s = now - self.t0
            ct, gt = snap.get("c_temp"), snap.get("g_temp")
            fan = max(fans) if fans else None
            self.rows.append([round(s, 1), ct, snap.get("c_clk"), snap.get("c_pow"), snap.get("c_use"), gt, fan, g_heat,
                              snap.get("g_clk"), snap.get("g_pow"), snap.get("g_use")])
            if ct is not None and ct >= self.CPU_STOP:
                self._end("cpu_hot")
            elif gt is not None and gt >= self.GPU_STOP:
                self._end("gpu_hot")
            elif s >= self.DURATION:
                self._end("")
            elif not all(ld.running for ld in self._loads()):
                self._end("error")
        except Exception:
            Logger.error("cooling test tick")
            self._end("error")

    def _end(self, reason):
        for ld in (self.load, self.gpu_load):
            try:
                ld.stop()
            except Exception:
                Logger.error("cooling test stop")
        with self.lock:
            self.reason = reason
            self.state = "done" if reason == "" else "stopped"
            self.result = self.summarize(self.name, self.rows, reason, self.kind)
        if self.result and self.result.get("score") is not None:
            self.save(self.result)

    # ---- the result
    @staticmethod
    def _avg(v):
        v = [x for x in v if x is not None]
        return sum(v) / len(v) if v else None

    @classmethod
    def _part(cls, rows, secs, ti, ci, pi, cool):
        """One part's numbers: hottest, last minute, clock at the start / end and its fall, power,
        and its score (None without a temperature)."""
        col = lambda i, a=0, b=1e9: [r[i] for r in rows if a <= r[0] < b and len(r) > i]
        temps = [x for x in col(ti) if x is not None]
        p = {"max": max(temps) if temps else None, "end": cls._avg(col(ti, secs - 60)),
             "clk_start": cls._avg(col(ci, 5, 35)), "clk_end": cls._avg(col(ci, secs - 60)),
             "pow": cls._avg(col(pi, secs - 60)), "pow_max": max([x for x in col(pi) if x is not None], default=None),
             "drop": None, "score": None}
        if p["clk_start"] and p["clk_end"]:
            p["drop"] = max(0.0, (p["clk_start"] - p["clk_end"]) / p["clk_start"] * 100)
        if temps:
            hot = p["end"] if p["end"] is not None else p["max"]
            # a simple scale from what was measured: the temperature under full load at the end, and how
            # much the clock fell from the start (a part that holds its clock and stays under `cool` = 100)
            score = 100 - max(0.0, hot - cool) * 2.5 - (p["drop"] or 0.0) * 1.5
            p["score"] = int(round(max(0, min(100, score))))
        return p

    @staticmethod
    def _words(score):
        return "good" if score >= 80 else "ok" if score >= 60 else "hot" if score >= 40 else "attention"

    @classmethod
    def summarize(cls, name, rows, reason="", kind="cpu"):
        """-> {name, kind, when, secs, reason, cpu_* (processor), gpu_* (graphics card), fan_max, gpu_heat,
        throttled, score, cpu_score, gpu_score, verdict}. Scores only for a full test with the temperature
        of the loaded part; `score` is the lower of the loaded parts' scores, `verdict` the words for it
        (graphics card ones start with "g_")."""
        secs = rows[-1][0] if rows else 0
        c = cls._part(rows, secs, 1, 2, 3, 70)
        g = cls._part(rows, secs, 5, 8, 9, 75)
        fans = [r[6] for r in rows if r[6] is not None]
        out = {"name": name, "kind": kind, "when": time.time(), "secs": round(secs), "reason": reason,
               "cpu_max": c["max"], "cpu_end": c["end"], "clk_start": c["clk_start"], "clk_end": c["clk_end"],
               "clk_drop": c["drop"], "pow_avg": c["pow"], "pow_max": c["pow_max"],
               "gpu_max": g["max"], "gpu_end": g["end"], "gclk_start": g["clk_start"], "gclk_end": g["clk_end"],
               "gclk_drop": g["drop"], "gpow_avg": g["pow"], "gpow_max": g["pow_max"],
               "fan_max": max(fans) if fans else None, "gpu_heat": any(r[7] for r in rows),
               "throttled": None, "score": None, "cpu_score": None, "gpu_score": None, "verdict": ""}
        cpu, gpu = kind in ("cpu", "both"), kind in ("gpu", "both")
        if (cpu and c["max"] is None) and (not gpu or g["max"] is None):
            out["verdict"] = "no_temp"
            return out
        if gpu and not cpu and g["max"] is None:
            out["verdict"] = "g_no_temp"
            return out
        if reason == "cpu_hot":
            out["score"], out["cpu_score"], out["verdict"], out["throttled"] = 0, 0, "too_hot", True
            return out
        if reason == "gpu_hot":
            out["score"], out["gpu_score"], out["verdict"], out["throttled"] = 0, 0, "g_too_hot", True
            return out
        if reason or secs < cls.DURATION - 5:
            out["verdict"] = "stopped"
            return out
        parts = []
        if cpu and c["score"] is not None:
            out["cpu_score"] = c["score"]
            parts.append((c["score"], ""))
        if gpu and g["score"] is not None:
            out["gpu_score"] = g["score"]
            parts.append((g["score"], "g_"))
        score, pre = min(parts)
        hot_c = c["end"] if c["end"] is not None else c["max"]
        out["throttled"] = bool((cpu and hot_c is not None and (c["drop"] or 0) >= 10 and hot_c >= 85)
                                or (gpu and out["gpu_heat"]))
        out["score"] = score
        out["verdict"] = pre + cls._words(score)
        return out

    VERDICTS = {
        "good": ("Your cooling is doing well.", "The processor stayed cool enough and kept its speed under a full load."),
        "ok": ("Your cooling is OK.", "It gets warm under a full load, which is common for laptops. Keep the air vents free."),
        "hot": ("Your PC runs hot under a full load.", "Clean the fans and air vents and keep a laptop on a hard surface or a cooling pad."),
        "attention": ("Your cooling needs attention.", "The processor got very hot or slowed itself down. Cleaning the fans and new thermal paste usually help - by a service shop if you are not sure."),
        "too_hot": ("Stopped: the processor reached 95 °C.", "That is too hot. Clean the fans and air vents before a long game; a service shop can renew the thermal paste."),
        "stopped": ("The test was stopped before the end.", "No score: a score needs the full five minutes."),
        "no_temp": ("No processor temperature.", "Lmonitor needs the processor's temperature for this test: run it as administrator (with the PawnIO driver)."),
        "g_good": ("The graphics card's cooling is doing well.", "It stayed cool enough and kept its speed under a full load."),
        "g_ok": ("The graphics card's cooling is OK.", "It gets warm under a full load, which is common for gaming laptops. Keep the air vents free."),
        "g_hot": ("The graphics card runs hot under a full load.", "Clean the fans and air vents and keep a laptop on a hard surface or a cooling pad."),
        "g_attention": ("The graphics card's cooling needs attention.", "It got very hot or slowed itself down. Cleaning the fans and new thermal paste usually help - by a service shop if you are not sure."),
        "g_too_hot": ("Stopped: the graphics card reached 90 °C.", "That is too hot. Clean the fans and air vents before a long game; a service shop can renew the thermal paste."),
        "g_no_temp": ("No graphics card temperature.", "Lmonitor reads it from the graphics driver; this card did not give one."),
    }

    # ---- named results
    def load_all(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                v = json.load(f)
            return [x for x in v if isinstance(x, dict) and "name" in x] if isinstance(v, list) else []
        except (OSError, ValueError):
            return []

    def save(self, result):
        try:
            items = self.load_all()
            items.append(result)
            write_file(self.path, json.dumps(items[-self.KEEP:]))
        except Exception:
            Logger.error("cooling test save")

    def delete(self, when):
        """One saved test (its "when") or several (a list: the page's Select mode, 1.41.0)."""
        gone = set(when) if isinstance(when, (list, tuple, set)) else {when}
        try:
            items = [x for x in self.load_all() if x.get("when") not in gone]
            write_file(self.path, json.dumps(items))
        except Exception:
            Logger.error("cooling test delete")

    @staticmethod
    def compare(a, b):
        """b against a (before -> after): differences of what both measured; None = not measured."""
        d = lambda k: None if a.get(k) is None or b.get(k) is None else b[k] - a[k]
        return {k: d(k) for k in ("cpu_end", "cpu_max", "clk_end", "clk_drop", "score", "fan_max",
                                  "gpu_end", "gpu_max", "gclk_end", "cpu_score", "gpu_score")}

    def previous(self, result):
        """The saved test before `result` of the same kind (old results without a kind are processor
        tests), for "against your last test"; None if there is none."""
        kind = result.get("kind", "cpu")
        same = [x for x in self.load_all() if x.get("kind", "cpu") == kind and x.get("when") != result.get("when")
                and (x.get("when") or 0) < (result.get("when") or 0)]
        return same[-1] if same else None
