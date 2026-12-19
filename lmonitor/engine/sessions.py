"""Lmonitor engine - Game sessions: store, analyzer, recorder, view, alerts, baseline, insights, report.

Part of lmonitor.engine (split from engine.py in 1.40.4, nothing changed in behaviour).
No window code lives here."""
import json
import os
import textwrap
import threading
import time
import zlib
from collections import deque
import psutil
from lmonitor.engine.base import Logger, Paths, Theme, db_open
from lmonitor.engine.readers import BackgroundReader, process_usage
from lmonitor.engine.fps import FpsMonitor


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
            try:
                out.append({"id": sid, "game": game, "start": start,
                            "duration": dur, "summary": json.loads(text)})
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
    HEAVY_CPU, HEAVY_MB = 3.0, 800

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
    def apps(cls, scans, n_scans):
        """scans: {name: [cpu_sum, peak_rss_bytes, disk_MBs_sum]} -> heavy background apps
        (with what made them heavy: processor, memory or disk)."""
        out = []
        for name, v in scans.items():
            cpu_sum, rss = v[0], v[1]
            disk = (v[2] if len(v) > 2 else 0.0) / max(1, n_scans)
            cpu = cpu_sum / max(1, n_scans)
            mb = rss / 1024 ** 2
            if cpu >= cls.HEAVY_CPU or mb >= cls.HEAVY_MB or disk >= cls.HEAVY_DISK:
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
        apps = cls.apps(meta.get("apps", {}), meta.get("scans", 0))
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
    SCAN_EVERY = 10         # background-app scan every N samples (20 s)
    CHECKPOINT = 15         # save the running session every N samples (30 s)
    IGNORE = {"lmonitor.exe", "python.exe", "pythonw.exe",     # Lmonitor's own window
              "chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe",
              "vivaldi.exe", "vlc.exe", "mpv.exe", "wmplayer.exe", "spotify.exe",
              "discord.exe", "steamwebhelper.exe", "steam.exe", "obs64.exe",
              "teams.exe", "slack.exe", "code.exe", "devenv.exe", "notepad.exe",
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
              "video.ui.exe", "msedgewebview2.exe", "applicationframehost.exe", "systemsettings.exe"}
    SKIP_APPS = {"system idle process", "system", "registry", "memcompression", "memory compression", "secure system",
                 "presentmon.exe", "lmonitor.exe", "python.exe", "pythonw.exe",
                 "searchindexer.exe", "msmpeng.exe"}
    KEYS = ("t", "fps", "c_use", "c_temp", "c_clk", "c_pow", "g_use", "g_temp", "g_clk",
            "g_pow", "vram", "vram_total", "ram", "avail", "g_plim", "g_therm")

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
            self.cur = {"pid": pid, "name": name, "start": now, "base": base,
                        "last": base[:2], "last_frame": now, "n": 0,
                        "c": {k: [] for k in self.KEYS}, "apps": {},
                        "scans": 0, "approx": False, "hist": base[2],
                        "sid": None, "extra": self._extra(), "bench": bool(self.bench),
                        "ptime": self._ptime(pid), "paused": False,
                        "acc": [0, 0.0, [0] * 4001, {}]}
            if self.bench:
                self.bench["state"] = "running"

    PAUSE_MAX = 1800        # s a launch may draw no frames (minimized / alt-tab) and still be the same session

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
        for k in self.KEYS:
            c[k].append(row[k])
        cur["n"] += 1
        if cur["n"] % self.SCAN_EVERY == 1 and not self.safe:
            self._scan_apps(cur)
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
        if cur["n"] > 1:   # the first pass only primes the CPU counters
            cur["scans"] += 1
            for name, (cpu, rss, disk) in per.items():
                e = cur["apps"].setdefault(name, [0.0, 0, 0.0])
                e[0] += cpu
                e[1] = max(e[1], rss)
                if len(e) < 3:
                    e.append(0.0)
                e[2] += disk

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

    @staticmethod
    def pair(v, unit="", spec=".0f"):
        if not v or v[0] is None:
            return "n/a"
        return f"{v[0]:{spec}}{unit}  (max {v[1]:{spec}}{unit})"

    @staticmethod
    def wrap(text, first, width=54):
        return [("row", "  " + ln, "") for ln in textwrap.wrap(text, width) or [""]]

    SEV = {"ok": ("OK", "C_OK"), "notice": ("Notice", "YELLOW"),
           "warn": ("Warning", "RED"), "unknown": ("Unknown", "DIM")}

    @classmethod
    def sev(cls, key):
        word, col = cls.SEV.get(key, cls.SEV["unknown"])
        return word, getattr(Theme, col)

    @classmethod
    def rows_summary(cls, s):
        if s is None:
            return [("row", "Select a session in the list above", "")]
        f = lambda v, u="", sp=".0f": "n/a" if v is None else f"{v:{sp}}{u}"
        when = time.strftime("%d %b %Y  %H:%M", time.localtime(s["start"]))
        lows = " / ".join("n/a" if s[k] is None else f"{s[k]:.1f}"
                          for k in ("low1", "low01"))
        rows = [("row", s["game"], f"{when}   {cls.clock(s['duration'])}"),
                ("head", "Frame rate (from PresentMon frame times)"),
                ("row", "Average FPS", f(s["avg_fps"], "", ".1f")),
                ("row", "1% low / 0.1% low", lows),
                ("head", "Load"),
                ("row", "CPU usage", cls.pair(s["c_use"], " %")),
                ("row", "GPU usage", cls.pair(s["g_use"], " %")),
                ("row", "RAM used", cls.pair(s["ram"], " %")),
                ("row", "VRAM peak", "n/a" if s.get("vram_peak") is None
                 or not s.get("vram_total") else
                 f"{s['vram_peak']:.1f} / {s['vram_total']:.1f} GB"),
                ("head", "Temperature and clocks"),
                ("row", "CPU temperature", cls.pair(s["c_temp"], " °C")),
                ("row", "GPU temperature", cls.pair(s["g_temp"], " °C")),
                ("row", "CPU clock", cls.pair(s["c_clk"], " MHz")
                 + ("  ~" if s.get("c_approx") else "")),
                ("row", "GPU clock", cls.pair(s["g_clk"], " MHz"))]
        pm = s.get("present_modes") or {}
        if pm:
            rows.append(("head", "How Windows showed the game (PresentMon)"))
            for k, v in sorted(pm.items(), key=lambda kv: -kv[1])[:4]:
                rows.append(("row", k or "Unknown", "%.0f %% of frames" % (v * 100)))
            if s.get("overlay") is not None:
                rows.append(("row", "Lmonitor overlay", "on" if s["overlay"] else "off"))
        return rows

    @classmethod
    def rows_findings(cls, s):
        if s is None:
            return [("row", "Select a session in the list above", "")]
        rows = []
        for fd in s["findings"]:
            word, col = cls.sev(fd["sev"])
            rows.append(("row", fd["title"], word, col))
            rows += cls.wrap(fd["text"], "", 74)
        if len(rows) <= 11:
            rows.append(("row", "", ""))
            rows += cls.wrap("Shown only when the sensors prove it. 'Unknown' = "
                             "a sensor was missing, not 'fine'.", "", 92)
        return rows

    @classmethod
    def rows_drops(cls, s):
        if s is None:
            return [("row", "Select a session in the list above", "")]
        if not s["drops"]:
            return [("head", "Frame-rate drops"),
                    ("row", "No drop below 60% of the previous minute", "OK",
                     Theme.C_OK)]
        rows = [("head", f"{len(s['drops'])} frame-rate drop(s)")]
        for e in s["drops"]:
            rows.append(("row", f"at {cls.clock(e['at'])}  ({e['secs']:.0f} s)",
                         f"{e['before']:.0f} -> {e['low']:.0f} FPS", Theme.YELLOW))
            rows.append(("row", "  " + e["cause"], ""))
        return rows

    @classmethod
    def rows_apps(cls, s):
        if s is None:
            return [("row", "Select a session in the list above", "")]
        if not s["apps"]:
            return [("head", "Background apps"),
                    ("row", "No heavy background apps were seen", "OK", Theme.C_OK)]
        rows = [("head", "Heavy background apps during the game")]
        for a in s["apps"]:
            mb = a.get("mb", 0)
            mem = f"{mb / 1024:.1f} GB" if mb >= 1024 else f"{mb} MB"
            rows.append(("row", a["name"], f"CPU {a.get('cpu', 0):.1f} %   RAM {mem}",
                         Theme.YELLOW))
        rows.append(("row", "", ""))
        rows += cls.wrap(f"Listed: average over {SessionAnalyzer.HEAVY_CPU:.0f} % "
                         f"of the PC's CPU or over {SessionAnalyzer.HEAVY_MB} MB. "
                         "Close what you do not need before playing.", "")
        return rows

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
                      "کمتر از ۷۰٪ شارژ روز اولش را نگه می‌دارد. بعد از چند سال این عادی است."),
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
                "why": "At the same power and load, in all your recent games. Cleaning the fans and new thermal paste usually bring it back.",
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
        only games with comparable sessions on both sides. -> sentences"""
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
            d = (med(after) - med(before)) / med(before) * 100
            name = xs[0].get("display") or xs[0]["game"]
            if abs(d) < SessionReport.SAME_FPS:
                out.append("%s: about the same FPS as before (%d session(s) before, %d after)." % (name, len(before), len(after)))
            else:
                out.append("%s: about %.0f %% %s average FPS than before (%d session(s) before, %d after)."
                           % (name, abs(d), "more" if d > 0 else "less", len(before), len(after)))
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
            text = "%s changed: %s -> %s." % (c["label"], c["before"], c["after"])
            if c["key"] in ("driver", "windows"):
                eff = cls.change_effect(done, c["t"], c["label"])
                why = (" ".join(eff[:2]) + " Lmonitor cannot tell if the change caused this.") if eff else \
                    "Not enough comparable sessions before and after it yet to tell if games run differently."
            else:
                eff = []
                why = "Detected %s." % time.strftime("%d %b", time.localtime(c["t"]))
            # games run measurably differently since then: worth more attention (still no blame)
            add("notice" if any("average FPS than before" in e for e in eff) else "info", text, why)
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
                        "Average FPS %s (usual = the middle of up to 5 earlier sessions)." % t["text"])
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
            {"key": "low1", "label": "1% low FPS", "value": s.get("low1"), "unit": ""},
            {"key": "low01", "label": "0.1% low FPS", "value": s.get("low01"), "unit": ""},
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
        if s.get("apps"):
            def why(a):
                w = []
                if a.get("cpu", 0) >= SessionAnalyzer.HEAVY_CPU:          # older sessions may lack a field
                    w.append("processor %.0f %%" % a["cpu"])
                if a.get("mb", 0) >= SessionAnalyzer.HEAVY_MB:
                    w.append("memory %.1f GB" % (a["mb"] / 1024))
                if a.get("disk", 0) >= SessionAnalyzer.HEAVY_DISK:
                    w.append("disk %.0f MB/s" % a["disk"])
                return "%s (%s)" % (a["name"], ", ".join(w))
            names = ", ".join(why(a) for a in s["apps"][:3])
            out.append({"sev": "notice", "text": "Other programs used a lot of your PC while you played.",
                        "tip": "Close what you do not need before playing: " + names + ".",
                        "more": "Listed: average over %.0f %% of the CPU, over %d MB of memory or over %.0f MB/s "
                                "of disk use. This does not prove they slowed the game - only that they were busy."
                                % (SessionAnalyzer.HEAVY_CPU, SessionAnalyzer.HEAVY_MB, SessionAnalyzer.HEAVY_DISK)})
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
                ("1% low FPS", lambda x: x.get("low1"), cls.SAME_FPS, "", True, True),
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
        row("1% low FPS", a.get("low1"), b.get("low1"), "", "1% low FPS", cls.SAME_FPS, True, True)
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
