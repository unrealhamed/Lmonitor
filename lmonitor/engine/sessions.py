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
from lmonitor.engine.gameoptions import GameOptions
from lmonitor.engine.winapi import WinApi


GENERIC_TITLE = ("client", "launcher", "executable", "application", "bootstrap", "shipping", "win64", "win32",
                 "x64", "binaries", "bin", "game", "launcher")


def file_texts(path):
    """{"FileDescription", "ProductName"}: what the program's file says about itself ({} when nothing)."""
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
                            vals[key] = ctypes.wstring_at(ptr, n.value).split("\x00")[0]      # (some files say it is longer than it is)
    except Exception:
        pass
    return vals


def file_build(path):
    """{"exe_ver", "exe_size"}: which build of the game this is. The version number of its file; many games keep 1.0.0.0 for
    good, so the size of the file is kept too ({} when it cannot be read)."""
    out = {}
    try:
        out["exe_size"] = os.path.getsize(path)
        v = ctypes.windll.version
        size = v.GetFileVersionInfoSizeW(path, None)
        if size:
            buf = ctypes.create_string_buffer(size)
            ptr, n = ctypes.c_void_p(), wintypes.UINT()
            if v.GetFileVersionInfoW(path, 0, size, buf) and v.VerQueryValueW(buf, "\\", ctypes.byref(ptr), ctypes.byref(n)) and n.value >= 16:
                hi, lo = ctypes.cast(ptr, ctypes.POINTER(wintypes.DWORD))[2:4]      # VS_FIXEDFILEINFO: dwFileVersionMS, dwFileVersionLS
                out["exe_ver"] = "%d.%d.%d.%d" % (hi >> 16, hi & 0xFFFF, lo >> 16, lo & 0xFFFF)
    except Exception:
        pass
    return out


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
    vals = file_texts(path)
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


_NEVER = {}


def never_game(pid, name):
    """Is this program surely not a game? By its file name, or because it is Python itself under another file name (a script
    that draws a window was taken for a game called "Python")."""
    low = (name or "").lower()
    if low in SessionRecorder.IGNORE:
        return True
    if (pid, low) not in _NEVER:
        try:
            title = program_title(psutil.Process(pid).exe())
        except Exception:
            return False
        if len(_NEVER) > 200:
            _NEVER.clear()
        _NEVER[(pid, low)] = title.lower() in NOT_GAME_TITLES
    return _NEVER[(pid, low)]


NOT_GAME_TITLES = ("python",)
_RUN_PATHS = None


