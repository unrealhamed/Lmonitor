"""1.42.0: watching a program the person picked (Sessions > "..." > Watch a program). It does not have to be a game.

Games are noticed by themselves (SessionRecorder); every other program only when it is asked for, and only this one time: until
the person stops it or the program closes. It is saved as a session like a game's, with what the program itself used (processor,
RAM); its FPS only when it really draws all the time. Only what Windows says about running programs is read."""
import ctypes
import os
import time
from ctypes import wintypes

import psutil

from lmonitor import core
from lmonitor.engine.base import Logger
from lmonitor.engine.fps import FpsMonitor
from lmonitor.engine.readers import process_usage
from lmonitor.engine.sessions import SessionRecorder, file_texts, known_program_path
from lmonitor.engine import sessions as _sessions


def _window_pids():
    """The process number behind every window a person can see (what stands on the taskbar)."""
    u, dwm = ctypes.WinDLL("user32"), ctypes.WinDLL("dwmapi")
    PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    u.EnumWindows.argtypes = (PROC, wintypes.LPARAM)
    u.IsWindowVisible.argtypes = u.GetWindowTextLengthW.argtypes = (wintypes.HWND,)
    u.GetWindow.argtypes, u.GetWindow.restype = (wintypes.HWND, wintypes.UINT), wintypes.HWND
    u.GetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int)
    u.GetClassNameW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
    u.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
    u.FindWindowExW.argtypes, u.FindWindowExW.restype = (wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR), wintypes.HWND
    dwm.DwmGetWindowAttribute.argtypes = (wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD)
    out = []

    def owner(h):
        pid = wintypes.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        return pid.value

    def each(h, _):
        cloaked = ctypes.c_int(0)
        if not u.IsWindowVisible(h) or not u.GetWindowTextLengthW(h) or u.GetWindow(h, 4) or u.GetWindowLongW(h, -20) & 0x80:
            return True                          # hidden, without a name, another window's box, or a tool window
        dwm.DwmGetWindowAttribute(h, 14, ctypes.byref(cloaked), 4)
        if cloaked.value:                        # an app Windows only keeps ready, or one on another desktop
            return True
        cls = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(h, cls, 64)
        if cls.value == "ApplicationFrameWindow":            # a Store app: the frame belongs to Windows, the app is inside
            h = u.FindWindowExW(h, None, "Windows.UI.Core.CoreWindow", None) or h
        out.append(owner(h))
        return True
    u.EnumWindows(PROC(each), 0)
    return list(dict.fromkeys(out))


def program_name(path):
    """What a person calls the program: its own description, else its product name, else the file's name. (A game's name is
    looked for differently, sessions.program_title: there the file's name says little and the folder more.)"""
    t = file_texts(path)
    for key in ("FileDescription", "ProductName"):
        name = " ".join((t.get(key) or "").split())
        if name and len(name) <= 60:
            return name
    return os.path.splitext(os.path.basename(path))[0]


def open_programs(skip=()):
    """[{pid, exe, name}] of the open programs, by name; without Windows' own parts and Lmonitor."""
    out, seen = [], set()
    for pid in _window_pids():
        if pid in skip or pid == os.getpid():
            continue
        try:
            p = psutil.Process(pid)
            exe, path = p.name(), p.exe()
        except (psutil.Error, OSError):
            continue
        low = exe.lower()
        if low in seen or low in FpsMonitor.SHELL or low in ("lmonitor.exe", "presentmon.exe"):
            continue
        seen.add(low)
        known_program_path(low)                  # (reads Windows' list once) - then the icon of this one is found too
        if _sessions._RUN_PATHS is not None:
            _sessions._RUN_PATHS.setdefault(low, path)
        out.append({"pid": pid, "exe": exe, "name": program_name(path)})
    return sorted(out, key=lambda x: x["name"].lower())


