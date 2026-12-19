"""Lmonitor engine - the 5-minute cooling test (1.41.0).

Part of lmonitor.engine. No window code lives here.

The processor is kept busy on every core for five minutes while the readings Lmonitor already takes
once a second are recorded (temperatures, clocks, power, fans, the graphics driver's "slowed by heat").
At the end: how hot it got, whether the clock held, a simple score and a verdict in plain words. Named
results ("before cleaning", "after cleaning") are kept and can be compared.

Only reads: no fan, clock, voltage or power-limit change, ever. The load is bounded: it stops after
DURATION, when the processor reaches CPU_STOP °C or the graphics card GPU_STOP °C, on any error, when
the user stops it, and when Lmonitor closes (daemon threads). The graphics card is not loaded: that
would need a 3D library Lmonitor does not carry, so the test says it is a processor test.

The load: one thread per logical processor, each computing a CRC over one shared 16 MB buffer through
Windows' own ntdll (ctypes lets go of Python's lock during the call, so every core really works -
measured 99 % on a 20-thread laptop). No extra process, no new dependency."""
import ctypes
import json
import os
import threading
import time
from lmonitor.engine.base import Logger, Paths, write_file


class CpuLoad5:
    """The load itself: start() / stop(); never runs longer than `limit` seconds."""
    BUF = 1 << 24

    def __init__(self):
        self._stop = threading.Event()
        self._threads = []

    @property
    def running(self):
        return any(t.is_alive() for t in self._threads)

    def start(self, limit):
        self.stop()
        self._stop = threading.Event()
        crc = ctypes.WinDLL("ntdll").RtlComputeCrc32
        crc.argtypes = [ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32]
        crc.restype = ctypes.c_uint32
        buf = ctypes.create_string_buffer(self.BUF)
        end = time.monotonic() + limit
        stop = self._stop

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