def known_program_path(exe):
    """The full path of a program Windows has run (its Program Compatibility Assistant keeps the list in the
    user's registry; only read). For sessions recorded before 1.41.1, whose game name was never read. "" if none."""
    global _RUN_PATHS
    if _RUN_PATHS is None:
        found = {}                       # (published when it is complete: another thread may ask meanwhile)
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
                    found[base] = name           # the last one listed (usually the newest install) wins
            winreg.CloseKey(key)
        _RUN_PATHS = found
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
        self._read = {}             # id -> (its text in the file, the summary read from it): see every()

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
                        "SELECT id, summary FROM sessions WHERE summary LIKE '%\"live\": true%'").fetchall():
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

    NOTE_MAX = 120

    def annotate(self, sid, note):
        """1.42.0: the user's own words about a session ("after lowering the shadows"), kept in its summary: no change of
        the file's layout. Empty = no note."""
        note = " ".join(str(note or "").split())[:self.NOTE_MAX]
        con = self._con()
        try:
            con.execute("BEGIN IMMEDIATE")       # read and written in one go: the recorder may save at the same moment
            row = con.execute("SELECT summary FROM sessions WHERE id=?", (sid,)).fetchone()
            if row is None:
                return False
            s = json.loads(row[0])
            s.pop("note", None)
            if note:
                s["note"] = note
            con.execute("UPDATE sessions SET summary=? WHERE id=?", (json.dumps(s), sid))
            con.commit()
            return True
        finally:
            con.close()

    def update(self, sid, summary, samples):
        con = self._con()
        try:
            con.execute("BEGIN IMMEDIATE")
            row = con.execute("SELECT summary FROM sessions WHERE id=?", (sid,)).fetchone()
            if row is not None:                  # noted while it was still recording: keep it
                old = json.loads(row[0])
                summary = dict({"note": old["note"]} if old.get("note") else {}, **summary)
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
        """The games, newest first: [{'id', 'game', 'start', 'duration', 'summary'}]"""
        return [x for x in self.every() if not x["summary"].get("watch")]

    def every(self):
        """The same with the programs the person had watched (engine/watch.py): only the Sessions page shows them. Everything
        that learns from games (the usual FPS, the cooling, PC check, Home) takes list()."""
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
        # 1.44.0: a summary is worked out again only when its text in the file changed (200 sessions: 11 ms, and one report asks four
        # times). Each caller gets its own copy of the first level; nobody changes what lies deeper
        out, old, read = [], self._read, {}
        for sid, game, start, dur, text in rows:
            if (game or "").lower() in FpsMonitor.SHELL:     # 1.41.1: LockApp & co. were recorded as games before
                continue
            try:
                known = old.get(sid)
                if not (known and known[0] == text):
                    s = json.loads(text)
                    if s.get("raw"):                 # 1.45.0: the core recorded it (and it still runs, or the window just opened)
                        s = self._raw(sid, s, rows)
                        if s is None:
                            continue
                    known = (text, self.played(s))
                read[sid] = known
                out.append({"id": sid, "game": game, "start": start,
                            "duration": dur, "summary": dict(known[1])})
            except ValueError:
                continue
        self._read = read
        return out

    def _raw(self, sid, summary, rows):
        """A session as the core wrote it down, worked out for showing (coresessions.py); its row in the file stays."""
        from lmonitor.engine.coresessions import CoreSessions      # a later part: imported when used
        try:
            earlier = [{"game": g, "start": t, "summary": json.loads(x)} for _i, g, t, _d, x in reversed(rows)
                       if t < summary["start"] and (g or "").lower() == summary["game"].lower()]
            c = self.samples(sid)
            return CoreSessions.finish(summary, c, [x for x in earlier if not x["summary"].get("raw")]) if c else None
        except Exception:
            Logger.error("core session shown")
            return None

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
    MIN_FRAMES_LOW1, MIN_FRAMES_LOW01 = 1000, 10000   # frames for a trustworthy 1% / 0.1% Low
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
            return "The GPU was hot and slowed down (probably from heat)"
        if ct is not None and ck and c_base and ct >= cls.CPU_HOT \
                and ck < c_base * (1 - cls.CPU_DROP):
            return "The CPU was hot and slowed down (probably from heat)"
        if gu is not None and gu >= 95:
            return "The GPU was working at full power at that moment"
        if cu is not None and cu >= 90:
            return "The CPU was working at full power at that moment"
        return "The reason did not show in the readings"

    @classmethod
    def memory(cls, c):
        ram, avail = c["ram"], c["avail"]
        bad = [i for i in range(len(ram)) if (ram[i] is not None and ram[i] >= 90)
               or (avail[i] is not None and avail[i] < 1.5)]
        peak = cls.mx(ram)
        if peak is None:
            return {"status": "unknown", "text": "RAM use was not recorded"}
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
            return {"status": "unknown", "text": "VRAM use could not be read"}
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
            add("ok", "Background apps", "No other program was using much of the PC")
        if events:
            worst = min(events, key=lambda e: e["low"] / e["before"])
            add("notice", "Frame-rate drops",
                f"{len(events)} drop(s); worst: {worst['before']:.0f} -> "
                f"{worst['low']:.0f} FPS - {worst['cause']}")
        else:
            add("ok", "Frame-rate drops", "FPS never fell sharply")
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
            "g_hot": [a(c.get("g_hot") or []), cls.mx(c.get("g_hot") or [])],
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

    1.43.0: a game that closes and opens again within RESUME (it crashed, it was started again for a setting, or Lmonitor
    itself was) goes on in the same session, with a mark where it was closed. The time it was closed is not part of the
    session's clock. RESUME is 5 minutes: a big game needs 1 - 3 minutes from a crash through its launcher and loading
    screens back to a moving picture, and that soon the PC is still warm and the game's settings are the same, so the
    numbers belong together; after a longer break it is another sitting.

    Programs that are almost never games (browsers, players) are ignored.
    Sessions shorter than a minute are dropped. step() does one cycle and
    runs in a worker thread, so the window never waits for it."""
    STEP = 2.0
    safe = False            # anti-cheat safe mode: do not look at other programs
    START_AFTER = 6         # s of steady frames before a session starts
    END_AFTER = 20          # s without frames = the game ended
    CLOSED_AFTER = 4        # ... or this, when its program is gone too
    MIN_SECONDS = 60        # recorded for less than this: opened by accident, not kept
    RESUME = 300            # s a game may be closed and still go on in the same session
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
            "jit",
            # 1.42.0: the hottest point of the graphics card, when it reports one
            "g_hot")

    def __init__(self, fps, cpu, gpu, store, enabled=lambda: True):
        self.fps, self.cpu, self.gpu, self.store = fps, cpu, gpu, store
        self.enabled = enabled      # (always, since 1.42.0; the tests can hold it back)
        from lmonitor.engine.telemetry import CpuLoad  # a later part: imported when used
        self.load = CpuLoad()
        self.cur = None
        self.cand = None            # (pid, since) while a game is being confirmed
        self.busy = False
        self.version = 0            # +1 whenever a session was saved
        self.left = None            # the session that ended last, as long as it may go on (_go_on)
        self._left_read = False
        self.procs = {}             # psutil.Process objects (cpu% needs history)
        self._bg = None
        self.extra = lambda: {}     # the backend adds the power plan / graphics driver
        self.after = None           # done after every step on the same thread: step(now) of ProgramWatch
        self.taken = lambda pid: False      # is this program watched on request already?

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
        try:
            if self.after:
                self.after(time.time())
        except Exception:
            Logger.error("program watch step")
        finally:
            self.busy = False

    # ---- one cycle
    def step(self, now):
        if not self.enabled():
            self.cand = None
            if self.cur is not None:
                self.finish(now)
            return
        if self.cur is None:
            self._look_for_game(now)
        else:
            self._sample(now)

    def _look_for_game(self, now):
        cur = self.fps.current()
        if cur is None or self.taken(cur[0]) or never_game(*cur[:2]):
            self.cand = None
            return
        pid, name = cur
        if self.cand is None or self.cand[0] != pid:
            self.cand = (pid, now)
            return
        if now - self.cand[1] >= self.START_AFTER:
            base = self.fps.counters(pid)
            if base is None:
                return
            since, self.cand = self.cand[1], None
            self._begin(pid, name, base, now)
            self._go_on(since)

    def _begin(self, pid, name, base, now):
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
                    "sid": None, "extra": self._extra(),
                    "ptime": self._ptime(pid), "paused": False,
                    "acc": [0, 0.0, [0] * 4001, {}], "gaps": [], "shift": 0.0,
                    "marks": [], "hold": [], "own": None}
        self.cur["extra"].update(self._build(pid))
        self.cur["opt"] = self._options(pid, self.cur["title"])

    # ---- closed and opened again: the same session goes on
    def _keep_path(self):
        return os.path.join(os.path.dirname(self.store.path), "session_last.json") if self.RESUME and getattr(self.store, "path", None) else None

    @staticmethod
    def _fold(cur):
        """All frames counted so far: [frames, ms, {frame time step: frames}, {how Windows showed them: frames}]."""
        acc, b = cur["acc"], cur["base"]
        m0, modes = (b[3] if len(b) > 3 else {}), dict(acc[3])
        for k, v in (cur.get("modes") or {}).items():
            modes[k] = modes.get(k, 0) + v - m0.get(k, 0)
        return [acc[0] + cur["last"][0] - b[0], acc[1] + cur["last"][1] - b[1],
                [x + y - z for x, y, z in zip(acc[2], cur["hist"], b[2])], modes]

    KEPT = ("name", "pid", "ptime", "start", "sid", "n", "scans", "approx", "apps", "normal", "pcount", "pms", "gaps", "shift", "extra", "marks")

    def _keep(self, cur, end):
        """Remember what a session needs to go on, also over a crash of Lmonitor (its readings are in the store)."""
        path = self._keep_path()
        if path is None or cur["sid"] is None:
            return
        try:
            f, few = self._fold(cur), lambda h: {str(i): v for i, v in enumerate(h) if v}
            d = dict({k: cur.get(k) for k in self.KEPT}, end=end, acc=[f[0], f[1], few(f[2]), f[3]], phist=few(cur["phist"]))
            with open(path + ".tmp", "w", encoding="utf-8") as fh:
                json.dump(d, fh)
            os.replace(path + ".tmp", path)
        except Exception:
            Logger.error("session keep")

    def forget(self):
        """Delete my history: nothing goes on from a session that is gone. One that still runs is saved as a new row."""
        self.left, self._left_read = None, True
        if self.cur is not None:
            self.cur["sid"] = None
        path = self._keep_path()
        if path and os.path.exists(path):
            os.remove(path)

    def _last(self):
        """The session that ended last: from memory, once after a start from the file."""
        if self.left is None and not self._left_read:
            path = self._keep_path()
            if path and os.path.exists(path):
                try:
                    with open(path, encoding="utf-8") as fh:
                        d = json.load(fh)

                    def full(h):
                        out = [0] * 4001
                        for i, v in h.items():
                            out[int(i)] = v
                        return out
                    d["acc"][2], d["phist"] = full(d["acc"][2]), full(d["phist"])
                    self.left = d
                except Exception:
                    Logger.error("session last")
        self._left_read = True
        return self.left

    def _go_on(self, since):
        """The game that just began: is it the one that closed a moment ago? Then its session goes on. -> did it?"""
        cur = self.cur
        old = self._last() if self.RESUME else None
        if old is None or cur is None:
            return False
        gap = since - old["end"]
        if (old["name"] or "").lower() != (cur["name"] or "").lower() or not -5 <= gap <= self.RESUME:
            return False
        c = old.get("c")
        if old["sid"] is not None:                       # (not when it was deleted in the meantime)
            c = self.store.samples(old["sid"])
        if not c or not c.get("t"):
            return False
        n, gap = len(c["t"]), max(1.0, gap)
        for k in self.KEYS:
            if len(c.get(k) or []) != n:
                c[k] = [None] * n
        same = old.get("ptime") is not None and old["pid"] == cur["pid"] and abs(old["ptime"] - (cur["ptime"] or 0)) < 1
        at = old["end"] - old["start"] - old["shift"]
        cur.update({k: old[k] for k in ("start", "sid", "n", "scans", "approx", "apps", "normal", "pcount", "pms", "phist", "extra")})
        cur.update(c=c, acc=old["acc"], shift=old["shift"] + gap, marks=list(old.get("marks") or []),
                   # the same launch of the game: it was Lmonitor that was closed
                   gaps=list(old["gaps"]) + [{"at": round(max(0.0, at), 1), "secs": round(gap), "who": "app" if same else "game"}])
        if old.get("opt"):
            cur["opt"] = old["opt"]
        self.left = None
        return True

    @staticmethod
    def gap_text(g):
        """[en, fa] of the small mark where a session was joined."""
        s = int(g["secs"])
        en, fa = ("%d s" % s, "\u2066%d\u2069 ثانیه" % s) if s < 90 else ("%d min" % round(s / 60), "\u2066%d\u2069 دقیقه" % round(s / 60))
        if g["who"] == "you":               # 1.45.0: from the phone
            return ["You paused the recording for %s" % en, "%s ضبط را مکث کردی" % fa]
        return (["The game was closed for %s and opened again" % en, "بازی %s بسته بود و دوباره باز شد" % fa] if g["who"] == "game"
                else ["Lmonitor was closed for %s, the game went on" % en, "Lmonitor %s بسته بود و بازی ادامه داشت" % fa])

    # ---- the player's own mark (1.43.0)
    MARKS = 50                  # in one session: more could not be told apart on the chart

    def mark(self, now=None):
        """The player pressed the key: remember this moment of the running game. What was measured then is in the samples. -> done?"""
        cur = self.cur
        if cur is None or len(cur["marks"]) >= self.MARKS:
            return False
        cur["marks"].append(round(max(0.0, (time.time() if now is None else now) - cur["start"] - cur["shift"]), 1))
        return True

    @staticmethod
    def _build(pid):
        try:
            return file_build(psutil.Process(pid).exe())
        except Exception:
            return {}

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

    def _options(self, pid, title):
        """1.42.0: the game's own graphics settings, from the file it keeps them in (offline games only), or None."""
        if self.safe:
            return None
        try:
            return GameOptions(psutil.Process(pid).exe(), title)
        except psutil.Error:
            return None
        except Exception:
            Logger.error("session game options")
            return None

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
            cur["ms"] = ms                       # counted later, when it is sure that this moment was played (_count)
        return out

    HOLD = 4       # samples a moment waits before its frames are counted
    LOOK = 40                   # samples looked at to judge them

    def _count(self, cur, every=False):
        """The played frames only (no loading screen, menu or pause): the session's played FPS and lows. A pause menu is known
        only after a few seconds (SessionSmart.left_out), so the newest moments wait; every: the session ends, count them too."""
        hold, c, n = cur["hold"], cur["c"], len(cur["c"]["t"])
        if not hold or not (every or hold[0][0] < n - self.HOLD):
            return
        nm = cur.get("normal") or {}
        if cur["own"] is None or n % 15 == 0 or every:
            cur["own"] = SessionSmart.own(c)
        lo = max(0, min(hold[0][0], n - self.HOLD) - (self.LOOK - self.HOLD))
        state = SessionSmart.left_out({k: c[k][lo:] for k in SessionSmart.LEFT_KEYS}, nm.get("fps") or cur["own"][0], max(nm.get("g") or 0, cur["own"][1] or 0))[0]
        while hold and (every or hold[0][0] < n - self.HOLD):
            i, ms = hold.pop(0)
            if i < lo or state[i - lo] is None:
                for m in ms:
                    cur["phist"][min(4000, int(m * 4))] += 1
                cur["pcount"] += len(ms)
                cur["pms"] += sum(ms)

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

    def _drawing(self, cur, now):
        """Does the game draw? False: this moment is not recorded (it waits, or it was closed: then the session ends)."""
        if not self.fps.recent(cur["pid"], self.CLOSED_AFTER) and not self._alive(cur):
            self.finish(cur["last_frame"])       # closed: no need to wait, it may be opened again in a moment
            return False
        if not self.fps.recent(cur["pid"], self.END_AFTER):
            # No frames for a while. If the same launch of the game is still running (it was
            # minimized, or you alt-tabbed away) this is NOT the end of the session: nothing is
            # recorded meanwhile and it goes on when the game draws again. Before, every
            # alt-tab of 20 s+ ended the session and coming back made a second one.
            if self._alive(cur) and now - cur["last_frame"] < self.PAUSE_MAX:
                cur["paused"] = True
                return False
            self.finish(cur["last_frame"])
            return False
        cur["paused"] = False
        return True

    def _sample(self, now):
        cur, fps = self.cur, self.fps
        if not self._drawing(cur, now):
            return
        c = cur["c"]
        t = now - cur["shift"]
        counters = fps.counters(cur["pid"])
        f, dc = None, 0
        if counters is not None and counters[0] < cur["last"][0]:
            # PresentMon forgot the game while it drew nothing and counts from 0 again:
            # keep what was counted so far
            cur["acc"] = self._fold(cur)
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
        hole = t - c["t"][-1] if c["t"] else 0
        usual = SessionSmart._med([x for x in c["fps"][-30:] if x]) or 0       # (not only the last one: a menu may draw 600)
        if hole > 10 and dc <= 0.5 * usual * hole:      # the PC slept: a pause, no played time. (Frames came all the while: only this reading was late)
            for k in self.KEYS:
                c[k].append(c["t"][-1] + 0.1 if k == "t" else None)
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
        row = {"t": t, "fps": f, "c_use": self.load.read(), "c_temp": ct,
               "c_clk": cc, "c_pow": cp, "g_use": gu, "g_temp": gt, "g_clk": gk, "g_pow": gp,
               "vram": mem[0] if mem else None,
               "vram_total": mem[1] if mem else None,
               "ram": vm.percent, "avail": vm.available / 1024 ** 3,
               "g_plim": getattr(self.gpu, "power_limit", None),
               "g_therm": getattr(self.gpu, "thermal", None)}       # 1.41.0: the driver's own "slowed by heat"
        try:
            row["g_hot"] = self.gpu.hot()
        except Exception:
            row["g_hot"] = None                 # a reader without one
        row.update(self._more(cur, now, f, gu))
        for k in self.KEYS:
            c[k].append(row[k])
        cur["n"] += 1
        cur["hold"].append((len(c["t"]) - 1, cur.pop("ms", None) or []))
        self._count(cur)
        if cur["n"] % self.SCAN_EVERY == 1 and not self.safe:
            top = self._scan_apps(cur)
            if top is not None:
                c["bg"][-1] = top               # the busiest other app at this moment ("" = none was busy)
        if cur["n"] % self.CHECKPOINT == 0 and now - cur["start"] - cur["shift"] >= self.MIN_SECONDS:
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
        self._count(cur, every=True)
        self.left = dict(cur, end=end, acc=self._fold(cur)) if self.RESUME else None
        if end - cur["start"] - cur["shift"] < self.MIN_SECONDS or cur["n"] < 5:
            if cur["sid"] is not None:           # saved once while it ran, but too short in the end: it stayed "running" in the list
                try:
                    self.store.delete([cur["sid"]])
                except Exception:
                    Logger.error("session drop")
                self.version += 1
            return None
        return self._save(cur, end, live=False)

    def _save(self, cur, end, live):
        """Write the session so far (a new row, then updates of that row).
        Uses the counters kept at the last sample: PresentMon may already have
        forgotten the program when the game has just closed."""
        count, ms, hist, modes = self._fold(cur)
        frames = {"count": count, "total_ms": ms}
        modes = {k: v for k, v in modes.items() if v > 0}
        frames.update(FpsMonitor.lows(hist, count))
        meta = {"game": cur["name"], "start": cur["start"], "end": end - cur["shift"],       # without the time it was closed
                "c_approx": cur["approx"], "apps": cur["apps"],
                "scans": cur["scans"], "cpu_name": getattr(self.cpu, "name", ""),
                "gpu_name": self.gpu.display_name()}
        meta.update(cur.get("extra") or {})
        c, state, smart, slept = cur["c"], [], None, 0
        try:                                     # 1.41.0: what limited the game, moment by moment
            smart = SessionSmart.analyze(c, cur.get("normal"), cur.get("hz"), "rtss.exe" in cur["apps"],
                                         [cur["start"] + g["at"] for g in cur["gaps"]], state)
        except Exception:
            Logger.error("session smart")
        if self._about(cur):                     # a watched program works behind other windows: nothing of it is a pause
            state = []
            if smart:
                smart["pauses"] = []
            slept = sum(b - a for a, b in zip(c["t"], c["t"][1:]) if b - a > 10)        # ... but the time the PC slept is not watched time
        # 1.43.0: a pause is in none of the numbers (heat, load and power are the played ones too)
        if state.count("pause") and len(state) - state.count("pause") >= 5:
            c = {k: [x for x, st in zip(v, state) if st != "pause"] for k, v in c.items()}
        elif not live and state and state.count("pause") == len(state):       # open behind other windows the whole time: never played
            if cur["sid"] is not None:
                try:
                    self.store.delete([cur["sid"]])
                except Exception:
                    Logger.error("session drop")
                self.version += 1
            return None
        summary = SessionAnalyzer.summarize(c, meta, frames)
        summary["end"] = end
        if cur["gaps"]:
            summary["gaps"] = cur["gaps"]
        if cur.get("marks"):
            summary["marks"] = list(cur["marks"])
        summary.update({k: meta[k] for k in ("mode", "exe_ver", "exe_size") if meta.get(k)})
        tot = sum(modes.values())
        # how Windows showed the game: a window above a full-screen game (an overlay) can take
        # it out of the fast "independent flip" path - this shows whether that happened
        summary["present_modes"] = {k: round(v / tot, 3) for k, v in modes.items()} if tot else {}
        summary["overlay"] = meta.get("overlay")
        if smart is not None:
            pc = cur.get("pcount", 0)
            if pc:
                lw = FpsMonitor.lows(cur["phist"], pc)
                smart["play_avg"] = round(1000.0 * pc / cur["pms"], 1) if cur.get("pms") else None
                smart["play_low1"] = round(lw["low1"], 1) if lw["low1"] and pc >= SessionAnalyzer.MIN_FRAMES_LOW1 else None
                smart["play_low01"] = round(lw["low01"], 1) if lw["low01"] and pc >= SessionAnalyzer.MIN_FRAMES_LOW01 else None
            summary["smart"] = smart
            last = end - cur["shift"] - cur["c"]["t"][0] if cur["c"]["t"] else 0      # (what came after the last frame is not in the length)
            away = round(slept + sum(max(0, min(p["secs"], last - p["at"])) for p in smart.get("pauses") or []))
            if away:
                summary["paused"] = away
            summary = SessionReport.played(summary)          # the list, the comparison and the picture show these numbers too
        try:
            opts = cur["opt"].session(cur["start"], end) if cur.get("opt") else None
            if opts:
                summary["opts"] = opts
        except Exception:
            Logger.error("session game options")
        summary["live"] = live
        summary.update(self._about(cur))
        try:
            if cur["sid"] is None:
                cur["sid"] = self.store.save(summary, cur["c"])
            else:
                self.store.update(cur["sid"], summary, cur["c"])
        except Exception:
            Logger.error("session save")
            return None
        self.version += 1
        if self.left is not None and self.left["start"] == cur["start"]:
            self.left["sid"] = cur["sid"]
        self._keep(cur, end)
        return cur["sid"]

    def _about(self, cur):
        """More for the summary (ProgramWatch: what the program itself used)."""
        return {}

    def stop(self):
        if self.cur is not None:
            self.finish(time.time())

    # ---- what the window shows
    def status(self):
        """-> (text, recording?)"""
        cur = self.cur
        if not self.enabled():
            return "Session recording is off", False
        if cur is not None:
            s = int(time.time() - cur["start"] - cur["shift"])
            return (f"Recording {cur['name']}  {s // 3600:d}:{s % 3600 // 60:02d}"
                    f":{s % 60:02d}", True)
        if not self.fps.alive:
            return "The part that counts FPS (PresentMon) is not running", False
        return "Waiting for a game to open", False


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
        """The saved findings in today's plain words (1.42.0): the sentence is made from what the session measured, so
        older sessions speak plainly too. "Background apps" by today's rule (SessionAnalyzer.pressed)."""
        def peak(k):
            v = s.get(k)
            return v[1] if isinstance(v, (list, tuple)) and len(v) > 1 else None

        def heat(k, sev):
            t = peak(k)
            top = " Hottest: %.0f °C." % t if t is not None else ""
            st = s.get("gpu_status" if k == "g_temp" else "cpu_status")
            if st == "possible":
                return "It got hot and slowed itself down." + top
            if st == "clock_dip":
                return "It ran slower for a while, but not because of heat." + top
            if st in ("ok", "cool") or (st is None and sev == "ok"):
                return "Heat did not slow it down." + top
            if st == "hot_no_drop":
                return "It got hot, but it did not slow down." + top
            if st == "no_temp" or t is None:
                return "Its temperature could not be read."
            return "It got hot. Lmonitor could not see if it also slowed down." + top
        out, heavy = [], SessionAnalyzer.pressed(s)
        drops = s.get("drops") or []
        vp, vt = s.get("vram_peak"), s.get("vram_total")
        for fd in s.get("findings") or []:
            t, sev, text = fd.get("title"), fd.get("sev"), fd.get("text", "")
            if t == "Background apps":
                sev = "notice" if heavy else "ok"
                text = ("Busy during the game: %s." % ", ".join(a["name"] for a in heavy[:3])) if heavy else "No other program was using much of the PC."
            elif t in ("GPU temperature / clock", "CPU temperature / clock"):
                text = heat("g_temp" if t[0] == "G" else "c_temp", sev)
            elif t == "RAM":
                p = peak("ram")
                full = " Fullest: %.0f%%." % p if p is not None else ""
                text = ("RAM almost ran out. The game may pause for a moment when that happens." if sev == "warn"
                        else "There was enough RAM." if sev == "ok" else "RAM could not be read.") + (full if sev in ("warn", "ok") else "")
            elif t == "VRAM":
                full = " Fullest: %.0f%%." % (vp / vt * 100) if vp is not None and vt else ""
                text = ("VRAM was almost full. The game may pause for a moment when that happens." if sev == "notice"
                        else "There was enough VRAM." if sev == "ok" else "VRAM could not be read.") + (full if sev in ("notice", "ok") else "")
            elif t == "Frame-rate drops":
                if drops:
                    w = min(drops, key=lambda e: e["low"] / max(1, e["before"]))
                    text = "%s The worst: from %.0f to %.0f FPS." % (SessionReport.fell(len(drops)), w["before"], w["low"])
                else:
                    text = "FPS never fell suddenly."
            out.append(dict(fd, sev=sev, text=text, name=SessionView.CHECKS.get(t, t)))
        return out

    # the saved title -> what the page calls it
    CHECKS = {"GPU temperature / clock": "Graphics card and heat", "CPU temperature / clock": "Processor and heat", "RAM": "RAM", "VRAM": "VRAM",
              "Background apps": "Other programs", "Frame-rate drops": "Sudden FPS falls"}

    @classmethod
    def measures(cls, s, smart=False):
        """Every measured number of a session for "All measurements" (1.41.1: cards; it was rows of text), without the
        ones the report already shows on top (average FPS, 1% Low, hitches, the hottest temperatures):
        {groups: [{title, items: [{label, value, note}]}], checks: [{title, sev, word, text}], apps: [{name, cpu, ram}]}.
        smart: the report has its own drops (SessionSmart). A number that was not measured is left out."""
        def pair(k):
            v = s.get(k) or [None, None]
            return (v[0], v[1]) if isinstance(v, (list, tuple)) and len(v) > 1 else (None, None)

        groups = []

        def group(title, *items):
            items = [x for x in items if x]
            if items:
                groups.append({"title": title, "items": items})

        def item(label, value, note=""):
            return {"label": label, "value": value, "note": note}

        def use(label, k):
            a, b = pair(k)
            return None if a is None else item(label, "%.0f%%" % a, "highest: %.0f%%" % (b if b is not None else a))

        def num(label, k, unit):
            a, b = pair(k)
            return None if a is None else item(label, "%.0f %s" % (a, unit), "highest: %.0f %s" % (b if b is not None else a, unit))

        def temp(label, k):
            a, _ = pair(k)
            return None if a is None else item(label, "%.0f °C" % a, "average")
        ft = list(s.get("ft") or []) + [None] * 3
        group("Smoothness",
              item("0.1% Low", "%.0f FPS" % s["low01"]) if s.get("low01") else None,
              item("Average Frame time", "%.1f ms" % ft[0]) if ft[0] else None,
              item("Frame count", "{:,}".format(int(s["frames"]))) if s.get("frames") else None)
        vp, vt = s.get("vram_peak"), s.get("vram_total")
        group("How busy your PC was", use("Processor", "c_use"), use("Graphics card", "g_use"), use("Memory (RAM)", "ram"),
              item("VRAM", "%.1f GB" % vp, "at the fullest moment, of %.0f GB" % vt) if vp is not None and vt else None)
        group("Temperature, power and clock",
              temp("Processor temperature", "c_temp"), temp("Graphics card temperature", "g_temp"), temp("Hot spot", "g_hot"),
              num("Processor power use", "c_pow", "W"), num("Graphics card power use", "g_pow", "W"),
              num("Processor clock", "c_clk", "MHz"), num("Graphics card clock", "g_clk", "MHz"))
        group("Settings during the game",
              item("Power mode", s["plan"]) if s.get("plan") else None,
              item("Graphics driver", str(s["driver"])) if s.get("driver") else None,
              item("Lmonitor overlay", "on" if s["overlay"] else "off") if s.get("overlay") is not None else None)
        checks = []
        for f in cls.findings(s):
            if smart and f.get("title") == "Frame-rate drops":
                continue
            checks.append({"title": f["name"], "sev": f["sev"], "word": cls.SEV.get(f["sev"], "Unknown"), "text": f["text"]})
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
        "cpu_hot": (30, "The processor is very hot.",
                    "Check that the air vents are not blocked and the fans are clean. A laptop stays cooler on a hard surface."),
        "gpu_hot": (30, "The graphics card is very hot.",
                    "Check that the air vents are not blocked and the fans are clean. You can also lower the game's graphics settings a little."),
        "gpu_throttle": (5, "The graphics card got hot and slowed itself down.",
                         "Games may run slower until it cools down. Clean the fans and vents and leave room for the air."),
        "cpu_jump": (0, "The processor got hot very fast, without more work to do.",
                     "A fan may have stopped, or an air vent is blocked. Check that the fans turn."),
        "gpu_jump": (0, "The graphics card got hot very fast, without more work to do.",
                     "A fan may have stopped, or an air vent is blocked. Check that the fans turn."),
        "vram_full": (30, "The graphics card's own memory (VRAM) is almost full.",
                      "The game may pause for a moment now and then. Lower \"Texture quality\" in its settings."),
        "ram_full": (30, "RAM is almost full.",
                     "Close programs you do not need, like a browser with many tabs."),
        "disk_full": (0, "A drive is almost full.",
                      "Less than a tenth is free. Open Storage to see what you can clean."),
        "batt_worn": (0, "Your battery has worn out.",
                      "It holds less than 70% of the charge it held when new. That is normal after a few years."),
        "fps_drop": (3, "FPS fell a lot.",
                     "Something slowed the game down. After playing, open Sessions to see what it was."),
    }
    # the tray message is made in Python, so its Persian text lives here (fa.js has the same)
    FA = {
        "cpu_hot": ("پردازنده خیلی داغ شده است.",
                    "ببین جلوی دریچه‌های هوا باز و فن‌ها تمیز باشند. لپ‌تاپ روی سطح سفت خنک‌تر می‌ماند."),
        "gpu_hot": ("کارت گرافیک خیلی داغ شده است.",
                    "ببین جلوی دریچه‌های هوا باز و فن‌ها تمیز باشند. می‌توانی تنظیمات گرافیک بازی را هم کمی پایین بیاوری."),
        "gpu_throttle": ("کارت گرافیک داغ شد و خودش را کند کرد.",
                         "تا خنک شود شاید بازی‌ها کندتر باشند. فن‌ها و دریچه‌ها را تمیز کن و برای هوا جا بگذار."),
        "cpu_jump": ("پردازنده خیلی سریع داغ شد، بدون اینکه کارش بیشتر شود.",
                     "شاید یک فن ایستاده یا جلوی دریچه‌ی هوا بسته است. ببین فن‌ها می‌چرخند یا نه."),
        "gpu_jump": ("کارت گرافیک خیلی سریع داغ شد، بدون اینکه کارش بیشتر شود.",
                     "شاید یک فن ایستاده یا جلوی دریچه‌ی هوا بسته است. ببین فن‌ها می‌چرخند یا نه."),
        "vram_full": ("حافظه‌ی خود کارت گرافیک (VRAM) تقریباً پر است.",
                      "شاید بازی گاهی لحظه‌ای مکث کند. در تنظیمات بازی، «کیفیت بافت» (Texture) را پایین بیاور."),
        "ram_full": ("RAM تقریباً پر است.",
                     "برنامه‌هایی را که لازم نداری ببند، مثلاً مرورگری با تب‌های زیاد."),
        "disk_full": ("یک درایو تقریباً پر است.",
                      "کمتر از یک‌دهم آن خالی است. «ذخیره‌سازی» را باز کن تا ببینی چه چیزی را می‌شود پاک کرد."),
        "batt_worn": ("باتری‌ات فرسوده شده است.",
                      "کمتر از 70% شارژ روز اولش را نگه می‌دارد. بعد از چند سال این عادی است."),
        "fps_drop": ("FPS خیلی پایین آمد.",
                     "چیزی بازی را کند کرد. بعد از بازی، «جلسه‌ها» را باز کن تا ببینی چه بود."),
    }
    CPU_HOT, GPU_HOT = 90, 85           # °C, held for the rule's time (1.43.0: they were 96 and 88)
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

    @classmethod
    def fell(cls, hist, fps, now):
        """A big drop: the FPS is under half of what was usual in the last minute (hist: (time, fps))."""
        past = [f for t, f in hist if 5 < now - t <= 65]
        if len(past) < 10:
            return False
        usual = sorted(past)[len(past) // 2]
        return usual >= cls.FPS_MIN_USUAL and fps < usual * cls.FPS_FALL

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
            if self.fell(self.fps_hist, fps, now):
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

    @staticmethod
    def same(a, b):
        """Is it the same part? Windows and the sensor library write one processor in two ways
        ("Intel(R) Core(TM) i7" / "Intel Core i7"): that is not a new processor."""
        def plain(v):
            v = re.sub(r"\((?:r|tm|c)\)|[\u00ae\u2122]|\bcpu\b|@.*$", " ", str(v), flags=re.I)
            return " ".join(v.lower().split())
        return plain(a) == plain(b)

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
        except Exception:
            return {}
        if not isinstance(d, dict):
            return {}
        # "changes" that were only another way of writing (before 1.42.0) are not shown any more
        d["changes"] = [c for c in d.get("changes") or [] if isinstance(c, dict) and not self.same(c.get("before"), c.get("after"))]
        return d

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
            if old not in (None, "") and not self.same(old, v):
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
        if sm.get("live") or sm.get("benchmark") or SessionSmart.real_secs(sm) < cls.MIN_SECS:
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
        return {"sev": "notice", "text": "Your %s now gets about %d° hotter than in its first week." % (name, round(d)),
                "why": "With the same work and the same power use. Cleaning the fans usually helps.",
                "go": "Cooling test", "icon": "fan"}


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
                and SessionSmart.real_secs(x) >= SessionReport.MIN_COMPARE_SECS]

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
                    add("notice", "%s now has about %.0f%% %s FPS than before." % (e["name"], abs(e["d"]), "more" if e["d"] > 0 else "less"),
                        "%s changed: %d %s before, %d after. There can be another reason."
                        % ("The driver" if c["key"] == "driver" else "Windows", e["before"], "session" if e["before"] == 1 else "sessions", e["after"]))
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
                        "%s ran %s than usual." % (name, "better" if t["better"] else "worse"),
                        "Average FPS %s." % t["text"])
                if t["label"] == "GPU hottest" and not t["better"]:
                    add("notice", "Your graphics card got hotter than usual in %s." % name, "Hottest point %s." % t["text"])
                if t["label"] == "CPU hottest" and not t["better"]:
                    add("notice", "Your processor got hotter than usual in %s." % name, "Hottest point %s." % t["text"])
            vp, vt = last.get("vram_peak"), last.get("vram_total")
            if vp and vt and vp / vt >= 0.9:
                add("notice", "VRAM was almost full in %s." % name,
                    "It used %.1f of %.1f GB. If the game pauses now and then, lower \"Texture quality\"." % (vp, vt))
            for n in SessionReport.noticed(last):
                if n["sev"] == "warn":
                    add("warn", n["text"], "In your last session of %s." % name)
        if scan_issues:
            for i in scan_issues:
                if i.get("id") in ("ev_kernel41", "ev_bugcheck") and i.get("sev") in ("warn", "notice"):
                    add("notice", i["title"], (i.get("evidence") or [""])[0])
        if not out:
            if done:
                add("ok", "Your PC is working normally.",
                    "No warnings, nothing has changed, and your games run as usual.")
            else:
                add("info", "Lmonitor is still getting to know your PC.",
                    "Play a game for at least a minute. Lmonitor then knows what is normal for your PC.")
        out.sort(key=lambda o: cls.SEV.get(o["sev"], 9))
        return out[:cls.MAX]


