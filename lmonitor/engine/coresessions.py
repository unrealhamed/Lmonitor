"""Lmonitor engine - sessions recorded by LmonitorCore (1.45.0).

Part of lmonitor.engine. No window code lives here.

The core only writes down what it reads (a summary with "raw", the readings, the frame times of each reading in steps of 0.25 ms).
What limited the game, the drops, the played FPS, the texts: all of that is worked out here with the recorder's own code, the first
time the window sees the session. So nothing of it costs anything while a game runs, and a session looks the same whoever recorded it."""
import json
import os
import re
import time
import zlib
from types import SimpleNamespace

from lmonitor.engine.base import Logger
from lmonitor.engine.gameoptions import GameOptions
from lmonitor.engine.sessions import SessionRecorder, SessionSmart, file_build, program_title


class CoreSessions:
    FRAMES = "fh"               # the extra column: [step, frames, step, frames ...] for each reading

    class _Keep:
        """Stands in for the store: SessionRecorder._save gives its result to this."""
        path = None

        def __init__(self, earlier):
            self.earlier, self.out = earlier, None

        def list(self):
            return self.earlier

        def save(self, summary, samples):
            self.out = summary
            return 1

    @staticmethod
    def cpu_name(raw):
        """As the sensor library writes it ("12th gen intel core i7-12700h"): one name for the same processor in all sessions."""
        s = re.sub(r"\((r|tm)\)|\bcpu\b", "", (raw or "").lower()).split("@")[0]
        return " ".join(s.split())

    @staticmethod
    def full(pairs):
        out = [0] * 4001
        for b, n in zip(pairs[::2], pairs[1::2]):
            out[b] += n
        return out

    @classmethod
    def clean(cls, c):
        """The readings without the extra column, every column there."""
        n = len(c["t"])
        return {k: c[k] if len(c.get(k) or []) == n else [None] * n for k in SessionRecorder.KEYS}

    @classmethod
    def played(cls, cur, frames):
        """The played frames only, as SessionRecorder._count: here all readings are known at once."""
        c, nm = cur["c"], cur["normal"] or {}
        own = SessionSmart.own(c)
        state = SessionSmart.left_out({k: c[k] for k in SessionSmart.LEFT_KEYS}, nm.get("fps") or own[0], max(nm.get("g") or 0, own[1] or 0))[0]
        for i, st in enumerate(state):
            if st is not None:
                continue
            for b, n in zip(frames[i][::2], frames[i][1::2]):
                cur["phist"][b] += n
                cur["pcount"] += n
                cur["pms"] += n * (b + 0.5) / 4.0

    @classmethod
    def options(cls, exe, title, start, earlier):
        """The game's own graphics settings. They are read after the game now: they count only when the file was not written since
        the session began, or says the same as in the session before - else nobody knows when they were changed."""
        try:
            g = GameOptions(exe, title)
            if not g.now or g.path is None:
                return None
            o = g.session(start)
            last = next((x["summary"].get("opts") for x in reversed(earlier) if x["summary"].get("opts")), None)
            return o if o and (g.stamp < start or o == last) else None
        except Exception:
            Logger.error("core session options")
            return None

    @classmethod
    def finish(cls, raw, samples, earlier=(), on_title=None):
        """raw: the core's summary. earlier: this game's sessions before it, oldest first ([{"summary", "start", "game"}]).
        -> the finished summary, or None when the game was never really played (open behind other windows the whole time)."""
        c, frames = cls.clean(samples), samples.get(cls.FRAMES) or [[]] * len(samples["t"])
        keep = cls._Keep([x for x in earlier if (x.get("game") or "").lower() == raw["game"].lower()])
        rec = SessionRecorder(None, SimpleNamespace(name=cls.cpu_name(raw.get("cpu_name"))), SimpleNamespace(display_name=lambda: raw.get("gpu_name") or ""), keep)
        exe = raw.get("exe") or ""
        extra = {k: raw.get(k) for k in ("plan", "mode", "driver", "windows", "overlay")}
        title = ""
        if exe and os.path.exists(exe):
            extra.update(file_build(exe))
            title = program_title(exe)
            if title and on_title:
                on_title(raw["game"], title)
        cur = {"name": raw["game"], "start": raw["start"], "normal": rec._normal(raw["game"]), "hz": raw.get("hz") or None, "c": c, "approx": False,
               "apps": raw.get("apps") or {}, "scans": raw.get("scans") or 0, "extra": extra, "gaps": raw.get("gaps") or [], "marks": raw.get("marks") or [],
               "shift": raw.get("shift") or 0.0, "sid": None, "n": len(c["t"]), "phist": [0] * 4001, "pcount": 0, "pms": 0.0, "opt": None,
               "acc": [raw["frames"], raw["total_ms"], cls.full(raw["hist"]), dict(raw.get("modes") or {})], "base": (0, 0.0, [0] * 4001, {}), "last": (0, 0.0), "hist": [0] * 4001}
        cls.played(cur, frames)
        rec._save(cur, raw["end"], live=bool(raw.get("live")))
        out = keep.out
        if out is None:
            return None
        if raw.get("note"):
            out["note"] = raw["note"]
        if not raw.get("live"):
            opts = cls.options(exe, title, raw["start"], keep.earlier)
            if opts:
                out["opts"] = opts
        return out

    @classmethod
    def adopt(cls, store, on_title=None):
        """The finished sessions the core left behind, oldest first: worked out and kept. -> how many. A session that still runs
        stays as it is (the core writes it again every 30 s)."""
        con, done = store._con(), 0
        try:
            # (json_extract, not LIKE: a note of the user may hold any text)
            rows = con.execute("SELECT id, summary, samples FROM sessions WHERE json_extract(summary,'$.raw')=1 AND json_extract(summary,'$.live')=0"
                               " AND samples IS NOT NULL ORDER BY start").fetchall()
            for sid, text, blob in rows:
                try:
                    raw, c = json.loads(text), json.loads(zlib.decompress(blob))
                    earlier = [x for x in reversed(store.every()) if x["start"] < raw["start"]]
                    out = cls.finish(raw, c, earlier, on_title)
                    if out is None:
                        con.execute("DELETE FROM sessions WHERE id=? AND summary=?", (sid, text))
                    else:
                        con.execute("UPDATE sessions SET duration=?, summary=?, samples=? WHERE id=? AND summary=?",
                                    (out["duration"], json.dumps(out), zlib.compress(json.dumps(cls.clean(c)).encode("utf-8")), sid, text))
                    con.commit()
                    done += 1
                except Exception:
                    Logger.error("core session")
        finally:
            con.close()
        return done