class ProgramWatch(SessionRecorder):
    """Records the one program that was picked. Runs on the session recorder's thread, after it (SessionRecorder.after)."""
    RESUME = 0                  # only this one time
    MIN_SECONDS = 10            # asked for by the person: a short look counts too
    KEYS = SessionRecorder.KEYS + ("p_use", "p_ram")
    DRAWS, DRAWS_SHARE = 20, 0.5        # FPS / share of the samples: below it the program draws only when something changes,
                                        # and its "FPS" would say nothing about how smooth it is

    def __init__(self, fps, cpu, gpu, store, main):
        super().__init__(fps, cpu, gpu, store)
        self.main = main
        self.held = core.Watching()     # 1.45.0: beside the core
        self.want = None                # {"pid", "exe", "name", "since"}
        self.ending = False
        self.programs = None            # the list to pick from; None = not looked yet
        self.looking = False
        self.result = {}                # {"sid": the saved session, or 0 when it was too short} of the last one
        self.gen = 0                    # +1 whenever the window has something new to show
        self._old = None                # (time, {pid: cpu time}) of the last reading
        main.after = self.step
        main.taken = lambda pid: self.want is not None and self.want["pid"] == pid

    # ---- what the window asks for
    def look(self):
        """Reads the open programs (on a thread of its own: a few file names are read)."""
        self.looking = True
        try:
            cur = self.main.cur
            got = [] if self.safe else open_programs({cur["pid"]} if cur else ())
        except Exception:
            Logger.error("open programs")
            got = []
        self.programs, self.looking = got, False
        self.gen += 1

    def start(self, pid):
        it = next((x for x in self.programs or [] if x["pid"] == pid), None)
        if it is None or self.want is not None or self.safe:
            return False
        self.result, self.ending, self._old = {}, False, None
        self.want = dict(it, since=time.time())
        self.held.set(it["pid"])
        self.gen += 1
        return True

    def stop_watch(self):
        """The next step (at most 2 s later) saves it."""
        if self.want is not None:
            self.ending = True
            self.gen += 1

    def view(self):
        w = self.want
        return {"on": w is not None, "name": w["name"] if w else "", "exe": w["exe"] if w else "", "ending": self.ending,
                "since": time.strftime("%H:%M", time.localtime(w["since"])) if w else "", "looking": self.looking,
                "ready": self.programs is not None, "programs": self.programs or [], "safe": bool(self.safe),
                "done": self.result.get("sid", -1)}

    # ---- one step of 2 s
    def step(self, now):
        w = self.want
        if w is None:
            return
        if self.cur is None:
            if self.ending:
                self._end(0)
            elif not self.safe:
                self.SKIP_APPS = SessionRecorder.SKIP_APPS | {w["exe"].lower()}      # its other processes are not "other programs"
                self._begin(w["pid"], w["exe"], self.fps.counters(w["pid"]) or (0, 0.0, [0] * 4001, {}), now)
                self._own(w["exe"].lower())       # the first reading only starts the count
            return
        if self.ending or not self._alive(self.cur):
            self._end(self.finish(now if self.ending else self.cur["last_frame"]) or 0)
        elif not self.safe:                       # beside a game with anti-cheat nothing is looked at: a hole in the line
            self._sample(now)
            if self.cur is not None:
                self.cur["last_frame"] = now

    def _end(self, sid):
        self.want, self.cur, self.ending, self.result = None, None, False, {"sid": sid}
        self.held.set(None)
        self.gen += 1

    def _drawing(self, cur, now):
        return True                               # a program that draws nothing is still there

    def _title(self, pid, name):
        if self.on_title:
            self.on_title(name, self.want["name"])
        return self.want["name"]

    def _options(self, pid, title):
        return None                               # game settings are for games

    def _more(self, cur, now, f, gu):
        out = super()._more(cur, now, f, gu)
        if self.main.cur is not None:             # the recorder of the game read the cores a moment ago: too short for a number
            out["core"] = None
        out["p_use"], out["p_ram"] = self._own(cur["name"].lower())
        return out

    def _own(self, exe):
        """(% of the whole processor, GB of RAM) of the program, all its processes together - as in Task Manager."""
        t, use = time.monotonic(), process_usage(True)
        mine = {pid: r for pid, r in use.items() if (r[0] or "").lower() == exe}
        old, self._old = self._old, (t, {pid: r[1] for pid, r in mine.items()})
        if not mine:
            return None, None
        ram = round(sum(r[4] for r in mine.values()) / 2 ** 30, 3)
        if old is None or t - old[0] < 0.5:
            return None, ram
        # a process that began since then counts whole, one that ended is lost for this one reading
        spent = sum(max(0, r[1] - old[1].get(pid, 0)) for pid, r in mine.items()) / 1e7
        return round(min(100.0, spent / (t - old[0]) / (psutil.cpu_count() or 1) * 100), 1), ram

    # ---- what is saved
    FRAME_KEYS = ("fps", "ft_med", "hitch", "frames", "sync", "rfps", "gen", "lat", "jit")

    def _save(self, cur, end, live):
        c, n = cur["c"], len(cur["c"]["t"])
        if sum(1 for x in c["fps"] if (x or 0) >= self.DRAWS) < self.DRAWS_SHARE * n:
            c = dict(c, **{k: [None] * n for k in self.FRAME_KEYS})
            none = (0, 0.0, [0] * 4001, {})
            use = dict(cur, c=c, base=none, last=(0, 0.0), hist=none[2], modes={}, acc=[0, 0.0, [0] * 4001, {}], pcount=0)
            sid = super()._save(use, end, live)
            cur["sid"] = use["sid"]
            return sid
        return super()._save(cur, end, live)

    def _about(self, cur):
        mid = lambda v: round(sum(v) / len(v), 2) if v else None
        cpu, ram = [[x for x in cur["c"][k] if x is not None] for k in ("p_use", "p_ram")]
        return {"watch": True, "prog": {"cpu": [mid(cpu), max(cpu, default=None)], "ram": [mid(ram), max(ram, default=None)],
                                        "total": round(psutil.virtual_memory().total / 2 ** 30, 1)}}


