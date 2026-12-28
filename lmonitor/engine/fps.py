"""Lmonitor engine - Frames: Windows' present queue and the FPS monitor (PresentMon).

Part of lmonitor.engine (split from engine.py in 1.40.4, nothing changed in behaviour).
No window code lives here."""
import atexit
import ctypes
import os
import struct
import subprocess
import heapq
import threading
import time
from collections import deque
import psutil
from lmonitor.engine.base import Logger, Paths, Theme
from lmonitor.engine.winapi import WinApi
from lmonitor.engine.readers import ChildJob, process_names


class PresentQueue:
    """Every program's presents straight from the graphics kernel: DxgKrnl event 469 (a present is put in
    the GPU's queue, once per frame) through a trace session of its own, read in this process.
    on_present(program id, context, QPC seconds). Needs administrator rights, as PresentMon does."""
    NAME = "LmonitorPresents"
    DXGKRNL = "802ec45a-1e99-4b83-9920-87c98277ba9d"
    ID = (469).to_bytes(2, "little")
    _CB = ctypes.WINFUNCTYPE(None, ctypes.c_void_p) if hasattr(ctypes, "WINFUNCTYPE") else None

    def __init__(self, on_present):
        self.on_present = on_present
        self._session = self._trace = None
        self._freq = 1e7

    @classmethod
    def _props(cls):
        buf = ctypes.create_string_buffer(120 + 2048)           # EVENT_TRACE_PROPERTIES + the names
        struct.pack_into("<I", buf, 0, len(buf))
        struct.pack_into("<II", buf, 40, 1, 0x20000)            # clock: QPC; WNODE_FLAG_TRACED_GUID
        struct.pack_into("<III", buf, 48, 64, 16, 64)           # 64 KB buffers, 16 to 64 of them
        struct.pack_into("<II", buf, 64, 0x100, 1)              # real time; flushed at least once a second
        struct.pack_into("<II", buf, 112, 0, 120)
        return buf

    def start(self):
        """-> False when Windows does not allow it."""
        try:
            import uuid
            a = self._adv = ctypes.WinDLL("advapi32", use_last_error=True)
            U64, U32, P = ctypes.c_uint64, ctypes.c_uint32, ctypes.c_void_p
            a.StartTraceW.argtypes = [P, ctypes.c_wchar_p, P]
            a.EnableTraceEx2.argtypes = [U64, P, U32, ctypes.c_ubyte, U64, U64, U32, P]
            a.ControlTraceW.argtypes = [U64, ctypes.c_wchar_p, P, U32]
            a.OpenTraceW.argtypes, a.OpenTraceW.restype = [P], U64
            a.ProcessTrace.argtypes = [P, U32, P, P]
            a.CloseTrace.argtypes = [U64]
            a.ControlTraceW(0, self.NAME, self._props(), 1)     # one that a crash left behind
            h = U64(0)
            if a.StartTraceW(ctypes.byref(h), self.NAME, self._props()) != 0:
                return False
            self._session = h.value
            guid = ctypes.create_string_buffer(uuid.UUID(self.DXGKRNL).bytes_le, 16)
            if a.EnableTraceEx2(h, guid, 1, 4, 0x8000000, 0, 0, None) != 0:      # keyword "Present"
                self.stop()
                return False
            f = ctypes.c_int64(0)
            ctypes.windll.kernel32.QueryPerformanceFrequency(ctypes.byref(f))
            self._freq = float(f.value or 1e7)
            self._cb = self._CB(self._event)
            self._name = ctypes.create_unicode_buffer(self.NAME)
            log = self._log = ctypes.create_string_buffer(448)  # EVENT_TRACE_LOGFILEW
            struct.pack_into("<Q", log, 8, ctypes.addressof(self._name))
            struct.pack_into("<I", log, 28, 0x100 | 0x1000 | 0x10000000)     # real time, raw clock, event records
            struct.pack_into("<Q", log, 424, ctypes.cast(self._cb, ctypes.c_void_p).value)
            t = a.OpenTraceW(log)
            if t == 2 ** 64 - 1:
                self.stop()
                return False
            self._trace = t
            threading.Thread(target=self._read, args=(t,), name="present queue", daemon=True).start()
            return True
        except Exception:
            Logger.error("present queue")
            self.stop()
            return False

    def _read(self, t):
        self._adv.ProcessTrace(ctypes.byref(ctypes.c_uint64(t)), 1, None, None)      # returns when it is stopped

    def _event(self, rec, _at=ctypes.string_at, _un=struct.unpack_from):
        # called for every event of the session (a few thousand a second): the wrong ones leave at once
        if _at(rec + 40, 2) != self.ID:
            return
        try:
            h = _at(rec, 104)                                   # EVENT_RECORD
            data = _un("<Q", h, 96)[0]
            chain = _un("<Q", _at(data, 8))[0] if data and _un("<H", h, 86)[0] >= 8 else 0
            self.on_present(_un("<I", h, 12)[0], chain, _un("<q", h, 16)[0] / self._freq)
        except Exception:
            Logger.error("present queue event")

    def stop(self):
        s, self._session = self._session, None
        t, self._trace = self._trace, None
        try:
            if s is not None:
                self._adv.ControlTraceW(s, None, self._props(), 1)
            if t is not None:
                self._adv.CloseTrace(t)
        except Exception:
            pass