class SessionSmart:
    """What limited a game, moment by moment (1.41.0) - worked out by itself from the samples (every 2 s).

    Each sample gets one state:
      pause    - the game was not in front (alt-tab, minimized), drew no frames, or its pause menu was open (left_out);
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
    VERSION = 3                 # 2 (1.41.1): the cap's source, the readings at the cap, the limiter by name; 3 (1.43.0): pauses
    STEP = 2.0
    MIN_PLAY = 15               # played samples (30 s) before anything is said
    CAP_SHARE = 0.25            # share of the played time on one level to call it a cap
    CAP_TOL = 0.04              # within 4 % of the level
    CAP_ABOVE = 0.08            # at most this share of the time over the level (a cap is a ceiling)
    DROP = 0.75                 # under 75 % of the reference
    SETTLE = 10                 # s at the start of a session in which no drop is counted
    SETTLE_END = 20             # ... and before the last moment the game was in front: closing a game is no drop
    BAD_SHARE, BAD_HOUR, BAD_HITCH = 0.03, 10, 10.0     # not smooth: slow for 3 % of the time, 10 drops an hour, 10 short pauses a minute
    ROUGH_LOW = 0.6             # 1% Low under 60 % of the average: some moments were clearly slower (sessions without counted pauses)
    # Windows' own programs: "close svchost.exe" helps nobody
    WIN_APPS = {"svchost.exe", "tiworker.exe", "trustedinstaller.exe", "dwm.exe", "csrss.exe", "services.exe", "lsass.exe", "wininit.exe", "winlogon.exe",
                "explorer.exe", "searchindexer.exe", "searchhost.exe", "searchprotocolhost.exe", "searchfilterhost.exe", "msmpeng.exe", "mpdefendercoreservice.exe", "nissrv.exe",
                "wmiprvse.exe", "compattelrunner.exe", "taskhostw.exe", "runtimebroker.exe", "sihost.exe", "ntoskrnl.exe",
                "audiodg.exe", "wuauclt.exe", "usoclient.exe", "mousocoreworker.exe", "dllhost.exe", "conhost.exe", "spoolsv.exe", "fontdrvhost.exe"}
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

    # ---- the pause menu of a game that goes on drawing (1.43.0). All of these together, for PAUSE_RUN samples in a row:
    PAUSE_RUN = 3               # 6 s: a door that loads or one hard moment is over by then
    PAUSE_FPS = 0.6             # at most 60 % of the usual FPS: games hold their menus at 30 of 60, or at 60 of 120 and more
    PAUSE_GPU = 0.4             # the card at 40 % of its usual load or less. At half the FPS the same picture still costs about half;
                                # less than that means the game draws much less than its world: a frozen or blurred picture
    PAUSE_GPU_MAX = 35          # ... and not over 35 %, so a heavy cutscene locked at 30 FPS stays play
    PAUSE_NEED = 40             # a game that never loads the card this much cannot be judged by it: then nothing is said
    PAUSE_EVEN = 1.15           # and steady: highest / lowest FPS of the run. A game that struggles jumps up and down
    PAUSE_SHOW = 4              # s: shorter ones are left out too, but are not worth a word
    LEFT_KEYS = ("fps", "rfps", "gen", "fg", "io", "g_use", "c_use", "core", "g_therm")

    @classmethod
    def pace(cls, c):
        """The FPS of every sample: the rendered ones where frame generation is on."""
        return [r if r and (g or 0) >= cls.GEN_ON else f for f, r, g in zip(c["fps"], c["rfps"], c["gen"])]

    @classmethod
    def own(cls, c):
        """(middle FPS, load of the graphics card in its busier moments) of the session itself: its usual while no earlier one is known."""
        at = [i for i, f in enumerate(cls.pace(c)) if f is not None and f >= 5 and c["fg"][i] is not False]
        g = sorted(c["g_use"][i] for i in at if c["g_use"][i] is not None)
        fps = cls.pace(c)
        return cls._med([fps[i] for i in at]), g[int(len(g) * 0.75)] if g else None

    @classmethod
    def left_out(cls, c, usual, g_usual):
        """What is not play -> ([None = played / "pause" / "loading" / "menu"], [why a pause is one: "away" (another window was in
        front), "still" (no new frames), "menu" (the pause menu)]). usual, g_usual: this game's FPS and load of the graphics card."""
        fps, fg, io, gu = cls.pace(c), c["fg"], c["io"], c["g_use"]
        n = len(fps)
        state, why = [None] * n, [None] * n
        for i in range(n):
            f, disk = fps[i], io[i] is not None and io[i] >= cls.LOAD_IO
            if fg[i] is False:
                state[i], why[i] = "pause", "away"
            elif f is None:
                state[i], why[i] = ("loading", None) if disk else ("pause", "still")
            elif f < 5 or (disk and usual and f < 0.5 * usual):
                state[i] = "loading"
            elif usual and f > cls.MENU_X * usual and (gu[i] is None or gu[i] < 90):
                state[i] = "menu"
        if usual and (g_usual or 0) >= cls.PAUSE_NEED:
            top = min(cls.PAUSE_GPU_MAX, cls.PAUSE_GPU * g_usual)

            def light(i):
                return state[i] is None and fps[i] <= cls.PAUSE_FPS * usual and gu[i] is not None and gu[i] <= top and not c["g_therm"][i]

            def held_back(i):       # a full core: the processor may be what holds the game back (one busy moment of another program is not)
                k = c["core"][i] if c["core"][i] is not None else c["c_use"][i]
                return k is not None and k >= cls.CORE_FULL
            i = 0
            while i < n:
                j, lo, hi = i, None, None
                while j < n and light(j) and max(hi or 0, fps[j]) <= cls.PAUSE_EVEN * min(lo or 1e9, fps[j]):
                    lo, hi = min(lo or 1e9, fps[j]), max(hi or 0, fps[j])
                    j += 1
                if j - i >= cls.PAUSE_RUN and sum(held_back(x) for x in range(i, j)) * 2 < j - i:
                    state[i:j], why[i:j] = ["pause"] * (j - i), ["menu"] * (j - i)
                i = max(j, i + 1)
        # the sample in which a pause began or ended is half a pause: its low FPS is no drop
        for i in [i for i in range(n) if state[i] == "pause"]:
            for k in (i - 1, i + 1):
                if 0 <= k < n and state[k] != "pause" and fps[k] is not None and usual and fps[k] < cls.DROP * usual and (io[k] or 0) < cls.LOAD_IO:
                    state[k], why[k] = "pause", why[i]
        return state, why

    @classmethod
    def pauses(cls, state, why, t):
        """[{at, secs, why}]: the pauses of PAUSE_SHOW s and more. A game that drew nothing for long was not recorded meanwhile: the
        clock went on, so the hole between two samples counts."""
        out, n, i = [], len(state), 0
        while i < n:
            j = i
            while j < n and state[j] == "pause":
                j += 1
            if j > i:
                end = t[j] if j < n else t[j - 1] + cls.STEP
                if end - t[i] >= cls.PAUSE_SHOW:
                    w = why[i:j]
                    out.append({"at": round(t[i] - t[0], 1), "secs": round(end - t[i]), "why": max(sorted(set(w)), key=w.count)})
            i = max(j, i + 1)
        return out

    # ---- the texts (English, Persian): engine-made sentences carry both languages
    T = {                       # what happened at a drop (1.42.0: plain words)
        "thermal_drv": ("The graphics card got hot and slowed itself down.", "کارت گرافیک داغ شد و خودش را کند کرد."),
        "thermal_cpu": ("The processor got hot and slowed itself down.", "پردازنده از گرما کند شد."),
        "battery": ("The laptop was running on its battery, so Windows kept it slower.", "لپ‌تاپ با باتری کار می‌کرد، برای همین ویندوز آن را کندتر نگه داشت."),
        "power_drv": ("The graphics card reached the most power it may use.", "کارت گرافیک به بیشترین برقی رسید که اجازه دارد مصرف کند."),
        "ram": ("RAM was almost full.", "RAM تقریباً پر بود."),
        "bg": ("Another program (%s) was busy at that moment: %s.", "یک برنامه‌ی دیگر (%s) در همان لحظه مشغول بود: %s."),
        "win": ("Windows itself was busy in the background at that moment (for example with an update).", "خود ویندوز در همان لحظه در پس‌زمینه مشغول بود (مثلاً با یک به‌روزرسانی)."),
        "stream": ("The game was loading a new area from the drive.", "بازی داشت یک بخش تازه را از درایو می‌خواند."),
        "vram": ("The graphics card's own memory (VRAM) was almost full.", "حافظه‌ی خود کارت گرافیک (VRAM) تقریباً پر بود."),
        "cpu": ("The processor could not keep up, so the graphics card had to wait.", "پردازنده نمی‌رسید و کارت گرافیک منتظرش ماند."),
        "gpu": ("This part of the game was heavier for the graphics card.", "این بخش بازی برای کارت گرافیک سنگین‌تر بود."),
        "unknown": ("Lmonitor could not see the reason.", "Lmonitor نتوانست دلیلش را ببیند."),
    }
    TIPS = {
        "thermal_drv": ("Clean the fans and air vents. The cooling test (in Hardware) shows if it helped.", "فن‌ها و دریچه‌های هوا را تمیز کن. «آزمون خنک‌کننده» در سخت‌افزار نشان می‌دهد کمک کرد یا نه."),
        "thermal_cpu": ("Clean the fans and air vents. The cooling test (in Hardware) shows if it helped.", "فن‌ها و دریچه‌های هوا را تمیز کن. «آزمون خنک‌کننده» در سخت‌افزار نشان می‌دهد کمک کرد یا نه."),
        "battery": ("Plug in the charger while you play.", "موقع بازی شارژر را وصل کن."),
        "power_drv": ("Check that the charger is plugged in and the strongest power mode is chosen. If so, this is normal.", "ببین شارژر وصل باشد و پرقدرت‌ترین حالت برق انتخاب شده باشد. اگر هست، این عادی است."),
        "power_desk": ("This is normal: the graphics card may not use more power than this.", "این عادی است: کارت گرافیک اجازه ندارد بیشتر از این برق مصرف کند."),
        "ram": ("Before you play, close programs you do not need, like a browser with many tabs.", "پیش از بازی برنامه‌هایی را که لازم نداری ببند، مثلاً مرورگری با تب‌های زیاد."),
        "bg": ("If you do not need %s, close it before you play.", "اگر %s را لازم نداری، پیش از بازی آن را ببند."),
        "win": ("It usually ends by itself after a while.", "معمولاً بعد از مدتی خودش تمام می‌شود."),
        "stream": ("Games load faster from an SSD (a fast drive).", "بازی‌ها از روی SSD (درایو سریع) زودتر باز می‌شوند."),
        "vram": ("Lower \"Texture quality\" in the game's settings.", "در تنظیمات بازی، «کیفیت بافت» (Texture) را پایین بیاور."),
        "cpu": ("Want more FPS? In the game, lower how far you see, crowds and shadows. They are heavy for the processor.", "FPS بیشتر می‌خواهی؟ در تنظیمات بازی فاصله‌ی دید، شلوغی و سایه‌ها را پایین بیاور. این‌ها برای پردازنده سنگین‌اند."),
        "gpu": ("Want more FPS? Lower the game's graphics settings or its resolution. If it looks good to you now, leave it.", "FPS بیشتر می‌خواهی؟ تنظیمات گرافیک یا رزولوشن بازی را پایین بیاور. اگر همین برایت خوب است، دست نزن."),
        "unknown": ("", ""),
        "cap": ("Want more FPS? Raise the FPS lock in the game's settings%s.", "FPS بیشتر می‌خواهی؟ در تنظیمات بازی قفل FPS را بالا ببر%s."),
    }
    HDD = True                  # set by the backend: is a hard disk in this PC? (without one "use an SSD" is no advice)
    LAPTOP = False              # set by the backend: the texts say "your laptop" instead of "your PC"

    @classmethod
    def tip(cls, k):
        """The tip of a cause for this PC: a desktop has no charger, and a PC with only fast drives needs no SSD."""
        if k == "power_drv" and not cls.LAPTOP:
            k = "power_desk"
        return ("", "") if k == "stream" and not cls.HDD else cls.TIPS[k]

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
        g = cls._med([(s.get("g_use") or [None])[0] for s in summaries[-10:] if not s.get("live")])
        return {"fps": round(m, 1), "ft": round(1000.0 / m, 2), "n": len(fps), "free": free["fps"] if free else None, "g": g}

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
    def analyze(cls, c, normal=None, hz=None, rtss=False, joints=(), states=None):
        """c: the session's samples ({key: [values]}); normal: learn() of this game's earlier sessions;
        hz: the screen's refresh rate; rtss: RivaTuner (a frame limiter) ran beside the game; joints: when the game was
        closed and opened again in between (the same clock as c["t"]): what lies around them is no drop either; states: a list that gets the state of every sample. -> the smart summary (small: saved with the session)."""
        n = len(c.get("t") or [])
        col = lambda k: cls.col(c, k, n)
        t, shown, gu, cu = col("t"), col("fps"), col("g_use"), col("c_use")
        # frame generation: the analysis follows the RENDERED frames; the shown FPS is kept beside it
        rfps, gen, latc = col("rfps"), col("gen"), col("lat")
        fg_i = [i for i in range(n) if gen[i] is not None and gen[i] >= cls.GEN_ON and rfps[i]]
        fgen = len(fg_i) >= max(5, 0.3 * len([x for x in shown if x]))
        fps = [rfps[i] if fgen and rfps[i] else shown[i] for i in range(n)]
        core = [k if k is not None else u for k, u in zip(col("core"), cu)]       # older sessions: the average
        ac, io, hitch = col("ac"), col("io"), col("hitch")
        ftm, sync = col("ft_med"), col("sync")
        plim, therm = col("g_plim"), col("g_therm")
        ct, ck = col("c_temp"), col("c_clk")
        ram, avail, vram, vtot, bg = col("ram"), col("avail"), col("vram"), col("vram_total"), col("bg")
        out = {"v": cls.VERSION, "hz": hz, "normal": normal, "cap": None, "play_fps": None, "play_ft": None,
               "fgen": fgen, "play_rfps": None, "lat_ms": None,
               "play_secs": 0, "left_out_secs": 0, "ref": None, "ref_kind": None, "hitches_pm": None,
               "share": {}, "drops": [], "timeline": [], "pauses": [], "verdict": None, "main": None,
               "cap_src": None, "cap_g": None, "cap_k": None, "lim": None,
               "by_core": any(k is not None for k in col("core"))}         # else only the average of all cores is known
        if n < 3:
            return out
        # 1. what is not play
        look = {k: col(k) for k in cls.LEFT_KEYS}
        look["fps"], look["rfps"] = fps, [None] * n                 # (the rendered ones are in it already)
        own, g_own = cls.own(look)
        usual = (normal or {}).get("fps") or own
        state, why = cls.left_out(look, usual, max((normal or {}).get("g") or 0, g_own or 0))
        out["pauses"] = cls.pauses(state, why, t)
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
        if states is not None:
            states.extend(state)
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
        plug = [ac[i] for i in play if ac[i] is not None]           # 1.42.0: on the battery for most of the played time?
        out["batt"] = plug.count(False) >= 0.5 * len(plug) if len(plug) >= cls.MIN_PLAY else None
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
        t1 = t[play[-1]] or t[-1] or t0
        low = [i for i in play if fps[i] < ref * cls.DROP and (t[i] or t0) - t0 >= cls.SETTLE and t1 - (t[i] or t1) >= cls.SETTLE_END
               and not any(-cls.SETTLE_END < (t[i] or 0) - j < cls.SETTLE for j in joints)]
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
            if cause == "bg" and extra["name"].lower() in cls.WIN_APPS:
                cause = "win"
            text = cls.T[cause]
            tip = cls.tip(cause)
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
        out["verdict"] = cls.verdict(out, (t[-1] or t0) - t0)
        return out

    # ---- "I just had lag" (1.45.0): what the readings say about the moments the player marked
    MARK_BACK, MARK_ON = 14.0, 3.0      # s around a mark that belong to it: one presses after it happened
    MARK_FELL = 0.85                    # under this share of the usual FPS it was a drop

    @classmethod
    def moments(cls, c, marks, hz=None, joints=()):
        """[{at, kind: "fps" / "pause" / "none", low, ref, text: [en, fa]}], one for each mark. Only what was measured then; when the PC did
        nothing unusual it says so (then it was the connection or the game itself, which Lmonitor cannot see)."""
        n, state = len(c.get("t") or []), []
        if n < 3 or not marks:
            return []
        out = cls.analyze(c, None, hz, joints=joints, states=state)
        col = lambda k: cls.col(c, k, n)
        t, shown, rfps, hitch, gu, cu, ck = col("t"), col("fps"), col("rfps"), col("hitch"), col("g_use"), col("c_use"), col("c_clk")
        fps = [r if out["fgen"] and r else f for f, r in zip(shown, rfps)]
        core = [k if k is not None else u for k, u in zip(col("core"), cu)]
        loaded = sorted(k for k, u in zip(ck, cu) if k is not None and u is not None and u >= 50)
        base = loaded[int(len(loaded) * 0.9)] if len(loaded) >= 8 else None
        ref, t0, res = out["ref"] or cls._med([f for f in fps if f]), t[0] or 0, []
        for m in marks:
            win = [i for i in range(n) if t[i] is not None and -cls.MARK_BACK <= t[i] - t0 - m <= cls.MARK_ON]
            seen = [i for i in win if fps[i]]
            x = {"at": m, "kind": "none", "low": None, "ref": None}
            low = min(seen, key=lambda i: fps[i], default=None)
            if low is None:
                x["text"] = ["FPS was not measured at this moment.", "در این لحظه FPS اندازه گرفته نشد."]
                res.append(x)
                continue
            fell = bool(ref) and fps[low] < ref * cls.MARK_FELL
            jerk = [i for i in win if hitch[i]]
            if not fell and not jerk:
                x["text"] = ["The PC worked as usual at this moment. The lag may have come from the internet or from the game itself.",
                             "کامپیوتر در این لحظه مثل همیشه کار می‌کرد. شاید لگ از اینترنت یا خود بازی بوده."]
                res.append(x)
                continue
            at = [i for i in win if fps[i] and fps[i] < ref * cls.MARK_FELL] if fell else jerk
            a, b = at[0], at[-1]
            why, _conf, extra = cls.cause(range(max(0, a - 1), b + 1), a, b, state, gu, core, col("ac"), col("g_plim"), col("g_therm"), col("c_temp"), ck,
                                          base, col("ram"), col("avail"), col("vram"), col("vram_total"), col("io"), col("bg"))
            if why == "bg" and extra["name"].lower() in cls.WIN_APPS:
                why = "win"
            en, fa = cls.T[why]
            if why == "bg":
                en, fa = en % (extra["name"], extra["what_en"]), fa % (extra["name"], extra["what_fa"])
            iso = lambda v: "\u2066%d\u2069" % round(v)
            if fell:
                x.update(kind="fps", low=round(fps[low]), ref=round(ref))
                en, fa = "FPS fell from %d to %d. %s" % (round(ref), round(fps[low]), en), "FPS از %s به %s افتاد. %s" % (iso(ref), iso(fps[low]), fa)
            else:
                x["kind"] = "pause"
                en, fa = "The picture paused for a moment (Stutter). " + en, "تصویر یک لحظه مکث کرد (Stutter). " + fa
            x["text"] = [en, fa]
            res.append(x)
        return res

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
                app = max(sorted(set(names)), key=names.count)
                key, share, conf = "bg", len(busy) / len(scans), "medium"
                L.update(app=app, cpu=round(cls._med([x[1] for x in busy if x[0] == app])))
        L.update(key=key, conf=conf, share=round(share, 3))
        L["text"], L["why"] = cls.limiter_text(L, out), cls.limiter_facts(L, out)
        return L

    SRC = {"game": ("It is probably set in the game itself.", "احتمالاً در خود بازی تنظیم شده است."),
           "driver": ("It is probably set in the graphics card's own app.", "احتمالاً در برنامه‌ی خود کارت گرافیک تنظیم شده است."),
           "rtss": ("It is probably set in the program RTSS.", "احتمالاً در برنامه‌ی RTSS تنظیم شده است."),
           "vsync": ("V-Sync is on: the game waits for the screen.", "V-Sync روشن است: بازی منتظر نمایشگر می‌ماند."),
           "vrr": ("It is just under what your screen can show. That is meant to be so.", "کمی کمتر از توان نمایشگرت است و باید همین‌طور باشد.")}
    CONF = {"high": ("We are sure about the reason.", "از دلیلش مطمئنیم."), "medium": ("This is very likely the reason.", "به احتمال زیاد دلیلش همین است."),
            "low": ("We are not sure about the reason.", "از دلیلش مطمئن نیستیم.")}

    @classmethod
    def limiter_facts(cls, L, out):
        """What shows it and how sure, with the raw numbers: only for the "i" beside the verdict. [English, Persian]"""
        key, en, fa = L["key"], [], []
        if key == "cap":
            x = cls.SRC.get(out.get("cap_src"))         # whose lock: only when it was found
            if x:
                en.append(x[0])
                fa.append(x[1])
        if key == "battery":
            en.append("The charger was not plugged in.")
            fa.append("شارژر وصل نبود.")
        if key == "power" or (key == "thermal" and L.get("drv")):
            en.append("The graphics card itself reported it.")
            fa.append("خود کارت گرافیک این را گزارش کرد.")
        if key == "bg":
            en.append("%s used about %d%% of the processor." % (L["app"], L["cpu"]))
            fa.append("%s حدود %d%% پردازنده را گرفته بود." % (L["app"], L["cpu"]))
        if key == "thermal" and L.get("c") is not None and not L.get("drv"):
            en.append("The processor reached %d °C and got slower." % L["c"])
            fa.append("پردازنده به %d °C رسید و کندتر شد." % L["c"])
        g, k = L.get("g"), L.get("k")
        if g is not None:
            en.append("The graphics card was %d%% busy." % g)
            fa.append("کارت گرافیک %d%% مشغول بود." % g)
        if k is not None:                               # older sessions: only the average of all cores
            en.append(("The busiest part of the processor was %d%% busy." if out.get("by_core") else "The processor was %d%% busy.") % k)
            fa.append(("شلوغ‌ترین بخش پردازنده %d%% مشغول بود." if out.get("by_core") else "پردازنده %d%% مشغول بود.") % k)
        if key != "other":
            en.append(cls.CONF[L["conf"]][0])
            fa.append(cls.CONF[L["conf"]][1])
        return [" ".join(en), " ".join(fa)]

    # what it means for the user, per limiter (the cap has its own: cap_means)
    MEANS = {"gpu": ("That is normal in heavy games: the graphics card gave all it had.", "در بازی‌های سنگین عادی است: کارت گرافیک هرچه داشت گذاشت."),
             "cpu": ("The graphics card had to wait for it, so a stronger graphics card would not help much here.", "کارت گرافیک منتظرش می‌ماند، پس کارت گرافیک قوی‌تر اینجا کمک زیادی نمی‌کند."),
             "power": ("With more electricity, the graphics card could perhaps go faster.", "با برق بیشتر، شاید کارت گرافیک سریع‌تر می‌شد."),
             "thermal": ("If your PC stays cooler, this game can run faster.", "اگر کامپیوترت خنک‌تر بماند، این بازی می‌تواند سریع‌تر اجرا شود."),
             "battery": ("With the charger plugged in, this game can run faster.", "با شارژر وصل، این بازی می‌تواند سریع‌تر اجرا شود."),
             "bg": ("Without it, the game has more of the processor for itself.", "بدون آن، سهم بیشتری از پردازنده به بازی می‌رسد."),
             "other": ("No single part decided the FPS.", "هیچ بخشی به‌تنهایی FPS را تعیین نکرد.")}

    @classmethod
    def limiter_text(cls, L, out):
        """What the finding means for the user, in one plain sentence without raw numbers (they are in limiter_facts)."""
        a, b = cls.cap_means(L, out) if L["key"] == "cap" else cls.MEANS[L["key"]]
        if cls.LAPTOP:
            a, b = a.replace("your PC", "your laptop"), b.replace("کامپیوترت", "لپ‌تاپت")
        return [a, b]

    @classmethod
    def cap_means(cls, L, out):
        """An FPS lock: was there room above it? The same limits as headroom (ROOM)."""
        g, k, cap, hz, h = L.get("g"), L.get("k"), out.get("cap") or {}, out.get("hz"), out.get("head") or {}
        if g is None:
            return ("We could not see how busy the graphics card was, so we do not know if more FPS is possible.",
                    "ندیدیم کارت گرافیک چقدر مشغول بود، پس نمی‌دانیم FPS بیشتر ممکن است یا نه.")
        full = 95.0 / cls.ROOM
        if h.get("basis") == "below":
            return ("The game often did not even reach this FPS lock, so a higher lock would not help.",
                    "بازی خیلی وقت‌ها به همین قفل FPS هم نرسید، پس بالا بردن قفل کمکی نمی‌کند.")
        if max(g, k or 0) > full and h.get("basis") == "sessions" and cls.roomy(out):
            return ("Your PC was almost fully busy here, but it was faster in other sessions of this game. The game's settings may have been different.",
                    "اینجا کامپیوترت تقریباً کامل مشغول بود، ولی در جلسه‌های دیگر همین بازی سریع‌تر بود. شاید تنظیمات بازی فرق داشته.")
        if g > full:
            return ("The graphics card was already almost fully busy, so the FPS could not go much higher.",
                    "کارت گرافیک تقریباً کامل مشغول بود، پس FPS خیلی بالاتر نمی‌رفت.")
        if k is not None and k > full:
            return ("The processor was already almost fully busy, so the FPS could not go much higher.",
                    "پردازنده تقریباً کامل مشغول بود، پس FPS خیلی بالاتر نمی‌رفت.")
        part = (("less than half", "کمتر از نصف") if g < 40 else ("about half", "حدود نصف") if g < 60
                else ("about two thirds", "حدود دوسوم") if g < 71 else ("about three quarters", "حدود سه‌چهارم"))
        only = ("", "") if g < 40 else ("only ", "فقط ")          # "only less than half" is no sentence
        en, fa = "The graphics card used %s%s of its power, " % (only[0], part[0]), "کارت گرافیک %s%s توانش را به کار گرفت، " % (only[1], part[1])
        fps = cap.get("shown") or cap.get("fps") or 0
        if cap.get("kind") == "vrr" or (hz and fps >= hz * 0.93):       # the screen shows no more than this
            return en + "so your PC ran this game easily.", fa + "پس کامپیوترت راحت از پس این بازی برآمد."
        if h.get("basis") == "sessions" and not cls.roomy(out):
            return (en + "but in your other sessions this game was not much faster either.",
                    fa + "ولی در جلسه‌های دیگرت هم این بازی خیلی سریع‌تر نبود.")
        return en + "so your PC has room for more FPS.", fa + "پس کامپیوترت جا برای FPS بیشتر دارد."

    # ---- what the PC could do without the cap (1.41.1): from what was measured, else it says so
    @staticmethod
    def _r5(v):
        return int(5 * round(v / 5.0))

    @classmethod
    def faster(cls, s, free):
        """This game's sessions that ran clearly over this one's cap (at most 5, newest first)."""
        cap = (s.get("cap") or {}).get("fps") or 0
        return [r for r in free if r.get("fps") and r["fps"] > cap * 1.08][:5]

    HELD = 0.85                 # this share of the played time at the lock: its load may be carried up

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
        # held at the lock for only a part of the time: the good moments say nothing about the slow ones
        below = bool(cap) and ((s.get("share") or {}).get("cap", 1) < cls.HELD)
        runs = cls.faster(s, free)
        if not runs and (est is None or est < cap * cls.ROOM):      # with load to spare slower sessions had other settings
            runs = [r for r in free if r.get("fps") and r.get("full")][:5]
        if cap and runs and max(r["fps"] for r in runs) >= cap:      # slower ones alone never say what is possible above the lock
            f = sorted(r["fps"] for r in runs)
            low = f[len(f) // 4]                        # one much slower session (other settings, a short one) does not set the range
            lo = max(cls._r5(low * 0.93), cls._r5(cap))
            hi = max(cls._r5(f[-1]), lo + 5)
            near = est is not None and 0.75 * lo <= est <= 1.33 * hi
            best = next(r for r in runs if r["fps"] == f[-1])
            return {"lo": lo, "hi": hi, "basis": "sessions", "n": len(runs), "best": round(best["fps"]), "when": best.get("when"),
                    "capped": bool(best.get("capped")), "conf": "high" if near and len(runs) >= 2 else "medium"}
        if below and est is not None:
            return {"lo": None, "hi": None, "basis": "below", "conf": "medium"}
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
        if warm and cls.real_secs(summary) >= cls.MIN_WARM:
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
        s["verdict"] = cls.verdict(s, cls.real_secs(summary))
        if s.get("lim"):                                # with what the other sessions tell about the room above the lock
            s["lim"] = dict(s["lim"], text=cls.limiter_text(s["lim"], s))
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
                                        "what_en": ("it used %.0f%% of the processor" % x[1]) if cpu else ("it was reading or writing %.0f MB a second" % x[2]),
                                        "what_fa": ("%.0f%% پردازنده را گرفته بود" % x[1]) if cpu else ("هر ثانیه %.0f MB از درایو می‌خواند یا می‌نوشت" % x[2])}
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

    # why the FPS was what it was, in one plain sentence (the second one of the verdict)
    LEAD = {"cap": ("The game was locked at %s FPS", "بازی روی %s FPS قفل بود"),
            "vsync": ("V-Sync locked the game at %s FPS", "V-Sync بازی را روی %s FPS قفل کرده بود"),
            "vrr": ("The game was held at %s FPS, just right for your screen", "بازی روی %s FPS نگه داشته شد که برای نمایشگرت مناسب است"),
            "gpu": ("The graphics card was working at full power", "کارت گرافیک با تمام توان کار می‌کرد"),
            "cpu": ("The processor was the slowest part", "پردازنده کندترین بخش بود"),
            "power": ("The graphics card could not use more power", "کارت گرافیک اجازه نداشت برق بیشتری مصرف کند"),
            "thermal": ("Heat slowed your PC down", "گرما کلاک را کم کرده بود"),
            "battery": ("Running on the battery made it slower", "کار با باتری سرعت را کم کرده بود"),
            "bg": ("Another program (%s) was slowing the game", "یک برنامه‌ی دیگر (%s) بازی را کند می‌کرد"),
            "other": ("", "")}

    @classmethod
    def roomy(cls, s):
        """The PC could clearly do more than the cap, and the screen could show it."""
        h, cap, hz = s.get("head"), s.get("cap") or {}, s.get("hz")
        return bool(h and h["basis"] and h.get("lo") and h["lo"] >= cap["fps"] * cls.ROOM and not (hz and cap["fps"] >= hz * 0.93))

    @staticmethod
    def _times(n):
        return (("once", "یک بار") if n == 1 else ("%d times" % n, "%d بار" % n))

    SMOOTH = 1.0                # up to this many short pauses a minute are not worth a word

    @staticmethod
    def real_secs(sm):
        """How long a session (its summary) was, without its pauses."""
        return max(0, (sm.get("duration") or 0) - (sm.get("paused") or 0))

    @classmethod
    def level(cls, s, secs=None):
        """How smooth the game was: "good" / "notice" / "warn" - the first sentence and the colour of the verdict both use it."""
        d, h = s.get("drops") or [], s.get("hitches_pm")
        if h is not None and h >= cls.BAD_HITCH:
            return "warn"
        if len(d) >= 3 and secs and (sum(x.get("secs") or 0 for x in d) > secs * cls.BAD_SHARE or len(d) * 3600.0 / secs > cls.BAD_HOUR):
            return "warn"
        return "notice" if d or (h is not None and h >= cls.SMOOTH) or cls._rough(s) else "good"

    @staticmethod
    def drop_sum(s, secs=None):
        """1.42.0: how big "slowed down 4 times" really is: the slow seconds against the time played, [en, fa] or None."""
        slow, of = round(sum(x.get("secs") or 0 for x in s.get("drops") or [])), s.get("play_secs") or secs
        if slow < 1 or not of or of < 60:
            return None
        def say(t):
            if t < 90:
                return "%d second%s" % (t, "" if t == 1 else "s"), "%d ثانیه" % t
            m = int(t // 60)                  # as the time beside it (Backend.total_time): 13 min 50 is 13 on both
            h, m = divmod(m, 60) if m >= 60 else (0, m)
            en = [x for x in ("%d hour%s" % (h, "" if h == 1 else "s") if h else "", "%d minute%s" % (m, "" if m == 1 else "s") if m else "") if x]
            fa = [x for x in ("%d ساعت" % h if h else "", "%d دقیقه" % m if m else "") if x]
            return " and ".join(en), " و ".join(fa)
        a, b = say(slow), say(of)
        return ["Slow for %s in %s of play." % (a[0], b[0]), "روی‌هم %s از %s بازی کند بود." % (a[1], b[1])]

    @classmethod
    def _rough(cls, s):
        """Short pauses were not counted (older sessions), but the slowest moments were far under the average."""
        a, low = s.get("play_avg") or s.get("play_fps"), s.get("play_low1") or s.get("low1")
        return s.get("hitches_pm") is None and bool(a and low) and low < a * cls.ROUGH_LOW

    @classmethod
    def verdict(cls, s, secs=None):
        """[English, Persian]. 1.42.0: first "was it smooth?" in plain words, then what decided the FPS.
        secs: how long the session was (many drops in ten minutes are not the same as in three hours)."""
        L = s.get("lim") or {}
        main = L.get("key") or s.get("main") or "other"
        cap = s.get("cap")
        share = L["share"] if L.get("share") is not None else (s.get("share") or {}).get(main, 0)
        d, h, bad = s.get("drops") or [], s.get("hitches_pm"), cls.level(s, secs) == "warn"
        if d:                                           # the drops, and their most frequent known cause
            seen = [x.get("cause") for x in d if x.get("cause") not in (None, "unknown")]
            top = max(sorted(set(seen)), key=seen.count) if seen else None
            en, fa = cls._times(len(d))
            en, fa = (("Not smooth: the game slowed down %s" % en, "روان نبود: بازی %s کند شد" % fa) if bad else
                      ("Mostly smooth, but the game slowed down %s" % en, "بیشتر وقت روان بود، ولی بازی %s کند شد" % fa))
            if top:                                     # "mostly" only when most of all the drops had this cause
                n = seen.count(top)
                x, y = ((", because of %s", "، به‌خاطر %s") if len(d) == 1 else (", mostly because of %s", "، بیشتر به‌خاطر %s") if n * 2 > len(d)
                        else (", at least once because of %s", "، دست‌کم یک بار به‌خاطر %s") if n == 1
                        else (", %d of them because of %%s" % n, "، %d بارش به‌خاطر %%s" % n))
                en, fa = en + x % cls.SHORT[top][0], fa + y % cls.SHORT[top][1]
        elif bad:
            en, fa = "Not smooth: the game often paused for a moment", "روان نبود: بازی زیاد لحظه‌ای مکث می‌کرد"
        elif h is not None and h >= cls.SMOOTH:
            en, fa = "The game ran well, but it paused for a moment now and then", "بازی خوب اجرا شد، ولی گاهی لحظه‌ای مکث داشت"
        elif cls._rough(s):
            en, fa = "The game ran well, but some moments were clearly slower", "بازی خوب اجرا شد، ولی بعضی لحظه‌ها واضح کندتر بود"
        elif h is None and not (s.get("play_low1") or s.get("low1")):
            en, fa = "FPS never fell suddenly", "FPS هیچ‌وقت ناگهان پایین نیامد"
        else:
            en, fa = "The game was smooth the whole time", "بازی کل مدت روان بود"
        key = (cap["kind"] if cap["kind"] in ("vsync", "vrr") else "cap") if main == "cap" and cap else main if main != "cap" else "other"
        a, b = cls.LEAD.get(key, cls.LEAD["other"])
        if not a:
            return [en + ".", fa + "."]
        if key == "bg" and (L.get("app") or "").lower() in cls.WIN_APPS:
            a, b = "Windows itself was busy and slowed the game", "خود ویندوز مشغول بود و بازی را کند می‌کرد"
        elif key == "bg":
            a, b = a % L.get("app", "?"), b % L.get("app", "?")
        elif "%s" in a:
            fps = cap.get("shown") or cap["fps"]
            a, b = a % fps, b % fps
        if cls.LAPTOP:
            a = a.replace("your PC", "your laptop")
        if share < 0.85:
            a = ("Most of the time " if share >= 0.5 else "Part of the time ") + (a if a.startswith("V-Sync") else a[0].lower() + a[1:])
            b = ("بیشتر وقت‌ها " if share >= 0.5 else "بخشی از زمان ") + b
        if cap and main == "cap" and cap.get("shown"):  # frame generation: both numbers
            a += ". The game itself made %d of them, the graphics card added the rest" % cap["fps"]
            b += ". خود بازی %d تا را ساخت و بقیه را کارت گرافیک اضافه کرد" % cap["fps"]
        return ["%s. %s." % (en, a), "%s. %s." % (fa, b)]

    # after "because of" / «به‌خاطر»
    SHORT = {"thermal_drv": ("the graphics card's heat", "گرمای کارت گرافیک"), "thermal_cpu": ("the processor's heat", "گرمای پردازنده"),
             "battery": ("running on the battery", "کار با باتری"), "power_drv": ("the graphics card's power limit", "محدود بودن برق کارت گرافیک"),
             "ram": ("full RAM", "پر شدن RAM"), "bg": ("another program", "یک برنامه‌ی دیگر"), "win": ("Windows' own work in the background", "کار خود ویندوز در پس‌زمینه"), "stream": ("loading new areas", "بارگذاری بخش‌های تازه‌ی بازی"),
             "vram": ("full VRAM", "پر شدن VRAM"), "cpu": ("the processor, which could not keep up", "پردازنده که نمی‌رسید"),
             "gpu": ("heavier parts of the game", "بخش‌های سنگین‌تر بازی"), "unknown": ("a reason we could not see", "دلیلی که دیده نشد")}

    @classmethod
    def _words(cls, d):
        """A saved drop in today's words (its cause is saved, the old sentence too)."""
        k = d.get("cause")
        if k not in cls.T or k == "bg":
            if k == "bg":
                m = re.match(r"(.+) took ([\d.]+) (%|MB/s) of (?:the processor|disk) at that moment\.$", (d.get("text") or [""])[0])
                if m:
                    n, v, cpu = m.group(1), float(m.group(2)), m.group(3) == "%"
                    if n.lower() in cls.WIN_APPS:
                        return dict(d, cause="win", text=list(cls.T["win"]), tip=list(cls.TIPS["win"]))
                    d = dict(d, text=[cls.T["bg"][0] % (n, "it used %.0f%% of the processor" % v if cpu else "it was reading or writing %.0f MB a second" % v),
                                      cls.T["bg"][1] % (n, "%.0f%% پردازنده را گرفته بود" % v if cpu else "هر ثانیه %.0f MB از درایو می‌خواند یا می‌نوشت" % v)],
                             tip=[cls.TIPS["bg"][0] % n, cls.TIPS["bg"][1] % n])
                m = re.match(r"Another program \((.+)\) was busy at that moment", (d.get("text") or [""])[0])      # a sentence of 1.42.0
                if m:
                    n = m.group(1)
                    if n.lower() in cls.WIN_APPS:
                        return dict(d, cause="win", text=list(cls.T["win"]), tip=list(cls.TIPS["win"]))
                    d = dict(d, tip=[cls.TIPS["bg"][0] % n, cls.TIPS["bg"][1] % n])
            return d
        return dict(d, text=list(cls.T[k]), tip=list(cls.tip(k)))

    @classmethod
    def today(cls, s, duration, secs=None):
        """A saved analysis by today's rules (1.41.1): quitting the game is no drop, the sentence in today's words. secs: the time
        played (real_secs), when it is not the whole duration."""
        end = (duration or 0) - cls.SETTLE_END
        s = dict(s, drops=[cls._words(d) for d in s.get("drops") or [] if not duration or (d.get("at") or 0) < end])
        if s.get("lim"):
            s["lim"] = dict(s["lim"], text=cls.limiter_text(s["lim"], s), why=cls.limiter_facts(s["lim"], s))
        return dict(s, verdict=cls.verdict(s, duration if secs is None else secs)) if s.get("main") else s

    @classmethod
    def tips(cls, s):
        """The tips of a session, one per cause, the most frequent first: [[en, fa]]."""
        out, seen = [], set()
        cap = s.get("cap")
        L, share = s.get("lim") or {}, s.get("share") or {}
        # 1.41.1, ranked: what held the game back against the user's wish first, then the drops' causes, then the choice a cap is
        first = {"thermal": "thermal_drv", "battery": "battery", "power": "power_drv"}.get(L.get("key"))
        if L.get("key") == "bg":
            win = L["app"].lower() in cls.WIN_APPS
            out.append(list(cls.TIPS["win"]) if win else [cls.TIPS["bg"][0] % L["app"], cls.TIPS["bg"][1] % L["app"]])
        elif first:
            out.append(list(cls.tip(first)))
        seen.update(tuple(x) for x in out)
        choice = cls.cap_tips(s) if s.get("head") and share.get("cap", 0) >= 0.4 else []
        if not choice and (s.get("head") or {}).get("basis") != "below" and cap and cap["kind"] != "vrr" and (s.get("share") or {}).get("cap", 0) >= 0.4:      # a Reflex / VRR cap is meant to be there
            extra = (", or switch V-Sync off", " یا V-Sync را خاموش کن") if cap["kind"] == "vsync" else ("", "")
            out.append([cls.TIPS["cap"][0] % extra[0], cls.TIPS["cap"][1] % extra[1]])
        d = s.get("drops") or []
        count = lambda k: sum(1 for x in d if x["cause"] == k)
        order = sorted(set(x["cause"] for x in d), key=lambda k: (-count(k), k))      # (as many: by name, else the order changed with every start)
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
        """An FPS lock is a choice: what the PC could do without it, what the lock gains, and the two ways to go on -
        offered, not pushed (1.42.0: one idea a line, plain words). Every number was measured; without a basis it says so."""
        h, cap, hz, gain = s["head"], s["cap"], s.get("hz"), s.get("gain") or {}
        lvl, out = cap["fps"], []
        pc = ("laptop", "لپ‌تاپت") if cls.LAPTOP else ("PC", "کامپیوترت")
        mid = cls._r5((h["lo"] + h["hi"]) / 2.0) if h.get("lo") and h.get("hi") else None
        if bool(hz) and lvl >= hz * 0.93:
            out.append(["Your screen shows %d frames a second and the game reached that. More FPS would not be visible." % hz,
                        "نمایشگرت هر ثانیه %d Frame نشان می‌دهد و بازی به همان رسید. FPS بیشتر دیده نمی‌شود." % hz])
        elif h["basis"] == "sessions":
            if cls.roomy(s):
                out.append(["Your %s can do about %d FPS in this game. You already reached that in other sessions." % (pc[0], mid),
                            "%s در این بازی می‌تواند حدود %d FPS بدهد. در جلسه‌های دیگرت به آن رسیده‌ای." % (pc[1], mid)])
            else:
                out.append(["This FPS lock costs you almost nothing: your %s could not go much higher in this game." % pc[0],
                            "این قفل FPS تقریباً چیزی از تو کم نمی‌کند: %s در این بازی خیلی بالاتر نمی‌رفت." % pc[1]])
        elif h["basis"] == "load":
            if h["hi"] >= lvl * cls.ROOM:
                out.append(["Your %s could perhaps do about %d FPS in this game. This is a rough guess: play once without the FPS lock to see the real number." % (pc[0], mid),
                            "%s شاید بتواند در این بازی حدود %d FPS بدهد. این فقط یک حدس است؛ یک بار بدون قفل FPS بازی کن تا عدد واقعی را ببینی." % (pc[1], mid)])
            else:
                out.append(["A higher FPS lock would not change much: your %s was already almost fully busy." % pc[0],
                            "بالا بردن قفل FPS فرق زیادی نمی‌کند: %s همین حالا هم تقریباً کامل مشغول بود." % pc[1]])
        elif h["basis"] != "below":                     # below: the line under the verdict says it
            out.append(["We do not know how much more your %s can do. Play this game once without an FPS lock and Lmonitor will show it." % pc[0],
                        "نمی‌دانیم %s چقدر بیشتر می‌تواند. یک بار این بازی را بدون قفل FPS اجرا کن تا Lmonitor نشان بدهد." % pc[1]])
        if gain:
            en, fa = [], []
            for k, a, b in (("g_temp", "the graphics card stayed %d° cooler", "کارت گرافیک %d درجه خنک‌تر ماند"),
                            ("c_temp", "the processor stayed %d° cooler", "پردازنده %d درجه خنک‌تر ماند"),
                            ("g_pow", "the graphics card used %d W less", "کارت گرافیک %d W برق کمتری مصرف کرد")):
                if k in gain:
                    if k == "g_pow" and "g_temp" in gain:       # the same part: named once
                        en[0] += " and used %d W less" % gain[k]
                        fa[0] += " و %d W برق کمتری مصرف کرد" % gain[k]
                        continue
                    en.append(a % gain[k])
                    fa.append(b % gain[k])
            j = lambda xs, w: w.join(xs)
            out.append(["With this FPS lock, " + j(en, "; ") + ".", "با این قفل FPS، " + j(fa, "؛ ") + "."])
        if cls.roomy(s):
            to = None if not hz else hz if mid >= hz * 0.93 else mid         # never more than this PC can do
            want = ("set the FPS lock in the game to %d" % to, "در تنظیمات بازی قفل FPS را روی %d بگذار" % to) if to and to > lvl * 1.1 else (
                "raise the FPS lock in the game", "در تنظیمات بازی قفل FPS را بالاتر ببر")
            out.append(["Want it smoother? You can %s. Is a cooler, quieter %s more important? Then %d is fine as it is." % (want[0], pc[0], lvl),
                        "بازی روان‌تر می‌خواهی؟ %s. خنکی و صدای کمتر فن مهم‌تر است؟ همین %d خوب است." % (want[1], lvl)])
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
            {"key": "low1", "label": "1% Low", "value": s.get("low1"), "unit": ""},
            {"key": "low01", "label": "0.1% Low", "value": s.get("low01"), "unit": ""},
            {"key": "duration", "label": "Played", "value": s.get("duration"), "unit": "time"},
            {"key": "c_temp", "label": "CPU hottest", "value": m(s.get("c_temp"), 1), "unit": "°C"},
            {"key": "g_temp", "label": "GPU hottest", "value": m(s.get("g_temp"), 1), "unit": "°C"},
            {"key": "c_pow", "label": "CPU power (average)", "value": m(s.get("c_pow"), 0), "unit": "W"},
            {"key": "g_pow", "label": "GPU power (average)", "value": m(s.get("g_pow"), 0), "unit": "W"},
        ]

    # (summary key, status) -> (severity, what happened, what to do)
    PLAIN = (
        ("gpu_status", "possible", "GPU temperature / clock", "warn",
         "The graphics card got too hot and slowed itself down.",
         "Clean the fans and air vents. Put a laptop on a hard surface. Slightly lower graphics settings help too."),
        ("cpu_status", "possible", "CPU temperature / clock", "warn",
         "The processor got too hot and slowed itself down.",
         "Clean the fans and air vents, and leave room for the air. In an older PC, the thermal paste may need renewing."),
        ("mem_status", "low", "RAM", "warn",
         "RAM almost ran out. The game may pause for a moment when that happens.",
         "Before you play, close programs you do not need, like a browser with many tabs."),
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
            return "The processor slowed down from heat"
        if t["gpu_heat"] is not None:
            return "Heat did not slow anything down"
        return ""

    @staticmethod
    def fell(n):
        return "FPS fell suddenly once." if n == 1 else "FPS fell suddenly %d times." % n

    @classmethod
    def noticed(cls, s):
        """[{sev, text, tip, more}] - what was found, in plain words, worst first."""
        out = []
        more = {f["title"]: f["text"] for f in SessionView.findings(s)}
        thr = cls.throttling(s)
        for key, status, src, sev, text, tip in cls.PLAIN:
            if key == "gpu_status" and thr["gpu_heat"] is not None:
                continue                    # the driver said it itself (below)
            if key == "cpu_status" and not thr["cpu_heat"]:
                continue                    # only where the processor's readings can be trusted
            if s.get(key) == status:
                out.append({"sev": sev, "text": text, "tip": tip, "more": more.get(src, "")})
        for f in SessionView.findings(s):
            if f["title"] == "VRAM" and f["sev"] == "notice":
                out.append({"sev": "notice", "text": "The graphics card's own memory (VRAM) was almost full.",
                            "tip": "Lower \"Texture quality\" in the game's settings.", "more": f["text"]})
        apps = [a for a in SessionAnalyzer.pressed(s) if (a.get("name") or "").lower() not in SessionSmart.WIN_APPS]
        if apps:
            tight = SessionAnalyzer.ram_tight(s)

            def why(a):
                w = []
                if a.get("cpu", 0) >= SessionAnalyzer.HEAVY_CPU:          # older sessions may lack a field
                    w.append("processor %.0f%%" % a["cpu"])
                if tight and a.get("mb", 0) >= SessionAnalyzer.HEAVY_MB:
                    w.append("RAM %.1f GB" % (a["mb"] / 1024))
                if a.get("disk", 0) >= SessionAnalyzer.HEAVY_DISK:
                    w.append("drive %.0f MB/s" % a["disk"])
                return "%s (%s)" % (a["name"], ", ".join(w))
            names = ", ".join(why(a) for a in apps[:3])
            out.append({"sev": "notice", "text": "Other programs kept your PC busy while you played.",
                        "tip": "Before you play, close what you do not need: " + names + ".",
                        "more": "Only programs that really used a lot of the processor, the drive or a nearly full RAM are named here."})
        lim = s.get("limit") or {}
        if (thr["gpu_heat"] or 0) >= cls.HEAT_SHARE:
            out.append({"sev": "warn",
                        "text": "The graphics card slowed itself down to stay cool.",
                        "tip": "Clean the fans and air vents. Put a laptop on a hard surface. Slightly lower graphics settings help too.",
                        "more": "It was slowed by heat for %.0f %% of the time it was busy."
                                % (thr["gpu_heat"] * 100)})
        if (lim.get("power") or 0) >= 0.3:
            out.append({"sev": "notice",
                        "text": "The graphics card reached the most power it may use, so it could not go faster.",
                        "tip": SessionSmart.tip("power_drv")[0],
                        "more": "This was so for %.0f %% of the time it was busy."
                                % (lim["power"] * 100)})
        if (lim.get("gpu_full") or 0) >= 0.6:
            out.append({"sev": "info",
                        "text": "The graphics card worked at full power most of the time.",
                        "tip": "That is normal in heavy games. Want more FPS? Lower the graphics settings or the resolution.",
                        "more": "It was fully busy for %.0f %% of the game." % (lim["gpu_full"] * 100)})
        elif (lim.get("gpu_spare") or 0) >= 0.5:
            cpu = (lim.get("cpu_busy") or 0) >= 0.5
            out.append({"sev": "info",
                        "text": "The graphics card was often not fully busy, so something else decided the FPS.",
                        "tip": ("The processor was very busy at the same time, so it is probably the limit. "
                                if cpu else "") + "It may be an FPS lock, V-Sync, or the game itself.",
                        "more": "It had power to spare for %.0f %% of the game." % (lim["gpu_spare"] * 100)})
        fd = s.get("fade") or {}
        if fd and fd.get("fps") is not None and fd["fps"] <= -10:
            hot = [(k, v) for k, v in (("graphics card", fd.get("g_temp")), ("processor", fd.get("c_temp")))
                   if v is not None and v >= 5]
            out.append({"sev": "notice",
                        "text": "The longer you played, the slower the game got: %.0f %% less FPS at the end." % -fd["fps"],
                        "tip": ("The %s also got %.0f °C hotter, so heat is probably the reason. Give it more air."
                                % hot[0]) if hot else "The temperatures hardly changed, so heat is probably not the reason. It may be a busier part of the game.",
                        "more": "We compared the start of the game with its end."})
        drops = s.get("drops") or []
        if drops:
            worst = min(drops, key=lambda e: e["low"] / e["before"])
            out.append({"sev": "notice", "text": cls.fell(len(drops)),
                        "tip": "",
                        "more": "The worst: from %.0f to %.0f FPS. %s" % (worst["before"], worst["low"], worst["cause"])})
        out.sort(key=lambda x: {"warn": 0, "notice": 1}.get(x["sev"], 2))
        return out

    @staticmethod
    def verdict(s, noticed):
        if s.get("avg_fps") is None:
            return "FPS could not be measured in this game. You see only the temperatures and how busy the PC was."
        if not [n for n in noticed if n["sev"] in ("warn", "notice")]:
            return "The game was smooth: nothing slowed it down."
        if any(n["sev"] == "warn" for n in noticed):
            return "Something slowed the game down. See below."
        return "Mostly smooth. A few things are worth knowing."

    @classmethod
    def what_if(cls, s):
        """'What if I change ...?' answered only from what this session measured - a direction
        ("likely more FPS"), never a number, and saying when it cannot be told."""
        lim, out = s.get("limit") or {}, []
        if s.get("avg_fps") is None or lim.get("gpu_full") is None:
            return [{"text": "This session does not have enough numbers to say what would help.", "sure": False}]
        if lim["gpu_full"] >= 0.6:
            out.append({"text": "Lower graphics settings or resolution would probably give more FPS: the graphics card was fully busy "
                                "%.0f %% of the time." % (lim["gpu_full"] * 100), "sure": True})
            out.append({"text": "A faster processor would probably not help much in this game.", "sure": True})
        elif lim.get("gpu_spare") is not None and lim["gpu_spare"] >= 0.5:
            out.append({"text": "You can probably raise the graphics settings and lose little FPS: the graphics card had power to spare "
                                "%.0f %% of the time." % (lim["gpu_spare"] * 100), "sure": True})
            out.append({"text": "Lower resolution or graphics settings would probably not give much more FPS here.", "sure": True})
        else:
            out.append({"text": "We cannot say what changing the graphics settings would do: the graphics card was neither fully busy nor clearly free.", "sure": False})
        if s.get("mem_status") == "low":
            out.append({"text": "More RAM would probably help: it almost ran out.", "sure": True})
        elif (s.get("ram") or [None, None])[1] is not None:
            out.append({"text": "More RAM would probably not give more FPS: at most %.0f %% of it was used." % s["ram"][1], "sure": True})
        if any(f["title"] == "VRAM" and f["sev"] == "notice" for f in s.get("findings", [])):
            out.append({"text": "Lower \"Texture quality\" would probably make it smoother: the VRAM was almost full.", "sure": True})
        return out

    # ---- one number everywhere: the played one (1.43.0)
    @staticmethod
    def played(sm):
        """The summary with the played FPS (no menus, loading or pauses) in place of the whole session's, where it is known. The report
        always showed that one; the list, the comparison and the picture now show the same number."""
        s = sm.get("smart") or {}
        if not s.get("play_fps") or not s.get("play_avg"):
            return sm
        out = dict(sm, avg_fps=s["play_avg"], low1=s.get("play_low1") or sm.get("low1"), low01=s.get("play_low01") or sm.get("low01"))
        out["ft"] = [1000.0 / v if v else None for v in (out["avg_fps"], out["low1"], out["low01"])]
        return out

    # ---- this game's usual (1.43.0): what the lines under the big numbers and the dashed line of the chart say
    NEED_USUAL = 3              # earlier sessions: the middle of two is only one of the two

    @staticmethod
    def kin(a, b):
        """Can b count for the usual of a? The same kind of session, graphics card, frame generation and FPS lock (or none).
        Charger and settings may differ: that is what the user wants to see ("8 less than usual", and why under it)."""
        sa, sb = a.get("smart") or {}, b.get("smart") or {}
        ha, hb = SessionSmart.held(sa), SessionSmart.held(sb)
        if ha is None or ha is not hb or bool(sa.get("fgen")) != bool(sb.get("fgen")) or bool(a.get("benchmark")) != bool(b.get("benchmark")):
            return False
        if ha:
            ca, cb = [(s.get("cap") or {}).get("fps") or 0 for s in (sa, sb)]
            if abs(ca - cb) > 0.05 * max(ca, cb):
                return False
        return (a.get("gpu_name") or "") == (b.get("gpu_name") or "")

    @classmethod
    def versus(cls, s, kin, every):
        """{fps, low1: {diff, usual} (diff 0 = as usual), secs: how long this game is usually played}; a part is None with too few
        sessions. s, kin: played summaries, oldest first; every: all earlier sessions of the game."""
        med = lambda xs: sorted(xs)[len(xs) // 2]
        out = {"fps": None, "low1": None, "secs": None}
        for key, k in (("fps", "avg_fps"), ("low1", "low1")):
            vals = [round(x[k]) for x in kin if x.get(k)][-5:]
            if s.get(k) and len(vals) >= cls.NEED_USUAL:
                u, now = med(vals), round(s[k])
                out[key] = {"usual": u, "diff": 0 if abs(now - u) < u * cls.SAME_FPS / 100 else now - u}
        long = [v for v in ((x.get("smart") or {}).get("play_secs") or x.get("duration") for x in every if not x.get("benchmark")) if v][-5:]
        if len(long) >= cls.NEED_USUAL and not s.get("benchmark"):
            out["secs"] = med(long)
        return out

    # ---- against the session before this one (1.43.0): only what was read both times, never a guess
    MODES = {"saver": ("Best power efficiency", "کم‌مصرف"), "balanced": ("Balanced", "متعادل"), "best": ("Best performance", "بیشترین کارایی")}

    @classmethod
    def since_last(cls, a, s):
        """What is different from a, the session of this game before s (played summaries) -> up to 3 of {text: [en, fa], likely}. The
        most likely cause comes first; likely: it goes the same way as the FPS did."""
        sa, sb = a.get("smart") or {}, s.get("smart") or {}
        iso = lambda v: "\u2066%s\u2069" % v
        found = []                      # (weight, which way it moves the FPS: -1 / 0 = not known / 1, en, fa)
        pa, pb = sa.get("batt"), sb.get("batt")
        if None not in (pa, pb) and pa != pb:
            found.append((100, -1, "The charger was not plugged in. On the battery, Windows slows the graphics card down.",
                          "شارژر وصل نبود. ویندوز با باتری کلاک کارت گرافیک را کم می‌کند.") if pb else
                         (100, 1, "This time the charger was plugged in. Last time the laptop ran on its battery.",
                          "این بار شارژر وصل بود. دفعه‌ی قبل لپ‌تاپ با باتری کار می‌کرد."))
        ga, gb = a.get("gpu_name"), s.get("gpu_name")
        if ga and gb and ga != gb:
            found.append((95, 0, "The game ran on another graphics card.", "بازی روی یک کارت گرافیک دیگر اجرا شد."))
        ha, hb = SessionSmart.held(sa), SessionSmart.held(sb)
        ca, cb = [((x.get("cap") or {}).get("shown") or (x.get("cap") or {}).get("fps")) if h else None for x, h in ((sa, ha), (sb, hb))]
        if None not in (ha, hb):
            if ca and cb and abs(ca - cb) > 0.05 * max(ca, cb):
                found.append((90, 1 if cb > ca else -1, "The FPS lock changed from %d to %d." % (ca, cb), "قفل FPS از %s به %s رسید." % (iso(ca), iso(cb))))
            elif cb and not ha:
                found.append((90, -1, "This time the game was held at an FPS lock (%d)." % cb, "این بار بازی روی قفل FPS مانده بود (%s)." % iso(cb)))
            elif ca and not hb:
                found.append((90, 1, "This time no FPS lock held the game.", "این بار بازی روی قفل FPS نمانده بود."))
        opts = GameOptions.changes(a.get("opts"), s.get("opts"))
        fg = "fg" in (a.get("opts") or {}) and "fg" in (s.get("opts") or {})        # then its line is among the settings
        if not fg and sa.get("play_fps") and sb.get("play_fps") and bool(sa.get("fgen")) != bool(sb.get("fgen")):
            on = bool(sb.get("fgen"))
            found.append((85, 1 if on else -1, "Frame generation was turned %s." % ("on" if on else "off"), "ساخت فریم اضافه %s شد." % ("روشن" if on else "خاموش")))
        found += [(80, 0, "In the game: " + x[0], "در بازی: " + x[1]) for x in opts]
        order = list(cls.MODES)
        ma, mb = a.get("mode"), s.get("mode")
        if ma in order and mb in order and ma != mb:
            found.append((75, 1 if order.index(mb) > order.index(ma) else -1, "The power mode changed from \"%s\" to \"%s\"." % (cls.MODES[ma][0], cls.MODES[mb][0]),
                          "حالت برق از «%s» به «%s» تغییر کرد." % (cls.MODES[ma][1], cls.MODES[mb][1])))
        elif a.get("plan") and s.get("plan") and a["plan"] != s["plan"]:
            found.append((75, 0, "The power mode changed from \"%s\" to \"%s\"." % (a["plan"], s["plan"]),
                          "حالت برق از «%s» به «%s» تغییر کرد." % (iso(a["plan"]), iso(s["plan"]))))
        if a.get("driver") and s.get("driver") and a["driver"] != s["driver"]:
            found.append((50, 0, "The graphics card's driver changed from %s to %s." % (a["driver"], s["driver"]),
                          "درایور کارت گرافیک از %s به %s رسید." % (iso(a["driver"]), iso(s["driver"]))))
        va, vb, za, zb = a.get("exe_ver"), s.get("exe_ver"), a.get("exe_size"), s.get("exe_size")
        if va and vb and va != vb:
            found.append((45, 0, "The game was updated (%s to %s)." % (va, vb), "بازی به‌روز شد (از %s به %s)." % (iso(va), iso(vb))))
        elif za and zb and za != zb:
            found.append((45, 0, "The game was updated: its main file is a different one now.", "بازی به‌روز شد: فایل اصلی‌اش عوض شده است."))
        if a.get("windows") and s.get("windows") and a["windows"] != s["windows"]:
            found.append((30, 0, "Windows was updated (%s to %s)." % (a["windows"], s["windows"]), "ویندوز به‌روز شد (از %s به %s)." % (iso(a["windows"]), iso(s["windows"]))))
        fa, fb = a.get("avg_fps"), s.get("avg_fps")
        way = 0 if not fa or not fb or abs(fb - fa) / fa * 100 < cls.SAME_FPS else 1 if fb > fa else -1
        found.sort(key=lambda x: (-(way != 0 and x[1] == way), -x[0]))
        return [{"text": [x[2], x[3]], "likely": bool(way and x[1] == way)} for x in found[:3]]

    # ---- the same game, the same settings, hotter than some time ago (1.43.0)
    OLD_DAYS, NEAR_DAYS = 21, 14        # "earlier" is three weeks and more ago (dust needs weeks); "now" is the last two weeks
    HOTTER = 5.0                        # degrees: a warmer room alone makes about 3

    @classmethod
    def hotter(cls, s, earlier):
        """Does this game now run hotter than it did? At the same power and load (CoolingTrend._twin), with the same settings, and seen
        in one more session of the last two weeks, so one hot day says nothing. -> {part, deg, ago: [en, fa]} or None."""
        me, day = CoolingTrend.point(s), 86400.0
        same = [p for p in (CoolingTrend.point(e) for e in earlier if cls.alike(s, e)) if p]
        if me is None:
            return None
        best = None
        for part, k in (("gpu", "g"), ("cpu", "c")):
            old = [p for p in same if p[k] and p[k][2] and p["t"] <= me["t"] - cls.OLD_DAYS * day]
            near = [p for p in same if p[k] and p[k][2] and p["t"] >= me["t"] - cls.NEAR_DAYS * day]

            def over(p):
                twins = [o for o in old if p[k] and p[k][2] and CoolingTrend._twin(p[k], o[k])]
                return (p[k][0] - CoolingTrend._med([o[k][0] for o in twins]), twins) if len(twins) >= CoolingTrend.MIN_TWINS else (None, [])
            d, twins = over(me)
            if d is None or d < cls.HOTTER or not any((over(p)[0] or 0) >= CoolingTrend.SAME for p in near):
                continue
            if best is None or d > best["deg"]:
                days = (me["t"] - CoolingTrend._med([o["t"] for o in twins])) / day
                n, en, fa = (round(days / 30), "month", "ماه") if days >= 45 else (round(days / 7), "week", "هفته")
                best = {"part": part, "deg": round(d), "ago": ["%d %s%s ago" % (n, en, "" if n == 1 else "s"), "\u2066%d\u2069 %s پیش" % (n, fa)]}
        if best is None:
            return None
        en, fa = {"gpu": ("graphics card", "کارت گرافیک"), "cpu": ("processor", "پردازنده")}[best["part"]]
        deg = best["deg"]
        best["short"] = ["%d° hotter than %s" % (deg, best["ago"][0]), "\u2066%d°\u2069 داغ‌تر از %s" % (deg, best["ago"][1])]
        best["text"] = ["With the same settings and the same work, your %s now gets %d° hotter than %s. This is often dust in the fans. A warmer room plays a part too." % (en, deg, best["ago"][0]),
                        "با همین تنظیمات و همین فشار کار، %s حالا \u2066%d°\u2069 داغ‌تر از %s می‌شود. دلیلش بیشتر وقت‌ها گرد و خاک فن‌هاست. هوای گرم‌تر اتاق هم اثر دارد." % (fa, deg, best["ago"][1])]
        return best

    # ---- the same game over time
    @staticmethod
    def alike(a, b, strict=True):
        """1.42.0: were two sessions (summaries with their "smart") played the same way: the same FPS lock or none, frame
        generation, charger or battery, graphics card? Not known = no (strict=False:
        only an unknown battery is let through, for a suggestion the user sees). What the game showed can still differ."""
        sa, sb = a.get("smart") or {}, b.get("smart") or {}
        ha, hb = SessionSmart.held(sa), SessionSmart.held(sb)
        if ha is None or ha is not hb or bool(sa.get("fgen")) != bool(sb.get("fgen")):
            return False
        if ha:
            ca, cb = [(s.get("cap") or {}).get("fps") or 0 for s in (sa, sb)]
            if abs(ca - cb) > 0.05 * max(ca, cb):
                return False
        if strict and GameOptions.changes(a.get("opts"), b.get("opts")):       # the game's own settings, when both are known
            return False
        pa, pb = sa.get("batt"), sb.get("batt")
        if pa != pb and None not in (pa, pb) or strict and None in (pa, pb):
            return False
        return (a.get("gpu_name") or "") == (b.get("gpu_name") or "") and bool(a.get("benchmark")) == bool(b.get("benchmark"))

    @classmethod
    def long_enough(cls, s):
        """Long enough to be compared (a benchmark is always one minute)."""
        return SessionSmart.real_secs(s) >= (50 if s.get("benchmark") else cls.MIN_COMPARE_SECS)

    @classmethod
    def suggest(cls, s, others):
        """The session to compare s with: the last one before it that was played the same way, else the first one after it.
        others: [(id, summary)] of the same game. -> id or None (then the user picks)."""
        if not cls.long_enough(s):
            return None
        ok = [(o["start"], i) for i, o in others if not o.get("live") and cls.long_enough(o) and cls.alike(s, o, strict=False)]
        before, after = [x for x in ok if x[0] < s["start"]], [x for x in ok if x[0] > s["start"]]
        return max(before)[1] if before else min(after)[1] if after else None

    @staticmethod
    def drop_groups(drops, tips=()):
        """1.42.0: the drops with the same reason together, the longest first: a game that slowed down 20 times for one reason
        said it 20 times. A tip the report gives anyway is left out here. A drop without a known reason is not listed
        (user, 2026-12-23): a row that explains nothing helps nobody; the chart still marks it."""
        out, given = {}, [list(t) for t in tips]
        for n, d in enumerate(drops or []):
            if d.get("cause") == "unknown":
                continue
            g = out.setdefault((d["text"][0], d.get("conf")), {"text": d["text"], "conf": d.get("conf"), "secs": 0, "items": [],
                               "tip": None if list(d.get("tip") or []) in given else d.get("tip")})
            g["secs"] += d.get("secs") or 0
            g["items"].append(dict(d, n=n))          # n: its place among the chart's drops
        return sorted(out.values(), key=lambda g: -g["secs"])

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
                ("1% Low", lambda x: x.get("low1"), cls.SAME_FPS, "", True, True),
                ("GPU usage", lambda x: cls._m(x.get("g_use"), 0), 8.0, "points", None, False),
                ("VRAM", lambda x: x.get("vram_peak"), 0.5, "GB", None, False),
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

    @staticmethod
    def unfair(a, b):
        """1.42.0: why the FPS of two sessions (a: before, b: after) cannot be set against each other - only what the
        analysis of both knows. -> [[en, fa]], empty when nothing was found."""
        sa, sb = a.get("smart") or {}, b.get("smart") or {}
        out = []
        ga, gb = [{"on": True, "off": False}.get((x.get("opts") or {}).get("fg"), bool(s.get("fgen")) if s.get("play_fps") else None) or bool(s.get("fgen"))
                  if s.get("play_fps") or (x.get("opts") or {}).get("fg") else None for x, s in ((a, sa), (b, sb))]
        if None not in (ga, gb) and ga != gb:
            out.append(["Frame generation (DLSS, FSR or similar) was on only in the %s one. It adds extra frames between the real ones, so the FPS looks higher." % ("later" if gb else "earlier"),
                        "ساخت فریم اضافه (DLSS، FSR و مانند آن) فقط در جلسه‌ی %s روشن بود. این کار بین فریم‌های واقعی، فریم اضافه می‌گذارد و FPS بیشتر دیده می‌شود." % ("بعدی" if gb else "قبلی")])
        ha, hb = SessionSmart.held(sa), SessionSmart.held(sb)
        if None not in (ha, hb) and (ha or hb):
            ca, cb = [((s.get("cap") or {}).get("shown") or (s.get("cap") or {}).get("fps")) if h else None for s, h in ((sa, ha), (sb, hb))]
            if ca and cb and abs(ca - cb) > 0.05 * max(ca, cb):
                out.append(["The FPS lock was different: %d before, %d after." % (ca, cb), "قفل FPS فرق داشت: قبل %d، بعد %d." % (ca, cb)])
            elif bool(ca) != bool(cb):
                out.append(["Only the %s one was held at an FPS lock (%d). A lock does not let the FPS go higher." % ("earlier" if ca else "later", ca or cb),
                            "فقط جلسه‌ی %s روی قفل FPS مانده بود (%d). قفل نمی‌گذارد FPS بالاتر برود." % ("قبلی" if ca else "بعدی", ca or cb)])
        pa, pb = sa.get("batt"), sb.get("batt")
        if None not in (pa, pb) and pa != pb:
            out.append(["One ran with the charger, the other on the battery.", "یکی با شارژر بود و دیگری با باتری."])
        return out

    # ---- the temperatures of one session, for the top of its report
    @classmethod
    def heat(cls, s):
        """1.42.0: {cpu, gpu, spot: the highest of each, avg: the middle of the parts' averages}; None = not measured."""
        m, parts = cls._m, (("cpu", "c_temp"), ("gpu", "g_temp"), ("spot", "g_hot"))
        out = {n: m(s.get(k), 1) for n, k in parts}
        avgs = [m(s.get(k), 0) for _, k in parts if m(s.get(k), 0) is not None]
        out["avg"] = sum(avgs) / len(avgs) if avgs else None
        return out

    # ---- three or more sessions in one table
    MOST = 5                    # columns that can still be read
    MANY = (("Average FPS", lambda s, m: s.get("avg_fps"), "", True, True), ("1% Low", lambda s, m: s.get("low1"), "", True, True),
            ("CPU hottest", lambda s, m: m(s.get("c_temp"), 1), "°C", False, False), ("GPU hottest", lambda s, m: m(s.get("g_temp"), 1), "°C", False, False),
            ("Hot spot", lambda s, m: m(s.get("g_hot"), 1), "°C", False, False),
            ("CPU power", lambda s, m: m(s.get("c_pow"), 0), "W", False, None), ("GPU power", lambda s, m: m(s.get("g_pow"), 0), "W", False, None))

    @classmethod
    def compare_many(cls, base, others):
        """1.42.0: base (the opened session) beside others, the oldest first. Every pair is judged by compare() against base, so two
        and five sessions follow the same rules. -> {ok, note, order: [index: 0 = base, 1.. = others], rows: [{label, unit, cells:
        [{value, diff, better, best}]}], fair: [is this one played under the same conditions as base], why: [[[en, fa]]]}"""
        every = [base] + list(others)[:cls.MOST - 1]
        pairs = [None] + [cls.compare(base, o) for o in every[1:]]
        bad = next((p for p in pairs[1:] if not p["ok"]), None)
        res = {"ok": False, "note": bad["note"] if bad else "", "order": [], "rows": [], "fair": [], "why": []}
        if bad or len(every) < 2:
            return res
        order = sorted(range(len(every)), key=lambda i: every[i]["start"])
        fair = [not p["unfair"] if p else True for p in pairs]
        for label, get, unit, pct, more in cls.MANY:
            vals = [get(s, cls._m) for s in every]
            if sum(v is not None for v in vals) < 2:
                continue
            same = cls.SAME_FPS if pct else cls.SAME_TEMP if unit == "°C" else cls.SAME_POW
            cells = []
            for i in order:
                v, b, c = vals[i], vals[0], {"value": vals[i], "diff": None, "better": None, "best": False}
                if i and v is not None and b is not None and not (pct and b <= 0):
                    d = (v - b) / b * 100 if pct else round(v) - round(b)
                    c["diff"] = 0 if abs(d) < same else round(d)
                    if c["diff"] and fair[i] and more is not None:
                        c["better"] = (d > 0) == more
                cells.append(c)
            # a "best" only when it is a real difference and all were played under the same conditions
            known = [v for v in vals if v is not None]
            if more is not None and all(fair):
                top, end = (max(known), min(known)) if more else (min(known), max(known))
                if (abs(top - end) / max(1e-9, min(top, end)) * 100 if pct else abs(round(top) - round(end))) >= same:
                    for c in cells:
                        c["best"] = c["value"] is not None and round(c["value"]) == round(top)
            res["rows"].append({"label": label, "unit": unit, "pct": pct, "cells": cells})
        res.update(ok=bool(res["rows"]), order=order, fair=[fair[i] for i in order], why=[(pairs[i] or {}).get("unfair") or [] for i in order])
        return res

    @classmethod
    def compare(cls, a, b, changes=()):
        """Two session summaries; the older one is "before".
        -> {ok, note, rows: [{label, before, after, unit, text, better}], changed: [text], unfair: [[en, fa]]}"""
        if a["start"] > b["start"]:
            a, b = b, a
        res = {"ok": False, "note": "", "rows": [], "changed": [], "unfair": []}
        if a.get("game") != b.get("game"):
            res["note"] = ("These are two different games, so their numbers cannot be compared. Pick two sessions of the same game.")
            return res
        if bool(a.get("benchmark")) != bool(b.get("benchmark")):
            res["note"] = "A 1-minute FPS measurement and a normal session cannot be compared. Pick two of the same kind."
            return res
        need = 50 if a.get("benchmark") else cls.MIN_COMPARE_SECS
        if min(SessionSmart.real_secs(a), SessionSmart.real_secs(b)) < need:
            res["note"] = "One of the sessions is under 2 minutes. That is too short to compare fairly."
            return res
        m, rows = cls._m, []

        def row(label, va, vb, unit, noun, same, pct, higher_better):
            if va is None or vb is None or (pct and va <= 0):
                return
            d = (vb - va) / va * 100 if pct else round(vb) - round(va)      # the difference of the numbers shown
            if abs(d) < same:
                text, better = "Your %s stayed about the same." % noun, None
            else:
                text = "Your %s %s by %.0f %s." % (noun, "increased" if d > 0 else "decreased", abs(d),
                                                   "%" if pct else unit)
                better = (d > 0) == higher_better
            rows.append({"label": label, "before": va, "after": vb, "unit": unit, "text": text, "better": better})

        row("Average FPS", a.get("avg_fps"), b.get("avg_fps"), "", "average FPS", cls.SAME_FPS, True, True)
        row("1% Low", a.get("low1"), b.get("low1"), "", "1% Low", cls.SAME_FPS, True, True)
        row("CPU temperature", m(a.get("c_temp"), 0), m(b.get("c_temp"), 0), "°C",
            "average CPU temperature", cls.SAME_TEMP, False, False)
        row("GPU temperature", m(a.get("g_temp"), 0), m(b.get("g_temp"), 0), "°C",
            "average GPU temperature", cls.SAME_TEMP, False, False)
        row("CPU power", m(a.get("c_pow"), 0), m(b.get("c_pow"), 0), "W", "average CPU power use", cls.SAME_POW, False, False)
        row("GPU power", m(a.get("g_pow"), 0), m(b.get("g_pow"), 0), "W", "average GPU power use", cls.SAME_POW, False, False)
        res["rows"], res["ok"] = rows, bool(rows)
        res["unfair"] = cls.unfair(a, b) if rows else []
        if res["unfair"]:                       # the numbers stay, but none of them is called better or worse
            for r in rows:
                r["better"] = None
        if not rows:
            res["note"] = "These two sessions do not have enough numbers to compare."
        ch = []                         # what changed in between - only what Lmonitor knows for sure
        if a.get("driver") and b.get("driver") and a["driver"] != b["driver"]:
            ch.append("Graphics driver: %s -> %s" % (a["driver"], b["driver"]))
        if a.get("plan") and b.get("plan") and a["plan"] != b["plan"]:
            ch.append("Power mode: %s -> %s" % (a["plan"], b["plan"]))
        if a.get("overlay") is not None and b.get("overlay") is not None and a["overlay"] != b["overlay"]:
            ch.append("Overlay: %s -> %s" % ("on" if a["overlay"] else "off", "on" if b["overlay"] else "off"))
        if a.get("windows") and b.get("windows") and a["windows"] != b["windows"]:
            ch.append("Windows update: build %s -> %s" % (a["windows"], b["windows"]))
        end_a = a["start"] + (a.get("duration") or 0)
        for c in changes:
            if end_a <= c.get("t", 0) <= b["start"] and c.get("status") in ("applied", "reverted") and c.get("title"):
                ch.append(c["title"])
        res["changed"] = ch[:8]
        oa, ob = a.get("opts"), b.get("opts")
        res["seen"] = bool(oa and ob)                       # the game's settings are known both times (else the window says it cannot see them)
        res["opts"] = GameOptions.changes(oa, ob)
        fps = next((r for r in rows if r["label"] == "Average FPS"), None)
        # one single difference, and nothing holds the FPS at a number: then the change can be put down to it
        if (len(res["opts"]) == 1 and not ch and not res["unfair"] and fps and fps["better"] is not None
                and all(SessionSmart.held(x.get("smart")) is False for x in (a, b))):
            res["because"] = ["Only this setting was different. If you played the same part of the game, the FPS most likely changed because of it.",
                              "فقط همین تنظیم فرق داشت. اگر همان جای بازی بودی، به احتمال زیاد FPS به خاطر همین عوض شد."]
        return res


# =============================================================== Diagnostics