class CoolingTest:
    """One test at a time. tick() is called with every reading (the worker thread, once a second)."""
    DURATION = 300                  # s
    CPU_STOP, GPU_STOP = 95, 87     # °C: stop at once
    KEEP = 30                       # named results kept
    FILE = "cooling_tests.json"

    def __init__(self, path=None, load=None):
        self.path = path or os.path.join(Paths.CFG_DIR, self.FILE)
        self.load = load or CpuLoad5()
        self.lock = threading.Lock()
        self.state = "idle"         # idle / running / done / stopped
        self.name = ""
        self.t0 = 0.0
        self.rows = []              # [secs, c_temp, c_clk, c_pow, c_use, g_temp, fan, g_heat]
        self.reason = ""            # why it stopped early
        self.result = None

    # ---- control
    def start(self, name, now=None):
        with self.lock:
            if self.state == "running":
                return False
            self.name = (name or "").strip()[:40] or time.strftime("%Y-%m-%d %H:%M")
            self.t0 = time.monotonic() if now is None else now
            self.rows, self.reason, self.result = [], "", None
            self.state = "running"
        try:
            self.load.start(self.DURATION + 5)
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
        """One reading while the test runs. snap: the telemetry reading (c_temp, c_clk, c_pow, c_use, g_temp)."""
        if self.state != "running":
            return
        now = time.monotonic() if now is None else now
        try:
            s = now - self.t0
            ct, gt = snap.get("c_temp"), snap.get("g_temp")
            fan = max(fans) if fans else None
            self.rows.append([round(s, 1), ct, snap.get("c_clk"), snap.get("c_pow"), snap.get("c_use"), gt, fan, g_heat])
            if ct is not None and ct >= self.CPU_STOP:
                self._end("cpu_hot")
            elif gt is not None and gt >= self.GPU_STOP:
                self._end("gpu_hot")
            elif s >= self.DURATION:
                self._end("")
            elif not self.load.running:
                self._end("error")
        except Exception:
            Logger.error("cooling test tick")
            self._end("error")

    def _end(self, reason):
        try:
            self.load.stop()
        except Exception:
            Logger.error("cooling test stop")
        with self.lock:
            self.reason = reason
            self.state = "done" if reason == "" else "stopped"
            self.result = self.summarize(self.name, self.rows, reason)
        if self.result and self.result.get("score") is not None:
            self.save(self.result)

    # ---- the result
    @staticmethod
    def _avg(v):
        v = [x for x in v if x is not None]
        return sum(v) / len(v) if v else None

    @classmethod
    def summarize(cls, name, rows, reason=""):
        """-> {name, when, secs, reason, cpu_max, cpu_end, clk_start, clk_end, clk_drop, pow_avg, fan_max,
        gpu_heat, throttled, score, verdict}. Score / verdict only for a full test with a CPU temperature."""
        col = lambda i, a=0, b=1e9: [r[i] for r in rows if a <= r[0] < b]
        secs = rows[-1][0] if rows else 0
        temps = [x for x in col(1) if x is not None]
        out = {"name": name, "when": time.time(), "secs": round(secs), "reason": reason,
               "cpu_max": max(temps) if temps else None, "cpu_end": cls._avg(col(1, secs - 60)),
               "clk_start": cls._avg(col(2, 5, 35)), "clk_end": cls._avg(col(2, secs - 60)),
               "pow_avg": cls._avg(col(3, secs - 60)), "fan_max": max([x for x in col(6) if x is not None], default=None),
               "gpu_heat": any(col(7)), "clk_drop": None, "throttled": None, "score": None, "verdict": ""}
        if out["clk_start"] and out["clk_end"]:
            out["clk_drop"] = max(0.0, (out["clk_start"] - out["clk_end"]) / out["clk_start"] * 100)
        if not temps:
            out["verdict"] = "no_temp"
            return out
        if reason == "cpu_hot":
            out["score"], out["verdict"], out["throttled"] = 0, "too_hot", True
            return out
        if reason or secs < cls.DURATION - 5:
            out["verdict"] = "stopped"
            return out
        drop = out["clk_drop"] or 0.0
        hot = out["cpu_end"] if out["cpu_end"] is not None else out["cpu_max"]
        out["throttled"] = drop >= 10 and hot >= 85
        # a simple scale from what was measured: the temperature under full load at the end, and how
        # much the clock fell from the start (a chip that holds its clock and stays under 70 °C = 100)
        score = 100 - max(0.0, hot - 70) * 2.5 - drop * 1.5
        out["score"] = int(round(max(0, min(100, score))))
        out["verdict"] = ("good" if out["score"] >= 80 else "ok" if out["score"] >= 60
                          else "hot" if out["score"] >= 40 else "attention")
        return out

    VERDICTS = {
        "good": ("Your cooling is doing well.", "The processor stayed cool enough and kept its speed under a full load."),
        "ok": ("Your cooling is OK.", "It gets warm under a full load, which is common for laptops. Keep the air vents free."),
        "hot": ("Your PC runs hot under a full load.", "Clean the fans and air vents and keep a laptop on a hard surface or a cooling pad."),
        "attention": ("Your cooling needs attention.", "The processor got very hot or slowed itself down. Cleaning the fans and new thermal paste usually help - by a service shop if you are not sure."),
        "too_hot": ("Stopped: the processor reached 95 °C.", "That is too hot. Clean the fans and air vents before a long game; a service shop can renew the thermal paste."),
        "stopped": ("The test was stopped before the end.", "No score: a score needs the full five minutes."),
        "no_temp": ("No processor temperature.", "Lmonitor needs the processor's temperature for this test: run it as administrator (with the PawnIO driver)."),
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
        return {"cpu_end": d("cpu_end"), "cpu_max": d("cpu_max"), "clk_end": d("clk_end"),
                "clk_drop": d("clk_drop"), "score": d("score"), "fan_max": d("fan_max")}
