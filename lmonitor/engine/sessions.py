"""Lmonitor engine - Game sessions: store, analyzer, recorder, view, alerts, baseline, insights, report.

Part of lmonitor.engine (split from engine.py in 1.40.4, nothing changed in behaviour).
No window code lives here."""
import ctypes
import json
import os
import re
import threading
import time
import zlib
from collections import deque
from ctypes import wintypes
import psutil
from lmonitor.engine.base import Logger, Paths, db_open
from lmonitor.engine.readers import BackgroundReader, process_usage
from lmonitor.engine.fps import FpsMonitor
from lmonitor.engine.winapi import WinApi


GENERIC_TITLE = ("client", "launcher", "executable", "application", "bootstrap", "shipping", "win64", "win32",
                 "x64", "binaries", "bin", "game", "launcher")


def program_title(path):
    """The game's own name from its file (1.41.1): the file description ("God of War Ragnarök" for GoWR.exe),
    else the product name, else its folder ("Dying Light" for DyingLightGame.exe) - whichever is a real name and
    not just the file's name again. "" when none is (nothing is made up)."""
    if not path or not os.path.isfile(path):
        return ""
    stem = os.path.splitext(os.path.basename(path))[0]
    norm = lambda s: "".join(ch for ch in (s or "").lower() if ch.isalnum())
    def good(s):
        s = " ".join((s or "").split())
        if not s or len(s) > 60 or norm(s) in (norm(stem), ""):
            return ""
        words = [w for w in s.lower().replace("-", " ").split()]
        if words and all(w in GENERIC_TITLE for w in words):
            return ""
        return s
    vals = {}
    try:
        v = ctypes.windll.version
        size = v.GetFileVersionInfoSizeW(path, None)
        if size:
            buf = ctypes.create_string_buffer(size)
            if v.GetFileVersionInfoW(path, 0, size, buf):
                ptr, n = ctypes.c_void_p(), wintypes.UINT()
                langs = []
                if v.VerQueryValueW(buf, "\\VarFileInfo\\Translation", ctypes.byref(ptr), ctypes.byref(n)) and n.value >= 4:
                    arr = ctypes.cast(ptr, ctypes.POINTER(ctypes.c_uint16))
                    langs = ["%04x%04x" % (arr[i], arr[i + 1]) for i in range(0, n.value // 2, 2)]
                for lang in langs + ["040904b0", "040904e4", "000004b0"]:
                    for key in ("FileDescription", "ProductName"):
                        if key in vals:
                            continue
                        if v.VerQueryValueW(buf, "\\StringFileInfo\\%s\\%s" % (lang, key), ctypes.byref(ptr), ctypes.byref(n)) and n.value:
                            vals[key] = ctypes.wstring_at(ptr, n.value).rstrip("\x00")
    except Exception:
        pass
    desc, prod = good(vals.get("FileDescription")), good(vals.get("ProductName"))
    # "Roblox Game Client": a description that names the program's part, not the game -> the product name
    if desc and any(w in desc.lower().split() for w in ("client", "launcher")) and prod:
        desc = ""
    folder = os.path.basename(os.path.dirname(path))
    if norm(folder) in ("win64", "win32", "x64", "x86", "bin", "binaries", "retail", "game"):
        folder = os.path.basename(os.path.dirname(os.path.dirname(path)))
    folder = good(folder)
    best = desc or prod
    # "DyingLight" in the file, "Dying Light" as the folder: the same name, the folder spells it with spaces
    if best and " " not in best and folder and norm(folder) == norm(best):
        return folder
    return best or folder


_RUN_PATHS = None


def known_program_path(exe):
    """The full path of a program Windows has run (its Program Compatibility Assistant keeps the list in the
    user's registry; only read). For sessions recorded before 1.41.1, whose game name was never read. "" if none."""
    global _RUN_PATHS
    if _RUN_PATHS is None:
        _RUN_PATHS = {}
        import winreg
        # two lists Windows keeps of programs that ran: the compatibility assistant's and the shell's name cache
        for sub in (r"Software\Classes\Local Settings\Software\Microsoft\Windows\Shell\MuiCache",
                    r"Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Compatibility Assistant\Store"):
            try:
                key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, sub)
            except OSError:
                continue
            i = 0
            while True:
                try:
                    name = winreg.EnumValue(key, i)[0]
                except OSError:
                    break
                i += 1
                if name.endswith(".FriendlyAppName"):
                    name = name[:-len(".FriendlyAppName")]
                base = os.path.basename(name).lower()
                if base.endswith(".exe") and ":" in name:
                    _RUN_PATHS[base] = name           # the last one listed (usually the newest install) wins
            winreg.CloseKey(key)
    p = _RUN_PATHS.get((exe or "").lower(), "")
    return p if p and os.path.isfile(p) else ""


def screen_hz():
    """The refresh rate (Hz) of the screen the window in front is on, or None (1.41.0: a cap at it is V-Sync)."""
    try:
        u = ctypes.windll.user32
        h = u.GetForegroundWindow()
        u.MonitorFromWindow.restype = wintypes.HANDLE
        u.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
        mon = u.MonitorFromWindow(h, 2)

        class Mi(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("rc", wintypes.RECT), ("work", wintypes.RECT),
                        ("flags", wintypes.DWORD), ("dev", wintypes.WCHAR * 32)]
        mi = Mi()
        mi.cb = ctypes.sizeof(mi)
        u.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
        if not mon or not u.GetMonitorInfoW(mon, ctypes.byref(mi)):
            return None
        dm = ctypes.create_string_buffer(220)                    # DEVMODEW
        ctypes.memmove(ctypes.addressof(dm) + 68, ctypes.byref(ctypes.c_ushort(220)), 2)     # dmSize
        if not u.EnumDisplaySettingsW(mi.dev, -1, dm):          # ENUM_CURRENT_SETTINGS
            return None
        hz = ctypes.c_uint32.from_buffer(dm, 184).value         # dmDisplayFrequency
        return hz if 20 <= hz <= 1000 else None
    except Exception:
        return None


class SessionStore:
    """Finished game sessions in one small SQLite file in %APPDATA%\\Lmonitor.

    A row holds the summary (JSON) and the samples (compressed JSON). The newest KEEP
    sessions are kept (for the trend over time); only the newest KEEP_SAMPLES keep their
    samples, older ones only the summary - so the file stays small."""
    KEEP = 200
    KEEP_SAMPLES = 60

    def __init__(self, path=None):
        self.path = path or os.path.join(Paths.CFG_DIR, "sessions.db")

    def _con(self):
        return db_open(self.path, "CREATE TABLE IF NOT EXISTS sessions (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                       "game TEXT, start REAL, duration REAL, summary TEXT, samples BLOB)")

    def save(self, summary, samples):
        con = self._con()
        try:
            cur = con.execute(
                "INSERT INTO sessions (game, start, duration, summary, samples)"
                " VALUES (?,?,?,?,?)",
                (summary["game"], summary["start"], summary["duration"],
                 json.dumps(summary),
                 zlib.compress(json.dumps(samples).encode("utf-8"))))
            sid = cur.lastrowid
            con.execute("DELETE FROM sessions WHERE id NOT IN (SELECT id FROM "
                        "sessions ORDER BY start DESC LIMIT ?)", (self.KEEP,))
            con.execute("UPDATE sessions SET samples=NULL WHERE samples IS NOT NULL AND id NOT IN "
                        "(SELECT id FROM sessions ORDER BY start DESC LIMIT ?)", (self.KEEP_SAMPLES,))
            con.commit()
            return sid
        finally:
            con.close()

    def clear_live(self):
        """After a crash a session may still be marked as running: it is not."""
        try:
            con = self._con()
            try:
                for sid, text in con.execute(
                        "SELECT id, summary FROM sessions").fetchall():
                    s = json.loads(text)
                    if s.get("live"):
                        s["live"] = False
                        con.execute("UPDATE sessions SET summary=? WHERE id=?",
                                    (json.dumps(s), sid))
                con.commit()
            finally:
                con.close()
        except Exception:
            Logger.error("session clear_live")

    def rename(self, sid, title):
        """Your own name for a session ("before new driver"); empty = the game's name again."""
        title = " ".join(str(title or "").split())[:60]
        con = self._con()
        try:
            row = con.execute("SELECT summary FROM sessions WHERE id=?", (sid,)).fetchone()
            if row is None:
                return False
            s = json.loads(row[0])
            if title:
                s["title"] = title
            else:
                s.pop("title", None)
            con.execute("UPDATE sessions SET summary=? WHERE id=?", (json.dumps(s), sid))
            con.commit()
            return True
        finally:
            con.close()

    def update(self, sid, summary, samples):
        con = self._con()
        try:
            row = con.execute("SELECT summary FROM sessions WHERE id=?", (sid,)).fetchone()
            if row is not None:                  # renamed while it was still recording: keep the name
                old = json.loads(row[0]).get("title")
                if old and not summary.get("title"):
                    summary = dict(summary, title=old)
            con.execute("UPDATE sessions SET game=?, start=?, duration=?, "
                        "summary=?, samples=? WHERE id=?",
                        (summary["game"], summary["start"], summary["duration"],
                         json.dumps(summary),
                         zlib.compress(json.dumps(samples).encode("utf-8")), sid))
            con.commit()
        finally:
            con.close()

    def samples(self, sid):
        """The readings of one session ({key: [values every 2 s]}), or None (older sessions keep
        only their summary)."""
        try:
            con = self._con()
            try:
                row = con.execute("SELECT samples FROM sessions WHERE id = ?", (sid,)).fetchone()
            finally:
                con.close()
            return json.loads(zlib.decompress(row[0]).decode("utf-8")) if row and row[0] else None
        except Exception:
            Logger.error("session samples")
            return None

    @staticmethod
    def played(sm):
        """1.41.1: one number everywhere. A session that also measured the played time alone (no loading screens, menus or
        alt-tab) is shown with that in the list, the report, the chart, the compare and the share card alike."""
        s = sm.get("smart") if isinstance(sm.get("smart"), dict) else {}
        for k, p in (("avg_fps", "play_avg"), ("low1", "play_low1"), ("low01", "play_low01")):
            if s.get(p) is not None and sm.get(k) is not None:
                sm[k] = s[p]
        return sm

    def list(self):
        """Newest first: [{'id', 'game', 'start', 'duration', 'summary'}]"""
        try:
            con = self._con()
            try:
                rows = con.execute("SELECT id, game, start, duration, summary "
                                   "FROM sessions ORDER BY start DESC").fetchall()
            finally:
                con.close()
        except Exception:
            Logger.error("session list")
            return []
        out = []
        for sid, game, start, dur, text in rows:
            if (game or "").lower() in FpsMonitor.SHELL:     # 1.41.1: LockApp & co. were recorded as games before
                continue
            try:
                out.append({"id": sid, "game": game, "start": start,
                            "duration": dur, "summary": self.played(json.loads(text))})
            except ValueError:
                continue
        return out


    def clear(self):
        con = self._con()
        try:
            con.execute("DELETE FROM sessions")
            con.commit()
            con.execute("VACUUM")
        finally:
            con.close()

    def delete(self, ids):
        con = self._con()
        try:
            con.executemany("DELETE FROM sessions WHERE id=?", [(i,) for i in ids])
            con.commit()
        finally:
            con.close()


class SessionAnalyzer:
    """Turns the samples of one game session into evidence-based findings.

    Nothing is guessed: every finding says what was measured. A high
    temperature alone is never called throttling - the clock must also fall
    while the chip is fully loaded. Missing sensors give "cannot judge"."""
    STEP = 2.0              # seconds between samples
    GPU_HOT, CPU_HOT = 80, 90   # deg C above which a clock drop counts as thermal
    GPU_LOAD, CPU_LOAD = 90, 50
    GPU_DROP, CPU_DROP = 0.10, 0.15
    MIN_SECS = 6            # evidence must last this long
    MIN_FRAMES_LOW1, MIN_FRAMES_LOW01 = 1000, 10000   # frames for a trustworthy 1% / 0.1% low
    HEAVY_CPU, HEAVY_MB = 8.0, 800
    RAM_FULL = 90           # % used: only then a program's memory is worth a word

    @staticmethod
    def vals(xs):
        return [x for x in xs if x is not None]

    @classmethod
    def pct(cls, xs, p):
        xs = sorted(cls.vals(xs))
        return xs[min(len(xs) - 1, int(p / 100 * len(xs)))] if xs else None

    @classmethod
    def avg(cls, xs):
        xs = cls.vals(xs)
        return sum(xs) / len(xs) if xs else None

    @staticmethod
    def mx(xs):
        xs = [x for x in xs if x is not None]
        return max(xs) if xs else None

    @classmethod
    def throttle(cls, use, temp, clk, load_min, hot, drop, label, approx=False):
        """-> {'status', 'text', 'secs', 'base'}  (status: possible / clock_dip /
        hot_no_drop / ok / no_temp / no_clock / few)"""
        if not cls.vals(temp):
            return {"status": "no_temp", "secs": 0, "base": None,
                    "text": f"{label} temperature not available - cannot judge "
                            "throttling"}
        tmax = cls.mx(temp)
        peak = cls.mx(use)
        cool = {"status": "cool", "secs": 0, "base": None,
                "text": f"{label}: max {tmax:.0f} °C, under {hot} °C - thermal "
                        "throttling unlikely" + (f" (load peaked at {peak:.0f} %)"
                                                 if peak is not None else "")}
        loaded = [i for i in range(len(clk)) if clk[i] is not None
                  and use[i] is not None and use[i] >= load_min]
        if not cls.vals(clk):
            return cool if tmax < hot else {
                "status": "no_clock", "secs": 0, "base": None,
                "text": f"{label} clock not available - cannot tell "
                        "throttling from a hot chip"}
        if len(loaded) < 8:
            return cool if tmax < hot else {
                "status": "few", "secs": 0, "base": None,
                "text": f"{label} reached {tmax:.0f} °C but was rarely fully "
                        "loaded - too little data to judge throttling"}
        base = cls.pct([clk[i] for i in loaded], 90)
        lim = base * (1 - drop)
        dips = [i for i in loaded if clk[i] < lim]
        hot_dips = [i for i in dips if temp[i] is not None and temp[i] >= hot]
        note = " (clock reported by Windows - less exact)" if approx else ""
        if len(hot_dips) * cls.STEP >= cls.MIN_SECS:
            s = len(hot_dips) * cls.STEP
            return {"status": "possible", "secs": s, "base": base,
                    "text": f"Possible thermal throttling: {label} clock fell "
                            f"under {lim:.0f} MHz (usual {base:.0f}) for {s:.0f} s"
                            f" while at {hot}+ °C{note}"}
        if len(dips) * cls.STEP >= cls.MIN_SECS:
            s = len(dips) * cls.STEP
            return {"status": "clock_dip", "secs": s, "base": base,
                    "text": f"{label} clock dipped for {s:.0f} s but the chip was"
                            f" under {hot} °C - not thermal (power limit, game "
                            f"load or boost behaviour){note}"}
        if tmax is not None and tmax >= hot:
            return {"status": "hot_no_drop", "secs": 0, "base": base,
                    "text": f"{label} reached {tmax:.0f} °C but its clock did "
                            f"not fall - no evidence of throttling{note}"}
        return {"status": "ok", "secs": 0, "base": base,
                "text": f"{label}: no throttling evidence (max {tmax:.0f} °C, "
                        f"clock stable){note}"}

    @classmethod
    def drops(cls, c, g_base, c_base):
        """Moments where the frame rate fell far below the last minute."""
        fps, n = c["fps"], len(c["fps"])
        flagged = []
        for i in range(n):
            if fps[i] is None:
                continue
            past = cls.vals(fps[max(0, i - 30):i])
            if len(past) < 10:
                continue
            med = sorted(past)[len(past) // 2]
            if med >= 20 and fps[i] < 0.6 * med:
                flagged.append((i, med))
        groups = []
        for i, med in flagged:
            if groups and i - groups[-1][-1][0] <= 5:
                groups[-1].append((i, med))
            else:
                groups.append([(i, med)])
        out = []
        for g in groups:
            i0, i1 = g[0][0], g[-1][0]
            lo = min(c["fps"][i] for i, _ in g)
            med = g[0][1]
            out.append({"at": c["t"][i0] - c["t"][0], "secs": (i1 - i0 + 1) * cls.STEP,
                        "before": med, "low": lo,
                        "cause": cls.cause(c, max(0, i0 - 1), min(n - 1, i1 + 1),
                                           g_base, c_base)})
        out.sort(key=lambda e: e["low"] / e["before"])
        return sorted(out[:30], key=lambda e: e["at"])

    @classmethod
    def cause(cls, c, a, b, g_base, c_base):
        def m(key):
            return cls.avg(c[key][a:b + 1])
        ram, avail = m("ram"), m("avail")
        gt, gk, gu = m("g_temp"), m("g_clk"), m("g_use")
        ct, ck, cu = m("c_temp"), m("c_clk"), m("c_use")
        if (ram is not None and ram >= 90) or (avail is not None and avail < 1.5):
            return "RAM was nearly full"
        if gt is not None and gk and g_base and gt >= cls.GPU_HOT \
                and gk < g_base * (1 - cls.GPU_DROP):
            return "GPU clock fell while hot (possible thermal throttling)"
        if ct is not None and ck and c_base and ct >= cls.CPU_HOT \
                and ck < c_base * (1 - cls.CPU_DROP):
            return "CPU clock fell while hot (possible thermal throttling)"
        if gu is not None and gu >= 95:
            return "GPU was fully loaded (GPU-limited moment)"
        if cu is not None and cu >= 90:
            return "CPU was fully loaded (CPU-limited moment)"
        return "No limit visible in the recorded sensors"

    @classmethod
    def memory(cls, c):
        ram, avail = c["ram"], c["avail"]
        bad = [i for i in range(len(ram)) if (ram[i] is not None and ram[i] >= 90)
               or (avail[i] is not None and avail[i] < 1.5)]
        peak = cls.mx(ram)
        if peak is None:
            return {"status": "unknown", "text": "RAM usage was not recorded"}
        if len(bad) * cls.STEP >= cls.MIN_SECS:
            low = min(cls.vals(avail)) if cls.vals(avail) else None
            extra = f", lowest free {low:.1f} GB" if low is not None else ""
            return {"status": "low", "text": f"Low RAM: {len(bad) * cls.STEP:.0f}"
                    f" s at 90%+ used (peak {peak:.0f}%{extra})"}
        return {"status": "ok", "text": f"RAM was fine (peak {peak:.0f}% used)"}

    @classmethod
    def vram(cls, c):
        used, tot = c["vram"], c["vram_total"]
        fr = [used[i] / tot[i] for i in range(len(used))
              if used[i] is not None and tot[i]]
        if not fr:
            return {"status": "unknown", "text": "VRAM usage not available"}
        full = [f for f in fr if f >= 0.95]
        if len(full) * cls.STEP >= cls.MIN_SECS:
            return {"status": "full", "text": f"VRAM was almost full for "
                    f"{len(full) * cls.STEP:.0f} s (peak {max(fr) * 100:.0f}%) "
                    "- textures may be swapped to RAM"}
        return {"status": "ok", "text": f"VRAM was fine (peak {max(fr) * 100:.0f}%)"}

    HEAVY_DISK = 20.0       # MB/s on average

    @classmethod
    def ram_tight(cls, s):
        """Did the memory really run short in this session (90 %+ used at some moment, or the "low RAM" finding)?"""
        peak = (s.get("ram") or [None, None])[1]
        return s.get("mem_status") == "low" or (peak is not None and peak >= cls.RAM_FULL)

    @classmethod
    def pressed(cls, s):
        """The background apps that really pressured the PC (1.41.1): 8 %+ of the processor or 20 MB/s of disk on
        average over the whole game, or 800 MB+ of memory while the memory ran short. A program that only sits in
        the memory (claude.exe: 0.2 % CPU, 900 MB of a half empty RAM) is not one. Works on older sessions too."""
        tight = cls.ram_tight(s)
        return [a for a in s.get("apps") or [] if (a.get("cpu") or 0) >= cls.HEAVY_CPU or (a.get("disk") or 0) >= cls.HEAVY_DISK
                or (tight and (a.get("mb") or 0) >= cls.HEAVY_MB)]

    @classmethod
    def apps(cls, scans, n_scans, ram_tight=False):
        """scans: {name: [cpu_sum, peak_rss_bytes, disk_MBs_sum]} -> heavy background apps
        (with what made them heavy: processor, disk, or memory while the memory ran short)."""
        out = []
        for name, v in scans.items():
            cpu_sum, rss = v[0], v[1]
            disk = (v[2] if len(v) > 2 else 0.0) / max(1, n_scans)
            cpu = cpu_sum / max(1, n_scans)
            mb = rss / 1024 ** 2
            if cpu >= cls.HEAVY_CPU or disk >= cls.HEAVY_DISK or (ram_tight and mb >= cls.HEAVY_MB):
                out.append({"name": name, "cpu": round(cpu, 1), "mb": round(mb), "disk": round(disk, 1)})
        out.sort(key=lambda a: a["cpu"] * 10 + a["mb"] / 100 + a["disk"] / 2, reverse=True)
        return out[:12]

    @classmethod
    def fade(cls, c):
        """First third against last third of the session: did the frame rate fall while the
        chips got hotter? -> {"fps": % change, "g_temp": °C change, "c_temp": °C change} or None
        (needs 3 minutes with a frame rate)."""
        fps = c.get("fps") or []
        n = len(fps)
        if len([f for f in fps if f]) < 90:
            return None
        a, b = slice(0, n // 3), slice(n - n // 3, n)
        f0, f1 = cls.avg(fps[a]), cls.avg(fps[b])
        if not f0 or f1 is None:
            return None
        out = {"fps": (f1 - f0) / f0 * 100}
        for k in ("g_temp", "c_temp"):
            xs = c.get(k) or []
            t0, t1 = cls.avg(xs[a]), cls.avg(xs[b])
            out[k] = None if t0 is None or t1 is None else t1 - t0
        return out

    LIMIT_MIN = 30          # samples (1 minute) before saying what limited the frame rate

    @classmethod
    def limits(cls, c):
        """Shares of the game time (only moments with a frame rate). None = not measured.
        gpu_full: GPU at 95 %+; gpu_spare: GPU under 75 %; cpu_busy: CPU at 85 %+ while the GPU
        had power to spare; power: the driver said "power limit" while the GPU was busy; thermal (1.41.0):
        the driver said "slowed down by heat" (NVIDIA's clock reasons) while the GPU was busy."""
        n = len(c.get("t", []))
        fps, gu, cu = c.get("fps", [None] * n), c.get("g_use", [None] * n), c.get("c_use", [None] * n)
        pl = c.get("g_plim", [None] * n)
        th = c.get("g_therm", [None] * n)
        idx = [i for i in range(n) if fps[i] is not None and gu[i] is not None]
        out = {"gpu_full": None, "gpu_spare": None, "cpu_busy": None, "power": None, "thermal": None, "samples": len(idx)}
        if len(idx) < cls.LIMIT_MIN:
            return out
        full = [i for i in idx if gu[i] >= 95]
        spare = [i for i in idx if gu[i] < 75]
        out["gpu_full"] = len(full) / len(idx)
        out["gpu_spare"] = len(spare) / len(idx)
        sc = [i for i in spare if cu[i] is not None]
        if sc:
            out["cpu_busy"] = sum(1 for i in sc if cu[i] >= 85) / len(sc)
        busy = [i for i in idx if gu[i] >= 80 and pl[i] is not None]
        if len(busy) >= cls.LIMIT_MIN // 2:
            out["power"] = sum(1 for i in busy if pl[i]) / len(busy)
        hot = [i for i in idx if gu[i] >= 50 and th[i] is not None]
        if len(hot) >= cls.LIMIT_MIN // 2:
            out["thermal"] = sum(1 for i in hot if th[i]) / len(hot)
        return out

    @classmethod
    def summarize(cls, c, meta, frames):
        """c: dict of equal-length lists. meta: names/times. frames: dict with
        count / total_ms / low1 / low01 from PresentMon's frame times."""
        n = len(c["t"])
        approx = bool(meta.get("c_approx"))
        gt = cls.throttle(c["g_use"], c["g_temp"], c["g_clk"], cls.GPU_LOAD,
                          cls.GPU_HOT, cls.GPU_DROP, "GPU")
        ct = cls.throttle(c["c_use"], c["c_temp"], c["c_clk"], cls.CPU_LOAD,
                          cls.CPU_HOT, cls.CPU_DROP, "CPU", approx)
        mem, vr = cls.memory(c), cls.vram(c)
        apps = cls.apps(meta.get("apps", {}), meta.get("scans", 0),
                        cls.ram_tight({"ram": [None, cls.mx(c["ram"])], "mem_status": mem["status"]}))
        events = cls.drops(c, gt["base"], ct["base"])
        finds = []

        def add(sev, title, text):
            finds.append({"sev": sev, "title": title, "text": text})
        for key, title, r in (("gpu", "GPU temperature / clock", gt),
                              ("cpu", "CPU temperature / clock", ct)):
            sev = {"possible": "warn", "clock_dip": "notice", "ok": "ok",
                   "cool": "ok", "hot_no_drop": "notice"}.get(r["status"], "unknown")
            add(sev, title, r["text"])
        add({"low": "warn", "ok": "ok"}.get(mem["status"], "unknown"),
            "RAM", mem["text"])
        add({"full": "notice", "ok": "ok"}.get(vr["status"], "unknown"),
            "VRAM", vr["text"])
        heavy = [a for a in apps]
        if heavy:
            names = ", ".join(a["name"] for a in heavy[:3])
            add("notice", "Background apps",
                f"{len(heavy)} heavy app(s) ran during the game, e.g. {names}")
        else:
            add("ok", "Background apps", "No heavy background apps seen")
        if events:
            worst = min(events, key=lambda e: e["low"] / e["before"])
            add("notice", "Frame-rate drops",
                f"{len(events)} drop(s); worst: {worst['before']:.0f} -> "
                f"{worst['low']:.0f} FPS - {worst['cause']}")
        else:
            add("ok", "Frame-rate drops", "No big frame-rate drops")
        a = cls.avg
        limit = cls.limits(c)
        count = frames.get("count", 0) or 0
        avg_fps = 1000.0 * count / frames["total_ms"] if frames.get("total_ms") else None
        # 1% / 0.1% lows need enough frames to mean something: at least 10 frames in the slice
        low1 = frames.get("low1") if count >= cls.MIN_FRAMES_LOW1 else None
        low01 = frames.get("low01") if count >= cls.MIN_FRAMES_LOW01 else None
        ms = lambda f: 1000.0 / f if f else None
        return {
            "game": meta["game"], "start": meta["start"], "end": meta["end"],
            "duration": meta["end"] - meta["start"], "samples": n,
            "cpu_name": meta.get("cpu_name", ""), "gpu_name": meta.get("gpu_name", ""),
            "avg_fps": avg_fps, "low1": low1, "low01": low01, "frames": count,
            # frame time (ms): average, and the slowest 1 % / 0.1 % of frames
            "ft": [ms(avg_fps), ms(low1), ms(low01)],
            "c_pow": [a(c.get("c_pow", [])), cls.mx(c.get("c_pow", []))],
            "g_pow": [a(c.get("g_pow", [])), cls.mx(c.get("g_pow", []))],
            "plan": meta.get("plan", ""), "driver": meta.get("driver", ""),
            "windows": meta.get("windows", ""), "limit": limit, "fade": cls.fade(c),
            "c_use": [a(c["c_use"]), cls.mx(c["c_use"])],
            "g_use": [a(c["g_use"]), cls.mx(c["g_use"])],
            "ram": [a(c["ram"]), cls.mx(c["ram"])],
            "c_temp": [a(c["c_temp"]), cls.mx(c["c_temp"])],
            "g_temp": [a(c["g_temp"]), cls.mx(c["g_temp"])],
            "c_clk": [a(c["c_clk"]), cls.mx(c["c_clk"])],
            "g_clk": [a(c["g_clk"]), cls.mx(c["g_clk"])],
            "vram_peak": cls.mx(c["vram"]), "vram_total": cls.mx(c["vram_total"]),
            "c_approx": approx, "gpu_status": gt["status"],
            "cpu_status": ct["status"], "mem_status": mem["status"],
            "findings": finds, "drops": events, "apps": apps,
        }


class SessionRecorder:
    """Watches for a game (a program that draws frames in front, seen by
    PresentMon), records it every 2 s and saves a session when it ends.

    Programs that are almost never games (browsers, players) are ignored.
    Sessions shorter than a minute are dropped. step() does one cycle and
    runs in a worker thread, so the window never waits for it."""
    STEP = 2.0
    safe = False            # anti-cheat safe mode: do not look at other programs
    START_AFTER = 6         # s of steady frames before a session starts
    END_AFTER = 20          # s without frames = the game ended
    MIN_SECONDS = 60
    SCAN_EVERY = 3          # background-app scan every N samples (6 s; 1.41.0: was 20 s - a drop's cause needs
                            # the app that was busy at that moment). One Windows call (process_usage).
    CHECKPOINT = 15         # save the running session every N samples (30 s)
    IGNORE = {"lmonitor.exe", "python.exe", "pythonw.exe",     # Lmonitor's own window
              "chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe",
              "vivaldi.exe", "vlc.exe", "mpv.exe", "wmplayer.exe", "spotify.exe",
              "discord.exe", "steamwebhelper.exe", "steam.exe", "obs64.exe",
              "teams.exe", "slack.exe", "code.exe", "devenv.exe", "notepad.exe",
              "lockapp.exe", "logonui.exe",          # 1.41.1: the Windows lock screen was recorded as a game (8 min)
              "searchhost.exe", "startmenuexperiencehost.exe",
              "shellexperiencehost.exe", "taskmgr.exe", "mspaint.exe",
              # 1.41.0: apps whose window keeps redrawing in front (a VPN, chat, music, video, recording)
              # were recorded as a game (Surfshark, 2 min at 42 FPS)
              "surfshark.exe", "nordvpn.exe", "expressvpn.exe", "protonvpn.exe", "protonvpn.client.exe",
              "windscribe.exe", "hotspotshield.exe", "cyberghost.exe", "openvpn-gui.exe", "warp.exe",
              "cloudflare warp.exe", "telegram.exe", "whatsapp.exe", "signal.exe", "ms-teams.exe",
              "zoom.exe", "skype.exe", "spotify.exe", "potplayermini64.exe", "potplayermini.exe",
              "mpc-hc64.exe", "mpc-hc.exe", "mpc-be64.exe", "kmplayer.exe", "gom.exe", "obs32.exe",
              "streamlabs obs.exe", "medal.exe", "nvidia app.exe", "nvidia share.exe",
              "nvcontainer.exe", "nvidia overlay.exe", "msiafterburner.exe", "rtss.exe",
              "epicgameslauncher.exe", "eadesktop.exe", "battle.net.exe", "galaxyclient.exe",
              "ubisoftconnect.exe", "upc.exe", "riotclientservices.exe", "riotclientux.exe",
              "photoshop.exe", "premiere pro.exe", "afterfx.exe", "resolve.exe", "blender.exe",
              "idman.exe", "winrar.exe", "7zfm.exe", "photos.exe", "microsoft.photos.exe",
              "video.ui.exe", "msedgewebview2.exe", "applicationframehost.exe", "systemsettings.exe"} | FpsMonitor.SHELL
    SKIP_APPS = {"system idle process", "system", "registry", "memcompression", "memory compression", "secure system",
                 "presentmon.exe", "lmonitor.exe", "python.exe", "pythonw.exe",
                 "searchindexer.exe", "msmpeng.exe"}
    KEYS = ("t", "fps", "c_use", "c_temp", "c_clk", "c_pow", "g_use", "g_temp", "g_clk",
            "g_pow", "vram", "vram_total", "ram", "avail", "g_plim", "g_therm",
            # 1.41.0 (SessionSmart): the busiest core, the game in front, mains power, the game's disk reads,
            # the median frame time, hitches and frames of the sample, the V-Sync share, the busiest other app
            "core", "fg", "ac", "io", "ft_med", "hitch", "frames", "sync", "bg",
            # frame generation: the RENDERED FPS and the share of generated frames; the PC latency (Reflex)
            "rfps", "gen", "lat",
            # 1.41.1: how evenly the frames came (the middle distance from the sample's median frame time, as a share of it)
            "jit")

    def __init__(self, fps, cpu, gpu, store, enabled=lambda: True):
        self.fps, self.cpu, self.gpu, self.store = fps, cpu, gpu, store
        self.enabled = enabled
        from lmonitor.engine.telemetry import CpuLoad  # a later part: imported when used
        self.load = CpuLoad()
        self.cur = None
        self.cand = None            # (pid, since) while a game is being confirmed
        self.busy = False
        self.version = 0            # +1 whenever a session was saved
        self.last_id = None
        self.procs = {}             # psutil.Process objects (cpu% needs history)
        self._bg = None
        self.extra = lambda: {}     # the backend adds the power plan / graphics driver

    # ---- scheduling
    def tick(self):
        """One cycle on the recorder's own thread (one thread for good: starting a new
        thread every 2 s took 40+ ms each when all cores were busy)."""
        if self.busy:
            return
        self.busy = True
        if self._bg is None:
            self._bg = BackgroundReader(self._run, 2.0, "session recorder")
            self._bg.IDLE = 30.0
        self._bg.poke()

    def _run(self):
        try:
            self.step(time.time())
        except Exception:
            Logger.error("session step")
        finally:
            self.busy = False

    # ---- one cycle
    def step(self, now):
        if not self.enabled() and not self.bench:
            self.cand = None
            if self.cur is not None:
                self.finish(now)
            return
        if self.cur is None:
            self._look_for_game(now)
        else:
            self._sample(now)

    # ---- benchmark: one minute of the game in front, started on request
    BENCH_SECS = 60
    BENCH_START = 3         # s the game must be in front (time to switch back to it)
    BENCH_WAIT = 600        # s to wait for a game before giving up
    bench = None            # None / {"state": "waiting" | "running", "asked": t}
    bench_done = None       # set when one finished: (session id or None, text) - the window takes it

    def start_bench(self, now=None):
        """The user pressed "Run a benchmark": the next game in front is recorded for a minute."""
        now = time.time() if now is None else now
        if self.cur is not None and not self.cur.get("bench"):
            self.finish(now)                 # the normal session so far is kept
        self.cur, self.cand = None, None
        self.bench = {"state": "waiting", "asked": now}
        return True

    def stop_bench(self):
        """Cancel: nothing is saved."""
        if self.cur is not None and self.cur.get("bench"):
            self.cur = None
        self.bench = None

    def _bench_end(self, cur, now):
        cur["bench_left"] = 0
        sid = self._save(cur, now, live=False, bench=True)
        self.cur, self.bench = None, None
        self.bench_done = (sid, "Benchmark finished")

    def _look_for_game(self, now):
        cur = self.fps.current()
        if self.bench and now - self.bench["asked"] > self.BENCH_WAIT:
            self.bench, self.bench_done = None, (None, "Benchmark cancelled: no game was started")
        if cur is None or cur[1].lower() in self.IGNORE:
            self.cand = None
            return
        pid, name = cur
        if self.cand is None or self.cand[0] != pid:
            self.cand = (pid, now)
            return
        wait = self.BENCH_START if self.bench else self.START_AFTER
        if now - self.cand[1] >= wait:
            base = self.fps.counters(pid)
            if base is None:
                return
            self.cand = None
            try:
                psutil.cpu_percent(percpu=True)          # primes the per-core counters
            except Exception:
                pass
            self.cur = {"pid": pid, "name": name, "start": now, "base": base,
                        "normal": self._normal(name), "hz": screen_hz(), "win_t": now, "sync0": None, "io0": None,
                        "title": self._title(pid, name),
                        "phist": [0] * 4001, "pcount": 0, "pms": 0.0,
                        "last": base[:2], "last_frame": now, "n": 0,
                        "c": {k: [] for k in self.KEYS}, "apps": {},
                        "scans": 0, "approx": False, "hist": base[2],
                        "sid": None, "extra": self._extra(), "bench": bool(self.bench),
                        "ptime": self._ptime(pid), "paused": False,
                        "acc": [0, 0.0, [0] * 4001, {}]}
            if self.bench:
                self.bench["state"] = "running"

    PAUSE_MAX = 1800        # s a launch may draw no frames (minimized / alt-tab) and still be the same session

    on_title = None             # the backend keeps a learned game name: on_title(exe, title)

    def _title(self, pid, name):
        """The game's own name from its file, learned once per program (1.41.1)."""
        try:
            t = program_title(psutil.Process(pid).exe())
            if t and self.on_title:
                self.on_title(name, t)
            return t
        except Exception:
            return ""

    def _normal(self, name):
        """This game's normal from its earlier finished sessions (SessionSmart.learn), or None."""
        try:
            rows = sorted((x for x in self.store.list() if (x.get("game") or "").lower() == (name or "").lower()),
                          key=lambda x: x["start"])
            return SessionSmart.learn([x["summary"] for x in rows])
        except Exception:
            Logger.error("session normal")
            return None

    def _more(self, cur, now, f, gu):
        """The 1.41.0 readings of one sample (all cheap; any of them may be None)."""
        out = {"core": None, "fg": None, "ac": None, "io": None, "ft_med": None, "hitch": None, "frames": None,
               "sync": None, "bg": None, "rfps": None, "gen": None, "lat": None, "jit": None}
        try:
            per = psutil.cpu_percent(percpu=True)
            out["core"] = max(per) if per else None
        except Exception:
            pass
        try:
            out["fg"] = WinApi.foreground_pid() == cur["pid"]
        except Exception:
            pass
        try:
            from lmonitor.engine.coolingtest import on_battery     # a later part: imported when used
            b = on_battery()
            out["ac"] = None if b is None else not b
        except Exception:
            pass
        try:
            rb = psutil.Process(cur["pid"]).io_counters().read_bytes
            if cur.get("io0"):
                dt = max(0.5, now - cur["io0"][0])
                out["io"] = round(max(0.0, rb - cur["io0"][1]) / dt / 2 ** 20, 1)
            cur["io0"] = (now, rb)
        except Exception:
            pass
        try:
            w = self.fps.frame_window(cur["pid"], cur["win_t"])
        except Exception:
            w = None
        if w is not None:
            ms = w["ms"]
            cur["win_t"] = w["last"]
            out["frames"] = len(ms)
            rms = w.get("rms") or []
            if w.get("typed") and len(ms) >= 10:
                out["gen"] = round(max(0.0, 1.0 - (w.get("rendered") or 0) / len(ms)), 2)
            # with frame generation on, frame times and hitches are the RENDERED frames' (the game's own pace)
            fg_on = (out["gen"] or 0) >= SessionSmart.GEN_ON and len(rms) >= 5
            if fg_on:
                out["rfps"] = round(1000.0 * len(rms) / sum(rms), 1)
            series = rms if fg_on else ms
            if len(series) >= 10 or (fg_on and len(series) >= 5):
                med = sorted(series)[len(series) // 2]
                out["ft_med"] = round(med, 2)
                out["hitch"] = sum(1 for m in series if m > 2 * med)
                if med > 0:
                    out["jit"] = round(sorted(abs(m - med) for m in series)[len(series) // 2] / med, 4)
            lat = w.get("lat") or []
            if lat:
                out["lat"] = round(sum(lat) / len(lat), 1)
            s0, s1 = cur.get("sync0"), w["sync"]
            if s0 is not None and s1[1] - s0[1] > 0:
                out["sync"] = round((s1[0] - s0[0]) / (s1[1] - s0[1]), 2)
            cur["sync0"] = s1
            # the played frames only (no loading screen, menu or alt-tab): the session's played FPS and lows
            nm = (cur.get("normal") or {}).get("fps")
            out_play = (out["fg"] is not False and f is not None and f >= 5
                        and not (out["io"] is not None and out["io"] >= SessionSmart.LOAD_IO and nm and f < 0.5 * nm)
                        and not (nm and f > SessionSmart.MENU_X * nm and (gu is None or gu < 90)))
            if out_play:
                for m in ms:
                    cur["phist"][min(4000, int(m * 4))] += 1
                cur["pcount"] += len(ms)
                cur["pms"] += sum(ms)
        return out

    @staticmethod
    def _ptime(pid):
        try:
            return psutil.Process(pid).create_time()
        except Exception:
            return None

    def _alive(self, cur):
        """Is the game's process (the same launch, not a new program with a reused number) still there?"""
        try:
            return psutil.pid_exists(cur["pid"]) and (cur.get("ptime") is None
                                                       or abs(self._ptime(cur["pid"]) - cur["ptime"]) < 1)
        except Exception:
            return False

    def _extra(self):
        try:
            return dict(self.extra() or {})
        except Exception:
            Logger.error("session extra")
            return {}

    def _sample(self, now):
        cur, fps = self.cur, self.fps
        if not fps.recent(cur["pid"], self.END_AFTER):
            if cur.get("bench"):             # the game closed before the minute was over
                self.cur, self.bench = None, None
                self.bench_done = (None, "Benchmark stopped: the game was closed before the minute was over")
                return
            # No frames for a while. If the same launch of the game is still running (it was
            # minimized, or you alt-tabbed away) this is NOT the end of the session: nothing is
            # recorded meanwhile and it goes on when the game draws again. Before, every
            # alt-tab of 20 s+ ended the session and coming back made a second one.
            if self._alive(cur) and now - cur["last_frame"] < self.PAUSE_MAX:
                cur["paused"] = True
                return
            self.finish(cur["last_frame"])
            return
        cur["paused"] = False
        c = cur["c"]
        counters = fps.counters(cur["pid"])
        f = None
        if counters is not None and counters[0] < cur["last"][0]:
            # PresentMon forgot the game while it drew nothing and counts from 0 again:
            # keep what was counted so far
            acc, b = cur["acc"], cur["base"]
            acc[0] += cur["last"][0] - b[0]
            acc[1] += cur["last"][1] - b[1]
            acc[2] = [x + y - z for x, y, z in zip(acc[2], cur["hist"], b[2])]
            m0 = b[3] if len(b) > 3 else {}
            for k, v in (cur.get("modes") or {}).items():
                acc[3][k] = acc[3].get(k, 0) + v - m0.get(k, 0)
            cur["base"] = (0, 0.0, [0] * 4001, {})
            cur["last"], cur["hist"], cur["modes"] = (0, 0.0), [0] * 4001, {}
        if counters is not None:
            dc, dms = counters[0] - cur["last"][0], counters[1] - cur["last"][1]
            cur["last"] = counters[:2]
            cur["hist"] = counters[2]   # kept: PresentMon forgets a program 10 s after its last frame
            if len(counters) > 3:
                cur["modes"] = counters[3]
            if dc > 0 and dms > 0:
                f = 1000.0 * dc / dms
                cur["last_frame"] = now
        vm = psutil.virtual_memory()
        ct = cc = cp = None
        try:
            ct, cp, cc, approx = self.cpu.read(True, True, True)
            cur["approx"] = cur["approx"] or approx
        except Exception:
            Logger.error("session cpu")
        gu = gt = gp = gk = mem = None
        try:
            from lmonitor.engine.telemetry import Telemetry  # a later part: imported when used
            gu, gt, gp, gk, mem = self.gpu.read(Telemetry.ALL)
        except Exception:
            Logger.error("session gpu")
        row = {"t": now, "fps": f, "c_use": self.load.read(), "c_temp": ct,
               "c_clk": cc, "c_pow": cp, "g_use": gu, "g_temp": gt, "g_clk": gk, "g_pow": gp,
               "vram": mem[0] if mem else None,
               "vram_total": mem[1] if mem else None,
               "ram": vm.percent, "avail": vm.available / 1024 ** 3,
               "g_plim": getattr(self.gpu, "power_limit", None),
               "g_therm": getattr(self.gpu, "thermal", None)}       # 1.41.0: the driver's own "slowed by heat"
        row.update(self._more(cur, now, f, gu))
        for k in self.KEYS:
            c[k].append(row[k])
        cur["n"] += 1
        if cur["n"] % self.SCAN_EVERY == 1 and not self.safe:
            top = self._scan_apps(cur)
            if top is not None:
                c["bg"][-1] = top               # the busiest other app at this moment ("" = none was busy)
        if cur.get("bench"):
            if now - cur["start"] >= self.BENCH_SECS:
                self._bench_end(cur, now)
            return
        if cur["n"] % self.CHECKPOINT == 0 and now - cur["start"] >= self.MIN_SECONDS:
            self._save(cur, now, live=True)   # visible in the list while playing

    def _scan_apps(self, cur):
        """CPU % (of the whole PC) and memory per program name - from one Windows call
        (process_usage), compared with the previous scan."""
        me = os.getpid()
        per = {}
        ncpu = psutil.cpu_count() or 1
        now = time.monotonic()
        try:
            snap = process_usage()
        except Exception:
            Logger.error("process usage")
            snap = {}
        prev, prev_t = self.procs.get("snap"), self.procs.get("t", now)
        dt = max(1e-3, now - prev_t)
        for pid, row in snap.items():
            name, cpu_t, ws = row[0], row[1], row[2]
            io = row[3] if len(row) > 3 else 0
            name = (name or "").lower()
            if pid in (cur["pid"], me, 0) or not name or name in self.SKIP_APPS:
                continue
            old = prev.get(pid) if prev else None
            cpu = disk = 0.0
            if old is not None and old[0].lower() == name:
                cpu = max(0.0, (cpu_t - old[1]) / 1e7 / dt * 100.0 / ncpu)
                if len(old) > 3:
                    disk = max(0.0, (io - old[3]) / dt / 2 ** 20)     # MB/s
            e = per.setdefault(name, [0.0, 0, 0.0])
            e[0] += cpu
            e[1] += ws
            e[2] += disk
        self.procs = {"snap": snap, "t": now}
        top = None
        if prev:
            busy = [(nm, v[0], v[2]) for nm, v in per.items() if v[0] >= 5.0 or v[2] >= 10.0]
            top = ""
            if busy:
                nm, cpu, disk = max(busy, key=lambda x: max(x[1] / SessionSmart.BG_CPU, x[2] / SessionSmart.BG_DISK))
                top = [nm, round(cpu, 1), round(disk, 1)]
        if cur["n"] > 1:   # the first pass only primes the CPU counters
            cur["scans"] += 1
            for name, (cpu, rss, disk) in per.items():
                e = cur["apps"].setdefault(name, [0.0, 0, 0.0])
                e[0] += cpu
                e[1] = max(e[1], rss)
                if len(e) < 3:
                    e.append(0.0)
                e[2] += disk
        return top

    # ---- end of a session
    def finish(self, end):
        cur, self.cur = self.cur, None
        if cur is None:
            return None
        if end - cur["start"] < self.MIN_SECONDS or cur["n"] < 5:
            return None
        return self._save(cur, end, live=False)

    def _save(self, cur, end, live, bench=False):
        """Write the session so far (a new row, then updates of that row).
        Uses the counters kept at the last sample: PresentMon may already have
        forgotten the program when the game has just closed."""
        b = cur["base"]
        acc = cur.get("acc") or [0, 0.0, [0] * 4001, {}]
        count, ms = acc[0] + cur["last"][0] - b[0], acc[1] + cur["last"][1] - b[1]
        hist = [a + x - y for a, x, y in zip(acc[2], cur["hist"], b[2])]
        frames = {"count": count, "total_ms": ms}
        m0, m1 = (b[3] if len(b) > 3 else {}), cur.get("modes") or {}
        modes = dict(acc[3])
        for k, v in m1.items():
            modes[k] = modes.get(k, 0) + v - m0.get(k, 0)
        modes = {k: v for k, v in modes.items() if v > 0}
        frames.update(FpsMonitor.lows(hist, count))
        meta = {"game": cur["name"], "start": cur["start"], "end": end,
                "c_approx": cur["approx"], "apps": cur["apps"],
                "scans": cur["scans"], "cpu_name": getattr(self.cpu, "name", ""),
                "gpu_name": self.gpu.display_name()}
        meta.update(cur.get("extra") or {})
        summary = SessionAnalyzer.summarize(cur["c"], meta, frames)
        tot = sum(modes.values())
        # how Windows showed the game: a window above a full-screen game (an overlay) can take
        # it out of the fast "independent flip" path - this shows whether that happened
        summary["present_modes"] = {k: round(v / tot, 3) for k, v in modes.items()} if tot else {}
        summary["overlay"] = meta.get("overlay")
        try:                                     # 1.41.0: what limited the game, moment by moment
            smart = SessionSmart.analyze(cur["c"], cur.get("normal"), cur.get("hz"), "rtss.exe" in cur["apps"])
            pc = cur.get("pcount", 0)
            if pc:
                lw = FpsMonitor.lows(cur["phist"], pc)
                smart["play_avg"] = round(1000.0 * pc / cur["pms"], 1) if cur.get("pms") else None
                smart["play_low1"] = round(lw["low1"], 1) if lw["low1"] and pc >= SessionAnalyzer.MIN_FRAMES_LOW1 else None
                smart["play_low01"] = round(lw["low01"], 1) if lw["low01"] and pc >= SessionAnalyzer.MIN_FRAMES_LOW01 else None
            summary["smart"] = smart
        except Exception:
            Logger.error("session smart")
        summary["live"] = live
        summary["benchmark"] = bool(bench)
        try:
            if cur["sid"] is None:
                cur["sid"] = self.store.save(summary, cur["c"])
            else:
                self.store.update(cur["sid"], summary, cur["c"])
        except Exception:
            Logger.error("session save")
            return None
        self.last_id = cur["sid"]
        self.version += 1
        return self.last_id

    def stop(self):
        if self.cur is not None:
            self.finish(time.time())

    # ---- what the window shows
    def status(self):
        """-> (text, recording?)"""
        cur = self.cur
        if self.bench:
            if cur is not None and cur.get("bench"):
                left = max(0, int(self.BENCH_SECS - (time.time() - cur["start"])))
                return f"Benchmark running: {cur['name']} - {left} s left", True
            return "Benchmark: switch to your game - it starts by itself", False
        if not self.enabled():
            return "Session recording is off", False
        if cur is not None:
            s = int(time.time() - cur["start"])
            return (f"Recording {cur['name']}  {s // 3600:d}:{s % 3600 // 60:02d}"
                    f":{s % 60:02d}", True)
        if not self.fps.alive:
            return "The frame counter (PresentMon) is not running", False
        return "Waiting for a game (a program drawing frames in front)", False


class SessionView:
    """Text rows for the Sessions page (same row format as the Hardware page)."""

    @staticmethod
    def clock(sec):
        sec = int(sec)
        return (f"{sec // 3600:d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"
                if sec >= 3600 else f"{sec // 60:d}:{sec % 60:02d}")

    SEV = {"ok": "OK", "notice": "Notice", "warn": "Warning", "unknown": "Unknown"}

    @staticmethod
    def findings(s):
        """The saved findings, with "Background apps" by today's rule (SessionAnalyzer.pressed)."""
        out, heavy = [], SessionAnalyzer.pressed(s)
        for fd in s.get("findings") or []:
            if fd.get("title") == "Background apps":
                fd = {"title": fd["title"], "sev": "notice" if heavy else "ok",
                      "text": "%d heavy app(s) ran during the game, e.g. %s" % (len(heavy), ", ".join(a["name"] for a in heavy[:3]))
                      if heavy else "No heavy background apps seen"}
            out.append(fd)
        return out

    @classmethod
    def measures(cls, s, smart=False):
        """Every measured number of a session for "All measurements" (1.41.1: cards; it was rows of text), without the
        ones the report already shows on top (average FPS, 1% low, hitches, the hottest temperatures):
        {groups: [{title, items: [{label, value, note, frac}]}], checks: [{title, sev, word, text}], apps: [{name, cpu, ram}]}.
        smart: the report has its own drops (SessionSmart). A number that was not measured is left out."""
        def pair(k):
            v = s.get(k) or [None, None]
            return (v[0], v[1]) if isinstance(v, (list, tuple)) and len(v) > 1 else (None, None)

        groups = []

        def group(title, *items):
            items = [x for x in items if x]
            if items:
                groups.append({"title": title, "items": items})

        def item(label, value, note="", frac=None):
            return {"label": label, "value": value, "note": note, "frac": frac}

        def use(label, k):
            a, b = pair(k)
            return None if a is None else item(label, "%.0f%%" % a, "max %.0f%%" % (b if b is not None else a), min(1.0, a / 100))

        def num(label, k, unit):
            a, b = pair(k)
            return None if a is None else item(label, "%.0f %s" % (a, unit), "max %.0f %s" % (b if b is not None else a, unit))

        def temp(label, k):
            a, _ = pair(k)
            return None if a is None else item(label, "%.0f °C" % a, "average")
        ft = list(s.get("ft") or []) + [None] * 3
        group("Frames",
              item("0.1% low", "%.0f" % s["low01"], "FPS") if s.get("low01") else None,
              item("Average frame time", "%.1f ms" % ft[0]) if ft[0] else None,
              item("Slowest 1% of frames", "%.1f ms" % ft[1]) if ft[1] else None,
              item("Slowest 0.1% of frames", "%.1f ms" % ft[2]) if ft[2] else None,
              item("Frames counted", "{:,}".format(int(s["frames"]))) if s.get("frames") else None)
        vp, vt = s.get("vram_peak"), s.get("vram_total")
        group("Load", use("Processor", "c_use"), use("Graphics card", "g_use"), use("Memory (RAM)", "ram"),
              item("Graphics memory", "%.1f GB" % vp, "of %.0f GB at most" % vt, min(1.0, vp / vt)) if vp is not None and vt else None)
        group("Temperature, power and clock",
              temp("Processor temperature", "c_temp"), temp("Graphics card temperature", "g_temp"),
              num("Processor power", "c_pow", "W"), num("Graphics card power", "g_pow", "W"),
              num("Processor clock", "c_clk", "MHz"), num("Graphics card clock", "g_clk", "MHz"))
        modes = sorted((s.get("present_modes") or {}).items(), key=lambda kv: -kv[1])
        group("How it ran",
              item("Power plan", s["plan"]) if s.get("plan") else None,
              item("Graphics driver", str(s["driver"])) if s.get("driver") else None,
              item("Lmonitor overlay", "on" if s["overlay"] else "off") if s.get("overlay") is not None else None,
              item("How Windows showed it", modes[0][0] or "Unknown", "%.0f %% of frames" % (modes[0][1] * 100)) if modes else None)
        checks = []
        for f in cls.findings(s):
            if smart and f.get("title") == "Frame-rate drops":
                continue
            checks.append({"title": f["title"], "sev": f["sev"], "word": cls.SEV.get(f["sev"], "Unknown"), "text": f["text"]})
        apps = [{"name": a["name"], "cpu": "%.1f%%" % (a.get("cpu") or 0),
                 "ram": "%.1f GB" % (a["mb"] / 1024) if (a.get("mb") or 0) >= 1024 else "%d MB" % (a.get("mb") or 0)}
                for a in SessionAnalyzer.pressed(s)]
        return {"groups": groups, "checks": checks, "apps": apps}


class Alerts:
    """Warnings about things that really matter, in plain words - checked on every reading.

    A problem must last a while before it is reported (no warning for one hot second),
    an ongoing problem is reported once, and the same warning comes back at the earliest
    after COOLDOWN seconds and only after the problem had gone away. Only real readings
    are used: a missing sensor never raises (or hides) a warning by guessing."""
    COOLDOWN = 15 * 60
    CLEAR_AFTER = 60            # s the problem must be gone before it counts as over
    KEEP = 20                   # recent warnings kept for the Hardware page

    # key: (seconds it must last, title, what to do)
    RULES = {
        "cpu_hot": (30, "Your processor is running very hot.",
                    "Make sure the air vents are free and the fans are clean. A laptop cools better on a hard surface."),
        "gpu_hot": (30, "Your graphics card is running very hot.",
                    "Make sure the air vents are free and the fans are clean, or lower the graphics settings a little."),
        "gpu_throttle": (5, "Your graphics card is reducing its performance because of high temperature.",
                         "Your games may run slower until it cools down. Clean the fans and vents and give it more air."),
        "cpu_jump": (0, "Your processor heated up very fast without more work to do.",
                     "A fan may have stopped or an air vent may be blocked. Check that the fans are spinning."),
        "gpu_jump": (0, "Your graphics card heated up very fast without more work to do.",
                     "A fan may have stopped or an air vent may be blocked. Check that the fans are spinning."),
        "vram_full": (30, "Your graphics card's memory is almost full.",
                      "The game may stutter. Lower the texture quality in the game's settings."),
        "ram_full": (30, "Your PC is almost out of memory (RAM).",
                     "Close programs you do not need, for example a browser with many tabs."),
        "disk_full": (0, "A drive is almost full.",
                      "Less than a tenth is free. Open Storage to see what can be cleaned."),
        "batt_worn": (0, "Your battery has worn down.",
                      "It holds less than 70% of the charge it held when new. That is normal after a few years."),
        "fps_drop": (3, "Your frame rate dropped a lot.",
                     "Something took the PC's power away from the game. Open Sessions after playing to see what it was."),
    }
    # the tray message is made in Python, so its Persian text lives here (fa.js has the same)
    FA = {
        "cpu_hot": ("پردازنده خیلی داغ شده است.",
                    "مطمئن شو دریچه‌های هوا باز و فن‌ها تمیز هستند. لپ‌تاپ روی سطح سفت بهتر خنک می‌شود."),
        "gpu_hot": ("کارت گرافیک خیلی داغ شده است.",
                    "مطمئن شو دریچه‌های هوا باز و فن‌ها تمیز هستند، یا تنظیمات گرافیک را کمی پایین بیاور."),
        "gpu_throttle": ("کارت گرافیک به‌خاطر دمای بالا کارایی‌اش را کم کرده است.",
                         "تا خنک شود بازی‌ها ممکن است کندتر اجرا شوند. فن‌ها و دریچه‌ها را تمیز کن و جای هوا بده."),
        "cpu_jump": ("پردازنده بدون کار بیشتر، خیلی سریع داغ شد.",
                     "شاید یک فن از کار افتاده یا دریچه‌ی هوا بسته شده است. چرخیدن فن‌ها را بررسی کن."),
        "gpu_jump": ("کارت گرافیک بدون کار بیشتر، خیلی سریع داغ شد.",
                     "شاید یک فن از کار افتاده یا دریچه‌ی هوا بسته شده است. چرخیدن فن‌ها را بررسی کن."),
        "vram_full": ("حافظه‌ی کارت گرافیک تقریباً پر است.",
                      "ممکن است بازی لگ بزند. کیفیت بافت‌ها (Texture) را در تنظیمات بازی پایین بیاور."),
        "ram_full": ("رم کامپیوتر تقریباً پر شده است.",
                     "برنامه‌هایی را که لازم نداری ببند، مثلاً مرورگری با تب‌های زیاد."),
        "disk_full": ("یک درایو تقریباً پر شده است.",
                      "کمتر از یک‌دهم آن خالی است. «ذخیره‌سازی» را باز کن تا ببینی چه چیزی پاک‌شدنی است."),
        "batt_worn": ("باتری فرسوده شده است.",
                      "کمتر از 70% شارژ روز اولش را نگه می‌دارد. بعد از چند سال این عادی است."),
        "fps_drop": ("نرخ فریم خیلی افت کرد.",
                     "چیزی توان کامپیوتر را از بازی گرفت. بعد از بازی در «جلسه‌ها» ببین چه بود."),
    }
    CPU_HOT, GPU_HOT = 96, 88           # °C, held for the rule's time
    JUMP, JUMP_SECS, JUMP_LOAD = 25, 20, 15   # +25 °C within 20 s while the load rose < 15 points ...
    # ... and ending this hot. A laptop processor jumps 20 °C in seconds from a short burst on one
    # core (hardly visible in the total load) - that is normal and gave a false "fan stopped?".
    JUMP_END = {1: 90, 2: 80}                 # °C at the end: processor (index 1), graphics card (2)
    VRAM_FULL, RAM_FULL = 0.95, 92
    # 1.40.0: each kind of warning can be switched off on the Hardware page (settings "alerts_off")
    GROUPS = {"cpu": ("cpu_hot", "cpu_jump"), "gpu": ("gpu_hot", "gpu_throttle", "gpu_jump", "vram_full"),
              "ram": ("ram_full",), "fps": ("fps_drop",), "disk": ("disk_full",), "batt": ("batt_worn",)}
    DISK_FREE, BATT_HEALTH = 0.10, 70    # share of a drive that is free; % of the first charge
    ONCE_A_DAY = ("disk_full", "batt_worn")     # slow things: the same warning at most once a day
    CPU_RANGE, GPU_RANGE = (80, 100), (75, 95)      # °C the user may pick for "very hot"
    FPS_MIN_USUAL, FPS_FALL = 40, 0.5    # usual FPS of the last minute at least 40; now under half

    def __init__(self):
        self.since = {}             # key -> when the condition started
        self.gone = {}              # key -> when it stopped
        self.active = set()         # reported and not over yet
        self.last = {}              # key -> when it was last reported
        self.recent = deque(maxlen=self.KEEP)
        self.hist = deque(maxlen=40)    # (t, c_temp, g_temp, c_use, g_use)
        self.fps_hist = deque(maxlen=120)  # (t, fps of the game in front)
        self.lock = threading.Lock()
        self.pending = []           # new warnings for the window / tray
        self.off = set()            # groups switched off (GROUPS keys)
        self.cpu_hot, self.gpu_hot = self.CPU_HOT, self.GPU_HOT
        self.drive_free = None      # the smallest free share of the inside drives (0..1), None = not read
        self.batt_health = None     # %, None = not reported

    def configure(self, off=(), cpu=None, gpu=None):
        """The user's choices (Hardware page): groups switched off, the "very hot" temperatures."""
        self.off = {g for g in off if g in self.GROUPS}
        if isinstance(cpu, (int, float)) and self.CPU_RANGE[0] <= cpu <= self.CPU_RANGE[1]:
            self.cpu_hot = cpu
        if isinstance(gpu, (int, float)) and self.GPU_RANGE[0] <= gpu <= self.GPU_RANGE[1]:
            self.gpu_hot = gpu

    def _jump(self, now, i_temp, i_use):
        """Temperature rose JUMP °C in JUMP_SECS while the load hardly changed."""
        old = [h for h in self.hist if now - h[0] <= self.JUMP_SECS and h[i_temp] is not None]
        if len(old) < 2:
            return False
        first, last = old[0], old[-1]
        if last[0] - first[0] < 3:
            return False
        rise = last[i_temp] - first[i_temp]
        u0, u1 = first[i_use], last[i_use]
        return (rise >= self.JUMP and last[i_temp] >= self.JUMP_END.get(i_temp, 90)
                and u0 is not None and u1 is not None and abs(u1 - u0) < self.JUMP_LOAD)

    def conditions(self, snap, fps, now, thermal=None):
        """Which problems are there right now. -> set of rule keys"""
        ct, gt = snap.get("c_temp"), snap.get("g_temp")
        cu, gu = snap.get("c_use"), snap.get("g_use")
        self.hist.append((now, ct, gt, cu, gu))
        on = set()
        if ct is not None and ct >= self.cpu_hot:
            on.add("cpu_hot")
        if gt is not None and gt >= self.gpu_hot:
            on.add("gpu_hot")
        if thermal and gu is not None and gu >= 50:
            on.add("gpu_throttle")
        if self._jump(now, 1, 3):
            on.add("cpu_jump")
        if self._jump(now, 2, 4):
            on.add("gpu_jump")
        mem = snap.get("g_mem")
        if mem and mem[1] and mem[0] / mem[1] >= self.VRAM_FULL:
            on.add("vram_full")
        r = snap.get("r_use")
        if r is not None and r >= self.RAM_FULL:
            on.add("ram_full")
        if self.drive_free is not None and self.drive_free < self.DISK_FREE:
            on.add("disk_full")
        if self.batt_health is not None and self.batt_health < self.BATT_HEALTH:
            on.add("batt_worn")
        if fps is not None:
            self.fps_hist.append((now, fps))
            past = [f for t, f in self.fps_hist if 5 < now - t <= 65]
            if len(past) >= 10:
                usual = sorted(past)[len(past) // 2]
                if usual >= self.FPS_MIN_USUAL and fps < usual * self.FPS_FALL:
                    on.add("fps_drop")
        else:
            self.fps_hist.clear()       # no game in front: start again
        return on

    def check(self, snap, fps, now=None, thermal=None):
        """One reading. -> list of new warnings [{key, title, tip, t}]"""
        now = time.time() if now is None else now
        on = self.conditions(snap, fps, now, thermal)
        for g in self.off:
            on.difference_update(self.GROUPS[g])
        new = []
        with self.lock:
            for key in self.RULES:
                if key in on:
                    self.since.setdefault(key, now)
                    self.gone.pop(key, None)
                    hold = self.RULES[key][0]
                    if (key not in self.active and now - self.since[key] >= hold
                            and now - self.last.get(key, -1e12) >= (86400 if key in self.ONCE_A_DAY else self.COOLDOWN)):
                        self.active.add(key)
                        self.last[key] = now
                        a = {"key": key, "title": self.RULES[key][1], "tip": self.RULES[key][2], "t": now}
                        self.recent.appendleft(a)
                        new.append(a)
                else:
                    self.since.pop(key, None)
                    if key in self.active:
                        g = self.gone.setdefault(key, now)
                        if now - g >= self.CLEAR_AFTER:
                            self.active.discard(key)
                            self.gone.pop(key, None)
            self.pending.extend(new)
        return new

    def take(self):
        """New warnings since the last call (the window shows them next to the clock)."""
        with self.lock:
            out, self.pending = self.pending, []
        return out


def windows_build():
    """'26100.2314' (build.update) - to notice a Windows update between two sessions."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion") as k:
            build = str(winreg.QueryValueEx(k, "CurrentBuild")[0])
            try:
                ubr = winreg.QueryValueEx(k, "UBR")[0]
            except OSError:
                ubr = None
        return build + ("." + str(ubr) if ubr is not None else "")
    except Exception:
        return ""


class Baseline:
    """What this PC looked like last time (graphics driver, Windows build, processor,
    graphics card, memory) in %APPDATA%/Lmonitor/baseline.json, and the changes seen since
    (newest 20). Read once a day at most - no background monitoring."""
    KEEP = 20
    KEYS = (("driver", "Graphics driver"), ("windows", "Windows build"), ("cpu", "Processor"),
            ("gpu", "Graphics card"), ("ram_gb", "Memory (RAM)"))

    def __init__(self, path=None):
        self.path = path or os.path.join(Paths.CFG_DIR, "baseline.json")

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except Exception:
            return {}

    def update(self, now_vals, t=None):
        """now_vals: {key: value} (empty values are skipped - unknown is not a change).
        -> the changes found this time [{key, label, before, after, t}]"""
        t = time.time() if t is None else t
        d = self.load()
        base, hist, new = d.get("values") or {}, d.get("changes") or [], []
        for key, label in self.KEYS:
            v = now_vals.get(key)
            if v in (None, ""):
                continue
            old = base.get(key)
            if old not in (None, "") and str(old) != str(v):
                new.append({"key": key, "label": label, "before": old, "after": v, "t": t})
            base[key] = v
        d = {"values": base, "changes": (hist + new)[-self.KEEP:], "t": t}
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(d, f)
            os.replace(tmp, self.path)
        except Exception:
            Logger.error("baseline save")
        return new

    def changes(self, since=None):
        ch = self.load().get("changes") or []
        return [c for c in ch if since is None or c.get("t", 0) >= since]


class CoolingTrend:
    """1.40.4: is this PC's cooling as good as in its first week? (1.41.0: a week, not a month - the
    shortest span with enough settled games on both sides; 6 weeks of waiting was too long.) Dust in the fans and dried thermal
    paste make a laptop slowly hotter - nobody notices from one day to the next.
    Not one game: every game session of 10 minutes or longer is a point (average temperature, load and
    power of the CPU and of the GPU). A recent point is compared with the points of the first week
    at about the SAME power and the SAME load - from ANY game, because the chip does not care which
    game makes the heat; the same watts at a higher temperature means the heat leaves worse. Many such
    comparisons over the last week decide (the middle of them), never one session. The points are
    kept in cooling.json for years (the session file keeps only its newest 200)."""
    KEEP = 3000
    MIN_SECS = 600              # a session of 10 minutes or more (the temperature has settled)
    MIN_USE = {"c": 15, "g": 40}
    EARLY_DAYS = 7              # the first week: from the first point on (1.41.0: was a month)
    RECENT_DAYS = 7             # "now": the last week (was a month)
    NEED_DAYS = 8               # before this much history there is nothing to compare (was 45 days)
    MIN_MATCHED = 4             # recent sessions that found twins in the first week
    MIN_TWINS = 2               # first-month points behind each comparison
    POWER_NEAR = 0.12           # same power: within 12 %
    USE_NEAR = 15               # and the same load: within 15 points
    SAME = 3.0                  # degrees: within this it is "as before"
    CLEAN = 6.0                 # degrees warmer: time to clean the fans

    def __init__(self, path=None):
        self.path = path or os.path.join(Paths.CFG_DIR, "cooling.json")

    @classmethod
    def point(cls, sm):
        """A session summary -> one point, or None (too short, still running, a benchmark)."""
        if sm.get("live") or sm.get("benchmark") or (sm.get("duration") or 0) < cls.MIN_SECS:
            return None
        def part(k, pw):
            t, u, w = (sm.get(k + "_temp") or [None])[0], (sm.get(k + "_use") or [None])[0], (sm.get(pw) or [None])[0]
            if t is None or u is None or u < cls.MIN_USE[k[0]] or (k == "c" and sm.get("c_approx")):
                return None
            return [round(t, 1), round(u, 1), round(w, 1) if w else None]
        c, g = part("c", "c_pow"), part("g", "g_pow")
        if not c and not g:
            return None
        return {"t": round(sm["start"]), "game": (sm.get("game") or "").lower(), "c": c, "g": g}

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
            return [p for p in d.get("points", []) if isinstance(p, dict) and "t" in p]
        except Exception:
            return []

    def merge(self, summaries):
        """Adds the sessions not kept yet (by start time). -> all points, oldest first."""
        pts = self.load()
        have = {p["t"] for p in pts}
        new = [p for p in (self.point(s) for s in summaries) if p and p["t"] not in have]
        if new:
            pts = sorted(pts + new, key=lambda p: p["t"])[-self.KEEP:]
            try:
                os.makedirs(os.path.dirname(self.path), exist_ok=True)
                with open(self.path + ".tmp", "w", encoding="utf-8") as f:
                    json.dump({"points": pts}, f)
                os.replace(self.path + ".tmp", self.path)
            except Exception:
                Logger.error("cooling save")
        return pts

    @classmethod
    def _twin(cls, r, e):
        """Same power (within 12 %) and the same load (within 15 points); without a power reading
        on either side only the load, closer (within 8 points)."""
        if r[2] and e[2]:
            return abs(r[2] - e[2]) <= cls.POWER_NEAR * max(r[2], e[2]) and abs(r[1] - e[1]) <= cls.USE_NEAR
        return abs(r[1] - e[1]) <= 8

    @staticmethod
    def _med(xs):
        xs = sorted(xs)
        n = len(xs)
        return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2

    @classmethod
    def part(cls, pts, key, now):
        """-> {status: none / learning / same / warmer / cooler, diff, matched, games, days}"""
        mine = [p for p in pts if p.get(key)]
        if not mine:
            return {"status": "none", "matched": 0, "days": 0, "games": 0}
        first = mine[0]["t"]
        days = (now - first) / 86400
        early_end = first + cls.EARLY_DAYS * 86400
        early = [p for p in mine if p["t"] <= early_end]
        recent = [p for p in mine if p["t"] >= now - cls.RECENT_DAYS * 86400 and p["t"] > early_end]
        diffs, games = [], set()
        for r in recent:
            twins = [e[key][0] for e in early if cls._twin(r[key], e[key])]
            if len(twins) >= cls.MIN_TWINS:
                diffs.append(r[key][0] - cls._med(twins))
                games.add(r["game"])
        out = {"matched": len(diffs), "games": len(games), "days": int(days),
               "early_n": len(early), "recent_n": len(recent)}
        if days < cls.NEED_DAYS or len(diffs) < cls.MIN_MATCHED:
            out["status"] = "learning"
            return out
        d = cls._med(diffs)
        out["diff"] = round(d, 1)
        out["status"] = "same" if abs(d) < cls.SAME else ("warmer" if d > 0 else "cooler")
        return out

    def update(self, summaries, now=None):
        """-> {cpu: part(), gpu: part(), points: n, need_days}"""
        now = time.time() if now is None else now
        pts = self.merge(summaries)
        return {"cpu": self.part(pts, "c", now), "gpu": self.part(pts, "g", now), "points": len(pts),
                "need_days": self.NEED_DAYS, "clean": self.CLEAN}

    @classmethod
    def insight(cls, st):
        """A Home insight when a part runs clearly warmer than in its first week, else None."""
        hot = [(n, st[k]["diff"]) for k, n in (("cpu", "processor"), ("gpu", "graphics card"))
               if (st.get(k) or {}).get("status") == "warmer" and st[k]["diff"] >= cls.CLEAN]
        if not hot:
            return None
        name, d = max(hot, key=lambda x: x[1])
        return {"sev": "notice", "text": "Your %s runs about %d° hotter than in its first week." % (name, round(d)),
                "why": "At the same power and load. Cleaning the fans usually helps.",
                "go": "Hardware", "icon": "fan"}


class Insights:
    """The few most important things right now, in plain words, each with its reason.
    Built only from what Lmonitor already measured (sessions, warnings, PC check, the
    baseline). Nothing is said without data behind it; a change is never called the cause
    of another one."""
    MAX = 4
    SEV = {"warn": 0, "notice": 1, "info": 2, "ok": 3}

    @staticmethod
    def comparable(xs):
        return [x for x in xs if not x.get("live") and not x.get("benchmark") and x.get("avg_fps")
                and (x.get("duration") or 0) >= SessionReport.MIN_COMPARE_SECS]

    @classmethod
    def change_effect(cls, sessions, t, label):
        """Average FPS of each game before / after the moment `t` (a driver / Windows change),
        only games with comparable sessions on both sides. -> [{name, d (% FPS), before, after (sessions)}]"""
        out, by = [], {}
        for s in sessions:
            by.setdefault((s.get("game") or "").lower(), []).append(s)
        med = lambda xs: sorted(xs)[len(xs) // 2]
        for game, xs in by.items():
            xs = cls.comparable(xs)
            before = [x["avg_fps"] for x in xs if x["start"] < t][-5:]
            after = [x["avg_fps"] for x in xs if x["start"] >= t][:5]
            if not before or not after:
                continue
            out.append({"name": xs[0].get("display") or xs[0]["game"], "d": (med(after) - med(before)) / med(before) * 100,
                        "before": len(before), "after": len(after)})
        return out

    @classmethod
    def build(cls, sessions, changes, alerts=(), scan_issues=None, now=None):
        """sessions: summaries (oldest first, with "display" = the name shown).
        changes: Baseline changes. alerts: recent warnings. -> [{sev, text, why}]"""
        now = time.time() if now is None else now
        out = []
        def add(sev, text, why=""):
            if not any(o["text"] == text for o in out):
                out.append({"sev": sev, "text": text, "why": why})
        for a in alerts:
            if now - a.get("t", 0) <= 86400:
                add("warn", a["title"], "Warned at %s." % time.strftime("%H:%M", time.localtime(a["t"])))
        done = [s for s in sessions if not s.get("live")]
        # what changed on this PC (last 14 days) - and what happened to the games since
        for c in changes:
            if now - c.get("t", 0) > 14 * 86400:
                continue
            # 1.41.1: short items, one line each: the change itself, then each game that runs differently since then
            add("info", "%s changed." % c["label"], "%s -> %s" % (c["before"], c["after"]))
            if c["key"] in ("driver", "windows"):
                for e in [e for e in cls.change_effect(done, c["t"], c["label"]) if abs(e["d"]) >= SessionReport.SAME_FPS][:2]:
                    add("notice", "%s: about %.0f %% %s FPS than before." % (e["name"], abs(e["d"]), "more" if e["d"] > 0 else "less"),
                        "Since the %s change: %d session(s) before, %d after. It can have another cause."
                        % ("driver" if c["key"] == "driver" else "Windows", e["before"], e["after"]))
        # the latest game against its own usual
        if done:
            last = done[-1]
            same = [x for x in done[:-1] if (x.get("game") or "").lower() == (last.get("game") or "").lower()]
            name = last.get("display") or last.get("game")
            for t in SessionReport.trend(last, same):
                if t["better"] is None:
                    continue
                if t["label"] == "Average FPS":
                    add("ok" if t["better"] else "notice",
                        "%s ran %s than in your earlier sessions." % (name, "better" if t["better"] else "worse"),
                        "Average FPS %s." % t["text"])
                if t["label"] == "GPU hottest" and not t["better"]:
                    add("notice", "Your graphics card got hotter than usual in %s." % name, "Hottest point %s." % t["text"])
                if t["label"] == "CPU hottest" and not t["better"]:
                    add("notice", "Your processor got hotter than usual in %s." % name, "Hottest point %s." % t["text"])
            vp, vt = last.get("vram_peak"), last.get("vram_total")
            if vp and vt and vp / vt >= 0.9:
                add("notice", "Graphics memory was almost full in %s." % name,
                    "Peak %.1f of %.1f GB. Lower texture quality if the game stutters." % (vp, vt))
            for n in SessionReport.noticed(last):
                if n["sev"] == "warn":
                    add("warn", n["text"], "In your last session of %s." % name)
        if scan_issues:
            for i in scan_issues:
                if i.get("id") in ("ev_kernel41", "ev_bugcheck") and i.get("sev") in ("warn", "notice"):
                    add("notice", i["title"], (i.get("evidence") or [""])[0])
        if not out:
            if done:
                add("ok", "Your system has been running normally.",
                    "No warnings, no changes and your games run as usual.")
            else:
                add("info", "Lmonitor is still learning your PC.",
                    "Play a game for a minute or longer: its numbers become the usual to compare with.")
        out.sort(key=lambda o: cls.SEV.get(o["sev"], 9))
        return out[:cls.MAX]


class SessionSmart:
    """What limited a game, moment by moment (1.41.0) - worked out by itself from the samples (every 2 s).

    Each sample gets one state:
      pause    - the game was not in front (alt-tab, minimized) or drew no frames;
      loading  - a loading screen: almost no frames, or the game reading a lot from the disk while its
                 frame rate is far under its usual;
      menu     - a menu / lobby: a frame rate far over the game's usual;
      thermal  - the graphics driver said "slowed by heat", or the processor's clock fell while it was hot;
      power    - the graphics driver said "power limit", or the laptop ran on its battery;
      cap      - the frame rate sat at a level it never went over (an FPS limit or V-Sync) while the
                 graphics card and the busiest core had power to spare;
      gpu      - the graphics card at 95 %+;
      cpu      - the BUSIEST processor core at 90 %+ while the graphics card waited (a game that leans on
                 one or two threads shows only ~20 % on the processor's average);
      other    - none of those (a mix, or something the sensors do not see).
    pause / loading / menu are left out of every number below (the "played" samples).

    A drop is a played moment under 75 % of the reference: the cap when the game was held at one, else
    this game's normal learned from its earlier sessions (else this session's own middle frame rate).
    Never "under the last minute": a game that is slow all along has no drops, it has a limit.
    Each drop gets the most likely cause the sensors show, with how sure it is (high / medium), or "cause
    not visible in the sensors" - never a guess. A hitch is a frame over twice the frame time of the
    frames around it; they are given per minute of play. Only reads: nothing is ever changed.

    Frame generation (PresentMon's FrameType): where a quarter or more of the frames are generated, limits, caps,
    drops and hitches are worked out on the RENDERED frames (the game's own pace) and both numbers are kept
    ("120 FPS, 60 rendered"). A cap just under the screen's refresh rate (NVIDIA Reflex / VRR keep the frame rate
    there, e.g. 138 on a 144 Hz screen) is a cap ("vrr"), never a drop. The PC latency, where the game reports it
    (Reflex), is averaged over the played time."""
    VERSION = 2                 # 2 (1.41.1): the cap's source, the readings at the cap, the limiter by name
    STEP = 2.0
    STATES = ("cap", "gpu", "cpu", "power", "thermal", "loading", "menu", "pause", "other")
    LEFT_OUT = ("loading", "menu", "pause")
    MIN_PLAY = 15               # played samples (30 s) before anything is said
    CAP_SHARE = 0.25            # share of the played time on one level to call it a cap
    CAP_TOL = 0.04              # within 4 % of the level
    CAP_ABOVE = 0.08            # at most this share of the time over the level (a cap is a ceiling)
    DROP = 0.75                 # under 75 % of the reference
    SETTLE = 10                 # s at the start of a session in which no drop is counted
    GEN_ON = 0.25               # a quarter of the frames generated (DLSS / FSR / XeSS frame generation, AFMF): it is on
    LOAD_IO = 40.0              # MB/s the game reads from the disk: loading
    MENU_X = 2.2                # times the usual frame rate: a menu
    BG_CPU, BG_DISK = 15.0, 30.0    # a background app this busy (% of the PC / MB/s) at a drop
    GPU_FULL, GPU_WAIT = 95, 85
    CORE_FULL = 90
    HOT_C, CLK_FALL = 90, 0.15
    EVEN = 0.012                # frames this even (the middle distance from the median): a driver / RTSS limiter paces them
    BG_SHARE = 0.4              # a busy background app in this share of the app scans: it is the limiter
    FREE_SHARE = 0.3            # held at a cap for less than this share: a session that shows what the PC can do
    ROOM = 1.15                 # the PC could do this much more than the cap: worth saying

    # ---- the texts (English, Persian): engine-made sentences carry both languages
    T = {
        "thermal_drv": ("The graphics driver slowed the card down because of heat.", "درایور گرافیک کارت را به خاطر گرما کند کرد."),
        "thermal_cpu": ("The processor's clock fell while it was hot.", "فرکانس پردازنده وقتی داغ بود پایین آمد."),
        "battery": ("The laptop ran on its battery: Windows held its power back.", "لپ‌تاپ با باتری کار می‌کرد و ویندوز توانش را محدود کرد."),
        "power_drv": ("The graphics card hit its power limit.", "کارت گرافیک به سقف توانش رسید."),
        "ram": ("The memory (RAM) was almost full.", "حافظه‌ی رم تقریباً پر بود."),
        "bg": ("%s took %s at that moment.", "%s در همان لحظه %s مصرف کرد."),
        "stream": ("The game was reading a lot from the disk (loading a new area).", "بازی داشت از دیسک زیاد می‌خواند (بارگذاری یک بخش تازه)."),
        "vram": ("The graphics card's memory was almost full.", "حافظه‌ی کارت گرافیک تقریباً پر بود."),
        "cpu": ("The busiest processor core was at its limit while the graphics card waited.", "شلوغ‌ترین هسته‌ی پردازنده به سقف رسیده بود و کارت گرافیک منتظر ماند."),
        "gpu": ("The graphics card was at full load: a heavier scene.", "کارت گرافیک با تمام توان کار می‌کرد: صحنه سنگین‌تر بود."),
        "unknown": ("Cause not visible in the sensors.", "علت در حسگرها دیده نمی‌شود."),
    }
    TIPS = {
        "thermal_drv": ("Run Tools > Cooling test and clean the fans and air vents.", "ابزارها > آزمون خنک‌کننده را اجرا کن و فن‌ها و دریچه‌ها را تمیز کن."),
        "thermal_cpu": ("Run Tools > Cooling test and clean the fans and air vents.", "ابزارها > آزمون خنک‌کننده را اجرا کن و فن‌ها و دریچه‌ها را تمیز کن."),
        "battery": ("Plug the laptop in and choose a performance mode.", "لپ‌تاپ را به برق بزن و یک حالت پرقدرت انتخاب کن."),
        "power_drv": ("On a laptop: plug in and choose a performance mode.", "در لپ‌تاپ: به برق بزن و یک حالت پرقدرت انتخاب کن."),
        "ram": ("Close programs you do not need before playing.", "پیش از بازی برنامه‌هایی را که لازم نداری ببند."),
        "bg": ("Close %s before playing.", "پیش از بازی %s را ببند."),
        "stream": ("The game loads faster from an SSD.", "بازی از روی SSD سریع‌تر بارگذاری می‌شود."),
        "vram": ("Lower the texture quality.", "کیفیت بافت‌ها (Texture) را پایین بیاور."),
        "cpu": ("Lower processor-heavy settings: view distance, crowds, physics, shadows.", "تنظیمات سنگین برای پردازنده را پایین بیاور: فاصله‌ی دید، جمعیت، فیزیک، سایه‌ها."),
        "gpu": ("Lower graphics settings or the resolution for steadier FPS.", "برای FPS یکنواخت‌تر تنظیمات گرافیک یا رزولوشن را پایین بیاور."),
        "unknown": ("", ""),
        "cap": ("Want more FPS? Raise the game's frame limit%s.", "FPS بیشتر می‌خواهی؟ سقف فریم بازی را بالا ببر%s."),      # 1.41.1: the cap itself is said once, in the sentence on top
    }

    @staticmethod
    def col(c, k, n):
        v = c.get(k)
        return v if isinstance(v, list) and len(v) == n else [None] * n

    @staticmethod
    def _med(xs):
        xs = sorted(x for x in xs if x is not None)
        return xs[len(xs) // 2] if xs else None

    # ---- each game's normal, from its earlier sessions
    @classmethod
    def learn(cls, summaries):
        """summaries: the earlier finished sessions of ONE game, oldest first -> {"fps", "ft", "n"} or None
        (fewer than two sessions with a frame rate). Played numbers where known, else the plain average."""
        fps = []
        for s in summaries[-10:]:
            if s.get("live"):
                continue
            sm = s.get("smart") or {}
            v = sm.get("play_rfps") or sm.get("play_fps") or s.get("avg_fps")      # rendered FPS where frame generation was on
            if v:
                fps.append(v)
        if len(fps) < 2:
            return None
        m = cls._med(fps)
        # free: the same from the sessions that no cap held (1.41.1): the only fair normal for one without a cap
        free = cls.usual([(s.get("smart") or {}).get("play_rfps") or (s.get("smart") or {}).get("play_fps")
                          for s in summaries[-10:] if not s.get("live") and cls.held(s.get("smart")) is False])
        return {"fps": round(m, 1), "ft": round(1000.0 / m, 2), "n": len(fps), "free": free["fps"] if free else None}

    @staticmethod
    def held(smart):
        """Was this session held at an FPS cap? None = not known (it was never worked out)."""
        main = (smart or {}).get("main")
        return None if not main else main == "cap"

    @classmethod
    def usual(cls, fps):
        """The middle of some sessions' frame rates: {"fps", "n"}, or None with fewer than two."""
        fps = [v for v in fps if v]
        return {"fps": round(cls._med(fps), 1), "n": len(fps)} if len(fps) >= 2 else None

    # ---- the cap
    @classmethod
    def find_cap(cls, fps, idx, gu, core, sync, hz):
        """A level the frame rate sat at and never went over -> {"fps", "kind": vsync / limit} or None."""
        v = sorted(fps[i] for i in idx)
        if len(v) < cls.MIN_PLAY:
            return None
        import bisect
        best, bn = None, 0
        for x in v[len(v) // 4:]:                       # a cap is near the top: look from the lower quarter up
            a = bisect.bisect_left(v, x * (1 - cls.CAP_TOL))
            b = bisect.bisect_right(v, x * (1 + cls.CAP_TOL))
            if b - a > bn:
                best, bn = x, b - a
        if best is None or bn / len(v) < cls.CAP_SHARE:
            return None
        lvl = cls._med([f for f in v if abs(f - best) <= best * cls.CAP_TOL])
        above = sum(1 for f in v if f > lvl * (1 + cls.CAP_TOL)) / len(v)
        # held there for most of the session: a while over it is another cap, changed on the way (1.41.1)
        if above > (0.2 if bn / len(v) >= 0.7 else cls.CAP_ABOVE):
            return None
        at = [i for i in idx if abs(fps[i] - lvl) <= lvl * cls.CAP_TOL]
        g = cls._med([gu[i] for i in at])
        k = cls._med([core[i] for i in at])
        if (g is not None and g >= cls.GPU_FULL) or (k is not None and k >= 97):
            return None                                 # a plateau where the hardware was full: a limit, not a cap
        sy = [sync[i] for i in at if sync[i] is not None]
        vs = bool(sy) and sum(sy) / len(sy) >= 0.5                 # PresentMon: shown with V-Sync
        near_hz = bool(hz) and any(abs(lvl - hz / d) <= hz / d * 0.03 for d in (1, 2))
        # V-Sync holds the frame rate at the screen's rate or a whole part of it; synced frames at another level (60 on a
        # 144 Hz screen) come from a limiter with V-Sync on beside it (1.41.1)
        vs = vs and (not hz or any(abs(lvl - hz / d) <= hz / d * 0.03 for d in (1, 2, 3, 4)))
        # NVIDIA Reflex / G-Sync / FreeSync keep the frame rate a little under the screen's rate (138 at 144 Hz)
        vrr = bool(hz) and hz * 0.93 <= lvl <= hz * 0.99
        kind = "vsync" if vs or (not sy and near_hz and not vrr) else "vrr" if vrr else "limit"
        return {"fps": round(lvl), "kind": kind}

    # ---- the whole session
    @classmethod
    def analyze(cls, c, normal=None, hz=None, rtss=False):
        """c: the session's samples ({key: [values]}); normal: learn() of this game's earlier sessions;
        hz: the screen's refresh rate; rtss: RivaTuner (a frame limiter) ran beside the game. -> the smart summary (small: saved with the session)."""
        n = len(c.get("t") or [])
        col = lambda k: cls.col(c, k, n)
        t, shown, gu, cu = col("t"), col("fps"), col("g_use"), col("c_use")
        # frame generation: the analysis follows the RENDERED frames; the shown FPS is kept beside it
        rfps, gen, latc = col("rfps"), col("gen"), col("lat")
        fg_i = [i for i in range(n) if gen[i] is not None and gen[i] >= cls.GEN_ON and rfps[i]]
        fgen = len(fg_i) >= max(5, 0.3 * len([x for x in shown if x]))
        fps = [rfps[i] if fgen and rfps[i] else shown[i] for i in range(n)]
        core = [k if k is not None else u for k, u in zip(col("core"), cu)]       # older sessions: the average
        fg, ac, io, hitch = col("fg"), col("ac"), col("io"), col("hitch")
        ftm, sync = col("ft_med"), col("sync")
        plim, therm = col("g_plim"), col("g_therm")
        ct, ck = col("c_temp"), col("c_clk")
        ram, avail, vram, vtot, bg = col("ram"), col("avail"), col("vram"), col("vram_total"), col("bg")
        out = {"v": cls.VERSION, "hz": hz, "normal": normal, "cap": None, "play_fps": None, "play_ft": None,
               "fgen": fgen, "play_rfps": None, "lat_ms": None,
               "play_secs": 0, "left_out_secs": 0, "ref": None, "ref_kind": None, "hitches_pm": None,
               "share": {}, "drops": [], "timeline": [], "verdict": None, "main": None,
               "cap_src": None, "cap_g": None, "cap_k": None, "lim": None,
               "by_core": any(k is not None for k in col("core"))}         # else only the average of all cores is known
        if n < 3:
            return out
        # 1. what is not play
        cand = [i for i in range(n) if fps[i] is not None and fps[i] >= 5 and fg[i] is not False]
        own = cls._med([fps[i] for i in cand])
        usual = (normal or {}).get("fps") or own
        state = [None] * n
        for i in range(n):
            f = fps[i]
            if fg[i] is False or f is None:
                state[i] = "pause"
            elif f < 5 or (io[i] is not None and io[i] >= cls.LOAD_IO and usual and f < 0.5 * usual):
                state[i] = "loading"
            elif usual and f > cls.MENU_X * usual and (gu[i] is None or gu[i] < 90):
                state[i] = "menu"
        play = [i for i in range(n) if state[i] is None]
        # 2. the cap, then what limited each played moment
        cap = cls.find_cap(fps, play, gu, core, sync, hz)
        loaded = [ck[i] for i in play if ck[i] is not None and cu[i] is not None and cu[i] >= 50]
        c_base = sorted(loaded)[int(len(loaded) * 0.9)] if len(loaded) >= 8 else None
        for i in play:
            f = fps[i]
            hot_cpu = (ct[i] is not None and ct[i] >= cls.HOT_C and c_base and ck[i] is not None
                       and ck[i] < c_base * (1 - cls.CLK_FALL))
            if therm[i] or hot_cpu:
                state[i] = "thermal"
            elif ac[i] is False or (plim[i] and (gu[i] or 0) >= 80):
                state[i] = "power"
            elif cap and abs(f - cap["fps"]) <= cap["fps"] * cls.CAP_TOL:
                state[i] = "cap"
            elif gu[i] is not None and gu[i] >= cls.GPU_FULL:
                state[i] = "gpu"
            elif core[i] is not None and core[i] >= cls.CORE_FULL and (gu[i] is None or gu[i] < cls.GPU_WAIT):
                state[i] = "cpu"
            else:
                state[i] = "other"
        out["play_secs"] = round(len(play) * cls.STEP)
        out["left_out_secs"] = round((n - len(play)) * cls.STEP)
        out["timeline"] = cls.runs(state, t)
        if len(play) < cls.MIN_PLAY:
            return out
        pf = cls._med([fps[i] for i in play])
        out["play_fps"] = round(cls._med([shown[i] for i in play if shown[i]]) or pf, 1)
        if fgen:
            out["play_rfps"] = round(pf, 1)
        lv = [latc[i] for i in play if latc[i] is not None]
        if len(lv) >= 5:
            out["lat_ms"] = round(sum(lv) / len(lv), 1)
        ft = cls._med([ftm[i] for i in play])
        out["play_ft"] = round(ft, 2) if ft else round(1000.0 / pf, 2)
        if cap and fgen:                                # the cap as it shows on the screen too
            at = [i for i in play if abs(fps[i] - cap["fps"]) <= cap["fps"] * cls.CAP_TOL and shown[i]]
            cap["shown"] = round(cls._med([shown[i] for i in at]) or cap["fps"])
        out["cap"] = cap
        if cap:                                         # the load at the cap, and whose cap it looks like
            at = [i for i in play if abs(fps[i] - cap["fps"]) <= cap["fps"] * cls.CAP_TOL]
            out["cap_g"], out["cap_k"] = cls._med([gu[i] for i in at]), cls._med([core[i] for i in at]) if out["by_core"] else None
            out["cap_src"] = cls.cap_source(cap, cls._med([col("jit")[i] for i in at]), rtss)
        share = {}
        for i in play:
            share[state[i]] = share.get(state[i], 0) + 1
        out["share"] = {k: round(v / len(play), 3) for k, v in share.items()}
        hs = [hitch[i] for i in play if hitch[i] is not None]
        if len(hs) >= cls.MIN_PLAY:
            out["hitches_pm"] = round(sum(hs) / (len(hs) * cls.STEP / 60.0), 2)
        # 3. drops: under 75 % of the cap / this game's normal
        if cap and share.get("cap", 0) / len(play) >= 0.5:
            ref, kind = cap["fps"], "cap"
        elif normal and normal.get("free", normal.get("fps")):     # (no "free": saved by an older version)
            ref, kind = normal.get("free", normal["fps"]), "normal"
        else:
            ref, kind = pf, "session"
        out["ref"], out["ref_kind"] = round(ref, 1), kind
        t0 = t[0] or 0
        # the first seconds are left out: the game is still settling in
        # ... and so are the last ones (1.41.1): quitting the game is not a drop
        t1 = t[-1] or t0
        low = [i for i in play if fps[i] < ref * cls.DROP and (t[i] or t0) - t0 >= cls.SETTLE and t1 - (t[i] or t1) >= cls.SETTLE]
        groups = []
        for i in low:
            if groups and i - groups[-1][-1] <= 2:
                groups[-1].append(i)
            else:
                groups.append([i])
        drops = []
        for g in groups:
            a, b = g[0], g[-1]
            cause, conf, extra = cls.cause(range(max(0, a - 1), b + 1), a, b, state, gu, core, ac, plim, therm, ct, ck,
                                           c_base, ram, avail, vram, vtot, io, bg)
            text = cls.T[cause]
            tip = cls.TIPS[cause]
            if cause == "bg":
                text = (text[0] % (extra["name"], extra["what_en"]), text[1] % (extra["name"], extra["what_fa"]))
                tip = (tip[0] % extra["name"], tip[1] % extra["name"])
            drops.append({"at": round((t[a] or t0) - t0), "secs": round((b - a + 1) * cls.STEP),
                          "ref": round(ref), "low": round(min(fps[i] for i in g)), "cause": cause, "conf": conf,
                          "text": [text[0], text[1]], "tip": [tip[0], tip[1]]})
        drops.sort(key=lambda d: d["low"] / max(1, d["ref"]))
        out["drops"] = sorted(drops[:30], key=lambda d: d["at"])
        out["main"] = max(share, key=share.get)
        out["lim"] = cls.limiter(out, play, state, gu, core, out["by_core"], ct, ck, c_base, ac, therm, bg)
        out["verdict"] = cls.verdict(out)
        return out

    @classmethod
    def cap_source(cls, cap, jit, rtss=False):
        """Whose limit a cap looks like: "vsync" / "vrr" (known from PresentMon and the screen), "rtss" / "driver"
        (very even frames: they are paced outside the game), "game" (less even), None (older session: not measured)."""
        if cap["kind"] != "limit":
            return cap["kind"]
        if jit is None:
            return None
        return ("rtss" if rtss else "driver") if jit <= cls.EVEN else "game"

    @classmethod
    def limiter(cls, out, play, state, gu, core, by_core, ct, ck, c_base, ac, therm, bg):
        """What really set the frame rate of the session: {"key", "conf", "share", readings}. key: cap / gpu / cpu /
        thermal / power / battery / bg / other. Only what the sensors showed; conf: high / medium / low."""
        key, share = out["main"], out["share"].get(out["main"], 0)
        at = [i for i in play if state[i] == key]
        med = lambda xs: cls._med([xs[i] for i in at])
        L = {"g": med(gu), "k": med(core)}
        conf = "high" if share >= 0.5 else "medium"
        if key == "cap":
            if L["g"] is None and out["cap_src"] is None:
                conf = "medium"
        elif key == "cpu" and not by_core:
            conf = "medium"                             # only the average of all cores was measured
        elif key == "power":
            if sum(1 for i in at if ac[i] is False) >= 0.5 * len(at):
                key = "battery"
        elif key == "thermal":
            L["drv"] = any(therm[i] for i in at)
            L["c"] = max([ct[i] for i in at if ct[i] is not None], default=None)
            conf = conf if L["drv"] else "medium"
        elif key == "other":
            conf = "low"
        if key in ("cpu", "other"):                     # another program that kept the processor busy
            scans = [bg[i] for i in play if bg[i] is not None]
            busy = [x for x in scans if isinstance(x, (list, tuple)) and len(x) >= 2 and x[1] >= cls.BG_CPU]
            if len(scans) >= 5 and len(busy) >= cls.BG_SHARE * len(scans):
                names = [x[0] for x in busy]
                app = max(set(names), key=names.count)
                key, share, conf = "bg", len(busy) / len(scans), "medium"
                L.update(app=app, cpu=round(cls._med([x[1] for x in busy if x[0] == app])))
        L.update(key=key, conf=conf, share=round(share, 3))
        L["text"] = cls.limiter_text(L, out)
        return L

    LIM = {"cap": ("FPS cap", "سقف FPS"), "gpu": ("the graphics card", "کارت گرافیک"), "cpu": ("the processor", "پردازنده"),
           "thermal": ("heat", "گرما"), "power": ("the graphics card's power limit", "سقف توان کارت گرافیک"),
           "battery": ("running on battery", "کار با باتری"), "bg": ("a background app", "یک برنامه‌ی پس‌زمینه"),
           "other": ("not clear", "روشن نیست")}
    SRC = {"game": ("looks like the game's own limit", "به نظر سقف خود بازی است"),
           "driver": ("very even frames: looks like the graphics driver's limit", "فریم‌ها خیلی یکنواخت‌اند: به نظر سقف درایور گرافیک است"),
           "rtss": ("very even frames and RTSS was running: looks like its limit", "فریم‌ها خیلی یکنواخت‌اند و RTSS باز بود: به نظر سقف آن است"),
           "vsync": ("V-Sync", "V-Sync"), "vrr": ("just under the screen's rate: Reflex / VRR", "کمی زیر نرخ نمایشگر: Reflex / VRR")}
    CONF = {"high": ("sure", "مطمئن"), "medium": ("fairly sure", "نسبتاً مطمئن"), "low": ("not sure", "نامطمئن")}

    @classmethod
    def limiter_text(cls, L, out):
        """The limiter by name, what shows it, how sure: one line, English and Persian."""
        en, fa = [cls.LIM[L["key"]][0]], [cls.LIM[L["key"]][1]]
        if L["key"] == "cap":
            s = cls.SRC.get(out.get("cap_src"))         # whose cap: only when it was found
            if s:
                en[0], fa[0] = en[0] + " (" + s[0] + ")", fa[0] + " (" + s[1] + ")"
        if L["key"] == "bg":
            en.append("%s used about %d%% of the processor" % (L["app"], L["cpu"]))
            fa.append("%s حدود %d%% پردازنده را گرفت" % (L["app"], L["cpu"]))
        if L["key"] == "thermal":
            if L.get("drv"):
                en.append("the graphics driver reported it")
                fa.append("درایور گرافیک گزارشش کرد")
            elif L.get("c") is not None:
                en.append("the processor's clock fell at up to %d °C" % L["c"])
                fa.append("فرکانس پردازنده در دمای تا %d °C پایین آمد" % L["c"])
        if L["key"] == "power":
            en.append("the graphics driver reported it")
            fa.append("درایور گرافیک گزارشش کرد")
        if L.get("g") is not None:
            en.append("graphics card at %d%%" % L["g"])
            fa.append("کارت گرافیک %d%%" % L["g"])
        if L.get("k") is not None:                      # older sessions: only the average of all cores
            en.append(("busiest core at %d%%" if out.get("by_core") else "processor at %d%% on average") % L["k"])
            fa.append(("شلوغ‌ترین هسته %d%%" if out.get("by_core") else "میانگین پردازنده %d%%") % L["k"])
        c = cls.CONF[L["conf"]]
        return ["Limited by: " + " · ".join(en) + " · " + c[0], "محدودکننده: " + " · ".join(fa) + " · " + c[1]]

    # ---- what the PC could do without the cap (1.41.1): from what was measured, else it says so
    @staticmethod
    def _r5(v):
        return int(5 * round(v / 5.0))

    @classmethod
    def faster(cls, s, free):
        """This game's sessions that ran clearly over this one's cap (at most 5, newest first)."""
        cap = (s.get("cap") or {}).get("fps") or 0
        return [r for r in free if r.get("fps") and r["fps"] > cap * 1.08][:5]

    @classmethod
    def headroom(cls, s, free):
        """s: a session held at a cap; free: this game's other sessions on this PC, newest first
        [{"fps", "when": [en, fa], "capped", "full", "g_temp", "c_temp", "g_pow", "secs"}]: the faster ones count (also
        when they had a higher cap of their own: the PC did at least that), and slower ones only when the PC was full.
        -> {"lo", "hi", "basis": sessions / load / None, "conf", ...}. sessions: what they really reached (the low end
        a little under it: no two plays are alike). load: the graphics card's and the busiest core's load at the cap,
        carried up to full - the one that fills first decides."""
        cap = (s.get("cap") or {}).get("fps")
        g, k = s.get("cap_g"), s.get("cap_k")
        est = None
        if cap and g is not None and g >= 20:
            est = cap * 95.0 / g
            if k:
                est = min(est, cap * 95.0 / k)
            est = max(cap, min(est, cap * 3))
        runs = cls.faster(s, free)
        if not runs and (est is None or est < cap * cls.ROOM):      # with load to spare slower sessions had other settings
            runs = [r for r in free if r.get("fps") and r.get("full")][:5]
        if cap and runs:
            f = sorted(r["fps"] for r in runs)
            low = f[len(f) // 4]                        # one much slower session (other settings, a short one) does not set the range
            lo, hi = cls._r5(low * 0.93), max(cls._r5(f[-1]), cls._r5(low * 0.93) + 5)
            near = est is not None and 0.75 * lo <= est <= 1.33 * hi
            best = next(r for r in runs if r["fps"] == f[-1])
            return {"lo": lo, "hi": hi, "basis": "sessions", "n": len(runs), "best": round(best["fps"]), "when": best.get("when"),
                    "capped": bool(best.get("capped")), "conf": "high" if near and len(runs) >= 2 else "medium"}
        if est is not None:
            lo = cls._r5(max(cap, est * 0.85))
            return {"lo": lo, "hi": max(lo + 5, cls._r5(est * 1.05)), "basis": "load", "conf": "low", "g": g, "k": k}
        return {"lo": None, "hi": None, "basis": None, "conf": None}

    MIN_WARM = 300              # s: shorter sessions do not reach their usual temperature

    @classmethod
    def judge(cls, s, summary, free):
        """A session's analysis with what this game's other sessions tell (for the report; not saved): the room above the
        cap, and what the cap gained against this game's faster sessions."""
        cap = s.get("cap")
        if s.get("main") != "cap" or not cap or s.get("fgen"):
            return s
        s = dict(s, head=cls.headroom(s, free), gain=None)
        m = lambda p: p[0] if isinstance(p, (list, tuple)) and p else None
        warm = [r for r in cls.faster(s, free) if (r.get("secs") or 0) >= cls.MIN_WARM]
        if warm and (summary.get("duration") or 0) >= cls.MIN_WARM:
            gain = {}
            for key, least in (("g_temp", 3), ("c_temp", 3), ("g_pow", 5)):
                mine, other = m(summary.get(key)), cls._med([r.get(key) for r in warm])
                if mine is not None and other is not None and other - mine >= least:
                    gain[key] = round(other - mine)
            s["gain"] = gain or None
        if s["head"]["basis"] == "sessions":            # the same sessions as the range, so the two always agree
            runs = cls.faster(s, free)
            if runs:
                s["usual"] = {"kind": "above", "fps": cls._r5(cls._med([r["fps"] for r in runs])), "n": len(runs),
                              "capped": sum(1 for r in runs if r.get("capped"))}
        s["verdict"] = cls.verdict(s)
        return s

    @classmethod
    def cause(cls, win, a, b, state, gu, core, ac, plim, therm, ct, ck, c_base, ram, avail, vram, vtot, io, bg):
        """The most likely cause of one drop -> (key, "high" / "medium" / "unknown", extra)."""
        win = list(win)
        anyw = lambda f: any(f(i) for i in win)
        if anyw(lambda i: therm[i]):
            return "thermal_drv", "high", None
        if anyw(lambda i: ct[i] is not None and ct[i] >= cls.HOT_C and c_base and ck[i] is not None and ck[i] < c_base * (1 - cls.CLK_FALL)):
            return "thermal_cpu", "medium", None
        if anyw(lambda i: ac[i] is False):
            return "battery", "high", None
        if anyw(lambda i: plim[i]):
            return "power_drv", "high", None
        if anyw(lambda i: (ram[i] is not None and ram[i] >= 90) or (avail[i] is not None and avail[i] < 1.5)):
            return "ram", "high", None
        # a background app: the nearest app scan (every 6 s) around the drop
        for i in sorted(range(max(0, a - 3), min(len(bg), b + 4)), key=lambda i: abs(i - (a + b) / 2)):
            x = bg[i]
            if isinstance(x, (list, tuple)) and len(x) >= 3 and (x[1] >= cls.BG_CPU or x[2] >= cls.BG_DISK):
                cpu = x[1] >= cls.BG_CPU
                return "bg", "medium", {"name": x[0],
                                        "what_en": ("%.0f %% of the processor" % x[1]) if cpu else ("%.0f MB/s of disk" % x[2]),
                                        "what_fa": ("%.0f%% پردازنده" % x[1]) if cpu else ("%.0f مگابایت بر ثانیه از دیسک" % x[2])}
        if anyw(lambda i: io[i] is not None and io[i] >= cls.LOAD_IO):
            return "stream", "medium", None
        if anyw(lambda i: vram[i] is not None and vtot[i] and vram[i] / vtot[i] >= 0.95):
            return "vram", "medium", None
        k = max([core[i] for i in win if core[i] is not None], default=None)
        g = min([gu[i] for i in win if gu[i] is not None], default=None)
        if k is not None and k >= 95 and (g is None or g < 80):
            return "cpu", "high", None
        if k is not None and k >= cls.CORE_FULL and (g is None or g < cls.GPU_WAIT):
            return "cpu", "medium", None
        if g is not None and g >= 97:
            return "gpu", "medium", None
        return "unknown", "unknown", None

    @classmethod
    def runs(cls, state, t):
        """The states as runs over the session: [[state, from, to]] (0..1 of the length)."""
        n = len(state)
        t0, t1 = (t[0] or 0), (t[-1] or 0)
        span = max(1e-6, t1 - t0)
        pos = lambda i: round(min(1.0, max(0.0, ((t[i] or t0) - t0) / span)), 4)
        out = []
        for i, s in enumerate(state):
            if out and out[-1][0] == s:
                out[-1][2] = pos(min(n - 1, i + 1))
            else:
                out.append([s, pos(i), pos(min(n - 1, i + 1))])
        return out

    WHAT = {"cap": ("your FPS sat at its cap", "FPS روی سقفش ماند"),
            "gpu": ("the graphics card set the frame rate", "کارت گرافیک تعیین‌کننده‌ی FPS بود"),
            "cpu": ("the processor (its busiest core) held the frame rate back", "پردازنده (شلوغ‌ترین هسته‌اش) جلوی FPS را گرفت"),
            "power": ("the power limit held the PC back", "محدودیت توان جلوی رایانه را گرفت"),
            "thermal": ("heat slowed the PC down", "گرما رایانه را کند کرد"),
            "other": ("no single part was the limit", "هیچ بخشی به‌تنهایی محدودیت نبود")}

    LEAD = {"cap": ("Held at its %s FPS cap", "روی سقف %s FPS ماند"),
            "vsync": ("Held at %s FPS by V-Sync", "با V-Sync روی %s FPS ماند"),
            "vrr": ("Held at %s FPS by Reflex / VRR", "با Reflex / VRR روی %s FPS ماند"),
            "gpu": ("Limited by the graphics card", "کارت گرافیک محدودش کرد"),
            "cpu": ("Limited by the processor", "پردازنده محدودش کرد"),
            "power": ("Held back by power", "توان محدودش کرد"),
            "thermal": ("Slowed by heat", "گرما کندش کرد"),
            "battery": ("Held back by the battery", "کار با باتری محدودش کرد"),
            "bg": ("Slowed by a background app", "یک برنامه‌ی پس‌زمینه کندش کرد"),
            "other": ("No single limit", "هیچ بخشی به‌تنهایی محدودش نکرد")}

    @staticmethod
    def _range(h):
        return "%d–%d" % (h["lo"], h["hi"])

    @classmethod
    def roomy(cls, s):
        """The PC could clearly do more than the cap, and the screen could show it."""
        h, cap, hz = s.get("head"), s.get("cap") or {}, s.get("hz")
        return bool(h and h["basis"] and h["lo"] >= cap["fps"] * cls.ROOM and not (hz and cap["fps"] >= hz * 0.93))

    @classmethod
    def verdict(cls, s):
        """One short sentence for the end of a game (English, Persian). 1.41.1: was two clauses and a list."""
        L = s.get("lim") or {}
        main = L.get("key") or s.get("main") or "other"
        cap = s.get("cap")
        share = round((L["share"] if L.get("share") is not None else (s.get("share") or {}).get(main, 0)) * 100)
        key = (cap["kind"] if cap and cap["kind"] in ("vsync", "vrr") else "cap") if main == "cap" else main
        en, fa = cls.LEAD.get(key, cls.LEAD["other"])
        if "%s" in en:
            lvl = ("%d (%d rendered)" % (cap["shown"], cap["fps"])) if cap.get("shown") else str(cap["fps"])
            lvl_fa = ("%d (%d رندرشده)" % (cap["shown"], cap["fps"])) if cap.get("shown") else str(cap["fps"])
            en, fa = en % lvl, fa % lvl_fa
        d = s.get("drops") or []
        h = s.get("hitches_pm")
        en += " %d%% of the time" % share
        fa = "در %d%% از زمان %s" % (share, fa)
        room = ("", "")
        if main == "cap" and s.get("head"):             # 1.41.1: against the screen, and what the PC could do
            hz = s.get("hz")
            if hz and cap["fps"] < hz * 0.93:
                en += " on a %d Hz screen" % hz
                fa += " (نمایشگر %d Hz)" % hz
            if cls.roomy(s):
                r, rough = cls._range(s["head"]), s["head"]["basis"] == "load"
                room = ("; without the cap %sabout %s FPS" % ("perhaps " if rough else "", r), "؛ بدون سقف %sحدود \u2066%s\u2069 FPS" % ("شاید " if rough else "", r))
        tail_en = ("no drops" if not d else "%d drop%s" % (len(d), "" if len(d) == 1 else "s"))
        tail_fa = ("بدون افت" if not d else "با %d افت" % len(d))
        if h is not None:
            tail_en += " and %.1f hitches a minute" % h
            tail_fa += (" و %.1f گیر در دقیقه" if d else " و با %.1f گیر در دقیقه") % h
        return [en + ", with " + tail_en + room[0] + ".", fa + "، " + tail_fa + room[1] + "."]

    SHORT = {"thermal_drv": ("heat", "گرما"), "thermal_cpu": ("heat", "گرما"), "battery": ("the battery", "باتری"),
             "power_drv": ("the power limit", "سقف توان"), "ram": ("full memory", "پر بودن رم"),
             "bg": ("a background app", "یک برنامه‌ی پس‌زمینه"), "stream": ("disk loading", "بارگذاری از دیسک"),
             "vram": ("full graphics memory", "پر بودن حافظه‌ی گرافیک"), "cpu": ("the processor", "پردازنده"),
             "gpu": ("heavy scenes", "صحنه‌های سنگین"), "unknown": ("not visible", "نامعلوم")}

    @classmethod
    def today(cls, s, duration):
        """A saved analysis by today's rules (1.41.1): quitting the game is no drop, the sentence in today's words."""
        end = (duration or 0) - cls.SETTLE
        s = dict(s, drops=[d for d in s.get("drops") or [] if not duration or (d.get("at") or 0) < end])
        if s.get("lim"):
            s["lim"] = dict(s["lim"], text=cls.limiter_text(s["lim"], s))
        return dict(s, verdict=cls.verdict(s)) if s.get("main") else s

    @classmethod
    def tips(cls, s):
        """The tips of a session, one per cause, the most frequent first: [[en, fa]]."""
        out, seen = [], set()
        cap = s.get("cap")
        L, share = s.get("lim") or {}, s.get("share") or {}
        # 1.41.1, ranked: what held the game back against the user's wish first, then the drops' causes, then the choice a cap is
        first = {"thermal": "thermal_drv", "battery": "battery", "power": "power_drv"}.get(L.get("key"))
        if L.get("key") == "bg":
            out.append([cls.TIPS["bg"][0] % L["app"], cls.TIPS["bg"][1] % L["app"]])
        elif first:
            out.append(list(cls.TIPS[first]))
        seen.update(tuple(x) for x in out)
        choice = cls.cap_tips(s) if s.get("head") and share.get("cap", 0) >= 0.4 else []
        if not choice and cap and cap["kind"] != "vrr" and (s.get("share") or {}).get("cap", 0) >= 0.4:      # a Reflex / VRR cap is meant to be there
            extra = (" or turn V-Sync off", " یا V-Sync را خاموش کن") if cap["kind"] == "vsync" else ("", "")
            out.append([cls.TIPS["cap"][0] % extra[0], cls.TIPS["cap"][1] % extra[1]])
        d = s.get("drops") or []
        count = lambda k: sum(1 for x in d if x["cause"] == k)
        order = sorted(set(x["cause"] for x in d), key=lambda k: -count(k))
        few = []                                        # a cause of one or two drops comes after the cap's own lines
        for k in order:
            if k == "unknown":
                continue
            ex = next(x for x in d if x["cause"] == k)
            tip = ex.get("tip") or ["", ""]
            if tip[0] and tuple(tip) not in seen:
                seen.add(tuple(tip))
                (few if choice and count(k) < 3 else out).append(list(tip))
        out += choice + few
        for k in ("cpu", "gpu"):
            if share.get(k, 0) >= 0.4 and tuple(cls.TIPS[k]) not in seen and L.get("key") != "bg":
                out.append(list(cls.TIPS[k]))
        return out[:5]

    @classmethod
    def cap_tips(cls, s):
        """A cap is a choice (1.41.1): what the PC could do without it and how that is known, what the cap gains, and the
        ways to more smoothness - offered, not pushed. Every number was measured; without a basis it says so."""
        h, cap, hz, gain = s["head"], s["cap"], s.get("hz"), s.get("gain") or {}
        lvl, out = cap["fps"], []
        at_screen = bool(hz) and lvl >= hz * 0.93
        if at_screen:
            out.append(["Your screen shows %d pictures a second and the game reached it: more FPS would not be seen." % hz,
                        "نمایشگرت در هر ثانیه %d تصویر نشان می‌دهد و بازی به آن رسید: FPS بیشتر دیده نمی‌شود." % hz])
        elif h["basis"] == "sessions":
            r, w = cls._range(h), h.get("when") or ["", ""]
            own = (", held at a higher cap", "، روی یک سقف بالاتر") if h.get("capped") else ("", "")
            en = "Without the cap this PC does about %s FPS here, from your other sessions (%d FPS%s%s)." % (r, h["best"], " on " + w[0] if w[0] else "", own[0])
            fa = "بدون سقف، این رایانه اینجا حدود \u2066%s\u2069 FPS می‌دهد؛ از روی جلسه‌های دیگر خودت (%d FPS%s%s)." % (r, h["best"], " در " + w[1] if w[1] else "", own[1])
            if not cls.roomy(s):
                en = "The cap costs you little: without it, your other sessions ran at about %s FPS." % r
                fa = "این سقف چیز زیادی از تو نمی‌گیرد: بدون آن، جلسه‌های دیگرت حدود \u2066%s\u2069 FPS بودند." % r
            out.append([en, fa])
        elif h["basis"] == "load":
            r = cls._range(h)
            core = (", busiest core %d%%" % h["k"], "، شلوغ‌ترین هسته %d%%" % h["k"]) if h.get("k") else (
                "; the busiest core was not measured", "؛ شلوغ‌ترین هسته اندازه‌گیری نشده")
            if h["hi"] >= lvl * cls.ROOM:
                out.append(["Without the cap perhaps about %s FPS: a rough estimate from the load at the cap (graphics card %d%%%s). A session without the cap would show it." % (r, h["g"], core[0]),
                            "بدون سقف شاید حدود \u2066%s\u2069 FPS: برآوردی تقریبی از بار رایانه روی سقف (کارت گرافیک %d%%%s). یک جلسه‌ی بدون سقف عدد واقعی را نشان می‌دهد." % (r, h["g"], core[1])])
            else:
                out.append(["Raising the cap would gain little: the PC was already near its limit at it (graphics card %d%%%s)." % (h["g"], core[0]),
                            "بالا بردن سقف سود زیادی ندارد: رایانه روی همین سقف هم نزدیک حد خودش بود (کارت گرافیک %d%%%s)." % (h["g"], core[1])])
        else:
            out.append(["How much more this PC could do is not known: there is no session of this game without a cap, and the load was not measured.",
                        "معلوم نیست این رایانه چقدر بیشتر می‌تواند: جلسه‌ای بدون سقف از این بازی نیست و بار رایانه هم اندازه‌گیری نشده."])
        if gain:
            en, fa = [], []
            for k, a, b in (("g_temp", "GPU ~%d °C cooler", "GPU حدود %d °C خنک‌تر"), ("c_temp", "CPU ~%d °C cooler", "CPU حدود %d °C خنک‌تر"),
                            ("g_pow", "~%d W less graphics power", "حدود %d W مصرف کمتر کارت گرافیک")):
                if k in gain:
                    en.append(a % gain[k])
                    fa.append(b % gain[k])
            out.append(["What the cap gains against your faster sessions of this game: " + ", ".join(en) + ".",
                        "سود این سقف نسبت به جلسه‌های سریع‌ترت از همین بازی: " + "، ".join(fa) + "."])
        if cls.roomy(s):
            if hz:
                lv = [v for v in (hz // 2, hz) if v > lvl * 1.1]
                a = " / ".join(str(v) for v in lv)
                opt = ("a cap of %s, or VRR" % a, "سقف \u2066%s\u2069 یا VRR" % a)
            else:
                opt = ("a higher cap, or VRR", "سقف بالاتر یا VRR")
            if hz and h["hi"] < hz * 0.93:
                opt = (opt[0] + (" (none of your sessions shows a steady %d)" if h["basis"] == "sessions" else " (the estimate stays under %d)") % hz,
                       opt[1] + (" (هیچ جلسه‌ای %d ثابت را نشان نمی‌دهد)" if h["basis"] == "sessions" else " (برآورد زیر %d می‌ماند)") % hz)
            out.append(["If you want it smoother: %s. If cool and quiet matters more, it is fine as it is." % opt[0],
                        "اگر روانی بیشتر می‌خواهی: %s. اگر خنکی برایت مهم است، همین خوب است." % opt[1]])
        # a number and its unit stay on one line in the Persian text
        return [[a, re.sub(r"(\d) (FPS|°C|W)\b", "\\1\u00a0\\2", b)] for a, b in out]


class SessionReport:
    """What the Sessions page shows for one game: the important numbers first, in plain
    words what was noticed, and a comparison of two sessions. Only measured values;
    None means "not measured" and is never filled in with a guess."""

    @staticmethod
    def _m(pair, i):
        return pair[i] if isinstance(pair, (list, tuple)) and len(pair) > i else None

    @classmethod
    def tiles(cls, s):
        """The main numbers. value None = not measured."""
        m = cls._m
        return [
            {"key": "avg_fps", "label": "Average FPS", "value": s.get("avg_fps"), "unit": ""},
            {"key": "low1", "label": "1% low", "value": s.get("low1"), "unit": ""},
            {"key": "low01", "label": "0.1% low", "value": s.get("low01"), "unit": ""},
            {"key": "duration", "label": "Played", "value": s.get("duration"), "unit": "time"},
            {"key": "c_temp", "label": "CPU hottest", "value": m(s.get("c_temp"), 1), "unit": "°C"},
            {"key": "g_temp", "label": "GPU hottest", "value": m(s.get("g_temp"), 1), "unit": "°C"},
            {"key": "c_pow", "label": "CPU power (average)", "value": m(s.get("c_pow"), 0), "unit": "W"},
            {"key": "g_pow", "label": "GPU power (average)", "value": m(s.get("g_pow"), 0), "unit": "W"},
        ]

    # (summary key, status) -> (severity, what happened, what to do)
    PLAIN = (
        ("gpu_status", "possible", "GPU temperature / clock", "warn",
         "Your graphics card slowed itself down because it got too hot.",
         "Clean the fans and air vents, keep a laptop on a hard surface or a cooling pad, "
         "or lower the graphics settings a little."),
        ("cpu_status", "possible", "CPU temperature / clock", "warn",
         "Your processor slowed itself down because it got too hot.",
         "Clean the fans and air vents and make sure air can get in and out. "
         "Old thermal paste can also cause this."),
        ("mem_status", "low", "RAM", "warn",
         "Your PC ran low on memory (RAM). This can cause stutters.",
         "Close programs you do not need (a browser with many tabs) before playing."),
    )

    HEAT_SHARE = 0.05       # the driver's "slowed by heat" for 5 %+ of the busy time is worth saying

    @classmethod
    def throttling(cls, s):
        """Did the chips slow themselves down? (1.41.0) Only what is measured:
        gpu_heat / gpu_power: share of the busy time the NVIDIA driver said "heat" / "power limit"
        (None = the driver did not say: AMD / Intel, or an older session); cpu_heat: the processor's
        clock fell while it was hot - only when its readings came from the sensor driver (not estimated)."""
        lim = s.get("limit") or {}
        return {"gpu_heat": lim.get("thermal"), "gpu_power": lim.get("power"),
                "gpu_clock": s.get("gpu_status") == "possible",
                "cpu_heat": s.get("cpu_status") == "possible" and not s.get("c_approx")}

    @classmethod
    def throttle_line(cls, s):
        """One short line for the share card, or "" when nothing was measured."""
        t = cls.throttling(s)
        if (t["gpu_heat"] or 0) >= cls.HEAT_SHARE:
            return "Graphics card slowed by heat %.0f%% of the time" % (t["gpu_heat"] * 100)
        if t["cpu_heat"]:
            return "Processor slowed by heat"
        if t["gpu_heat"] is not None:
            return "No slowdown from heat"
        return ""

    @classmethod
    def noticed(cls, s):
        """[{sev, text, tip, more}] - what was found, in plain words, worst first."""
        out = []
        more = {f["title"]: f["text"] for f in s.get("findings", [])}
        thr = cls.throttling(s)
        for key, status, src, sev, text, tip in cls.PLAIN:
            if key == "gpu_status" and thr["gpu_heat"] is not None:
                continue                    # the driver said it itself (below)
            if key == "cpu_status" and not thr["cpu_heat"]:
                continue                    # only where the processor's readings can be trusted
            if s.get(key) == status:
                out.append({"sev": sev, "text": text, "tip": tip, "more": more.get(src, "")})
        for f in s.get("findings", []):
            if f["title"] == "VRAM" and f["sev"] == "notice":
                out.append({"sev": "notice", "text": "The graphics card's memory was almost full.",
                            "tip": "Lower the texture quality in the game's settings.", "more": f["text"]})
        apps = SessionAnalyzer.pressed(s)
        if apps:
            tight = SessionAnalyzer.ram_tight(s)

            def why(a):
                w = []
                if a.get("cpu", 0) >= SessionAnalyzer.HEAVY_CPU:          # older sessions may lack a field
                    w.append("processor %.0f %%" % a["cpu"])
                if tight and a.get("mb", 0) >= SessionAnalyzer.HEAVY_MB:
                    w.append("memory %.1f GB" % (a["mb"] / 1024))
                if a.get("disk", 0) >= SessionAnalyzer.HEAVY_DISK:
                    w.append("disk %.0f MB/s" % a["disk"])
                return "%s (%s)" % (a["name"], ", ".join(w))
            names = ", ".join(why(a) for a in apps[:3])
            out.append({"sev": "notice", "text": "Other programs used a lot of your PC while you played.",
                        "tip": "Close what you do not need before playing: " + names + ".",
                        "more": "Listed: over %.0f %% of the processor or %.0f MB/s of disk on average, or over %d MB while the memory was short."
                                % (SessionAnalyzer.HEAVY_CPU, SessionAnalyzer.HEAVY_DISK, SessionAnalyzer.HEAVY_MB)})
        lim = s.get("limit") or {}
        if (thr["gpu_heat"] or 0) >= cls.HEAT_SHARE:
            out.append({"sev": "warn",
                        "text": "Your graphics card slowed itself down to stay cool.",
                        "tip": "Clean the fans and air vents, keep a laptop on a hard surface or a cooling pad, "
                               "or lower the graphics settings a little.",
                        "more": "The graphics driver reported slowing down because of heat for %.0f %% of the time the card was busy."
                                % (thr["gpu_heat"] * 100)})
        if (lim.get("power") or 0) >= 0.3:
            out.append({"sev": "notice",
                        "text": "Your graphics card's performance may have been limited by its power settings.",
                        "tip": "On a laptop: plug it in and choose a performance mode. On a desktop this is "
                               "how the card is set up, and it is normal.",
                        "more": "The graphics driver reported its power limit for %.0f %% of the time the card was busy."
                                % (lim["power"] * 100)})
        if (lim.get("gpu_full") or 0) >= 0.6:
            out.append({"sev": "info",
                        "text": "Your graphics card set the frame rate: it worked at full power most of the time.",
                        "tip": "That is normal in demanding games. Lower graphics settings or resolution give more FPS.",
                        "more": "Graphics card at 95 %% or more for %.0f %% of the game." % (lim["gpu_full"] * 100)})
        elif (lim.get("gpu_spare") or 0) >= 0.5:
            cpu = (lim.get("cpu_busy") or 0) >= 0.5
            out.append({"sev": "info",
                        "text": "Your graphics card often had power to spare, so something else set the frame rate.",
                        "tip": ("The processor was very busy at the same time, so it is probably the limit. "
                                if cpu else "") + "Other possible reasons: an FPS limit or V-Sync, or the game itself.",
                        "more": "Graphics card under 75 %% for %.0f %% of the game%s." % (
                            lim["gpu_spare"] * 100,
                            "; processor at 85 %% or more in %.0f %% of those moments" % (lim["cpu_busy"] * 100)
                            if lim.get("cpu_busy") is not None else "")})
        fd = s.get("fade") or {}
        if fd and fd.get("fps") is not None and fd["fps"] <= -10:
            hot = [(k, v) for k, v in (("graphics card", fd.get("g_temp")), ("processor", fd.get("c_temp")))
                   if v is not None and v >= 5]
            out.append({"sev": "notice",
                        "text": "The game got slower the longer you played (%.0f %% fewer FPS at the end)." % -fd["fps"],
                        "tip": ("The %s got %.0f °C hotter at the same time, so heat is a likely reason: give it more air."
                                % hot[0]) if hot else "Temperatures stayed about the same, so heat is not the likely reason "
                                                     "- it may be the game itself (a busier part of it).",
                        "more": "Average of the first third of the session against the last third."})
        drops = s.get("drops") or []
        if drops:
            worst = min(drops, key=lambda e: e["low"] / e["before"])
            out.append({"sev": "notice", "text": "The frame rate dropped sharply %d time(s)." % len(drops),
                        "tip": "",
                        "more": "Worst: %.0f -> %.0f FPS. %s" % (worst["before"], worst["low"], worst["cause"])})
        out.sort(key=lambda x: {"warn": 0, "notice": 1}.get(x["sev"], 2))
        return out

    @staticmethod
    def verdict(s, noticed):
        if s.get("avg_fps") is None:
            return "The frame rate was not measured for this game, so only temperatures and load are shown."
        if not [n for n in noticed if n["sev"] in ("warn", "notice")]:
            return "A smooth session: nothing slowed the game down."
        if any(n["sev"] == "warn" for n in noticed):
            return "Something slowed the game down - see below."
        return "Mostly fine, with a few things worth knowing."

    @classmethod
    def what_if(cls, s):
        """'What if I change ...?' answered only from what this session measured - a direction
        ("likely more FPS"), never a number, and saying when it cannot be told."""
        lim, out = s.get("limit") or {}, []
        if s.get("avg_fps") is None or lim.get("gpu_full") is None:
            return [{"text": "Not enough measurements in this session to say what a change would do.", "sure": False}]
        if lim["gpu_full"] >= 0.6:
            out.append({"text": "Lower resolution or graphics settings: likely more FPS - the graphics card was the limit "
                                "%.0f %% of the time. How much more depends on the game." % (lim["gpu_full"] * 100), "sure": True})
            out.append({"text": "A faster processor: unlikely to help much in this game.", "sure": True})
        elif lim.get("gpu_spare") is not None and lim["gpu_spare"] >= 0.5:
            out.append({"text": "Higher graphics settings: likely little FPS lost - the graphics card had power to spare "
                                "%.0f %% of the time." % (lim["gpu_spare"] * 100), "sure": True})
            out.append({"text": "Lower resolution or settings: unlikely to give much more FPS here.", "sure": True})
        else:
            out.append({"text": "Changing graphics settings: the effect cannot be told - the graphics card was neither "
                                "clearly at its limit nor clearly idle.", "sure": False})
        if s.get("mem_status") == "low":
            out.append({"text": "More RAM: likely to help - your PC ran low on memory.", "sure": True})
        elif (s.get("ram") or [None, None])[1] is not None:
            out.append({"text": "More RAM: unlikely to raise FPS - memory peaked at %.0f %%." % s["ram"][1], "sure": True})
        if any(f["title"] == "VRAM" and f["sev"] == "notice" for f in s.get("findings", [])):
            out.append({"text": "Lower texture quality: likely smoother - the graphics memory was almost full.", "sure": True})
        return out

    # ---- the same game over time
    @classmethod
    def trend(cls, s, earlier):
        """This session against the usual of earlier sessions of the same game (median of up
        to 5). -> [{label, text, better}] - empty with fewer than 2 earlier sessions."""
        earlier = [e for e in earlier if bool(e.get("benchmark")) == bool(s.get("benchmark"))][-5:]
        if len(earlier) < 2:
            return []
        med = lambda xs: sorted(xs)[len(xs) // 2] if xs else None
        out = []
        for label, get, same, unit, higher_better, pct in (
                ("Average FPS", lambda x: x.get("avg_fps"), cls.SAME_FPS, "", True, True),
                ("1% low", lambda x: x.get("low1"), cls.SAME_FPS, "", True, True),
                ("GPU usage", lambda x: cls._m(x.get("g_use"), 0), 8.0, "points", None, False),
                ("Graphics memory", lambda x: x.get("vram_peak"), 0.5, "GB", None, False),
                ("GPU hottest", lambda x: cls._m(x.get("g_temp"), 1), cls.SAME_TEMP, "°C", False, False),
                ("CPU hottest", lambda x: cls._m(x.get("c_temp"), 1), cls.SAME_TEMP, "°C", False, False)):
            now, usual = get(s), med([v for v in map(get, earlier) if v is not None])
            if now is None or usual is None or (pct and usual <= 0):
                continue
            d = (now - usual) / usual * 100 if pct else now - usual
            if abs(d) < same:
                if higher_better is not None:     # "about the same" only for the main numbers
                    out.append({"label": label, "text": "about the same as usual", "better": None})
            else:
                out.append({"label": label, "better": None if higher_better is None else (d > 0) == higher_better,
                            "text": ("%.1f" if unit == "GB" else "%.0f") % abs(d) + " %s %s than usual" % (
                                "%" if pct else unit, "higher" if d > 0 else "lower")})
        return out

    # ---- two sessions side by side
    MIN_COMPARE_SECS = 120          # shorter sessions vary too much to compare
    SAME_FPS, SAME_TEMP, SAME_POW = 3.0, 2.0, 3.0   # smaller differences = "about the same"

    @classmethod
    def compare(cls, a, b, changes=()):
        """Two session summaries; the older one is "before".
        -> {ok, note, rows: [{label, before, after, unit, text, better}], changed: [text]}"""
        if a["start"] > b["start"]:
            a, b = b, a
        res = {"ok": False, "note": "", "rows": [], "changed": []}
        if a.get("game") != b.get("game"):
            res["note"] = ("These are two different games, so the numbers cannot be compared fairly. "
                           "Pick two sessions of the same game.")
            return res
        if bool(a.get("benchmark")) != bool(b.get("benchmark")):
            res["note"] = "A benchmark and a normal session are not compared: pick two benchmarks or two sessions."
            return res
        need = 50 if a.get("benchmark") else cls.MIN_COMPARE_SECS
        if min(a.get("duration") or 0, b.get("duration") or 0) < need:
            res["note"] = "One of the sessions is shorter than 2 minutes - too short for a fair comparison."
            return res
        m, rows = cls._m, []

        def row(label, va, vb, unit, noun, same, pct, higher_better):
            if va is None or vb is None or (pct and va <= 0):
                return
            d = (vb - va) / va * 100 if pct else vb - va
            if abs(d) < same:
                text, better = "Your %s stayed about the same." % noun, None
            else:
                text = "Your %s %s by %.0f %s." % (noun, "increased" if d > 0 else "decreased", abs(d),
                                                   "%" if pct else unit)
                better = (d > 0) == higher_better
            rows.append({"label": label, "before": va, "after": vb, "unit": unit, "text": text, "better": better})

        row("Average FPS", a.get("avg_fps"), b.get("avg_fps"), "", "average FPS", cls.SAME_FPS, True, True)
        row("1% low", a.get("low1"), b.get("low1"), "", "1% low", cls.SAME_FPS, True, True)
        row("CPU temperature", m(a.get("c_temp"), 0), m(b.get("c_temp"), 0), "°C",
            "average CPU temperature", cls.SAME_TEMP, False, False)
        row("GPU temperature", m(a.get("g_temp"), 0), m(b.get("g_temp"), 0), "°C",
            "average GPU temperature", cls.SAME_TEMP, False, False)
        row("CPU power", m(a.get("c_pow"), 0), m(b.get("c_pow"), 0), "W", "average CPU power", cls.SAME_POW, False, False)
        row("GPU power", m(a.get("g_pow"), 0), m(b.get("g_pow"), 0), "W", "average GPU power", cls.SAME_POW, False, False)
        res["rows"], res["ok"] = rows, bool(rows)
        if not rows:
            res["note"] = "Not enough measured values in both sessions to compare."
        ch = []                         # what changed in between - only what Lmonitor knows for sure
        if a.get("driver") and b.get("driver") and a["driver"] != b["driver"]:
            ch.append("Graphics driver: %s -> %s" % (a["driver"], b["driver"]))
        if a.get("plan") and b.get("plan") and a["plan"] != b["plan"]:
            ch.append("Power plan: %s -> %s" % (a["plan"], b["plan"]))
        if a.get("overlay") is not None and b.get("overlay") is not None and a["overlay"] != b["overlay"]:
            ch.append("Overlay: %s -> %s" % ("on" if a["overlay"] else "off", "on" if b["overlay"] else "off"))
        if a.get("windows") and b.get("windows") and a["windows"] != b["windows"]:
            ch.append("Windows update: build %s -> %s" % (a["windows"], b["windows"]))
        end_a = a["start"] + (a.get("duration") or 0)
        for c in changes:
            if end_a <= c.get("t", 0) <= b["start"] and c.get("status") in ("applied", "reverted") and c.get("title"):
                ch.append(c["title"])
        res["changed"] = ch[:8]
        return res


# =============================================================== Diagnostics