class FpsMonitor:
    IGNORE = {"dwm.exe", "explorer.exe", "lmonitor.exe", "lmonitorcore.exe", "systemmonitor.exe", "python.exe",
              "pythonw.exe", "presentmon.exe"}
    # 1.41.1: the parts of Windows itself (lock screen, taskbar, Start, search, the on-screen keyboard ...): never a
    # game, and an old session one of them left behind is not shown (SessionStore.list)
    SHELL = {"lockapp.exe", "logonui.exe", "explorer.exe", "dwm.exe", "shellexperiencehost.exe", "shellhost.exe",
             "startmenuexperiencehost.exe", "startmenu.exe", "searchhost.exe", "searchapp.exe", "searchui.exe",
             "textinputhost.exe", "applicationframehost.exe", "systemsettings.exe", "sihost.exe", "ctfmon.exe",
             "widgets.exe", "widgetboard.exe", "widgetservice.exe", "gamebar.exe", "gamebarftserver.exe",
             "gamebarpresencewriter.exe", "peopleexperiencehost.exe", "screenclippinghost.exe", "snippingtool.exe",
             "screensketch.exe", "consent.exe", "credentialuibroker.exe", "useroobebroker.exe", "lockscreen.exe",
             "taskmgr.exe", "winlogon.exe", "csrss.exe", "windowsinternal.composableshell.experiences.textinput.inputapp.exe"}
    # drawn often but never a game (also ignored by game sessions)
    NOT_GAMES = {"chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe",
                 "msedgewebview2.exe"} | SHELL

    class ProcData:
        __slots__ = ("recent", "total_ms", "count", "last", "name", "hist", "clock", "held", "held_hud", "modes",
                     "chain", "chain_n", "chain_t", "seen", "fresh", "sync_on", "sync_n",
                     "rend", "lat", "typed")

        def __init__(self):
            self.recent = deque()  # (frame time, ms) of the last 60 seconds
            self.clock = 0.0       # time of this program's newest frame (see _reader)
            self.total_ms = 0.0
            self.count = 0
            self.last = 0.0
            self.name = ""
            self.hist = [0] * 4001   # frame times in 0.25 ms steps (sessions)
            self.held = None         # (time, fps, last frame ms): the bar's last good reading
            self.held_hud = None     # (time, fps, worst ms or None): the graph overlay's
            self.modes = {}          # how Windows showed the frames (PresentMode) -> frames
            self.chain = None        # 1.30.0: the swap chain the numbers follow (the game's main one)
            self.chain_n = {}        # swap chain -> frames in the current second
            self.chain_t = 0.0       # start of that second
            self.seen = False        # its first frame came
            self.fresh = 0.0         # when it came to the front
            self.sync_on = 0         # frames shown with V-Sync (PresentMon's SyncInterval > 0)
            self.sync_n = 0          # frames whose SyncInterval was known
            self.rend = deque()      # times of the RENDERED frames of the last 60 s (frame generation adds others)
            self.lat = deque()       # (time, PC latency ms) of the last 60 s, where PresentMon gives it
            self.typed = False       # PresentMon said the frame type of this program's frames

    LAG_KEEP = 2.0          # s of arrival delays looked at by lag() (1.40.0: was 4; one late batch kept the
                            # frame-time line up to a second behind for 4 s)
    LAG_MAX = 4.5           # s; frames can arrive this late when the PC is very busy
    ALIVE = 5.0             # s without new frames before a program counts as "not drawing"
    HOLD = 1.0              # s the last good number stays when a batch of frames is late (1.40.0: was 5)
    # 1.28.2: the FPS number is measured over the NEWEST frames (the last FPS_WINDOW s of them).
    # Before, it was the second ending at now - lag(), and lag() is the WORST delay of the last
    # 4 s (up to 4.5 s): one late batch kept the number seconds behind the game, so a sudden drop
    # showed up 2-5 s later; a game that stopped drawing kept its last number for HOLD (5 s).
    FPS_WINDOW = 0.25       # s of the newest frames the FPS number is measured over (1.30.0: was 0.5,
                            # set for frames that came once a second; now they come every ~0.1 s)
    STALL_SLACK = 0.25      # s past the usual delivery delay before "no new frame" counts as a stall
    # 1.30.0, the real cause of the late numbers: PresentMon's Windows trace session (ETW) has no
    # flush timer and 64 KB buffers, so Windows handed the frames over only when a buffer was full
    # or once a second - the overlay was always ~1 s (a whole batch) behind the game. While an
    # overlay shows a game's frames, Lmonitor now asks Windows to hand over the session's buffers
    # every FLUSH_PERIOD (one cheap system call); PresentMon itself writes out what it got every
    # 100 ms. Frames then arrive ~0.1 - 0.2 s after they were drawn instead of up to ~1 s.
    # 1.30.1: Avg and 1% Low follow the game too: both are measured over the newest STATS_WINDOW s
    # of frames, on every reading. Before, Avg was the average of EVERY frame since PresentMon
    # first saw the program (menus, loading screens, alt-tab - it hardly moved after a few
    # minutes), and 1% Low was worked out only every 2 s over the last 60 s.
    STATS_WINDOW = 3.0      # s (1.40.0: was 10, Avg was seconds behind every change; now the same as 1% Low)
    # 1.40.0: 1% Low = the FPS that 99 % of the newest frames reach (the 99th percentile frame time, as
    # graphics driver overlays show it), over the newest LOW_WINDOW s. Before, it was the average of the
    # slowest 1 %: with ~600 frames that is 6 frames, so a single hitch of half a second held the number
    # at "12" for 10 s while the game ran at a steady 60.
    LOW_WINDOW = 3.0        # s
    LOW_FRAMES = 30         # fewer frames than this in it: no 1% Low (it would be a guess)
    BUSY, BUSY_S = 5, 2.0   # a program in front is followed once it drew BUSY frames in BUSY_S s: an app that
                            # is only repainted now and then (a chat, an editor) is not a game at "1 FPS"
    # a trace session of Lmonitor's own: another program that starts PresentMon with its usual session
    # name (several FPS tools do) ended Lmonitor's frames, or the other way round
    SESSION = "LmonitorFrames"
    FLUSH_PERIOD = 0.02     # s (a fraction of a millisecond a call). Measured in a 100 FPS game: frames
                            # arrive 111 ms after they were drawn (40 ms: 137, 100 ms: 233)
    # Windows can get into a state in which the very events PresentMon lives on (DXGI Present and a few of
    # the graphics kernel) are not sent to anybody, while all others are: PresentMon runs, gives nothing
    # and does not say so (measured 2026-12-12 with a raw trace). Then the frames are read directly from
    # the graphics kernel's present queue (PresentQueue); PresentMon gets a new try now and then.
    DRY_DIRECT = 1.5                        # s without a line while FPS is wanted: read directly
    DRY_AGAIN = 0.4                         # ... when PresentMon gave none before: at once
    DRY_FIRST, DRY_MOST = 60.0, 900.0       # ... before PresentMon is started again (doubles)
    OLD_SESSION = "PresentMon"              # the name Lmonitor used up to 1.31; killed with it, it stayed
    _dry = 0
    _lines = 0
    FLUSH_WANTED = 1.5      # s after the last overlay reading the flushing stops (nothing shows FPS)

    def __init__(self):
        self.lock = threading.Lock()
        self.procs = {}
        self.proc = None
        self.status = ""
        self._lags = deque()   # (arrival time, how late the frame arrived)
        self._target = None    # the game the overlays follow (see target())
        self._before = self._front = None      # the one before it; the program in front
        self._direct_last, self._names = {}, {}        # (program, chain) -> its last present; names
        self._want_t = 0.0     # last time an overlay asked for the numbers (flushing, see _flusher)
        atexit.register(self.stop)

    def target(self, now=None):
        """The program whose frames the overlays show: the one in front when it draws frames;
        when something else is in front for a moment (alt-tab, a launcher, the overlay itself)
        the game it showed before, while that game keeps drawing. Call with the lock held.
        Before, every moment without the game in front - or a batch of frames that came 2 s
        late on a busy PC - showed "N/A"."""
        now = time.time() if now is None else now
        fg = WinApi.foreground_pid()
        p = self.procs.get(fg)
        if fg != self._front:
            self._front = fg
            if p is not None:       # it came to the front: Avg and 1% Low start again (in the background
                p.fresh = now       # games are slowed down, those frames held both numbers down for seconds)
        if p is not None and now - p.last <= self.ALIVE and p.name.lower() not in self.NOT_GAMES:
            busy = self._busy(p, now)
            if fg != self._target and busy:
                self._before, self._target = self._target, fg
            if fg == self._target:
                b = self.procs.get(self._before)
                if busy or b is None or b is p or not self._busy(b, now):
                    return fg, p
                self._before, self._target = None, self._before     # idle: back to the game that still draws
        t = self._target
        p = self.procs.get(t) if t is not None else None
        if p is not None and now - p.last <= self.ALIVE:
            return t, p
        return None, None

    def _busy(self, p, now):
        """Does it draw steadily - and long enough that its line has two points to show?"""
        end = now - self._lag_kept
        n = old = 0
        for t, _ms in reversed(p.recent):
            if t < end - self.BUSY_S:
                break
            n, old = n + 1, old + (t <= end)
            if n >= self.BUSY and old >= 2:
                return True
        return False

    def _trail_back(self, p, end):
        """(time, ms) of the frames the line shows, newest first: those of the program followed now, and
        before the moment it was switched to those of the one followed then. (The line was wiped and
        filled up again at every switch between a game and another window.) Call with the lock held."""
        tr = self._trail
        if tr is None:
            tr = self._trail = []               # [program, followed from], oldest first
        if not tr or tr[-1][0] is not p:
            last = tr[-1][0].recent[-1][0] if tr and tr[-1][0].recent else 0.0
            tr.append((p, min(end, last) if end - last < 5.0 else 0.0))
            while len(tr) > 1 and (len(tr) > 8 or tr[1][1] < end - 5.0):
                del tr[0]
        upto = end
        for q, start in reversed(tr):
            for f in reversed(q.recent):
                if f[0] <= start:
                    break
                if f[0] <= upto:
                    yield f
            if start <= 0.0:
                return
            upto = start

    # ---- process control
    @property
    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def start(self):
        if self.alive:
            return
        if not os.path.exists(Paths.PRESENTMON):
            self.status = "PresentMon.exe not found"
            return
        self._free_old_session()
        try:
            # Only frame times are read: GPU-work and input tracking are switched off
            # (fewer Windows trace events while a game runs), and programs that are
            # never games are left out (fewer lines for Lmonitor to read).
            skip = []
            for name in sorted(self.IGNORE | self.NOT_GAMES):
                skip += ["--exclude", name]
            self.proc = subprocess.Popen(
                [Paths.PRESENTMON, "--output_stdout", "--no_console_stats", "--qpc_time_ms",
                 "--session_name", self.SESSION, "--stop_existing_session", "--no_track_gpu", "--no_track_input",
                 # 1.41.1: without these two PresentMon has no FrameType / MsPCLatency columns at all (0 samples in
                 # real games); both only listen to events a game or driver already sends
                 "--track_frame_type", "--track_pc_latency"] + skip,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL, text=True, encoding="utf-8",
                errors="replace", bufsize=1,
                creationflags=0x08000000 | 0x4000)  # no window, below normal
            ChildJob.add(self.proc)             # it never outlives Lmonitor, also after a crash
        except Exception as e:
            self.proc = None
            self.status = f"PresentMon error: {e}"[:60]
            return
        self.status = "PresentMon: waiting for data"
        self._lines, self._started, self._line_t = 0, time.time(), 0.0
        threading.Thread(target=self._reader, args=(self.proc,),
                         daemon=True).start()
        threading.Thread(target=self._flusher, args=(self.proc,), daemon=True).start()

    @classmethod
    def flush_session(cls, name=None):
        """Ask Windows to hand over the trace session's buffers now (ControlTraceW, FLUSH).
        -> the Windows error code (0 = done). Needs the same rights PresentMon has (admin)."""
        import ctypes
        size = 120 + 2 * 1024                       # EVENT_TRACE_PROPERTIES + room for the names
        buf = ctypes.create_string_buffer(size)
        ctypes.c_uint32.from_buffer(buf, 0).value = size       # Wnode.BufferSize
        ctypes.c_uint32.from_buffer(buf, 116).value = 120      # LoggerNameOffset
        ctypes.c_uint32.from_buffer(buf, 112).value = 120 + 1024   # LogFileNameOffset
        fn = ctypes.windll.advapi32.ControlTraceW
        fn.argtypes = [ctypes.c_uint64, ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_uint32]
        fn.restype = ctypes.c_uint32
        return fn(0, name or cls.SESSION, buf, 3)              # 3 = EVENT_TRACE_CONTROL_FLUSH

    def _free_old_session(self):
        """An older Lmonitor that was killed (by its update) left its trace session running: it takes one
        of Windows' few places until a restart. Ended when no program that could own it runs."""
        try:
            names = [n.lower() for n in process_names()]
            if not any(n.startswith(("presentmon", "capframex", "frameview")) and n != "presentmonservice.exe" for n in names):
                self.stop_session(self.OLD_SESSION)
        except Exception:
            pass

    def _restart_if_dead(self, proc, now):
        """-> True when PresentMon was ended so that ensure_fps starts it again: its session is gone, or
        it never got a line although FPS is wanted (see DRY_FIRST)."""
        gone = self.flush_session() == 4201                     # ERROR_WMI_INSTANCE_NOT_FOUND
        wanted = now - self._want_t <= self.FLUSH_WANTED
        silent = now - max(self._started, self._line_t) if wanted else 0.0
        # (30 s from its start on: a loading screen draws nothing - it was ended and started every 2 s)
        if self.direct is not None and now - self._direct_t > 30 and not any(
                now - p.last < 30 for p in list(self.procs.values())):
            d, self.direct = self.direct, None      # nothing draws any more (the desktop): stop listening
            self._direct_off, self._direct_fg = now, WinApi.foreground_pid()
            d.stop()
        if (silent > (self.DRY_AGAIN if self._was_dry and self._lines <= 1 else self.DRY_DIRECT) and self.direct is None and not (gone and now - self._started > 5)
                # an idle program in front (Word) drew nothing: it is not tried again at once, only after a minute
                and (now - self._direct_off > 60 or WinApi.foreground_pid() != self._direct_fg) and self._program_in_front()):
            d = PresentQueue(self._direct_frame)
            if d.start():
                if proc is not self.proc:       # Lmonitor is closing: nobody would stop it
                    d.stop()
                    return True
                first = not self._was_dry
                self.direct, self._was_dry, self._direct_t = d, True, now
                self.status = "reading frames directly (PresentMon gives none)"
                if first:
                    Logger.note("fps", "PresentMon gives no frames - read directly from Windows' present queue")
        wait = min(self.DRY_MOST, self.DRY_FIRST * 2 ** self._dry)
        # while the frames are read directly nothing is missing: PresentMon is not started again then (the
        # numbers stood still and came late for seconds each time, 1, 3, 7 and 15 minutes into a game)
        dry = not self._lines and now - self._started > wait and wanted and self.direct is None
        if not (gone and now - self._started > 5) and not dry:
            return False
        self._dry += 1
        Logger.note("fps", "PresentMon is started again: " + ("its trace session was ended by another program" if gone
                    else "it gave no frames"))
        self._end(proc)
        return True

    def _end(self, p):
        """PresentMon first, its trace session after it: never both at once on the same session."""
        try:
            p.terminate()
            p.wait(1.0)
        except Exception:
            pass
        try:
            self.stop_session()
        except Exception:
            pass

    # ---- frames without PresentMon
    direct = None
    _direct_t = 0.0         # when reading directly began
    _direct_off, _direct_fg = 0.0, None     # when it was given up because nothing drew, and the program in front then
    _show_t = 0.0           # when an overlay or a live chart last showed frames (set by the window): only then flushing helps
    _was_dry = False        # PresentMon gave nothing before (since Lmonitor started)
    _line_t = 0.0           # when PresentMon last gave a line

    def _program_in_front(self):
        """Is a program in front that could be a game (not the desktop, a browser or Lmonitor)?"""
        try:
            n = psutil.Process(WinApi.foreground_pid()).name().lower()
            return n not in self.IGNORE and n not in self.NOT_GAMES
        except Exception:
            return False

    def _direct_frame(self, pid, chain, qpc):
        """One present of a program (PresentQueue): the frame time is the time since its last one."""
        last = self._direct_last.get((pid, chain))
        self._direct_last[(pid, chain)] = qpc
        if last is None or qpc <= last:
            return
        name = self._names.get(pid)
        if name is None:
            if len(self._names) > 300:
                self._names.clear()
                self._direct_last.clear()
            try:
                name = psutil.Process(pid).name()
            except Exception:
                name = "?"
            self._names[pid] = name
        if name == "?" or name.lower() in self.IGNORE or name.lower() in self.NOT_GAMES:
            return
        now = time.time()
        self._frame(pid, name, (qpc - last) * 1000.0, now, min(now, qpc + now - time.perf_counter()), chain, None)

    @classmethod
    def stop_session(cls, name=None):
        """End the Windows trace session (ControlTraceW, STOP). PresentMon ends by itself then. Killing
        it alone left the session running inside Windows after Lmonitor was closed."""
        import ctypes
        size = 120 + 2 * 1024
        buf = ctypes.create_string_buffer(size)
        ctypes.c_uint32.from_buffer(buf, 0).value = size
        ctypes.c_uint32.from_buffer(buf, 116).value = 120
        ctypes.c_uint32.from_buffer(buf, 112).value = 120 + 1024
        fn = ctypes.windll.advapi32.ControlTraceW
        fn.argtypes = [ctypes.c_uint64, ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_uint32]
        fn.restype = ctypes.c_uint32
        return fn(0, name or cls.SESSION, buf, 1)              # 1 = EVENT_TRACE_CONTROL_STOP

    FORGET = 60.0           # s without a frame before a program's frames are let go

    def forget_old(self, now=None):
        """Programs that stopped drawing: their kept frames are freed (before, only while an overlay
        showed FPS; with just the game sessions on, every program ever seen stayed in memory)."""
        now = time.time() if now is None else now
        with self.lock:
            for k in [k for k, v in self.procs.items() if now - v.last > self.FORGET]:
                del self.procs[k]

    def _flusher(self, proc):
        """While an overlay shows a game's frames: flush the trace session every FLUSH_PERIOD.
        Nothing on screen asks for FPS, or no program draws frames: it only checks twice a second."""
        fails, swept, checked = 0, time.time(), time.time()
        while proc is self.proc and proc.poll() is None:
            now = time.time()
            if not 0 <= now - swept < 30:
                swept = now
                self.forget_old(now)
            if now - checked >= (2 if self.direct is not None or now - self._want_t > self.FLUSH_WANTED
                                 or now - self._line_t < 1 else 0.4):
                checked = now
                try:
                    if self._restart_if_dead(proc, now):
                        return
                except Exception:
                    Logger.error("fps watch")
            busy = now - self._show_t <= self.FLUSH_WANTED and any(
                now - p.last <= self.ALIVE for p in list(self.procs.values()))
            if busy and fails < 20:
                try:
                    rc = self.flush_session()
                    if self.direct is not None:
                        rc = self.flush_session(self.direct.NAME)
                except Exception:
                    rc = -1
                if rc == 0:
                    fails = 0
                else:
                    fails += 1                      # no rights / no session: stop trying after a while
                time.sleep(self.FLUSH_PERIOD)
            else:
                time.sleep(0.5)

    def stop(self):
        p, self.proc = self.proc, None
        if p is not None:
            self._end(p)
        d, self.direct = self.direct, None
        if d is not None:
            d.stop()
        with self.lock:
            self.procs.clear()
        self.status = ""

    # ---- reading the CSV that PresentMon prints
    def _reader(self, proc):
        i_app = i_pid = i_ft = i_mode = i_qpc = i_sc = i_sync = i_type = i_lat = None
        for line in proc.stdout:
            if proc is not self.proc:
                return
            parts = line.strip().split(",")
            if i_ft is None:  # waiting for the CSV header
                low = [p.strip().lower() for p in parts]
                if "application" in low and "processid" in low:
                    i_app, i_pid = low.index("application"), low.index("processid")
                    i_mode = low.index("presentmode") if "presentmode" in low else None
                    # --qpc_time_ms: when the frame really started (QPC in ms, the clock of
                    # time.perf_counter) - the exact time of each frame, however late it arrives
                    i_qpc = next((low.index(c) for c in ("cpustartqpctime", "cpustartqpctimeinms") if c in low), None)
                    i_sc = low.index("swapchainaddress") if "swapchainaddress" in low else None
                    i_sync = low.index("syncinterval") if "syncinterval" in low else None      # V-Sync on / off
                    # PresentMon 2.x: rendered or generated (frame generation) frames, and the latency where the game
                    # reports it (NVIDIA Reflex's PC latency; click-to-photon needs input tracking, which stays off)
                    i_type = low.index("frametype") if "frametype" in low else None
                    i_lat = next((low.index(c) for c in ("mspclatency", "msclicktophotonlatency", "msallinputtophotonlatency")
                                  if c in low), None)
                    for name in ("msbetweenpresents", "frametime"):
                        if name in low:
                            i_ft = low.index(name)
                            break
                    self.status = ("PresentMon: running" if i_ft is not None
                                   else "PresentMon: frametime column missing")
                    self._lines, self._dry = 1, 0
                    if i_ft is None:
                        return
                elif line.strip():
                    self.status = "PresentMon: " + line.strip()[:48]
                continue
            try:
                if parts[i_app].strip().lower() in self.IGNORE:
                    continue
                pid = int(parts[i_pid])
                ms = float(parts[i_ft])
            except (ValueError, IndexError):
                continue
            if ms <= 0:
                continue
            now = time.time()
            self._line_t = now
            d = self.direct
            if d is not None:                   # PresentMon gives frames again
                self.direct = None
                d.stop()
                self.status = "PresentMon: running"
            t = None
            if i_qpc is not None:
                try:
                    # its end (= the next frame's start), moved from the QPC clock to time.time()
                    t = (float(parts[i_qpc]) + ms) / 1000.0 + (now - time.perf_counter())
                except (ValueError, IndexError):
                    t = None
            self._frame(pid, parts[i_app].strip(), ms, now, t,
                        parts[i_sc].strip() if i_sc is not None and i_sc < len(parts) else None,
                        parts[i_mode].strip()[:40] if i_mode is not None and i_mode < len(parts) else None,
                        self._sync(parts, i_sync),
                        parts[i_type].strip() if i_type is not None and i_type < len(parts) else None,
                        self._num(parts, i_lat))
        if proc is self.proc:
            self.status = "PresentMon: stopped"

    @staticmethod
    def _sync(parts, i):
        """SyncInterval of a frame: True (shown with V-Sync), False (not), None (not known)."""
        if i is None or i >= len(parts):
            return None
        try:
            return int(float(parts[i])) > 0
        except ValueError:
            return None

    @staticmethod
    def _num(parts, i):
        """A number column (latency ms), None when missing or "NA"."""
        if i is None or i >= len(parts):
            return None
        try:
            v = float(parts[i])
            return v if 0 < v < 2000 else None
        except ValueError:
            return None

    NOT_GENERATED = ("", "application", "unspecified", "notset", "na", "unknown")

    @classmethod
    def generated(cls, ftype):
        """PresentMon's FrameType -> True (a generated frame: DLSS / FSR / XeSS frame generation, AFMF ...),
        False (rendered by the game), None ("Repeated": shown again, neither)."""
        s = (ftype or "").strip().lower()
        if s == "repeated":
            return None
        return s not in cls.NOT_GENERATED

    def _frame(self, pid, name, ms, now, t, chain, mode, sync=None, ftype=None, lat=None):
        """One frame of a program: ms its frame time, t when it ended (time.time(), None = not known)."""
        with self.lock:
            p = self.procs.get(pid)
            if p is None:
                p = self.procs[pid] = self.ProcData()
            p.name = name
            p.last = now
            first, p.seen = not p.seen, True
            if first and ms > 250:              # it runs from before the program was looked at (loading,
                return                          # minutes of pause): not a frame time
            # 1.30.0: a program can draw to more than one swap chain (a second window, a launcher, a
            # video layer). Each has its own frame times; mixed together they gave a wrong FPS (two
            # chains at 60 = "120") and a jumpy frame time. The numbers follow the chain with the most
            # frames in the last second; the others are left out.
            if chain is not None and not self._main_chain(p, chain, now):
                return
            p.hist[min(4000, int(ms * 4))] += 1
            if sync is not None:
                p.sync_n += 1
                p.sync_on += 1 if sync else 0
            if mode is not None:
                p.modes[mode] = p.modes.get(mode, 0) + 1
            # Frames come from Windows' event tracing in batches; the time one arrives is not the time
            # of the frame. Its own time is exact (QPC), else the previous frame's time + its frame
            # time, never later than its arrival. (With arrival times a quarter second could have "no
            # frames": the graph overlay showed "--" and holes at a steady 143 FPS.)
            if t is not None:
                t = min(t, now) if now - 8.0 <= t <= now + 0.05 else None          # else: not that clock
            if t is None:
                t = p.clock + ms / 1000.0 if p.clock else now
                if t > now or t < now - 8.0:          # first frame / after a pause: start again
                    t = now
            p.clock = t
            gen = self.generated(ftype)
            if ftype is not None:
                p.typed = True
            if gen is False:
                p.rend.append(t)
            if lat is not None:
                p.lat.append((t, lat))
            cut60 = now - 60
            while p.rend and p.rend[0] < cut60:
                p.rend.popleft()
            while p.lat and p.lat[0][0] < cut60:
                p.lat.popleft()
            self._lags.append((now, now - t))
            while self._lags and self._lags[0][0] < now - self.LAG_KEEP:
                self._lags.popleft()
            if ms > self.ALIVE * 1000.0:
                # it did not draw for seconds (minimized, loading): a pause, not a frame time. It made Avg
                # and 1% Low wrong until it was out of their window; they start again after it
                p.recent.clear()
            else:
                p.recent.append((t, ms))
            p.total_ms += ms
            p.count += 1
            cut = now - 60
            while p.recent and p.recent[0][0] < cut:
                p.recent.popleft()

    @staticmethod
    def _main_chain(p, sc, now):
        """Count this frame for its swap chain; -> True if it belongs to the main one."""
        if now - p.chain_t >= 1.0:                  # a new second: the busiest chain leads
            if p.chain_n:
                best = max(p.chain_n, key=p.chain_n.get)
                if p.chain is None or p.chain_n[best] > p.chain_n.get(p.chain, 0):
                    p.chain = best
            p.chain_n = {}
            p.chain_t = now
        p.chain_n[sc] = p.chain_n.get(sc, 0) + 1
        if p.chain is None:
            p.chain = sc
        return sc == p.chain

    # ---- for game sessions
    def current(self):
        """-> (pid, program name) of the program in front if it draws frames."""
        pid = WinApi.foreground_pid()
        with self.lock:
            p = self.procs.get(pid)
            if p is None or time.time() - p.last > self.ALIVE or not p.name:
                return None
            return pid, p.name

    def recent(self, pid, within):
        """Did this program draw a frame in the last `within` seconds?"""
        with self.lock:
            p = self.procs.get(pid)
            return p is not None and time.time() - p.last <= within

    def lag(self):
        """How late frames arrive from PresentMon now (s): what 95 of 100 frames of the last LAG_KEEP
        seconds stayed under. Numbers are measured up to `now - lag()`, where the frames are in."""
        lags = getattr(self, "_lags", None)
        if not lags:
            return 0.0
        with self.lock:
            cut = time.time() - self.LAG_KEEP
            ds = sorted(d for a, d in lags if a >= cut)
        if len(ds) < 10 and self._lag_kept:
            return self._lag_kept       # too few frames to tell (1 FPS): it jumped with every frame
        worst = ds[min(len(ds) - 1, int(len(ds) * 0.95))] if ds else 0.0
        self._lag_kept = min(self.LAG_MAX, worst + 0.05) if worst > 0 else 0.0
        return self._lag_kept

    _lag_kept = 0.0
    _before = _front = _target = _trail = None

    def _newest(self, p, now, lag):
        """(frames, their total ms, newest frame ms) of the newest FPS_WINDOW s of frames, ending
        at the newest frame there is. When no new frame came for longer than frames usually take
        to arrive (lag) plus a little, the game is stuck on a frame: that time counts as the frame
        it is still drawing, so the number falls at once instead of keeping the old one.
        Call with the lock held."""
        if not p.recent:
            return 0, 0.0, 0.0
        newest = p.recent[-1][0]
        cnt, total, last = 0, 0.0, p.recent[-1][1]
        for t, ms in reversed(p.recent):
            if newest - t >= self.FPS_WINDOW and cnt:
                break
            cnt += 1
            total += ms
        if now - newest - lag > self.STALL_SLACK:
            total += (now - newest - lag) * 1000.0
        return cnt, total, last

    def recent_stats(self, since):
        """Program in front: (FPS of the newest frames, worst frame time in ms of the frames since
        `since`), or None when it draws no frames. Cheap: reads the kept frame list. `since` is
        moved back by the newest frame's age, onto the frames' own clock (see _reader)."""
        now = time.time()
        self._want_t = now
        lag = self.lag()
        with self.lock:
            pid, p = self.target(now)
            if p is None:
                return None
            cnt, total, _last = self._newest(p, now, lag)
            worst = None
            if p.recent:
                since = since - (now - p.recent[-1][0])
                for t, ms in reversed(p.recent):
                    if t < since:
                        break
                    if worst is None or ms > worst:
                        worst = ms
            if cnt:
                p.held_hud = (now, 1000.0 * cnt / total, worst)
                return 1000.0 * cnt / total, worst
            if p.held_hud and now - p.held_hud[0] <= self.HOLD:
                return p.held_hud[1], None       # frames are late: keep the last good number
        return None

    @classmethod
    def low_now(cls, times):
        """1% Low of frame times (ms, newest first): see LOW_WINDOW. None with fewer than LOW_FRAMES."""
        if len(times) < cls.LOW_FRAMES:
            return None
        n, span = 0, 0.0
        for ms in times:
            n, span = n + 1, span + ms
            if span >= cls.LOW_WINDOW * 1000.0:
                break
        k = n // 100
        at = heapq.nlargest(k + 1, times[:n])[-1]       # the slowest 1 % are above it
        return 1000.0 / at if at > 0 else None

    def counters(self, pid):
        """-> (frames, total ms, histogram copy, present modes copy) since PresentMon first saw it."""
        with self.lock:
            p = self.procs.get(pid)
            return None if p is None else (p.count, p.total_ms, list(p.hist), dict(p.modes))

    def frame_window(self, pid, since):
        """The frames of one program that ended after `since` (time.time()) - for a session's sample
        (1.41.0, SessionSmart): {"ms": [frame times], "sync": (frames with V-Sync, frames known) so far,
        "last": the newest of those frames' time (the next `since`), "typed": PresentMon gives frame types,
        "rendered": how many of them the game rendered (the rest: frame generation), "rms": the rendered frames'
        intervals (ms), "lat": the PC latency values (ms) of the moment}.
        None when the program is not known."""
        with self.lock:
            p = self.procs.get(pid)
            if p is None:
                return None
            ms, last = [], since
            for tt, m in reversed(p.recent):
                if tt <= since:
                    break
                ms.append(m)
                last = max(last, tt)
            ms.reverse()
            # the rendered frames of the same moment: their intervals (the first one from the frame before `since`)
            rt = [x for x in p.rend if x > since]
            prev = [x for x in p.rend if x <= since]
            if prev and rt:
                rt.insert(0, prev[-1])
            rms = [(b - a) * 1000.0 for a, b in zip(rt, rt[1:]) if b > a]
            lat = [v for tt, v in p.lat if tt > since]
            return {"ms": ms, "sync": (p.sync_on, p.sync_n), "last": last, "typed": p.typed,
                    "rendered": len([x for x in p.rend if x > since]), "rms": rms, "lat": lat}

    @staticmethod
    def lows(hist, n):
        """1% / 0.1% Low FPS from a frame-time histogram of n frames."""
        out = {"low1": None, "low01": None}
        for key, frac in (("low1", 0.01), ("low01", 0.001)):
            k = max(1, int(n * frac))
            taken, tot = 0, 0.0
            for b in range(len(hist) - 1, -1, -1):
                c = hist[b]
                if c:
                    use = min(c, k - taken)
                    tot += use * (b + 0.5) / 4.0
                    taken += use
                    if taken >= k:
                        break
            if taken and tot > 0:
                out[key] = 1000.0 * taken / tot
        return out

    # ---- numbers for the program in front (the game)
    GRAPH_MAX = 4000        # frames at most in a time-window graph (graph_secs)
    graph_ms = 0.0          # 1.40.0: the moment (ms) the graph's right edge is placed at on the screen's clock
    _graph_lag = None
    graph_gap = 0.0         # 1.31.5: s from the newest graphed frame to the graph's right edge

    def snapshot(self, want_graph, graph_secs=None):
        """-> (fps, average, 1% Low, last frametime, graph list) or None.
        graph_secs (1.31.5, the Card): the graph holds every frame of the newest graph_secs seconds
        (on the frames' own clock, up to GRAPH_MAX) instead of the newest GRAPH_POINTS frames, and
        graph_gap is set to how long ago (s) the newest of them ended - so a graph with a fixed time
        scale can place them exactly. Without it nothing changes."""
        now = time.time()
        self._want_t = now                   # FPS is shown: keep the frames coming quickly
        lag = self.lag()
        end = now - lag                      # the graph scrolls on the frames' own clock (see _reader)
        times = None
        with self.lock:
            for k in [k for k, v in self.procs.items() if now - v.last > 10]:
                del self.procs[k]
            pid, p = self.target(now)
            if p is None:
                return None
            cnt, total, last = self._newest(p, now, lag)
            if cnt:
                fps = 1000.0 * cnt / total
                # 1.30.0: the frame time of the same newest frames (it was the single last frame:
                # a number that jumped every reading and did not match the FPS next to it)
                last = total / cnt
                p.held = (now, fps, last)
            elif p.held and now - p.held[0] <= self.HOLD:
                _, fps, last = p.held           # frames are late: keep the last good number
            else:
                return None
            # Avg and 1% Low of the newest STATS_WINDOW s of frames (on the frames' own clock)
            newest = p.recent[-1][0] if p.recent else now
            times = []
            for t, ms in reversed(p.recent):
                if newest - t > self.STATS_WINDOW:
                    break
                if t < p.fresh and len(times) >= self.LOW_FRAMES:
                    break
                times.append(ms)
            tot = sum(times)
            avg = 1000.0 * len(times) / tot if tot > 0 else fps
            # the graph moves on the frames' own clock too, so it scrolls evenly instead
            # of jumping a whole second at a time when a batch of frames arrives
            graph = None
            if want_graph:
                graph = []
                if graph_secs:
                    newest_t = None
                    for t, ms in self._trail_back(p, end):
                        if newest_t is None:
                            newest_t = t
                        graph.append(ms)
                        if end - t > graph_secs or len(graph) >= self.GRAPH_MAX:
                            break           # (one frame older than the span: the line reaches the left edge)
                    self.graph_gap = max(0.0, end - newest_t) if newest_t is not None else 0.0
                    # how late frames arrive changes a little all the time; followed slowly (10 ms a
                    # reading), so the same frame stays at the same place when the next picture comes
                    g = self._graph_lag
                    g = lag if g is None or abs(lag - g) > 0.5 else g + max(-0.01, min(0.01, lag - g))
                    self._graph_lag = g
                    self.graph_ms = (end + g - 0.06) * 1000.0      # never ahead of the screen's clock
                else:
                    for t, ms in reversed(p.recent):
                        if t <= end:
                            graph.append(ms)
                            if len(graph) >= Theme.GRAPH_POINTS:
                                break
                graph.reverse()
        low = self.low_now(times)               # outside the lock
        return fps, avg, low, last, graph


# =============================================================== What's new