class ProgramReport:
    """What a watched program did to the PC, in plain words (both languages)."""
    LIGHT, BUSY = (5, 0.10), (25, 0.25)           # % of the processor on average, share of the RAM at most

    @classmethod
    def level(cls, p):
        cpu, ram = (p.get("cpu") or [None])[0], (p.get("ram") or [None, None])[1]
        if cpu is None or ram is None:
            return ""
        part = ram / p["total"] if p.get("total") else 0
        return "busy" if cpu >= cls.BUSY[0] or part >= cls.BUSY[1] else "light" if cpu < cls.LIGHT[0] and part < cls.LIGHT[1] else "some"

    WORDS = {"light": ("This program was light on your PC.", "این برنامه برای کامپیوترت سبک بود."),
             "some": ("This program used a fair part of your PC's power.", "این برنامه بخشی از توان کامپیوترت را گرفت."),
             "busy": ("This program kept your PC busy.", "این برنامه کامپیوترت را حسابی مشغول کرد."),
             "": ("There is too little to say how heavy this program is.", "داده کم است و نمی‌شود گفت این برنامه چقدر سنگین است.")}
    TIP = (" If you do not need it while you play, close it first.", " اگر موقع بازی لازمش نداری، اول ببندش.")

    @staticmethod
    def pct(v):
        return "—" if v is None else "%.1f%%" % v if 0 < v < 10 else "%.0f%%" % v

    @staticmethod
    def size(gb):
        return "—" if gb is None else "%.1f GB" % gb if gb >= 1 else "%.0f MB" % (gb * 1024)

    @classmethod
    def build(cls, p):
        """{level, text: [en, fa], more: [en, fa], cpu, cpu_max, ram, ram_max: ready to show}"""
        cpu, ram, lv = p.get("cpu") or [None, None], p.get("ram") or [None, None], cls.level(p)
        more = ["", ""]
        if lv:
            a, b = cls.pct(cpu[0]), cls.size(ram[1])
            more = ["On average it used %s of the processor, and at most %s of RAM." % (a, b),
                    "به‌طور میانگین \u2066%s\u2069 از پردازنده و حداکثر \u2066%s\u2069 از RAM را گرفت." % (a, b)]
            if lv == "busy":
                more = [m + t for m, t in zip(more, cls.TIP)]
        return {"level": lv, "text": list(cls.WORDS[lv]), "more": more, "cpu": cls.pct(cpu[0]), "cpu_max": cls.pct(cpu[1]),
                "ram": cls.size(ram[0]), "ram_max": cls.size(ram[1])}