class CoreRecorder(SessionRecorder):
    """Backend.sessions in the window beside the core: records nothing, takes over what the core recorded."""
    live = None                 # (game, start, shift) of the session that runs now

    def tick(self):
        if self.busy:
            return
        super().tick()

    def step(self, now):
        try:
            n = CoreSessions.adopt(self.store, self.on_title)
        except Exception:
            Logger.error("core sessions")
            n = 0
        was, self.live = self.live, self._running()
        if n or (was and was[3]) != (self.live and self.live[3]):      # finished ones, or the running one was written again
            self.version += 1

    def _running(self):
        con = self.store._con()
        try:
            r = con.execute("SELECT game, start, json_extract(summary,'$.shift'), json_extract(summary,'$.end') FROM sessions WHERE json_extract(summary,'$.raw')=1"
                            " AND json_extract(summary,'$.live')=1 ORDER BY start DESC LIMIT 1").fetchone()
        finally:
            con.close()
        return r

    def status(self):
        if self.live:
            s = max(0, int(time.time() - self.live[1] - (self.live[2] or 0)))
            return "Recording %s  %d:%02d:%02d" % (self.live[0], s // 3600, s % 3600 // 60, s % 60), True
        return "Waiting for a game to open", False

    def mark(self, now=None):
        return False            # the core does it itself

    def stop(self):
        pass
